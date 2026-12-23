import { forms, labels, pages, localDate, type Row } from "./forms";
import { arabicLabel } from "./arabic";
import { visiblePage } from "./navigation.mjs";
import { financeOptions } from "./accounting-workbench";
export type Launch = { task?: string; query?: string };
export const tasks = [
  [
    "routine",
    "Review today's work",
    "مراجعة أعمال اليوم",
    "admin buyer requester finance",
    "daily briefing process everything catch up morning tasks routine today",
  ],
  [
    "replenish",
    "Prepare shortage requests",
    "إعداد طلبات النقص",
    "admin buyer requester",
    "reorder items replenish low stock restock below minimum procurement request",
  ],
  [
    "forecast",
    "Forecast purchase needs",
    "توقع احتياجات الشراء",
    "admin buyer",
    "predict demand forecast planning purchasing recommendations",
  ],
  [
    "rfqDraft",
    "Build RFQs from approved requests",
    "إعداد طلبات عروض الأسعار",
    "admin buyer",
    "create rfqs request supplier quotes ask for quotations sourcing",
  ],
  [
    "rfqSend",
    "Queue open RFQs",
    "إرسال طلبات العروض إلى قائمة الانتظار",
    "admin buyer",
    "send email whatsapp rfq to vendors dispatch quotations",
  ],
  [
    "compare",
    "Compare quotations and draft an order",
    "مقارنة عروض الأسعار وإعداد أمر شراء",
    "admin buyer",
    "compare vendor prices best offer award quote cheapest",
  ],
  [
    "purchase",
    "Draft orders from approved requests",
    "إعداد أوامر من الطلبات المعتمدة",
    "admin buyer",
    "convert purchase requisitions into pos generate orders approved requests",
  ],
  [
    "submit",
    "Submit draft orders for approval",
    "تقديم المسودات للاعتماد",
    "admin buyer",
    "route pos submit draft purchase orders for approval",
  ],
  [
    "poSend",
    "Queue approved purchase orders",
    "إضافة أوامر الشراء المعتمدة إلى قائمة الإرسال",
    "admin buyer",
    "send approved pos email whatsapp suppliers dispatch purchase orders",
  ],
  [
    "followups",
    "Prepare supplier reminders",
    "إعداد تذكيرات الموردين",
    "admin buyer",
    "chase late deliveries follow up overdue orders vendor reminders",
  ],
  [
    "cashReview",
    "Cash outlook and payment planning",
    "توقعات النقد وتخطيط الدفع",
    "admin finance",
    "show cash forecast supplier statement customer receivables due invoices",
  ],
  [
    "invoiceChecks",
    "Explain invoice differences",
    "شرح فروقات الفواتير",
    "admin finance",
    "diagnose bills mismatches price quantity variance exceptions",
  ],
  [
    "ocr",
    "Review extracted invoices",
    "مراجعة الفواتير المستخرجة",
    "admin finance",
    "ocr capture invoice scans review uploaded pdf documents",
  ],
  [
    "match",
    "Match supplier invoices",
    "مطابقة فواتير الموردين",
    "admin finance",
    "three way match bills receipts invoices",
  ],
  [
    "payments",
    "Draft a payment proposal for due invoices",
    "إعداد مقترح سداد للفواتير المستحقة",
    "admin finance",
    "schedule payments pay due bills payable proposal",
  ],
  [
    "bank",
    "Reconcile exact bank matches",
    "تسوية الحركات المصرفية المتطابقة",
    "admin finance",
    "match bank statement reconcile transactions cash",
  ],
] as const;
export const contexts: Record<string, string[]> = {
  overview: ["routine", "replenish", "match", "followups"],
  orders: ["submit", "poSend", "followups", "purchase"],
  requisitions: ["rfqDraft", "purchase", "replenish"],
  rfqs: ["rfqSend", "followups", "compare"],
  quotes: ["compare", "rfqDraft"],
  communications: ["rfqSend", "poSend", "followups"],
  suppliers: ["followups", "compare"],
  items: ["replenish", "forecast"],
  stockPositions: ["replenish", "forecast"],
  receipts: ["match", "followups"],
  invoices: ["match", "ocr", "payments"],
  books: ["cashReview", "invoiceChecks", "payments", "bank", "match"],
  documents: ["ocr", "match"],
  bankStatements: ["bank"],
  payments: ["payments", "bank"],
  procurementInsights: ["compare", "forecast"],
  automation: ["routine", "forecast", "submit"],
  prices: ["compare"],
  reservations: ["forecast"],
  stockCounts: ["replenish"],
};
export type Choice = {
  kind: "task" | "form" | "page" | "answer" | "record";
  key: string;
  label: string;
  hint: string;
  page?: string;
  row?: Row;
};
export function choices(
  role: string,
  state: Row,
  ar: boolean,
  can: (s: string) => boolean,
  title: (p: string, f: string) => string,
): Choice[] {
  const out: Choice[] = [];
  for (const [key, en, arabic, roles, hint] of tasks)
    if (roles.split(" ").includes(role))
      out.push({
        kind: "task",
        key,
        label: ar ? arabic : en,
        hint: hint + " " + en + " " + arabic,
      });
  for (const [key, p] of Object.entries(pages))
    if (visiblePage(key, role, state.settings.modules)) {
      out.push({
        kind: "page",
        key,
        label: title(key, p.title),
        hint: "open view show " + p.title + " " + p.sub,
      });
    }
  const aliases: Record<string, string> = {
    order: "create po buy order purchase from vendor",
    invoice: "enter vendor bill",
    requisition: "request materials i need",
    receipt: "record delivery grn",
    supplier: "add vendor",
    item: "new product sku",
    salesQuote: "quote customer",
    pay: "record external payment",
  };
  if (["admin", "finance"].includes(role))
    for (const f of financeOptions) {
      if (
        role !== "admin" &&
        ["dubaiAccountingDefaults", "enablePerpetual", "bankCurrency"].includes(
          f.key,
        )
      )
        continue;
      out.push({
        kind: "form",
        key: "finance/" + f.key,
        label: f.label,
        hint:
          "accounting finance " +
          f.label +
          " " +
          f.key.replace(/[A-Z]/g, (m) => " " + m.toLowerCase()),
      });
    }
  const safe =
    "supplier item requisition quote order receipt invoice createRFQ priceAgreement master journal account bankStatement bankStatementImport salesQuote salesOrder salesInvoice customerPayment stockIssue stockTransfer relocateStock asset depreciate taxWorkpaper bom productionOrder salesReturn deliverSale customerCredit reserveStock stockCount landedCost itemTracking return credit pay exchangeRate".split(
      " ",
    );
  for (const key of safe)
    if (
      can(key) &&
      forms[key] &&
      labels[key] &&
      !(
        state.settings.modules?.sales === false && /^(sales|customer)/.test(key)
      ) &&
      !(
        state.settings.modules?.manufacturing === false &&
        ["bom", "productionOrder"].includes(key)
      )
    ) {
      out.push({
        kind: "form",
        key,
        label:
          (ar ? "إنشاء " : "New ") +
          (ar ? arabicLabel(labels[key]) : labels[key]),
        hint:
          "create add new prepare " + labels[key] + " " + (aliases[key] || ""),
      });
    }
  for (const [key, en, arabic, hint] of [
    [
      "late",
      "Overdue deliveries",
      "التوريدات المتأخرة",
      "which purchase orders are late overdue deliveries delayed",
    ],
    [
      "approval",
      "Awaiting approval",
      "بانتظار الاعتماد",
      "what needs approval pending approve pos",
    ],
    [
      "low",
      "Low stock",
      "نقص المخزون",
      "which items running low inventory stock",
    ],
    [
      "exceptions",
      "Invoice exceptions",
      "استثناءات الفواتير",
      "why mismatched bills held invoices errors blocked",
    ],
    [
      "expiry",
      "Expiring stock",
      "مخزون قريب الانتهاء",
      "lots expiring soon thirty days expiry",
    ],
    [
      "offers",
      "Expiring offers",
      "عروض قاربت الانتهاء",
      "supplier offers expire next seven days quotes",
    ],
    [
      "inspection",
      "Inspection holds",
      "معلق للفحص",
      "quality inspection held goods pending qc",
    ],
    [
      "overdue",
      "Overdue customer invoices",
      "فواتير العملاء المتأخرة",
      "overdue receivables customers who owes us ar ageing",
    ],
  ]) {
    if (key === "overdue" && !["finance", "admin"].includes(role)) continue;
    out.push({
      kind: "answer",
      key,
      label: ar ? arabic : en,
      hint: hint + " " + arabic,
    });
  }
  return out;
}
export function exceptions(state: Row) {
  const today = localDate();
  const later = (n: number) =>
    new Date(Date.parse(today) + n * 86400000).toISOString().slice(0, 10);
  return {
    late: [
      "orders",
      state.orders.filter(
        (r: Row) =>
          ["Issued", "Acknowledged", "Part received"].includes(r.status) &&
          r.due < today,
      ),
    ],
    approval: [
      "orders",
      state.orders.filter((r: Row) => r.status === "Pending approval"),
    ],
    low: ["items", state.items.filter((r: Row) => r.stock < r.reorder)],
    exceptions: [
      "invoices",
      state.invoices.filter((r: Row) => r.status === "Exception"),
    ],
    expiry: [
      "stockPositions",
      state.stockPositions.filter(
        (r: Row) => r.qty > 0 && r.expiry && r.expiry <= later(30),
      ),
    ],
    offers: [
      "quotes",
      state.quotes.filter(
        (r: Row) =>
          r.status === "Received" && r.valid >= today && r.valid <= later(7),
      ),
    ],
    inspection: [
      "receipts",
      state.receipts.filter((r: Row) =>
        ["Inspection hold", "Quality hold"].includes(r.status),
      ),
    ],
  } as Record<string, [string, Row[]]>;
}
// Local nearest-neighbour intent ranking. Only the selected catalog action can run.
const tokens = (s: string) =>
  s
    .toLowerCase()
    .match(/[\p{L}\p{N}]+/gu)
    ?.filter(
      (w) =>
        ![
          "my",
          "a",
          "the",
          "and",
          "for",
          "me",
          "please",
          "to",
          "all",
          "of",
        ].includes(w),
    ) || [];
function features(s: string) {
  const set = new Set<string>();
  for (const word of tokens(s)) {
    set.add(word);
    for (let n = 0; n <= word.length - 3; n++)
      set.add("#" + word.slice(n, n + 3));
  }
  return set;
}
export function rank(options: Choice[], query: string, context: string) {
  if (!query.trim())
    return [...options].sort((a, b) => {
      const priority = (c: Choice) =>
        c.kind === "task" && contexts[context]?.includes(c.key)
          ? 0
          : c.kind === "task"
            ? 1
            : c.kind === "answer"
              ? 2
              : 3;
      return priority(a) - priority(b);
    });
  const q = features(query);
  const docs = options.map((c) => features(c.label + " " + c.hint)),
    frequency = new Map<string, number>();
  for (const doc of docs)
    for (const token of doc)
      frequency.set(token, (frequency.get(token) || 0) + 1);
  const weight = (t: string) =>
    Math.log(1 + docs.length / (frequency.get(t) || 1)) *
    (t.startsWith("#") ? 0.25 : 1);
  return options
    .map((c, i) => {
      const doc = docs[i];
      let common = 0,
        norm = 0;
      for (const t of doc) {
        const v = weight(t) ** 2;
        norm += v;
        if (q.has(t)) common += v;
      }
      const exact = c.label.toLowerCase().includes(query.trim().toLowerCase());
      return { c, score: common / Math.sqrt(norm || 1) + (exact ? 8 : 0) };
    })
    .filter((r) => r.score > 0.05)
    .sort((a, b) => b.score - a.score)
    .map((r) => r.c);
}
export function prefill(action: string, query: string, s: Row) {
  const values: Row = {};
  const q = " " + query.toLowerCase().replace(/[,;:?!؟]/g, " ") + " ";
  const find = (rows: Row[]) => {
    const matches = rows.filter((r) =>
      [r.id, r.sku, r.name, r.number].some(
        (v) => v && q.includes(" " + String(v).toLowerCase() + " "),
      ),
    );
    return matches.length === 1 ? matches[0] : undefined;
  };
  const item = find(s.items),
    supplier = find(s.suppliers),
    customer = find(s.customers),
    po = find(s.orders);
  if (action.startsWith("finance/")) {
    const keys =
      financeOptions.find((f) => "finance/" + f.key === action)?.fields || [];
    if (keys.includes("party") && Boolean(customer) !== Boolean(supplier)) {
      values.side = customer ? "customer" : "supplier";
      values.party = (customer || supplier)?.id;
    }
    const amount = q.match(
      /(?:aed|amount|مبلغ)\s+(\d+(?:\.\d{1,2})?)(?:\s|$)/,
    )?.[1];
    if (amount && keys.includes("amount") && s.settings.currency === "AED")
      values.amount = amount;
    const ref = q.match(/(?:reference|ref|مرجع)\s+([\w-]+)/i)?.[1];
    if (ref && keys.includes("reference"))
      values.reference = query.slice(
        q.indexOf(ref) - 1,
        q.indexOf(ref) - 1 + ref.length,
      );
    return values;
  }
  const fields = new Set(forms[action]?.map((f) => f.key));
  if (fields.has("customer") && customer) values.customer = customer.id;
  if (fields.has("supplier") && (supplier || item?.supplier))
    values.supplier = supplier?.id || item?.supplier;
  if (fields.has("warehouse"))
    values.warehouse = find(s.warehouses)?.id || "WH-MAIN";
  if (fields.has("po") && po) {
    values.po = po.id;
    if (action === "invoice")
      Object.assign(values, {
        lines: po.lines,
        tax: po.tax,
        freight: po.freight,
        currency: po.currency,
      });
  } else if (
    fields.has("lines") &&
    item &&
    [
      "order",
      "requisition",
      "quote",
      "createRFQ",
      "salesQuote",
      "salesOrder",
    ].includes(action)
  ) {
    const qty =
      q.match(
        /(?:qty|quantity|buy|order|طلب|كمية)\s+(\d+(?:\.\d+)?)(?:\s|$)/,
      )?.[1] || q.match(/\s(\d+(?:\.\d+)?)\s+(?:pcs|units|pieces|of)\b/)?.[1];
    const price = q.match(
      /(?:@|at|price|بسعر)\s*(?:aed\s*)?(\d+(?:\.\d+)?)(?:\s|$)/,
    )?.[1];
    values.lines = [
      {
        item: item.id,
        qty: qty ? Number(qty) : "",
        price: price ? Number(price) : action === "createRFQ" ? 0 : item.price,
        discount: 0,
        taxRate: item.taxRate,
      },
    ];
  }
  if (fields.has("item") && item) values.item = item.id;
  const due = q.match(/\b\d{4}-\d{2}-\d{2}\b/)?.[0];
  if (fields.has("due") && due) values.due = due;
  const email = query.match(/[^\s@]+@[^\s@]+\.[^\s@]+/)?.[0];
  if (fields.has("email") && email) values.email = email;
  if (fields.has("name"))
    values.name = query.match(/["“]([^"”]+)["”]/)?.[1] || "";
  return values;
}

// Interpret explicit requests locally. Ambiguous input opens ranked choices.
export function interpret(input: string, options: Choice[]) {
  const q = input
    .toLowerCase()
    .trim()
    .replace(/[?.!؟]+$/, "");
  if (
    !q ||
    /\b(not|never|except|exclude|without|cancel|delete|override)\b|لا |إلغاء/.test(
      q,
    )
  )
    return;
  const routes: [RegExp, string, string][] = [
    [
      /^(?:submit|route) (?:my )?draft orders(?: for approval)?$/,
      "task",
      "submit",
    ],
    [
      /^(?:draft|create|generate) (?:purchase )?orders from approved (?:requests|requisitions)$/,
      "task",
      "purchase",
    ],
    [
      /^(?:draft|create|build) rfqs(?: from approved requests)?$/,
      "task",
      "rfqDraft",
    ],
    [/^(?:show |prepare )?(?:purchase |demand )?forecast$/, "task", "forecast"],
    [
      /^(?:show |review )?(?:expired|expiring) (?:stock|lots)$/,
      "answer",
      "expiry",
    ],
    [
      /^(\s*buy\s+\d|order\s+\d|(?:create|new|draft|prepare) (?:a |an )?(po\b|purchase order\b)|اشتر|شراء \d)/,
      "form",
      "order",
    ],
    [/^(?:create|new|add) (?:a |an )?(supplier|vendor)\b/, "form", "supplier"],
    [/^(?:create|new|add) (?:a |an )?(item|sku|product)\b/, "form", "item"],
    [
      /^(?:request|requisition) \d|^(?:create|new) (?:a )?(purchase )?requisition/,
      "form",
      "requisition",
    ],
    [/^(?:new|create) (?:a )?sales order/, "form", "salesOrder"],
    [
      /^(?:record|new|create) (?:a )?service invoice/,
      "form",
      "finance/accountingInvoice",
    ],
    [
      /(?:late|overdue|delayed) (?:purchase )?(?:orders|deliveries)|orders are late|التوريدات المتأخرة/,
      "answer",
      "late",
    ],
    [
      /awaiting approval|pending approval|needs? approval|بانتظار الاعتماد/,
      "answer",
      "approval",
    ],
    [
      /^(?:show |review )?(?:cash forecast|cash outlook|payment planning)$|^(?:اعرض )?توقعات النقد$/,
      "task",
      "cashReview",
    ],
    [
      /^(?:explain invoice differences|diagnose invoices|check invoice exceptions|شرح فروقات الفواتير)$/,
      "task",
      "invoiceChecks",
    ],
    [
      /invoice exceptions|why.*invoice|استثناءات الفواتير/,
      "answer",
      "exceptions",
    ],
    [/low stock|below reorder|نقص المخزون/, "answer", "low"],
    [/expiring stock|expiry dates|قريب الانتهاء/, "answer", "expiry"],
    [
      /^(?:please )?match (?:my |all |supplier )*(?:invoices|bills)$|^مطابقة فواتير الموردين$/,
      "task",
      "match",
    ],
    [
      /^reconcile (?:my |the )?(?:bank|bank statements?|transactions)$|^تسوية الحركات المصرفية$/,
      "task",
      "bank",
    ],
    [/^compare (quotes|quotations|supplier prices|offers)$/, "task", "compare"],
    [/^(?:review|show) (?:my )?(daily work|today.s work)$/, "task", "routine"],
    [/^(?:reorder|replenish|restock)(?: items| stock)?$/, "task", "replenish"],
    [/^(?:prepare|draft|schedule) (?:due )?payments$/, "task", "payments"],
    [/^(?:send|prepare) (?:supplier )?reminders$/, "task", "followups"],
  ];
  for (const [pattern, kind, key] of routes)
    if (pattern.test(q))
      return options.find((c) => c.kind === kind && c.key === key);
  return options.find((c) => c.label.toLowerCase() === q);
}
