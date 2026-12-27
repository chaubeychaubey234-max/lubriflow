"use client";
import { useRef, useState } from "react";
import { PencilLine } from "lucide-react";
import type { Row } from "./forms";
import "./field-editor.css";
import Corrections from "./corrections";

type Props = {
  actor: Row;
  records: Row;
  revision: number;
  initial?: string;
  ar: boolean;
  api: (path: string, data?: unknown) => Promise<any>;
  refresh: () => Promise<unknown>;
};
const pretty = (key: string) =>
  key.replace(/([A-Z])/g, " $1").replace(/^./, (x) => x.toUpperCase());

export default function FieldEditor({
  actor,
  records,
  revision,
  initial,
  ar,
  api,
  refresh,
}: Props) {
  const dialog = useRef<HTMLDialogElement>(null);
  const rules: Row[] = actor.editFields || [];
  const groups = Array.from(new Set(rules.map((r) => r.group as string)));
  const arabicGroups: Record<string, string> = {
    bins: "مواقع التخزين",
    prices: "اتفاقيات الأسعار",
    costCentres: "مراكز التكلفة",
    quotes: "عروض الموردين",
    orders: "أوامر الشراء",
    items: "الأصناف",
    suppliers: "الموردون",
    invoices: "فواتير الموردين",
    requisitions: "طلبات الشراء",
    salesOrders: "أوامر البيع",
    salesQuotes: "عروض البيع",
    receipts: "الاستلام",
    customers: "العملاء",
    stockCounts: "الجرد",
    productionOrders: "أوامر الإنتاج",
    taxReturns: "الضريبة",
    bankStatements: "البنك",
    financeSchedules: "الجداول المالية",
    reservations: "الحجوزات",
    warehouses: "المستودعات",
    contracts: "العقود",
    branches: "الفروع",
    projects: "المشاريع",
    assets: "الأصول",
    financeBudgets: "الميزانية",
    rfqs: "طلبات التسعير",
    paymentProposals: "مقترحات الدفع",
  };
  const [group, select] = useState(""),
    [action, choose] = useState(""),
    [id, pick] = useState(""),
    [query, search] = useState("");
  const [line, setLine] = useState("");
  const [value, change] = useState(""),
    [reason, explain] = useState(""),
    [queue, setQueue] = useState<string[]>([]),
    [plan, review] = useState<Row | null>(null);
  const [message, tell] = useState(""),
    [busy, lock] = useState(false),
    [manual, showManual] = useState<Row | null>(null);
  const t = (a: string, b: string) => (ar ? b : a);
  const corrections = actor.canCorrect ? (
    <Corrections
      actor={actor}
      records={records}
      api={api}
      revision={revision}
      ar={ar}
    />
  ) : null;
  if (!rules.length) return corrections;
  const byGroup = rules.filter((r) => r.group === group);
  const rule = byGroup.find((r) => r.action === action);
  const rows: Row[] = rule
    ? (records[group] || []).filter(
        (r: Row) =>
          r.active !== false &&
          (!rule.owner || !r[rule.owner] || r[rule.owner] === actor.id) &&
          (!rule.status || rule.status.split("|").includes(r.status)) &&
          [r.id, r.name, r.number, r.sku]
            .join(" ")
            .toLowerCase()
            .includes(query.toLowerCase()),
      )
    : [];
  const row = rows.find((r) => r.id === id);
  const isLine = rule?.kind.startsWith("line");
  const target = isLine ? row?.lines?.find((r: Row) => r.item === line) : row;
  function resetField() {
    setLine("");
    pick("");
    search("");
    change("");
    tell("");
  }
  function switchGroup(key: string) {
    select(key);
    choose(rules.find((r) => r.group === key)?.action || "");
    resetField();
  }
  async function run(fn: () => Promise<void>) {
    if (busy) return;
    lock(true);
    tell("");
    try {
      await fn();
    } catch (e) {
      tell((e as Error).message);
    } finally {
      lock(false);
    }
  }
  function prepare(batch: boolean) {
    if (!row || !rule || !target || !value.trim() || reason.trim().length < 2) {
      tell(
        t(
          "Choose a record, a new value and a reason.",
          "اختر السجل والقيمة الجديدة والسبب.",
        ),
      );
      return;
    }
    if (!batch) {
      showManual({
        action,
        id,
        value,
        reason,
        before: target[rule.field],
        item: isLine ? line : undefined,
        label: ar ? rule.arabic : rule.label,
        rev: revision,
        requestId: crypto.randomUUID(),
      });
      return;
    }
    if (/[";؛]| then | ثم /i.test(value + " " + reason)) {
      tell(
        t(
          "Use manual entry for quoted values or separators.",
          "استخدم الإدخال اليدوي للقيم التي تتضمن فواصل.",
        ),
      );
      return;
    }
    const steps = [
      ...queue,
      "Set " +
        rule.label +
        " on " +
        id +
        (isLine ? " item " + line : "") +
        ' to "' +
        value.trim() +
        '" because "' +
        reason.trim() +
        '"',
    ];
    if (steps.length > 8 || steps.join(" then ").length > 800) {
      tell(
        t(
          "Review the current batch before adding more.",
          "راجع الدفعة الحالية أولاً.",
        ),
      );
      return;
    }
    setQueue(steps);
    change("");
    tell("");
  }
  async function commit() {
    if (manual) {
      await api("/workspace", {
        revision: manual.rev,
        requestId: manual.requestId,
        action: manual.action,
        data: {
          id: manual.id,
          item: manual.item,
          value: manual.value,
          reason: manual.reason,
        },
      });
    } else if (plan) await api("/assist/plans/" + plan.id + "/confirm", {});
    const count = plan?.steps.length || 1;
    showManual(null);
    review(null);
    setQueue([]);
    resetField();
    explain("");
    tell(t("Saved changes", "تم الحفظ") + " · " + count);
    await refresh();
  }
  return (
    <>
      {corrections}
      <button
        type="button"
        className="icon-button"
        aria-label={t("Edit records", "تعديل السجلات")}
        title={t("Edit records", "تعديل السجلات")}
        onClick={() => {
          switchGroup(
            initial && groups.includes(initial) ? initial : groups[0],
          );
          dialog.current?.showModal();
        }}
      >
        <PencilLine size={17} />
      </button>
      <dialog
        className="edit-desk"
        ref={dialog}
        aria-label={t("Edit records", "تعديل السجلات")}
        dir={ar ? "rtl" : "ltr"}
        onCancel={(e) => {
          if (busy) e.preventDefault();
        }}
        onClose={() => {
          review(null);
          showManual(null);
          setQueue([]);
          explain("");
        }}
      >
        <div className="edit-title">
          <h2>{t("Edit records", "تعديل السجلات")}</h2>
          <button disabled={busy} onClick={() => dialog.current?.close()}>
            {t("Close", "إغلاق")}
          </button>
        </div>
        <fieldset disabled={busy}>
          {plan || manual ? (
            <>
              <p>
                {t(
                  "Review each change before saving.",
                  "راجع كل تغيير قبل الحفظ.",
                )}
              </p>
              {(manual
                ? [manual]
                : plan?.steps.map((s: Row) => ({
                    ...s.effects[0],
                    label: rules.find((r) => r.action === s.action)?.[
                      ar ? "arabic" : "label"
                    ],
                    reason: s.data.reason,
                  }))
              ).map((e: Row, i: number) => (
                <article key={i}>
                  <b>
                    {e.id} · {e.label} {e.item}
                  </b>
                  <p>
                    {String(e.before ?? "—")} →{" "}
                    <strong>{String(e.after ?? e.value)}</strong>
                  </p>
                  {e.total != null && (
                    <p>
                      {t("Revised total", "الإجمالي الجديد")} · {e.total}{" "}
                      {e.currency}
                    </p>
                  )}
                  {e.reason}
                </article>
              ))}
              <div className="edit-controls">
                <button
                  onClick={() => {
                    review(null);
                    showManual(null);
                    tell("");
                  }}
                >
                  {t("Back", "رجوع")}
                </button>
                <button className="primary" onClick={() => run(commit)}>
                  {t("Confirm changes", "تأكيد التعديلات")}
                </button>
              </div>
            </>
          ) : (
            <>
              <div className="edit-pair">
                <label>
                  {t("Record type", "نوع السجل")}
                  <select
                    value={group}
                    onChange={(e) => switchGroup(e.target.value)}
                  >
                    {groups.map((k) => (
                      <option key={k} value={k}>
                        {ar ? arabicGroups[k] || pretty(k) : pretty(k)}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  {t("Field", "الحقل")}
                  <select
                    value={action}
                    onChange={(e) => {
                      choose(e.target.value);
                      resetField();
                    }}
                  >
                    {byGroup.map((r) => (
                      <option key={r.action} value={r.action}>
                        {ar ? r.arabic : pretty(r.label)}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  {t("Find by name or ID", "بحث بالاسم أو الرقم")}
                  <input
                    type="search"
                    value={query}
                    onChange={(e) => {
                      search(e.target.value);
                      pick("");
                      change("");
                    }}
                  />
                </label>
                <label>
                  {t("Record", "السجل")}
                  <select
                    aria-label={t("Target record", "السجل المطلوب")}
                    value={id}
                    onChange={(e) => {
                      pick(e.target.value);
                      setLine("");
                      change("");
                    }}
                  >
                    <option value="">
                      {rows.length} {t("eligible", "متاح")}
                    </option>
                    {rows.slice(0, 150).map((r) => (
                      <option key={r.id} value={r.id}>
                        {r.id} · {r.name || r.number || r.status}
                      </option>
                    ))}
                  </select>
                </label>
              </div>
              {rows.length > 150 && (
                <p>
                  {t(
                    "Showing 150 records. Search to narrow the list.",
                    "يتم عرض 150 سجلاً. استخدم البحث.",
                  )}
                </p>
              )}
              {row && isLine && (
                <label>
                  {t("Document line", "بند المستند")}
                  <select
                    value={line}
                    onChange={(e) => {
                      setLine(e.target.value);
                      change("");
                    }}
                  >
                    <option value="">—</option>
                    {row.lines?.map((l: Row) => (
                      <option key={l.item} value={l.item}>
                        {l.item} · {l.qty} × {l.price}
                      </option>
                    ))}
                  </select>
                </label>
              )}
              {target && rule && (
                <article>
                  {t("Current value", "القيمة الحالية")} ·{" "}
                  <b>{target[rule.field] ?? "—"}</b>
                </article>
              )}
              <label>
                {t("New value", "القيمة الجديدة")}
                <input
                  type={rule?.kind === "date" ? "date" : "text"}
                  value={value}
                  maxLength={240}
                  onChange={(e) => change(e.target.value)}
                />
              </label>
              <label>
                {t("Reason for change", "سبب التعديل")}
                <input
                  value={reason}
                  maxLength={180}
                  onChange={(e) => explain(e.target.value)}
                />
              </label>
              <div className="edit-controls">
                <button
                  disabled={!!queue.length || !row}
                  onClick={() => prepare(false)}
                >
                  {t("Review manual edit", "مراجعة يدوية")}
                </button>
                {rule?.automatic && (
                  <button disabled={!row} onClick={() => prepare(true)}>
                    {t("Add to workflow", "إضافة إلى سير العمل")}
                  </button>
                )}
              </div>
              {queue.map((q, i) => (
                <article key={i}>
                  {q}{" "}
                  <button
                    onClick={() => setQueue(queue.filter((_, n) => i !== n))}
                  >
                    {t("Remove", "حذف")}
                  </button>
                </article>
              ))}
              {!!queue.length && (
                <button
                  className="primary"
                  onClick={() =>
                    run(async () => {
                      const r = await api("/assist/workflow", {
                        instruction: queue.join(" then "),
                        revision,
                      });
                      if (r.id && r.steps.length === queue.length) review(r);
                      else
                        tell(
                          t("Review the selected records.", "راجع السجلات."),
                        );
                    })
                  }
                >
                  {t("Preview changes", "معاينة التعديلات")} · {queue.length}
                </button>
              )}
            </>
          )}
        </fieldset>
        <p role="status">{busy ? t("Working…", "جارٍ التنفيذ…") : message}</p>
      </dialog>
    </>
  );
}
