import { useMemo, useState } from "react";
import {
  ArrowUpRight,
  ArrowRight,
  Boxes,
  CalendarDays,
  CheckCircle2,
  ChevronRight,
  ClipboardCheck,
  Clock3,
  FileWarning,
  PackageCheck,
  Plus,
  ReceiptText,
  ShoppingBag,
  Sparkles,
  Truck,
  Workflow,
  Play,
  Search,
  Activity,
  Layers3,
} from "lucide-react";
import { labels, localDate, type Row } from "./forms";
import { commitments } from "./voucher.mjs";
import { exceptions, tasks, type Launch } from "./workspace-actions";
import { arabicLabel } from "./arabic";

type Props = {
  state: Row;
  role: string;
  ar: boolean;
  assist: (l: Launch) => void;
  go: (p: string) => void;
  create: (a: string) => void;
  can: (a: string) => boolean;
  detail: (r: Row) => void;
};
export default function Overview({
  state: s,
  role,
  ar,
  assist,
  go,
  create,
  can,
  detail,
}: Props) {
  const t = (en: string, arabic: string) => (ar ? arabic : en);
  const [query, setQuery] = useState(""),
    [filter, setFilter] = useState("all"),
    [range, setRange] = useState(7),
    [offset, setOffset] = useState(0);
  const today = localDate(),
    date = (d: string) =>
      new Date(d + "T12:00:00Z").toLocaleDateString(ar ? "ar-AE" : "en-GB", {
        day: "numeric",
        month: "short",
        timeZone: "UTC",
      });
  const queues = useMemo(() => exceptions(s), [s]);
  const names = useMemo(
    () =>
      new Map(s.suppliers.map((v: Row) => [v.id, v.name] as [string, string])),
    [s],
  );
  const kinds = [
    ["late", t("Late delivery", "تأخر التوريد"), "orange"],
    ["exceptions", t("Invoice exception", "استثناء فاتورة"), "red"],
    ["approval", t("Approval due", "بانتظار الاعتماد"), "blue"],
    ["inspection", t("QC hold", "معلق للفحص"), "orange"],
    ["low", t("Low stock", "نقص المخزون"), "red"],
    ["expiry", t("Expiry check", "مراجعة الصلاحية"), "orange"],
    ["offers", t("Offer expiring", "انتهاء العرض"), "blue"],
  ];
  const entries = kinds.flatMap(([key, label, color]) =>
    queues[key][1].map((row) => ({
      key,
      label,
      color,
      row,
      collection: queues[key][0],
    })),
  );
  const filtered = entries.filter((r) => filter === "all" || r.key === filter);
  const start = offset >= filtered.length ? 0 : offset;
  const active = tasks.filter((r) => r[3].split(" ").includes(role));
  const routine = active.some((r) => r[0] === "routine");
  const queue = queues;
  const chart = useMemo(() => {
    const days = Array.from({ length: range }, (_, i) =>
      new Date(Date.parse(today) - (range - i - 1) * 86400000)
        .toISOString()
        .slice(0, 10),
    );
    const counts = (records: Row[]) => {
      const map = new Map<string, number>();
      for (const row of records)
        map.set(row.date, (map.get(row.date) || 0) + 1);
      return days.map((day) => map.get(day) || 0);
    };
    const orders = counts(
        s.orders.filter((r: Row) => r.status !== "Cancelled"),
      ),
      receipts = counts(s.receipts.filter((r: Row) => r.status === "Accepted"));
    return { days, orders, receipts, max: Math.max(...orders, ...receipts, 1) };
  }, [s, range, today]);
  const available = [
    "requisition",
    "order",
    "receipt",
    "invoice",
    "supplier",
    "item",
    "salesOrder",
    "stockCount",
    "journal",
  ].filter(
    (k) =>
      can(k) && (k !== "salesOrder" || s.settings.modules?.sales !== false),
  );
  const paused = s.settings.automationPaused;
  return (
    <div className="lf-home">
      <div className="lf-title">
        <div>
          <div className="lf-overline">
            <CalendarDays size={13} />{" "}
            {new Date(today + "T12:00:00Z").toLocaleDateString(
              ar ? "ar-AE" : "en-GB",
              {
                weekday: "long",
                month: "long",
                day: "numeric",
                year: "numeric",
                timeZone: "UTC",
              },
            )}
          </div>
          <h1>{t("Operations overview", "نظرة عامة على العمليات")}</h1>
        </div>
        <div className="lf-row">
          {available.length > 0 && (
            <button
              className="lf-new"
              onClick={() =>
                create(available.includes("order") ? "order" : available[0])
              }
            >
              <Plus size={17} />
              {ar
                ? "إنشاء " +
                  arabicLabel(
                    labels[
                      available.includes("order") ? "order" : available[0]
                    ],
                  )
                : available.includes("order")
                  ? "New purchase order"
                  : "New " + labels[available[0]]}
            </button>
          )}
        </div>
      </div>
      <section className="lf-hero">
        <svg
          className="lf-waves"
          aria-hidden="true"
          width="570"
          height="230"
          viewBox="0 0 570 230"
        >
          {Array.from({ length: 29 }, (_, i) => (
            <path
              key={i}
              d={`M 0 ${242 - i * 3} C 200 ${245 - i * 9} 245 ${-80 + i * 10} 390 ${85 + i * 5} S 550 ${80 - i * 5} 600 ${-45 + i * 3}`}
              fill="none"
              stroke="currentColor"
              strokeWidth=".8"
            />
          ))}
        </svg>
        <div className="lf-hero-title">
          <span className="lf-star">
            <Sparkles size={22} />
          </span>
          <div>
            <h2>
              {t("What would you like to get done?", "ماذا تود أن تنجز؟")}
            </h2>
            <p>
              {paused
                ? t(
                    "Automation is paused. You can still search and prepare forms.",
                    "الأتمتة متوقفة. لا يزال البحث والإدخال متاحين.",
                  )
                : t(
                    "Describe a task or preview a workflow. You decide what gets saved.",
                    "صف المهمة أو عاين سير العمل. أنت تقرر ما يتم حفظه.",
                  )}
            </p>
          </div>
        </div>
        <div className="lf-hero-actions">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              assist({ query });
            }}
          >
            <Search size={17} />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              aria-label={t("Ask LubriFlow", "اسأل LubriFlow")}
              placeholder={t(
                "Try “match my invoices” or “show late orders”",
                "جرّب مطابقة الفواتير أو عرض الطلبات المتأخرة",
              )}
            />
            <button aria-label={t("Find actions", "البحث عن الإجراءات")}>
              <ArrowRight size={17} />
            </button>
          </form>
          <button
            className="lf-run"
            onClick={() =>
              assist(routine && !paused ? { task: "routine" } : {})
            }
          >
            <Play size={15} />
            {routine && !paused
              ? t("Preview daily work", "معاينة أعمال اليوم")
              : t("Explore actions", "استكشف الإجراءات")}
          </button>
        </div>
      </section>
      <div className="lf-metrics">
        {[
          {
            p: "orders",
            name: t("Open commitments", "الالتزامات المفتوحة"),
            n: commitments(s.orders, s.settings.currency),
            icon: ShoppingBag,
            tone: "green",
            hint:
              s.orders.filter(
                (o: Row) => !["Closed", "Cancelled"].includes(o.status),
              ).length +
              " " +
              t("open orders", "أوامر مفتوحة"),
          },
          {
            p: "orders",
            name: t("Awaiting approval", "بانتظار الاعتماد"),
            n: queue.approval[1].length,
            icon: ClipboardCheck,
            tone: "blue",
            hint: t("Review orders", "راجع الأوامر"),
          },
          {
            p: "items",
            name: t("Below reorder point", "أقل من حد الطلب"),
            n: queue.low[1].length,
            icon: Boxes,
            tone: "orange",
            hint: s.items.length + " " + t("items tracked", "صنفاً مسجلاً"),
          },
          {
            p: "invoices",
            name: t("Invoice exceptions", "استثناءات الفواتير"),
            n: queue.exceptions[1].length,
            icon: FileWarning,
            tone: "red",
            hint:
              s.invoices.filter((i: Row) => i.status === "Pending match")
                .length +
              " " +
              t("pending match", "بانتظار المطابقة"),
          },
        ].map(({ p, name, n, icon: Icon, tone, hint }) => (
          <button key={name} className="lf-metric" onClick={() => go(p)}>
            <span className={"lf-tile " + tone}>
              <Icon size={18} />
            </span>
            <small>{name}</small>
            <strong>{n}</strong>
            <span>
              {hint} <ArrowUpRight size={13} />
            </span>
          </button>
        ))}
      </div>
      <div className="lf-layout">
        <section className="lf-card">
          <div className="lf-cap">
            <h2>
              {t("Needs attention", "يتطلب المتابعة")} <em>{entries.length}</em>
            </h2>
            <select
              aria-label={t("Filter work", "تصفية الأعمال")}
              value={filter}
              onChange={(e) => {
                setFilter(e.target.value);
                setOffset(0);
              }}
            >
              <option value="all">
                {t("All priorities", "جميع الأولويات")}
              </option>
              {kinds.map(([key, label]) => (
                <option key={key} value={key}>
                  {label} ({queues[key][1].length})
                </option>
              ))}
            </select>
          </div>
          {filtered
            .slice(start, start + 5)
            .map(({ key, label, color, row, collection }) => {
              const Icon =
                key === "late"
                  ? Truck
                  : key === "approval"
                    ? Clock3
                    : key === "exceptions"
                      ? ReceiptText
                      : key === "inspection"
                        ? PackageCheck
                        : Boxes;
              const day = row.due || row.expiry || row.valid || row.date;
              return (
                <button
                  key={key + row.id}
                  className="lf-job"
                  onClick={() => detail({ ...row, _collection: collection })}
                >
                  <span className={"lf-tile " + color}>
                    <Icon size={17} />
                  </span>
                  <span>
                    <b>{row.name || row.number || row.id}</b>
                    <small>
                      {String(
                        names.get(row.supplier) || row.item || row.po || row.id,
                      )}
                      {day ? " · " + date(day) : ""}
                    </small>
                  </span>
                  <span className={"lf-badge " + color}>{label}</span>
                  <ChevronRight size={15} />
                </button>
              );
            })}
          {!filtered.length && (
            <div className="lf-empty">
              <CheckCircle2 size={30} />
              <b>{t("No outstanding items here", "لا توجد عناصر معلقة")}</b>
              <span>
                {t(
                  "Approvals, delivery delays and exceptions appear here.",
                  "تظهر هنا الاعتمادات والتأخيرات والاستثناءات.",
                )}
              </span>
            </div>
          )}
          {filtered.length > 5 && (
            <div className="lf-pager">
              {start + 1}–{Math.min(start + 5, filtered.length)} /{" "}
              {filtered.length}
              <button disabled={!start} onClick={() => setOffset(start - 5)}>
                ‹
              </button>
              <button
                disabled={start + 5 >= filtered.length}
                onClick={() => setOffset(start + 5)}
              >
                ›
              </button>
            </div>
          )}
        </section>
        <section className="lf-card lf-flow">
          <div className="lf-cap">
            <h2>{t("Purchasing activity", "نشاط المشتريات")}</h2>
            <select
              value={range}
              aria-label={t("Chart period", "فترة الرسم")}
              onChange={(e) => setRange(Number(e.target.value))}
            >
              {[7, 14, 30].map((n) => (
                <option key={n} value={n}>
                  {n} {t("days", "أيام")}
                </option>
              ))}
            </select>
          </div>
          <div className="lf-key">
            <span>
              {t("Orders", "الأوامر")}{" "}
              <b>{chart.orders.reduce((a, b) => a + b, 0)}</b>
            </span>
            <span>
              {t("Accepted receipts", "استلام مقبول")}{" "}
              <b>{chart.receipts.reduce((a, b) => a + b, 0)}</b>
            </span>
          </div>
          <div className="lf-plot">
            {chart.days.map((day, i) => (
              <button
                key={day}
                className="lf-bars"
                aria-label={
                  date(day) +
                  " · " +
                  chart.orders[i] +
                  " / " +
                  chart.receipts[i]
                }
                title={
                  date(day) +
                  " · " +
                  chart.orders[i] +
                  " / " +
                  chart.receipts[i]
                }
                onClick={() => go("orders")}
              >
                <i
                  style={{ height: (chart.orders[i] / chart.max) * 95 + "%" }}
                />
                <i
                  style={{ height: (chart.receipts[i] / chart.max) * 95 + "%" }}
                />
                {i % Math.ceil(range / 7) === 0 && <small>{date(day)}</small>}
              </button>
            ))}
          </div>
          <button className="lf-link" onClick={() => go("orders")}>
            {t("View order register", "عرض سجل الأوامر")}{" "}
            <ArrowRight size={14} />
          </button>
        </section>
        <section className="lf-card">
          <div className="lf-cap">
            <h2>
              <Workflow size={18} />
              {t("Automation shortcuts", "اختصارات الأتمتة")}
            </h2>
            <button className="lf-link" onClick={() => assist({})}>
              {t("All actions", "جميع الإجراءات")} <ArrowUpRight size={14} />
            </button>
          </div>
          <div className="lf-shortcuts">
            {active
              .filter((a) => a[0] !== "routine")
              .map(([key, en, arabic]) => (
                <button key={key} onClick={() => assist({ task: key })}>
                  <Play size={13} />
                  {ar ? arabic : en}
                </button>
              ))}
            {!active.length && (
              <button onClick={() => assist({ query: "show" })}>
                <Layers3 size={15} />
                {t("Search records and reports", "البحث في السجلات والتقارير")}
              </button>
            )}
          </div>
        </section>
        <section className="lf-card">
          <div className="lf-cap">
            <h2>
              <Activity size={17} />
              {t("Recent activity", "النشاط الأخير")}
            </h2>
          </div>
          {s.audit.slice(0, 5).map((r: Row) => (
            <div key={r.id} className="lf-event">
              <i />
              <span>
                {ar
                  ? arabicLabel(labels[r.action] || r.action)
                  : labels[r.action] || r.action}
                <small>
                  {r.actor} · {r.detail}
                </small>
              </span>
              <small>{date(r.at.slice(0, 10))}</small>
            </div>
          ))}
          {!s.audit.length && (
            <p>{t("No recorded activity yet.", "لا يوجد نشاط مسجل.")}</p>
          )}
        </section>
      </div>
      <div className="lf-quick">
        {available.map((k) => (
          <button key={k} onClick={() => create(k)}>
            <Plus size={14} />
            {ar ? arabicLabel(labels[k]) : labels[k]}
          </button>
        ))}
      </div>
    </div>
  );
}
