"""Plan ordered, bounded commands. All mutations use the existing effect-checked confirmation."""

import re
import unicodedata
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from .domain import allowed, require, today
from .models import TeamEntry, uid
from .workflow_steps import effect_digest
from .field_edits import RULES, FINANCE, parse_edit
from .conversation import clauses, normalize_task, conversational_edit, identify
from .request_intent import parse_request, resolve

# Full matches only. Never discard a qualifier or broaden an unknown reference.
DIRECT = {
    "convert sales quote": ("convertSalesQuote", "SQ"),
    "convert sales quotation": ("convertSalesQuote", "SQ"),
    "حوّل عرض البيع": ("convertSalesQuote", "SQ"),
    "release production order": ("releaseProduction", "PROD"),
    "release production": ("releaseProduction", "PROD"),
    "أطلق أمر الإنتاج": ("releaseProduction", "PROD"),
}
WITH_REASON = {
    "release reservation": ("releaseReservation", "RES"),
    "close rfq": ("closeRFQ", "RFQ"),
    "cancel payment proposal": ("cancelPaymentProposal", "PP"),
    "حرر الحجز": ("releaseReservation", "RES"),
    "أغلق طلب التسعير": ("closeRFQ", "RFQ"),
    "ألغ مقترح الدفع": ("cancelPaymentProposal", "PP"),
}
COMMANDS = {
    "rfqSend": ("queueSupplierMessage", r"queue (?:eligible )?rfq invitations|جهز دعوات التسعير"),
    "poSend": ("queueSupplierMessage", r"queue (?:eligible )?purchase order messages|جهز رسائل أوامر الشراء"),
    "followups": (
        "queueSupplierMessage",
        r"queue (?:eligible )?supplier (?:reminders|follow-ups)|جهز تذكيرات الموردين",
    ),
    "sendNew": ("queueSupplierMessage", r"queue (?:those|their) invitations|جهز دعواتها"),
    "purchase": (
        "convert",
        r"(?:draft|create|prepare) (?:pos|purchase orders)(?: (?:from|for) approved (?:requests|requisitions))?|أنشئ أوامر شراء",
    ),
    "submit": (
        "submit",
        r"submit draft (?:orders|purchase orders|pos)(?: for approval)?|أرسل المسودات للموافقة",
    ),
    "chain": ("submit", r"submit (?:them|those|these)(?: for approval)?|أرسلها للموافقة"),
    "rfqDraft": (
        "createRFQ",
        r"(?:draft|prepare|create) rfqs(?: from approved requests)?|جهز طلبات عروض الأسعار",
    ),
    "match": ("match", r"(?:match|check and match) (?:pending |supplier )?(?:bills|invoices)|طابق الفواتير"),
    "bank": (
        "reconcileBank",
        r"(?:reconcile|match) (?:exact )?bank (?:matches|entries|transactions)|طابق المعاملات البنكية",
    ),
    "payments": (
        "paymentProposal",
        r"(?:draft|prepare|propose) (?:due payments|payment proposals?)(?: for due invoices)?|جهز مقترحات الدفع",
    ),
    "replenish": (
        "requisition",
        r"(?:handle|replenish|review) (?:stock )?shortages|restock low stock|عالج نقص المخزون",
    ),
    "forecast": ("forecastRequisition", r"forecast (?:reorders|purchase needs)|توقع احتياجات الشراء"),
}
SINGLE = {
    "draft po": ("convert", "PR"),
    "draft purchase order": ("convert", "PR"),
    "draft rfq": ("createRFQ", "PR"),
    "submit": ("submit", "PO"),
    "match": ("match", "BILL"),
    "أنشئ أمر شراء": ("convert", "PR"),
    "طابق": ("match", "BILL"),
    "أرسل للموافقة": ("submit", "PO"),
}


class Instruction(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    instruction: str = Field(min_length=1, max_length=800)
    revision: int


class Recipe(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    instruction: str = Field(default="", max_length=800)
    name: str = Field(default="", max_length=70)
    schedule: str = Field(default="", max_length=36)
    daily: bool = False
    replace: str = Field(default="", max_length=36)
    version: int = Field(default=0, ge=0)
    remove: str = Field(default="", max_length=36)


def parse(raw):
    steps = []
    for part in clauses(raw):
        original = normalize_task(part)
        phrase = original.lower()
        request = parse_request(original)
        if request:
            require(
                not any(x[0] == "requested" for x in steps),
                "Combine all requested items into one requisition.",
            )
            steps.append(request)
            continue
        field_edit = parse_edit(original) or conversational_edit(original, steps[-1] if steps else None)
        if field_edit:
            require(
                not any(
                    x[1:3] == field_edit[1:3] and x[3].get("item") == field_edit[3].get("item") for x in steps
                ),
                "Update each field once per record.",
            )
            steps.append(field_edit)
            continue
        update = re.fullmatch(
            r'(?:reschedule|move|change due date for|غيّر موعد) ((?:po|bill)-[0-9]{6,12}) (?:to|إلى) ([0-9]{4}-[0-9]{2}-[0-9]{2}) (?:because|بسبب) "([^"]{2,180})"',
            phrase,
        )
        qty = re.fullmatch(
            r'(?:set|change|عدّل) (pr-[0-9]{6,12}) (itm-[0-9]{6,12}) (?:quantity to|to|إلى) ([0-9]+(?:\.[0-9]{1,6})?) (?:because|بسبب) "([^"]{2,180})"',
            phrase,
        )
        if update or qty:
            ref = (update or qty)[1].upper()
            action = (
                ("reschedulePO" if ref.startswith("PO-") else "changeBillDue") if update else "adjustRequest"
            )
            require(not any(x[2] == ref and x[0] == "amend" for x in steps), "Duplicate amendment.")
            data = dict(due=update[2]) if update else dict(item=qty[2].upper(), qty=qty[3])
            steps.append(("amend", action, ref, dict(data, reason=original.split('"')[1])))
            continue
        direct = re.fullmatch(
            r'(.+?) ([a-z]+)-(\d{6,12})(?: (?:because|reason|بسبب) "([^"]{2,180})")?', phrase
        )
        if direct and direct[1] in DIRECT.keys() | WITH_REASON.keys():
            name, kind, num, reason = direct.groups()
            if reason:
                reason = original.split('"')[1]
            act, prefix = (DIRECT | WITH_REASON)[name]
            require(
                (kind.upper() == prefix or (prefix == "RFQ" and kind.upper() == "REQQUOTE"))
                and bool(reason and reason.strip()) == (name in WITH_REASON)
                and (reason is None or reason.strip()),
                'Check the document ID. For cancellation, closure or reservation release, add because "your reason".',
            )
            ref = kind.upper() + "-" + num
            require(not any(x[1:3] == (act, ref) for x in steps), "Duplicate target.")
            steps.append(("direct", act, ref, reason or ""))
            continue
        supplier = ""
        named = re.fullmatch(r'(.+?) (?:for supplier|للمورد) "([^"]{1,180})"', phrase)
        if named:
            phrase, supplier = named.groups()
        key = next((k for k, (_, p) in COMMANDS.items() if re.fullmatch(p, phrase)), None)
        if key:
            require(
                key != "chain" or (steps and steps[-1][1] == "convert"),
                "Submit them must immediately follow a draft order step.",
            )
            require(
                key != "sendNew" or (steps and steps[-1][0] == "rfqDraft"),
                "Queue those invitations must follow Draft RFQs.",
            )
            entry = (key, COMMANDS[key][0], "")
        else:
            m = re.fullmatch(r"(.+?) (?:for |from )?([a-z]+)-(\d{6,12})", phrase)
            require(
                m and m[1] in SINGLE and m[2].upper() == SINGLE[m[1]][1],
                "Unrecognized step. Check the action, document ID and any limits. Nothing was executed.",
            )
            action, prefix = SINGLE[m[1]]
            entry = (next(k for k, v in COMMANDS.items() if v[0] == action), action, prefix + "-" + m[3])
        require(
            not supplier
            or entry[0] in {"purchase", "rfqDraft", "submit", "match", "rfqSend", "poSend", "followups"},
            "Supplier scope is unavailable for this task.",
        )
        full = (*entry, supplier)
        require(full not in steps, "Remove duplicate instructions.")
        steps.append(full)
    keys = {k for k, _, _, _ in steps}
    require(
        "requested" not in keys or not keys.intersection({"replenish", "forecast"}),
        "Review manual quantities and recommendations separately.",
    )
    require(not {"forecast", "replenish"} <= keys, "Choose a single stock planning method.")
    require(not {"chain", "submit"} <= keys, "Choose only newly drafted orders or all drafts.")
    require(not {"sendNew", "rfqSend"} <= keys, "Choose new invitations or all invitations.")
    return steps


def routine_actor(user):
    from .auth import actor

    return dict(actor(user), manualOnly=user.access.get("manualOnly", []))


def ensure(identity, action):
    if action in RULES and RULES[action].manual:
        raise HTTPException(403, "This action requires manual entry.")
    required = {action}
    if action == "convert":
        required.add("order")
    if action == "convertSalesQuote":
        required.add("salesOrder")
    if required.intersection(identity.get("manualOnly", [])):
        raise HTTPException(403, "Your role requires manual entry for this operation.")
    if not allowed(identity, action):
        raise HTTPException(403, "Your current role does not permit " + action + ".")


def scoped_plan(db, user, state, body):
    from .visibility import restricted, command_data

    if restricted(user):
        for key, action, ref, data in parse(body.instruction):
            if key != "amend" or action not in RULES:
                raise HTTPException(403, "Private workflows support permitted field changes only.")
            ensure(routine_actor(user), action)
            require(not ref.startswith("@"), "Private views require record IDs.")
            command_data(db, user, state, action, dict(data, id=ref))
    return plan(state, routine_actor(user), body, user.rights)


def plan(state, identity, body, rights):
    from .assist import proposals, perform_step

    require(not state["settings"].get("automationPaused"), "Automation paused.")
    steps, report, generated = [], [], []
    paused = set(state["settings"].get("pausedWorkflows", []))
    require("routines" not in paused, "Routines are paused.")
    parsed = parse(body.instruction)
    for _, action, _, _ in parsed:
        ensure(identity, action)
        if action == "queueSupplierMessage":
            require("delivery" not in paused, "Delivery is paused.")
        if action in FINANCE | {
            "changeBillDue",
            "paymentProposal",
            "cancelPaymentProposal",
            "reconcileBank",
            "match",
        }:
            require("finance" not in paused, "Finance automation is paused.")
    touched = set()
    for index, (key, action, ref, supplier) in enumerate(parsed, 1):
        if key == "requested":
            options = [(action, resolve(state, supplier))]
            supplier = ""
        elif key == "amend":
            if action in RULES:
                ref = identify(state, action, ref)
                target = (action, ref, supplier.get("item"))
                require(target not in touched, "Choose one change per field and record.")
                touched.add(target)
            options = [(action, dict(supplier, id=ref))]
            supplier = ""
        elif key == "direct":
            data = {"id": ref}
            if supplier:
                data["reason"] = supplier
            supplier = ""
            options = [(action, data)]
        elif key == "sendNew":
            from .messaging import policy

            options = [
                (action, dict(source=i, purpose="rfq", channel=policy(state)["channel"])) for i in generated
            ]
        elif key == "chain":
            options = [("submit", dict(id=i)) for i in generated]
        else:
            options = proposals(state, key, identity)
            if ref:
                options = [
                    pair for pair in options if (pair[1].get("id") or pair[1].get("requisition")) == ref
                ]
                require(len(options) == 1, "Document unavailable or ineligible for " + action + ": " + ref)
        if supplier:
            selected = [
                s["id"]
                for s in state["suppliers"]
                if supplier.casefold()
                in (s["id"].casefold(), unicodedata.normalize("NFKC", s["name"]).casefold())
            ]
            require(len(selected) == 1, "Use one exact supplier name or ID.")
            sid = selected[0]
            if key in {"rfqSend", "poSend", "followups"}:
                matches = {
                    r["id"] for group in ("orders", "rfqs") for r in state[group] if r["supplier"] == sid
                }
                options = [pair for pair in options if pair[1]["source"] in matches]
            elif key == "purchase":
                owners = {i["id"]: i.get("supplier") for i in state["items"]}
                matches = {
                    r["id"]
                    for r in state["requisitions"]
                    if {owners.get(l["item"]) for l in r["lines"]} == {sid}
                }
                options = [pair for pair in options if pair[1]["id"] in matches]
            elif key == "rfqDraft":
                options = [pair for pair in options if pair[1]["supplier"] == sid]
            else:
                rows = state["orders" if key == "submit" else "invoices"]
                matches = {r["id"] for r in rows if r["supplier"] == sid}
                options = [pair for pair in options if pair[1]["id"] in matches]
            require(
                options,
                "No eligible records for this supplier. Mixed-supplier requests require manual review.",
            )
        generated = []
        require(
            len(options) + len(steps) <= 25, "More than 25 actions. Narrow the request before confirming."
        )
        report.append(dict(action=action, count=len(options), target=ref or supplier))
        for op, data in options:
            ensure(identity, op)
            effects = perform_step(state, op, data, identity)
            if op == "queueSupplierMessage":
                require(all(e.get("status") == "Queued" for e in effects), "Message no longer eligible.")
            if op in ("convert", "createRFQ"):
                generated.extend(x["id"] for x in effects)
            steps.append(
                dict(
                    action=op,
                    data=data,
                    effects=effects,
                    task=index,
                    token=effect_digest([index, op, data]),
                    workflow=dict(instruction=body.instruction, day=today(), rights=rights),
                )
            )
    return steps, report


def recipes(db, user):
    return [
        dict(id=r.ref, **r.data)
        for r in db.scalars(
            select(TeamEntry)
            .where(
                TeamEntry.tenant_id == user.tenant_id,
                TeamEntry.kind == "recipe",
                TeamEntry.data["owner"].astext == user.id,
            )
            .order_by(TeamEntry.updated.desc())
            .limit(30)
        )
    ]


def save_recipe(db, user, body):

    require(
        sum(bool(k) for k in (body.remove, body.schedule, body.replace)) <= 1, "Choose one routine action."
    )
    if body.replace:
        row = db.get(TeamEntry, (user.tenant_id, "recipe", body.replace))
        require(row and row.data["owner"] == user.id, "Routine unavailable.")
        require(
            body.version == row.data.get("version", 0), "Routine changed. Reload the routine before editing."
        )
        require(
            body.name
            and body.instruction
            and not any(
                r["id"] != body.replace and r["name"].casefold() == body.name.casefold()
                for r in recipes(db, user)
            ),
            "Choose a unique name and enter instructions.",
        )
        for _, op, _, _ in parse(body.instruction):
            ensure(routine_actor(user), op)
        row.data = dict(
            owner=user.id,
            name=body.name,
            instruction=body.instruction,
            daily=False,
            checked="",
            eligible=0,
            outcome="Manual",
            version=body.version + 1,
        )
    elif body.remove or body.schedule:
        row = db.get(TeamEntry, (user.tenant_id, "recipe", body.remove or body.schedule))
        require(row and row.data["owner"] == user.id, "Routine unavailable.")
        require(body.version == row.data.get("version", 0), "Routine changed. Reload before continuing.")
        if body.remove:
            db.delete(row)
        else:
            for _, op, _, _ in parse(row.data["instruction"]):
                if body.daily:
                    ensure(routine_actor(user), op)
            row.data = dict(
                row.data,
                daily=body.daily,
                checked="",
                outcome="Scheduled" if body.daily else "Manual",
                eligible=0,
            )
    else:
        for _, op, _, _ in parse(body.instruction):
            ensure(routine_actor(user), op)
        existing = recipes(db, user)
        require(
            body.name
            and len(existing) < 30
            and not any(r["name"].casefold() == body.name.casefold() for r in existing),
            "Choose a unique name. Limit 30 personal routines.",
        )
        db.add(
            TeamEntry(
                tenant_id=user.tenant_id,
                kind="recipe",
                ref=uid(),
                data=dict(owner=user.id, name=body.name, instruction=body.instruction),
            )
        )
    db.commit()
    return recipes(db, user)


def daily_review(db):
    """Simulate one due personal routine. Persist counts only. Never grant execution rights."""
    from .models import User, Tenant, now
    from .company_access import company_role
    from .team_access import policy
    from .visibility import restrictions
    from .repository import load
    from .config import settings
    from .domain import RuleError
    from sqlalchemy import func
    from datetime import datetime
    from zoneinfo import ZoneInfo

    day = datetime.now(ZoneInfo("Asia/Dubai")).date().isoformat()
    due = (
        TeamEntry.kind == "recipe",
        TeamEntry.data["daily"].astext == "true",
        func.coalesce(TeamEntry.data["checked"].astext, "") != day,
    )
    tenant = db.scalar(
        select(Tenant)
        .join(TeamEntry, TeamEntry.tenant_id == Tenant.id)
        .where(*due)
        .order_by(TeamEntry.updated)
        .with_for_update(of=Tenant, skip_locked=True)
        .limit(1)
    )
    if not tenant:
        return False
    entry = db.scalar(
        select(TeamEntry).where(TeamEntry.tenant_id == tenant.id, *due).order_by(TeamEntry.updated).limit(1)
    )
    if not entry:
        return False
    recipe = entry.data
    result = {"checked": day, "at": now().isoformat(), "revision": tenant.revision, "eligible": 0}
    try:
        user = db.get(User, recipe["owner"])
        require(user and user.active and user.role != "supplier", "Employee unavailable.")
        company_role(db, user, user.tenant_id)
        role = company_role(db, user, tenant.id)
        if role in ("admin", "finance") and (
            settings().environment == "production" or settings().require_privileged_mfa
        ):
            require(user.mfa_secret, "Verification required.")
        custom = policy(db, tenant.id, user.id, role)
        access = restrictions(db, tenant.id, user.id, role)
        require(
            access.get("scope", "standard") == "standard" and (custom is None or access.get("automate")),
            "Routine access disabled.",
        )
        require(
            not tenant.settings.get("automationPaused")
            and "routines" not in tenant.settings.get("pausedWorkflows", []),
            "Paused.",
        )
        identity = dict(
            id=user.id, name=user.name, role=role, custom=custom, manualOnly=access.get("manualOnly", [])
        )
        steps, _ = plan(
            load(db, tenant),
            identity,
            Instruction(instruction=recipe["instruction"], revision=tenant.revision),
            "simulation",
        )
        result.update(eligible=len(steps), outcome="Review ready" if steps else "Nothing due")
    except (RuleError, ValueError, HTTPException, KeyError):
        result.update(outcome="Needs review")
    entry.data = dict(recipe, **result)
    return True
