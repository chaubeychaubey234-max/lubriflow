from test_api import client, mutation  # noqa: F401
from lubriflow.domain import today


def test_opening_journals_reconcile_per_reference_and_protect_control_accounts(client):  # noqa: F811
    assert mutation(client, "dubaiAccountingDefaults", {}).is_success
    def preview(rows):
        revision = client.get("/api/workspace").json()["revision"]
        return client.post("/api/assist/journal-import", json=dict(rows=rows, revision=revision))

    debit = dict(reference="OPEN-1", date=today(), reason="Opening", account="LED-BANK", debit="800", credit="")
    credit = dict(debit, account="SYS-OPEN", debit="", credit="800")
    assert preview([debit, dict(credit, credit="799")]).status_code == 400
    assert preview([debit, dict(credit, account="SYS-AP")]).status_code == 400
    assert preview([debit, dict(credit, reference="OTHER")]).status_code == 400
    plan = preview([debit, credit]).json()
    assert not client.get("/api/workspace").json()["state"]["journal"]
    url = f"/api/assist/plans/{plan['id']}/confirm"
    assert client.post(url, json={}).is_success
    assert client.post(url, json={}).is_success
    [journal] = client.get("/api/workspace").json()["state"]["journal"]
    assert journal == plan["steps"][0]["effects"][0]
    assert preview([debit, credit]).status_code == 400


def test_historical_invoice_import_is_atomic_and_confirmed_once(client):  # noqa: F811
    assert mutation(client, "dubaiAccountingDefaults", {}).is_success
    party = mutation(client, "supplier", {"name": "Courier"}).json()["result"]["id"]
    row = dict(side="supplier", party=party, reference="UAE-OLD-1", date=today(), due=today(),
               account="LED-PUR", amount="200", taxAmount="10", gross="210", reason="Service")
    def preview(rows):
        revision = client.get("/api/workspace").json()["revision"]
        return client.post("/api/assist/invoice-import", json=dict(rows=rows, revision=revision))

    assert preview([row, dict(row, reference="BAD", gross="209")]).status_code == 400
    assert preview([row, row]).status_code == 400
    assert preview([dict(row, date="2999-01-01")]).status_code == 400
    plan = preview([row])
    assert plan.is_success, plan.text
    assert not client.get("/api/workspace").json()["state"]["accountingDocuments"]
    assert mutation(client, "supplier", {"name": "New vendor"}).is_success
    assert client.post(f"/api/assist/plans/{plan.json()['id']}/confirm", json={}).status_code == 409
    plan = preview([row]).json()
    url = f"/api/assist/plans/{plan['id']}/confirm"
    result = client.post(url, json={})
    assert result.is_success, result.text
    assert client.post(url, json={}).json() == result.json()
    state = client.get("/api/workspace").json()["state"]
    [document] = state["accountingDocuments"]
    assert document["amount"] == 210 and document["currency"] == "AED"
    assert state["journal"][0]["entries"] == plan["steps"][0]["effects"][0]["entries"]
    reports = client.get("/api/finance").json()["reports"]
    assert reports["balanceDifference"] == 0 and reports["payables"][0]["balance"] == 210
    assert preview([row]).status_code == 400
    assert mutation(client, "paymentProposal", dict(invoices=[
        dict(collection="accountingDocuments", invoice=document["id"])
    ])).is_success
    password = "test-only-backup-passphrase"
    envelope = client.post("/api/backup/export", json={"passphrase": password}).json()
    latest = client.get("/api/workspace").json()
    restore = client.post("/api/backup/restore", json=dict(
        passphrase=password, envelope=envelope, revision=latest["revision"], preview=True))
    assert restore.is_success, restore.text
