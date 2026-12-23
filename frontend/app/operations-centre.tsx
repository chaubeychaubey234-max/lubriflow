import { useState, useEffect } from "react";
import type { Row } from "./forms";

const prompts: Record<string, [string, string]> = {
  schedule: [
    "Finance schedule held · resolve the source error before resuming",
    "تم تعليق الجدولة المالية · راجع سبب الخطأ",
  ],
  proposal: [
    "Payment proposal · independent review required",
    "مقترح دفع · يتطلب مراجعة مستقلة",
  ],
  release: [
    "Approved proposal · verify external settlement before recording",
    "مقترح معتمد · تحقق من التسوية الخارجية قبل التسجيل",
  ],
  approval: [
    "Check the approval route before release",
    "راجع مسار الموافقة قبل الإصدار",
  ],
  late: [
    "Delivery overdue · confirm the expected date",
    "تأخر التسليم · أكد الموعد",
  ],
  incoming: [
    "Expected delivery · check received quantities",
    "توريد متوقع · تحقق من الكميات",
  ],
  request: ["Requisition awaiting a decision", "طلب شراء بانتظار القرار"],
  source: [
    "Approved request · check sourcing options",
    "طلب معتمد · راجع خيارات التوريد",
  ],
  respond: ["RFQ open · check responses", "طلب عرض مفتوح · راجع الردود"],
  validity: ["Check offer expiry before awarding", "تحقق من صلاحية العرض"],
  qualification: [
    "Check supplier qualification before ordering",
    "راجع تأهيل المورد",
  ],
  stock: [
    "Below reorder point · check incoming stock",
    "أقل من حد الطلب · تحقق من الوارد",
  ],
  inspection: [
    "Inspection required before stock release",
    "يلزم الفحص قبل الإفراج عن المخزون",
  ],
  rejection: [
    "Rejected receipt · review return",
    "استلام مرفوض · راجع الإرجاع",
  ],
  exception: [
    "Invoice mismatch · check PO and receipt",
    "اختلاف الفاتورة · تحقق من الأمر والاستلام",
  ],
  payable: [
    "Payment due · review outstanding balance",
    "دفعة مستحقة · راجع الرصيد",
  ],
  bank: [
    "Unmatched entry · verify references",
    "قيد غير مطابق · تحقق من المراجع",
  ],
  delivery: [
    "Message needs delivery verification before retry",
    "تحقق من التسليم قبل إعادة الإرسال",
  ],
  sales: [
    "Open sale · check availability and dispatch",
    "بيع مفتوح · راجع التوفر والشحن",
  ],
  production: [
    "Review components and remaining production",
    "راجع المكونات والإنتاج المتبقي",
  ],
};
const channels: Record<string, [string, string]> = {
  delegated: ["Delegated procurement", "المشتريات المفوضة"],
  routines: ["Scheduled purchasing routines", "إجراءات الشراء المجدولة"],
  delivery: ["Outgoing supplier messages", "رسائل الموردين الصادرة"],
  inbox: ["Quotation monitoring", "مراقبة العروض"],
  finance: ["Finance schedules", "الجداول المالية"],
};
type Props = {
  ar: boolean;
  role: string;
  api: (path: string, body?: unknown) => Promise<Row>;
  revision: number;
  refresh: () => Promise<unknown>;
  detail: (r: Row) => void;
};
export default function OperationsCentre({
  ar,
  role,
  api,
  revision,
  refresh,
  detail,
}: Props) {
  const [data, set] = useState<Row | null>(null),
    [page, move] = useState(0),
    [queue, setQueue] = useState("all"),
    [unread, only] = useState(false),
    [q, search] = useState(""),
    [version, reload] = useState(0),
    [error, fail] = useState(""),
    [busy, work] = useState(false);
  const t = (en: string, arabic: string) => (ar ? arabic : en);
  useEffect(() => {
    let stopped = false;
    const timer = setTimeout(() => {
      api(
        "/control?" +
          new URLSearchParams({
            queue,
            page: String(page),
            unread: String(unread),
            q,
          }),
      )
        .then((r) => {
          if (!stopped) {
            set(r);
            fail("");
          }
        })
        .catch((e) => {
          if (!stopped) fail(e.message);
        });
    }, 200);
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [page, queue, unread, q, version, revision, api]);
  async function handoff(row: Row, action: string, assignee?: string) {
    const note =
      action === "claim"
        ? ""
        : window.prompt(
            t(
              "Reason for the handoff. Visible to staff who can see this notice.",
              "سبب الإحالة. يظهر للموظفين المخولين بمراجعة التنبيه.",
            ),
          );
    if (!data || note === null || (action !== "claim" && !note.trim())) return;
    work(true);
    try {
      await api("/control/ownership", {
        reference: row.id,
        previous: row.previous,
        revision: data.revision,
        action,
        assignee,
        note,
      });
      move(0);
      reload((v) => v + 1);
    } catch (e) {
      fail((e as Error).message);
    } finally {
      work(false);
    }
  }
  async function change(reference: string, action: string) {
    const note =
      action === "ack"
        ? ""
        : window.prompt(
            t(
              "Reason for " +
                action +
                " · " +
                reference +
                ". Existing commitments stay in place.",
              "سبب التغيير · تبقى الالتزامات السابقة قائمة",
            ),
          );
    if (!data || note === null || (action !== "ack" && !note.trim())) return;
    work(true);
    try {
      await api("/control", {
        reference,
        action,
        revision: data.revision,
        note,
      });
      if (action !== "ack") await refresh();
      reload((v) => v + 1);
    } catch (e) {
      fail((e as Error).message);
    } finally {
      work(false);
    }
  }
  async function show(r: Row) {
    work(true);
    try {
      const workspace = await api("/workspace");
      const row = workspace.state[r.collection].find(
        (x: Row) => x.id === r.record,
      );
      if (row) detail({ ...row, _collection: r.collection });
      else fail(t("Refresh records", "حدّث السجلات"));
    } catch (e) {
      fail((e as Error).message);
    } finally {
      work(false);
    }
  }
  const stats = data?.stats;
  return (
    <details className="panel lf-review">
      <summary>
        {t("Daily queue & automation", "قائمة اليوم والأتمتة")} ·{" "}
        {data?.unread ?? "…"} {t("unread", "غير مقروءة")}{" "}
        {data?.paused && t(" · Automation paused", " · الأتمتة متوقفة")}
      </summary>
      {error && <p role="alert">{error}</p>}
      <button onClick={() => reload((v) => v + 1)}>
        {t("Refresh queue", "تحديث القائمة")}
      </button>
      {data && (
        <>
          <h3>
            {role === "admin"
              ? t("Company jobs", "مهام الشركة")
              : t("Your jobs", "مهامك")}
          </h3>
          <p>
            {t("Queued", "بالانتظار")} {stats.queued} ·{" "}
            {t("Waiting for approval", "بانتظار الموافقة")} {stats.waiting}
          </p>
          <p>
            {t(
              "Today (UTC) · jobs finished successfully",
              "اليوم بالتوقيت العالمي · المهام المنجزة",
            )}{" "}
            {stats.completed} · {t("Needs attention", "تحتاج مراجعة")}{" "}
            {stats.attention} ·{" "}
            {t("Success excluding cancellations", "النجاح باستثناء الإلغاء")}{" "}
            {stats.successRate === null ? "—" : stats.successRate + "%"} ·{" "}
            {t("Distinct records", "سجلات مختلفة")} {stats.documents}
          </p>
          <p>
            {t("Failed", "فشلت")} {stats.failed} ·{" "}
            {t("Review required", "تتطلب مراجعة")} {stats.blocked} ·{" "}
            {t("Latest success today", "آخر نجاح اليوم")}{" "}
            {stats.lastSuccess
              ? new Date(stats.lastSuccess).toLocaleTimeString()
              : "—"}
          </p>
          <p>
            {t(
              "Mean elapsed seconds including approval waits",
              "متوسط الثواني بما فيها انتظار الموافقة",
            )}{" "}
            {stats.meanElapsedSeconds ?? "—"} ·{" "}
            {t("Timed jobs", "المهام المقاسة")} {stats.timedJobs}
          </p>
          {role === "admin" && (
            <details>
              <summary>{t("Workflow controls", "ضوابط المهام")}</summary>
              <p>
                {t(
                  "Resuming allows eligible work under existing rules. Delivery may resume for queued messages. Pausing cannot recall in-flight requests.",
                  "الاستئناف يسمح بالمهام المؤهلة والرسائل المنتظرة. الإيقاف لا يسترجع الطلبات الجارية.",
                )}
              </p>
              {Object.entries(data.channels).map(([key, allowed]) => (
                <button
                  key={key}
                  disabled={busy}
                  onClick={() => change(key, allowed ? "pause" : "resume")}
                >
                  {allowed ? t("Pause", "إيقاف") : t("Resume", "استئناف")} ·{" "}
                  {t(...channels[key])}
                </button>
              ))}
              {data.scheduledCheck && (
                <p>
                  {t("Next scheduler check", "فحص الجدولة التالي")}{" "}
                  {new Date(data.scheduledCheck).toLocaleString()}
                </p>
              )}
              {data.events.map((e: Row) => (
                <p key={e.at}>
                  {e.at} · {e.channel} · {e.action} · {e.owner} · {e.note}
                </p>
              ))}
            </details>
          )}
          <p>
            {t(
              "Acknowledging marks a notice as read. Resolve the underlying document separately.",
              "التأكيد يحدد الإشعار كمقروء. عالج المستند بشكل منفصل.",
            )}
          </p>
          <input
            type="search"
            maxLength={100}
            aria-label={t("Search queue", "البحث في القائمة")}
            placeholder={t("Document or name", "مستند أو اسم")}
            value={q}
            onChange={(e) => {
              move(0);
              search(e.target.value);
            }}
          />
          <label>
            {t("Responsibility", "المسؤولية")}
            <select
              value={queue}
              onChange={(e) => {
                move(0);
                setQueue(e.target.value);
              }}
            >
              <option value="all">
                {t("All visible notices", "كل التنبيهات المتاحة")}
              </option>
              <option value="mine">{t("Assigned to me", "مسندة إلي")}</option>
              <option value="free">{t("Unassigned", "غير مسندة")}</option>
              <option value="escalated">
                {t("Escalated to admin", "مرفوعة للمسؤول")}
              </option>
            </select>
          </label>
          <button
            aria-pressed={unread}
            onClick={() => {
              move(0);
              only(!unread);
            }}
          >
            {unread
              ? t("Show all", "عرض الكل")
              : t("Unread only", "غير المقروء فقط")}
          </button>
          {data.rows.map((r: Row) => (
            <div className="lf-queue-line" key={r.id}>
              <strong>
                {r.urgent ? "! " : ""}
                {t(...prompts[r.code])}
              </strong>{" "}
              {r.due}{" "}
              <button disabled={busy} onClick={() => show(r)}>
                {r.record} {r.name}
              </button>
              <details>
                <summary>
                  {r.escalated
                    ? t("Escalated to admin", "مرفوعة للمسؤول")
                    : r.assigned
                      ? r.mine
                        ? t("Assigned to me", "مسندة إلي")
                        : r.owner || t("Owner unavailable", "المسؤول غير متاح")
                      : t("Unassigned", "غير مسندة")}
                </summary>
                {r.changed && (
                  <p>
                    {new Date(r.changed).toLocaleString()} · {r.reason}
                  </p>
                )}
                <p>
                  {t(
                    "Ownership is for follow-up only. Resolve the document separately.",
                    "التكليف للمتابعة فقط. عالج المستند بشكل منفصل.",
                  )}
                </p>
                {r.canClaim && (
                  <button disabled={busy} onClick={() => handoff(r, "claim")}>
                    {t("Take ownership", "تولي المتابعة")}
                  </button>
                )}
                {r.assigned && (r.mine || role === "admin") && (
                  <button disabled={busy} onClick={() => handoff(r, "release")}>
                    {t("Release task", "ترك المهمة")}
                  </button>
                )}
                {!r.escalated &&
                  (!r.assigned || r.mine || role === "admin") && (
                    <button
                      disabled={busy}
                      onClick={() => handoff(r, "escalate")}
                    >
                      {t("Escalate to admin", "رفع للمسؤول")}
                    </button>
                  )}
                {r.choices && (
                  <label>
                    {t("Assign to", "إسناد إلى")}
                    <select
                      disabled={busy}
                      value=""
                      onChange={(e) => {
                        if (e.target.value)
                          void handoff(r, "assign", e.target.value);
                      }}
                    >
                      <option value="">
                        {t("Choose reviewer", "اختر المراجع")}
                      </option>
                      {r.choices.map((person: Row) => (
                        <option key={person.id} value={person.id}>
                          {person.name} · {person.role}
                        </option>
                      ))}
                    </select>
                  </label>
                )}
              </details>
              {!r.read && (
                <button disabled={busy} onClick={() => change(r.id, "ack")}>
                  {t("Mark read", "تحديد كمقروء")}
                </button>
              )}
            </div>
          ))}
          <button disabled={!page} onClick={() => move(page - 1)}>
            {t("Previous", "السابق")}
          </button>
          {data.matched} {t("results", "نتائج")}
          <button
            disabled={(page + 1) * 20 >= data.matched}
            onClick={() => move(page + 1)}
          >
            {t("Next", "التالي")}
          </button>
        </>
      )}
    </details>
  );
}
