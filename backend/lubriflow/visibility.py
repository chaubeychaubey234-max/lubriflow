"""Explicit projections for restricted staff roles. Never send the ERP snapshot."""

from fastapi import HTTPException
from sqlalchemy import select
from .models import TeamEntry
from .amendments import CHANGES
from .field_edits import RULES
from .domain import COLLECTIONS, require

# Collections are never returned wholesale. Adding a new table requires an explicit review.
MODULES = set(
    """accountingDocuments bankFxMovements voucherTypes projects financeBudgets partyFunds fundAllocations fundRefunds financeSchedules fxRevaluations paymentProposals settingsChangeRequests automationExceptions stockPositions stockCounts reservations landedCosts salesQuotes salesReturns customerCredits boms productionOrders suppliers items requisitions quotes orders receipts returns invoices credits payments stockMoves journal comments warehouses costCentres ledgers prices drafts attachments rfqs communications accounts portalSubmissions branches bins taxProfiles customers contracts approvalPolicies automationRules salesOrders deliveries salesInvoices customerPayments bankStatements assets depreciationRuns exchangeRates taxReturns audit""".split()
) & set(COLLECTIONS)
GROUPS = {
    "amounts": "currency amount tax freight total price discount balance debit credit cost value rate unitCost materialCost paid",
    "notes": "note decisionNote inspectionNote locationNote reviewMemo",
    "supplier": "supplier",
    "author": "createdBy actor",
    "identity": "name code number unit sku",
    "references": "reference source order customer receipt invoice account project costCentre quote requisition",
    "location": "warehouse branch bin",
    "stock": "item qty remaining stock counted expected lot serial expiry output outputQty",
    "planning": "reorder target leadDays packSize minOrder",
    "catalogue": "category specification",
    "department": "department",
    "grade": "grade",
    "orderAddresses": "billingAddress deliveryAddress",
    "quoteValidity": "valid",
    "purchasingTerms": "paymentTerms paymentDays terms creditDays",
    "logistics": "address destination deliveryTerms dispatchThrough",
    "contactDetails": "phone contact",
    "dates": "validFrom validUntil scheduledFor",
}
FIELDS = set(GROUPS) | {"lines", "entries", "lineDescriptions"}


WRITES = set(RULES) | set(CHANGES) | {"requestCorrection", "requisition", "approvePR", "rejectPR"}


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
    require(
        b.scope in ("standard", "own", "department", "company", "warehouse", "branch"),
        "Choose the visibility of records.",
    )
    require(set(b.modules) <= MODULES and set(b.fields) <= FIELDS, "Unknown record or field.")
    require(
        not set(b.actions) & {"convert", "award"} or "order" in b.actions,
        "Order conversion and award also require order creation.",
    )
    require(
        set(b.hidden) <= set(b.modules) and all(set(v) <= set(b.fields) for v in b.hidden.values()),
        "Unknown field override.",
    )
    require(
        b.scope not in ("warehouse", "branch") or set(b.actions) <= set(RULES) | {"requestCorrection"},
        "Location views allow field-level edits and correction requests.",
    )
    require(b.scope not in ("warehouse", "branch") or b.location.strip(), "Choose a location ID.")
    require(
        "convertSalesQuote" not in b.actions or "salesOrder" in b.actions,
        "Quote conversion also requires sales order creation.",
    )
    if b.scope != "standard":
        require(
            b.modules
            and set(b.actions) <= WRITES
            and (
                not b.automate
                or any(a in RULES and not RULES[a].manual and a not in b.manualOnly for a in b.actions)
            ),
            "Choose supported private desk operations.",
        )
        for action in b.actions:
            if action == "requestCorrection":
                continue
            if action in RULES:
                spec = RULES[action]
                require(
                    spec.group in b.modules
                    and spec.visibility in set(b.fields) - set(b.hidden.get(spec.group, [])),
                    f"Enable {spec.group} and {spec.visibility} for {action}.",
                )
                if spec.kind == "lineText":
                    require(
                        "lineDescriptions" in set(b.fields) - set(b.hidden.get(spec.group, [])),
                        "Choose line descriptions for text edits.",
                    )
                if spec.kind.startswith("line"):
                    require(
                        "amounts" in set(b.fields) - set(b.hidden.get(spec.group, [])),
                        "Line edits require amounts.",
                    )
                continue
            module = CHANGES.get(action, ("requisitions",))[0]
            require(module in b.modules, "Enable " + module + " for this action.")
            if action == "adjustRequest":
                require(
                    "lines" in set(b.fields) - set(b.hidden.get(module, [])),
                    "Quantity changes require lines.",
                )
        require(
            not set(b.actions) & {"approvePR", "rejectPR"}
            or {"lines", "amounts"} <= (set(b.fields) - set(b.hidden.get("requisitions", []))),
            "Approvers need quantities and amounts.",
        )
    require(set(b.manualOnly) <= set(b.actions), "Manual-only actions must also be enabled for this role.")
    from .access_reports import validate_grants

    return dict(
        **validate_grants(b, MODULES),
        manualOnly=sorted(set(b.manualOnly)),
        scope=b.scope,
        location=b.location.strip(),
        hidden=b.hidden,
        modules=sorted(set(b.modules)),
        fields=sorted(set(b.fields)),
        automate=b.automate,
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
    return row.get("createdBy", row.get("actorId", row.get("actor", row.get("proposedBy")))) in authors


def selected_fields(access, module):
    return set(access["fields"]) - set(access.get("hidden", {}).get(module, []))


def scalar(row, keys):
    return {k: v for k, v in row.items() if k in keys and isinstance(v, (int, float, str, bool))}


def project(db, user, state):
    access = user.access
    scope = access["scope"]
    authors = permitted_authors(db, user)
    result = {
        "restricted": True,
        "settings": {k: state["settings"].get(k) for k in ("company", "language", "currency")},
        "records": {},
    }
    for collection in access["modules"]:
        if collection not in MODULES:
            continue
        fields = selected_fields(access, collection)
        keys = {"id", "date", "status", "due"}
        for field in fields:
            keys.update(GROUPS.get(field, "").split())
        subset = []
        for row in state[collection]:
            if scope in ("branch", "warehouse"):
                if not access.get("location") or row.get(scope) != access["location"]:
                    continue
            elif scope != "company" and not visible(row, authors):
                continue
            record = scalar(row, keys)
            if "lines" in fields:
                cols = {"item", "qty", "unit"}
                if "lineDescriptions" in fields:
                    cols.add("description")
                if "amounts" in fields:
                    cols.update({"price", "discount", "amount", "tax"})
                record["lines"] = [
                    scalar(line, cols) for line in row.get("lines", []) if isinstance(line, dict)
                ]
            if "entries" in fields and collection == "journal":
                cols = {"ledger", "account"}
                if "amounts" in fields:
                    cols.update({"debit", "credit"})
                record["entries"] = [
                    scalar(entry, cols) for entry in row.get("entries", []) if isinstance(entry, dict)
                ]
            subset.append(record)
        result["records"][collection] = subset
    if "requisition" in user.custom:
        result["items"] = [
            {k: r.get(k) for k in ("id", "name", "unit")} for r in state["items"] if r.get("active", True)
        ]
    return result


def command_data(db, user, state, action, data):
    if action in RULES:
        spec = RULES[action]
        scope = user.access["scope"]
        authors = permitted_authors(db, user)

        def within(row):
            if scope in ("branch", "warehouse"):
                return bool(user.access.get("location")) and row.get(scope) == user.access["location"]
            return scope == "company" or visible(row, authors)

        if (
            spec.group not in user.access["modules"]
            or spec.visibility not in selected_fields(user.access, spec.group)
            or (
                spec.kind == "lineText" and "lineDescriptions" not in selected_fields(user.access, spec.group)
            )
            or (spec.kind.startswith("line") and "amounts" not in selected_fields(user.access, spec.group))
            or not any(row["id"] == data.get("id") and within(row) for row in state[spec.group])
        ):
            raise HTTPException(403, "Record or field unavailable.")
        return data
    if action in CHANGES:
        group = CHANGES[action][0]
        if group not in user.access["modules"] or user.access["scope"] not in (
            "company",
            "department",
            "own",
        ):
            raise HTTPException(403, "Document unavailable.")
        authors = permitted_authors(db, user)
        if not any(
            row["id"] == data.get("id") and (user.access["scope"] == "company" or visible(row, authors))
            for row in state[group]
        ):
            raise HTTPException(403, "Document unavailable.")
        keys = {"id", "reason"} | ({"item", "qty"} if action == "adjustRequest" else {"due"})
        require(set(data) == keys, "Only the selected change is allowed.")
        return dict(data)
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
            require(
                "price" not in item or "amounts" in selected_fields(user.access, "requisitions"),
                "Price entry is disabled.",
            )
            lines.append(dict(item))
        return dict(
            lines=lines,
            department=row.data["name"] if row else "Operations",
            note=data.get("note", "") if "notes" in selected_fields(user.access, "requisitions") else "",
        )
    authors = permitted_authors(db, user)
    if not any(
        r["id"] == data.get("id")
        and (user.access["scope"] == "company" or visible(r, authors))
        and r.get("createdBy") != user.id
        for r in state["requisitions"]
    ):
        raise HTTPException(403, "Requisition unavailable or self-decision prohibited.")
    return dict(id=data["id"], reason=data.get("reason", ""))
