"""Read operational exceptions directly from company records. Acknowledgement never changes a voucher."""

from datetime import datetime
from typing import Literal
from fastapi import APIRouter, Depends, Query, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, or_, and_
from .auth import staff, role
from .db import database
from .domain import require, today, add_days, dec
from .models import ReviewEvent, RECORDS, AssistPlan, now, User, CompanyMembership
from .company_access import STAFF_ROLES
from .workflow_steps import effect_digest
from .repository import tenant_lock

router = APIRouter(prefix="/api/control", tags=["Operations"])
CHANNELS = ("delegated", "routines", "inbox", "delivery", "finance")
# code, collection, permitted roles, condition, date field
RULES = [
    ("schedule", "financeSchedules", "finance", lambda r: r["status"] == "Attention", "start"),
    ("proposal", "paymentProposals", "finance", lambda r: r["status"] == "Pending review", "scheduledFor"),
    ("release", "paymentProposals", "finance", lambda r: r["status"] == "Approved", "scheduledFor"),
    ("approval", "orders", "approver finance buyer", lambda r: r["status"] == "Pending approval", "due"),
    (
        "late",
        "orders",
        "stores buyer",
        lambda r: (
            r["status"] in {"Issued", "Acknowledged", "Part received"} and (r.get("due") or "9999") < today()
        ),
        "due",
    ),
    (
        "incoming",
        "orders",
        "stores",
        lambda r: (
            r["status"] in {"Issued", "Acknowledged", "Part received"} and (r.get("due") or "9999") >= today()
        ),
        "due",
    ),
    ("request", "requisitions", "requester approver", lambda r: r["status"] == "Pending", "date"),
    ("source", "requisitions", "buyer", lambda r: r["status"] == "Approved", "date"),
    ("respond", "rfqs", "buyer", lambda r: r["status"] == "Open", "due"),
    (
        "validity",
        "quotes",
        "buyer",
        lambda r: r["status"] == "Received" and r.get("valid", "9999") <= add_days(today(), 7),
        "valid",
    ),
    (
        "qualification",
        "suppliers",
        "buyer",
        lambda r: bool(r.get("qualificationUntil")) and r["qualificationUntil"] <= add_days(today(), 30),
        "qualificationUntil",
    ),
    (
        "stock",
        "items",
        "stores buyer production",
        lambda r: r.get("active", True) and dec(r.get("stock", 0)) < dec(r.get("reorder", 0)),
        None,
    ),
    (
        "inspection",
        "receipts",
        "quality stores",
        lambda r: r["status"] in {"Inspection hold", "Quality hold"},
        "date",
    ),
    ("rejection", "receipts", "quality stores buyer", lambda r: r["status"] == "Rejected", "date"),
    ("exception", "invoices", "finance", lambda r: r["status"] == "Exception", "due"),
    (
        "payable",
        "invoices",
        "finance",
        lambda r: r["status"] in {"Posted", "Part paid"} and (r.get("due") or "9999") <= today(),
        "due",
    ),
    ("bank", "bankStatements", "finance", lambda r: r["status"] == "Unreconciled", "date"),
    (
        "delivery",
        "communications",
        "buyer",
        lambda r: r["status"] in {"Failed", "Uncertain", "Retry"},
        "nextAttemptAt",
    ),
    ("sales", "salesOrders", "sales", lambda r: r["status"] == "Open", "due"),
    (
        "production",
        "productionOrders",
        "production stores",
        lambda r: r["status"] in {"Draft", "Released"},
        "date",
    ),
]


def opportunities(db, user, tenant):
    rules = {}
    for code, collection, roles, condition, field in RULES:
        if user.role != "admin" and user.role not in roles.split():
            continue
        if collection == "productionOrders" and not tenant.settings.get("modules", {}).get("manufacturing"):
            continue
        if collection == "salesOrders" and tenant.settings.get("modules", {}).get("sales") is False:
            continue
        rules.setdefault(collection, []).append((code, condition, field))
    for collection, checks in rules.items():
        model = RECORDS[collection]
        for record in db.scalars(select(model.payload).where(model.tenant_id == user.tenant_id)):
            if user.role == "requester" and record.get("createdBy") != user.id:
                continue
            for code, condition, field in checks:
                if not condition(record):
                    continue
                due = (
                    record.get(field)
                    if field in {"scheduledFor", "due", "valid", "qualificationUntil", "nextAttemptAt"}
                    else None
                )
                urgent = bool(due and due[:10] < today()) or code in {
                    "schedule",
                    "exception",
                    "rejection",
                    "delivery",
                }
                fingerprint = effect_digest(
                    [
                        record.get(k)
                        for k in (
                            "status",
                            "due",
                            "valid",
                            "stock",
                            "reorder",
                            "reason",
                            "revision",
                            "qualificationUntil",
                            "scheduledFor",
                            "lastError",
                            "nextAttemptAt",
                            "approvalRoute",
                        )
                    ]
                )
                yield dict(
                    id=code + ":" + record["id"] + ":" + fingerprint[:20],
                    creator=record.get("createdBy") if code == "request" else None,
                    record=record["id"],
                    collection=collection,
                    code=code,
                    due=due,
                    urgent=urgent,
                    status=record.get("status"),
                    name=record.get("name"),
                )


HANDOFF = ("claim", "assign", "release", "escalate")


def members(db, tenant_id):
    membership = CompanyMembership
    query = (
        select(User.id, User.name, User.role, membership.role, membership.active)
        .outerjoin(membership, and_(membership.user_id == User.id, membership.tenant_id == tenant_id))
        .where(User.active.is_(True), or_(User.tenant_id == tenant_id, membership.active.is_(True)))
    )
    directory = {}
    for key, name, home, explicit, active in db.execute(query):
        role_name = explicit if active is not None else home
        if active is not False and role_name in STAFF_ROLES:
            directory[key] = dict(id=key, name=name, role=role_name)
    return directory


def eligible_owner(row, person):
    allowed_roles = next(roles.split() for code, _, roles, _, _ in RULES if code == row["code"])
    return person["role"] == "admin" or (
        person["role"] in allowed_roles and (person["role"] != "requester" or row["creator"] == person["id"])
    )


def latest(tenant_id):
    return (
        select(ReviewEvent)
        .where(ReviewEvent.tenant_id == tenant_id, ReviewEvent.action.in_(HANDOFF))
        .order_by(ReviewEvent.reference, ReviewEvent.created_at.desc(), ReviewEvent.id.desc())
    )


class Assignment(BaseModel):
    reference: str = Field(min_length=1, max_length=180)
    revision: int
    previous: str | None = None
    action: Literal["claim", "assign", "release", "escalate"]
    assignee: str | None = None
    note: str = Field(default="", max_length=400)


@router.post("/ownership")
def ownership(body: Assignment, user=Depends(staff), db=Depends(database)):
    tenant = tenant_lock(db, user.tenant_id)
    if tenant.revision != body.revision:
        raise HTTPException(409, "Refresh the changed workspace.")
    row = next((r for r in opportunities(db, user, tenant) if r["id"] == body.reference), None)
    require(row, "Review item unavailable.")
    last = db.scalar(latest(tenant.id).where(ReviewEvent.reference == body.reference).limit(1))
    if body.previous != (last.id if last else None):
        raise HTTPException(409, "Assignment changed. Refresh the queue.")
    owner = last.assignee_id if last else None
    target = None
    if body.action == "claim":
        require(
            not owner and (not last or last.action != "escalate" or user.role == "admin"),
            "Work is already assigned or escalated.",
        )
        target = user.id
    elif body.action == "assign":
        role(user, "admin")
        person = members(db, tenant.id).get(body.assignee)
        require(
            person and eligible_owner(row, person) and body.assignee != owner,
            "Choose another authorized company member.",
        )
        target = body.assignee
    elif body.action == "release":
        require(
            owner and (owner == user.id or user.role == "admin"),
            "Only the owner or administrator can release this task.",
        )
    else:
        require(not last or last.action != "escalate", "Already escalated.")
        require(
            not owner or owner == user.id or user.role == "admin",
            "Only the owner or administrator can escalate assigned work.",
        )
    if body.action != "claim":
        require(body.note.strip(), "A handoff reason is required.")
    db.add(
        ReviewEvent(
            tenant_id=tenant.id,
            user_id=user.id,
            assignee_id=target,
            reference=body.reference,
            action=body.action,
            note=body.note.strip(),
        )
    )
    db.commit()
    return dict(saved=True)


@router.get("")
def centre(
    page: int = Query(0, ge=0),
    q: str = Query("", max_length=100),
    unread: bool = False,
    queue: Literal["all", "mine", "free", "escalated"] = "all",
    user=Depends(staff),
    db=Depends(database),
):
    tenant = tenant_lock(db, user.tenant_id, read_only=True)
    own = select(ReviewEvent).where(
        ReviewEvent.tenant_id == tenant.id, ReviewEvent.user_id == user.id, ReviewEvent.action == "ack"
    )
    seen = {
        ref: stamp
        for ref, stamp in db.execute(
            own.with_only_columns(ReviewEvent.reference, ReviewEvent.created_at).order_by(
                ReviewEvent.created_at
            )
        )
    }
    rows = [dict(row, read=row["id"] in seen) for row in opportunities(db, user, tenant)]
    directory = members(db, tenant.id)
    recent = {e.reference: e for e in db.scalars(latest(tenant.id).distinct(ReviewEvent.reference))}
    for row in rows:
        e = recent.get(row["id"])
        owner = directory.get(e.assignee_id) if e else None
        escalated = bool(e and e.action == "escalate")
        mine = bool(e and e.assignee_id == user.id)
        row.update(
            previous=e.id if e else None,
            owner=owner["name"] if owner else None,
            assigned=bool(e and e.assignee_id),
            mine=mine,
            escalated=escalated,
            urgent=row["urgent"] or escalated,
            changed=e.created_at if e else None,
            reason=e.note if e else "",
            canClaim=not (e and e.assignee_id) and (not escalated or user.role == "admin"),
        )
        if e and row["read"] and seen[row["id"]] < e.created_at:
            row["read"] = False
    total = len(rows)
    unseen = sum(not r["read"] for r in rows)
    rows = [
        r
        for r in rows
        if (
            queue == "all"
            or (queue == "mine" and r["mine"])
            or (queue == "free" and not r["assigned"] and not r["escalated"])
            or (queue == "escalated" and r["escalated"])
        )
        and (not unread or not r["read"])
        and q.casefold() in (r["id"] + " " + (r["name"] or "")).casefold()
    ]
    rows.sort(key=lambda r: (not r["urgent"], r["due"] or "9999", r["id"]))
    day = now().date().isoformat()
    jobs = select(AssistPlan.receipt).where(
        AssistPlan.tenant_id == tenant.id,
        AssistPlan.receipt["status"].astext.in_(("Waiting for approval", "Queued"))
        | AssistPlan.receipt["finishedAt"].astext.startswith(day),
    )
    if user.role != "admin":
        jobs = jobs.where(AssistPlan.user_id == user.id)
    receipts = list(db.scalars(jobs))
    completed = [r for r in receipts if r.get("finishedAt", "")[:10] == day and r["status"] != "Cancelled"]
    successes = [r for r in completed if r["status"] in {"Completed", "Outbox", "Submitted"}]
    elapsed = []
    for row in completed:
        if row.get("startedAt"):
            seconds = (
                datetime.fromisoformat(row["finishedAt"]) - datetime.fromisoformat(row["startedAt"])
            ).total_seconds()
            if seconds >= 0:
                elapsed.append(seconds)
    stats = dict(
        failed=sum(r["status"] == "Failed" for r in completed),
        blocked=sum(r["status"] == "Review required" for r in completed),
        lastSuccess=max((r["finishedAt"] for r in successes), default=None),
        meanElapsedSeconds=round(sum(elapsed) / len(elapsed), 2) if elapsed else None,
        timedJobs=len(elapsed),
        waiting=sum(r["status"] == "Waiting for approval" for r in receipts),
        queued=sum(r["status"] == "Queued" for r in receipts),
        completed=len(successes),
        attention=len(completed) - len(successes),
        successRate=round(len(successes) * 100 / len(completed), 1) if completed else None,
        documents=len({key for job in successes for key in job.get("records", job.get("orders", []))}),
    )
    events = []
    if user.role == "admin":
        events = [
            dict(channel=e.reference, action=e.action, at=e.created_at, owner=e.user_id, note=e.note)
            for e in db.scalars(
                select(ReviewEvent)
                .where(ReviewEvent.tenant_id == tenant.id, ReviewEvent.action.in_(["pause", "resume"]))
                .order_by(ReviewEvent.created_at.desc())
                .limit(20)
            )
        ]
    visible = rows[page * 20 : page * 20 + 20]
    for row in visible:
        if user.role == "admin":
            row["choices"] = [p for p in directory.values() if eligible_owner(row, p)]
        row.pop("creator")
    return dict(
        total=total,
        unread=unseen,
        matched=len(rows),
        rows=visible,
        stats=stats,
        events=events,
        paused=tenant.settings.get("automationPaused", False),
        revision=tenant.revision,
        channels={k: k not in tenant.settings.get("pausedWorkflows", []) for k in CHANNELS}
        if user.role == "admin"
        else {},
        scheduledCheck=tenant.next_run if tenant.settings.get("mode") == "automatic" else None,
    )


class Review(BaseModel):
    reference: str = Field(min_length=1, max_length=180)
    action: Literal["ack", "pause", "resume"]
    note: str = Field(default="", max_length=400)
    revision: int


@router.post("")
def review(body: Review, user=Depends(staff), db=Depends(database)):
    tenant = tenant_lock(db, user.tenant_id)
    if tenant.revision != body.revision:
        raise HTTPException(409, "Refresh the changed workspace.")
    if body.action == "ack":
        require(
            any(r["id"] == body.reference for r in opportunities(db, user, tenant)),
            "Review item unavailable.",
        )
        last = db.scalar(latest(tenant.id).where(ReviewEvent.reference == body.reference).limit(1))
        if db.scalar(
            select(ReviewEvent.id).where(
                ReviewEvent.created_at >= last.created_at if last else True,
                ReviewEvent.tenant_id == tenant.id,
                ReviewEvent.user_id == user.id,
                ReviewEvent.reference == body.reference,
                ReviewEvent.action == "ack",
            )
        ):
            return dict(saved=False)
    else:
        role(user, "admin")
        require(body.note.strip() and body.reference in CHANNELS, "Choose a workflow and give a reason.")
        paused = set(tenant.settings.get("pausedWorkflows", []))
        if body.action == "pause":
            paused.add(body.reference)
        else:
            paused.discard(body.reference)
        if paused == set(tenant.settings.get("pausedWorkflows", [])):
            return dict(saved=False)
        tenant.settings = dict(tenant.settings, pausedWorkflows=sorted(paused))
        tenant.revision += 1
    db.add(
        ReviewEvent(
            tenant_id=tenant.id,
            user_id=user.id,
            reference=body.reference,
            action=body.action,
            note=body.note.strip(),
        )
    )
    db.commit()
    return dict(saved=True)
