"""Request review without rewriting posted records or changing ledger balances."""

from typing import Literal
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from .auth import actor, verify_current_rights
from .domain import allowed, require
from .models import uid, now
from .repository import tenant_lock
from .team import write, rows, finish
from .visibility import MODULES, restricted


class Correction(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    revision: int
    collection: str = Field(max_length=80)
    target: str = Field(min_length=1, max_length=150)
    note: str = Field(min_length=5, max_length=500)
    ticket: str = Field(default="", max_length=80)
    action: Literal["Request", "Resolved", "Declined", "Withdrawn"]


def queue(db, user, snapshot, body=None):
    company = user.tenant_id
    tenant = tenant_lock(db, company, read_only=body is None)
    verify_current_rights(db, user)
    if not allowed(actor(user), "requestCorrection"):
        raise HTTPException(403, "Correction requests are disabled for this role.")
    state = snapshot(db, tenant, user)["state"]
    records = state["records"] if restricted(user) else state
    visible = {
        key: {r["id"] for r in values if isinstance(r, dict) and isinstance(r.get("id"), str)}
        for key, values in records.items()
        if key in MODULES and isinstance(values, list)
    }
    tickets = {
        k: t
        for k, t in rows(db, company, "correction").items()
        if (t["author"] == user.id or user.role == "admin")
        and t["target"] in visible.get(t["collection"], set())
    }
    if body is None:
        return dict(groups=sorted(k for k, v in visible.items() if v), tickets=list(tickets.values()))
    if body.revision != tenant.revision:
        raise HTTPException(409, "Records changed. Refresh before continuing.")
    if body.target not in visible.get(body.collection, set()):
        raise HTTPException(403, "Unavailable record.")
    stamp = now().isoformat()
    if body.action == "Request":
        require(not body.ticket, "Choose a new request.")
        require(
            not any(
                t["author"] == user.id
                and t["target"] == body.target
                and t["collection"] == body.collection
                and t["status"] == "Open"
                for t in tickets.values()
            ),
            "You already have an open request for this record.",
        )
        key = uid()
        ticket = dict(
            id=key,
            collection=body.collection,
            target=body.target,
            author=user.id,
            name=user.name,
            createdAt=stamp,
            note=body.note,
            status="Open",
        )
    else:
        key = body.ticket
        t = tickets.get(key)
        require(
            t and t["status"] == "Open" and t["collection"] == body.collection and t["target"] == body.target,
            "Request unavailable or closed.",
        )
        if body.action == "Withdrawn":
            require(t["author"] == user.id, "Only the requester can withdraw.")
        else:
            require(
                user.role == "admin" and t["author"] != user.id,
                "A different administrator must review this request.",
            )
        ticket = dict(t, status=body.action, decisionNote=body.note, reviewer=user.id, reviewedAt=stamp)
    write(db, company, "correction", key, ticket)
    return finish(db, user, body.model_copy(update={"action": "correction." + body.action}), key)
