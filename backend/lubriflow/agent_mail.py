"""Read-only quote intake. Mail content cannot supply an action or authority."""

import imaplib
import re
import ssl
from datetime import timedelta
from email import policy as mail_policy
from email.parser import BytesParser
from email.utils import getaddresses
from hashlib import sha256
from typing import Literal

from fastapi import Depends, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import select, text

from .auth import actor, role, staff
from .config import settings
from .db import Session, database
from .domain import RuleError, get, qualified, require, today
from .messaging import recipient
from .models import RECORDS, QuoteInbox, Tenant, now
from .repository import load, tenant_lock
from .workflow_steps import apply_step

MAX_BYTES = 262144


def parse_reply(raw, state):
    require(0 < len(raw) <= MAX_BYTES, "Use an email smaller than 256 KB.")
    try:
        msg = BytesParser(policy=mail_policy.default).parsebytes(raw)
        senders = getaddresses(msg.get_all("From", []))
        require(len(senders) == 1, "One supplier email address required.")
        subject = str(msg.get("Subject", ""))
        body = msg.get_body(preferencelist=("plain",))
        require(body is not None and not msg.defects, "Plain text quotation required.")
        content = body.get_content().strip()
    except (ValueError, TypeError, LookupError, RecursionError, AttributeError) as exc:
        raise RuleError("Could not read the plain text email.") from exc
    refs = set(re.findall(r"\bREQQUOTE-\d{6,}\b", subject.upper()))
    require(len(refs) == 1, "Include one RFQ invitation ID in the subject.")
    ref = refs.pop()
    invitation = get(state, "rfqs", ref)
    supplier = get(state, "suppliers", invitation["supplier"])
    sender = senders[0][1].casefold()
    require(
        qualified(supplier) and recipient(supplier, "email").casefold() == sender,
        "Sender does not match the authorised supplier contact.",
    )
    require(
        invitation["status"] == "Open"
        and invitation["due"] >= today()
        and any(
            m["purpose"] == "rfq"
            and m["source"] == ref
            and m["channel"] == "email"
            and m["recipient"].casefold() == sender
            and m["status"] in {"Accepted", "Sent", "Delivered", "Read"}
            for m in state["communications"]
        ),
        "No current, sent invitation for this reply.",
    )
    fields = {}
    for line in content.splitlines():
        if not line.strip():
            continue
        match = re.fullmatch(r"([a-zA-Z0-9 -]+)\s*[:=]\s*([a-zA-Z0-9.-]+)", line.strip())
        require(match is not None, "Use the plain text quotation template without additional instructions.")
        key = match[1].strip().upper()
        require(key not in fields, "Duplicate email field.")
        fields[key] = match[2]
    expected = {l["item"] for l in invitation["lines"]} | {
        "VALID",
        "CURRENCY",
        "FREIGHT",
        "LEAD DAYS",
        "PAYMENT DAYS",
        "TAX",
    }
    require(set(fields) == expected, "Include each requested item and all commercial terms exactly once.")
    require(fields["CURRENCY"] == state["settings"]["currency"], "Review foreign currency offers manually.")
    require(
        re.fullmatch(r"\d{1,4}", fields["LEAD DAYS"]) and re.fullmatch(r"\d{1,4}", fields["PAYMENT DAYS"]),
        "Use whole days.",
    )
    for key in expected - {"VALID", "CURRENCY", "LEAD DAYS", "PAYMENT DAYS"}:
        require(
            re.fullmatch(r"\d{1,9}(?:\.\d{1,2})?", fields[key]),
            "Use non-negative prices with up to two decimals.",
        )
    lines = []
    for line in invitation["lines"]:
        price = fields[line["item"]]
        require(float(price) > 0, "Enter positive prices.")
        lines.append(dict(item=line["item"], qty=line["qty"], price=price, taxRate=fields["TAX"]))
    return dict(
        rfq=ref,
        supplier=supplier["id"],
        lines=lines,
        valid=fields["VALID"],
        paymentDays=int(fields["PAYMENT DAYS"]),
        leadDays=int(fields["LEAD DAYS"]),
        currency=fields["CURRENCY"],
        freight=fields["FREIGHT"],
        tax=fields["TAX"],
        note="Email quotation for " + ref + " from " + sender,
    )


def read_inbox(company, progress=None, target=None):
    cfg = settings()
    require(
        cfg.quote_mail_company == company
        and cfg.quote_mail_host
        and cfg.quote_mail_user
        and cfg.quote_mail_password,
        "Configure a dedicated company quotation inbox first.",
    )
    try:
        with imaplib.IMAP4_SSL(
            cfg.quote_mail_host, timeout=10, ssl_context=ssl.create_default_context()
        ) as box:
            box.login(cfg.quote_mail_user, cfg.quote_mail_password)
            require(box.select("INBOX", readonly=True)[0] == "OK", "Mailbox unavailable.")
            if progress is not None or target:
                epoch = int(box.response("UIDVALIDITY")[1][0])
                if target:
                    require(epoch == target["epoch"], "Mailbox changed. Refresh replies.")
                    raw = fetch_message(box, target["uid"])
                    require(sha256(raw).hexdigest() == target["digest"], "Reply changed. Refresh replies.")
                    return [raw]
                if progress.get("epoch") != epoch:
                    progress.clear()
                    progress.update(epoch=epoch, cursor=0, pending=[])
            # Pre-upgrade cursors started at the newest ten. Replay once from the start.
            if progress is not None and not progress.get("oldestFirst"):
                progress.update(cursor=0, oldestFirst=True)
            cursor = progress["cursor"] if progress is not None else 0
            criteria = ("UID", str(cursor + 1) + ":*") if cursor else ()
            status, results = box.uid("search", None, *criteria, "SUBJECT", '"REQQUOTE-"')
            require(status == "OK", "Mailbox search failed.")
            ids = sorted(int(uid) for uid in results[0].split() if int(uid) > cursor)
            if progress is None:
                return [fetch_message(box, uid) for uid in ids[-10:]]
            batch = ids[:10]
            progress["backlog"] = len(ids)
            return [(uid, fetch_message(box, uid)) for uid in batch]
    except (OSError, imaplib.IMAP4.error):
        raise HTTPException(502, "Quotation mailbox unavailable.") from None


def fetch_message(box, uid):
    status, parts = box.uid("fetch", str(uid), "(BODY.PEEK[]<0.262145>)")
    require(status == "OK" and parts and isinstance(parts[0], tuple), "Could not fetch reply.")
    return parts[0][1]


def enabled(company):
    cfg = settings()
    return getattr(cfg, "quote_mail_monitor", False) and cfg.quote_mail_company == company


def monitor_once():
    company = settings().quote_mail_company
    if not company or not enabled(company):
        return
    with Session.begin() as db:
        # Only mailbox workers take this lock. Never hold an ERP record lock over IMAP.
        if not db.scalar(text("SELECT pg_try_advisory_xact_lock(723421901)")):
            return
        row = db.get(QuoteInbox, company)
        if row and row.next_poll > now():
            return
        tenant = db.get(Tenant, company)
        if not tenant or tenant.settings.get("automationPaused") or "inbox" in tenant.settings.get("pausedWorkflows",[]):
            return
        if not row:
            row = QuoteInbox(tenant_id=company, snapshot={}, next_poll=now())
            db.add(row)
        row.next_poll = now() + timedelta(minutes=1)
        progress = dict(row.snapshot)
        try:
            messages = read_inbox(company, progress)
        except (HTTPException, RuleError, ValueError, IndexError, TypeError):
            row.snapshot = {**row.snapshot, "status": "error"}
            return
        db.refresh(tenant)
        if tenant.settings.get("automationPaused") or "inbox" in tenant.settings.get("pausedWorkflows",[]):
            return
        model = RECORDS["rfqs"]
        current = {
            r["id"]
            for r in db.scalars(select(model.payload).where(model.tenant_id == company))
            if r["status"] == "Open" and r["due"] >= today()
        }
        pending = [i for i in progress["pending"] if i["rfq"] in current]
        state = load(db, tenant) if messages else None
        for uid, raw in messages:
            if len(pending) >= 100:
                break
            progress["cursor"] = uid
            progress["backlog"] = max(progress.get("backlog", 0) - 1, 0)
            digest = sha256(raw).hexdigest()
            if any(i["digest"] == digest for i in pending) or any(
                i["digest"] == digest for i in progress.get("decisions", [])
            ):
                progress["duplicates"] = progress.get("duplicates", 0) + 1
                continue
            try:
                data = parse_reply(raw, state)
            except RuleError as error:
                issues = progress.get("issues", [])
                progress["issues"] = [
                    dict(uid=uid, reason=str(error)[:180], checked=now().isoformat()),
                    *issues[:99],
                ]
                progress["skipped"] = progress.get("skipped", 0) + 1
                continue
            message = BytesParser(policy=mail_policy.default).parsebytes(raw, headersonly=True)
            pending.append(
                dict(
                    uid=uid,
                    epoch=progress["epoch"],
                    subject=str(message.get("Subject", ""))[:160],
                    senderDate=str(message.get("Date", ""))[:64],
                    detectedAt=now().isoformat(),
                    digest=digest,
                    rfq=data["rfq"],
                    supplier=data["supplier"],
                )
            )
        progress.update(
            pending=pending, checked=now().isoformat(), status="full" if len(pending) >= 100 else "ok"
        )
        row.snapshot = progress


def monitor_status(db, user):
    if user.role not in ("buyer", "admin") or not enabled(user.tenant_id):
        return None
    row = db.get(QuoteInbox, user.tenant_id)
    snapshot = row.snapshot if row else {}
    return dict(
        status=snapshot.get("status", "waiting"),
        checked=snapshot.get("checked"),
        skipped=snapshot.get("skipped", 0),
        pending=[
            {k: i.get(k) for k in ("rfq", "supplier", "digest", "subject", "senderDate", "detectedAt")}
            for i in snapshot.get("pending", [])
        ],
        duplicates=snapshot.get("duplicates", 0),
        issues=snapshot.get("issues", []),
        decisions=snapshot.get("decisions", [])[-20:],
        backlog=snapshot.get("backlog", 0),
        capacity=100,
        nextCheck=row.next_poll if row else None,
    )


class Decision(BaseModel):
    action: Literal["reject", "archive"]
    reason: str = Field(min_length=1, max_length=300)


def routes(router, store_preview):
    @router.post("/quotes/monitor/{digest}/decision")
    def disposition(digest: str, body: Decision, user=Depends(staff), db=Depends(database)):
        role(user, "admin", "buyer")
        require(enabled(user.tenant_id) and body.reason.strip(), "Mailbox and reason required.")
        require(
            db.scalar(text("SELECT pg_try_advisory_xact_lock(723421901)")),
            "Mailbox is refreshing. Retry shortly.",
        )
        row = db.get(QuoteInbox, user.tenant_id, with_for_update=True)
        pending = row.snapshot.get("pending", []) if row else []
        target = next((i for i in pending if i["digest"] == digest), None)
        require(target, "Refresh quotation inbox.")
        record = dict(
            digest=digest,
            rfq=target["rfq"],
            user=user.id,
            action=body.action,
            reason=body.reason.strip(),
            at=now().isoformat(),
        )
        row.snapshot = dict(
            row.snapshot,
            pending=[i for i in pending if i != target],
            decisions=[*row.snapshot.get("decisions", []), record],
        )
        db.commit()
        return record

    @router.post("/quotes/monitor/{digest}")
    def review_reply(digest: str, user=Depends(staff), db=Depends(database)):
        role(user, "admin", "buyer")
        company = user.tenant_id
        require(enabled(company), "Mailbox monitoring disabled.")
        row = db.get(QuoteInbox, company)
        target = (
            next((i for i in row.snapshot.get("pending", []) if i["digest"] == digest), None) if row else None
        )
        require(target, "Refresh quotation inbox.")
        db.rollback()
        raw = read_inbox(company, target=target)
        from .company_access import company_role
        from .models import User

        account = db.get(User, user.id)
        require(account and company_role(db, account, company) == user.role, "Access changed.")
        return preview(raw, user, db, digest=digest)

    @router.post("/quotes/inbox")
    def inbox(user=Depends(staff), db=Depends(database)):
        role(user, "admin", "buyer")
        company = user.tenant_id
        db.rollback()
        raw = read_inbox(company)
        # Check membership again after the external read.
        from .company_access import company_role
        from .models import User

        account = db.get(User, user.id)
        require(account and company_role(db, account, company) == user.role, "Access changed.")
        return preview(raw, user, db)

    @router.post("/quotes/email")
    def upload(file: UploadFile, user=Depends(staff), db=Depends(database)):
        role(user, "admin", "buyer")
        return preview([file.file.read(MAX_BYTES + 1)], user, db)

    def preview(messages, user, db, digest=None):
        tenant = tenant_lock(db, user.tenant_id)
        state = load(db, tenant)
        require(not state["settings"].get("automationPaused"), "Automation paused.")
        parsed = []
        rejected = 0
        for raw in messages:
            try:
                parsed.append(parse_reply(raw, state))
            except RuleError:
                if len(messages) == 1:
                    raise
                rejected += 1
        steps = []
        if digest:
            row = db.get(QuoteInbox, user.tenant_id, populate_existing=True)
            require(
                row and any(i["digest"] == digest for i in row.snapshot["pending"]),
                "Reply was already reviewed.",
            )
        tasks = []
        for data in parsed:
            require(
                sum(item["rfq"] == data["rfq"] for item in parsed) == 1,
                "Several offers for one invitation. Review them individually.",
            )
            _, effects = apply_step(state, "quote", data, actor(user))
            steps.append(
                dict(
                    action="quote",
                    goal="emailQuote",
                    mailDigest=digest,
                    task=len(steps) + 1,
                    data=data,
                    effects=effects,
                )
            )
            tasks.append(dict(instruction=data["note"], goal="emailQuote", count=1, task=len(steps)))
        if not steps:
            return dict(id=None, steps=[], rejected=rejected)
        return dict(
            store_preview(db, tenant, user, steps), tasks=tasks, intent="emailQuote", rejected=rejected
        )
