import { useEffect, useState, useRef } from "react";
import type { Row } from "./forms";

type Props = {
  initial?: boolean;
  ar: boolean;
  company: string;
  revision: number;
  api: (path: string, body?: unknown) => Promise<Row>;
  refresh: () => Promise<unknown>;
  download: (name: string, rows: Row[]) => void;
};

function minor(value: string) {
  return BigInt(value.replace(".", ""));
}
function amount(value: bigint, scale: number) {
  const digits = (value < 0n ? -value : value)
    .toString()
    .padStart(scale + 1, "0");
  return (
    (value < 0n ? "−" : "") +
    (scale ? digits.slice(0, -scale) + "." + digits.slice(-scale) : digits)
  );
}
const labels: Record<string, string> = {
  payment: "دفعة",
  credit: "إشعار دائن",
  allocation: "تخصيص",
  reversal: "عكس",
};

export default function CashReview({
  ar,
  company,
  api,
  refresh,
  download,
  revision,
  initial,
}: Props) {
  const t = (a: string, b: string) => (ar ? b : a);
  const [data, setData] = useState<Row | null>(null),
    [busy, work] = useState(false),
    [error, fail] = useState("");
  const [currency, unit] = useState(""),
    [side, view] = useState(""),
    [party, filter] = useState(""),
    [query, find] = useState(""),
    [from, start] = useState(""),
    [to, end] = useState("");
  const [bank, choose] = useState(""),
    [scheduled, schedule] = useState(""),
    [selected, pick] = useState<string[]>([]),
    [preview, review] = useState<Row | null>(null);
  const [saved, receipt] = useState("");
  function clear() {
    pick([]);
    review(null);
    fail("");
  }
  const started = useRef(false);
  useEffect(() => {
    if (initial && !started.current) {
      started.current = true;
      void load();
    }
  }, [initial]);
  async function load() {
    work(true);
    clear();
    receipt("");
    try {
      const d = await api("/assist/cash");
      setData(d);
      view("");
      filter("");
      find("");
      start("");
      end("");
      const code = d.rows[0]?.currency || d.banks[0]?.currency || "";
      unit(code);
      choose(d.banks.find((b: Row) => b.currency === code)?.id || "");
      schedule(d.asOf);
    } catch (e) {
      fail((e as Error).message);
    } finally {
      work(false);
    }
  }
  async function action() {
    if (!data) return;
    work(true);
    fail("");
    try {
      if (preview) {
        await api("/assist/plans/" + preview.id + "/confirm", {});
        receipt(preview.steps[0].effects[0].id);
        review(null);
        pick([]);
        setData(null);
        await refresh();
      } else {
        review(
          await api("/assist/cash/preview", {
            revision: data.revision,
            company: data.company,
            asOf: data.asOf,
            bankLedger: bank,
            scheduledFor: scheduled,
            selected,
          }),
        );
      }
    } catch (e) {
      fail((e as Error).message);
    } finally {
      work(false);
    }
  }
  const all: Row[] = data?.rows || [];
  const currencyRows = all.filter((r) => r.currency === currency);
  const scope = currencyRows.filter((r) => !side || side === r.side);
  const rows = scope.filter(
    (r) =>
      (!party || party === r.party) &&
      (!from || r.due >= from) &&
      (!to || r.due <= to) &&
      [r.name, r.id, r.number, r.party]
        .join(" ")
        .toLowerCase()
        .includes(query.toLowerCase().trim()),
  );
  const scale = currencyRows[0]?.scale || 0;
  function sum(lines: Row[], kind: string) {
    return lines
      .filter((r) => r.side === kind && !r.discrepancy)
      .reduce((n, r) => n + minor(r.balance), 0n);
  }
  const buckets = [
    [-Infinity, -1, t("Overdue", "متأخر")],
    [0, 0, t("Today", "اليوم")],
    [1, 7, t("1–7 days", "١–٧ أيام")],
    [8, 30, t("8–30 days", "٨–٣٠ يوماً")],
    [31, 90, t("31–90 days", "٣١–٩٠ يوماً")],
    [91, Infinity, t("Later", "لاحقاً")],
  ] as const;
  const banks: Row[] =
    data?.banks.filter((b: Row) => b.currency === currency) || [];
  const eligible = (r: Row) =>
    r.side === "supplier" &&
    !r.discrepancy &&
    !r.proposal &&
    bank &&
    r.due <= scheduled;
  const selectedRows = rows.filter((r) => selected.includes(r.key));
  const effect = preview?.steps[0].effects[0];
  const pay = sum(rows, "supplier"),
    collect = sum(rows, "customer");
  return (
    <section className="panel cash-review">
      <h2>{t("Cash outlook", "توقعات التدفقات النقدية")}</h2>
      <p>
        {t(
          "Current open invoices by due date. Collections are estimates. These figures exclude opening bank balances and unallocated advances.",
          "الفواتير المفتوحة حسب الاستحقاق. التحصيل تقديري. لا تشمل الأرقام الرصيد الافتتاحي للبنك والدفعات غير المخصصة.",
        )}
      </p>
      <button disabled={busy} onClick={load}>
        {data
          ? t("Refresh outlook", "تحديث التوقعات")
          : t("Review cash outlook", "مراجعة التدفقات النقدية")}
      </button>
      {saved && (
        <p role="status">
          {saved} ·{" "}
          {t(
            "Saved for independent review. No funds released.",
            "تم الحفظ للمراجعة المستقلة دون تحويل أموال.",
          )}
        </p>
      )}
      {error && <p role="alert">{error}</p>}
      {data && data.revision !== revision && (
        <p role="alert">
          {t(
            "Company records changed. Refresh the outlook.",
            "تغيرت السجلات. حدث التوقعات.",
          )}
        </p>
      )}
      {data && data.revision === revision && (
        <>
          <p>
            {company} · {data.asOf} · {currency}
          </p>
          <fieldset
            disabled={busy || !!preview}
            className="lf-filter-grid"
            onChangeCapture={clear}
          >
            <label>
              {t("Currency", "العملة")}
              <select
                value={currency}
                onChange={(e) => {
                  unit(e.target.value);
                  filter("");
                  choose(
                    data.banks.find((b: Row) => b.currency === e.target.value)
                      ?.id || "",
                  );
                }}
              >
                {[...new Set(all.map((r) => r.currency))].map((c) => (
                  <option key={c}>{c}</option>
                ))}
              </select>
            </label>
            <label>
              {t("Direction", "النوع")}
              <select
                value={side}
                onChange={(e) => {
                  view(e.target.value);
                  filter("");
                }}
              >
                <option value="">{t("All", "الكل")}</option>
                <option value="supplier">{t("Payables", "الدائنون")}</option>
                <option value="customer">{t("Receivables", "المدينون")}</option>
              </select>
            </label>
            <label>
              {t("Supplier or customer", "مورد أو عميل")}
              <select value={party} onChange={(e) => filter(e.target.value)}>
                <option value="">{t("All parties", "كل الأطراف")}</option>
                {[
                  ...new Map(scope.map((r) => [r.party, r.name])).entries(),
                ].map(([id, name]) => (
                  <option key={id} value={id}>
                    {name} · {id}
                  </option>
                ))}
              </select>
            </label>
            <label>
              {t("Search invoices", "بحث الفواتير")}
              <input
                type="search"
                value={query}
                onChange={(e) => find(e.target.value)}
              />
            </label>
            <label>
              {t("Due from", "استحقاق من")}
              <input
                type="date"
                value={from}
                onChange={(e) => start(e.target.value)}
              />
            </label>
            <label>
              {t("Due through", "استحقاق حتى")}
              <input
                type="date"
                value={to}
                onChange={(e) => end(e.target.value)}
              />
            </label>
          </fieldset>
          {to && from > to && (
            <p role="alert">{t("Check due dates", "تحقق من التواريخ")}</p>
          )}
          {rows.some((r) => r.discrepancy) && (
            <p role="alert">
              {t(
                "Review flagged balances. They are excluded from totals.",
                "راجع الأرصدة المعلّمة المستبعدة من المجاميع.",
              )}
            </p>
          )}
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  {[
                    t("Due", "الاستحقاق"),
                    t("Collect", "التحصيل"),
                    t("Pay", "الدفع"),
                    t("Net", "الصافي"),
                  ].map((h) => (
                    <th key={h}>{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {buckets.map(([a, b, label]) => {
                  const subset = rows.filter((r) => r.days >= a && r.days <= b);
                  const income = sum(subset, "customer"),
                    out = sum(subset, "supplier");
                  return (
                    <tr key={label}>
                      <td>{label}</td>
                      {[income, out, income - out].map((n, i) => (
                        <td dir="ltr" key={i}>
                          {amount(n, scale)}
                        </td>
                      ))}
                    </tr>
                  );
                })}
              </tbody>
              <tfoot>
                <tr>
                  <th>
                    {currency} · {rows.length}
                  </th>
                  {[collect, pay, collect - pay].map((n, i) => (
                    <th dir="ltr" key={i}>
                      {amount(n, scale)}
                    </th>
                  ))}
                </tr>
              </tfoot>
            </table>
          </div>
          <button
            disabled={!rows.length}
            onClick={async () => {
              try {
                const result = await api(
                  "/export?key=report.openInvoices&revision=" +
                    revision +
                    "&currency=" +
                    encodeURIComponent(currency),
                );
                const keys = new Set(rows.map((r: Row) => r.key));
                download(
                  "open-invoices-" + currency + "-" + data.asOf,
                  result.rows.filter((r: Row) => keys.has(r.key)),
                );
              } catch (e) {
                fail((e as Error).message);
              }
            }}
          >
            {t("Open invoices CSV", "تصدير الفواتير CSV")}
          </button>
          <button onClick={() => window.print()}>
            {t("Print outlook", "طباعة التوقعات")}
          </button>
          <fieldset
            disabled={busy || !!preview}
            className="lf-filter-grid"
            onChangeCapture={clear}
          >
            <label>
              {t("Funding account", "حساب التمويل")}
              <select value={bank} onChange={(e) => choose(e.target.value)}>
                <option value="">
                  {t("Select an account", "اختر حساباً")}
                </option>
                {banks.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.name} · {currency}
                  </option>
                ))}
              </select>
            </label>
            <label>
              {t("Proposed payment date", "تاريخ الدفع المقترح")}
              <input
                type="date"
                min={data.asOf}
                value={scheduled}
                onChange={(e) => schedule(e.target.value)}
              />
            </label>
          </fieldset>
          <p>
            {t(
              "Select up to 25 supplier invoices due by the proposed date. Expand an invoice to check its calculation.",
              "حدد حتى ٢٥ فاتورة مورد مستحقة بحلول التاريخ المقترح. افتح الفاتورة لمراجعة الحساب.",
            )}
          </p>
          <button
            disabled={busy || !!preview}
            onClick={() =>
              pick(
                rows
                  .filter(eligible)
                  .slice(0, 25)
                  .map((r) => r.key),
              )
            }
          >
            {t("Select earliest eligible", "اختيار الأقدم المستحق")}
          </button>
          <button disabled={busy} onClick={clear}>
            {t("Clear selection", "مسح التحديد")}
          </button>
          <div className="cash-items">
            {rows.map((r) => (
              <div key={r.key} className="list-row">
                <details>
                  <summary>
                    {r.name} · {r.number} · {r.due} · {currency} {r.balance}{" "}
                    {r.proposal && " · " + r.proposal} {r.discrepancy && " ⚠"}
                  </summary>
                  <p>
                    {r.id} · {r.date} ·{" "}
                    {r.side === "supplier"
                      ? t("Payable", "دائن")
                      : t("Receivable", "مدين")}
                  </p>
                  <p>
                    {t("Gross less applied", "الإجمالي ناقص التسويات")}{" "}
                    <bdi dir="ltr">
                      {r.gross} − {r.applied} = {r.balance} {currency}
                    </bdi>
                  </p>
                  {r.activity.map((a: Row, i: number) => (
                    <p key={i}>
                      {a.date} · {ar ? labels[a.kind] : a.kind} · {a.id} ·{" "}
                      {a.amount}
                    </p>
                  ))}
                </details>
                {r.side === "supplier" && (
                  <input
                    aria-label={r.id}
                    type="checkbox"
                    checked={selected.includes(r.key)}
                    disabled={
                      busy ||
                      !!preview ||
                      !eligible(r) ||
                      (selected.length >= 25 && !selected.includes(r.key))
                    }
                    onChange={(e) =>
                      pick(
                        e.target.checked
                          ? [...selected, r.key]
                          : selected.filter((k) => k !== r.key),
                      )
                    }
                  />
                )}
              </div>
            ))}
          </div>
          <p>
            {t("Selected", "المحدد")} {selected.length} · {currency}{" "}
            {amount(sum(selectedRows, "supplier"), scale)}
          </p>
          {effect && (
            <section className="lf-review">
              <strong>
                {t(
                  "Pending review only. No transfer.",
                  "للمراجعة فقط دون تحويل.",
                )}{" "}
                {effect.bankLedger} · {effect.scheduledFor} · {currency}{" "}
                {effect.total}
              </strong>
              {effect.lines.map((l: Row) => (
                <p key={l.invoice}>
                  {l.supplier} · {l.invoice} · {l.due} · {l.currency} {l.amount}
                </p>
              ))}
              <button disabled={busy} onClick={() => review(null)}>
                {t("Edit proposal", "تعديل المقترح")}
              </button>
            </section>
          )}
          <button
            className="primary"
            disabled={
              busy ||
              !bank ||
              scheduled < data.asOf ||
              !selected.length ||
              selected.length !== selectedRows.length
            }
            onClick={action}
          >
            {preview
              ? t("Confirm proposal for review", "تأكيد المقترح للمراجعة")
              : t("Preview payment proposal", "معاينة مقترح الدفع")}
          </button>
        </>
      )}
    </section>
  );
}
