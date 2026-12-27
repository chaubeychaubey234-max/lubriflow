"use client";
import { useState, type FormEvent } from "react";
import type { Row } from "./forms";
import FieldEditor from "./field-editor";
import AmendmentForm from "./amendment-form";
import RecordAnswer from "./record-answer";

export default function PurchasingView({
  state,
  actor,
  api,
  refresh,
  revision,
  exportGroup,
  companies,
  company,
}: {
  state: Row;
  actor: Row;
  api: (p: string, b?: unknown) => Promise<any>;
  refresh: () => Promise<unknown>;
  revision: number;
  exportGroup: (k: string) => Promise<void>;
  companies: Row[];
  company: string;
}) {
  const [busy, lock] = useState(false),
    [message, say] = useState(""),
    [query, search] = useState(""),
    [groupFilter, choose] = useState(""),
    [status, filter] = useState("");
  const ar = state.settings.language === "ar";
  const t = (en: string, arabic: string) => (ar ? arabic : en);
  async function write(action: string, data: Row) {
    if (busy) return;
    lock(true);
    try {
      const r = await api("/workspace", {
        action,
        data,
        revision,
        requestId: crypto.randomUUID(),
      });
      await refresh();
      say(t("Saved", "تم الحفظ") + " · " + r.result.id);
    } catch (e) {
      say((e as Error).message);
    } finally {
      lock(false);
    }
  }
  function create(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const data = Object.fromEntries(new FormData(form));
    if (
      confirm(
        t("Submit this requisition for review?", "إرسال طلب الشراء للمراجعة؟"),
      )
    )
      void write("requisition", { lines: [data] });
  }
  return (
    <main className="portal team" dir={ar ? "rtl" : "ltr"}>
      <header>
        <div>
          <small>
            {state.settings.company} · {actor.name}
          </small>
          <h1>{t("Purchasing desk", "مكتب المشتريات")}</h1>
        </div>
        {companies.length > 1 && (
          <select
            aria-label="Company"
            value={company}
            onChange={(e) => {
              sessionStorage.setItem("lubriflow-company", e.target.value);
              location.reload();
            }}
          >
            {companies.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
        )}
        <FieldEditor
          key={actor.id + ":" + company + ":" + actor.rights}
          actor={actor}
          records={state.records}
          revision={revision}
          initial={groupFilter}
          ar={ar}
          api={api}
          refresh={refresh}
        />
        <button onClick={() => refresh()}>{t("Refresh", "تحديث")}</button>
        <button
          onClick={async () => {
            await api("/auth/logout", {});
            location.reload();
          }}
        >
          {t("Sign out", "تسجيل الخروج")}
        </button>
      </header>
      <p role="status">{message}</p>
      <RecordAnswer records={state.records} query={query} ar={ar} />
      {actor.custom.includes("requisition") && (
        <section className="panel">
          <h2>{t("New requisition", "طلب شراء جديد")}</h2>
          <form onSubmit={create}>
            <label>
              {t("Item", "الصنف")}
              <select name="item" required>
                {state.items.map((x: Row) => (
                  <option key={x.id} value={x.id}>
                    {x.name} · {x.unit}
                  </option>
                ))}
              </select>
            </label>
            <label>
              {t("Quantity", "الكمية")}
              <input
                required
                name="qty"
                type="number"
                min="0.000001"
                step="any"
              />
            </label>
            <button disabled={busy}>
              {t("Submit request", "إرسال الطلب")}
            </button>
          </form>
        </section>
      )}
      <label>
        {t("Search visible records", "البحث في السجلات المتاحة")}
        <input
          placeholder={t(
            "Search or ask · Count pending requisitions",
            "ابحث أو اسأل · كم عدد طلبات الشراء",
          )}
          type="search"
          value={query}
          onChange={(e) => search(e.target.value)}
        />
      </label>
      <label>
        {t("Record type", "نوع السجل")}
        <select
          value={groupFilter}
          onChange={(e) => {
            choose(e.target.value);
            filter("");
          }}
        >
          <option value="">{t("All", "الكل")}</option>
          {Object.keys(state.records).map((k) => (
            <option key={k}>{k}</option>
          ))}
        </select>
      </label>
      <label>
        {t("Status", "الحالة")}
        <select value={status} onChange={(e) => filter(e.target.value)}>
          <option value="">{t("All", "الكل")}</option>
          {Array.from(
            new Set(
              Object.entries(state.records as Record<string, Row[]>)
                .filter(([k]) => !groupFilter || k === groupFilter)
                .flatMap(([, rows]) =>
                  rows.map((r) => r.status).filter(Boolean),
                ),
            ),
          ).map((k) => (
            <option key={k}>{k}</option>
          ))}
        </select>
      </label>
      {Object.entries(state.records as Record<string, Row[]>)
        .filter(([k]) => !groupFilter || groupFilter === k)
        .map(([k, records]): [string, Row[]] => [
          k,
          records.filter(
            (r) =>
              (!status || r.status === status) &&
              JSON.stringify(r).toLowerCase().includes(query.toLowerCase()),
          ),
        ])
        .map(([group, rows]) => (
          <section className="panel" key={group}>
            <h2>
              {group} · {rows.length}
            </h2>
            {actor.exports?.includes(group) && (
              <button
                onClick={() => exportGroup(group).catch((e) => say(e.message))}
              >
                {t("Export all permitted rows", "تصدير جميع السجلات المسموحة")}{" "}
                · CSV
              </button>
            )}
            <AmendmentForm
              group={group}
              rows={rows}
              actor={actor.id}
              can={(k) => actor.custom.includes(k)}
              ar={ar}
              busy={busy}
              save={write}
            />
            {rows.map((r, index) => (
              <details key={r.id || index}>
                <summary>
                  {[r.id, r.name, r.date, r.status]
                    .filter(Boolean)
                    .join(" · ") || group + " #" + (index + 1)}
                </summary>
                {Object.entries(r)
                  .filter(
                    ([k]) =>
                      !["entries", "lines", "id", "status", "date"].includes(k),
                  )
                  .map(([k, v]) => (
                    <p key={k}>
                      {k} · {String(v)}
                    </p>
                  ))}
                {r.entries?.map((entry: Row, i: number) => (
                  <p key={"entry" + i}>
                    {Object.entries(entry)
                      .map(([k, v]) => k + " " + v)
                      .join(" · ")}
                  </p>
                ))}
                {r.lines?.map((l: Row, i: number) => (
                  <p key={i}>
                    {l.item} · {l.qty} {l.unit}{" "}
                    {l.price != null && " × " + l.price}{" "}
                    {l.discount > 0 && " · Discount " + l.discount}
                  </p>
                ))}
                {group === "requisitions" &&
                  r.status === "Pending" &&
                  ["approvePR", "rejectPR"]
                    .filter((a) => actor.custom.includes(a))
                    .map((a) => (
                      <button
                        key={a}
                        disabled={busy}
                        onClick={() => {
                          const reason = prompt(
                            a +
                              " · " +
                              r.id +
                              " · " +
                              t("Decision reason", "سبب القرار"),
                          );
                          if (reason?.trim())
                            void write(a, { id: r.id, reason });
                        }}
                      >
                        {a === "approvePR"
                          ? t("Approve", "موافقة")
                          : t("Reject", "رفض")}
                      </button>
                    ))}
              </details>
            ))}
          </section>
        ))}
    </main>
  );
}
