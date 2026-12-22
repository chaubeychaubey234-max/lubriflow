from test_api import client, mutation  # noqa: F401
from lubriflow.domain import today


def preview(http, kind, rows):
    rev = http.get("/api/workspace").json()["revision"]
    return http.post(f"/api/assist/{kind}-import", json=dict(rows=rows, revision=rev))


def commit(http, response):
    assert response.is_success, response.text
    url = f"/api/assist/plans/{response.json()['id']}/confirm"
    first = http.post(url, json={})
    assert first.is_success, first.text
    assert http.post(url, json={}).json() == first.json()
    return http.get("/api/workspace").json()["state"]


def test_settlement_totals_and_retries(client):  # noqa: F811
    assert mutation(client, "dubaiAccountingDefaults", {}).is_success
    party = mutation(client, "supplier", dict(name="Service")).json()["result"]["id"]
    rows = []
    for n in range(2):
        doc = mutation(
            client,
            "accountingInvoice",
            dict(
                side="supplier",
                party=party,
                account="LED-PUR",
                amount=100,
                taxAmount=5,
                reason="Repair",
                reference=f"SR-{n}",
            ),
        ).json()["result"]
        rows.append(
            dict(
                party=party,
                side="supplier",
                reference="OLD-PAY",
                invoice=doc["id"],
                date=today(),
                amount="105" if not n else "45",
                total="150",
                bankLedger="LED-BANK",
            )
        )
    assert preview(client, "settlement", rows[:1]).status_code == 400
    assert preview(client, "settlement", [dict(r, party="other") for r in rows]).status_code == 400
    assert preview(client, "settlement", [dict(rows[0], amount="150")]).status_code == 400
    plan = preview(client, "settlement", rows)
    assert not client.get("/api/workspace").json()["state"]["partyFunds"]
    state = commit(client, plan)
    assert len(state["partyFunds"]) == 1 and len(state["fundAllocations"]) == 2
    assert not state["payments"]
    reports = client.get("/api/finance").json()["reports"]
    assert reports["balanceDifference"] == 0 and sum(p["balance"] for p in reports["payables"]) == 60
    assert preview(client, "settlement", rows).status_code == 400
    assert mutation(
        client,
        "paymentProposal",
        dict(invoices=[dict(collection="accountingDocuments", invoice=rows[1]["invoice"])]),
    ).is_success
    assert (
        preview(
            client, "settlement", [dict(rows[1], reference="SECOND", amount="60", total="60")]
        ).status_code
        == 400
    )


def test_stock_migration_reconciles_quantities_and_value(client):  # noqa: F811
    assert mutation(client, "dubaiAccountingDefaults", {}).is_success
    party = mutation(client, "supplier", dict(name="Store")).json()["result"]["id"]
    item = mutation(
        client, "item", dict(name="Case", unit="pcs", supplier=party, price=5, stock=10, reorder=0, target=10)
    ).json()["result"]["id"]
    wh = mutation(client, "master", dict(collection="warehouses", name="Second")).json()["result"]["id"]
    row = dict(
        reference="TX1",
        date=today(),
        item=item,
        fromWarehouse="WH-MAIN",
        toWarehouse=wh,
        qty="4",
        lot="",
        bin="",
        serial="",
        toBin="",
        amount="20",
        reason="Transfer",
    )
    issue = dict(
        row, reference="TX2", fromWarehouse=wh, toWarehouse="", qty="1", amount="5", reason="Consumption"
    )
    assert preview(client, "movement", [row, dict(issue, amount="6")]).status_code == 400
    assert preview(client, "movement", [row, row]).status_code == 400
    assert preview(client, "movement", [issue]).status_code == 400
    plan = preview(client, "movement", [row, issue])
    assert not client.get("/api/workspace").json()["state"]["stockMoves"]
    state = commit(client, plan)
    assert state["items"][0]["stockByWarehouse"] == {"WH-MAIN": 6, wh: 3}
    assert sum(p["value"] for p in state["stockPositions"]) == 45
    assert preview(client, "movement", [row]).status_code == 400
