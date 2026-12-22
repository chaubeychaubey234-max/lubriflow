"""User-owned job supervision. Filters on old receipts never hide active work."""

from sqlalchemy import func, select

from .domain import require
from .models import RECORDS, AssistPlan

ACTIVE = ("Queued", "Waiting for approval")
PAGE = 20


def history(db, user, page, search, status, goal, start, end):
    receipt = AssistPlan.receipt
    state = receipt["status"].astext
    own = (AssistPlan.user_id == user.id, AssistPlan.tenant_id == user.tenant_id)
    order = (receipt["confirmedAt"].astext.desc(), AssistPlan.id.desc())
    active = list(db.scalars(select(receipt).where(*own, state.in_(ACTIVE)).order_by(*order)))
    terminal = select(receipt).where(*own, state.is_not(None), ~state.in_(ACTIVE))
    if search:
        term = search.strip().lower()
        terminal = terminal.where(
            AssistPlan.id.icontains(term, autoescape=True)
            | receipt["records"].astext.icontains(term, autoescape=True)
            | receipt["orders"].astext.icontains(term, autoescape=True)
        )
    if status:
        terminal = terminal.where(state == status)
    if goal:
        terminal = terminal.where(receipt["goal"].astext == goal)
    if start:
        terminal = terminal.where(receipt["confirmedAt"].astext >= start.isoformat())
    if end:
        terminal = terminal.where(receipt["confirmedAt"].astext < end.isoformat() + "T99")
    require(not (start and end and start > end), "Check date range.")
    results = list(db.scalars(terminal.order_by(*order).offset(page * PAGE).limit(PAGE + 1)))
    jobs = active + results[:PAGE]
    ids = {key for job in jobs for key in job.get("records", [])}
    updates = {}
    if ids:
        for name in ("communications", "rfqs", "orders", "quotes", "requisitions"):
            model = RECORDS[name]
            for row in db.scalars(
                select(model.payload).where(model.tenant_id == user.tenant_id, model.id.in_(ids))
            ):
                updates[row["id"]] = dict(
                    collection=name,
                    **{
                        k: row[k]
                        for k in ("id", "status", "quote", "date", "createdBy", "approvalRoute")
                        if k in row
                    },
                )
    for job in jobs:
        if "records" in job:
            job["updates"] = [updates[k] for k in job["records"] if k in updates]
    counts = dict(
        db.execute(select(state, func.count()).where(*own, state.is_not(None)).group_by(state)).all()
    )
    return dict(
        jobs=jobs,
        active=active,
        history=jobs[len(active) :],
        page=page,
        hasNext=len(results) > PAGE,
        counts=counts,
    )


# Rules deliberately use a closed vocabulary. Do not expose exception text or provider responses.
REASONS = [
    ("paused", "automation_paused", "Ask an administrator to review the pause."),
    ("approval window", "approval_expired", "Check the pending orders and request a new approval."),
    ("rejected", "approval_rejected", "Review the rejection with the approver."),
    ("order status", "order_changed", "Check the current order status before preparing another action."),
    ("contact", "contact_changed", "Verify the supplier recipient before previewing again."),
    ("qualification", "qualification_changed", "Review supplier qualification."),
    ("revision", "revision_changed", "Compare current records against the preview."),
    ("expired", "preview_expired", "Prepare a new preview."),
    (
        "permission|access|role|two-step",
        "permission_changed",
        "Ask the company administrator to check access.",
    ),
    ("duplicate|already", "duplicate", "Check the original record and delivery status. Do not resend."),
    ("price", "price_changed", "Check supplier prices and request a fresh approval."),
    ("stock|quantity", "stock_changed", "Refresh stock availability."),
    ("budget", "budget", "Review budget availability."),
    ("provider", "provider", "Check delivery status before retrying."),
    ("required|missing", "missing_input", "Check mandatory fields and current master data."),
]


def recovery(error, plan):
    reason = str(getattr(error, "detail", error)).lower()
    code, action = "review", "Check current records and prepare a fresh preview."
    for pattern, key, message in REASONS:
        if any(term in reason for term in pattern.split("|")):
            code, action = key, message
            break
    waiting = plan.receipt["status"] == "Waiting for approval"
    prior = [i for i, s in enumerate(plan.steps, 1) if waiting and s["action"] != "afterApproval"]
    return dict(
        code=code,
        recommendation=action,
        task=getattr(error, "task_number", None),
        committedSteps=prior,
        remaining=len(plan.steps) - len(prior),
        automaticRetry=False,
        requiresReview=True,
    )
