"""Shared simulation and execution for confirmed and policy-authorized tasks."""

import hashlib
import json
from copy import deepcopy

from .domain import act, require, totals


def effect_digest(effects):
    encoded = json.dumps(effects, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(encoded.encode()).hexdigest()


def apply_step(state, action, data, identity):
    if action in {"accountingInvoice", "accountingVoucher"}:
        require(identity["role"] == "admin", "Only administrators can confirm historical imports.")
    count = len(state["orders"])
    result = act(state, action, deepcopy(data), identity)
    records = [result]
    if action in {"adjustRequest", "changeBillDue", "reschedulePO"}:
        change = result["changeLog"][-1]
        records = [dict(result, before=change["before"], after=change["after"])]
    if action == "submit":
        records = [dict(result, total=totals(result)["total"])]
    if action == "accountingVoucher":
        return result, [result]
    if action == "accountingInvoice":
        return result, [dict(result, entries=state["journal"][0]["entries"])]
    if action in {"convert", "award"}:
        records = [
            dict(o, total=totals(o)["total"]) for o in state["orders"] if o.get("source") == result["id"]
        ]
        require(len(records) == len(state["orders"]) - count, "Order preview could not be reconciled.")
    return result, [
        {
            key: row[key]
            for key in (
                "id",
                "number",
                "supplier",
                "currency",
                "amount",
                "total",
                "status",
                "reason",
                "lines",
                "date",
                "due",
                "reference",
                "bankLedger",
                "scheduledFor",
                "transaction",
                "note",
                "purpose",
                "source",
                "warehouse",
                "costCentre",
                "purchaseLedger",
                "approvalRoute",
                "rate",
                "tax",
                "freight",
                "paymentDays",
                "recipient",
                "subject",
                "body",
                "channel",
                "customer",
                "output",
                "qty",
                "item",
                "remaining",
                "cancellationReason",
                "field",
                "before",
                "after",
            )
            if key in row
        }
        for row in records
    ]
