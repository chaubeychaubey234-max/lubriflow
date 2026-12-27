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


def test_sales_and_production_confirmation(client):
    from lubriflow.domain import today

    supplier, item, _ = setup_order(client)

    def create(action, **data):
        response = mutation(client, action, data)
        assert response.is_success, response.text
        return response.json()["result"]["id"]

    assert mutation(client, "settings", dict(modules=dict(sales=True, manufacturing=True))).is_success
    c = create("master", collection="customers", name="Client", creditDays=30)
    sq = create("salesQuote", customer=c, validUntil=today(), lines=[dict(item=item, qty=2, price=10)])
    output = create("item", name="Kit", unit="ea", supplier=supplier, price=0, target=10)
    bom = create("bom", name="Build", output=output, outputQty=1, lines=[dict(item=item, qty=2)])
    prod = create("productionOrder", bom=bom, qty=2)
    phrase = f"Convert sales quote {sq} then release production order {prod}"
    r = workflow(client, phrase)
    assert r.is_success, r.text
    assert not client.get("/api/workspace").json()["state"]["salesOrders"]
    assert confirm(client, r.json()).is_success
    s = client.get("/api/workspace").json()["state"]
    assert s["productionOrders"][0]["status"] == "Released"
    assert s["salesOrders"][0]["quote"] == sq
    assert workflow(client, phrase).status_code == 400


def test_invitation_scope_and_consent(client):
    prepare(client)
    phrase = "Draft RFQs then queue those invitations"
    assert workflow(client, phrase).status_code == 400
    s = client.get("/api/workspace").json()["state"]
    assert not s["rfqs"]
    assert mutation(
        client,
        "supplierMessaging",
        dict(
            supplier=s["suppliers"][0]["id"],
            channel="email",
            address="vendor@example.test",
            consent=True,
            evidence="Permission for test",
        ),
    ).is_success
    r = workflow(client, phrase)
    assert r.is_success, r.text
    assert confirm(client, r.json()).is_success
    s = client.get("/api/workspace").json()["state"]
    assert s["communications"][0]["source"] == s["rfqs"][0]["id"]
    assert s["communications"][0]["status"] == "Queued"


def test_module_mask(client):
    prepare(client)
    staff, login = account(client, "buyer")
    role = send(
        client,
        "policy",
        base="buyer",
        name="Records",
        scope="company",
        modules=["invoices", "items", "orders", "journal"],
        fields=["identity", "lines", "amounts"],
        hidden={"orders": ["amounts"]},
    )
    send(client, "person", id=staff, policy=role)
    assert client.post("/api/auth/login", json=login).is_success
    r = client.get("/api/workspace").json()["state"]["records"]
    assert r["items"][0]["name"] == "Test item" and r["items"][0]["price"] == 5
    assert r["journal"] == [] and "price" not in r["orders"][0]["lines"][0]
    assert "suppliers" not in r
    assert client.get("/api/finance").status_code == 403


def test_location_policy(client):
    prepare(client)
    staff, login = account(client, "buyer")
    send(
        client,
        "policy",
        code=400,
        base="buyer",
        name="Missing location",
        scope="warehouse",
        modules=["orders"],
    )
    role = send(
        client,
        "policy",
        base="buyer",
        name="Other site",
        scope="warehouse",
        location="WH-OTHER",
        modules=["orders", "items"],
    )
    send(client, "person", id=staff, policy=role)
    assert client.post("/api/auth/login", json=login).is_success
    assert client.get("/api/workspace").json()["state"]["records"] == dict(orders=[], items=[])


def test_manual_only(client):
    _, ref, _ = prepare(client)
    staff, login = account(client, "buyer")
    policy = send(
        client,
        "policy",
        base="buyer",
        name="Manual submission",
        actions=["convert", "order", "submit"],
        automate=True,
        manualOnly=["submit"],
    )
    send(client, "person", id=staff, policy=policy)
    assert client.post("/api/auth/login", json=login).is_success
    assert workflow(client, "draft purchase orders then submit them").status_code == 403
    assert (
        client.post(
            "/api/assist/recipes", json={"name": "Submission", "instruction": "Submit draft orders"}
        ).status_code
        == 403
    )
    plan = workflow(client, "draft purchase orders").json()
    assert confirm(client, plan).is_success
    order = next(o for o in client.get("/api/workspace").json()["state"]["orders"] if o.get("source") == ref)
    assert mutation(client, "submit", dict(id=order["id"])).is_success


def test_reasons_and_pauses():
    from lubriflow.routines import parse, plan, Instruction
    from lubriflow.domain import RuleError
    import pytest

    assert parse('release reservation RES-000012 because "Cancelled order"')[0][2] == "RES-000012"
    for text in (
        "close rfq RFQ-000003",
        "cancel payment proposal PP-000001",
        "release production order RES-000012",
        "queue those invitations",
        "draft purchase orders then queue those invitations",
    ):
        with pytest.raises(RuleError):
            parse(text)
    for channel, phrase in [
        ("finance", "Match supplier invoices"),
        ("delivery", "Queue supplier reminders"),
        ("routines", "Draft RFQs"),
    ]:
        with pytest.raises(RuleError, match="paused"):
            plan(
                dict(settings=dict(pausedWorkflows=[channel])),
                dict(role="admin"),
                Instruction(instruction=phrase, revision=0),
                "test",
            )


def test_every_collection_has_field_projection():
    from types import SimpleNamespace
    from lubriflow.visibility import MODULES, FIELDS, project
    from lubriflow.domain import COLLECTIONS

    assert MODULES == set(COLLECTIONS)
    sample = dict(
        id="target",
        warehouse="A",
        branch="DXB",
        price=10,
        amount=9,
        recipient="hidden",
        email="private",
        token="secret",
        body="internal",
        lines=[dict(item="one", price=9, internal="hidden")],
        entries=[dict(ledger="L", debit=9)],
        source=dict(id="forbidden"),
    )
    state = {k: [sample, dict(sample, id="other", warehouse="B", branch="AUH")] for k in MODULES}
    state["settings"] = {"company": "Demo", "password": "secret"}
    for scope, location in [("warehouse", "A"), ("branch", "DXB")]:
        user = SimpleNamespace(
            id="staff",
            custom=[],
            access=dict(
                scope=scope,
                location=location,
                fields=list(FIELDS),
                modules=list(MODULES),
                hidden={k: ["amounts"] for k in MODULES},
            ),
        )
        data = project(None, user, state)
        for k in MODULES:
            rows = data["records"][k]
            assert [row["id"] for row in rows] == ["target"]
            assert rows[0]["lines"] == [{"item": "one"}]
            assert all(
                col not in rows[0]
                for col in ("source", "price", "amount", "recipient", "email", "token", "body")
            )
        assert data["records"]["journal"][0]["entries"] == [{"ledger": "L"}]
        assert "password" not in data["settings"]


def test_phrases_preserve_reason_and_target():
    from lubriflow.routines import parse

    tasks = parse(
        'Please close RFQ RFQ-000012 because "Owner DXB" THEN queue supplier reminders for supplier "Dune Packaging"'
    )
    assert tasks[0][3] == "Owner DXB"
    assert tasks[1] == ("followups", "queueSupplierMessage", "", "dune packaging")


def test_authorized_changes(client):
    _, item, po = setup_order(client)
    pr = mutation(client, "requisition", dict(lines=[dict(item=item, qty=2, price=5)])).json()["result"]["id"]
    instruction = f'Change {pr} {item} quantity to 7 because "Forecast" then reschedule {po} to 2035-03-21 because "New ETA"'
    response = workflow(client, instruction)
    assert response.is_success, response.text
    plan = response.json()
    assert plan["steps"][0]["effects"][0]["before"] == 2
    assert client.get("/api/workspace").json()["state"]["requisitions"][0]["lines"][0]["qty"] == 2
    assert confirm(client, plan).is_success
    assert confirm(client, plan).is_success
    state = client.get("/api/workspace").json()["state"]
    assert state["requisitions"][0]["lines"][0]["qty"] == 7
    assert state["orders"][0]["due"] == "2035-03-21"
    assert len(state["orders"][0]["changeLog"]) == 1
    assert mutation(client, "submit", dict(id=po)).is_success
    assert workflow(client, f'Reschedule {po} to 2036-01-01 because "Revision"').status_code == 400


def test_scoped_changes_and_csv(client):
    _, item, _ = setup_order(client)
    employee, login = account(client, "requester")
    role = send(
        client,
        "policy",
        name="Writer",
        base="requester",
        scope="own",
        modules=["requisitions"],
        fields=["lines"],
        actions=["requisition", "adjustRequest"],
        exports=["requisitions"],
    )
    send(client, "person", id=employee, policy=role)
    assert client.post("/api/auth/login", json=login).is_success
    pr = mutation(client, "requisition", dict(lines=[dict(item=item, qty=2)])).json()["result"]["id"]
    assert (
        mutation(
            client, "adjustRequest", dict(id=pr, item=item, qty=3, reason="Additional unit", price=9)
        ).status_code
        == 400
    )
    changed = mutation(client, "adjustRequest", dict(id=pr, item=item, qty=3, reason="Additional unit"))
    assert changed.is_success and "price" not in changed.text
    rev = changed.json()["revision"]
    assert client.get(f"/api/export?key=items&revision={rev}").status_code == 403
    out = client.get(f"/api/export?key=requisitions&revision={rev}")
    assert out.json()["rows"][0]["id"] == pr and "price" not in out.text
    assert client.get(f"/api/export?key=requisitions&revision={rev - 1}").status_code == 400


def test_report_and_download_independent(client):
    employee, login = account(client, "finance")
    role = send(
        client,
        "policy",
        name="Analyst",
        base="finance",
        exports=["report.trial"],
        blockReports=["tax", "inventory", "cash"],
    )
    send(client, "person", id=employee, policy=role)
    assert client.post("/api/auth/login", json=login).is_success
    rev = client.get("/api/workspace").json()["revision"]
    assert client.get("/api/finance").is_success
    for path in ("uae-vat/reconciliation", "inventory-report", "assist/cash", "stock-trace"):
        assert client.get("/api/" + path).status_code == 403
    assert client.get(f"/api/export?key=report.trial&revision={rev}").is_success
    assert client.get(f"/api/export?key=report.ageing&revision={rev}").status_code == 403


def test_bill_due_date_stops_after_matching(client):
    _, item, po = setup_order(client)
    for action in ("submit", "approve", "dispatch"):
        assert mutation(client, action, dict(id=po)).is_success
    lines = [dict(item=item, qty=10, price=5)]
    assert mutation(client, "receipt", dict(po=po, lines=lines)).is_success
    bill = mutation(client, "invoice", dict(po=po, number="D-1", lines=lines, amount=52.5, tax=5)).json()[
        "result"
    ]["id"]
    response = workflow(
        client, f'Change due date for {bill} to 2034-01-04 because "Revised terms" then match {bill}'
    )
    assert response.is_success, response.text
    assert confirm(client, response.json()).is_success
    doc = client.get("/api/workspace").json()["state"]["invoices"][0]
    assert doc["due"] == "2034-01-04" and doc["status"] == "Matched" and doc["amount"] == 52.5
    assert (
        mutation(client, "changeBillDue", dict(id=bill, due="2034-01-07", reason="Late")).status_code == 400
    )


def test_disallowed_export_configuration(client):
    send(
        client,
        "policy",
        400,
        name="Private",
        base="buyer",
        scope="own",
        modules=["orders"],
        exports=["invoices"],
    )
    send(client, "policy", 400, name="Accounting", base="buyer", exports=["report.trial"])
    send(
        client,
        "policy",
        400,
        name="Invalid",
        base="finance",
        exports=["report.trial"],
        blockReports=["finance"],
    )
