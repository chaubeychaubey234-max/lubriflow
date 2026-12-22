from datetime import timedelta
from time import perf_counter

import pytest
from lubriflow.agent_goals import Goal, interpret
from lubriflow.agent_language import clauses, normalize
from lubriflow.agent_model import validate_suggestion
from lubriflow.assist import proposals, stock_id
from lubriflow.db import Session
from lubriflow.domain import RuleError, act, empty
from lubriflow.models import AssistPlan, now
from test_agent_orders import preview

pytest_plugins = ["test_api"]


@pytest.mark.parametrize(
    "request_text,tasks",
    [
        ("Draft POs for PR-000001", [("submit", ["PR-000001"]), ("dispatch", [])]),
        ("Draft POs for PR-000001", [("submit", ["PR-000001"])]),
        ("Send approved POs to Atlas", [("dispatch", [])]),
        (
            "Draft POs for PR-000001; create RFQs for PR-000002",
            [("draft", ["PR-000002"]), ("source", ["PR-000001"])],
        ),
        ("Draft POs and do not send approved POs", [("draft", []), ("dispatch", [])]),
        ("Send approved POs by email only", [("dispatch", [])]),
        ("Send approved POs if under AED 500", [("dispatch", [])]),
        ("Draft POs except Atlas", [("draft", [])]),
        ("Draft POs ثم لا ترسل", [("draft", [])]),
        ("Draft POs for PR-000001", [("draft", [])]),
    ],
)
def test_scope_must_survive(request_text, tasks):
    with pytest.raises(RuleError):
        validate_suggestion(request_text, dict(tasks=[dict(action=a, ids=b) for a, b in tasks]))


@pytest.mark.parametrize("text", ["Award quote and submit", "اعتمد عرض السعر وأرسل للموافقة"])
@pytest.mark.parametrize("inline", [True, False])
def test_award(text, inline):
    parts = clauses(text + (" RFQ-٠٠٠٠٠١" if inline else ""))
    assert len(parts) == 1
    assert interpret(Goal(instruction=normalize(parts[0]), references=[] if inline else ["RFQ-000001"])) == (
        "award",
        ["RFQ-000001"],
        False,
    )


def test_active_job_survives_30(client):
    url = preview(client)
    job = client.post(url + "/delegate", json={}).json()
    with Session.begin() as db:
        p = db.get(AssistPlan, job["id"])
        p.receipt = dict(
            p.receipt, status="Waiting for approval", deadline=(now() + timedelta(days=1)).isoformat()
        )
        for i in range(30):
            db.add(
                AssistPlan(
                    tenant_id=p.tenant_id,
                    user_id=p.user_id,
                    revision=p.revision,
                    expires=now() + timedelta(hours=1),
                    steps=p.steps,
                    receipt=dict(
                        id=str(i), confirmedAt=now().isoformat(), status="Completed", records=["PO-" + str(i)]
                    ),
                )
            )
    one, two = [client.get(f"/api/assist/orders?page={page}").json() for page in (0, 1)]
    assert one["active"] == two["active"] and one["active"][0]["id"] == job["id"]
    assert len({r["id"] for r in one["history"] + two["history"]}) == 30
    assert client.post(url + "/cancel", json={}).json()["status"] == "Cancelled"


@pytest.mark.parametrize("size", [0, 1, 6, 10, 11, 25, 26, 100, 1000, 10000])
def test_stock_scale(size):
    s = empty("fixture")
    u = dict(role="admin", id="test", name="Test")
    vendor = act(s, "supplier", dict(name="Vendor"), u)["id"]
    act(s, "approveSupplier", dict(id=vendor, approved=True), u)
    act(s, "item", dict(name="Sample", unit="pcs", price=5, supplier=vendor, reorder=10, target=15), u)
    s["items"] = [dict(s["items"][0], id=f"ITEM-{i:06d}") for i in reversed(range(size))]
    s["settings"]["reorderMethod"] = "forecast"
    start = perf_counter()
    ids = [stock_id(p) for p in proposals(s, "replenish", u)]
    print("threshold", size, round(1000 * (perf_counter() - start), 2), "ms")
    assert len(set(ids)) == len(ids) == size and ids == sorted(ids)
    s["requisitions"] = [dict(status="Pending", lines=[dict(item=x) for x in ids[:10]])]
    assert [stock_id(p) for p in proposals(s, "replenish", u)] == ids[10:]
    assert s["settings"]["reorderMethod"] == "forecast"


def test_supervision(client):
    url = preview(client)
    dashboard = client.get("/api/control").json()
    assert dashboard["channels"]["delegated"]
    alert = next(r for r in dashboard["rows"] if r["code"] == "stock")
    body = dict(action="ack", reference=alert["id"], revision=dashboard["revision"])
    assert client.post("/api/control", json=body).json()["saved"]
    assert not client.post("/api/control", json=body).json()["saved"]
    assert alert["id"] not in [r["id"] for r in client.get("/api/control?unread=true").json()["rows"]]
    body.update(action="pause", reference="delegated", note="Test review")
    assert client.post("/api/control", json=body).is_success
    assert client.post(url + "/delegate", json={}).status_code == 409
    assert client.post("/api/control", json=body).status_code == 409
    view = client.get("/api/control").json()
    assert not view["channels"]["delegated"] and view["events"][0]["action"] == "pause"
    assert client.post("/api/control", json=dict(body, action="resume", revision=view["revision"])).is_success
    assert client.get("/api/control").json()["channels"]["delegated"]


def test_large_inventory_api(client):
    from test_api import mutation
    from lubriflow.repository import load, save, tenant_lock
    from lubriflow.models import User

    supplier = mutation(client, "supplier", {"name": "Stock vendor"}).json()["result"]["id"]
    assert mutation(client, "approveSupplier", dict(id=supplier, approved=True)).is_success
    assert mutation(
        client, "item", dict(name="Sample", supplier=supplier, price=2, unit="pcs", reorder=10, target=15)
    ).is_success
    with Session.begin() as db:
        tenant = tenant_lock(db, db.get(User, client.get("/api/workspace").json()["actor"]["id"]).tenant_id)
        state = load(db, tenant)
        state["items"] = [
            dict(state["items"][0], id=f"ITM-{i:06d}", sku=f"SKU{i}", name=f"Part {i}") for i in range(101)
        ]
        save(db, tenant, state)
    goal = client.post("/api/assist/goals/preview", json=dict(instruction="Handle shortages")).json()
    assert (goal["eligible"], goal["selected"], goal["remaining"]) == (101, 10, 91)
    routine = client.post("/api/assist/plans", json=dict(task="routine", routine=["replenish"])).json()
    assert routine["remaining"] == 95
    selected = dict(task="replenish", itemIds=["ITM-000088", "ITM-000099"])
    scoped = client.post("/api/assist/plans", json=selected).json()
    assert (scoped["eligible"], scoped["selected"], scoped["remaining"]) == (101, 2, 99)
    subset = client.post(
        "/api/assist/plans", json=dict(selected, selected=[scoped["steps"][1]["token"]])
    ).json()
    assert subset["remaining"] == 100
    (chosen,) = subset["steps"]
    # Numbering restarts at the next free PR when an earlier line is removed.
    for key in ("token", "action", "data"):
        assert chosen[key] == scoped["steps"][1][key]
    assert chosen["effects"][0]["id"] == scoped["steps"][0]["effects"][0]["id"]
    seen = set()
    for remaining in [76, 51, 26, 1, 0]:
        plan = client.post("/api/assist/plans", json=dict(task="replenish")).json()
        assert plan["remaining"] == remaining
        batch = {step["data"]["lines"][0]["item"] for step in plan["steps"]}
        assert not seen.intersection(batch)
        seen.update(batch)
        assert client.post("/api/assist/plans/" + plan["id"] + "/confirm", json={}).is_success
    assert len(seen) == 101
    assert client.get("/api/assist/stock").json()["counts"]["requisitions"] == 101


def test_mail_backfill(monkeypatch):
    from types import SimpleNamespace
    from lubriflow import agent_mail

    monkeypatch.setattr(
        agent_mail,
        "settings",
        lambda: SimpleNamespace(
            quote_mail_company="fixture",
            quote_mail_host="invalid",
            quote_mail_user="test",
            quote_mail_password="test",
        ),
    )

    class Box:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def login(self, *args):
            pass

        def select(self, *args, readonly):
            assert readonly
            return "OK", []

        def response(self, *args):
            return "OK", [b"1"]

        def uid(self, op, *args):
            if op == "search":
                return "OK", [b"1 2 3 4 5 6 7 8 9 10 11 12"]
            return "OK", [(b"", str(args[0]).encode())]

    monkeypatch.setattr(agent_mail.imaplib, "IMAP4_SSL", lambda *a, **k: Box())
    progress = {"epoch": 1, "cursor": 12}
    first = agent_mail.read_inbox("fixture", progress)
    assert [n for n, _ in first] == list(range(1, 11))
    progress["cursor"] = 10
    assert [n for n, _ in agent_mail.read_inbox("fixture", progress)] == [11, 12]


def test_all_bilingual_shortcuts():
    import re
    from pathlib import Path

    app = Path(__file__).resolve().parents[2] / "frontend/app"
    labels = re.findall(r'"([^"]+)"', (app / "agent-examples.ts").read_text())
    dynamic = re.findall(r'"([^"]+)" \+ sample.id', (app / "assist-panel.tsx").read_text())
    labels.extend(label + "ITEM-000001" for label in dynamic)
    actions = [
        "replenish",
        "forecast",
        "rfqSend",
        "source",
        "invite",
        "remind",
        "draft",
        "submit",
        "submit",
        "award",
        "dispatch",
        "ack",
        "chase",
        "itemRequest",
    ]
    assert len(labels) == 28
    for index, action in enumerate(actions):
        pair = []
        for command in labels[index * 2 : index * 2 + 2]:
            (part,) = clauses(command)
            refs = ["RFQ-000001"] if action == "award" else []
            result = interpret(Goal(instruction=normalize(part), references=refs))
            assert result and result[0] == action, (command, result)
            pair.append(result)
        assert pair[0] == pair[1]


@pytest.mark.parametrize("reason", ["automation_paused", "approval_rejected", "preview_expired"])
def test_worker_recovery(client, reason):
    from test_agent_goals import setup, delegate, plan, wake
    from test_api import mutation
    from lubriflow.assist import order_once

    if reason == "preview_expired":
        job = client.post(preview(client) + "/delegate", json={}).json()
        with Session.begin() as db:
            db.get(AssistPlan, job["id"]).expires = now() - timedelta(seconds=1)
        assert order_once()
    else:
        ref = setup(client)
        job = delegate(client, plan(client, "Create and submit POs and send after approval for " + ref))
        assert job["waitingSince"] and job["startedAt"]
        if reason == "automation_paused":
            response = client.post(
                "/api/control",
                json=dict(
                    action="pause",
                    reference="delegated",
                    revision=client.get("/api/control").json()["revision"],
                    note="Pause test",
                ),
            )
        else:
            response = mutation(client, "reject", dict(id=job["orders"][0], reason="Decline"))
        assert response.is_success
        wake(job)
    result = client.get("/api/assist/orders").json()["jobs"][0]
    assert result["status"] == "Review required" and result["recovery"]["code"] == reason
    assert result["startedAt"] <= result["lastCheckedAt"] <= result["finishedAt"]
    stats = client.get("/api/control").json()["stats"]
    assert stats["blocked"] == stats["timedJobs"] == 1 and stats["meanElapsedSeconds"] >= 0
    assert stats["failed"] == 0 and stats["lastSuccess"] is None
    assert not client.get("/api/workspace").json()["state"]["communications"]


def test_mixed_results(client):
    from test_agent_goals import setup, delegate, plan
    from test_api import mutation

    ref = setup(client)
    another = delegate(client, plan(client, "Buy 10 Labels"))["records"][0]
    assert mutation(client, "approvePR", dict(id=another)).is_success
    body = plan(client, f"Draft POs for {ref}, then create RFQs for {another}")
    job = delegate(client, body)
    assert {row["collection"] for row in job["updates"]} == {"orders", "rfqs"}
    assert {row["id"] for row in job["updates"]} == set(job["records"])
    assert (
        client.post("/api/assist/orders/" + job["id"] + "/delegate", json={}).json()["status"] == "Completed"
    )
