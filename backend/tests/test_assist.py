from datetime import timedelta
from uuid import uuid4

from test_api import client, mutation, setup_order  # noqa: F401
from lubriflow.db import Session
from lubriflow.models import AssistPlan, User, now


def test_payment_confirmation_persists_allocations_and_limits_visibility(client):  # noqa: F811
    supplier = mutation(client, "supplier", {"name": "Courier"}).json()["result"]["id"]
    invoice = mutation(client, "accountingInvoice", dict(
        side="supplier", party=supplier, amount=25, taxAmount=0, account="LED-PUR",
        reference="SERVICE-25", reason="Delivery service",
    )).json()["result"]
    bank_key = str(uuid4())
    statement = dict(reference="BANK-25", amount=25, direction="credit")
    assert mutation(client, "bankStatement", statement, request_id=bank_key).is_success
    plan = client.post("/api/assist/plans", json={"task": "payments"}).json()
    url = f"/api/assist/plans/{plan['id']}/confirm"
    response = client.post(url, json={})
    assert response.status_code == 200, response.text
    assert client.post(url, json={}).json() == response.json()
    workspace = client.get("/api/workspace").json()
    [proposal] = workspace["state"]["paymentProposals"]
    assert proposal["lines"] == plan["steps"][0]["effects"][0]["lines"]
    assert proposal["lines"][0]["invoice"] == invoice["id"]
    assert not workspace["state"]["payments"]
    assert not client.post("/api/assist/plans", json={"task": "payments"}).json()["steps"]
    for role in ("finance", "buyer", "stores", "requester", "viewer"):
        with Session.begin() as db:
            db.get(User, workspace["actor"]["id"]).role = role
        state = client.get("/api/workspace").json()["state"]
        for key in ("paymentProposals", "bankStatements", "journal", "accountingDocuments"):
            assert bool(state[key]) == (role == "finance"), (role, key)
        if role != "finance":
            assert mutation(client, "bankStatement", statement, request_id=bank_key).status_code == 400
            assert client.post("/api/assist/plans", json={"task": "payments"}).status_code == 403


def test_preview_stale_retry_and_conversion(client):  # noqa: F811
    def create(action, data):
        response = mutation(client, action, data)
        assert response.status_code == 200, response.text
        return response.json()["result"]

    def preview(task):
        response = client.post("/api/assist/plans", json={"task": task})
        assert response.status_code == 200, response.text
        return response.json()

    def confirm(plan):
        return client.post(f"/api/assist/plans/{plan['id']}/confirm", json={})

    vendor = create("supplier", {"name": "Synthetic trading supplier"})["id"]
    create("approveSupplier", {"id": vendor, "approved": True})
    create("item", dict(name="Labels", unit="pcs", supplier=vendor, price=5, reorder=5, target=10))
    first = preview("replenish")
    assert first["steps"][0]["effects"][0]["lines"][0]["qty"] == 10
    assert not client.get("/api/workspace").json()["state"]["requisitions"]
    create("supplier", {"name": "Changed after preview"})
    assert confirm(first).status_code == 409
    current = preview("replenish")
    receipt = confirm(current)
    assert receipt.status_code == 200, receipt.text
    assert confirm(current).json() == receipt.json()
    requests = client.get("/api/workspace").json()["state"]["requisitions"]
    assert len(requests) == 1
    create("approvePR", {"id": requests[0]["id"]})
    orders = preview("purchase")
    assert orders["steps"][0]["effects"][0]["status"] == "Draft"
    assert confirm(orders).status_code == 200
    assert len(client.get("/api/workspace").json()["state"]["orders"]) == 1


def test_invoice_matching_expiry_and_no_posting(client):  # noqa: F811
    _, item, order = setup_order(client)
    for action in ("submit", "approve", "dispatch"):
        assert mutation(client, action, {"id": order}).status_code == 200
    lines = [{"item": item, "qty": 10, "price": 5}]
    assert mutation(client, "receipt", {"po": order, "lines": lines}).status_code == 200
    bill = mutation(client, "invoice", {"po": order, "lines": lines, "tax": 5,
                                         "amount": 52.5, "number": "ASSIST-BILL"})
    assert bill.status_code == 200
    def preview():
        return client.post("/api/assist/plans", json={"task": "match"}).json()
    expired = preview()
    with Session.begin() as db:
        db.get(AssistPlan, expired["id"]).expires = now() - timedelta(seconds=1)
    assert client.post(f"/api/assist/plans/{expired['id']}/confirm", json={}).status_code == 409
    plan = preview()
    assert plan["steps"][0]["effects"][0]["status"] == "Matched"
    assert client.post(f"/api/assist/plans/{plan['id']}/confirm", json={}).status_code == 200
    state = client.get("/api/workspace").json()["state"]
    assert state["invoices"][0]["status"] == "Matched" and not state["payments"]
