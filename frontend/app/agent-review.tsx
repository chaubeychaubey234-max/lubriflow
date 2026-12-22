import { useState, useMemo } from "react";
import type { Row } from "./forms";
import type { useOrderHistory } from "./use-order-history";
type Common = {
  state: Row;
  ar: boolean;
  busy: boolean;
  api: (path: string, body?: unknown) => Promise<Row>;
};
const labels = (ar: boolean) => (en: string, arabic: string) =>
  ar ? arabic : en;

export function JobControls({
  history,
  ar,
}: {
  history: ReturnType<typeof useOrderHistory>;
  ar: boolean;
}) {
  const t = labels(ar),
    { data, page, setPage, filters, filter, reloadJobs } = history;
  const counts = data?.counts || {};
  return (
    <details className="lf-review">
      <summary>
        {t("Job centre", "مركز المهام")} · {data?.active.length ?? "…"}{" "}
        {t("active", "نشطة")}
      </summary>
      <p>
        {t("Your work in this company", "مهامك في هذه الشركة")} ·{" "}
        {t("Last refresh", "آخر تحديث")}{" "}
        {data ? new Date(data.checked).toLocaleTimeString() : "—"}
      </p>
      <button onClick={reloadJobs}>{t("Refresh", "تحديث")}</button>
      <p>
        {Object.entries(counts)
          .map(([k, v]) => k + " " + v)
          .join(" · ")}
      </p>
      <strong>
        {t(
          "Filter history. Active jobs stay visible.",
          "تصفية السجل مع إبقاء المهام النشطة ظاهرة",
        )}
      </strong>
      <div className="lf-filter-grid">
        {(
          [
            ["search", "Document or job ID", "رقم المستند أو المهمة"],
            ["goal", "Goal", "الهدف"],
            ["start", "From (UTC)", "من"],
            ["end", "Through (UTC)", "إلى"],
          ] as const
        ).map(([k, en, arabic]) => (
          <label key={k}>
            {t(en, arabic)}
            <input
              type={["start", "end"].includes(k) ? "date" : "search"}
              maxLength={100}
              value={filters[k] || ""}
              onChange={(e) => filter(k, e.target.value)}
            />
          </label>
        ))}
        <label>
          {t("Status", "الحالة")}
          <select
            value={filters.status || ""}
            onChange={(e) => filter("status", e.target.value)}
          >
            <option value="">{t("All", "الكل")}</option>
            {Object.keys(counts)
              .filter((k) => !["Queued", "Waiting for approval"].includes(k))
              .map((k) => (
                <option key={k}>{k}</option>
              ))}
          </select>
        </label>
      </div>
      <button disabled={!page} onClick={() => setPage(page - 1)}>
        {t("Previous", "السابق")}
      </button>{" "}
      {page + 1}{" "}
      <button disabled={!data?.hasNext} onClick={() => setPage(page + 1)}>
        {t("Next", "التالي")}
      </button>
    </details>
  );
}

export function StockPicker({
  state,
  ar,
  busy,
  api,
  preview,
}: { preview: (ids: string[]) => void } & Common) {
  const t = labels(ar);
  const [report, setReport] = useState<Row | null>(null),
    [error, setError] = useState("");
  const [selected, select] = useState<string[]>([]),
    [search, find] = useState(""),
    [page, move] = useState(0);
  const [empty, onlyEmpty] = useState(false);
  const [loading, setLoading] = useState(false);
  async function load() {
    setLoading(true);
    setError("");
    move(0);
    select([]);
    setReport(null);
    try {
      setReport(await api("/assist/stock"));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }
  const rows = useMemo(() => {
    const items = new Map<string, Row>(state.items.map((i: Row) => [i.id, i]));
    const vendors = new Map(state.suppliers.map((v: Row) => [v.id, v.name]));
    return (report?.rows || []).flatMap((r: Row) => {
      const i = items.get(r.id);
      if (!i || r.reason !== "eligible" || (empty && i.stock > 0)) return [];
      const label = [
        i.id,
        i.sku,
        i.name,
        i.category,
        i.supplier,
        vendors.get(i.supplier),
      ]
        .filter(Boolean)
        .join(" · ");
      return label.toLowerCase().includes(search.trim().toLowerCase())
        ? [{ ...r, label, item: i }]
        : [];
    }) as Row[];
  }, [state, report, search, empty]);
  const ids = new Set(selected);
  const batch = rows.filter((r) => ids.has(r.id)).slice(0, 25);
  return (
    <details className="lf-review">
      <summary>{t("Plan low stock by item", "تخطيط النقص حسب الصنف")}</summary>
      <button disabled={busy || loading} onClick={load}>
        {t("Refresh threshold candidates", "تحديث أصناف حد الطلب")}
      </button>
      {error && <p role="alert">{error}</p>}
      {report && (
        <>
          <p>
            {t(
              "Company stock · scheduled method",
              "مخزون الشركة · الطريقة المجدولة",
            )}{" "}
            {report.scheduledMethod}.{" "}
            {t(
              "This selection uses reorder points.",
              "هذا التحديد يستخدم حد إعادة الطلب.",
            )}
          </p>
          <p>
            {t("Total", "الإجمالي")} {report.rows.length} ·{" "}
            {t("Eligible", "مؤهل")} {report.counts.eligible || 0} ·{" "}
            {t("Blocked", "متوقف")} {report.counts.blocked || 0} ·{" "}
            {t("Open orders", "أوامر مفتوحة")} {report.counts.orders || 0} ·{" "}
            {t("Open requests", "طلبات مفتوحة")}{" "}
            {report.counts.requisitions || 0}
          </p>
          <input
            type="search"
            placeholder={t(
              "ID, SKU, name, supplier or category",
              "الرقم أو الاسم أو المورد أو الفئة",
            )}
            value={search}
            onChange={(e) => {
              find(e.target.value);
              move(0);
              select([]);
            }}
          />
          <label>
            <input
              type="checkbox"
              checked={empty}
              onChange={(e) => {
                onlyEmpty(e.target.checked);
                move(0);
                select([]);
              }}
            />
            {t("Out of stock only", "الأصناف النافدة فقط")}
          </label>
          <button onClick={() => select(rows.map((i) => i.id))}>
            {t("Select all results", "تحديد كل النتائج")} ({rows.length})
          </button>
          <button onClick={() => select([])}>{t("Clear", "مسح")}</button>
          {rows.slice(page * 10, page * 10 + 10).map((r) => (
            <label className="lf-stock-row" key={r.id}>
              <input
                type="checkbox"
                checked={ids.has(r.id)}
                onChange={(e) =>
                  select(
                    e.target.checked
                      ? [...selected, r.id]
                      : selected.filter((i) => i !== r.id),
                  )
                }
              />
              {r.label} · {r.item.stock} / {r.item.reorder} → +{r.qty}{" "}
              {r.item.unit} · {r.value} {state.settings.currency}
            </label>
          ))}
          <button disabled={!page} onClick={() => move(page - 1)}>
            ←
          </button>{" "}
          {page + 1}{" "}
          <button
            disabled={(page + 1) * 10 >= rows.length}
            onClick={() => move(page + 1)}
          >
            →
          </button>
          <p>
            {selected.length} {t("selected", "محدد")} ·{" "}
            {selected.length - batch.length}{" "}
            {t("remaining after this batch", "متبق بعد الدفعة")}
          </p>
          <button
            disabled={busy || !batch.length}
            onClick={() => preview(batch.map((r) => r.id))}
          >
            {t("Preview requests", "معاينة الطلبات")} ({batch.length})
          </button>
        </>
      )}
    </details>
  );
}

export function QuotationInbox({
  ar,
  api,
  busy,
  state,
  monitor,
  open,
  review,
  reload,
}: Common & {
  monitor?: Row | null;
  open: (collection: string, id: string) => void;
  review: (digest: string) => void;
  reload: () => void;
}) {
  const t = labels(ar);
  const [error, fail] = useState(""),
    [draft, setDraft] = useState(""),
    [saving, save] = useState(false);
  if (monitor === undefined) return null;
  if (!monitor)
    return <p>{t("Background inbox disabled", "المراقبة البريدية معطلة")}</p>;
  const pending: Row[] = monitor.pending;
  const groups = Array.from(new Set(pending.map((i) => i.rfq)));
  async function decide(digest: string, action: string) {
    const reason = window
      .prompt(t("Reason for " + action, "سبب الإجراء"))
      ?.trim();
    if (!reason) return;
    save(true);
    fail("");
    try {
      await api("/assist/quotes/monitor/" + digest + "/decision", {
        action,
        reason,
      });
      reload();
    } catch (e) {
      fail((e as Error).message);
    } finally {
      save(false);
    }
  }
  function template(rfq: Row) {
    const lines = [
      "Currency: " + state.settings.currency,
      "Valid: YYYY-MM-DD",
      "Lead days: N",
      "Payment days: N",
      "Freight: amount",
      "Tax: percent",
      ...rfq.lines.map((l: Row) => l.item + ": price"),
    ];
    const a = document.createElement("a");
    a.href = URL.createObjectURL(
      new Blob([lines.join("\n")], { type: "text/plain" }),
    );
    a.download = rfq.id + ".txt";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }
  return (
    <details className="lf-review">
      <summary>
        {t("Monitored replies", "الردود المرصودة")} · {pending.length}/
        {monitor.capacity} · {monitor.status}
      </summary>
      <p>
        {t("Last successful check", "آخر فحص ناجح")}{" "}
        {monitor.checked ? new Date(monitor.checked).toLocaleString() : "—"} ·{" "}
        {t("Next poll due", "الفحص التالي")}{" "}
        {monitor.nextCheck ? new Date(monitor.nextCheck).toLocaleString() : "—"}
      </p>
      <p>
        {t("Backlog", "بانتظار الفحص")} {monitor.backlog} ·{" "}
        {t("Skipped", "متخطى")} {monitor.skipped} · {t("Duplicates", "المكرر")}{" "}
        {monitor.duplicates}
      </p>
      {monitor.status === "error" && (
        <p role="alert">
          {t(
            "Mailbox unavailable. Saved replies remain visible.",
            "البريد غير متاح. الردود المحفوظة ظاهرة.",
          )}
        </p>
      )}
      {monitor.status === "full" && (
        <p>
          {t(
            "Review or archive replies to resume intake.",
            "راجع الردود أو أرشفها لاستئناف الاستلام.",
          )}
        </p>
      )}
      {error && <p role="alert">{error}</p>}
      {groups.map((id) => {
        const group = pending.filter((i) => i.rfq === id),
          sid = group[0].supplier,
          rfq = state.rfqs.find((r: Row) => r.id === id);
        return (
          <details key={id}>
            <summary>
              {id} ·{" "}
              {state.suppliers.find((v: Row) => v.id === sid)?.name || sid} (
              {group.length})
            </summary>
            <button onClick={() => open("rfqs", id)}>
              {t("Invitation", "الدعوة")}
            </button>
            <button onClick={() => open("suppliers", sid)}>
              {t("Supplier", "المورد")}
            </button>
            {rfq && (
              <button onClick={() => template(rfq)}>
                {t("Download response template", "تنزيل نموذج الرد")}
              </button>
            )}
            <button
              onClick={() =>
                setDraft(
                  t(
                    "Please confirm your prices, validity and delivery terms for ",
                    "يرجى تأكيد الأسعار والصلاحية وشروط التسليم للطلب ",
                  ) + id,
                )
              }
            >
              {t("Draft clarification", "صياغة استفسار")}
            </button>
            {group.map((i) => (
              <section key={i.digest}>
                <p>
                  {i.subject || id} · {i.senderDate || i.detectedAt}
                </p>
                <button
                  disabled={busy || saving}
                  onClick={() => review(i.digest)}
                >
                  {t("Review terms", "مراجعة الشروط")}
                </button>
                <button
                  disabled={busy || saving}
                  onClick={() => decide(i.digest, "reject")}
                >
                  {t("Reject", "رفض")}
                </button>
                <button
                  disabled={busy || saving}
                  onClick={() => decide(i.digest, "archive")}
                >
                  {t("Archive", "أرشفة")}
                </button>
              </section>
            ))}
          </details>
        );
      })}
      {draft && (
        <label>
          {t("Unsent draft", "مسودة غير مرسلة")}
          <textarea value={draft} onChange={(e) => setDraft(e.target.value)} />
        </label>
      )}
      {monitor.issues?.map((r: Row) => (
        <p key={r.uid}>
          #{r.uid} · {r.reason}
        </p>
      ))}
      {monitor.decisions?.map((r: Row) => (
        <p key={r.digest}>
          {r.rfq} · {r.action} · {r.reason}
        </p>
      ))}
    </details>
  );
}
