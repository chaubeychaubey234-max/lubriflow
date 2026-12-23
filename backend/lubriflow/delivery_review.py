"""Bounded buyer conversation. Only explicit, current PO IDs may reach planning."""

import re
import unicodedata

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from .agent_goals import Goal
from .domain import require, today


class DeliverySelection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    revision: int
    company: str
    supplier: str | None = None
    selected: list[str] = Field(default_factory=list, max_length=10)


class PreviewRequest(Goal):
    deliveries: DeliverySelection | None = None


SHOW = {
    "show overdue purchase orders",
    "which orders are late",
    "show overdue orders",
    "اعرض أوامر الشراء المتأخرة",
    "ما هي الطلبات المتأخرة",
}
REMIND = {
    "remind selected suppliers",
    "remind them",
    "chase selected orders",
    "ذكر الموردين المحددين",
    "ذكرهم",
}


def delivery_turn(body, state, tenant):
    """Return a review list, a constrained goal, or the original independent goal."""
    text = unicodedata.normalize("NFC", body.instruction).strip().rstrip("؟?").strip().casefold()
    context = body.deliveries
    if not context and text not in SHOW:
        return body
    require(not body.references, "Clear attached IDs before reviewing overdue orders.")
    supplier = None
    if context:
        if tenant.id != context.company or tenant.revision != context.revision:
            raise HTTPException(
                409, "Workspace changed. Clear the selection and review overdue orders again."
            )
        supplier = context.supplier

    vendors = {v["id"]: v["name"] for v in state["suppliers"]}
    late = [
        o
        for o in state["orders"]
        if o["status"] in {"Issued", "Acknowledged", "Part received"}
        and o.get("due")
        and o["due"] < today()
        and (supplier is None or o["supplier"] == supplier)
    ]
    if context and text in REMIND:
        ids = context.selected
        require(
            ids and len(ids) == len(set(ids)) and set(ids) <= {o["id"] for o in late},
            "Select one to ten distinct overdue orders in this list.",
        )
        return Goal(instruction="Chase overdue deliveries", references=ids)
    if context:
        match = re.fullmatch(r"(?:only those from|only from|فقط من) (.+)", text)
        require(match, "Use an exact supplier filter or clear the selection before starting another task.")
        matches = [
            key
            for key, name in vendors.items()
            if match[1] in {key.casefold(), unicodedata.normalize("NFC", name).casefold()}
        ]
        require(
            len(matches) == 1 and any(o["supplier"] == matches[0] for o in late),
            "Choose one supplier ID or unique name from these orders.",
        )
        supplier = matches[0]
        late = [o for o in late if o["supplier"] == supplier]
    rows = [
        dict(id=o["id"], supplier=o["supplier"], name=vendors.get(o["supplier"], o["supplier"]), due=o["due"])
        for o in sorted(late, key=lambda o: (o["due"], o["id"]))
    ]
    return dict(
        id=None,
        steps=[],
        deliveries=dict(
            company=tenant.id, revision=tenant.revision, supplier=supplier, selected=[], rows=rows
        ),
    )
