from uuid import uuid4
from test_api import setup_order, mutation

pytest_plugins = ["test_api"]


def send(client, action, code=200, **data):
    version = client.get("/api/team/clock").json()["version"]
    response = client.post("/api/team", json=dict(version=version, action=action, **data))
    assert response.status_code == code, response.text
    return response.json().get("id")


def account(client, role, **fields):
    credentials = dict(email=str(uuid4()) + "@example.test", password=str(uuid4()))
    r = client.post("/api/users", json=dict(name=role, role=role, **credentials, **fields))
    assert r.is_success, r.text
    return r.json()["id"], credentials


def test_hierarchy_permissions_and_threads(client):
    _, _, po = setup_order(client)
    buyer, login = account(client, "buyer")
    me = client.get("/api/team").json()["me"]
    dept = send(client, "department", name="Buying")
    send(client, "department", 400, id=dept, name="Buying", parent=dept)
    send(client, "policy", 400, name="Invalid", base="buyer", actions=["pay"])
    policy = send(client, "policy", base="buyer", name="Junior", actions=["comment"])
    send(client, "person", id=buyer, manager=me, policy=policy, department=dept)
    send(client, "person", 400, id=me, manager=buyer)
    send(client, "task", 400, collection="orders", target=po, owner="missing", note="Review")
    task = send(client, "task", collection="orders", target=po, owner=buyer, note="Review")
    assert (
        client.post("/api/team", json=dict(action="reply", id=task, version=0, note="Stale")).status_code
        == 409
    )
    assert client.post("/api/auth/login", json=login).is_success
    assert client.get("/api/workspace").json()["actor"]["custom"] == ["comment"]
    assert mutation(client, "supplier", dict(name="Denied")).status_code == 403
    assert mutation(client, "comment", dict(collection="orders", id=po, text="Allowed")).is_success
    send(client, "department", 403, name="Denied")
    send(client, "reply", id=task, note="Checked")
    send(client, "status", id=task, status="Done", note="Complete")
    send(client, "seen", id=task)
    t = client.get("/api/team").json()["tasks"][0]
    assert not t["unread"] and len(t["messages"]) == 3 and t["status"] == "Done"


def test_supplier_service(client):
    supplier, item, po = setup_order(client)
    for action in ["submit", "approve", "dispatch"]:
        assert mutation(client, action, {"id": po}).is_success
    other = mutation(client, "supplier", dict(name="Other")).json()["result"]["id"]
    _, login = account(client, "supplier", supplier_id=supplier)
    _, second = account(client, "supplier", supplier_id=other)
    assert client.post("/api/auth/login", json=login).is_success
    assert client.get("/api/team").status_code == 403
    result = client.post(
        "/api/portal/service",
        json=dict(action="contact", version=0, target=po, category="Question", note="Please confirm time"),
    )
    assert result.is_success, result.text
    portal = client.get("/api/portal").json()
    assert client.post(
        "/api/portal",
        json=dict(
            action="submitInvoice",
            revision=portal["revision"],
            requestId=str(uuid4()),
            data=dict(po=po, number="A-1", amount=42),
        ),
    ).is_success
    portal = client.get("/api/portal").json()
    target = portal["submissions"][0]["id"]

    def upload():
        return client.post(
            "/api/portal/file",
            data=dict(target=target, revision=client.get("/api/portal").json()["revision"]),
            files={"file": ("proof.pdf", b"%PDF-1.4 example")},
        )

    assert upload().is_success
    assert len(client.get("/api/portal/service").json()["files"]) == 1
    assert client.post("/api/auth/login", json=second).is_success
    assert upload().status_code == 400
    data = client.get("/api/portal/service").json()
    assert not data["tickets"] and not data["files"]
    assert (
        client.post(
            "/api/portal/service",
            json=dict(action="contact", version=data["version"], id=result.json()["id"], note="wrong"),
        ).status_code
        == 400
    )


def test_handoff_and_ceiling(client):
    _, _, po = setup_order(client)
    buyer, _ = account(client, "buyer")
    admin = client.get("/api/team").json()["me"]
    send(client, "task", collection="orders", target=po, owner=buyer, note="Review")
    send(client, "person", id=admin, ceiling="10")
    assert mutation(client, "submit", dict(id=po)).is_success
    rejected = mutation(client, "approve", dict(id=po))
    assert rejected.status_code == 400 and "personal approval limit" in rejected.text
    send(client, "person", id=admin, ceiling="100")
    assert mutation(client, "approve", dict(id=po)).is_success
    assert client.post(f"/api/users/{buyer}/disable", json={}).is_success
    task = client.get("/api/team").json()["tasks"][0]
    assert task["owner"] == admin and task["messages"][-1]["action"] == "handoff"


def test_manager_gate(client):
    _, item, _ = setup_order(client)
    admin = client.get("/api/team").json()["me"]
    approver, login = account(client, "approver")
    send(client, "person", id=admin, manager=approver, managerReview=True)
    request = mutation(client, "requisition", dict(lines=[dict(item=item, qty=1, price=5)])).json()["result"]
    assert mutation(client, "approvePR", dict(id=request["id"])).status_code == 400
    assert client.post("/api/auth/login", json=login).is_success
    assert mutation(client, "approvePR", dict(id=request["id"])).is_success


def test_job_supervision(client):
    from lubriflow.db import Session
    from lubriflow.models import AssistPlan, User, now
    from datetime import timedelta

    admin = client.get("/api/team").json()["me"]
    buyer, login = account(client, "buyer")
    with Session.begin() as db:
        cid = db.get(User, admin).tenant_id
        job = AssistPlan(
            tenant_id=cid,
            user_id=buyer,
            revision=0,
            steps=[],
            expires=now() + timedelta(minutes=5),
            receipt=dict(status="Queued", goal="orders"),
        )
        db.add(job)
        db.flush()
        key = job.id
    send(client, "task", target=key, collection="jobs", owner=buyer, note="Review this plan")
    send(client, "cancel", id=key, note="Stock count changed")
    assert client.post("/api/auth/login", json=login).is_success
    assert client.get("/api/team").json()["jobs"][0]["status"] == "Cancelled"
    send(client, "cancel", 403, id=key, note="Denied")


def test_portal_contract_publication_is_explicit(client):
    supplier, _, _ = setup_order(client)
    other = mutation(client, "supplier", dict(name="Other")).json()["result"]["id"]
    _, login = account(client, "supplier", supplier_id=supplier)
    _, second = account(client, "supplier", supplier_id=other)
    contract = mutation(
        client,
        "master",
        dict(collection="contracts", name="Private name", description="Sensitive internal terms"),
    ).json()["result"]["id"]
    send(client, "publish", target=contract, name="Supply terms", note="Net 30", owner=supplier)
    send(client, "department", name="Procurement")
    assert client.post("/api/auth/login", json=login).is_success
    result = client.get("/api/portal/service")
    assert result.json()["summaries"][0]["text"] == "Net 30"
    assert "Private name" not in result.text and "Sensitive" not in result.text
    assert result.json()["version"] == 1
    assert client.post("/api/auth/login", json=second).is_success
    assert client.get("/api/portal/service").json()["summaries"] == []


def test_two_admin_review(client):
    _, login = account(client, "admin")
    key = send(client, "policy", base="buyer", name="Junior", actions=["comment"])
    data = client.get("/api/team").json()
    assert not data["policies"] and data["proposals"][key]["status"] == "Pending"
    send(client, "decision", 400, id=key, status="Approved", note="Self")
    assert client.post("/api/auth/login", json=login).is_success
    send(client, "decision", id=key, status="Approved", note="Checked")
    assert list(client.get("/api/team").json()["policies"].values())[0]["actions"] == ["comment"]
    send(client, "decision", 400, id=key, status="Approved", note="Repeat")


def test_temporary_cover_and_priority(client):
    from lubriflow.domain import today

    _, _, po = setup_order(client)
    owner, _ = account(client, "buyer")
    deputy, login = account(client, "buyer")
    send(client, "person", id=owner, deputy=deputy, fromDay=today(), untilDay=today())
    send(client, "person", 400, id=deputy, deputy=owner, fromDay=today(), untilDay=today())
    task = send(client, "task", collection="orders", target=po, owner=owner, note="Follow up")
    assert client.post("/api/auth/login", json=login).is_success
    assert client.get("/api/team").json()["tasks"][0]["cover"] == deputy
    send(client, "preferences", reminders="priority")
    assert not client.get("/api/team").json()["tasks"][0]["unread"]
    send(client, "status", id=task, status="Done", note="Completed while covering")


def test_independent_callback(client):
    supplier, _, _ = setup_order(client)
    _, login = account(client, "supplier", supplier_id=supplier)
    _, finance = account(client, "finance")
    _, second = account(client, "finance")
    assert client.post("/api/auth/login", json=login).is_success
    body = dict(action="callback", version=0)
    r = client.post("/api/portal/service", json=body)
    assert r.is_success, r.text
    key = r.json()["id"]
    assert client.post("/api/auth/login", json=finance).is_success
    send(client, "callback", 400, id=key, status="Reviewed", note="CASE-10")
    send(client, "callback", id=key, status="Verified", note="CASE-11")
    send(client, "callback", 400, id=key, status="Reviewed", note="CASE-12")
    assert client.post("/api/auth/login", json=second).is_success
    send(client, "callback", id=key, status="Reviewed", note="CASE-13")
    assert client.post("/api/auth/login", json=login).is_success
    r = client.get("/api/portal/service")
    assert r.json()["callbacks"][0]["status"] == "Reviewed" and "CASE-" not in r.text


def test_scanner_unavailable(monkeypatch):
    import asyncio
    import pytest
    from fastapi import HTTPException
    from types import SimpleNamespace
    from lubriflow.file_review import inspect_file

    async def missing(*args, **kwargs):
        raise FileNotFoundError

    monkeypatch.setattr(asyncio, "create_subprocess_exec", missing)
    with pytest.raises(HTTPException) as error:
        asyncio.run(inspect_file(b"test", SimpleNamespace(scan_uploads=False, environment="production")))
    assert error.value.status_code == 503


def test_committed_refresh_event(client):
    import psycopg
    from lubriflow.config import settings
    from lubriflow.db import Session
    from lubriflow.models import User

    me = client.get("/api/team").json()["me"]
    with Session() as db:
        company = db.get(User, me).tenant_id
    with psycopg.connect(
        settings().database_url.replace("postgresql+psycopg://", "postgresql://", 1), autocommit=True
    ) as conn:
        conn.execute("LISTEN lf_refresh")
        send(client, "department", name="Finance")
        received = next(conn.notifies(timeout=2, stop_after=1))
        assert received.payload == company


def test_department_boundary(client):
    _, _, po = setup_order(client)
    buyer, login = account(client, "buyer")
    other, _ = account(client, "buyer")
    dep = send(client, "department", name="North")
    send(client, "person", id=buyer, department=dep, departmentOnly=True)
    send(client, "task", 400, collection="orders", target=po, owner=buyer, note="Outside")
    assert client.post("/api/auth/login", json=login).is_success
    people = client.get("/api/team").json()["people"]
    assert [p["id"] for p in people] == [buyer]
    send(client, "task", 400, collection="orders", target=po, owner=other, note="Outside")


def test_age_and_escalation():
    from lubriflow.team_rules import escalation

    people = {"a": {"manager": "b"}, "b": {"manager": "c"}, "c": {"manager": "d"}}
    assert escalation(people, "a", "2026-01-01", "2026-01-06") == ["b", "c"]
    people["d"] = {}
    for day, expected in [(1, []), (2, ["b"]), (4, ["b", "c"]), (6, ["b", "c", "d"])]:
        assert escalation(people, "a", "2026-01-01", f"2026-01-0{day}") == expected


def test_stale_admin_review(client):
    buyer, _ = account(client, "buyer")
    _, login = account(client, "admin")
    a = send(client, "person", id=buyer, title="New")
    b = send(client, "person", id=buyer, title="Stale")
    assert client.post("/api/auth/login", json=login).is_success
    send(client, "decision", id=a, note="Reviewed", status="Approved")
    send(client, "decision", 400, id=b, note="Stale", status="Approved")
    data = client.get("/api/team").json()
    assert data["proposals"][b]["status"] == "Pending"
    assert next(x for x in data["people"] if x["id"] == buyer)["title"] == "New"
