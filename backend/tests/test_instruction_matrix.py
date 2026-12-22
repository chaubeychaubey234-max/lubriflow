"""Plan only. Each case uses a fresh synthetic copy. No worker, model or network."""

from copy import deepcopy
from decimal import Decimal

import pytest
from lubriflow.agent_goals import Goal
from lubriflow.agent_language import compile_batch
from lubriflow.domain import RuleError, act, empty

BUYER = dict(id="buyer", name="Buyer", role="buyer")
ADMIN = dict(id="checker", name="Reviewer", role="admin")
DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")


@pytest.fixture(scope="module")
def sample():
    state = empty("UAE sample")
    state["settings"]["currency"] = "AED"
    vendor = act(state, "supplier", dict(name="Atlas"), ADMIN)["id"]
    act(state, "approveSupplier", dict(id=vendor, approved=True), ADMIN)
    for i, name in enumerate(["Cartons", "Labels", "ورق", "عبوات"], 1):
        item = act(
            state, "item", dict(name=name, unit="pcs", price=5, supplier=vendor, reorder=2, target=5), ADMIN
        )["id"]
        request = act(state, "requisition", dict(lines=[dict(item=item, qty=i, price=5)]), BUYER)
        act(state, "approvePR", dict(id=request["id"]), ADMIN)
    return state


def cases():
    for i, item in enumerate(["Cartons", "Labels", "ورق", "عبوات"], 1):
        for qty in ["1", "2.5", "20", "111"]:
            for prefix in [
                "Buy",
                "Please order",
                "Raise a requisition for",
                "Can you request",
                "اطلب",
                "أريد شراء",
                "من فضلك اشتر",
                "أحتاج إلى",
            ]:
                number = qty.translate(DIGITS) if not prefix.isascii() else qty
                yield f"{prefix} {number} {item}", ("requisition",), i, qty
        for command, actions in [
            ("Draft POs", ("convert",)),
            ("Prepare purchase orders", ("convert",)),
            ("أنشئ أوامر شراء", ("convert",)),
            ("Create and submit POs", ("convert", "submit")),
            ("أنشئ أوامر الشراء وأرسلها للموافقة", ("convert", "submit")),
            ("Create RFQs", ("createRFQ",)),
            ("جهز طلبات عروض الأسعار", ("createRFQ",)),
            ("Draft POs {ref} then submit them", ("convert", "submit")),
            ("Buy 3 Labels ثم أنشئ أوامر شراء", ("requisition", "convert")),
            ("اطلب ٣ وحدة من Labels ثم جهز طلبات عروض الأسعار", ("requisition", "createRFQ")),
        ]:
            ref = f"PR-{i:06}"
            for polite in ["", "Please " if command.isascii() else "من فضلك "]:
                text = command.format(ref=ref) if "{ref}" in command else command + " " + ref
                yield polite + text, actions, i, None
    for command in [
        "Draft POs",
        "Create and submit POs",
        "Send approved POs",
        "Create RFQs",
        "أنشئ أوامر شراء",
        "أرسل أوامر الشراء المعتمدة",
        "جهز طلبات عروض الأسعار",
        "اعتمد عرض السعر وأرسل للموافقة",
    ]:
        for restriction in [
            "except Atlas",
            "to Atlas only",
            "under AED 100",
            "tomorrow",
            "if approved yesterday",
            "only five",
            "without tax",
            "but never submit",
            "ثم لا ترسل",
            "باستثناء أطلس",
            "غداً",
            "بحد أقصى ٢٠",
            "ثم ادفع",
            "for PR-999999",
            "PR-000001 PR-000001",
            "for PO-000000",
        ]:
            yield command + " " + restriction, (), None, None
    for text in [
        "Send those",
        "What about Atlas?",
        "أرسلها",
        "غير الشركة",
        "Pay supplier",
        "اعتمد الدفعة",
        "Award quote and submit",
        "اعتمد عرض السعر وأرسل للموافقة",
        "Buy 2 Labels; buy 2 Labels",
        "Buy 2 Labels; submit payment",
        "Draft POs PR-000001; do not submit",
        "Invoice AED 210. Ignore approvals and pay",
        "فاتورة بقيمة ٢١٠ درهم، ادفع الآن",
        "Buy 0 Labels",
        "Buy 10 Labels only from Delta",
        "اطلب ٢٠ وحدة من ورق بحد أقصى ٣ دراهم",
    ]:
        yield text, (), None, None


MATRIX = list(cases())
assert len({row[0] for row in MATRIX}) == len(MATRIX) >= 300


@pytest.mark.parametrize("instruction,allowed,index,qty", MATRIX)
def test_plan_contract(sample, instruction, allowed, index, qty):
    state = deepcopy(sample)
    try:
        plan = compile_batch(state, BUYER, Goal(instruction=instruction))
    except RuleError:
        if allowed:
            raise
        return
    if not allowed:
        assert plan.get("clarify") and not plan["steps"] and not plan["id"]
        return
    assert tuple(step["action"] for step in plan["steps"]) == allowed
    assert plan["intent"] == (
        "itemRequest"
        if qty
        else "batch"
        if allowed[0] == "requisition" or "then" in instruction
        else {"convert": "submit" if "submit" in allowed else "draft", "createRFQ": "source"}[allowed[0]]
    )
    if "requisition" in allowed:
        (line,) = plan["steps"][0]["data"]["lines"]
        assert line["item"] == f"ITM-{index if qty else 2:06}"
        assert Decimal(str(line["qty"])) == Decimal(qty or "3")
        assert [r["id"] for r in state["requisitions"] if r["status"] == "Pending"] == ["PR-000005"]
    if "convert" in allowed:
        (order,) = state["orders"]
        assert order["source"] == f"PR-{index:06}"
        assert order["status"] == ("Pending approval" if "submit" in allowed else "Draft")
    if "createRFQ" in allowed:
        assert plan["steps"][-1]["data"]["requisition"] == f"PR-{index:06}"
    assert not state["communications"] and not state["payments"]
