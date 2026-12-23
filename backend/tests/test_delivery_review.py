from datetime import timedelta
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from lubriflow.db import Session
from lubriflow.delivery_review import PreviewRequest, delivery_turn
from lubriflow.domain import RuleError
from lubriflow.models import User, now
from lubriflow.repository import load, save, tenant_lock
from test_agent_goals import setup, plan, delegate, wake
from test_api import mutation

pytest_plugins = ["test_api"]


@pytest.mark.parametrize(
    "bad",
    [
        "stale",
        "company",
        "empty",
        "duplicate",
        "different supplier",
        "paid",
        "unknown",
        "unrelated",
        "missing supplier",
        "ambiguous",
    ],
)
def test_guard(bad):
    tenant = SimpleNamespace(id="test", revision=10)
    state = dict(
        suppliers=[dict(id="a", name="Atlas"), dict(id="b", name="Other")],
        orders=[
            dict(id="PO-000001", supplier="a", status="Issued", due="2001-01-01"),
            dict(id="PO-000002", supplier="b", status="Issued", due="2001-01-01"),
        ],
    )
    ctx = dict(company="test", revision=10, selected=["PO-000001"], supplier="a")
    text = "Remind them"
    if bad == "stale":
        ctx["revision"] = 9
    if bad == "company":
        ctx["company"] = "other"
    if bad == "empty":
        ctx["selected"] = []
    if bad == "duplicate":
        ctx["selected"] *= 2
    if bad == "different supplier":
        ctx["selected"] = ["PO-000002"]
    if bad == "paid":
        state["orders"][0]["status"] = "Closed"
    if bad == "unknown":
        ctx["selected"] = ["PO-000008"]
    if bad == "unrelated":
        text = "Pay this supplier"
    if bad == "missing supplier":
        text = "Only from Unknown"
    if bad == "ambiguous":
        text = "Only from Atlas"
        state["suppliers"][1]["name"] = "Atlas"
    with pytest.raises(HTTPException if bad in {"company", "stale"} else RuleError):
        delivery_turn(PreviewRequest(instruction=text, deliveries=ctx), state, tenant)


@pytest.mark.parametrize(
    "commands",
    [
        ("Which orders are late?", "Only from Supplier", "Remind them"),
        ("اعرض أوامر الشراء المتأخرة", "فقط من Supplier", "ذكرهم"),
    ],
)
def test_confirm_delivery(client, commands):
    ref = setup(client)
    job = delegate(client, plan(client, "Create and submit POs and send after approval for " + ref))
    po = job["orders"][0]
    assert mutation(client, "approve", dict(id=po)).is_success
    wake(job)
    actor = client.get("/api/workspace").json()["actor"]
    with Session.begin() as db:
        company = tenant_lock(db, db.get(User, actor["id"]).tenant_id)
        state = load(db, company)
        state["orders"][0].update(status="Issued", due=(now() - timedelta(days=5)).date().isoformat())
        state["communications"][0].update(
            status="Accepted", acceptedAt=(now() - timedelta(days=15)).isoformat()
        )
        save(db, company, state)

    def turn(text, scope=None):
        r = client.post("/api/assist/goals/preview", json=dict(instruction=text, deliveries=scope))
        assert r.is_success, r.text
        return r.json()

    scope = turn(commands[0])["deliveries"]
    assert [row["id"] for row in scope.pop("rows")] == [po]
    scope = turn(commands[1], scope)["deliveries"]
    assert scope.pop("rows")[0]["supplier"] == scope["supplier"]
    scope["selected"] = [po]
    preview = turn(commands[2], scope)
    assert len(preview["steps"]) == 1 and preview["steps"][0]["data"]["source"] == po
    assert len(client.get("/api/workspace").json()["state"]["communications"]) == 1
    assert delegate(client, preview)["status"] == "Outbox"
    assert client.post("/api/assist/orders/" + preview["id"] + "/delegate", json={}).is_success
    messages = client.get("/api/workspace").json()["state"]["communications"]
    assert [(m["source"], m["status"]) for m in messages if m["purpose"] == "deliveryChase"] == [
        (po, "Queued")
    ]
    assert (
        client.post(
            "/api/assist/goals/preview", json=dict(instruction=commands[2], deliveries=scope)
        ).status_code
        == 409
    )
