"""Company directory, document work, supplier conversations and job supervision."""

from datetime import date, timedelta
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy import select
from .auth import staff, current_user, role
from .company_access import STAFF_ROLES
from .control import members
from .db import database
from .domain import require, get, today, POSTED, allowed
from .accounting import invoice_open
from .models import TeamEntry, AssistPlan, WorkerPulse, Tenant, uid, now
from .repository import load, tenant_lock
from .team_events import updates
from .team_rules import active_cover, coverage, escalation, review_config
from .team_access import choices, enforce

router = APIRouter(prefix="/api", tags=["Team"])
ACTIVE = ("Queued", "Waiting for approval")
TARGETS = {
    "orders",
    "requisitions",
    "receipts",
    "invoices",
    "quotes",
    "rfqs",
    "returns",
    "salesOrders",
    "salesInvoices",
    "suppliers",
}
PUBLIC = ("Issued", "Acknowledged", "Part received", "Received", "Closed")


class Change(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, str_max_length=1500)
    action: str
    version: int
    id: str = Field(default="", max_length=100)
    name: str = Field(default="", max_length=100)
    parent: str = ""
    department: str = ""
    manager: str = ""
    managerReview: bool = False
    ceiling: str = Field(default="", max_length=18)
    title: str = Field(default="", max_length=100)
    branch: str = ""
    warehouse: str = ""
    policy: str = ""
    base: str = ""
    actions: list[str] = Field(default_factory=list, max_length=200)
    target: str = ""
    collection: str = ""
    note: str = ""
    owner: str = ""
    due: date | None = None
    category: str = ""
    status: str = ""
    muted: bool = False
    deputy: str = ""
    fromDay: date | None = None
    untilDay: date | None = None
    reminders: str = "all"
    departmentOnly: bool = False
    scope: str = "standard"
    location: str = Field(default="",max_length=100)
    hidden: dict[str,list[str]] = Field(default_factory=dict,max_length=80)
    modules: list[str] = Field(default_factory=list,max_length=80)
    fields: list[str] = Field(default_factory=list,max_length=40)
    exports: list[str] = Field(default_factory=list,max_length=90)
    blockReports: list[str] = Field(default_factory=list,max_length=10)
    manualOnly: list[str] = Field(default_factory=list,max_length=200)
    automate: bool = False
    mentions: list[str] = Field(default_factory=list, max_length=20)


def read(db, c, k, i):
    row = db.get(TeamEntry, (c, k, i))
    return row.data if row else {}


def write(db, c, k, i, data):
    row = db.get(TeamEntry, (c, k, i))
    if row:
        row.data = data
    else:
        db.add(TeamEntry(tenant_id=c, kind=k, ref=i, data=data))


def version(db, c):
    return read(db, c, "meta", "clock").get("version", 0)


def portal_version(db, c, supplier):
    return read(db, c, "portalClock", supplier).get("version", 0)


def notify_supplier(db, c, supplier):
    write(db, c, "portalClock", supplier, {"version": portal_version(db, c, supplier) + 1})


def finish(db, u, b, key):
    v = version(db, u.tenant_id) + 1
    write(db, u.tenant_id, "meta", "clock", {"version": v})
    write(
        db,
        u.tenant_id,
        "event",
        uid(),
        dict(actor=u.id, action=b.action, target=key, at=now().isoformat(), version=v),
    )
    db.commit()
    return dict(id=key, version=portal_version(db, u.tenant_id, u.supplier_id) if u.role == "supplier" else v)


def rows(db, c, kind):
    return {
        r.ref: r.data
        for r in db.scalars(
            select(TeamEntry)
            .where(TeamEntry.tenant_id == c, TeamEntry.kind == kind)
            .order_by(TeamEntry.updated.desc())
        )
    }


def check_chain(tree, key, parent, field):
    seen = {key}
    while parent:
        require(parent in tree and parent not in seen, "Invalid or circular reporting structure.")
        seen.add(parent)
        parent = tree[parent].get(field)


def directory(db, c):
    people = members(db, c)
    for key, p in rows(db, c, "person").items():
        if key in people:
            people[key].update(p)
    active_cover(db, c, people)
    return people


def in_scope(people, u, t):
    me = people.get(u.id, {})
    if u.role == "admin" or not me.get("departmentOnly"):
        return True
    return bool(me.get("department")) and all(
        people.get(i, {}).get("department") == me["department"]
        for i in (t["author"], t["owner"], *t["mentions"])
    )


def visible(u, t):
    if t["collection"] == "jobs":
        return u.role == "admin" or u.id in (t["owner"], t["author"])
    if t["collection"] == "invoices":
        return u.role in ("admin", "finance")
    if t["collection"] in ("salesOrders", "salesInvoices"):
        return u.role in ("admin", "sales", "finance")
    return u.role != "viewer"


router.add_api_route("/team/events", updates, methods=["GET"])


@router.get("/team/clock")
def clock(u=Depends(staff), db=Depends(database)):
    return dict(
        day=today(),
        version=version(db, u.tenant_id),
        revision=db.get(Tenant, u.tenant_id).revision,
        role=u.role,
        custom=getattr(u,"custom",None),rights=u.rights,
    )


@router.get("/team")
def dashboard(u=Depends(staff), db=Depends(database), page: int = Query(0, ge=0, le=10000)):
    c = u.tenant_id
    tenant_lock(db, c, read_only=True)
    people = directory(db, c)
    admin = u.role == "admin"
    pulse = db.get(WorkerPulse, "main")
    jobs = select(AssistPlan).where(
        AssistPlan.tenant_id == c, AssistPlan.receipt["status"].astext.is_not(None)
    )
    if not admin:
        jobs = jobs.where(AssistPlan.user_id == u.id)
    jobs = (
        jobs.order_by(
            AssistPlan.receipt["status"].astext.in_(ACTIVE).desc(),
            AssistPlan.receipt["confirmedAt"].astext.desc(),
        )
        .order_by(AssistPlan.id)
        .offset(page * 50)
        .limit(51)
    )
    job_rows = list(db.scalars(jobs))
    preferences = read(db, c, "preferences", u.id)
    seen = {
        i: d
        for i, d in db.execute(
            select(TeamEntry.ref, TeamEntry.data).where(
                TeamEntry.tenant_id == c, TeamEntry.kind == "seen", TeamEntry.ref.startswith(u.id + ":")
            )
        )
    }
    tasks = []
    for key, t in rows(db, c, "task").items():
        if not visible(u, t):
            continue
        owner = people.get(t["owner"], {})
        overdue = bool(t["due"] and t["due"] < today() and t["status"] != "Done")
        supervisor = owner.get("manager")
        cover = owner.get("cover") if t["status"] != "Done" else None
        chain = escalation(people, t["owner"], t["due"], today()) if overdue else []
        if not in_scope(people, u, t):
            continue
        mine = (
            u.id == t["owner"]
            or u.id in t["mentions"]
            or u.id == t["author"]
            or u.id == cover
            or u.id in chain
            or (admin and not owner)
        )
        if not mine and not admin and supervisor != u.id:
            continue
        pref = seen.get(u.id + ":" + key, {})
        tasks.append(
            dict(
                **t,
                id=key,
                mine=mine,
                overdue=overdue,
                unassigned=not owner,
                cover=cover,
                escalated=chain,
                unread=mine
                and (pref.get("at") != t["at"] or (overdue and pref.get("day") != today()))
                and (preferences.get("reminders", "all") == "all" or overdue or u.id in t["mentions"]),
                snoozed=(pref.get("until") or "") > today() and not overdue,
            )
        )
    events = (
        select(TeamEntry.data)
        .where(TeamEntry.tenant_id == c, TeamEntry.kind == "event")
        .order_by(TeamEntry.updated.desc())
        .limit(50)
    )
    from .field_edits import RULES
    from .visibility import MODULES,FIELDS
    from .access_reports import REPORT_ROUTES,REPORT_EXPORTS
    return dict(
        reportTypes=sorted(REPORT_ROUTES) if admin else [],reportExports=sorted(REPORT_EXPORTS) if admin else [],
        editRequirements={k:f"{v.group} / {v.visibility}"+(" + amounts" if v.kind.startswith("line") else "")+(" + lineDescriptions" if v.kind=="lineText" else "")+(" · manual" if v.manual else "") for k,v in RULES.items()} if admin else {},
        recordTypes=sorted(MODULES) if admin else [],fieldGroups=sorted(FIELDS) if admin else [],
        version=version(db, c),
        me=u.id,
        people=[
            p
            if admin or p["id"] == u.id
            else {k: p[k] for k in ("id", "name", "title", "role", "department", "manager") if k in p}
            for p in people.values()
            if admin
            or not people[u.id].get("departmentOnly")
            or p.get("department") == people[u.id].get("department")
        ],
        shared=rows(db, c, "summary") if admin else {},
        departments=rows(db, c, "department"),
        policies=rows(db, c, "policy") if admin else {},
        choices={r: choices(r) for r in sorted(STAFF_ROLES - {"admin"})} if admin else {},
        tasks=tasks,
        muted=preferences.get("muted", False),
        reminders=preferences.get("reminders", "all"),
        checks=rows(db, c, "callback") if u.role in ("admin", "finance") else {},
        proposals=rows(db, c, "proposal") if admin else {},
        moreJobs=len(job_rows) > 50,
        jobPage=page,
        tickets=rows(db, c, "ticket") if u.role in ("admin", "finance", "buyer") else {},
        activity=list(db.scalars(events)) if admin else [],
        pulse=pulse.seen if pulse else None,
        online=bool(pulse and pulse.seen > now() - timedelta(seconds=60)),
        jobs=[
            dict(
                id=j.id,
                owner=j.user_id,
                **{
                    k: j.receipt.get(k)
                    for k in (
                        "status",
                        "goal",
                        "confirmedAt",
                        "finishedAt",
                        "reason",
                        "recovery",
                        "records",
                        "scope",
                        "stepCount",
                    )
                },
            )
            for j in job_rows[:50]
        ],
    )


def message(u, b):
    require(b.note, "Write a message.")
    return dict(author=u.name, text=b.note, at=now().isoformat(), external=u.role == "supplier")


@router.post("/team")
def change(b: Change, u=Depends(staff), db=Depends(database)):
    c = u.tenant_id
    tenant = tenant_lock(db, c)
    require(version(db, c) == b.version, "Workspace changed. Refresh the team centre.")
    people = directory(db, c)
    key = b.id or uid()
    a = b.action
    if a in ("person", "department", "policy", "cancel", "decision"):
        role(u, "admin")
        require(people.get(u.id, {}).get("role") == "admin", "Administrator access changed.")
        if a in ("person", "policy", "decision"):
            command, pending = review_config(db, c, people, u, b, read, write)
            if pending:
                return dict(finish(db, u, b, pending), pending=a != "decision")
            b = command
            a = b.action
            key = b.id or uid()
    if a == "department":
        tree = rows(db, c, a)
        require(
            b.name
            and (not b.id or key in tree)
            and all(k == key or d["name"].casefold() != b.name.casefold() for k, d in tree.items()),
            "Choose a unique department.",
        )
        check_chain(tree, key, b.parent, "parent")
        write(db, c, a, key, dict(name=b.name, parent=b.parent))
    elif a == "person":
        require(key in people, "Choose an active employee.")
        check_chain(people, key, b.manager, "manager")
        require(not b.departmentOnly or b.department, "Select a department before limiting team scope.")
        cover = coverage(db, c, people, b)
        if b.managerReview:
            require(
                b.manager in people and people[b.manager]["role"] in ("approver", "admin"),
                "Choose a manager with approval authority.",
            )
            from .team_access import policy

            rights = policy(db, c, b.manager, people[b.manager]["role"])
            require(
                rights is None or {"approvePR", "rejectPR"} <= set(rights),
                "Manager needs both decision permissions.",
            )
        if b.ceiling:
            from .currency_precision import serialize_amount

            b.ceiling = serialize_amount(b.ceiling, tenant.settings.get("currency") or "AED")
        require(not b.department or read(db, c, "department", b.department), "Unknown department.")
        require(
            not b.policy or read(db, c, "policy", b.policy).get("base") == people[key]["role"],
            "Incompatible role.",
        )
        for collection, ref in (("branches", b.branch), ("warehouses", b.warehouse)):
            if ref:
                get(load(db, tenant), collection, ref)
        write(
            db,
            c,
            a,
            key,
            dict(
                cover,
                **b.model_dump(
                    include={
                        "title",
                        "department",
                        "manager",
                        "policy",
                        "branch",
                        "warehouse",
                        "managerReview",
                        "ceiling",
                        "departmentOnly",
                    }
                ),
            ),
        )
    elif a == "policy":
        require(
            b.name and b.base in STAFF_ROLES - {"admin"} and set(b.actions) <= set(choices(b.base)),
            "Invalid permissions.",
        )
        require(not b.id or read(db, c, a, key).get("base") == b.base, "Cannot change the underlying role.")
        require(
            all(k == key or p["name"].casefold() != b.name.casefold() for k, p in rows(db, c, a).items()),
            "Role name already exists.",
        )
        from .visibility import validate
        write(db,c,a,key,dict(name=b.name,base=b.base,actions=sorted(set(b.actions)),**validate(b)))
    elif a == "preferences":
        key = u.id
        require(b.reminders in ("all", "priority"), "Choose a supported notification preference.")
        write(db, c, a, key, dict(muted=b.muted, reminders=b.reminders))
    elif a == "cancel":
        job = db.scalar(
            select(AssistPlan)
            .where(AssistPlan.id == key, AssistPlan.tenant_id == c)
            .with_for_update(skip_locked=True)
        )
        require(
            job and job.receipt and job.receipt.get("status") in ACTIVE and b.note,
            "Active job and reason required.",
        )
        job.receipt = dict(
            job.receipt, status="Cancelled", finishedAt=now().isoformat(), reason=b.note, cancelledBy=u.id
        )
    elif a == "publish":
        role(u, "admin")
        state = load(db, tenant)
        contract = get(state, "contracts", b.target)
        supplier = get(state, "suppliers", b.owner)
        require(
            contract.get("active") and b.name and b.note and supplier.get("active", True),
            "Choose an active contract, supplier and public summary.",
        )
        require(
            not b.id
            and not any(
                x["supplier"] == b.owner and x["contract"] == b.target and x["active"]
                for x in rows(db, c, "summary").values()
            ),
            "Withdraw the existing summary first.",
        )
        write(
            db,
            c,
            "summary",
            key,
            dict(
                supplier=b.owner,
                contract=b.target,
                title=b.name,
                text=b.note,
                active=True,
                at=now().isoformat(),
            ),
        )
        notify_supplier(db, c, b.owner)
    elif a == "withdraw":
        role(u, "admin")
        summary = read(db, c, "summary", key)
        require(summary.get("active"), "Summary already withdrawn or missing.")
        write(db, c, "summary", key, dict(summary, active=False, withdrawn=now().isoformat()))
        notify_supplier(db, c, summary["supplier"])
    elif a == "callback":
        role(u, "admin", "finance")
        enforce(db, u, "comment")
        check = read(db, c, "callback", key)
        require(check and check["status"] in ("Requested", "Verified"), "Request unavailable.")
        require(
            b.status in ("Verified", "Declined", "Reviewed") and b.note,
            "Choose a decision with a verification reference.",
        )
        if b.status == "Verified":
            require(check["status"] == "Requested", "Already verified.")
        if check["status"] == "Verified":
            require(check["verifier"] != u.id, "Independent review required.")
        if b.status == "Reviewed":
            require(check["status"] == "Verified", "Verify with the supplier first.")
        import re

        require(
            re.fullmatch(r"[a-zA-Z]{2,12}-[0-9]{1,8}", b.note),
            "Use a case reference such as CASE-123. Never enter account details.",
        )
        event = dict(by=u.id, reference=b.note, at=now().isoformat(), status=b.status)
        write(
            db,
            c,
            "callback",
            key,
            dict(
                check, status=b.status, verifier=check.get("verifier", u.id), events=check["events"] + [event]
            ),
        )
        notify_supplier(db, c, check["supplier"])
    elif a == "ticket":
        role(u, "admin", "buyer", "finance")
        enforce(db, u, "comment")
        t = read(db, c, a, key)
        require(t and b.status in ("Open", "In review", "Resolved"), "Select a supplier request and status.")
        notify_supplier(db, c, t["supplier"])
        write(db, c, a, key, dict(t, status=b.status, messages=t["messages"] + [message(u, b)]))
    elif a in ("task", "reply", "assign", "status", "seen", "snooze"):
        if a == "task":
            require(
                not b.id and b.owner in people and set(b.mentions) <= people.keys(),
                "Select active employees.",
            )
            if b.collection == "jobs":
                job = db.get(AssistPlan, b.target)
                require(
                    job and job.tenant_id == c and job.receipt and u.role == "admin", "Select a company job."
                )
            else:
                require(b.collection in TARGETS, "Invalid document.")
                get(load(db, tenant), b.collection, b.target)
            t = dict(
                collection=b.collection,
                target=b.target,
                author=u.id,
                owner=b.owner,
                mentions=b.mentions,
                status="Open",
                due=b.due.isoformat() if b.due else "",
                messages=[],
            )
        else:
            t = read(db, c, "task", key)
        require(t and visible(u, t) and in_scope(people, u, t), "Task unavailable.")
        cover = people.get(t["owner"], {}).get("cover") if t["status"] != "Done" else None
        chain = escalation(people, t["owner"], t["due"], today()) if t["status"] != "Done" else []
        require(
            u.role == "admin"
            or u.id
            in (
                cover,
                *chain,
                t["owner"],
                t["author"],
                *t["mentions"],
                people.get(t["owner"], {}).get("manager"),
            ),
            "Task unavailable.",
        )
        if a in ("seen", "snooze"):
            write(
                db,
                c,
                "seen",
                u.id + ":" + key,
                dict(
                    at=t["at"],
                    day=today(),
                    until=(date.fromisoformat(today()) + timedelta(days=1)).isoformat()
                    if a == "snooze"
                    else "",
                ),
            )
            return finish(db, u, b, key)
        enforce(db, u, "comment")
        require(allowed({"role": u.role}, "comment"), "Comment access required.")
        if a == "assign":
            require(
                u.id == t["author"] or u.role == "admin", "Only the creator or administrator can reassign."
            )
            t = dict(t, owner=b.owner, due=b.due.isoformat() if b.due else t["due"])
        if a in ("assign", "task"):
            from types import SimpleNamespace

            require(in_scope(people, u, t), "Assignment outside department.")

            for i in [t["owner"], *t["mentions"]]:
                require(
                    i in people
                    and people[i]["role"] != "viewer"
                    and visible(SimpleNamespace(**people[i]), t)
                    and in_scope(people, SimpleNamespace(**people[i]), t),
                    "Employee cannot access this task.",
                )
        if a == "status":
            require(
                (u.id in (t["owner"], cover) or u.role == "admin")
                and b.status in ("Open", "In progress", "Done"),
                "Only assigned employees or admins can update status.",
            )
            t = dict(t, status=b.status)
        write(
            db,
            c,
            "task",
            key,
            dict(
                t,
                at=now().isoformat(),
                messages=t["messages"]
                + [dict(message(u, b), action=a, status=t["status"], owner=t["owner"])],
            ),
        )
    else:
        raise HTTPException(400, "Unknown team operation.")
    return finish(db, u, b, key)


@router.get("/portal/clock")
def supplier_clock(u=Depends(current_user), db=Depends(database)):
    role(u, "supplier")
    return dict(
        version=portal_version(db, u.tenant_id, u.supplier_id), revision=db.get(Tenant, u.tenant_id).revision
    )


@router.get("/portal/service")
def service(u=Depends(current_user), db=Depends(database)):
    role(u, "supplier")
    c = u.tenant_id
    s = load(db, tenant_lock(db, c, read_only=True))
    supplier = get(s, "suppliers", u.supplier_id)
    invoices = []
    from collections import defaultdict

    history = defaultdict(list)
    for payment in s["payments"]:
        history[payment["invoice"]].append(
            dict(
                date=payment["date"],
                amount=str(payment["amount"]),
                status=payment["status"],
                reversed=payment.get("reversalDate"),
            )
        )
    active = {m["id"] for m in s["contracts"] if m.get("active")}
    for row in s["invoices"] + s["accountingDocuments"]:
        if row.get("supplier") != u.supplier_id or row["status"] not in POSTED:
            continue
        _, balance = invoice_open(s, "supplier", row["id"])
        invoices.append(
            dict(
                id=row["id"],
                number=row.get("number"),
                date=row["date"],
                amount=str(row["amount"]),
                open=str(balance),
                payments=history[row["id"]],
                currency=row.get("currency") or s["settings"]["currency"],
                status=row["status"],
            )
        )
    return dict(
        version=portal_version(db, c, u.supplier_id),
        callbacks=[
            dict(status=r["status"], created=r["created"])
            for r in rows(db, c, "callback").values()
            if r["supplier"] == u.supplier_id
        ],
        summaries=[
            {k: r[k] for k in ("title", "text", "at")}
            for r in rows(db, c, "summary").values()
            if r["active"] and r["supplier"] == u.supplier_id and r["contract"] in active
        ],
        status=supplier.get("status"),
        invoices=invoices,
        tickets={key: t for key, t in rows(db, c, "ticket").items() if t["supplier"] == u.supplier_id},
        files=[
            dict(id=d["id"], name=d["name"], target=d["target"])
            for d in s["attachments"]
            if d.get("portalSupplier") == u.supplier_id
        ],
    )


@router.post("/portal/service")
def contact(b: Change, u=Depends(current_user), db=Depends(database)):
    role(u, "supplier")
    c = u.tenant_id
    s = load(db, tenant_lock(db, c))
    require(
        b.version == portal_version(db, c, u.supplier_id), "Workspace changed. Refresh supplier requests."
    )
    get(s, "suppliers", u.supplier_id)
    key = b.id or uid()
    if b.action == "callback":
        require(not b.id and not b.note, "Request a callback without submitting account details.")
        require(
            not any(
                r["supplier"] == u.supplier_id and r["status"] in ("Requested", "Verified")
                for r in rows(db, c, "callback").values()
            ),
            "A callback is already pending.",
        )
        write(
            db,
            c,
            "callback",
            key,
            dict(supplier=u.supplier_id, created=now().isoformat(), status="Requested", events=[]),
        )
        notify_supplier(db, c, u.supplier_id)
        return finish(db, u, b, key)
    require(b.action == "contact", "Invalid request.")
    if b.id:
        t = read(db, c, "ticket", key)
        require(t and t["supplier"] == u.supplier_id, "Request unavailable.")
    else:
        require(
            b.category in ("Delivery", "Dispute", "Onboarding", "Profile correction", "Invoice", "Question"),
            "Choose a request type.",
        )
        if b.target or b.category == "Delivery":
            order = get(s, "orders", b.target)
            require(order["supplier"] == u.supplier_id and order["status"] in PUBLIC, "Order unavailable.")
        if b.category == "Delivery":
            require(b.due and b.due.isoformat() >= today(), "Choose a proposed delivery date.")
        t = dict(
            category=b.category,
            supplier=u.supplier_id,
            target=b.target,
            due=b.due.isoformat() if b.due else "",
            messages=[],
        )
    notify_supplier(db, c, u.supplier_id)
    write(db, c, "ticket", key, dict(t, status="Open", messages=t["messages"] + [message(u, b)]))
    return finish(db, u, b, key)


def offboard(db, admin, person):
    """Return incomplete follow-ups to the revoking administrator, without changing vouchers."""
    c = admin.tenant_id
    stamp = now().isoformat()
    moved = []
    for key, t in rows(db, c, "task").items():
        if t["owner"] != person or t["status"] == "Done":
            continue
        note = dict(
            author=admin.name,
            at=stamp,
            text="Company access removed. Returned to administrator for reassignment.",
            external=False,
            owner=admin.id,
            action="handoff",
            status=t["status"],
        )
        write(db, c, "task", key, dict(t, owner=admin.id, at=stamp, messages=t["messages"] + [note]))
        moved.append(key)
    v = version(db, c) + 1
    write(db, c, "meta", "clock", {"version": v})
    write(
        db,
        c,
        "event",
        uid(),
        dict(actor=admin.id, action="offboard", target=person, at=stamp, version=v, tasks=moved),
    )
