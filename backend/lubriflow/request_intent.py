"""Resolve explicit purchase requests against active company records before simulation."""

import re
from .domain import quantity, require

_LINE = re.compile(
    r'([0-9]{1,10}(?:\.[0-9]{1,6})?)\s+(?:(?:units? of|وحدة من)\s+)?("[^"]{1,150}"|[^",،;]{1,150}?(?=$|, |، | and (?=\d)| و ?(?=\d)))',
    re.I,
)


def parse_request(phrase):
    opening = re.match(
        r"^(?:request|requisition|raise (?:a )?(?:purchase request|requisition) for|create (?:a )?(?:purchase request|requisition) for|اطلب|أنشئ طلب شراء) ",
        phrase,
        re.I,
    )
    if not opening:
        return None
    rest = phrase[opening.end() :]
    result = []
    while rest:
        found = _LINE.match(rest)
        require(
            found and len(result) < 25,
            'Use a positive quantity followed by an item ID or quoted name. Example: Request 20 "Cartons".',
        )
        if not found[2].startswith('"'):
            require(
                not re.search(r"\b(?:under|except|unless|only|if|below|above|then)\b", found[2], re.I),
                "Use an exact item name without conditions.",
            )
        result.append((quantity(found[1]), found[2].strip('"')))
        rest = rest[found.end() :]
        if not rest:
            break
        delimiter = re.match(r"(?:, |، | and | و ?)", rest, re.I)
        require(
            delimiter and len(rest) > delimiter.end(), "Only explicit item and quantity pairs are supported."
        )
        rest = rest[delimiter.end() :]
    require(result, "Choose at least one item.")
    return ("requested", "requisition", "", result)


def resolve(state, requests):
    items = state["items"]
    lines = []
    for qty, name in requests:
        hits = [
            i
            for i in items
            if i.get("active", True)
            and name.casefold() in {str(i.get(k, "")).casefold() for k in ("id", "sku", "name")}
        ]
        require(len(hits) == 1, "No unique active item for " + name + ". Use the item ID.")
        item = hits[0]
        require(
            not any(line["item"] == item["id"] for line in lines),
            "Combine duplicate items into one quantity.",
        )
        lines.append(
            dict(item=item["id"], qty=qty, unit=item["unit"], price=item["price"], taxRate=item["taxRate"])
        )
    return dict(lines=lines, note="Requested quantities in base units at item master prices")
