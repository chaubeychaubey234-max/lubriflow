from lubriflow.assist import order_once
from lubriflow.db import Session
from lubriflow.models import User
from test_api import mutation

pytest_plugins = ["test_api"]


def preview(client):
    def create(action, data):
        response = mutation(client, action, data)
        assert response.is_success, response.text
        return response.json()["result"]

    vendor = create("supplier", {"name": "Supplier"})["id"]
    create("approveSupplier", {"id": vendor, "approved": True})
    create("item", dict(name="Labels", unit="pcs", supplier=vendor, price=5, reorder=5, target=10))
    plan = client.post("/api/assist/plans", json={"task": "replenish"}).json()
    assert client.post("/api/assist/plans/" + plan["id"] + "/confirm", json={}).is_success
    create("approvePR", {"id": plan["steps"][0]["effects"][0]["id"]})
    response = client.post("/api/assist/orders/preview", json={})
    assert response.is_success, response.text
    result = response.json()
    assert [s["action"] for s in result["steps"]] == ["convert", "submit"]
    assert not client.get("/api/workspace").json()["state"]["orders"]
    return "/api/assist/orders/" + result["id"]


def test_delegate(client):
    url = preview(client) + "/delegate"
    queued = client.post(url, json={}).json()
    assert queued["status"] == "Queued"
    assert client.post(url, json={}).json() == queued
    assert order_once()
    result = client.get("/api/assist/orders").json()["jobs"][0]
    assert result["status"] == "Submitted"
    assert client.post(url, json={}).json() == result
    [order] = client.get("/api/workspace").json()["state"]["orders"]
    assert order["status"] == "Pending approval" and result["orders"] == [order["id"]]


def test_cancel(client):
    url = preview(client)
    client.post(url + "/delegate", json={})
    assert client.post(url + "/cancel", json={}).json()["status"] == "Cancelled"
    assert client.post(url + "/delegate", json={}).json()["status"] == "Cancelled"
    assert not order_once()


def test_changed(client):
    url = preview(client)
    client.post(url + "/delegate", json={})
    mutation(client, "supplier", {"name": "Changed"})
    assert order_once()
    assert client.get("/api/assist/orders").json()["jobs"][0]["status"] == "Review required"
    assert not client.get("/api/workspace").json()["state"]["orders"]


def test_revoked(client):
    url = preview(client)
    client.post(url + "/delegate", json={})
    uid = client.get("/api/workspace").json()["actor"]["id"]
    with Session.begin() as db:
        db.get(User, uid).role = "viewer"
    assert order_once()
    assert client.get("/api/assist/orders").status_code in (400, 403)
    with Session.begin() as db:
        db.get(User, uid).role = "admin"
    assert client.get("/api/assist/orders").json()["jobs"][0]["status"] == "Review required"
    assert not client.get("/api/workspace").json()["state"]["orders"]
