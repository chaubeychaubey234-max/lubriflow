"""Bounded language interpretation. Only server-built steps may change data."""

import re
import unicodedata
from copy import deepcopy

from pydantic import BaseModel, ConfigDict, Field

from .domain import allowed, dec, get, qualified, require, suggest, today
from .messaging import fingerprint, policy, recipient, render
from .workflow_steps import apply_step

# Match the entire request so exclusions, monetary limits and unfamiliar
# qualifiers can never silently turn into a broader operation.
PATTERNS = {
    "replenish": r"(?:handle|plan|prepare|create|replenish|restock) (?:stock |inventory )?(?:shortages|replenishment|low stock|reorder requests|requisitions for shortages)|عالج نقص المخزون|أعد طلبات التوريد",
    "forecast": r"(?:forecast|plan|prepare) (?:forecast based |forecast )?(?:reorders|forecast replenishment)|توقع احتياجات المخزون",
    "draft": r"(?:draft|prepare|create) (?:draft )?(?:pos?|purchase orders?)|أنشئ أوامر شراء",
    "submit": r"(?:create and submit|prepare and submit|generate and submit|raise and submit) (?:pos?|purchase orders?)(?: for approval)?|(?:convert|turn) (?:approved )?(?:requests|requisitions) (?:into|to) (?:pos|purchase orders) and submit(?: for approval)?|أنشئ أوامر الشراء وأرسلها للموافقة",
    "rfqSend": r"send (?:open |existing )?(?:rfq|rfqs)|أرسل طلبات عروض الأسعار",
    "source": r"(?:draft|prepare|create) (?:rfqs?|requests? for quotations?)|جهز طلبات عروض الأسعار",
    "invite": r"(?:prepare and send|create and send|draft and send|request) (?:rfqs?|requests? for quotations?|quotes|quotations)|اطلب عروض أسعار|أنشئ وأرسل طلبات عروض الأسعار",
    "award": r"(?:award|accept) (?:the )?(?:quotation|quote) and submit(?: for approval)?|اعتمد عرض السعر وأرسل للموافقة",
    "dispatch": r"(?:send|issue) (?:approved )?(?:pos?|purchase orders?)|أرسل أوامر الشراء المعتمدة",
    "chase": r"(?:chase|follow up on|send reminders for) (?:overdue |late )?deliveries|تابع التوريدات المتأخرة",
    "remind": r"(?:send )?(?:rfq|quotation) reminders|أرسل تذكيرات عروض الأسعار",
    "ack": r"(?:send )?(?:po )?acknowledg(?:e)?ment reminders|ذكر الموردين بتأكيد الطلبات",
}
REFERENCE = re.compile(r"\b(?:PR|RFQ|REQQUOTE|PO)-\d{6,}\b", re.I)


class Goal(BaseModel):
    model_config = ConfigDict(extra="forbid")
    instruction: str = Field(min_length=1, max_length=1600)
    references: list[str] = Field(default_factory=list, max_length=10)


def interpret(body):
    value = unicodedata.normalize("NFKC", body.instruction).strip().lower().strip(" .!?؟")
    value = re.sub(r"^(please |can you |could you |من فضلك )", "", value)
    value = " ".join(value.split())
    value = re.sub(r"^(?:i need you to |i want you to |please )", "", value)
    value = value.replace(" & ", " and ").replace("then send them after approval", "and send after approval")
    buy = re.fullmatch(
        r"(?:buy|order|request|raise a requisition for|create a requisition for|اطلب|اشتر)\s+(\d{1,9}(?:\.\d{1,3})?)\s+(?:units? of |وحدة من )?(.+)",
        value,
    )
    if buy:
        require(not body.references, "Remove document IDs before requesting an item.")
        return "itemRequest", [buy.group(1), buy.group(2)], False
    refs = [r.upper() for r in REFERENCE.findall(value)]
    if len(refs) != len(re.findall(r"(?:pr|rfq|reqquote|po)-[0-9]{6,}", value)):
        return None
    if body.references:
        require(not refs, "Choose either typed or attached references.")
        refs = [
            r.strip().upper().translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")) for r in body.references
        ]
    require(
        len(refs) <= 10 and len(refs) == len(set(refs)) and all(REFERENCE.fullmatch(r) for r in refs),
        "Use up to ten distinct document IDs.",
    )
    value = re.sub(
        r"(?:(?:for|from|using|on|لـ) )?(?:(?:pr|rfq|reqquote|po)-\d{6,}[ ,،]*)+$", "", value
    ).strip()
    value = re.sub(r"\s+", " ", value)
    value = re.sub(
        r"\b(?:the |our )(?=purchase orders?|pos?|approved requisitions|approved requests|rfqs?)", "", value
    )
    value = re.sub(r"^(?:make|generate|raise) (?:the )?(?=pos?|purchase orders?|rfqs?)", "create ", value)
    value = re.sub(
        r"^create (pos?|purchase orders?) and (?:route|submit)(?: them)? for approval",
        r"create and submit \1",
        value,
    )
    value = re.sub(
        r"(?:,? then |, )send(?: them)? (?:when|once) approved$", " and send after approval", value
    )
    value = value.replace(" and send them after approval", " and send after approval")
    send = value.endswith((" and send after approval", " وأرسلها بعد الموافقة"))
    if send:
        value = value.removesuffix(" and send after approval").removesuffix(" وأرسلها بعد الموافقة")
    value = re.sub(
        r" (?:from|for) (?:all )?(?:approved )?(?:purchase )?(?:requests|requisitions)$", "", value
    )
    key = next((k for k, p in PATTERNS.items() if re.fullmatch(p, value)), None)
    if key is None or (send and key not in {"submit", "award"}):
        return None
    if refs:
        prefix = {
            "award": "RFQ",
            "dispatch": "PO",
            "chase": "PO",
            "ack": "PO",
            "rfqSend": "REQQUOTE",
            "remind": "REQQUOTE",
        }.get(key, "PR")
        require(all(r.startswith(prefix + "-") for r in refs), "Check document type for this task.")
    if key == "award":
        require(len(refs) == 1, "Choose one quotation by its RFQ- number before awarding.")
    if key in {"forecast", "replenish"}:
        require(not refs, "Stock planning uses the whole company. Remove document references to continue.")
    return key, refs, send


def envelope(state, order):
    supplier = get(state, "suppliers", order["supplier"])
    require(qualified(supplier), "Supplier is no longer qualified.")
    channel = policy(state)["channel"]
    subject, body = render(state, "po", order)
    return dict(
        source=order["id"],
        supplier=order["supplier"],
        channel=channel,
        revision=fingerprint(order),
        recipient=recipient(supplier, channel),
        subject=subject,
        body=body,
        purpose="po",
        status="After approval",
    )


def compile_goal(state, identity, intent, *, summary=None):
    from .assist import proposals

    key, refs, send = intent
    require(not state["settings"].get("automationPaused"), "Automation paused.")
    steps = []

    def add(action, data):
        require(allowed(identity, action), "Permission required for this step.")
        _, effects = apply_step(state, action, data, identity)
        steps.append(dict(action=action, data=data, effects=deepcopy(effects), goal=key))
        return effects

    if key == "itemRequest":
        qty, name = refs
        items = [
            i
            for i in state["items"]
            if name
            in (
                i["id"].casefold(),
                i.get("sku", "").casefold(),
                unicodedata.normalize("NFKC", i["name"]).casefold(),
            )
        ]
        require(len(items) == 1, "Use the exact item name or item ID, with the quantity in its base unit.")
        item = items[0]
        require(dec(qty) > 0 and item.get("active", True), "Choose an active item and a positive quantity.")
        require(qualified(get(state, "suppliers", item["supplier"])), "Supplier qualification required.")
        price = suggest(state, item["supplier"], item["id"])
        line = dict(
            item=item["id"], qty=qty, **{k: price[k] for k in ("price", "discount", "taxRate") if k in price}
        )
        add("requisition", dict(lines=[line], note="Purchase request · " + price["source"]))
        return steps
    if key == "award":
        candidates = proposals(state, "award", identity, refs[0])
    elif key in {"remind", "chase", "ack", "dispatch", "rfqSend"}:
        from .domain import RuleError
        from .messaging import eligible, queue

        purpose = {
            "remind": "rfqReminder",
            "chase": "deliveryChase",
            "ack": "ackReminder",
            "dispatch": "po",
            "rfqSend": "rfq",
        }[key]
        collection = "rfqs" if key in {"remind", "rfqSend"} else "orders"
        channel = policy(state)["channel"]
        candidates = []
        for row in state[collection]:
            if refs and row["id"] not in refs:
                continue
            if key == "dispatch" and row["status"] != "Approved":
                continue
            if purpose in {"po", "rfq"} and any(
                m["source"] == row["id"]
                and m["purpose"] == purpose
                and m["sourceRevision"] == fingerprint(row)
                for m in state["communications"]
            ):
                continue
            try:
                eligible(state, purpose, row)
                # Each reminder type is planned independently. An acknowledgement
                # reminder must not consume the delivery chase for this order.
                probe = dict(state, communications=list(state["communications"]))
                queue(probe, purpose, row["id"], channel, identity)
            except RuleError:
                if refs:
                    raise
                continue
            candidates.append(
                ("queueSupplierMessage", dict(source=row["id"], purpose=purpose, channel=channel))
            )
    else:
        task = {"draft": "purchase", "submit": "purchase", "source": "rfqDraft", "invite": "rfqDraft"}.get(
            key, key
        )
        candidates = proposals(state, task, identity)
    if refs:

        def reference(d):
            return d.get("requisition") or d.get("id") or d.get("source")

        candidates = [(a, d) for a, d in candidates if reference(d) in refs]
        require(
            {reference(d) for _, d in candidates} == set(refs),
            "Some references are missing or ineligible. Check status, supplier consent and document type.",
        )
    if key in {"forecast", "replenish"} and summary is not None:
        summary.update(
            method="forecast" if key == "forecast" else "threshold",
            eligible=len(candidates),
            selected=min(len(candidates), 10),
            remaining=max(0, len(candidates) - 10),
        )
        candidates = candidates[:10]
    require(len(candidates) <= 10, "More than ten eligible records. Select a smaller batch by document ID.")
    for action, data in candidates:
        result = add(action, data)
        if key == "invite":
            add(
                "queueSupplierMessage",
                dict(source=result[0]["id"], purpose="rfq", channel=policy(state)["channel"]),
            )
        if key in {"submit", "award"}:
            for order in result:
                add("submit", dict(id=order["id"]))
                if send:
                    require(allowed(identity, "queueSupplierMessage"), "Messaging access required.")
                    data = dict(source=order["id"], purpose="po", channel=policy(state)["channel"])
                    steps.append(
                        dict(
                            goal=key,
                            action="afterApproval",
                            data=data,
                            effects=[envelope(state, get(state, "orders", order["id"]))],
                        )
                    )
    return steps


def execute_goal(state, identity, plan, waiting):
    from .domain import RuleError

    progress = {}
    try:
        return _execute_goal(state, identity, plan, waiting, progress)
    except RuleError as error:
        error.task_number = progress.get("task")
        raise


def _execute_goal(state, identity, plan, waiting, progress):
    effects = []
    deferred = [s for s in plan.steps if s["action"] == "afterApproval"]
    if waiting:
        require(bool(deferred), "No approved send instruction.")
        pending = False
        for step in deferred:
            progress["task"] = step.get("task", 1)
            order = get(state, "orders", step["data"]["source"])
            require(
                order["status"] != "Rejected" and not (order["status"] == "Draft" and order.get("rejection")),
                "Approval rejected.",
            )
            vendor = get(state, "suppliers", order["supplier"])
            require(qualified(vendor), "Qualification changed.")
            require(
                recipient(vendor, step["data"]["channel"]) == step["effects"][0]["recipient"],
                "Contact changed.",
            )
            require(order["status"] in {"Approved", "Pending approval"}, "Order status changed.")
            require(envelope(state, order) == step["effects"][0], "Supplier, terms or revision changed.")
            pending |= order["status"] == "Pending approval"
        if pending:
            return dict(status="Waiting for approval")
        for step in deferred:
            progress["task"] = step.get("task", 1)
            _, rows = apply_step(state, "queueSupplierMessage", step["data"], identity)
            require(rows[0]["status"] == "Queued", "Message already processed.")
            effects.extend(rows)
    else:
        for step in plan.steps:
            progress["task"] = step.get("task", 1)
            if step["action"] == "afterApproval":
                require(
                    envelope(state, get(state, "orders", step["data"]["source"])) == step["effects"][0],
                    "Message changed.",
                )
                continue
            require(
                step["action"]
                in {
                    "requisition",
                    "forecastRequisition",
                    "createRFQ",
                    "queueSupplierMessage",
                    "quote",
                    "award",
                    "convert",
                    "submit",
                },
                "Unsupported action.",
            )
            if step["action"] == "quote":
                data = step["data"]
                vendor = get(state, "suppliers", data["supplier"])
                require(
                    step["goal"] == "emailQuote"
                    and qualified(vendor)
                    and data["note"]
                    == "Email quotation for " + data["rfq"] + " from " + recipient(vendor, "email").casefold()
                    and get(state, "rfqs", data["rfq"])["due"] >= today(),
                    "Invitation changed.",
                )
            _, rows = apply_step(state, step["action"], step["data"], identity)
            require(rows == step["effects"], "Preview changed.")
            effects.extend(rows)
    ids = list(dict.fromkeys(row["id"] for row in effects))
    orders = [key for key in ids if key.startswith("PO-")]
    messages = [key for key in ids if key.startswith("MSG-")]
    result = dict(records=ids, orders=orders, messages=messages, status="Completed")
    if not waiting:
        tasks = {}
        for step in plan.steps:
            progress["task"] = step.get("task", 1)
            n = step.get("task", 1)
            row = tasks.setdefault(n, dict(task=n, goal=step["goal"], records=[]))
            for record in step["effects"]:
                if record.get("id") and record["id"] not in row["records"]:
                    row["records"].append(record["id"])
        result["tasks"] = list(tasks.values())
    if deferred and not waiting:
        result["status"] = "Waiting for approval"
    elif messages:
        result["status"] = "Outbox"
    elif any(s["action"] == "submit" for s in plan.steps):
        result["status"] = "Submitted"
    return result
