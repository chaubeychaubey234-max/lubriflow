"""Invoice-level cash outlook and scoped payment proposal preparation."""

from collections import defaultdict
from datetime import date
from decimal import Decimal
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from .accounting import invoice_open
from .currency_precision import currency_exponent
from .domain import POSTED, dec, require, today, totals, valid_date


class ProposalSelection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    revision: int
    company: str
    asOf: str
    scheduledFor: str
    bankLedger: str
    selected: list[str] = Field(min_length=1, max_length=25)


def activity(state, day):
    events = defaultdict(list)
    for side, payments, credits in (
        ("supplier", "payments", "credits"),
        ("customer", "customerPayments", "customerCredits"),
    ):
        for row in state[payments]:
            if row["date"] > day:
                continue
            if row["status"] == "Reversed" and not row.get("reversalDate"):
                continue
            target = events[side, row["invoice"]]
            target.append((row["date"], row["id"], "payment", dec(row["amount"])))
            if row["status"] == "Reversed" and row["reversalDate"] <= day:
                target.append((row["reversalDate"], row["id"], "reversal", -dec(row["amount"])))
        for row in state[credits]:
            if row["date"] <= day:
                events[side, row["invoice"]].append(
                    (row["date"], row["id"], "credit", dec(row.get("appliedAmount", row["amount"])))
                )
    for row in state["fundAllocations"]:
        if row["date"] <= day:
            events[row["side"], row["invoice"]].append(
                (row["date"], row["id"], "allocation", dec(row["amount"]))
            )
    return events


def outlook(state, day):
    """Current open items only. Keep currency totals separate and trace every adjustment."""
    events = activity(state, day)
    reserved = {
        (line.get("collection", "invoices"), line["invoice"]): proposal["id"]
        for proposal in state["paymentProposals"]
        if proposal["status"] in {"Pending review", "Approved"}
        for line in proposal["lines"]
    }
    names = {p["id"]: p["name"] for group in ("suppliers", "customers") for p in state[group]}
    base = state["settings"]["currency"]
    rows = []
    for collection in ("invoices", "salesInvoices", "accountingDocuments"):
        for row in state[collection]:
            if row["status"] not in POSTED or row["date"] > day:
                continue
            side = (
                row["side"]
                if collection == "accountingDocuments"
                else ("supplier" if collection == "invoices" else "customer")
            )
            party = row[side]
            currency = row.get("currency") or base
            scale = currency_exponent(currency)
            gross = dec(totals(row)["total"] if collection == "salesInvoices" else row["amount"])
            adjustments = sorted(events[side, row["id"]])
            applied = sum((entry[3] for entry in adjustments), Decimal(0))
            balance = gross - applied
            if not balance:
                continue
            days = (date.fromisoformat(row["due"]) - date.fromisoformat(day)).days

            def fmt(value):
                return format(value, f".{scale}f")

            rows.append(
                dict(
                    key=collection + ":" + row["id"],
                    id=row["id"],
                    collection=collection,
                    side=side,
                    party=party,
                    name=names.get(party, party),
                    number=row.get("number", row["id"]),
                    date=row["date"],
                    due=row["due"],
                    days=days,
                    currency=currency,
                    scale=scale,
                    department=row.get("department", ""),
                    gross=fmt(gross),
                    applied=fmt(applied),
                    balance=fmt(balance),
                    proposal=reserved.get((collection, row["id"])),
                    discrepancy=balance < 0 or any(dec(fmt(x)) != x for x in (gross, applied, balance)),
                    activity=[dict(date=d, id=i, kind=k, amount=fmt(v)) for d, i, k, v in adjustments],
                )
            )
    return dict(
        asOf=day,
        rows=sorted(rows, key=lambda r: (r["due"], r["key"])),
        banks=[
            dict(id=r["id"], name=r.get("name", r["id"]), currency=r.get("currency") or base)
            for r in state["ledgers"]
            if r.get("active", True) and r["type"] in {"bank", "cash"}
        ],
    )


def proposal(state, tenant, body):
    require(not state["settings"].get("automationPaused"), "Automation is paused.")
    day = today()
    if tenant.id != body.company or tenant.revision != body.revision or body.asOf != day:
        raise HTTPException(409, "Cash outlook changed. Refresh and reselect invoices.")
    schedule = valid_date(body.scheduledFor)
    require(schedule >= day, "Choose today or a later date.")
    report = outlook(state, day)
    currency = next((b["currency"] for b in report["banks"] if b["id"] == body.bankLedger), None)
    keys = set(body.selected)
    lines = [r for r in report["rows"] if r["key"] in keys]
    require(len(keys) == len(lines) == len(body.selected), "Choose distinct current invoices.")
    invoices = []
    for row in lines:
        require(
            row["side"] == "supplier"
            and row["currency"] == currency
            and not row["proposal"]
            and not row["discrepancy"]
            and row["due"] <= schedule,
            "Review supplier, due date, existing proposals and currency.",
        )
        _, outstanding = invoice_open(state, "supplier", row["id"])
        require(
            outstanding == dec(row["balance"]),
            "Settlement activity changed the open balance. Review this invoice.",
        )
        invoices.append(dict(invoice=row["id"], collection=row["collection"], amount=row["balance"]))
    return dict(bankLedger=body.bankLedger, invoices=invoices, dueThrough=schedule, scheduledFor=schedule)


class PaymentInstruction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    instruction: str = Field(min_length=1, max_length=360)
    revision: int


def interpret_payment(state, tenant, body):
    """Resolve one explicit supplier only. Never infer a subset or relax a limit."""
    import re
    import unicodedata

    if body.revision != tenant.revision:
        raise HTTPException(409, "Company data changed. Refresh before preparing payments.")
    value = (
        unicodedata.normalize("NFC", body.instruction)
        .strip()
        .translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
    )
    parts = re.fullmatch(
        r"(?:(?:draft|prepare) (?:due )?payments for|جهز دفعات المورد) (.+?)"
        r"(?: (?:due by|حتى) ([0-9]{4}-[0-9]{2}-[0-9]{2}))?"
        r"(?: (?:in|بعملة) ([A-Za-z]{3}))?",
        value,
        re.I,
    )
    require(parts, "Specify one supplier, optionally followed by due by YYYY-MM-DD and in AED.")
    name, cutoff, code = parts.groups()

    def normal(s):
        return unicodedata.normalize("NFC", s).strip().casefold()

    exact = [s for s in state["suppliers"] if normal(name) in {normal(s["name"]), normal(s["id"])}]
    require(len(exact) == 1, "Use one exact supplier name or ID. No other restrictions can be inferred.")
    vendor = exact[0]
    day = today()
    cutoff = valid_date(cutoff or day)
    require(cutoff >= day, "Use today or a later date for the proposed payment.")
    report = outlook(state, day)
    rows = [
        row
        for row in report["rows"]
        if row["side"] == "supplier"
        and row["party"] == vendor["id"]
        and row["due"] <= cutoff
        and (not code or row["currency"] == code.upper())
    ]
    require(
        1 <= len(rows) <= 25, "Choose 1–25 open invoices in the cash outlook. No partial batch was prepared."
    )
    currencies = {row["currency"] for row in rows}
    require(len(currencies) == 1, "Specify one currency for the payment proposal.")
    options = [
        bank for bank in report["banks"] if bank["currency"] in currencies and bank["id"] == "LED-BANK"
    ]
    require(len(options) == 1, "Select a funding account manually in the cash outlook.")
    selection = ProposalSelection(
        company=tenant.id,
        revision=tenant.revision,
        asOf=day,
        scheduledFor=cutoff,
        bankLedger=options[0]["id"],
        selected=[row["key"] for row in rows],
    )
    return selection, rows
