from lubriflow.domain import empty, journal, act, today
from lubriflow.finance import reports
from test_domain import ADMIN
from test_api import client, mutation  # noqa: F401
from test_history import preview, commit


def test_inventory_and_cash_openings_are_independent():
    state = empty("Dubai Supply")
    state["settings"]["perpetualAccounting"] = True
    bank = next(l["name"] for l in state["ledgers"] if l["id"] == "LED-BANK")
    for ref, account, value in [("OPEN-INVENTORY", "Inventory asset", 170), ("CASH", bank, 850)]:
        journal(
            state,
            ref,
            "Opening",
            [dict(account=account, debit=value), dict(account="Retained earnings", credit=value)],
            "2025-12-31",
        )
    journal(
        state,
        "BILL",
        "Cost",
        [dict(account="Purchases", debit=50), dict(account=bank, credit=50)],
        "2026-01-01",
    )
    report = reports(state, "2026-01-01", "2026-01-31")
    assert report["cashFlow"]["opening"] == 850 and report["cashFlow"]["closing"] == 800
    assert len(report["ledgerDrilldown"]) == 2
    assert {r["reference"] for r in report["ledgerDrilldown"]} == {"BILL"}
    assert all(not row["difference"] for row in report["reconciliation"])
    for field in ("debit", "credit"):
        assert (
            sum(row.get(field, 0) for row in report["ledgerDrilldown"])
            == sum(r[field] for r in report["trial"])
            == 50
        )


def test_ageing_preserves_foreign_minor_units():
    s = empty("Services")
    party = act(s, "supplier", dict(name="Transport"), ADMIN)["id"]
    act(
        s,
        "accountingInvoice",
        dict(
            side="supplier",
            party=party,
            amount="1.234",
            taxAmount="0.001",
            currency="KWD",
            rate="3",
            account="LED-PUR",
            reference="KWD-1",
            reason="Transport",
        ),
        ADMIN,
    )
    report = reports(s, today(), today())
    assert report["ageing"][0]["balance"] == report["payables"][0]["balance"] == 1.235
    assert report["payables"][0]["currency"] == "KWD"


def test_customer_receipt_controls_and_report_identity(client):  # noqa: F811
    assert mutation(client, "dubaiAccountingDefaults", {}).is_success
    party = mutation(client, "master", dict(collection="customers", name="Dubai Retail")).json()["result"][
        "id"
    ]
    inv = mutation(
        client,
        "accountingInvoice",
        dict(
            side="customer",
            party=party,
            amount=200,
            taxAmount=10,
            account="SYS-REV",
            reference="AR-1",
            reason="Support",
        ),
    ).json()["result"]
    row = dict(
        side="customer",
        party=party,
        bankLedger="LED-BANK",
        reference="OLD-RECEIPT",
        date=today(),
        invoice=inv["id"],
        amount="210",
        total="210",
    )
    state = commit(client, preview(client, "settlement", [row]))
    assert len(state["fundAllocations"]) == 1
    report = client.get("/api/finance").json()["reports"]
    assert report["receivables"][0]["balance"] == 0
    assert report["cashFlow"]["closing"] == 210
    assert report["balanceDifference"] == 0
    assert all(r["difference"] == 0 for r in report["reconciliation"])
    assert len(report["ledgerDrilldown"]) == 7
