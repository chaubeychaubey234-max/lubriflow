"""Narrow changes that never replace an entire document from browser input."""

from copy import deepcopy
from .domain import get, require, quantity, text, valid_date, voucher_date, today

CHANGES = {
    "adjustRequest": ("requisitions", "Pending"),
    "reschedulePO": ("orders", "Draft"),
    "changeBillDue": ("invoices", "Pending match"),
}


def amend(state, action, data, actor):
    group, status = CHANGES[action]
    row = get(state, group, data.get("id"))
    require(row["status"] == status, "Document is no longer editable.")
    voucher_date(state, row["date"])
    reason = text(data.get("reason"), "Change reason", True)
    require(len(reason) <= 180, "Use a shorter reason.")
    if action == "adjustRequest":
        require(row["createdBy"] == actor["id"], "Only the requester can change quantities.")
        line = next((x for x in row["lines"] if x["item"] == data.get("item")), None)
        require(line is not None and not line.get("entryUnit"), "Select an existing base-unit item.")
        value = quantity(data.get("qty"))
        before = line["qty"]
        require(value != before, "Quantity unchanged.")
        line["qty"] = value
    else:
        before = row["due"]
        value = valid_date(data.get("due"))
        require(value != before and value >= row.get("supplierDate", row["date"]), "Check the new due date.")
        if action == "reschedulePO":
            require(
                not any(r["po"] == row["id"] for r in state["receipts"] + state["invoices"]),
                "Downstream activity exists.",
            )
            row["history"].append(
                dict(
                    deepcopy({k: v for k, v in row.items() if k not in {"history", "changeLog"}}),
                    reason=reason,
                )
            )
            row["revision"] += 1
        row["due"] = value
    row.setdefault("changeLog", []).append(
        dict(
            action=action,
            by=actor["id"],
            date=today(),
            reason=reason,
            before=before,
            after=value,
            item=data.get("item") if action == "adjustRequest" else None,
        )
    )
    return row
