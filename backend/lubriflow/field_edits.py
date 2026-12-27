"""Named field permissions shared by staff forms and confirmed workflows.

No user-provided field names, nested patches or replacement records reach the domain.
"""

from dataclasses import dataclass, asdict
import re


@dataclass(frozen=True)
class Rule:
    group: str
    field: str
    label: str
    roles: str
    visibility: str
    status: str = ""
    kind: str = "text"
    owner: str = ""
    manual: bool = False


RULES = {
    "supplierAddress": Rule(
        "suppliers", "address", "supplier address", "buyer", "logistics", "", "text", manual=True
    ),
    "supplierTerms": Rule(
        "suppliers", "terms", "supplier terms", "buyer", "purchasingTerms", "", "text", manual=True
    ),
    "supplierCreditDays": Rule(
        "suppliers", "creditDays", "supplier credit days", "buyer", "purchasingTerms", "", "days", manual=True
    ),
    "itemGrade": Rule("items", "grade", "item grade", "buyer", "grade", "", "text"),
    "itemSku": Rule("items", "sku", "item sku", "buyer", "identity", "", "unique", manual=True),
    "itemTitle": Rule("items", "name", "item name", "buyer", "identity", "", "unique", manual=True),
    "requestDepartment": Rule(
        "requisitions",
        "department",
        "request department",
        "requester buyer",
        "department",
        "Pending",
        "text",
        owner="createdBy",
    ),
    "quoteLead": Rule(
        "quotes",
        "leadDays",
        "quoted lead days",
        "buyer",
        "planning",
        "Received",
        "days",
        owner="createdBy",
        manual=True,
    ),
    "quoteExpiry": Rule(
        "quotes",
        "valid",
        "supplier quote expiry",
        "buyer",
        "quoteValidity",
        "Received",
        "date",
        owner="createdBy",
        manual=True,
    ),
    "quotePaymentDays": Rule(
        "quotes",
        "paymentDays",
        "quoted payment days",
        "buyer",
        "purchasingTerms",
        "Received",
        "days",
        owner="createdBy",
        manual=True,
    ),
    "quoteNote": Rule(
        "quotes", "note", "supplier quote note", "buyer", "notes", "Received", "text", owner="createdBy"
    ),
    "draftContact": Rule(
        "orders", "contact", "order contact", "buyer", "contactDetails", "Draft", "text", manual=True
    ),
    "draftDeliveryAddress": Rule(
        "orders",
        "deliveryAddress",
        "order delivery address",
        "buyer",
        "orderAddresses",
        "Draft",
        "text",
        manual=True,
    ),
    "draftBillingAddress": Rule(
        "orders",
        "billingAddress",
        "order billing address",
        "buyer",
        "orderAddresses",
        "Draft",
        "text",
        manual=True,
    ),
    "draftPaymentDays": Rule(
        "orders",
        "paymentDays",
        "order payment days",
        "buyer",
        "purchasingTerms",
        "Draft",
        "days",
        manual=True,
    ),
    "draftPaymentTerms": Rule(
        "orders",
        "paymentTerms",
        "order payment terms",
        "buyer",
        "purchasingTerms",
        "Draft",
        "text",
        manual=True,
    ),
    "draftOrderDue": Rule("orders", "due", "order due date", "buyer", "dates", "Draft", "date"),
    "draftOrderDescription": Rule(
        "orders", "description", "order line description", "buyer", "lines", "Draft", "lineText"
    ),
    "salesQuoteDue": Rule("salesQuotes", "due", "sales quote due date", "sales", "dates", "Open", "date"),
    "salesQuoteDescription": Rule(
        "salesQuotes", "description", "sales quote line description", "sales", "lines", "Open", "lineText"
    ),
    "salesOrderPrice": Rule(
        "salesOrders", "price", "sales order price", "sales", "lines", "Open", "linePrice", manual=True
    ),
    "salesOrderDescription": Rule(
        "salesOrders", "description", "sales line description", "sales", "lines", "Open", "lineText"
    ),
    "customerAddress": Rule(
        "customers", "address", "customer address", "sales", "logistics", "", "text", manual=True
    ),
    "customerDays": Rule(
        "customers",
        "creditDays",
        "customer credit days",
        "finance",
        "purchasingTerms",
        "",
        "days",
        manual=True,
    ),
    "warehouseTitle": Rule("warehouses", "name", "warehouse name", "", "identity", "", "unique", manual=True),
    "binTitle": Rule("bins", "name", "bin name", "", "identity", "", "unique", manual=True),
    "binAddress": Rule("bins", "address", "bin address", "stores", "logistics", "", "text"),
    "branchTitle": Rule("branches", "name", "branch name", "", "identity", "", "unique", manual=True),
    "centreTitle": Rule("costCentres", "name", "cost centre name", "", "identity", "", "unique", manual=True),
    "centreAddress": Rule("costCentres", "address", "cost centre address", "", "logistics", "", "text"),
    "priceReference": Rule(
        "prices", "reference", "price agreement reference", "buyer", "references", "", "text", manual=True
    ),
    "draftOrderQuantity": Rule("orders", "qty", "order quantity", "buyer", "lines", "Draft", "lineQty"),
    "draftOrderPrice": Rule("orders", "price", "order price", "buyer", "lines", "Draft", "linePrice"),
    "salesQuoteQuantity": Rule("salesQuotes", "qty", "quote quantity", "sales", "lines", "Open", "lineQty"),
    "salesQuotePrice": Rule("salesQuotes", "price", "quote price", "sales", "lines", "Open", "linePrice"),
    "salesOrderQuantity": Rule(
        "salesOrders", "qty", "sales order quantity", "sales", "lines", "Open", "lineQty"
    ),
    "scheduleMemo": Rule("financeSchedules", "reviewMemo", "schedule memo", "finance", "notes", "Active"),
    "requestNote": Rule(
        "requisitions", "note", "request note", "requester buyer", "notes", "Pending", owner="createdBy"
    ),
    "supplierLeadTime": Rule("suppliers", "leadDays", "supplier lead days", "buyer", "planning", kind="days"),
    "supplierContact": Rule(
        "suppliers", "contact", "supplier contact", "buyer", "contactDetails", manual=True
    ),
    "supplierPhone": Rule(
        "suppliers", "phone", "supplier phone", "buyer", "contactDetails", kind="phone", manual=True
    ),
    "itemCategory": Rule("items", "category", "item category", "buyer", "catalogue"),
    "itemSpecification": Rule("items", "specification", "item specification", "buyer", "catalogue"),
    "itemLeadTime": Rule("items", "leadDays", "item lead days", "buyer", "planning", kind="days"),
    "itemReorder": Rule("items", "reorder", "reorder point", "buyer", "planning", kind="number"),
    "itemTarget": Rule("items", "target", "target stock", "buyer", "planning", kind="number"),
    "itemPack": Rule("items", "packSize", "pack size", "buyer", "planning", kind="quantity"),
    "itemMinimum": Rule("items", "minOrder", "minimum order", "buyer", "planning", kind="quantity"),
    "rfqDeadline": Rule("rfqs", "due", "rfq deadline", "buyer", "dates", "Open", "date"),
    "rfqNote": Rule("rfqs", "note", "rfq note", "buyer", "notes", "Open"),
    "draftReference": Rule("orders", "reference", "order reference", "buyer", "references", "Draft"),
    "draftNote": Rule("orders", "note", "order note", "buyer", "notes", "Draft"),
    "draftDestination": Rule("orders", "destination", "destination", "buyer", "logistics", "Draft"),
    "draftTerms": Rule("orders", "deliveryTerms", "delivery terms", "buyer", "logistics", "Draft"),
    "draftDispatch": Rule("orders", "dispatchThrough", "dispatch method", "buyer", "logistics", "Draft"),
    "inspectionNote": Rule(
        "receipts",
        "inspectionNote",
        "inspection note",
        "quality stores",
        "notes",
        "Inspection hold|Quality hold",
    ),
    "countCorrection": Rule(
        "stockCounts", "counted", "counted quantity", "stores", "stock", "Pending", "count", "createdBy", True
    ),
    "reservationNote": Rule("reservations", "note", "reservation note", "stores", "notes", "Active"),
    "productionNote": Rule("productionOrders", "note", "production note", "production", "notes", "Draft"),
    "productionSize": Rule(
        "productionOrders", "qty", "production quantity", "production", "stock", "Draft", "quantity"
    ),
    "quotationExpiry": Rule(
        "salesQuotes", "validUntil", "quotation expiry", "sales", "dates", "Open", "date"
    ),
    "quotationNote": Rule("salesQuotes", "note", "sales quote note", "sales", "notes", "Open"),
    "salesDue": Rule("salesOrders", "due", "sales order due date", "sales", "dates", "Open", "date"),
    "salesNote": Rule("salesOrders", "note", "sales order note", "sales", "notes", "Open"),
    "customerPhone": Rule("customers", "phone", "customer phone", "sales", "contactDetails", kind="phone"),
    "billNote": Rule("invoices", "note", "bill note", "finance", "notes", "Pending match|Exception"),
    "proposalSchedule": Rule(
        "paymentProposals",
        "scheduledFor",
        "payment schedule",
        "finance",
        "dates",
        "Pending review",
        "date",
        "proposedBy",
    ),
    "proposalNote": Rule(
        "paymentProposals",
        "note",
        "payment proposal note",
        "finance",
        "notes",
        "Pending review",
        owner="proposedBy",
    ),
    "bankMemo": Rule("bankStatements", "reviewMemo", "bank review memo", "finance", "notes", "Unreconciled"),
    "assetLocation": Rule("assets", "locationNote", "asset location", "finance", "notes", "Active"),
    "taxReviewNote": Rule("taxReturns", "reviewMemo", "tax review memo", "finance", "notes", "Draft"),
    "warehouseAddress": Rule("warehouses", "address", "warehouse address", "", "logistics", manual=True),
    "branchAddress": Rule("branches", "address", "branch address", "", "logistics", manual=True),
    "contractMemo": Rule("contracts", "reviewMemo", "contract memo", "", "notes"),
    "projectMemo": Rule("projects", "reviewMemo", "project memo", "finance", "notes"),
    "budgetMemo": Rule("financeBudgets", "reviewMemo", "budget memo", "finance", "notes"),
}
ARABIC = {
    "supplierAddress": "عنوان المورد",
    "supplierTerms": "شروط المورد",
    "supplierCreditDays": "أيام ائتمان المورد",
    "itemGrade": "درجة الصنف",
    "itemSku": "رمز الصنف",
    "itemTitle": "اسم الصنف",
    "requestDepartment": "قسم الطلب",
    "quoteLead": "مدة التوريد المعروضة",
    "quoteExpiry": "صلاحية عرض المورد",
    "quotePaymentDays": "مدة سداد العرض",
    "quoteNote": "ملاحظة عرض المورد",
    "draftContact": "جهة اتصال الطلب",
    "draftDeliveryAddress": "عنوان تسليم الطلب",
    "draftBillingAddress": "عنوان فوترة الطلب",
    "draftPaymentDays": "مهلة سداد الطلب",
    "draftPaymentTerms": "شروط سداد الطلب",
    "draftOrderDue": "تاريخ استحقاق الطلب",
    "draftOrderDescription": "وصف بند الطلب",
    "salesQuoteDue": "موعد عرض البيع",
    "salesQuoteDescription": "وصف بند عرض البيع",
    "salesOrderPrice": "سعر أمر البيع",
    "salesOrderDescription": "وصف بند البيع",
    "customerAddress": "عنوان العميل",
    "customerDays": "أيام ائتمان العميل",
    "warehouseTitle": "اسم المستودع",
    "binTitle": "اسم موقع التخزين",
    "binAddress": "عنوان موقع التخزين",
    "branchTitle": "اسم الفرع",
    "centreTitle": "اسم مركز التكلفة",
    "centreAddress": "عنوان مركز التكلفة",
    "priceReference": "مرجع اتفاقية السعر",
    "draftOrderQuantity": "كمية أمر الشراء",
    "draftOrderPrice": "سعر أمر الشراء",
    "salesQuoteQuantity": "كمية عرض البيع",
    "salesQuotePrice": "سعر عرض البيع",
    "salesOrderQuantity": "كمية أمر البيع",
    "scheduleMemo": "ملاحظة الجدول",
    "requestNote": "ملاحظة الطلب",
    "supplierLeadTime": "مدة توريد المورد",
    "supplierContact": "مسؤول التواصل مع المورد",
    "supplierPhone": "هاتف المورد",
    "itemCategory": "فئة الصنف",
    "itemSpecification": "مواصفات الصنف",
    "itemLeadTime": "مدة توريد الصنف",
    "itemReorder": "حد إعادة الطلب",
    "itemTarget": "المخزون المستهدف",
    "itemPack": "حجم العبوة",
    "itemMinimum": "الحد الأدنى للطلب",
    "rfqDeadline": "مهلة طلب التسعير",
    "rfqNote": "ملاحظة طلب التسعير",
    "draftReference": "مرجع أمر الشراء",
    "draftNote": "ملاحظة أمر الشراء",
    "draftDestination": "الوجهة",
    "draftTerms": "شروط التسليم",
    "draftDispatch": "طريقة الشحن",
    "inspectionNote": "ملاحظة الفحص",
    "countCorrection": "الكمية المعدودة",
    "reservationNote": "ملاحظة الحجز",
    "productionNote": "ملاحظة الإنتاج",
    "productionSize": "كمية الإنتاج",
    "quotationExpiry": "صلاحية عرض البيع",
    "quotationNote": "ملاحظة عرض البيع",
    "salesDue": "موعد أمر البيع",
    "salesNote": "ملاحظة أمر البيع",
    "customerPhone": "هاتف العميل",
    "billNote": "ملاحظة الفاتورة",
    "proposalSchedule": "موعد الدفع",
    "proposalNote": "ملاحظة مقترح الدفع",
    "bankMemo": "ملاحظة البنك",
    "assetLocation": "موقع الأصل",
    "taxReviewNote": "ملاحظة الضريبة",
    "warehouseAddress": "عنوان المستودع",
    "branchAddress": "عنوان الفرع",
    "contractMemo": "ملاحظة العقد",
    "projectMemo": "ملاحظة المشروع",
    "budgetMemo": "ملاحظة الميزانية",
}
FINANCE = {a for a, s in RULES.items() if s.roles == "finance"}


def catalog(user):
    from .domain import allowed
    from .auth import actor

    return [
        dict(
            asdict(rule),
            action=a,
            arabic=ARABIC[a],
            automatic=not rule.manual
            and a not in user.access.get("manualOnly", [])
            and (user.custom is None or user.access.get("automate", False)),
        )
        for a, rule in RULES.items()
        if allowed(actor(user), a)
    ]


def parse_edit(phrase):
    # All qualifiers must be recognized. Values are quoted when generated by the form.
    line = re.fullmatch(
        r'(?:set|change|update|عدّل|غيّر) (.+?) (?:on |for |لـ)?([a-z]+-[0-9]{6,12}) (?:item |الصنف )?(ITM-[0-9]{6,12}) (?:to|إلى) ("[^"]+"|[0-9.]+) (?:because|بسبب) "([^"]{2,180})"',
        phrase,
        re.I,
    )
    if line:
        label, ref, item, value, why = line.groups()
        for action, spec in RULES.items():
            if spec.kind.startswith("line") and label.casefold() in (spec.label, ARABIC[action]):
                return (
                    "amend",
                    action,
                    ref.upper(),
                    dict(item=item.upper(), value=value.strip('"'), reason=why),
                )
    match = re.fullmatch(
        r'(?:set|change|update|عدّل|غيّر) (.+?) (?:on |for |of |لـ)?([a-z][a-z0-9-]*-[a-z0-9-]+) (?:to|إلى) ("[^"]+"|[0-9.-]+) (?:because|reason|بسبب) "([^"]{2,180})"',
        phrase,
        re.I,
    )
    if not match:
        return None
    label, ref, value, why = match.groups()
    for action, spec in RULES.items():
        if not spec.kind.startswith("line") and label.casefold() in (spec.label, ARABIC[action]):
            return ("amend", action, ref.upper(), dict(value=value.strip('"'), reason=why))
    return None


def update(state, action, data, actor):
    from .domain import get, require, quantity, dec, text, today, valid_date, voucher_date
    from copy import deepcopy
    from decimal import ROUND_CEILING

    spec = RULES[action]
    is_line = spec.kind.startswith("line")
    keys = {"id", "reason", "value"} | ({"item"} if is_line else set())
    require(set(data) == keys, "Only the selected field can be changed.")
    row = get(state, spec.group, data["id"])
    require(not spec.status or row.get("status") in spec.status.split("|"), "Document is no longer editable.")
    require(not spec.owner or row.get(spec.owner) == actor["id"], "Only the author may make this change.")
    require(row.get("active", True), "This record is inactive.")
    if spec.status and row.get("date") and spec.group not in {"assets", "taxReturns", "reservations"}:
        voucher_date(state, row["date"])
    why = text(data["reason"], "Change reason", True)
    require(2 <= len(why) <= 180, "Enter a reason of 2–180 characters.")
    value = text(data["value"], "New value", True)
    require(
        len(value) <= 240 and not any(ord(c) < 32 for c in value), "Use one line of up to 240 characters."
    )
    target = row
    if is_line:
        from .domain import totals

        require(not row.get("quote") and not row.get("closedQty"), "Review the original quotation first.")
        if spec.group == "orders":
            require(
                row.get("source") == "Manual", "Change the original approved request or quotation instead."
            )
        require(
            not any(r.get("source") == row["id"] and r["status"] == "Active" for r in state["reservations"]),
            "Release reservations first.",
        )
        matches = [i for i in row["lines"] if i["item"] == data["item"]]
        require(len(matches) == 1, "Select an item that occurs exactly once.")
        target = matches[0]
        require(
            target and not target.get("entryUnit") and not target.get("closedQty"),
            "Select an open base-unit line.",
        )
        if spec.kind == "linePrice":
            from .currency_precision import decimal_amount

            require(re.fullmatch(r"[0-9]{1,10}(?:\.[0-9]{1,3})?", value), "Check the unit price.")
            try:
                value = float(decimal_amount(value, row["currency"], positive=True))
            except ValueError as error:
                from .domain import RuleError

                raise RuleError(str(error)) from None
        elif spec.kind == "lineQty":
            require(re.fullmatch(r"[0-9]{1,10}(?:\.[0-9]{1,6})?", value), "Check the line quantity.")
            value = quantity(value)
    if spec.kind == "unique":
        require(
            not any(
                other["id"] != row["id"] and str(other.get(spec.field, "")).casefold() == value.casefold()
                for other in state[spec.group]
            ),
            "This name or code is already in use.",
        )
    if spec.group == "quotes":
        require(
            not any(o.get("quote") == row["id"] or o.get("source") == row["id"] for o in state["orders"]),
            "Quotation already used.",
        )
    if action in {"draftPaymentTerms", "draftPaymentDays"}:
        require(row.get("source") == "Manual", "Use the original approved payment terms.")
    old = target.get(spec.field, "")
    if spec.kind == "date":
        value = valid_date(value)
        require(value >= max(row.get("date", ""), today()), "Choose today or a later business date.")
    if spec.kind == "phone":
        require(
            re.fullmatch(r"[+0-9() -]{6,32}", value) and len(re.findall(r"\d", value)) >= 6,
            "Check the phone number.",
        )
    if spec.kind in ("days", "quantity", "number", "count"):
        require(
            re.fullmatch(r"[0-9]{1,10}(?:\.[0-9]{1,6})?", value),
            "Enter a nonnegative number with up to six decimal places.",
        )
        value = quantity(value) if dec(value) or spec.kind == "quantity" else 0
        if spec.kind == "days":
            require(value <= 3650 and int(value) == value, "Use whole days from 0 to 3650.")
            value = int(value)
    require(value != old, "Value unchanged.")
    if action == "itemReorder":
        require(value < row["target"], "Reorder point must be below target.")
    if action == "itemTarget":
        require(value > row["reorder"], "Target must exceed reorder point.")
    if spec.group == "orders":
        require(
            not any(r["po"] == row["id"] for r in state["receipts"] + state["invoices"]),
            "Downstream activity exists.",
        )
        row["history"].append(
            dict(deepcopy({k: v for k, v in row.items() if k not in {"history", "changeLog"}}), reason=why)
        )
        row["revision"] += 1
    if spec.group == "rfqs":
        require(
            not any(r.get("source") == row["id"] for r in state["communications"])
            and not any(r.get("rfq") == row["id"] for r in state["quotes"]),
            "An invitation or quotation already exists. Reissue the RFQ.",
        )
    if spec.group == "salesOrders":
        require(
            not any(r.get("order") == row["id"] for r in state["deliveries"] + state["salesInvoices"]),
            "Downstream activity exists.",
        )
    if action == "productionSize":
        require(
            not row.get("consumption")
            and not any(r["source"] == row["id"] and r["status"] == "Active" for r in state["reservations"]),
            "Check consumption and reservations first.",
        )
        bom = get(state, "boms", row["bom"])
        require(bom["status"] == "Active", "BOM unavailable.")
        row["lines"] = deepcopy(bom["lines"])
        factor = dec(value) / dec(bom["outputQty"])
        for line in row["lines"]:
            line["qty"] = quantity(
                (dec(line["qty"]) * factor).quantize(dec(".000001"), rounding=ROUND_CEILING)
            )
    if action == "countCorrection":
        position = get(state, "stockPositions", row["position"])
        require(position["version"] == row["positionVersion"], "Stock changed. Count again.")
        require(not position.get("serial") or value in (0, 1), "Serial stock must be zero or one.")
    target[spec.field] = value
    summary = {}
    if is_line:
        total = totals(row)["total"]
        if spec.group == "salesOrders":
            from .sales import enforce_credit

            enforce_credit(state, get(state, "customers", row["customer"]), total)
        summary = dict(total=total, currency=row["currency"], item=target["item"])
    change = dict(
        **summary,
        action=action,
        field=spec.field,
        by=actor["id"],
        date=today(),
        reason=why,
        before=old,
        after=value,
    )
    row.setdefault("changeLog", []).append(change)
    return {"id": row["id"], **change}
