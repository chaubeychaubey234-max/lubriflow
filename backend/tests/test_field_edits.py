from test_api import mutation, setup_order
from test_team import send, account
from test_routines import workflow, confirm

pytest_plugins = ["test_api"]


def test_confirmed_batch(client):
    supplier, item, po = setup_order(client)
    phrase = f'Set item category on {item} to "Packaging" because "Catalogue cleanup" then change supplier lead days for {supplier} to 12 because "New timing" then update order note {po} to "Call before delivery" because "Access"'
    r = workflow(client, phrase)
    assert r.is_success, r.text
    plan = r.json()
    assert len(plan["steps"]) == 3
    assert plan["steps"][0]["effects"][0]["after"] == "Packaging"
    assert not client.get("/api/workspace").json()["state"]["items"][0]["category"]
    assert confirm(client, plan).is_success
    assert confirm(client, plan).is_success
    state = client.get("/api/workspace").json()["state"]
    assert len(state["items"][0]["changeLog"]) == 1
    assert state["suppliers"][0]["leadDays"] == 12
    assert state["orders"][0]["note"] == "Call before delivery"
    assert (
        workflow(
            client,
            f'Set reorder point {item} to 3 because "Forecast" then change target stock {item} to 2 because "Forecast"',
        ).status_code
        == 400
    )
    assert client.get("/api/workspace").json()["state"]["items"][0]["reorder"] == 0


def test_private_edits(client):
    _, item, po = setup_order(client)
    person, login = account(client, "buyer")
    role = send(
        client,
        "policy",
        base="buyer",
        scope="warehouse",
        location="WH-MAIN",
        name="Dispatch",
        modules=["orders"],
        fields=["notes", "references"],
        actions=["draftNote", "draftReference"],
        manualOnly=["draftReference"],
        automate=True,
    )
    send(client, "person", id=person, policy=role)
    assert client.post("/api/auth/login", json=login).is_success
    for phrase in (
        "submit draft orders",
        f'set item category {item} to "Tools" because "Fix"',
        f'set order reference {po} to "Docs" because "Client"',
    ):
        assert workflow(client, phrase).status_code == 403
    r = workflow(client, f'set order note {po} to "Instructions" because "Test"')
    assert r.is_success, r.text
    assert "price" not in r.text and "supplierAddress" not in r.text
    assert confirm(client, r.json()).is_success
    assert mutation(client, "draftReference", dict(id=po, value="123", reason="Update")).is_success
    assert (
        mutation(
            client, "draftNote", dict(id=po, value="Attempt", reason="Test", supplier="fake")
        ).status_code
        == 400
    )
    assert (
        mutation(client, "draftNote", dict(id="PO-999999", value="Attempt", reason="Test")).status_code == 403
    )
    assert client.get("/api/assist/recipes").status_code == 403


def test_off_scope_and_locked(client):
    _, _, po = setup_order(client)
    assert mutation(client, "submit", dict(id=po)).is_success
    assert mutation(client, "draftNote", dict(id=po, value="Late", reason="Late edit")).status_code == 400
    assert (
        workflow(client, 'Change counted quantity COUNT-000001 to 2 because "Physical check"').status_code
        == 403
    )
    assert (
        workflow(client, 'Set supplier bank details SUP-000001 to "new bank" because "request"').status_code
        == 400
    )
    send(
        client,
        "policy",
        400,
        base="buyer",
        name="Hidden",
        scope="company",
        modules=["orders"],
        fields=["notes"],
        hidden={"orders": ["notes"]},
        actions=["draftNote"],
    )
    staff, login = account(client, "buyer")
    policy = send(
        client,
        "policy",
        name="Other",
        base="buyer",
        scope="warehouse",
        location="WH-OTHER",
        modules=["orders"],
        fields=["notes"],
        actions=["draftNote"],
        automate=True,
    )
    send(client, "person", id=staff, policy=policy)
    assert client.post("/api/auth/login", json=login).is_success
    assert workflow(client, f'Change order note {po} to "New" because "Testing"').status_code == 403


def test_new_request(client):
    supplier, item, _ = setup_order(client)
    second = mutation(
        client, "item", dict(name="Mailer", unit="ea", supplier=supplier, price=2, target=10)
    ).json()["result"]["id"]
    r = workflow(client, f'Please request 4 units of "Test item" and 6 {second}')
    assert r.is_success, r.text
    assert not client.get("/api/workspace").json()["state"]["requisitions"]
    assert confirm(client, r.json()).is_success
    request = client.get("/api/workspace").json()["state"]["requisitions"][0]
    assert request["status"] == "Pending"
    assert [(line["item"], line["qty"], line["price"]) for line in request["lines"]] == [
        (item, 4, 5),
        (second, 6, 2),
    ]
    assert workflow(client, 'اطلب ٣ "Mailer"').is_success
    for phrase in (
        'Request 4 "unknown"',
        f'Request 2 {item} and 4 "Test item"',
        f"Request 1 {item} under AED 3",
        f"Request 2 {item} then approve it",
    ):
        assert workflow(client, phrase).status_code == 400


def test_draft_line_totals_and_permission(client):
    _, item, po = setup_order(client)
    phrase = f'Change order quantity on {po} item {item} to 4 because "Revised need" then set order price on {po} item {item} to 12.50 because "Negotiated" then submit {po}'
    r = workflow(client, phrase)
    assert r.is_success, r.text
    assert r.json()["steps"][1]["effects"][0]["total"] == 52.5
    assert confirm(client, r.json()).is_success
    order = client.get("/api/workspace").json()["state"]["orders"][0]
    assert order["status"] == "Pending approval" and order["lines"][0]["qty"] == 4
    assert workflow(client, phrase).status_code == 400
    send(
        client,
        "policy",
        400,
        name="No prices",
        base="buyer",
        scope="company",
        modules=["orders"],
        fields=["lines"],
        actions=["draftOrderPrice"],
    )


def test_real_rfq_and_production_edits(client):
    from lubriflow.domain import today

    supplier, item, _ = setup_order(client)
    ref = mutation(
        client, "createRFQ", dict(supplier=supplier, due=today(), lines=[dict(item=item, qty=2)])
    ).json()["result"]["id"]
    r = workflow(
        client,
        f'Set rfq deadline on {ref} to 2035-10-01 because "Review" then close rfq {ref} because "Cancelled"',
    )
    assert r.is_success, r.text
    assert confirm(client, r.json()).is_success
    assert mutation(client, "settings", dict(modules=dict(manufacturing=True))).is_success
    output = mutation(
        client, "item", dict(name="Kit", unit="ea", supplier=supplier, price=0, target=10)
    ).json()["result"]["id"]
    bom = mutation(
        client, "bom", dict(name="Build", output=output, outputQty=1, lines=[dict(item=item, qty=2)])
    ).json()["result"]["id"]
    prod = mutation(client, "productionOrder", dict(bom=bom, qty=2)).json()["result"]["id"]
    r = workflow(
        client,
        f'Set production quantity on {prod} to 5 because "New requirement" then release production {prod}',
    )
    assert r.is_success, r.text
    assert confirm(client, r.json()).is_success
    state = client.get("/api/workspace").json()["state"]
    assert state["productionOrders"][0]["lines"][0]["qty"] == 10
    assert state["productionOrders"][0]["status"] == "Released"


def test_correction_control(client):
    _, item, po = setup_order(client)
    person, login = account(client, "buyer")
    role = send(
        client,
        "policy",
        base="buyer",
        scope="warehouse",
        location="WH-MAIN",
        name="Review",
        modules=["orders"],
        fields=["notes"],
        actions=["requestCorrection"],
    )
    send(client, "person", id=person, policy=role)
    admin = dict(client.cookies)
    assert client.post("/api/auth/login", json=login).is_success
    current = client.get("/api/workspace").json()
    body = dict(
        collection="orders",
        target=po,
        revision=current["revision"],
        action="Request",
        note="Please review quantity",
    )

    def submit(**overrides):
        return client.post("/api/corrections", json={**body, **overrides})

    assert submit(collection="items", target=item).status_code == 403
    assert submit(revision=-1).status_code == 409
    res = submit()
    assert res.is_success, res.text
    key = res.json()["id"]
    assert submit().status_code == 400
    assert submit(ticket=key, action="Resolved").status_code == 400
    assert client.get("/api/corrections").json()["groups"] == ["orders"]
    client.cookies.clear()
    client.cookies.update(admin)
    assert submit(ticket=key, action="Resolved", note="Reviewed with buying").is_success
    assert submit(ticket=key, action="Declined").status_code == 400
    assert client.get("/api/corrections").json()["tickets"][0]["status"] == "Resolved"
    assert client.get("/api/workspace").json()["revision"] == body["revision"]
    own = submit().json()["id"]
    assert submit(ticket=own, action="Resolved").status_code == 400
    assert submit(ticket=own, action="Withdrawn").is_success


def test_arabic_request(client):
    _, item, _ = setup_order(client)
    preview = workflow(client, f"اطلب 3 {item}")
    assert preview.is_success, preview.text
    assert confirm(client, preview.json()).is_success
    assert client.get("/api/workspace").json()["state"]["requisitions"][0]["lines"][0]["qty"] == 3


def test_conversation(client):
    supplier, item, po = setup_order(client)
    phrase = "Could you please change the category of Test item to Packaging because stock audit and set its item lead time to 9 days because delivery delays?"
    r = workflow(client, phrase)
    assert r.is_success, r.text
    assert [x["data"]["id"] for x in r.json()["steps"]] == [item, item]
    assert confirm(client, r.json()).is_success
    state = client.get("/api/workspace").json()["state"]
    assert state["items"][0]["leadDays"] == 9 and state["items"][0]["category"] == "Packaging"
    for sentence in [
        "We need 5 Test item",
        "لو سمحت نحتاج ٣ Test item",
        f"Change the delivery date of {po} to tomorrow because traffic",
        f"غير فئة الصنف {item} إلى مواد بسبب التصنيف",
    ]:
        result = workflow(client, sentence)
        assert result.is_success, result.text
    assert workflow(client, "Set its category to Unknown because review").status_code == 400
    assert workflow(client, phrase + " then approve it").status_code == 400
    duplicate = mutation(
        client, "item", dict(name="Test item", unit="kg", supplier=supplier, price=2, target=10)
    )
    if duplicate.is_success:
        assert workflow(client, phrase).status_code == 400
        assert workflow(client, "We need 2 Test item").status_code == 400


def test_extra_edit_controls(client):
    supplier, item, po = setup_order(client)
    assert (
        workflow(
            client, f'Change supplier address on {supplier} to "New office" because "Relocation"'
        ).status_code
        == 403
    )
    assert mutation(
        client, "supplierAddress", dict(id=supplier, value="New office", reason="Relocation")
    ).is_success
    r = workflow(
        client,
        f'Set order line description on {po} item {item} to "Case and then label" because "Packaging update"',
    )
    assert r.is_success, r.text
    assert confirm(client, r.json()).is_success
    doc = client.get("/api/workspace").json()["state"]["orders"][0]
    assert doc["lines"][0]["description"] == "Case and then label"
    assert mutation(client, "submit", dict(id=po)).is_success
    assert (
        mutation(
            client, "draftDeliveryAddress", dict(id=po, value="New office", reason="Relocation")
        ).status_code
        == 400
    )


def test_ticket_revision(client):
    _, item, _ = setup_order(client)
    url = "/api/corrections"
    body = dict(
        collection="items",
        target=item,
        revision=client.get("/api/workspace").json()["revision"],
        action="Request",
        note="Original request",
    )
    key = client.post(url, json=body).json()["id"]
    body.update(ticket=key, action="Revise", note="Amended request")
    assert client.post(url, json=body).is_success
    assert client.post(url, json={**body, "action": "Withdrawn"}).status_code == 400
    t = client.get(url).json()["tickets"][0]
    assert t["note"] == "Amended request" and t["history"][0]["note"] == "Original request"
    assert client.post(url, json={**body, "action": "Withdrawn", "version": 1}).is_success


def test_personal_annotation(client):
    _, _, po = setup_order(client)
    _, login = account(client, "buyer")
    original = dict(client.cookies)
    assert client.post("/api/auth/login", json=login).is_success
    url = "/api/corrections"
    body = dict(
        collection="orders",
        target=po,
        revision=client.get("/api/workspace").json()["revision"],
        action="Note",
        note="My own follow-up",
    )
    key = client.post(url, json=body).json()["id"]
    body.update(ticket=key, note="Revised follow-up")
    assert client.post(url, json=body).is_success
    assert client.post(url, json=body).status_code == 400
    client.cookies.clear()
    client.cookies.update(original)
    assert client.get(url).json()["tickets"] == []
    assert client.post(url, json={**body, "version": 1}).status_code == 400


def test_edit_personal_routine(client):
    url = "/api/assist/recipes"
    row = client.post(url, json=dict(name="Orders", instruction="Draft purchase orders")).json()[0]
    assert client.post(url, json=dict(schedule=row["id"], daily=True)).is_success
    data = dict(replace=row["id"], name="Quotations", instruction="Draft RFQs")
    revised = client.post(url, json=data).json()[0]
    assert revised["version"] == 1 and revised["name"] == "Quotations" and not revised["daily"]
    assert client.post(url, json=data).status_code == 400
    assert client.post(url, json=dict(remove=row["id"])).status_code == 400
    assert client.post(url, json=dict(schedule=row["id"], version=1, daily=True)).is_success
    assert client.post(url, json=dict(remove=row["id"], version=1)).json() == []


def test_unsupported_qualifier(client):
    _, item, _ = setup_order(client)
    for suffix in ("and approve payment", "only if approved", "unless delayed"):
        assert (
            workflow(client, f"Set category of {item} to Supplies because audit {suffix}").status_code == 400
        )


def test_bilingual_edit_phrases():
    from lubriflow.field_edits import ARABIC, RULES
    from lubriflow.routines import parse

    assert RULES.keys() == ARABIC.keys()
    for action, rule in RULES.items():
        if rule.manual:
            continue
        target = "PO-000001" + (" item ITM-000001" if rule.kind.startswith("line") else "")
        for phrase in (
            f'Set {rule.label} on {target} to "3" because "Updated"',
            f'عدّل {ARABIC[action]} {target} إلى "3" بسبب "تحديث"',
        ):
            assert parse(phrase)[0][1] == action, action
