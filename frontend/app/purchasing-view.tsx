"use client";
import { useState, type FormEvent } from "react";
import type { Row } from "./forms";

export default function PurchasingView({
  state,
  actor,
  api,
  refresh,
  revision,
  companies,
  company,
}: {
  state: Row;
  actor: Row;
  api: (p: string, b?: unknown) => Promise<any>;
  refresh: () => Promise<unknown>;
  revision: number;
  companies: Row[];
  company: string;
}) {
  const [busy, lock] = useState(false),
    [message, say] = useState(""),
    [query, search] = useState("");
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
          type="search"
          value={query}
          onChange={(e) => search(e.target.value)}
        />
      </label>
      {Object.entries(state.records as Record<string, Row[]>).map(
        ([group, rows]) => (
          <section className="panel" key={group}>
            <h2>
              {group} · {rows.length}
            </h2>
            {rows
              .filter((r) =>
                JSON.stringify(r).toLowerCase().includes(query.toLowerCase()),
              )
              .map((r) => (
                <details key={r.id}>
                  <summary>
                    {r.id} · {r.date} · {r.status}
                  </summary>
                  {Object.entries(r)
                    .filter(
                      ([k]) => !["lines", "id", "status", "date"].includes(k),
                    )
                    .map(([k, v]) => (
                      <p key={k}>
                        {k} · {String(v)}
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
        ),
      )}
    </main>
  );
}
