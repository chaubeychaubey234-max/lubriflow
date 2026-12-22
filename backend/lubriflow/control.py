"""Read operational exceptions directly from company records. Acknowledgement never changes a voucher."""

from datetime import datetime
from typing import Literal
from fastapi import APIRouter, Depends, Query, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from .auth import staff, role
from .db import database
from .domain import require, today, add_days, dec
from .models import ReviewEvent, RECORDS, AssistPlan, now
from .repository import tenant_lock

router = APIRouter(prefix="/api/control", tags=["Operations"])
CHANNELS = ("delegated", "routines", "inbox", "delivery", "finance")
# code, collection, permitted roles, condition, date field
RULES = [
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
                    if field in {"due", "valid", "qualificationUntil", "nextAttemptAt"}
                    else None
                )
                urgent = bool(due and due[:10] < today()) or code in {"exception", "rejection", "delivery"}
                yield dict(
                    id=code + ":" + record["id"],
                    record=record["id"],
                    collection=collection,
                    code=code,
                    due=due,
                    urgent=urgent,
                    status=record.get("status"),
                    name=record.get("name"),
                )


@router.get("")
def centre(
    page: int = Query(0, ge=0),
    q: str = Query("", max_length=100),
    unread: bool = False,
    user=Depends(staff),
    db=Depends(database),
):
    tenant = tenant_lock(db, user.tenant_id, read_only=True)
    own = select(ReviewEvent).where(
        ReviewEvent.tenant_id == tenant.id, ReviewEvent.user_id == user.id, ReviewEvent.action == "ack"
    )
    seen = set(db.scalars(own.with_only_columns(ReviewEvent.reference)))
    rows = [dict(row, read=row["id"] in seen) for row in opportunities(db, user, tenant)]
    total = len(rows)
    unseen = sum(not r["read"] for r in rows)
    rows = [
        r
        for r in rows
        if (not unread or not r["read"]) and q.casefold() in (r["id"] + " " + (r["name"] or "")).casefold()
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
                .where(ReviewEvent.tenant_id == tenant.id, ReviewEvent.action != "ack")
                .order_by(ReviewEvent.created_at.desc())
                .limit(20)
            )
        ]
    return dict(
        total=total,
        unread=unseen,
        matched=len(rows),
        rows=rows[page * 20 : page * 20 + 20],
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
        if db.scalar(
            select(ReviewEvent.id).where(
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
