import type { Row } from "./forms";

const reasons: Record<string, [string, string, string]> = {
  "PO must be issued and active": [
    "أمر الشراء غير نشط",
    "Review the order status with purchasing.",
    "راجع حالة الأمر مع المشتريات.",
  ],
  "Declared invoice total differs from line calculation": [
    "الإجمالي لا يتطابق",
    "Verify discounts, freight and the supplier total.",
    "تحقق من الخصم والشحن والإجمالي.",
  ],
  "Item is not on the PO": [
    "الصنف غير موجود في الأمر",
    "Request the correct order reference.",
    "اطلب مرجع الأمر الصحيح.",
  ],
  "Price differs from PO": [
    "فرق سعر",
    "Check the agreed net price or request a corrected bill.",
    "تحقق من السعر أو اطلب التصحيح.",
  ],
  "Tax differs from PO": [
    "فرق ضريبة",
    "Review the line tax treatment with finance.",
    "راجع ضريبة البند مع المالية.",
  ],
  "Accepted receipt quantity is insufficient": [
    "الكمية المقبولة غير كافية",
    "Verify inspection, returns and earlier bills with stores.",
    "تحقق من الفحص والمرتجعات والفواتير السابقة.",
  ],
  "Cumulative freight exceeds approved PO freight": [
    "تجاوز الشحن المعتمد",
    "Check for duplicate shipping charges.",
    "تحقق من تكرار رسوم الشحن.",
  ],
};
export function InvoiceEvidence({
  r,
  ar,
  open,
}: {
  r: Row;
  ar: boolean;
  open: (collection: string, id: string) => void;
}) {
  const t = (a: string, b: string) => (ar ? b : a);
  return (
    <details className="lf-review">
      <summary>
        {r.number || r.invoice} · {r.po} · {r.currency} {r.declared} ·{" "}
        {r.errors.length
          ? t("Review required", "تحتاج مراجعة")
          : t("Checks passed", "اجتاز الفحص")}
      </summary>
      {r.errors.map((reason: string) => {
        const note = reasons[reason];
        return (
          <p key={reason}>
            <b>{ar && note ? note[0] : reason}</b> {note && t(note[1], note[2])}
          </p>
        );
      })}
      <p>
        {t("Declared / calculated / tolerance", "المعلن / المحسوب / السماح")} ·{" "}
        {r.declared} / {r.calculated} / {r.tolerance} {r.currency}
      </p>
      <p>
        {t("Cumulative / approved freight", "الشحن التراكمي / المعتمد")} ·{" "}
        {r.freight} / {r.approvedFreight} {r.currency}
      </p>
      {(r.lines || []).map((l: Row) => (
        <div key={l.item}>
          <strong>
            {l.item} · {t("Ordered", "المطلوب")} {l.ordered}
          </strong>
          <p>
            {t(
              "Net accepted − posted + credited = available",
              "المقبول الصافي − المفوتر + الدائن = المتاح",
            )}{" "}
            <bdi dir="ltr">
              {l.accepted} − {l.prior} + {l.credited} = {l.available}
            </bdi>
          </p>
          <p>
            {t("Billed now / shortage", "المفوتر الآن / النقص")} {l.requested} /{" "}
            {l.shortage}
          </p>
          <p>
            {t(
              "Net unit price · order / bill",
              "سعر الوحدة الصافي · الأمر / الفاتورة",
            )}{" "}
            {l.poPrice} / {l.billPrice} {r.currency} ·{" "}
            {t("Difference / tolerance", "الفرق / السماح")} {l.priceDifference}{" "}
            / {l.allowedDifference}
          </p>
          <p>
            {t("Tax · order / bill", "الضريبة · الأمر / الفاتورة")} {l.poTax}% /{" "}
            {l.billTax}%
          </p>
        </div>
      ))}
      <button onClick={() => open("invoices", r.invoice)}>{r.invoice}</button>
      <button onClick={() => open("orders", r.po)}>{r.po}</button>
      {r.receipts.map((x: Row) => (
        <button key={x.id} onClick={() => open("receipts", x.id)}>
          {x.id} · {x.status}
        </button>
      ))}
      {r.returns.map((id: string) => (
        <button key={id} onClick={() => open("returns", id)}>
          {id}
        </button>
      ))}
    </details>
  );
}
