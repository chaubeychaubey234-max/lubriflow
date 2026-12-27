"""Normalize supported everyday language without dropping scope, limits or quoted text."""

import re
import unicodedata

from datetime import datetime
from zoneinfo import ZoneInfo
from .domain import require, add_days
from .field_edits import RULES, ARABIC

VERBS = r"set|change|update|adjust|move|request|raise|create|prepare|draft|submit|match|reconcile|queue|convert|close|release|اطلب|غير|عدل|غيّر|عدّل"
BOUNDARY = re.compile(
    r"(?:\s*[;؛\n]+\s*|,?\s+(?:and then|then|after that|next|ثم|، ثم)\s+|,?\s+and\s+(?=(?:"
    + VERBS
    + r")\s))",
    re.I,
)
PREFIX = re.compile(
    r"^(?:(?:please|could you|can you|would you|kindly|i need you to|i want you to|من فضلك|لو سمحت)\s+)+",
    re.I,
)
ALIASES = {
    "category": "itemCategory",
    "stock category": "itemCategory",
    "minimum stock": "itemReorder",
    "reorder level": "itemReorder",
    "target level": "itemTarget",
    "item lead time": "itemLeadTime",
    "supplier lead time": "supplierLeadTime",
    "vendor lead time": "supplierLeadTime",
    "pack quantity": "itemPack",
    "po note": "draftNote",
    "po reference": "draftReference",
    "po due date": "draftOrderDue",
    "delivery date": "draftOrderDue",
    "delivery instructions": "draftTerms",
    "payment date": "proposalSchedule",
    "sales order note": "salesNote",
    "فئة الصنف": "itemCategory",
    "موعد التسليم": "draftOrderDue",
}
LABELS = {**{r.label: k for k, r in RULES.items()}, **{v: k for k, v in ARABIC.items()}, **ALIASES}


def clauses(raw):
    raw = unicodedata.normalize("NFKC", raw).translate(
        str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹“”", '01234567890123456789""')
    )
    require(raw.count('"') % 2 == 0 and "\x00" not in raw, "Close the quotation marks before previewing.")
    literals = []

    def shield(match):
        literals.append(match[0])
        return f"\x00{len(literals) - 1}\x00"

    masked = re.sub(r'"[^"\n]*"', shield, raw.strip().rstrip(".!?؟"))
    require('"' not in masked, "Keep each quoted value on one line.")
    parts = BOUNDARY.split(masked)
    require(1 <= len(parts) <= 8, "Use one to eight instructions.")
    for part in parts:
        part = PREFIX.sub("", " ".join(part.split()))
        part = re.sub(r"\s+please$", "", part, flags=re.I)
        yield re.sub("\x00([0-9]+)\x00", lambda m: literals[int(m[1])], part)


def normalize_task(part):
    substitutions = (
        (r"(?:turn|convert) (PR-\d+) into (?:a |an )?(?:po|purchase order)", r"draft PO for \1"),
        (
            r"(?:make|create|prepare|raise|draft) (?:a |an )?(po|purchase order|rfq) (?:from|for) (PR-\d+)",
            r"draft \1 for \2",
        ),
        (r"(?:send|submit) (PO-\d+) for approval", r"submit \1"),
        (r"(?:send|submit) (?:it|them|these orders) for approval", "submit them for approval"),
        (r"(?:check|match) (?:invoice|bill) (BILL-\d+)", r"match \1"),
        (
            r"(?:create|draft|raise|prepare|make) (?:a |an )?(?:pr|purchase requisition|purchase request|requisition) (?:for|with) (.+)",
            r"request \1",
        ),
        (
            r"(?:i need|we need|i would like to request|أحتاج|نحتاج|اريد طلب|أريد طلب) ([0-9].+)",
            r"request \1",
        ),
        (r"(?:adjust|modify) (.+)", r"change \1"),
        (r"(?:عدل|غير) (.+)", r"عدّل \1"),
    )
    for pattern, replacement in substitutions:
        if m := re.fullmatch(pattern, part, re.I):
            return m.expand(replacement)
    return part


def conversational_edit(part, previous):
    match = re.fullmatch(
        r"(?:change|set|update|عدّل|غيّر) (?:the )?(.+?) (?:to|إلى|الى) (.+?) (?:because|since|reason|بسبب) (.+)",
        part,
        re.I,
    )
    if not match:
        return None
    subject, value, reason = match.groups()
    if '"' in reason and not re.fullmatch(r'"[^"]+"', reason):
        return None
    if '"' in value and not re.fullmatch(r'"[^"]+"', value):
        return None
    if not reason.startswith('"'):
        require(
            not re.search(
                r"\b(?:unless|except|if|only|provided|without|then|and|or|إلا|إذا|فقط)\b", reason, re.I
            ),
            "Separate extra tasks with then. Put a multi-part reason in quotes.",
        )
    reason = reason.strip('"')
    if not value.startswith('"'):
        require(
            not re.search(r"\b(?:unless|except|if|provided|only when|and|or)\b", value, re.I),
            "Please quote the exact new value.",
        )
    value = value.strip('"')
    for label, action in sorted(LABELS.items(), key=lambda x: -len(x[0])):
        rule = RULES[action]
        if rule.kind.startswith("line"):
            continue
        suffix = re.fullmatch(re.escape(label) + r" (?:of |on |for |لـ)?(.+)", subject, re.I)
        prefix = re.fullmatch(r"(.+?)(?:'s|’s)? " + re.escape(label), subject, re.I)
        target = suffix or prefix
        if target:
            ref = target[1]
        elif subject.casefold() in {label, "its " + label}:
            ref = "it"
        else:
            continue
        if ref.casefold() in {"it", "its", "this", "that", "the same item", "the same record", "نفسه"}:
            require(
                previous and previous[1] in RULES and RULES[previous[1]].group == rule.group,
                "Specify the record ID for this change.",
            )
            ref = previous[2]
        elif re.fullmatch(r"[a-z][a-z0-9-]*-[a-z0-9-]+", ref, re.I):
            ref = ref.upper()
        else:
            require(
                re.fullmatch(r'"[^"]+"', ref) or not re.search(r'[";]', ref),
                "Use an exact record name or ID.",
            )
            ref = "@" + ref.strip('"')
        if rule.kind == "days":
            value = re.sub(r" (?:days?|أيام)$", "", value, flags=re.I)
        if rule.kind == "date":
            day = datetime.now(ZoneInfo("Asia/Dubai")).date().isoformat()
            value = {
                "tomorrow": add_days(day, 1),
                "today": day,
                "غدا": add_days(day, 1),
                "اليوم": day,
            }.get(value.casefold(), value)
        return ("amend", action, ref, dict(value=value, reason=reason))
    return None


def identify(state, action, ref):
    if not ref.startswith("@"):
        return ref
    key = ref[1:].casefold()
    matches = [
        r
        for r in state[RULES[action].group]
        if r.get("active", True)
        and any(str(r.get(k, "")).casefold() == key for k in ("name", "number", "sku", "id"))
    ]
    require(len(matches) == 1, "Please choose one record by ID. The name is missing or ambiguous.")
    return matches[0]["id"]
