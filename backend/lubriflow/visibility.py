"""Explicit projections for restricted purchasing roles. Never send the ERP snapshot."""

from fastapi import HTTPException
from sqlalchemy import select
from .models import TeamEntry
from .domain import require

MODULES = {"requisitions", "orders", "receipts", "invoices"}
FIELDS = {"amounts", "notes", "supplier", "lines", "author"}
WRITES = {"requisition", "approvePR", "rejectPR"}


def restrictions(db, c, user_id, role):
    if role == "admin":
        return {}
    person = db.get(TeamEntry, (c, "person", user_id))
    ref = person.data.get("policy") if person else None
    if not ref:
        return {}
    item = db.get(TeamEntry, (c, "policy", ref))
    if not item or item.data["base"] != role:
        return {"scope": "own", "modules": [], "fields": [], "actions": []}
    return item.data


def validate(b):
    require(b.scope in ("standard", "own", "department"), "Choose the visibility of records.")
    require(set(b.modules) <= MODULES and set(b.fields) <= FIELDS, "Unknown record or field.")
    require(
        not set(b.actions) & {"convert", "award"} or "order" in b.actions,
        "Order conversion and award also require order creation.",
    )
    if b.scope != "standard":
        require(
            b.modules and set(b.actions) <= WRITES and not b.automate,
            "Restricted views support requisition entry and decisions only.",
        )
        require(not b.actions or "requisitions" in b.modules, "Enable requisitions for these actions.")
        require(
            not set(b.actions) & {"approvePR", "rejectPR"} or {"lines", "amounts"} <= set(b.fields),
            "Approvers need quantities and amounts.",
        )
    return dict(
        scope=b.scope, modules=sorted(set(b.modules)), fields=sorted(set(b.fields)), automate=b.automate
    )


def restricted(user):
    return user.access.get("scope", "standard") != "standard"


def permitted_authors(db, user):
    ids = {user.id}
    if user.access["scope"] == "department":
        company = user.tenant_id
        person = db.get(TeamEntry, (company, "person", user.id))
        dep = person.data.get("department") if person else None
        if dep:
            from .control import members

            active = members(db, company)
            ids.update(
                i
                for i in db.scalars(
                    select(TeamEntry.ref).where(
                        TeamEntry.tenant_id == company,
                        TeamEntry.kind == "person",
                        TeamEntry.data["department"].astext == dep,
                    )
                )
                if i in active
            )
    return ids


def visible(row, authors):
    return row.get("createdBy") in authors


def project(db, user, state):
    authors = permitted_authors(db, user)
    fields = set(user.access["fields"])
    allowed = {"id", "date", "status", "due"}
    for field, keys in {
        "amounts": {"currency", "amount", "tax", "freight"},
        "notes": {"note", "decisionNote"},
        "supplier": {"supplier"},
        "author": {"createdBy"},
    }.items():
        if field in fields:
            allowed.update(keys)
    result = {
        "restricted": True,
        "settings": {k: state["settings"].get(k) for k in ("company", "language", "currency")},
        "records": {},
    }
    for collection in user.access["modules"]:
        subset = []
        for row in state[collection]:
            if not visible(row, authors):
                continue
            record = {k: row[k] for k in allowed if k in row}
            if "lines" in fields:
                cols = {"item", "qty", "unit"}
                if "amounts" in fields:
                    cols.update({"price", "discount"})
                record["lines"] = [
                    {k: v for k, v in line.items() if k in cols} for line in row.get("lines", [])
                ]
            subset.append(record)
        result["records"][collection] = subset
    if "requisition" in user.custom:
        result["items"] = [
            {k: r.get(k) for k in ("id", "name", "unit")} for r in state["items"] if r.get("active", True)
        ]
    return result


def command_data(db, user, state, action, data):
    if action not in WRITES or "requisitions" not in user.access["modules"]:
        raise HTTPException(403, "This action is outside the purchasing view.")
    if action == "requisition":
        person = db.get(TeamEntry, (user.tenant_id, "person", user.id))
        dep = person.data.get("department") if person else None
        row = db.get(TeamEntry, (user.tenant_id, "department", dep)) if dep else None
        require(
            isinstance(data.get("lines"), list) and 1 <= len(data["lines"]) <= 50, "Enter one to fifty items."
        )
        lines = []
        for item in data["lines"]:
            require(
                isinstance(item, dict) and set(item) <= {"item", "qty", "price"}, "Invalid requisition line."
            )
            require("price" not in item or "amounts" in user.access["fields"], "Price entry is disabled.")
            lines.append(dict(item))
        return dict(
            lines=lines,
            department=row.data["name"] if row else "Operations",
            note=data.get("note", "") if "notes" in user.access["fields"] else "",
        )
    authors = permitted_authors(db, user)
    if not any(
        r["id"] == data.get("id") and visible(r, authors) and r.get("createdBy") != user.id
        for r in state["requisitions"]
    ):
        raise HTTPException(403, "Requisition unavailable or self-decision prohibited.")
    return dict(id=data["id"], reason=data.get("reason", ""))
