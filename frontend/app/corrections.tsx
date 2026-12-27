"use client";
import { useState, useRef } from "react";
import { MessageSquarePlus } from "lucide-react";
import type { Row } from "./forms";

type Props = {
  actor: Row;
  records: Row;
  revision: number;
  ar: boolean;
  api: (path: string, data?: unknown) => Promise<any>;
};
export default function Corrections({
  actor,
  records,
  revision,
  ar,
  api,
}: Props) {
  const modal = useRef<HTMLDialogElement>(null);
  const [groups, setGroups] = useState<string[]>([]),
    [tickets, setTickets] = useState<Row[]>([]);
  const [group, select] = useState(""),
    [target, pick] = useState(""),
    [query, search] = useState("");
  const [ticket, choose] = useState<Row | null>(null),
    [action, decide] = useState("Request");
  const [note, write] = useState(""),
    [message, tell] = useState(""),
    [busy, lock] = useState(false);
  const t = (a: string, b: string) => (ar ? b : a);
  const title = t("Correction requests", "طلبات التصحيح");
  const labels: Record<string, string> = {
    Note: t("Save personal note", "حفظ ملاحظة شخصية"),
    Revise: t("Save revision", "حفظ التعديل"),
    Request: t("Submit request", "إرسال الطلب"),
    Resolved: t("Mark resolved", "تحديد كمحلول"),
    Declined: t("Decline", "رفض"),
    Withdrawn: t("Withdraw", "سحب"),
  };
  const states: Record<string, string> = {
    Personal: "شخصية",
    Open: "مفتوح",
    Resolved: "تم الحل",
    Declined: "مرفوض",
    Withdrawn: "مسحوب",
  };
  function reset() {
    choose(null);
    decide("Request");
    write("");
    pick("");
    search("");
  }
  async function load(save = false) {
    lock(true);
    tell("");
    let saved = false;
    try {
      if (save) {
        await api("/corrections", {
          collection: ticket?.collection || group,
          target: ticket?.target || target,
          revision,
          action,
          version: ticket?.history?.length || 0,
          ticket: ticket?.id || "",
          note,
        });
        saved = true;
        reset();
      }
      const data = await api("/corrections");
      setGroups(data.groups);
      setTickets(data.tickets);
      select((g) => (data.groups.includes(g) ? g : data.groups[0] || ""));
      if (saved) tell(t("Request updated", "تم تحديث الطلب"));
    } catch (error) {
      setGroups([]);
      setTickets([]);
      tell(
        (saved
          ? t("Saved. Reopen to refresh. ", "تم الحفظ. أعد الفتح للتحديث. ")
          : "") + String(error),
      );
    } finally {
      lock(false);
    }
  }
  const options: Row[] = (records[group] || [])
    .filter(
      (r: Row) =>
        typeof r.id === "string" &&
        [r.id, r.name, r.number]
          .join(" ")
          .toLowerCase()
          .includes(query.toLowerCase()),
    )
    .slice(0, 100);
  return (
    <>
      <button
        type="button"
        className="icon-button"
        title={title}
        aria-label={title}
        onClick={() => {
          reset();
          modal.current?.showModal();
          void load();
        }}
      >
        <MessageSquarePlus size={17} />
      </button>
      <dialog
        ref={modal}
        className="edit-desk"
        aria-label={title}
        dir={ar ? "rtl" : "ltr"}
        onCancel={(e) => {
          if (busy) e.preventDefault();
        }}
      >
        <div className="edit-title">
          <h2>{title}</h2>
          <button disabled={busy} onClick={() => modal.current?.close()}>
            {t("Close", "إغلاق")}
          </button>
        </div>
        <p>
          {t(
            "This queue tracks reviews only. Use the original module for adjustments, reversals or credits.",
            "هذه القائمة لتتبع المراجعات فقط. استخدم الوحدة الأصلية للتسويات أو العكس أو الإشعارات الدائنة.",
          )}
        </p>
        <p role="status">{busy ? t("Updating…", "جارٍ التحديث…") : message}</p>
        <fieldset disabled={busy}>
          {!ticket && (
            <label>
              {t("Entry type", "نوع الإدخال")}
              <select value={action} onChange={(e) => decide(e.target.value)}>
                <option value="Request">
                  {t("Request administrator review", "طلب مراجعة المسؤول")}
                </option>
                <option value="Note">
                  {t(
                    "Personal note · only visible to you here",
                    "ملاحظة شخصية تظهر لك فقط هنا",
                  )}
                </option>
              </select>
            </label>
          )}
          {!ticket ? (
            <>
              <label>
                {t("Record type", "نوع السجل")}
                <select
                  value={group}
                  onChange={(e) => {
                    select(e.target.value);
                    pick("");
                    search("");
                  }}
                >
                  {groups.map((g) => (
                    <option key={g} value={g}>
                      {g.replace(/([A-Z])/g, " $1")}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                {t(
                  "Search records by ID, name or number",
                  "البحث بالمعرف أو الاسم أو الرقم",
                )}
                <input
                  value={query}
                  onChange={(e) => {
                    search(e.target.value);
                    pick("");
                  }}
                />
              </label>
              <label>
                {t("Record to review", "السجل للمراجعة")}
                <select value={target} onChange={(e) => pick(e.target.value)}>
                  <option value="">{t("Choose a record", "اختر سجلاً")}</option>
                  {options.map((r) => (
                    <option key={r.id} value={r.id}>
                      {r.id} {r.name || r.number}
                    </option>
                  ))}
                </select>
              </label>
            </>
          ) : (
            <article>
              {ticket.target} · {ticket.note}{" "}
              <button onClick={reset}>{t("Cancel", "إلغاء")}</button>
            </article>
          )}
          <label>
            {t("Reason or resolution", "السبب أو الحل")}
            <textarea
              rows={3}
              maxLength={500}
              value={note}
              onChange={(e) => write(e.target.value)}
            />
          </label>
          <button
            className="primary"
            disabled={
              note.trim().length < 5 ||
              (!ticket && !options.some((r) => r.id === target))
            }
            onClick={() => void load(true)}
          >
            {labels[action]}
          </button>
          <div className="edit-title">
            <strong>
              {t("Review history", "سجل المراجعات")} · {tickets.length}
            </strong>
            <button
              onClick={() => {
                reset();
                void load();
              }}
            >
              {t("Refresh requests", "تحديث الطلبات")}
            </button>
          </div>
          {tickets.map((r) => (
            <article key={r.id}>
              <strong>
                {r.collection} · {r.target} · {ar ? states[r.status] : r.status}
              </strong>
              <p>
                {r.name} · {r.createdAt.slice(0, 10)} · {r.note}
              </p>
              {!!r.history?.length && (
                <details>
                  <summary>
                    {t("Prior versions", "الإصدارات السابقة")} ·{" "}
                    {r.history.length}
                  </summary>
                  {r.history.map((h: Row, i: number) => (
                    <p key={i}>
                      {h.replacedAt.slice(0, 10)} · {h.note}
                    </p>
                  ))}
                </details>
              )}
              {r.decisionNote && <p>{r.decisionNote}</p>}
              {r.status === "Personal" && !ticket && (
                <button
                  onClick={() => {
                    choose(r);
                    decide("Note");
                    write(r.note);
                    modal.current?.scrollTo(0, 0);
                  }}
                >
                  {t("Edit personal note", "تعديل ملاحظتي")}
                </button>
              )}
              {r.status === "Open" &&
                !ticket &&
                (r.author === actor.id
                  ? ["Revise", "Withdrawn"]
                  : actor.role === "admin"
                    ? ["Resolved", "Declined"]
                    : []
                ).map((a) => (
                  <button
                    key={a}
                    onClick={() => {
                      choose(r);
                      decide(a);
                      write(a === "Revise" ? r.note : "");
                      modal.current?.scrollTo(0, 0);
                    }}
                  >
                    {labels[a]}
                  </button>
                ))}
            </article>
          ))}
        </fieldset>
      </dialog>
    </>
  );
}
