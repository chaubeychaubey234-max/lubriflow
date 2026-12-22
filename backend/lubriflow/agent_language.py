"""Compile a bounded set of linked procurement instructions into one transaction."""

import re
import unicodedata

from .agent_goals import Goal, compile_goal, interpret
from .domain import RuleError, add_days, get, qualified, require, today
from .messaging import policy
from .workflow_steps import apply_step

VERB = (
    r"buy|order|request|purchase|raise|create|submit|make|draft|prepare|generate|"
    r"send|follow up|remind|chase|handle|forecast|replenish|restock|award|convert|"
    r"turn|plan|issue|اطلب|اشتر|أنشئ|أرسل|تابع|جهز|عالج|توقع"
)
BOUNDARY = re.compile(
    r"(?:[;\n؛]+|[.!?]\s+|(?:,?\s+(?:and then|then|also|next|after that|ثم)\s+)|"
    r"(?:,\s*(?:and )?|\s+and |،\s*|\s+و)(?=(?:" + VERB + r")(?:\s+|~)))",
    re.I,
)
ID = r"PR-\d{6,}"


def clauses(sentence):
    value = unicodedata.normalize("NFKC", sentence).strip().lower().strip(" .!?؟")
    value = value.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789"))
    value = re.sub(r"اعتمد\s+عرض\s+السعر\s+وأرسل\s+للموافقة", "اعتمد عرض السعر~أرسل للموافقة", value)
    value = re.sub(
        r"^(?:would you(?: mind)? |could you |can you |please |i need you to |من فضلك )+", "", value
    )
    value = re.sub(
        r",?\s+(?:and|then|and then) (?:send|email) (?:them|those|these|it) (?:after approval|when approved|once approved)\b",
        " @sendAfter",
        value,
    )
    value = re.sub(
        r",?\s+(?:and|then) (?:submit|send) (?:them|those|these|it) for approval\b", " @submitFor", value
    )
    value = re.sub(
        r"\b(create|draft|prepare|generate|raise|make|أنشئ) (?:and |و)(send|submit|أرسل)\b",
        lambda m: m[1] + "~" + m[2],
        value,
    )
    value = value.replace(" and send after approval", " @sendAfter").replace(
        " وأرسلها بعد الموافقة", " @arabicAfter"
    )
    value = re.sub(r"((?:award|accept) (?:the )?(?:quote|quotation)) and submit", r"\1~submit", value)
    value = re.sub(r"(?:\s+and\s+|,\s+)(?=\d+(?:\.\d+)?\s+)", ";buy ", value)
    parts = [x.strip(" ,،") for x in BOUNDARY.split(value) if x.strip(" ,،")]
    require(1 <= len(parts) <= 8, "Use one to eight tasks per confirmation.")
    return [
        x.replace("~أرسل", " وأرسل")
        .replace("~", " and ")
        .replace("@sendAfter", "and send after approval")
        .replace("@arabicAfter", "وأرسلها بعد الموافقة")
        .replace("@submitFor", "and submit for approval")
        for x in parts
    ]


def normalize(part):
    part = " ".join(part.split())
    part = re.sub(r"^make draft orders\b", "draft pos", part)
    part = re.sub(r"^nudge suppliers on delayed deliveries$", "chase overdue deliveries", part)
    part = re.sub(r"^(?:please |also |kindly )+", "", part)
    part = re.sub(
        r"^(?:we need|i need|can we get|procure|purchase|get me|please get|put in a request for|raise a purchase request for|order me) (?=\d)",
        "buy ",
        part,
    )
    part = re.sub(
        r"^(?:take care of|sort out|deal with) (?:the |our )?(?:stock shortages|low stock|shortages|replenishment)$",
        "handle shortages",
        part,
    )
    part = re.sub(
        r"^(?:top up|restock|replenish) (?:all )?(?:low stock items|low inventory|inventory|items below reorder level)$",
        "handle shortages",
        part,
    )
    part = re.sub(
        r"^(?:follow up (?:with suppliers )?(?:about|on|for)|chase up|chase suppliers (?:for|about)) (?:the |all )?(?:late|overdue|delayed) (?:orders|deliveries|pos)\b",
        "chase overdue deliveries",
        part,
    )
    part = re.sub(
        r"^(?:remind suppliers about|follow up on) (?:open |unanswered |outstanding )?(?:rfqs|quotation requests)\b",
        "send rfq reminders",
        part,
    )
    part = re.sub(
        r"^((?:create|make|draft|prepare|generate) (?:purchase orders?|pos?)) (for [^;]+?) and submit for approval",
        r"create and submit pos \2",
        part,
    )
    part = re.sub(
        r"^turn (pr-\d{6,}) into (?:a )?(?:po|purchase order)( and submit for approval)?$",
        lambda m: ("create and submit" if m[2] else "draft") + " pos for " + m[1],
        part,
    )
    part = re.sub(r"^(?:ask suppliers for|obtain|collect) (?:quotes|quotations)\b", "request quotes", part)
    part = re.sub(r"^(?:raise|generate|make) and submit ", "create and submit ", part)
    part = re.sub(r"^(?:أريد شراء|اشتري|أحتاج إلى) (?=\d)", "اشتر ", part)
    part = part.replace("أوامر الشراء للموافقة", "أوامر الشراء وأرسلها للموافقة")
    part = re.sub(
        r"( (?:for|from) pr-\d{6,}(?:[ ,]+pr-\d{6,})*) and send after approval$",
        r" and send after approval\1",
        part,
    )
    return part


def invite(state, identity, match):
    request = get(state, "requisitions", match["pr"].upper())
    require(request["status"] == "Approved", "Choose an approved request.")
    refs = re.split(r"\s*(?:,|،|\band\b)\s*", match["vendors"])
    require(1 <= len(refs) <= 10, "Choose up to ten suppliers.")
    steps, seen = [], set()
    for ref in refs:
        vendors = [
            s for s in state["suppliers"] if ref.casefold() in (s["id"].casefold(), s["name"].casefold())
        ]
        require(
            len(vendors) == 1 and qualified(vendors[0]), "Use a unique qualified supplier name or SUP number."
        )
        vendor = vendors[0]["id"]
        require(vendor not in seen, "Choose each supplier once.")
        seen.add(vendor)
        data = dict(
            requisition=request["id"],
            supplier=vendor,
            due=add_days(today(), 7),
            note="Requisition " + request["id"],
            lines=[dict(item=l["item"], qty=l["qty"], price=0) for l in request["lines"]],
        )
        result, effects = apply_step(state, "createRFQ", data, identity)
        steps.append(dict(action="createRFQ", data=data, effects=effects, goal="invite"))
        if match["verb"] != "draft rfqs":
            message = dict(source=result["id"], purpose="rfq", channel=policy(state)["channel"])
            _, effects = apply_step(state, "queueSupplierMessage", message, identity)
            steps.append(dict(action="queueSupplierMessage", data=message, effects=effects, goal="invite"))
    return steps


def compile_batch(state, identity, body):
    parts = clauses(body.instruction)
    require(
        len(parts) == 1 or not body.references, "For several tasks, place document IDs next to each task."
    )
    steps, summaries, seen = [], [], set()
    stock = {}
    for n, raw in enumerate(parts, 1):
        part = normalize(raw)
        previous = [s for s in steps if s["task"] == n - 1]
        named = re.fullmatch(
            r"(?P<verb>invite|request quotes from|send rfqs to|draft rfqs|create and send rfqs to) (?P<vendors>.+?) for (?P<pr>"
            + ID
            + r")",
            part,
            re.I,
        )
        try:
            if named:
                require(not body.references, "Use one requisition ID in the instruction.")
                group = invite(state, identity, named)
            else:
                if (
                    part in ("send them", "send those rfqs", "send these rfqs", "send the rfqs", "أرسلها")
                    and previous
                ):
                    ids = [s["effects"][0]["id"] for s in previous if s["action"] == "createRFQ"]
                    require(bool(ids) and len(ids) == len(previous), "Specify the RFQs to send.")
                    intent = ("rfqSend", ids, False)
                elif (
                    part
                    in (
                        "submit them",
                        "submit those orders",
                        "submit them for approval",
                        "submit for approval",
                    )
                    and previous
                ):
                    require(
                        all(s["action"] == "convert" for s in previous), "Specify which orders to submit."
                    )
                    group = []
                    for row in [r for s in previous for r in s["effects"]]:
                        data = dict(id=row["id"])
                        _, effects = apply_step(state, "submit", data, identity)
                        group.append(dict(action="submit", data=data, effects=effects, goal="submit"))
                    intent = None
                else:
                    intent = interpret(Goal(instruction=part, references=body.references))
                    if not intent:
                        return dict(id=None, steps=[], clarify=True, task=n, phrase=raw)
                if intent:
                    group = compile_goal(state, identity, intent, summary=stock if len(parts) == 1 else None)
            if not group:
                if len(parts) == 1:
                    return dict(id=None, steps=[], **stock)
                raise RuleError("No eligible records. Remove this task or correct its scope.")
            for step in group:
                if step["action"] == "requisition":
                    for line in step["data"]["lines"]:
                        require(line["item"] not in seen, "Combine requests for the same item.")
                        seen.add(line["item"])
                step["task"] = n
                steps.append(step)
            require(len(steps) <= 50, "Split this plan into smaller batches.")
            summaries.append(dict(task=n, goal=group[0]["goal"], instruction=raw, count=len(group)))
        except RuleError as exc:
            if len(parts) == 1:
                raise
            raise RuleError(f"Task {n} — {exc} No actions saved.") from None
    return dict(
        steps=steps, tasks=summaries, **stock, intent=summaries[0]["goal"] if len(parts) == 1 else "batch"
    )
