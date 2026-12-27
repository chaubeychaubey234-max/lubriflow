import type { Row } from "./forms";
import { useState } from "react";

const changes: Record<string, [string, string, string, string]> = {
  requisitions: [
    "adjustRequest",
    "Pending",
    "Change my requested quantity",
    "تعديل الكمية المطلوبة",
  ],
  orders: [
    "reschedulePO",
    "Draft",
    "Change draft delivery date",
    "تعديل تاريخ التسليم",
  ],
  invoices: [
    "changeBillDue",
    "Pending match",
    "Change bill due date",
    "تعديل تاريخ استحقاق الفاتورة",
  ],
};
export default function AmendmentForm({
  group,
  rows,
  can,
  actor,
  save,
  ar,
  busy,
}: {
  group: string;
  rows: Row[];
  actor: string;
  can: (key: string) => boolean;
  save: (key: string, data: Row) => unknown;
  ar: boolean;
  busy: boolean;
}) {
  const [selected, pick] = useState("");
  const config = changes[group];
  if (!config || !can(config[0])) return null;
  const [key, status, en, arabic] = config;
  const quantity = key === "adjustRequest";
  const eligible = rows.filter(
    (r) =>
      r.status === status &&
      (!quantity ||
        ((!r.createdBy || r.createdBy === actor) &&
          r.lines?.some((l: Row) => !l.entryUnit))),
  );
  if (!eligible.length) return null;
  const row = eligible.find((r) => r.id === selected);
  const t = (a: string, b: string) => (ar ? b : a);
  return (
    <details className="lf-review">
      <summary>{t(en, arabic)}</summary>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          if (!row || busy) return;
          const data = Object.fromEntries(new FormData(e.currentTarget));
          if (
            confirm(
              t("Confirm change", "تأكيد التعديل") +
                " · " +
                row.id +
                " · " +
                (data.item || row.due) +
                " → " +
                (data.qty || data.due) +
                "\n" +
                data.reason,
            )
          ) {
            void save(key, { ...data, id: row.id });
            pick("");
          }
        }}
      >
        <label>
          {t("Document", "المستند")}
          <select
            value={selected}
            required
            onChange={(e) => pick(e.target.value)}
          >
            <option value="">{t("Choose a record", "اختر المستند")}</option>
            {eligible.map((r) => (
              <option key={r.id} value={r.id}>
                {r.id} · {r.due || r.date}
              </option>
            ))}
          </select>
        </label>
        {row && (
          <fieldset key={row.id} disabled={busy}>
            {quantity ? (
              <>
                <label>
                  {t("Item and current quantity", "الصنف والكمية الحالية")}
                  <select name="item" required>
                    {row.lines
                      .filter((l: Row) => !l.entryUnit)
                      .map((l: Row) => (
                        <option key={l.item} value={l.item}>
                          {l.item} · {l.qty}
                        </option>
                      ))}
                  </select>
                </label>
                <label>
                  {t("New quantity", "الكمية الجديدة")}
                  <input
                    type="number"
                    min="0.000001"
                    step="0.000001"
                    name="qty"
                    required
                  />
                </label>
              </>
            ) : (
              <label>
                {t("New date", "التاريخ الجديد")}
                <input type="date" name="due" defaultValue={row.due} required />
              </label>
            )}
            <label>
              {t("Reason", "السبب")}
              <input name="reason" maxLength={180} required />
            </label>
            <button>{t("Review change", "مراجعة التعديل")}</button>
          </fieldset>
        )}
      </form>
    </details>
  );
}
