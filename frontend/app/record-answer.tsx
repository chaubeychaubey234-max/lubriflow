import type { Row } from "./forms";

// Answer only from the current server projection, never from an unfiltered request or cache.
export default function RecordAnswer({
  query,
  records,
  ar,
}: {
  query: string;
  records: Row;
  ar: boolean;
}) {
  const match = query
    .trim()
    .match(/^(?:count|how many|show|summarize|اعرض|كم عدد|لخص)\s+(.+?)[?؟]?$/i);
  if (!match) return null;
  const aliases: Record<string, string[]> = {
    orders: ["purchase orders", "pos", "أوامر الشراء"],
    requisitions: ["purchase requests", "طلبات الشراء"],
    invoices: ["supplier invoices", "bills", "فواتير الموردين"],
    journal: ["journal entries", "قيود اليومية"],
    salesOrders: ["أوامر البيع"],
    stockPositions: ["inventory", "المخزون"],
    payments: ["المدفوعات"],
    suppliers: ["الموردين"],
    items: ["الأصناف"],
    salesInvoices: ["فواتير البيع"],
  };
  const q = match[1].toLowerCase().replace(/\s+/g, " ");
  for (const [k, rows] of Object.entries(records)) {
    if (!Array.isArray(rows)) continue;
    const label = k.replace(/([A-Z])/g, " $1").toLowerCase();
    for (const name of [label, ...(aliases[k] || [])]) {
      if (q !== name && !q.endsWith(" " + name)) continue;
      const status = q.slice(0, -name.length).trim();
      const result = status
        ? rows.filter(
            (r) =>
              r &&
              typeof r.status === "string" &&
              r.status.toLowerCase() === status,
          )
        : rows;
      if (status && !result.length) continue;
      const counts = new Map<string, number>();
      for (const row of result)
        if (typeof row?.status === "string")
          counts.set(row.status, 1 + (counts.get(row.status) || 0));
      return (
        <section className="lf-review" aria-live="polite">
          <strong>
            {ar ? "السجلات المتاحة" : "Visible records"} · {name} ·{" "}
            {result.length}
          </strong>
          <p>{Array.from(counts, ([s, n]) => s + " " + n).join(" · ")}</p>
          <p>
            {result
              .slice(0, 8)
              .map((r) => r?.id)
              .filter(Boolean)
              .join(" · ")}
          </p>
        </section>
      );
    }
  }
  return null;
}
