from copy import deepcopy
from decimal import Decimal
import pytest
from lubriflow.db import Session
from lubriflow.models import User
from lubriflow.domain import act, today, add_days
from lubriflow.accounting_reports import open_as_of
from lubriflow.cash_review import outlook
from lubriflow.assist import bank_matches
from lubriflow.bank_import import suggestions
from test_api import mutation
from test_domain import FINANCE

pytest_plugins = ["test_api", "test_domain"]


def test_cash_flow(client):
    supplier = mutation(client, "supplier", dict(name="Atlas")).json()["result"]["id"]
    for i in range(2):
        assert mutation(
            client,
            "accountingInvoice",
            dict(
                side="supplier",
                party=supplier,
                amount=25,
                taxAmount=0,
                account="LED-PUR",
                reference=f"S-{i}",
                reason="Delivery",
                due=add_days(today(), i),
            ),
        ).is_success
    report = client.get("/api/assist/cash").json()
    one, two = report["rows"]
    assert one["balance"] == "25.00" and two["days"] == 1
    req = dict(
        company=report["company"],
        revision=report["revision"],
        asOf=today(),
        selected=[one["key"]],
        bankLedger="LED-BANK",
        scheduledFor=today(),
    )
    path = "/api/assist/cash/preview"
    for bad in [
        dict(selected=[]),
        dict(selected=[one["key"]] * 2),
        dict(selected=[two["key"]]),
        dict(company="wrong"),
        dict(bankLedger="wrong"),
        dict(selected=["invoices:bogus"]),
    ]:
        assert client.post(path, json={**req, **bad}).status_code in {400, 409, 422}
    preview = client.post(path, json=req)
    assert preview.is_success, preview.text
    data = preview.json()
    assert not client.get("/api/workspace").json()["state"]["paymentProposals"]
    url = "/api/assist/plans/" + data["id"] + "/confirm"
    first = client.post(url, json={})
    assert first.is_success and client.post(url, json={}).json() == first.json()
    assert client.post(path, json=req).status_code == 409
    report = client.get("/api/assist/cash").json()
    assert report["rows"][0]["proposal"] and not report["rows"][1]["proposal"]
    workspace = client.get("/api/workspace").json()
    (proposal,) = workspace["state"]["paymentProposals"]
    assert proposal["status"] == "Pending review" and not workspace["state"]["payments"]
    assert [line["invoice"] for line in proposal["lines"]] == [one["id"]]
    with Session.begin() as db:
        db.get(User, workspace["actor"]["id"]).role = "buyer"
    assert client.get("/api/assist/cash").status_code == 403
    assert client.post(path, json=req).status_code == 403


@pytest.mark.parametrize("currency,expected", [("KWD", "67.125"), ("AED", "67.12"), ("JPY", "67")])
def test_settlements(s, currency, expected):
    day = today()
    for side in ["customer", "supplier"]:
        inv = dict(
            id=side,
            side=side,
            accountingDocument=True,
            amount=str(Decimal(expected) + 33),
            currency=currency,
            date=day,
            due=day,
            status="Posted",
            **{side: "party"},
        )
        s["accountingDocuments"].append(inv)
        s["fundAllocations"].append(dict(id="a", side=side, date=day, invoice=side, amount=20))
        s["payments" if side == "supplier" else "customerPayments"].extend(
            [
                dict(id="p", date=day, invoice=side, amount=10, status="Recorded"),
                dict(id="r", date=day, invoice=side, amount=11, status="Reversed", reversalDate=day),
            ]
        )
        s["credits" if side == "supplier" else "customerCredits"].append(
            dict(id="c", date=day, invoice=side, amount=6, appliedAmount=3)
        )
    before = deepcopy(s)
    rows = outlook(s, day)["rows"]
    assert len(rows) == 2
    for row in rows:
        invoice = next(r for r in s["accountingDocuments"] if r["id"] == row["id"])
        assert row["balance"] == expected and Decimal(expected) == open_as_of(s, invoice, row["side"], day)
        assert len(row["activity"]) == 5
    assert s == before


def test_incomplete_bank_search_cannot_auto_match(s):
    statement = act(s, "bankStatement", dict(amount=100, reference="ABC-123", direction="credit"), FINANCE)
    payment = dict(id="p", amount=100, reference="ABC 123", date=today(), bankLedger="LED-BANK")
    s["payments"] = [payment]
    result = suggestions(s, statement["id"])
    assert result["candidates"][0]["normalizedReference"] and not bank_matches(s)
    payment["reference"] = "ABC-123"
    assert len(bank_matches(s)) == 1
    s["payments"] += [dict(payment, id=str(i), amount=1, reference=str(i)) for i in range(31)]
    assert suggestions(s, statement["id"])["searchLimited"] and not bank_matches(s)


def test_invoice_check_review(client):
    from test_api import setup_order

    _, item, po = setup_order(client)
    for action in ("submit", "approve", "dispatch"):
        assert mutation(client, action, {"id": po}).is_success
    assert mutation(client, "receipt", dict(po=po, lines=[dict(item=item, qty=4, price=5)])).is_success
    assert mutation(
        client,
        "invoice",
        dict(po=po, number="Review", tax=0, freight=2, amount=63, lines=[dict(item=item, qty=10, price=6)]),
    ).is_success
    response = client.get("/api/assist/invoice-checks")
    assert response.is_success, response.text
    (check,) = response.json()["rows"]
    assert check["needsRefresh"] and len(check["errors"]) == 5
    (line,) = check["lines"]
    assert Decimal(line["shortage"]) == 6 and Decimal(line["priceDifference"]) == 1
    assert check["calculated"] == 62 and check["declared"] == 63
    preview = client.post("/api/assist/plans", json={"task": "match"}).json()
    (step,) = preview["steps"]
    assert step["evidence"]["errors"] == check["errors"]
    assert client.get("/api/workspace").json()["state"]["invoices"][0]["status"] == "Pending match"
    assert client.post("/api/assist/plans/" + preview["id"] + "/confirm", json={}).is_success
    (checked,) = client.get("/api/assist/invoice-checks").json()["rows"]
    assert checked["status"] == "Exception" and not checked["needsRefresh"]
    with Session.begin() as db:
        db.get(User, client.get("/api/workspace").json()["actor"]["id"]).role = "buyer"
    assert client.get("/api/assist/invoice-checks").status_code == 403


def test_notice_ownership_and_tenant_boundaries(client):
    from uuid import uuid4
    from lubriflow.models import CompanyMembership, Tenant
    from test_agent_orders import preview

    preview(client)
    ws = client.get("/api/workspace").json()
    actor = ws["actor"]["id"]
    with Session.begin() as db:
        home = db.get(User, actor).tenant_id
        other = Tenant(name="Elsewhere", settings={}, series={})
        db.add(other)
        db.flush()
        people = {}
        for key, tenant_id, role in [
            ("outside", other.id, "admin"),
            ("buyer", home, "buyer"),
            ("wrong", home, "sales"),
            ("revoked", home, "admin"),
        ]:
            target = User(
                id=str(uuid4()),
                tenant_id=tenant_id,
                role=role,
                name=key,
                email=str(uuid4()) + "@example.invalid",
                password_hash="disabled",
            )
            db.add(target)
            people[key] = target.id
        db.flush()
        db.add(CompanyMembership(user_id=people["revoked"], tenant_id=home, role="admin", active=False))
    url = "/api/control"

    def row(q=""):
        return next(r for r in client.get(url + q).json()["rows"] if r["code"] == "stock")

    alert = row()
    assert {p["id"] for p in alert["choices"]} == {actor, people["buyer"]}
    body = dict(reference=alert["id"], revision=ws["revision"])
    assert client.post(url, json=dict(body, action="ack")).is_success
    assert row()["read"]

    def change(action, previous=None, **kwargs):
        return client.post(url + "/ownership", json=dict(body, action=action, previous=previous, **kwargs))

    for key in ("outside", "wrong", "revoked"):
        assert change("assign", assignee=people[key], note="Test").status_code == 400
    assert change("claim").is_success
    assert change("claim").status_code == 409
    mine = row("?queue=mine")
    assert mine["mine"] and not mine["read"]
    assert change("escalate", mine["previous"], note="Inspect stock").is_success
    raised = row("?queue=escalated")
    assert raised["urgent"] and raised["reason"] == "Inspect stock"
    assert change("assign", raised["previous"], assignee=people["buyer"], note="Check supplier").is_success
    assigned = row()
    assert assigned["owner"] == "buyer" and not assigned["mine"]
    assert change("release", assigned["previous"], note="Hand back").is_success
    assert row("?queue=free")["canClaim"]
    assert client.get("/api/workspace").json()["revision"] == ws["revision"]


@pytest.mark.parametrize(
    "prompt", ["Prepare payments for Atlas", "جهز دفعات المورد Atlas", "Draft payments for Atlas in AED"]
)
def test_supplier_instruction(client, prompt):
    ids = []
    for name in ("Atlas", "Atlas East"):
        supplier = mutation(client, "supplier", {"name": name}).json()["result"]["id"]
        ids.append(supplier)
        assert mutation(
            client,
            "accountingInvoice",
            dict(
                side="supplier",
                party=supplier,
                amount=25,
                taxAmount=0,
                account="LED-PUR",
                reference=name,
                reason="Delivery",
            ),
        ).is_success
    ws = client.get("/api/workspace").json()
    base = ws["state"]["settings"]["currency"]
    url = "/api/assist/cash/instruction"

    def request(text, revision=ws["revision"]):
        return client.post(url, json=dict(instruction=text, revision=revision))

    for bad in [
        "Prepare payments for Atlas except INV-1",
        "Prepare payments for Atl",
        "Prepare payments for Atlas under 200",
        "Prepare payments for Atlas and pay now",
        "جهز دفعات المورد Atlas ثم ادفع",
        "Prepare payments for Atlas due by 2000-01-01",
    ]:
        assert request(bad).status_code == 400
    assert request(prompt, -1).status_code == 409
    response = request(prompt.replace("AED", base))
    assert response.is_success, response.text
    preview = response.json()
    (row,) = preview["scopeRows"]
    assert row["party"] == ids[0] and row["balance"] == "25.00"
    assert not client.get("/api/workspace").json()["state"]["paymentProposals"]
    assert client.post("/api/assist/plans/" + preview["id"] + "/confirm", json={}).is_success
    after = client.get("/api/workspace").json()["state"]
    (proposal,) = after["paymentProposals"]
    assert proposal["status"] == "Pending review" and proposal["total"] == 25
    assert not after["payments"]


@pytest.mark.parametrize(
    "code,valid,invalid", [("JPY", "21", "21.1"), ("KWD", "21.123", "21.1234"), ("AED", "21.12", "21.123")]
)
def test_currency_import_and_totals(s, code, valid, invalid):
    from lubriflow.bank_import import import_statement
    from lubriflow.finance import reports
    from lubriflow.domain import RuleError

    s["settings"]["currency"] = "AED"
    s["ledgers"].append(dict(id="FOREIGN", name="Review bank", currency=code, type="bank", active=True))
    act(s, "bankStatement", dict(direction="credit", amount=30, reference="BASE"), FINANCE)

    def payload(value):
        return dict(
            statementCurrency=code,
            bankLedger="FOREIGN",
            openingBalance="0",
            csv=f"date,reference,money_in,money_out,balance\n{today()},RECEIPT,{value},,{value}\n",
        )

    with pytest.raises(RuleError):
        import_statement(s, payload(invalid), FINANCE, preview=True)
    with pytest.raises(RuleError):
        act(
            s,
            "bankStatement",
            dict(bankLedger="FOREIGN", reference="INVALID", direction="debit", amount=invalid),
            FINANCE,
        )
    data = payload(valid)
    data["previewHash"] = import_statement(s, data, FINANCE, preview=True)["previewHash"]
    result = act(s, "bankStatementImport", data, FINANCE)
    assert Decimal(str(result["rows"][0]["amount"])) == Decimal(valid)
    report = reports(s, today(), today())["bankReconciliation"]
    assert report["byCurrency"][code]["debit"] == valid
    assert report["statementCredits"] == 30
    assert report["statementDebits"] == (float(valid) if code == "AED" else 0)


@pytest.mark.parametrize("command", ["reconcileBank", "reconcileBankGroup", "reconcileBankSplit"])
def test_manual_matching_currency_guard(s, command):
    from lubriflow.domain import RuleError
    from test_bank_group_reconciliation import receipts

    payment = receipts(s, [50])[0]
    s["customerPayments"][0]["currency"] = "KWD"
    amounts = [30, 20] if command == "reconcileBankSplit" else [50]
    ids = [
        act(s, "bankStatement", dict(amount=a, direction="debit", reference=f"R-{a}"), FINANCE)["id"]
        for a in amounts
    ]
    match = dict(collection="customerPayments", transaction=payment["id"])
    data = dict(statement=ids[0], statements=ids, matches=[match], **match)
    before = deepcopy(s)
    with pytest.raises(RuleError, match="currency"):
        act(s, command, data, FINANCE)
    assert s == before
