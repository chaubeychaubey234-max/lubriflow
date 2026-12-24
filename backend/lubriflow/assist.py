"""User-confirmed work. The preview and commit share the manual voucher rules."""

from collections import Counter
from copy import deepcopy
from datetime import date, timedelta
from typing import Literal, TypedDict

from fastapi import APIRouter, Depends, HTTPException, Query
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from .accounting import invoice_open
from .agent_goals import execute_goal
from . import routines
from .delivery_review import PreviewRequest, delivery_turn
from .agent_language import compile_batch
from .agent_mail import monitor_status
from .agent_mail import routes as quote_routes
from .agent_model import routes as model_routes
from .auth import actor, role, staff
from .bank_import import suggestions
from .finance import recorded_currency
from .company_access import company_role
from .cash_review import ProposalSelection, PaymentInstruction, interpret_payment, outlook, proposal
from .config import settings
from .db import Session, database
from .domain import (
    POSTED,
    RuleError,
    add_days,
    allowed,
    automation_plan,
    balance,
    dec,
    qualified,
    require,
    today,
    valid_date,
    match,
    get,
)
from .history import Movements, Settlements, groups, replay
from .job_history import history, recovery
from .messaging import fingerprint, policy, queue
from .models import AssistPlan, CompanyMembership, User, now
from .repository import load, save, tenant_lock
from .workflow_steps import apply_step

router = APIRouter(prefix="/api/assist")
TASKS = {
    "replenish": ("autoReorder", {"requisition", "forecastRequisition"}),
    "purchase": ("autoPO", {"convert"}),
    "match": ("autoMatch", {"match"}),
}


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid")
    task: Literal[
        "replenish",
        "purchase",
        "match",
        "payments",
        "bank",
        "followups",
        "award",
        "routine",
        "submit",
        "rfqDraft",
        "rfqSend",
        "poSend",
        "forecast",
    ]
    quote: str | None = None
    itemIds: list[str] | None = Field(default=None, min_length=1, max_length=25)
    selected: list[str] | None = Field(default=None, min_length=1, max_length=25)
    routine: (
        list[Literal["replenish", "forecast", "purchase", "rfqDraft", "match", "bank", "submit", "payments"]]
        | None
    ) = Field(default=None, min_length=1, max_length=4)


def payment_batches(state):
    day = today()
    bank = next((r for r in state["ledgers"] if r["id"] == "LED-BANK" and r.get("active", True)), None)
    if not bank:
        return []
    currency = bank.get("currency") or state["settings"]["currency"]
    reserved = {
        (line.get("collection", "invoices"), line["invoice"])
        for proposal in state["paymentProposals"]
        if proposal["status"] in {"Pending review", "Approved"}
        for line in proposal["lines"]
    }
    invoices = []
    for collection in ("invoices", "accountingDocuments"):
        for row in state[collection]:
            if collection == "accountingDocuments" and row.get("side") != "supplier":
                continue
            if (
                row["status"] not in POSTED
                or row["due"] > day
                or row.get("currency", state["settings"]["currency"]) != currency
                or (collection, row["id"]) in reserved
            ):
                continue
            outstanding = (
                balance(state, row)
                if collection == "invoices"
                else invoice_open(state, "supplier", row["id"])[1]
            )
            if outstanding > 0:
                invoices.append((row["due"], collection, row["id"]))
    selected = [dict(collection=c, invoice=i) for _, c, i in sorted(invoices)[:25]]
    return (
        [("paymentProposal", dict(invoices=selected, scheduledFor=day, bankLedger=bank["id"]))]
        if selected
        else []
    )


def bank_matches(state):
    matches = []
    base_currency = state["settings"]["currency"]
    ledgers = {ledger["id"]: ledger for ledger in state["ledgers"]}
    for row in state["bankStatements"]:
        if row["status"] != "Unreconciled" or not row.get("reference", "").strip():
            continue
        ledger = ledgers.get(row["bankLedger"])
        if not ledger or not ledger.get("active", True):
            continue
        currency = ledger.get("currency") or base_currency
        if row.get("currency", currency) != currency:
            continue
        result = suggestions(state, row["id"])
        if result["searchLimited"] or result["ambiguous"] or len(result["exactCandidates"]) != 1:
            continue
        candidate = result["exactCandidates"][0]
        voucher = next(v for v in state[candidate["collection"]] if v["id"] == candidate["transaction"])
        if recorded_currency(state,voucher)!=currency:
            continue
        if candidate["exactReference"] and candidate["date"] == row["date"]:
            matches.append(
                dict(
                    statement=row["id"],
                    collection=candidate["collection"],
                    transaction=candidate["transaction"],
                )
            )
    # Two bank rows must never lay claim to the same voucher in one preview.
    counts = Counter((m["collection"], m["transaction"]) for m in matches)
    return [("reconcileBank", m) for m in matches if counts[m["collection"], m["transaction"]] == 1]


def supplier_followups(state, identity):
    sandbox = deepcopy(state)
    channel = policy(sandbox)["channel"]
    commands = []
    for purpose, collection in (
        ("rfqReminder", "rfqs"),
        ("ackReminder", "orders"),
        ("deliveryChase", "orders"),
    ):
        for row in sandbox[collection]:
            try:
                queue(sandbox, purpose, row["id"], channel, identity)
            except RuleError:
                continue
            commands.append(
                ("queueSupplierMessage", dict(source=row["id"], purpose=purpose, channel=channel))
            )
            if len(commands) == 25:
                return commands
    return commands


def initial_messages(state, purpose, identity):
    sandbox = deepcopy(state)
    channel = policy(sandbox)["channel"]
    commands = []
    for row in sandbox["rfqs" if purpose == "rfq" else "orders"]:
        if any(
            m["source"] == row["id"] and m["purpose"] == purpose and m["sourceRevision"] == fingerprint(row)
            for m in sandbox["communications"]
        ):
            continue
        try:
            queue(sandbox, purpose, row["id"], channel, identity)
        except RuleError:
            continue
        commands.append(("queueSupplierMessage", dict(source=row["id"], purpose=purpose, channel=channel)))
        if len(commands) == 25:
            break
    return commands


def rfq_drafts(state):
    items = {i["id"]: i for i in state["items"]}
    suppliers = {s["id"] for s in state["suppliers"] if qualified(s)}
    commands = []
    for request in state["requisitions"]:
        if request["status"] != "Approved":
            continue
        groups = {}
        for line in request["lines"]:
            supplier = items[line["item"]]["supplier"]
            if supplier in suppliers:
                groups.setdefault(supplier, []).append(dict(item=line["item"], qty=line["qty"], price=0))
        for supplier, lines in groups.items():
            if len(lines) != len(request["lines"]) or any(
                r.get("requisition") == request["id"] and r["status"] != "Closed" for r in state["rfqs"]
            ):
                continue
            note = "Requisition " + request["id"]
            commands.append(
                (
                    "createRFQ",
                    dict(
                        supplier=supplier,
                        note=note,
                        lines=lines,
                        requisition=request["id"],
                        due=add_days(today(), 7),
                    ),
                )
            )
    return commands


def proposals(state, task, identity, quote=None):
    require(not state["settings"].get("automationPaused"), "Automation is paused.")
    if task == "award":
        if not allowed(identity, "award"):
            raise HTTPException(403, "Your role cannot award a quotation.")
        require(bool(quote), "Choose a quotation to preview.")
        return [("award", {"id": quote})]
    require(quote is None, "Quotation selection applies only to quotation awards.")
    if task == "routine":
        # Do not send messages, release money or approve on behalf of the user.
        choices = [
            proposals(state, key, identity)[:6]
            for key, action in (
                ("replenish", "requisition"),
                ("purchase", "convert"),
                ("match", "match"),
                ("bank", "reconcileBank"),
            )
            if allowed(identity, action)
        ]
        return [entry for group in choices for entry in group]
    if task in {"submit", "rfqDraft", "rfqSend", "poSend"}:
        permission = {"submit": "submit", "rfqDraft": "createRFQ"}.get(task, "queueSupplierMessage")
        if not allowed(identity, permission):
            raise HTTPException(403, "Your role cannot prepare this task.")
        if task == "submit":
            return [("submit", {"id": row["id"]}) for row in state["orders"] if row["status"] == "Draft"]
        if task == "rfqDraft":
            return rfq_drafts(state)
        return initial_messages(state, "rfq" if task == "rfqSend" else "po", identity)
    if task in {"payments", "bank", "followups"}:
        action = {
            "payments": "paymentProposal",
            "bank": "reconcileBank",
            "followups": "queueSupplierMessage",
        }[task]
        if not allowed(identity, action):
            raise HTTPException(403, "Your role cannot prepare this task.")
        if task == "payments":
            return payment_batches(state)
        if task == "bank":
            return bank_matches(state)
        return supplier_followups(state, identity)
    # Manual stock instructions select a specific method without changing company policy.
    sandbox = dict(state, settings=dict(state["settings"]))
    if task == "replenish":
        sandbox["settings"]["reorderMethod"] = "threshold"
    if task == "forecast":
        if not allowed(identity, "forecastRequisition"):
            raise HTTPException(403, "Forecast planning requires purchasing access.")
        task = "replenish"
        sandbox["settings"]["reorderMethod"] = "forecast"
    flag, actions = TASKS[task]
    sandbox["settings"].update(
        mode="automatic", autoReorder=False, autoPO=False, autoMatch=False, autoApprove=False
    )
    sandbox["settings"][flag] = True
    result = [
        (action, data)
        for action, data in automation_plan(sandbox)
        if action in actions and allowed(identity, action)
    ]

    if task == "replenish":
        result.sort(key=stock_id)
    return result


def stock_id(pair):
    action, data = pair
    return data["item"] if action == "forecastRequisition" else data["lines"][0]["item"]


@router.get("/stock")
def stock_candidates(user=Depends(staff), db=Depends(database)):
    role(user, "admin", "buyer")
    tenant = tenant_lock(db, user.tenant_id, read_only=True)
    state = load(db, tenant)
    rows = []
    offered = {stock_id(pair): pair[1]["lines"][0] for pair in proposals(state, "replenish", actor(user))}
    covered = {}
    for collection in ("orders", "requisitions"):
        covered[collection] = {
            line["item"]
            for row in state[collection]
            if row["status"] not in {"Rejected", "Converted", "Cancelled", "Closed", "Received"}
            for line in row["lines"]
        }
    for item in sorted(state["items"], key=lambda row: row["id"]):
        key = item["id"]
        line = offered.get(key)
        reason = (
            "eligible"
            if line
            else "sufficient"
            if item["stock"] >= item["reorder"]
            else "orders"
            if key in covered["orders"]
            else "requisitions"
            if key in covered["requisitions"]
            else "blocked"
        )
        rows.append(
            dict(
                id=key,
                reason=reason,
                qty=line["qty"] if line else 0,
                value=str(dec(line["price"]) * dec(line["qty"]) * (1 - dec(line.get("discount", 0)) / 100))
                if line
                else "0",
            )
        )
    return dict(
        rows=rows,
        counts=Counter(row["reason"] for row in rows),
        revision=tenant.revision,
        scheduledMethod=state["settings"].get("reorderMethod", "threshold"),
    )


def perform_step(state, action, data, identity):
    if action in {"historicalSettlement", "historicalMovement"}:
        return replay(state, action, data, identity)
    _, effects = apply_step(state, action, data, identity)
    return effects


@router.get("/invoice-checks")
def invoice_checks(user=Depends(staff), db=Depends(database)):
    role(user, "admin", "finance")
    tenant = tenant_lock(db, user.tenant_id, read_only=True)
    state = load(db, tenant)
    rows = []
    for bill in state["invoices"]:
        if bill["status"] not in {"Exception", "Matched", "Pending match"}:
            continue
        evidence = dict(number=bill["number"], due=bill["due"], status=bill["status"])
        reason = match(state, bill, evidence)
        evidence["needsRefresh"] = bill["status"] == "Pending match" or reason != bill.get("reason", "")
        rows.append(evidence)
    return dict(
        rows=sorted(rows, key=lambda r: (not r["errors"], r["due"], r["invoice"])), revision=tenant.revision
    )


@router.get("/cash")
def cash_report(user=Depends(staff), db=Depends(database)):
    role(user, "admin", "finance")
    tenant = tenant_lock(db, user.tenant_id, read_only=True)
    return dict(company=tenant.id, revision=tenant.revision, **outlook(load(db, tenant), today()))


@router.post("/cash/instruction")
def payment_instruction(body: PaymentInstruction, user=Depends(staff), db=Depends(database)):
    role(user, "admin", "finance")
    tenant = tenant_lock(db, user.tenant_id)
    state = load(db, tenant)
    selection, rows = interpret_payment(state, tenant, body)
    data = proposal(state, tenant, selection)
    effects = perform_step(state, "paymentProposal", data, actor(user))
    result = store_preview(db, tenant, user, [dict(action="paymentProposal", data=data, effects=effects)])
    return dict(**result, scopeRows=rows, original=body.instruction)


@router.post("/cash/preview")
def cash_preview(body: ProposalSelection, user=Depends(staff), db=Depends(database)):
    role(user, "admin", "finance")
    tenant = tenant_lock(db, user.tenant_id)
    state = load(db, tenant)
    data = proposal(state, tenant, body)
    effects = perform_step(state, "paymentProposal", data, actor(user))
    return store_preview(db, tenant, user, [dict(action="paymentProposal", data=data, effects=effects)])


@router.post("/plans")
def prepare(body: Request, user=Depends(staff), db=Depends(database)):
    tenant = tenant_lock(db, user.tenant_id)
    state = load(db, tenant)
    identity = actor(user)
    steps = []
    from .workflow_steps import effect_digest

    blocked = []
    counts = {}

    def batch(key, limit):
        options = proposals(state, key, identity, body.quote)
        total = len(options)
        if body.itemIds:
            require(key in {"forecast", "replenish"} and body.task == key, "Choose one stock method.")
            wanted = set(body.itemIds)
            options = [pair for pair in options if stock_id(pair) in wanted]
            require(
                len(options) == len(body.itemIds) == len(wanted),
                "Stock eligibility changed. Refresh the selection.",
            )
        counts[key] = dict(
            eligible=total, selected=min(limit, len(options)), remaining=total - min(limit, len(options))
        )
        return options[:limit]

    if body.routine is not None:
        require(body.task == "routine" and body.quote is None, "Choose a routine to combine tasks.")
        keys = set(body.routine)
        require(len(keys) == len(body.routine), "Choose a task once.")
        require(not {"replenish", "forecast"} <= keys, "Choose one replenishment method.")
        require(not {"purchase", "rfqDraft"} <= keys, "Choose RFQs or draft orders for approved requests.")
        candidates = []
        for key in body.routine:
            candidates.extend(batch(key, 6))
    else:
        if body.task == "routine":
            require(not body.itemIds and not body.quote, "Choose valid routine options.")
            candidates = []
            for key, permission in (
                ("replenish", "requisition"),
                ("purchase", "convert"),
                ("match", "match"),
                ("bank", "reconcileBank"),
            ):
                if allowed(identity, permission):
                    candidates.extend(batch(key, 6))
        else:
            candidates = batch(body.task, 25)
    selected = set(body.selected or [])
    for action, data in candidates:
        token = effect_digest([action, data])
        if selected and token not in selected:
            continue
        try:
            effects = perform_step(state, action, data, identity)
        except RuleError as exc:
            if body.task not in {"routine", "submit", "rfqDraft"} or selected:
                raise
            blocked.append(
                dict(action=action, reference=data.get("id") or data.get("note") or action, reason=str(exc))
            )
            continue
        step = dict(action=action, data=data, effects=effects, token=token)
        if action == "match":
            step["evidence"] = {}
            match(state, get(state, "invoices", data["id"]), step["evidence"])
        steps.append(step)
    require(not selected or len(steps) == len(selected), "Selection changed. Prepare a new preview.")
    summary = dict(
        counts=counts,
        eligible=sum(c["eligible"] for c in counts.values()),
        selected=len(steps),
        remaining=sum(c["eligible"] for c in counts.values()) - len(steps) - len(blocked),
        blocked=blocked,
    )
    if not steps:
        return dict(steps=[], id=None, **summary)
    return dict(store_preview(db, tenant, user, steps), **summary)


def store_preview(db, tenant, user, steps):
    plan = AssistPlan(
        tenant_id=tenant.id,
        user_id=user.id,
        revision=tenant.revision,
        expires=now() + timedelta(minutes=10),
        steps=steps,
    )
    db.add(plan)
    db.flush()
    response = dict(id=plan.id, revision=plan.revision, expires=plan.expires.isoformat(), steps=steps)
    db.commit()
    return response


class HistoricalInvoice(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    side: Literal["supplier", "customer"]
    party: str = Field(min_length=1)
    reference: str = Field(min_length=1)
    date: str
    due: str
    account: str = Field(min_length=1)
    amount: str
    taxAmount: str
    gross: str
    reason: str = Field(min_length=1)


class InvoiceImport(BaseModel):
    model_config = ConfigDict(extra="forbid")
    revision: int
    rows: list[HistoricalInvoice] = Field(min_length=1, max_length=100)


class JournalLine(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    reference: str = Field(min_length=1)
    date: str
    reason: str = Field(min_length=1)
    account: str = Field(min_length=1)
    debit: str
    credit: str


class JournalImport(BaseModel):
    model_config = ConfigDict(extra="forbid")
    revision: int
    rows: list[JournalLine] = Field(min_length=2, max_length=200)


@router.post("/journal-import")
def preview_journals(body: JournalImport, user=Depends(staff), db=Depends(database)):
    role(user, "admin")
    tenant = tenant_lock(db, user.tenant_id)
    require(tenant.revision == body.revision, "Workspace changed. Refresh before saving.")
    state = load(db, tenant)
    require(not state["settings"].get("automationPaused"), "Automation is paused.")
    require(state["settings"]["currency"] == "AED", "This import requires an AED company.")
    groups = {}
    for row in body.rows:
        require(valid_date(row.date) <= today(), "Future vouchers cannot be imported.")
        group = groups.setdefault(
            row.reference,
            dict(reference=row.reference, date=row.date, reason=row.reason, currency="AED", entries=[]),
        )
        require(
            group["date"] == row.date and group["reason"] == row.reason,
            "Rows with the same reference must share a date and narration.",
        )
        group["entries"].append(dict(account=row.account, debit=row.debit or "0", credit=row.credit or "0"))
    steps = []
    for data in groups.values():
        effects = perform_step(state, "accountingVoucher", data, actor(user))
        steps.append(dict(action="accountingVoucher", data=data, effects=effects))
    return store_preview(db, tenant, user, steps)


@router.post("/invoice-import")
def preview_import(body: InvoiceImport, user=Depends(staff), db=Depends(database)):
    role(user, "admin")
    tenant = tenant_lock(db, user.tenant_id)
    require(tenant.revision == body.revision, "Workspace changed. Refresh before saving.")
    state = load(db, tenant)
    require(not state["settings"].get("automationPaused"), "Automation is paused.")
    require(state["settings"]["currency"] == "AED", "This import requires an AED company.")
    steps = []
    for index, row in enumerate(body.rows, 1):
        try:
            require(valid_date(row.date) <= today(), "Future invoices cannot be imported.")
            valid_date(row.due)
            data = row.model_dump(exclude={"gross"})
            data["currency"] = "AED"
            if row.side == "supplier":
                require(
                    not any(
                        i["supplier"] == row.party and i["number"].casefold() == row.reference.casefold()
                        for i in state["invoices"]
                    ),
                    "Supplier invoice already exists in purchases.",
                )
            else:
                require(
                    not any(
                        i["customer"] == row.party and i["number"].casefold() == row.reference.casefold()
                        for i in state["salesInvoices"]
                    ),
                    "Customer invoice already exists in sales.",
                )
            effects = perform_step(state, "accountingInvoice", data, actor(user))
            require(dec(effects[0]["amount"]) == dec(row.gross), "Gross differs from net plus tax.")
        except RuleError as exc:
            raise RuleError(f"Invoice row {index} — {exc}") from None
        steps.append(dict(action="accountingInvoice", data=data, effects=effects))
    return store_preview(db, tenant, user, steps)


def preview_history(db, user, revision, action, rows):
    role(user, "admin")
    tenant = tenant_lock(db, user.tenant_id)
    require(tenant.revision == revision, "Workspace changed. Refresh before saving.")
    require(not tenant.settings.get("automationPaused"), "Automation is paused.")
    state = load(db, tenant)
    steps = []
    for n, data in enumerate(rows, 1):
        try:
            effects = perform_step(state, action, data, actor(user))
        except RuleError as exc:
            raise RuleError(f"Transaction {n} — {exc}") from None
        steps.append(dict(action=action, data=data, effects=effects))
    return store_preview(db, tenant, user, steps)


@router.post("/settlement-import")
def preview_settlements(body: Settlements, user=Depends(staff), db=Depends(database)):
    return preview_history(db, user, body.revision, "historicalSettlement", groups(body.rows))


@router.post("/movement-import")
def preview_movements(body: Movements, user=Depends(staff), db=Depends(database)):
    return preview_history(db, user, body.revision, "historicalMovement", [r.model_dump() for r in body.rows])


@router.get("/recipes")
def list_recipes(user=Depends(staff),db=Depends(database)):
    return routines.recipes(db,user)


@router.post("/recipes")
def save_recipe(body:routines.Recipe,user=Depends(staff),db=Depends(database)):
    tenant_lock(db,user.tenant_id)
    from .auth import verify_current_rights
    verify_current_rights(db,user)
    return routines.save_recipe(db,user,body)


@router.post("/workflow")
def workflow(body:routines.Instruction,user=Depends(staff),db=Depends(database)):
    tenant=tenant_lock(db,user.tenant_id)
    from .auth import verify_current_rights
    verify_current_rights(db,user)
    require(body.revision==tenant.revision,"Workspace changed. Refresh before planning.")
    steps,report=routines.plan(load(db,tenant),routines.routine_actor(user),body,user.rights)
    result=store_preview(db,tenant,user,steps) if steps else dict(steps=[],id=None)
    return dict(result,report=report,instruction=body.instruction)


@router.post("/plans/{plan_id}/confirm")
def confirm(plan_id: str, user=Depends(staff), db=Depends(database)):
    tenant = tenant_lock(db, user.tenant_id)
    from .auth import verify_current_rights
    verify_current_rights(db,user)
    plan = db.get(AssistPlan, plan_id)
    if not plan or plan.tenant_id != tenant.id or plan.user_id != user.id:
        raise HTTPException(404, "Plan unavailable.")
    workflow=plan.steps[0].get("workflow") if plan.steps else None
    if getattr(user,"custom",None) is not None and not workflow:
        raise HTTPException(403,"Prepare a fresh role-scoped workflow.")
    if workflow and workflow["rights"]!=user.rights:
        raise HTTPException(409,"Your permissions changed. Prepare a new workflow.")
    require(not any(step.get("goal") for step in plan.steps), "Use the delegation endpoint.")
    if plan.receipt:
        return plan.receipt
    if plan.expires <= now() or plan.revision != tenant.revision:
        raise HTTPException(409, "This preview expired or the workspace changed. Prepare a new preview.")
    require(not tenant.settings.get("automationPaused"), "Automation is paused.")
    state = load(db, tenant)
    if workflow:
        require(workflow["day"]==today(),"Business date changed. Prepare a new workflow.")
        verified,_=routines.plan(deepcopy(state),routines.routine_actor(user),routines.Instruction(instruction=workflow["instruction"],revision=plan.revision),user.rights)
        require(verified==plan.steps,"Eligible actions changed. Prepare a new workflow.")
    for step in plan.steps:
        effects = perform_step(state, step["action"], step["data"], actor(user))
        if effects != step["effects"]:
            raise HTTPException(409, "The proposed results changed. Prepare a new preview.")
    save(db, tenant, state)
    receipt = dict(
        id=plan.id, completed=len(plan.steps), revision=tenant.revision, confirmedAt=now().isoformat()
    )
    if workflow:
        receipt.update(status="Completed",goal="Confirmed workflow",stepCount=len(plan.steps),
            scope=[dict(task=s["task"],action=s["action"],references=[e.get("id") for e in s["effects"]]) for s in plan.steps],
            records=list(dict.fromkeys(e["id"] for s in plan.steps for e in s["effects"] if e.get("id"))),
            finishedAt=now().isoformat())
    plan.receipt = receipt
    db.commit()
    return receipt


# A delegated order batch is a durable, user-confirmed plan. The receipt and
# business records transition together in a single PostgreSQL transaction.
@router.post("/orders/preview")
def plan_orders(user=Depends(staff), db=Depends(database)):
    tenant = tenant_lock(db, user.tenant_id)
    state = load(db, tenant)
    identity = actor(user)
    require(allowed(identity, "convert") and allowed(identity, "submit"), "Purchasing access required.")
    steps = []
    candidates = proposals(state, "purchase", identity)
    for action, data in candidates[:10]:
        created = deepcopy(perform_step(state, action, data, identity))
        require(bool(created), "No orders produced.")
        steps.append(dict(action=action, data=data, effects=created, goal="orders"))
        for order in created:
            target = dict(id=order["id"])
            effects = perform_step(state, "submit", target, identity)
            steps.append(dict(action="submit", data=target, effects=effects, goal="orders"))
    if not steps:
        return dict(id=None, steps=[])
    return dict(store_preview(db, tenant, user, steps), remaining=max(0, len(candidates) - 10))


@router.post("/goals/preview")
def preview_goal(body: PreviewRequest, user=Depends(staff), db=Depends(database)):
    require(allowed(actor(user), "convert") and allowed(actor(user), "submit"), "Purchasing access required.")
    tenant = tenant_lock(db, user.tenant_id)
    state = load(db, tenant)
    goal = delivery_turn(body, state, tenant)
    if isinstance(goal, dict):
        return goal
    preview = compile_batch(state, actor(user), goal)
    if not preview["steps"]:
        cfg = settings()
        preview["modelAvailable"] = bool(
            cfg.agent_model_url
            and cfg.agent_model_name
            and user.tenant_id in cfg.agent_model_companies
            and tenant.settings.get("aiProcessingConsent") is True
        )
        return preview
    return dict(
        store_preview(db, tenant, user, preview["steps"]),
        **{k: v for k, v in preview.items() if k != "steps"},
    )


def owned_order_plan(db, user, plan_id):
    plan = db.get(AssistPlan, plan_id, with_for_update=True)
    if (
        not plan
        or plan.tenant_id != user.tenant_id
        or plan.user_id != user.id
        or not plan.steps
        or any(not s.get("goal") for s in plan.steps)
    ):
        raise HTTPException(404, "Order plan unavailable.")
    return plan


@router.post("/orders/{plan_id}/delegate")
def delegate(plan_id: str, user=Depends(staff), db=Depends(database)):
    plan = owned_order_plan(db, user, plan_id)
    tenant = tenant_lock(db, user.tenant_id)
    if plan.receipt:
        return plan.receipt
    require(allowed(actor(user), "convert") and allowed(actor(user), "submit"), "Purchasing access required.")
    require(not tenant.settings.get("automationPaused"), "Automation is paused.")
    if plan.expires <= now() or plan.revision != tenant.revision:
        raise HTTPException(409, "Preview changed or expired. Review again.")
    require("delegated" not in tenant.settings.get("pausedWorkflows", []), "Delegated work paused.")
    plan.receipt = dict(
        id=plan.id,
        status="Queued",
        goal="batch" if plan.steps[-1].get("task", 1) > 1 else plan.steps[0]["goal"],
        role=user.role,
        stepCount=len(plan.steps),
        previewExpires=plan.expires.isoformat(),
        scope=[
            dict(
                task=s.get("task", 1),
                action=s["action"],
                references=[r.get("id") or r.get("source") for r in s["effects"]],
            )
            for s in plan.steps
        ],
        confirmedAt=now().isoformat(),
    )
    db.commit()
    return plan.receipt


@router.get("/orders")
def order_history(
    user=Depends(staff),
    db=Depends(database),
    page: int = Query(0, ge=0, le=100000),
    search: str = Query("", max_length=100),
    status: str = Query("", max_length=50),
    goal: str = Query("", max_length=50),
    start: date | None = None,
    end: date | None = None,
):
    require(allowed(actor(user), "convert") and allowed(actor(user), "submit"), "Purchasing access required.")
    return dict(history(db, user, page, search, status, goal, start, end), monitor=monitor_status(db, user))


@router.post("/orders/{plan_id}/cancel")
def cancel_order_job(plan_id: str, user=Depends(staff), db=Depends(database)):
    plan = owned_order_plan(db, user, plan_id)
    if plan.receipt and plan.receipt.get("status") in {"Queued", "Waiting for approval"}:
        plan.receipt = dict(plan.receipt, status="Cancelled", finishedAt=now().isoformat())
        db.commit()
    return plan.receipt or {}


class OrderWork(TypedDict, total=False):
    identity: dict
    orders: list[str]
    result: dict


def run_order_job(db, tenant, plan):
    waiting = plan.receipt["status"] == "Waiting for approval"

    def authorize(_work: OrderWork):
        user = db.get(User, plan.user_id, with_for_update=True)
        require(user is not None and user.active and user.role != "supplier", "Access changed.")
        for company in sorted({user.tenant_id, tenant.id}):
            db.get(CompanyMembership, (user.id, company), with_for_update=True)
            company_role(db, user, company)
        current = company_role(db, user, tenant.id)
        from .team_access import policy
        require(policy(db,tenant.id,user.id,current) is None,"Custom role now restricts delegated work.")
        require(current == plan.receipt["role"], "Role changed.")
        cfg = settings()
        if current in ("admin", "finance") and (
            cfg.environment == "production" or cfg.require_privileged_mfa
        ):
            require(bool(user.mfa_secret), "Two-step verification required.")
        require(
            not tenant.settings.get("automationPaused")
            and "delegated" not in tenant.settings.get("pausedWorkflows", []),
            "Automation paused.",
        )
        if waiting:
            require(plan.receipt["deadline"] > now().isoformat(), "Approval window expired.")
        else:
            require(plan.expires > now(), "Preview expired.")
            require(tenant.revision == plan.revision, "Revision changed.")
        return {"identity": dict(id=user.id, name=user.name, role=current)}

    def execute(work: OrderWork):
        state = load(db, tenant)
        for step in plan.steps:
            if digest := step.get("mailDigest"):
                from .models import QuoteInbox

                inbox = db.get(QuoteInbox, tenant.id, with_for_update=True)
                require(
                    inbox and any(i["digest"] == digest for i in inbox.snapshot["pending"]),
                    "Reply already reviewed.",
                )
        if plan.steps[0]["goal"] != "orders":
            result = execute_goal(state, work["identity"], plan, waiting)
            if not waiting or result["status"] != "Waiting for approval":
                save(db, tenant, state)
            return {"result": result}
        created, submitted = [], []
        for step in plan.steps:
            action = step["action"]
            require(
                step.get("goal") == "orders"
                and action in ("convert", "submit")
                and allowed(work["identity"], action),
                "Action unavailable.",
            )
            if action == "submit":
                target = step["data"]["id"]
                require(target in created and target not in submitted, "Order outside this batch.")
                submitted.append(target)
            effects = perform_step(state, action, step["data"], work["identity"])
            require(effects == step["effects"], "Results changed.")
            if action == "convert":
                created.extend(row["id"] for row in effects)
        require(bool(created) and created == submitted, "Incomplete order batch.")
        require(
            all(
                any(o["id"] == key and o["status"] == "Pending approval" for o in state["orders"])
                for key in submitted
            ),
            "Approval handoff failed.",
        )
        save(db, tenant, state)
        return {"result": dict(status="Submitted", orders=submitted)}

    graph = StateGraph(OrderWork)
    graph.add_node("authorize", authorize)
    graph.add_node("execute", execute)
    graph.add_edge(START, "authorize")
    graph.add_edge("authorize", "execute")
    graph.add_edge("execute", END)
    return graph.compile().invoke({"orders": []})["result"]


def order_once(resume=False):
    with Session.begin() as db:
        condition = AssistPlan.receipt["status"].astext == "Queued"
        if resume:
            condition = (AssistPlan.receipt["status"].astext == "Waiting for approval") & (
                AssistPlan.receipt["nextCheck"].astext <= now().isoformat()
            )
        plan = db.scalar(
            select(AssistPlan)
            .where(condition)
            .order_by(AssistPlan.expires)
            .with_for_update(skip_locked=True)
            .limit(1)
        )
        if not plan:
            return False
        stamp = now().isoformat()
        plan.receipt = dict(plan.receipt, startedAt=plan.receipt.get("startedAt", stamp), lastCheckedAt=stamp)
        try:
            with db.begin_nested():
                tenant = tenant_lock(db, plan.tenant_id)
                result = run_order_job(db, tenant, plan)
                receipt = dict(plan.receipt, revision=tenant.revision)
                if result["status"] == "Waiting for approval":
                    receipt.setdefault("waitingSince", stamp)
                    receipt.setdefault("deadline", (now() + timedelta(days=7)).isoformat())
                    receipt["nextCheck"] = (now() + timedelta(seconds=30)).isoformat()
                else:
                    receipt["finishedAt"] = now().isoformat()
                if resume and result.get("records"):
                    result["records"] = receipt["records"] + result["records"]
                    result["orders"] = receipt["orders"]
                    result["messages"] = receipt.get("messages", []) + result["messages"]
                plan.receipt = dict(receipt, **result)
        except (RuleError, HTTPException) as exc:
            plan.receipt = dict(
                plan.receipt,
                status="Review required",
                recovery=recovery(exc, plan),
                finishedAt=now().isoformat(),
            )
        except Exception:
            import logging

            logging.getLogger(__name__).exception("Order job failed %s", plan.id)
            plan.receipt = dict(
                plan.receipt,
                status="Failed",
                recovery=recovery("unexpected", plan),
                finishedAt=now().isoformat(),
            )
    return True


quote_routes(router, store_preview)

model_routes(router)
