from test_api import mutation, setup_order
from test_team import send, account

pytest_plugins = ["test_api"]


def workflow(client, phrase):
    return client.post(
        "/api/assist/workflow",
        json={"instruction": phrase, "revision": client.get("/api/workspace").json()["revision"]},
    )


def confirm(client, plan):
    return client.post("/api/assist/plans/" + plan["id"] + "/confirm", json={})


def prepare(client):
    _, item, old = setup_order(client)
    ref = mutation(client, "requisition", dict(lines=[dict(item=item, qty=2, price=5)])).json()["result"][
        "id"
    ]
    assert mutation(client, "approvePR", dict(id=ref)).is_success
    return item, ref, old


def test_chain(client):
    item, ref, old = prepare(client)
    r = workflow(client, f"Draft PO for {ref} then submit them for approval")
    assert r.is_success, r.text
    plan = r.json()
    assert [s["action"] for s in plan["steps"]] == ["convert", "submit"]
    assert len(client.get("/api/workspace").json()["state"]["orders"]) == 1
    result = confirm(client, plan)
    assert result.is_success, result.text
    assert result.json() == confirm(client, plan).json()
    orders = client.get("/api/workspace").json()["state"]["orders"]
    assert len(orders) == 2 and next(o for o in orders if o["id"] == old)["status"] == "Draft"
    assert next(o for o in orders if o["id"] != old)["status"] == "Pending approval"


def test_reject_and_stale(client):
    _, ref, _ = prepare(client)
    for suffix in ("then release payments", "then approve them", "except urgent", "then submit PO-999999"):
        assert workflow(client, f"draft po for {ref} " + suffix).status_code == 400
    plan = workflow(client, "أنشئ أوامر شراء ثم أرسلها للموافقة").json()
    mutation(client, "supplier", dict(name="Change"))
    assert confirm(client, plan).status_code == 409
    assert len(client.get("/api/workspace").json()["state"]["orders"]) == 1


def test_limited_automation(client):
    _, ref, _ = prepare(client)
    staff, login = account(client, "buyer")
    policy = send(client, "policy", base="buyer", name="Drafter", actions=["convert", "order"], automate=True)
    send(client, "person", id=staff, policy=policy)
    assert client.post("/api/auth/login", json=login).is_success
    assert workflow(client, "draft purchase orders then submit them").status_code == 403
    r = workflow(client, "draft purchase orders")
    assert r.is_success, r.text
    assert confirm(client, r.json()).is_success
    assert client.post(
        "/api/assist/recipes", json={"name": "Daily", "instruction": "draft purchase orders"}
    ).is_success
    assert len(client.get("/api/assist/recipes").json()) == 1


def test_restricted_projection(client):
    item, ref, _ = prepare(client)
    staff, login = account(client, "requester")
    policy = send(
        client,
        "policy",
        base="requester",
        name="Private",
        actions=["requisition"],
        scope="own",
        modules=["requisitions"],
        fields=["lines"],
    )
    send(client, "person", id=staff, policy=policy)
    assert client.post("/api/auth/login", json=login).is_success
    data = client.get("/api/workspace").json()["state"]
    assert not data["records"]["requisitions"] and "orders" not in data and "audit" not in data
    for path in ("team", "finance", "inventory-report", "assist/stock", "procurement-insights"):
        assert client.get("/api/" + path).status_code == 403
    result = mutation(client, "requisition", dict(lines=[dict(item=item, qty=2)]))
    assert result.is_success, result.text
    assert (
        "price" not in result.text
        and ref not in result.text
        and len(result.json()["state"]["records"]["requisitions"]) == 1
    )
    assert mutation(client, "requisition", dict(lines=[dict(item=item, qty=2, price=15)])).status_code == 400


def test_daily_simulation(client):
    from lubriflow.db import Session
    from lubriflow.routines import daily_review

    prepare(client)
    phrase = 'Draft purchase orders for supplier "Test vendor" then submit them'
    assert workflow(client, phrase).is_success
    assert workflow(client, phrase.replace("Test vendor", "Missing")).status_code == 400
    row = client.post("/api/assist/recipes", json={"name": "Morning", "instruction": phrase}).json()[0]
    assert client.post("/api/assist/recipes", json={"schedule": row["id"], "daily": True}).is_success
    before = client.get("/api/workspace").json()["revision"]
    with Session.begin() as db:
        assert daily_review(db)
    with Session.begin() as db:
        assert not daily_review(db)
    assert client.get("/api/assist/recipes").json()[0]["eligible"] == 2
    assert client.get("/api/workspace").json()["revision"] == before
