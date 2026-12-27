"use client";
import { useEffect, useState, useRef, type FormEvent } from "react";
import { useDialogFocus } from "./use-dialog-focus";
import type { Row } from "./forms";
import "./team.css";
import { tasks as agentActions } from "./workspace-actions";
import OperationsCentre from "./operations-centre";

type Api = (path: string, body?: unknown) => Promise<any>;
const entries = (data: Record<string, Row>) => Object.entries(data);
function options(data: Row[], label = "None") {
  return (
    <>
      <option value="">{label}</option>
      {data.map((x) => (
        <option key={x.id} value={x.id}>
          {x.name || x.id}
        </option>
      ))}
    </>
  );
}
function fields(e: FormEvent<HTMLFormElement>) {
  e.preventDefault();
  const f = new FormData(e.currentTarget);
  const data: Row = Object.fromEntries(f);
  for (const k of ["mentions", "actions", "fields", "modules"])
    data[k] = f.getAll(k);
  for (const k of ["due", "fromDay", "untilDay"]) if (!data[k]) delete data[k];
  if (f.has("scope")) {
    data.exports = f.getAll("exports");
    data.blockReports = f.getAll("blockReports");
    data.manualOnly = f
      .getAll("manualOnly")
      .filter((a) => data.actions.includes(a));
    data.hidden = {};
    for (const module of data.modules) {
      const excluded = f
        .getAll("hide." + module)
        .filter((k) => data.fields.includes(k));
      if (excluded.length) data.hidden[module] = excluded;
    }
    for (const k of Object.keys(data))
      if (k.startsWith("hide.")) delete data[k];
  }
  return data;
}
function thread(row: Row) {
  return row.messages.map((m: Row, i: number) => (
    <p className="team-msg" key={i}>
      <strong>{m.author}</strong> · {new Date(m.at).toLocaleString()} {m.status}
      <br />
      {m.text}
    </p>
  ));
}
function reply() {
  return (
    <textarea
      required
      maxLength={1500}
      name="note"
      placeholder="Write a message or explain this decision"
      aria-label="Message"
    />
  );
}
function tickets(data: Row, send: (body: Row) => void, external = false) {
  return entries(data.tickets).map(([id, t]) => (
    <details key={id}>
      <summary>
        {t.category} · {t.target || t.supplier} · {t.status} {t.due}
      </summary>
      {thread(t)}
      <form
        onSubmit={(e) =>
          send({ ...fields(e), id, action: external ? "contact" : "ticket" })
        }
      >
        {!external && (
          <label>
            Status
            <select name="status" defaultValue={t.status}>
              <option>Open</option>
              <option>In review</option>
              <option>Resolved</option>
            </select>
          </label>
        )}
        {reply()}
        <button>Send reply</button>
      </form>
    </details>
  ));
}

export function SupplierDesk({
  api,
  portal,
  refresh,
}: {
  api: Api;
  portal: Row;
  refresh: () => Promise<void>;
}) {
  const [data, set] = useState<Row>(),
    [msg, say] = useState(""),
    [busy, lock] = useState(false);
  const load = () =>
    api("/portal/service")
      .then(set)
      .catch((e) => say(e.message));
  useEffect(() => {
    void load();
  }, [portal.revision]);
  useEffect(() => {
    const timer = setInterval(async () => {
      if (document.hidden || busy || !data) return;
      try {
        const mark = await api("/portal/clock");
        if (mark.version !== data.version || mark.revision !== portal.revision)
          say("Updates available. Finish any edits, then refresh requests.");
      } catch {
        say("Refresh your session to reconnect.");
      }
    }, 15000);
    return () => clearInterval(timer);
  }, [data, portal.revision, busy]);
  async function send(body: Row, file = false) {
    if (busy) return;
    lock(true);
    try {
      await api(
        file ? "/portal/file" : "/portal/service",
        file ? body : { ...body, version: data?.version },
      );
      await load();
      if (file) await refresh();
      say("Submitted for review.");
    } catch (e) {
      say((e as Error).message);
    } finally {
      lock(false);
    }
  }
  return (
    <section className="panel team">
      <h2>Supplier service desk</h2>
      <p>
        {portal.orders.length} orders · {portal.invitations.length} quote
        invitations · {portal.submissions.length} invoice submissions
      </p>
      <button
        onClick={() => {
          void load();
          void refresh();
          say("");
        }}
      >
        Refresh requests
      </button>{" "}
      <span role="status">{msg}</span>
      {data && (
        <fieldset disabled={busy} key={data.version}>
          <details>
            <summary>Bank change verification</summary>
            <p>
              Request a call on the registered contact number. Never enter
              payment details here. This request cannot change banking records.
            </p>
            {data.callbacks.map((r: Row) => (
              <p key={r.created}>
                {r.created} · {r.status}
              </p>
            ))}
            <button
              disabled={data.callbacks.some((r: Row) =>
                ["Requested", "Verified"].includes(r.status),
              )}
              onClick={() => {
                if (confirm("Request a verification call?"))
                  void send({ action: "callback" });
              }}
            >
              Request callback
            </button>
          </details>
          <details>
            <summary>
              Account statement · {data.invoices.length} posted invoices
            </summary>
            {data.invoices.map((i: Row) => (
              <p key={i.id}>
                {i.date} · {i.number || i.id} · {i.currency} {i.amount} ·
                Outstanding {i.open} · {i.status}
                {i.payments.map((p: Row, n: number) => (
                  <span key={n}>
                    <br />
                    {p.date} · {i.currency} {p.amount} · {p.status} {p.reversed}
                  </span>
                ))}
              </p>
            ))}
          </details>
          {data.summaries.map((s: Row) => (
            <details key={s.at}>
              <summary>Contract · {s.title}</summary>
              <p>{s.text}</p>
            </details>
          ))}
          <details>
            <summary>New request or delivery proposal</summary>
            <form onSubmit={(e) => send({ ...fields(e), action: "contact" })}>
              <label>
                Request type
                <select name="category">
                  {[
                    "Question",
                    "Delivery",
                    "Dispute",
                    "Onboarding",
                    "Profile correction",
                    "Invoice",
                  ].map((x) => (
                    <option key={x}>{x}</option>
                  ))}
                </select>
              </label>
              <label>
                Purchase order
                <select name="target">
                  {options(portal.orders, "General request")}
                </select>
              </label>
              <label>
                Proposed arrival
                <input type="date" name="due" />
              </label>
              <p>
                Do not include bank details or passwords. Delivery dates require
                buyer review.
              </p>
              {reply()}
              <button>Submit request</button>
            </form>
          </details>
          {tickets(data, send, true)}
          {portal.submissions.length > 0 && (
            <details>
              <summary>
                Attach invoice evidence · {data.files.length} files
              </summary>
              {data.files.map((f: Row) => (
                <p key={f.id}>
                  {f.target} · {f.name}
                </p>
              ))}
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  const f = new FormData(e.currentTarget);
                  f.set("revision", String(portal.revision));
                  void send(f, true);
                }}
              >
                <label>
                  Invoice
                  <select required name="target">
                    {portal.submissions.map((s: Row) => (
                      <option key={s.id} value={s.id}>
                        {s.number}
                      </option>
                    ))}
                  </select>
                </label>
                <input
                  type="file"
                  name="file"
                  required
                  accept="application/pdf,image/png,image/jpeg"
                />
                <button>Upload evidence</button>
              </form>
            </details>
          )}
        </fieldset>
      )}
    </section>
  );
}

type Props = {
  revision: number;
  refresh: () => Promise<void>;
  api: Api;
  actor: Row;
  state: Row;
  initial: Row;
  close: () => void;
  open: (r: Row) => void;
  run: (task?: string) => void;
  updated: () => void;
};
export function TeamCentre({
  revision,
  refresh,
  api,
  actor,
  state,
  initial,
  close,
  open,
  run,
  updated,
}: Props) {
  const ref = useDialogFocus(true);
  const [data, set] = useState<Row>(),
    [tab, view] = useState(initial.id ? "Tasks" : "Inbox"),
    [msg, say] = useState(""),
    [busy, lock] = useState(false),
    [query, filter] = useState(""),
    [base, choose] = useState("buyer"),
    [edit, select] = useState(""),
    [target, pick] = useState(initial),
    [changed, warn] = useState(false);
  const guard = useRef(false);
  const [jobPage, changePage] = useState(0);
  const ar = state.settings.language === "ar";
  const admin = actor.role === "admin";
  const load = () =>
    api("/team?page=" + jobPage)
      .then((v) => {
        set(v);
        warn(false);
      })
      .catch((e) => say(e.message));
  useEffect(() => {
    void load();
  }, [jobPage]);
  useEffect(() => {
    const check = async () => {
      if (document.hidden || guard.current) return;
      try {
        const v = await api("/team/clock");
        if (v.version !== data?.version) {
          if (
            (tab === "Inbox" || tab === "Tasks") &&
            !ref.current?.querySelector("form:focus-within,details[open]") &&
            !target.id
          )
            void load();
          else warn(true);
        }
        if (
          tab === "Agents" &&
          v.version === data?.version &&
          !ref.current?.querySelector("form:focus-within")
        )
          void load();
      } catch {
        say("Connection interrupted. Refresh to reconnect.");
      }
    };
    const poll = setInterval(check, 6000);
    window.addEventListener("lf-update", check);
    return () => {
      clearInterval(poll);
      window.removeEventListener("lf-update", check);
    };
  }, [data?.version, tab, jobPage, target.id]);
  async function send(body: Row) {
    if (guard.current) return;
    guard.current = true;
    lock(true);
    try {
      const saved = await api("/team", { ...body, version: data?.version });
      await load();
      say(
        saved.pending
          ? "Waiting for another administrator to review."
          : ar
            ? "تم الحفظ"
            : "Saved.",
      );
      select("");
      updated();
      if (body.action === "task") {
        pick({});
        view("Tasks");
      }
    } catch (e) {
      say((e as Error).message);
    } finally {
      guard.current = false;
      lock(false);
    }
  }
  const people: Row[] = data?.people || [];
  const person = (id: string) =>
    people.find((x) => x.id === id)?.name || "Unassigned";
  const departments = entries(data?.departments || {}).map(([id, x]) => ({
    id,
    name: x.name,
  }));
  const policies = entries(data?.policies || {}).map(([id, x]) => ({
    ...x,
    id,
    name: x.name,
    base: x.base,
  }));
  const search = (s: string) =>
    s.toLowerCase().includes(query.trim().toLowerCase());
  function tree(manager: string): React.ReactNode {
    const list = people.filter(
      (x) =>
        (people.some((p) => p.id === x.manager) ? x.manager : "") === manager,
    );
    return list.length ? (
      <ul>
        {list.map((p) => (
          <li key={p.id}>
            <strong>{p.name}</strong> · {p.title || p.role} ·{" "}
            {data?.departments[p.department]?.name}
            {tree(p.id)}
          </li>
        ))}
      </ul>
    ) : null;
  }
  const tasks: Row[] =
    data?.tasks.filter(
      (t: Row) =>
        (tab === "Tasks" || (t.mine && !t.snoozed)) &&
        search(
          [t.target, t.status, person(t.owner), t.messages[0].text].join(" "),
        ),
    ) || [];
  return (
    <div className="team-shade">
      <section
        ref={ref}
        className="team team-desk"
        role="dialog"
        aria-modal="true"
        aria-label="Team centre"
        tabIndex={-1}
      >
        <header>
          <div>
            <small>{state.settings.company}</small>
            <h2>{ar ? "مركز الفريق" : "Team centre"}</h2>
          </div>
          <button onClick={close}>{ar ? "إغلاق" : "Close"}</button>
        </header>
        <div className="team-tabs">
          {[
            "Inbox",
            "Tasks",
            "Directory",
            "Hierarchy",
            ...(admin ? ["Departments", "Roles", "Reviews", "Activity"] : []),
            ...(["admin", "finance", "buyer"].includes(actor.role)
              ? ["Supplier requests"]
              : []),
            "Agents",
          ].map((t) => (
            <button
              key={t}
              aria-pressed={t === tab}
              onClick={() => {
                view(t);
                filter("");
                select("");
                say("");
              }}
            >
              {ar
                ? (
                    {
                      Inbox: "الوارد",
                      Tasks: "المهام",
                      Directory: "الموظفون",
                      Hierarchy: "الهيكل التنظيمي",
                      Departments: "الأقسام",
                      Roles: "الأدوار",
                      Reviews: "المراجعات",
                      Activity: "النشاط",
                      "Supplier requests": "طلبات الموردين",
                      Agents: "الوكلاء",
                    } as Record<string, string>
                  )[t]
                : t}
            </button>
          ))}
        </div>
        <p role="status">
          {msg} {changed && "New activity available. Refresh before saving."}{" "}
          <button onClick={() => void load()}>
            {ar ? "تحديث" : "Refresh"}
          </button>
        </p>
        {data && (
          <fieldset disabled={busy} key={data.version}>
            {["Directory", "Tasks", "Inbox", "Agents"].includes(tab) && (
              <input
                type="search"
                placeholder={ar ? "بحث…" : "Search this view…"}
                aria-label="Search team"
                value={query}
                onChange={(e) => filter(e.target.value)}
              />
            )}
            {tab === "Hierarchy" && (
              <>
                <h3>{ar ? "التسلسل الإداري" : "Reporting lines"}</h3>
                {tree("")}
              </>
            )}
            {tab === "Departments" &&
              [["", {}], ...entries(data.departments)].map(([id, x]: any) => (
                <form
                  key={id}
                  onSubmit={(e) =>
                    send({ ...fields(e), action: "department", id })
                  }
                >
                  <label>
                    {ar ? "القسم" : "Department"}
                    <input name="name" required defaultValue={x.name} />
                  </label>
                  <label>
                    Parent
                    <select name="parent" defaultValue={x.parent}>
                      {options(
                        departments.filter((d) => d.id !== id),
                        "Top level",
                      )}
                    </select>
                  </label>
                  <button>
                    {ar
                      ? id
                        ? "تحديث القسم"
                        : "إنشاء قسم"
                      : id
                        ? "Update department"
                        : "Create department"}
                  </button>
                </form>
              ))}
            {tab === "Directory" &&
              people
                .filter((p) =>
                  search(
                    [
                      p.name,
                      p.title,
                      p.role,
                      data.departments[p.department]?.name,
                    ].join(" "),
                  ),
                )
                .map((p) => (
                  <details key={p.id}>
                    <summary>
                      {p.name} · {p.title || p.role} ·{" "}
                      {data.departments[p.department]?.name || "No department"}
                    </summary>
                    <p>
                      Reports to {person(p.manager)} · {p.role}
                    </p>
                    {admin && (
                      <form
                        onSubmit={(e) =>
                          send({ ...fields(e), action: "person", id: p.id })
                        }
                      >
                        <label>
                          {ar ? "المسمى الوظيفي" : "Job title"}
                          <input name="title" defaultValue={p.title} />
                        </label>
                        {(
                          [
                            ["department", "Department", departments],
                            [
                              "manager",
                              "Manager",
                              people.filter((x) => x.id !== p.id),
                            ],
                            ["branch", "Branch", state.branches],
                            ["warehouse", "Warehouse", state.warehouses],
                            [
                              "policy",
                              "Custom role",
                              policies.filter((x) => x.base === p.role),
                            ],
                          ] as [string, string, Row[]][]
                        ).map(([k, label, items]) => (
                          <label key={k}>
                            {ar
                              ? (
                                  {
                                    Department: "القسم",
                                    Manager: "المدير",
                                    Branch: "الفرع",
                                    Warehouse: "المستودع",
                                    "Custom role": "دور مخصص",
                                  } as Record<string, string>
                                )[label]
                              : label}
                            <select name={k} defaultValue={p[k]}>
                              {options(
                                items,
                                k === "policy" ? "Standard role" : "None",
                              )}
                            </select>
                          </label>
                        ))}
                        <label>
                          Order approval ceiling ({state.settings.currency})
                          <input
                            name="ceiling"
                            type="number"
                            min="0"
                            step="any"
                            defaultValue={p.ceiling}
                            placeholder="Use existing limits"
                          />
                        </label>
                        <label>
                          <input
                            type="checkbox"
                            name="managerReview"
                            value="true"
                            defaultChecked={p.managerReview}
                          />{" "}
                          Require this manager for requisition decisions
                        </label>
                        <label>
                          <input
                            type="checkbox"
                            name="departmentOnly"
                            value="true"
                            defaultChecked={p.departmentOnly}
                          />{" "}
                          Restrict team directory and follow-ups to this
                          department
                        </label>
                        <label>
                          {ar ? "بديل الإجازة" : "Vacation cover"}
                          <select name="deputy" defaultValue={p.deputy}>
                            {options(
                              people.filter(
                                (x) => x.id !== p.id && x.role === p.role,
                              ),
                            )}
                          </select>
                        </label>
                        <label>
                          {ar ? "تاريخ البدء" : "Cover starts"}
                          <input
                            name="fromDay"
                            type="date"
                            defaultValue={p.fromDay}
                          />
                        </label>
                        <label>
                          {ar ? "تاريخ الانتهاء" : "Cover ends"}
                          <input
                            name="untilDay"
                            type="date"
                            defaultValue={p.untilDay}
                          />
                        </label>
                        <p>
                          Cover applies to follow-ups for up to 90 days.
                          Approval and payment permissions stay with the
                          original employee.
                        </p>
                        <button>{ar ? "حفظ الملف" : "Save profile"}</button>
                      </form>
                    )}
                  </details>
                ))}
            {tab === "Roles" && (
              <>
                <p>
                  Choose permitted workspace actions within a standard role.
                  Standard access retains existing read permissions. Restricted
                  views show selected records within the base role. Conversion
                  and award also require order creation.
                </p>
                <label>
                  Edit role
                  <select
                    value={edit}
                    onChange={(e) => {
                      select(e.target.value);
                      choose(data.policies[e.target.value]?.base || "buyer");
                    }}
                  >
                    {options(policies, "New role")}
                  </select>
                </label>
                <form
                  key={edit + base}
                  onSubmit={(e) =>
                    send({ ...fields(e), action: "policy", base, id: edit })
                  }
                >
                  <label>
                    {ar ? "اسم الدور" : "Role name"}
                    <input
                      name="name"
                      defaultValue={data.policies[edit]?.name}
                      required
                    />
                  </label>
                  <label>
                    {ar ? "الدور الأساسي" : "Standard role"}
                    <select
                      value={base}
                      disabled={!!edit}
                      onChange={(e) => choose(e.target.value)}
                    >
                      {Object.keys(data.choices).map((k) => (
                        <option key={k}>{k}</option>
                      ))}
                    </select>
                  </label>
                  <label>
                    Record visibility
                    <select
                      name="scope"
                      defaultValue={data.policies[edit]?.scope || "standard"}
                    >
                      <option value="standard">Standard role workspace</option>
                      <option value="company">
                        Company · selected records
                      </option>
                      <option value="branch">
                        One branch · tagged records
                      </option>
                      <option value="warehouse">
                        One warehouse · tagged records
                      </option>
                      <option value="own">Private desk · my records</option>
                      <option value="department">
                        Private desk · my department
                      </option>
                    </select>
                  </label>
                  <p>
                    <label>
                      Branch or warehouse ID for location views
                      <input
                        name="location"
                        maxLength={100}
                        defaultValue={data.policies[edit]?.location}
                        placeholder="WH-MAIN"
                      />
                    </label>
                    Location views include only records explicitly tagged with
                    the matching ID. For private access select record types and
                    optional fields. IDs, dates and status are always shown.
                    Private views support requisition entry and decisions, own
                    quantity corrections, draft order dates and pending bill
                    dates. Decisions require lines and amounts.
                  </p>
                  <div className="team-rights">
                    {data.recordTypes.map((k: string) => (
                      <label key={k}>
                        <input
                          name="modules"
                          type="checkbox"
                          value={k}
                          defaultChecked={data.policies[
                            edit
                          ]?.modules?.includes(k)}
                        />
                        {k}
                      </label>
                    ))}
                  </div>
                  <div className="team-rights">
                    {data.fieldGroups.map((k: string) => (
                      <label key={k}>
                        <input
                          name="fields"
                          type="checkbox"
                          value={k}
                          defaultChecked={data.policies[edit]?.fields?.includes(
                            k,
                          )}
                        />
                        {k}
                      </label>
                    ))}
                  </div>
                  <details>
                    <summary>Hide fields for individual record types</summary>
                    <p>
                      Checked fields are hidden even when enabled above. This
                      only applies to private views.
                    </p>
                    {data.recordTypes.map((m: string) => (
                      <details key={m}>
                        <summary>{m}</summary>
                        <div className="team-rights">
                          {data.fieldGroups.map((k: string) => (
                            <label key={k}>
                              <input
                                type="checkbox"
                                name={"hide." + m}
                                value={k}
                                defaultChecked={data.policies[edit]?.hidden?.[
                                  m
                                ]?.includes(k)}
                              />
                              {k}
                            </label>
                          ))}
                        </div>
                      </details>
                    ))}
                  </details>
                  <label>
                    <input
                      type="checkbox"
                      name="automate"
                      defaultChecked={data.policies[edit]?.automate}
                    />{" "}
                    Allow confirmed workflows with the selected actions (private
                    views support selected field edits only)
                  </label>
                  <div className="team-rights">
                    {data.choices[base].map((a: string) => (
                      <label key={a}>
                        <input
                          type="checkbox"
                          name="actions"
                          value={a}
                          defaultChecked={data.policies[edit]?.actions.includes(
                            a,
                          )}
                        />
                        {a.replace(/([A-Z])/g, " $1")}
                        {data.editRequirements?.[a] && (
                          <small> · {data.editRequirements[a]}</small>
                        )}
                      </label>
                    ))}
                  </div>
                  <details>
                    <summary>Reports and CSV exports</summary>
                    <p>
                      Block selected report pages in the standard workspace.
                      Private views already exclude these reports.
                    </p>
                    <div className="team-rights">
                      {data.reportTypes.map((k: string) => (
                        <label key={k}>
                          <input
                            type="checkbox"
                            name="blockReports"
                            value={k}
                            defaultChecked={data.policies[
                              edit
                            ]?.blockReports?.includes(k)}
                          />
                          Block {k}
                        </label>
                      ))}
                    </div>
                    <p>
                      Allow CSV downloads individually. Private views can export
                      only selected record types. Financial report downloads
                      require standard finance access.
                    </p>
                    <div className="team-rights">
                      {[
                        ...(base === "finance" ? data.reportExports : []),
                        ...data.recordTypes,
                      ].map((k: string) => (
                        <label key={k}>
                          <input
                            type="checkbox"
                            name="exports"
                            value={k}
                            defaultChecked={data.policies[
                              edit
                            ]?.exports?.includes(k)}
                          />
                          Export {k}
                        </label>
                      ))}
                    </div>
                  </details>
                  <details>
                    <summary>Manual-only actions</summary>
                    <p>
                      Keep these permissions for staff while blocking their use
                      in confirmed workflows and daily checks. Select the action
                      above as well.
                    </p>
                    <div className="team-rights">
                      {data.choices[base].map((a: string) => (
                        <label key={a}>
                          <input
                            type="checkbox"
                            name="manualOnly"
                            value={a}
                            defaultChecked={data.policies[
                              edit
                            ]?.manualOnly?.includes(a)}
                          />
                          {a.replace(/([A-Z])/g, " $1")}
                          {data.editRequirements?.[a] && (
                            <small> · {data.editRequirements[a]}</small>
                          )}
                        </label>
                      ))}
                    </div>
                  </details>
                  <button>{ar ? "حفظ الدور" : "Save role"}</button>
                </form>
              </>
            )}
            {admin && tab === "Reviews" && (
              <>
                <p>
                  With two active administrators, profile and role changes
                  require a second administrator within 48 hours.
                </p>
                {entries(data.proposals).map(([id, x]) => (
                  <details key={id}>
                    <summary>
                      {person(x.maker)} · {x.command.action} ·{" "}
                      {x.command.name || person(x.command.id)} · {x.status}
                    </summary>
                    <p>
                      {x.created} · {x.reason}
                    </p>
                    {Object.keys(x.command)
                      .filter(
                        (k) =>
                          !["action", "id", "version"].includes(k) &&
                          JSON.stringify(x.previous[k] ?? "") !==
                            JSON.stringify(x.command[k]) &&
                          (x.previous[k] !== undefined ||
                            String(x.command[k] || "")),
                      )
                      .map((k) => (
                        <p key={k}>
                          {k} · {String(x.previous[k] ?? "—")} →{" "}
                          {String(x.command[k] ?? "—")}
                        </p>
                      ))}
                    {x.status === "Pending" && (
                      <form
                        onSubmit={(e) =>
                          send({ ...fields(e), action: "decision", id })
                        }
                      >
                        <select
                          required
                          aria-label="Review decision"
                          name="status"
                        >
                          {x.maker === actor.id ? (
                            <option>Withdrawn</option>
                          ) : (
                            <>
                              <option value="">Choose a decision</option>
                              <option>Approved</option>
                              <option>Rejected</option>
                            </>
                          )}
                        </select>
                        {reply()}
                        <button>
                          {ar ? "تسجيل القرار" : "Record decision"}
                        </button>
                      </form>
                    )}
                  </details>
                ))}
              </>
            )}
            {tab === "Supplier requests" &&
              entries(data.checks).map(([id, x]) => (
                <details key={id}>
                  <summary>
                    Bank callback · {x.supplier} · {x.status}
                  </summary>
                  <p>
                    Verify independently using an established supplier contact.
                    Record only the external case reference. This does not
                    change payment instructions.
                  </p>
                  {x.events.map((event: Row) => (
                    <p key={event.at}>
                      {person(event.by)} · {event.status} · {event.reference}
                    </p>
                  ))}
                  {["Requested", "Verified"].includes(x.status) &&
                    x.verifier !== actor.id && (
                      <form
                        onSubmit={(e) =>
                          send({ ...fields(e), id, action: "callback" })
                        }
                      >
                        <label>
                          Case reference
                          <input required name="note" placeholder="CASE-123" />
                        </label>
                        <select
                          aria-label="Callback decision"
                          name="status"
                          required
                        >
                          <option value="">Choose</option>
                          <option>
                            {x.status === "Requested" ? "Verified" : "Reviewed"}
                          </option>
                          <option>Declined</option>
                        </select>
                        <button>
                          {ar ? "تسجيل التحقق" : "Record verification"}
                        </button>
                      </form>
                    )}
                </details>
              ))}
            {tab === "Activity" &&
              data.activity.map((x: Row) => (
                <p key={x.version}>
                  {new Date(x.at).toLocaleString()} · {person(x.actor)} ·{" "}
                  {x.action} · {x.target}
                </p>
              ))}
            {admin && tab === "Supplier requests" && (
              <details>
                <summary>
                  {ar
                    ? "إدارة ملخصات عقود الموردين"
                    : "Manage supplier contract summaries"}
                </summary>
                <p>
                  Only the public title and summary will be shared. Internal
                  contract terms remain private.
                </p>
                <form
                  onSubmit={(e) => {
                    const values = fields(e);
                    const name = state.suppliers.find(
                      (x: Row) => x.id === values.owner,
                    )?.name;
                    if (confirm("Share this summary with " + name + "?"))
                      void send({ ...values, action: "publish" });
                  }}
                >
                  <label>
                    {ar ? "المورد" : "Supplier"}
                    <select required name="owner">
                      {options(state.suppliers)}
                    </select>
                  </label>
                  <label>
                    {ar ? "العقد" : "Contract"}
                    <select required name="target">
                      {options(state.contracts.filter((x: Row) => x.active))}
                    </select>
                  </label>
                  <label>
                    {ar ? "العنوان المنشور" : "Public title"}
                    <input maxLength={100} name="name" required />
                  </label>
                  <textarea
                    name="note"
                    required
                    maxLength={1500}
                    placeholder="Supplier-visible summary"
                    aria-label="Public contract summary"
                  />
                  <button>{ar ? "مشاركة الملخص" : "Share summary"}</button>
                </form>
                {entries(data.shared)
                  .filter(([, x]) => x.active)
                  .map(([id, x]) => (
                    <p key={id}>
                      {x.supplier} · {x.title}{" "}
                      <button
                        onClick={() => {
                          if (confirm("Withdraw this summary?"))
                            void send({ action: "withdraw", id });
                        }}
                      >
                        {ar ? "سحب" : "Withdraw"}
                      </button>
                    </p>
                  ))}
              </details>
            )}
            {tab === "Supplier requests" &&
              (entries(data.tickets).length ? (
                tickets(data, send)
              ) : (
                <p>
                  {ar ? "لا توجد طلبات من الموردين." : "No supplier requests."}
                </p>
              ))}
            {tab === "Inbox" && (
              <button
                onClick={() =>
                  send({
                    action: "preferences",
                    muted: !data.muted,
                    reminders: data.reminders,
                  })
                }
              >
                {data.muted ? "Show unread count" : "Mute unread count"}
              </button>
            )}
            {tab === "Inbox" && (
              <label>
                {ar ? "التنبيهات غير المقروءة" : "Unread alerts"}
                <select
                  value={data.reminders}
                  onChange={(e) =>
                    send({
                      action: "preferences",
                      muted: data.muted,
                      reminders: e.target.value,
                    })
                  }
                >
                  <option value="all">All updates</option>
                  <option value="priority">Mentions and overdue tasks</option>
                </select>
              </label>
            )}
            {tab === "Tasks" && target.id && (
              <form
                onSubmit={(e) =>
                  send({
                    ...fields(e),
                    action: "task",
                    target: target.id,
                    collection: target._collection,
                  })
                }
              >
                <h3>Assign follow-up · {target.id}</h3>
                <label>
                  {ar ? "الموظف المسؤول" : "Responsible employee"}
                  <select required name="owner">
                    {options(people)}
                  </select>
                </label>
                <label>
                  {ar ? "تاريخ الاستحقاق" : "Due date"}
                  <input type="date" name="due" />
                </label>
                <label>
                  {ar ? "الإشارة إلى الزملاء" : "Mention colleagues"}
                  <select multiple name="mentions">
                    {people.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.name}
                      </option>
                    ))}
                  </select>
                </label>
                {reply()}
                <button>{ar ? "إسناد المهمة" : "Assign task"}</button>
              </form>
            )}
            {["Inbox", "Tasks"].includes(tab) && (
              <>
                {!tasks.length && (
                  <p>No matching tasks. Open a document to assign work.</p>
                )}
                {tasks.map((t) => (
                  <details key={t.id}>
                    <summary>
                      {t.unread ? "● " : ""}
                      {t.target} · {person(t.owner)}{" "}
                      {t.cover && " · Cover " + person(t.cover)}{" "}
                      {t.escalated.length > 0 &&
                        " · Escalated to " +
                          t.escalated.map(person).join(", ")}{" "}
                      · {t.status} {t.due} {t.overdue ? " · Overdue" : ""}
                    </summary>
                    {state[t.collection]?.some?.(
                      (x: Row) => x.id === t.target,
                    ) && (
                      <button
                        onClick={() =>
                          open({
                            ...state[t.collection].find(
                              (x: Row) => x.id === t.target,
                            ),
                            _collection: t.collection,
                          })
                        }
                      >
                        {ar ? "فتح المستند" : "Open document"}
                      </button>
                    )}
                    {thread(t)}
                    {t.unread && (
                      <button
                        onClick={() => send({ id: t.id, action: "seen" })}
                      >
                        {ar ? "تحديد كمقروء" : "Mark read"}
                      </button>
                    )}
                    {!t.overdue && (
                      <button
                        onClick={() => send({ id: t.id, action: "snooze" })}
                      >
                        {ar ? "تأجيل إلى الغد" : "Snooze until tomorrow"}
                      </button>
                    )}
                    <form
                      onSubmit={(e) => {
                        const b = fields(e);
                        void send({
                          ...b,
                          action: b.status ? "status" : "reply",
                          id: t.id,
                        });
                      }}
                    >
                      {(admin ||
                        t.owner === actor.id ||
                        t.cover === actor.id) && (
                        <label>
                          {ar ? "القرار" : "Decision"}
                          <select name="status">
                            <option value="">Reply only</option>
                            <option>Open</option>
                            <option>In progress</option>
                            <option>Done</option>
                          </select>
                        </label>
                      )}
                      {reply()}
                      <button>{ar ? "حفظ الرد" : "Save reply"}</button>
                    </form>
                    {(admin || t.author === actor.id) && (
                      <form
                        onSubmit={(e) =>
                          send({ ...fields(e), action: "assign", id: t.id })
                        }
                      >
                        <label>
                          {ar ? "إعادة الإسناد إلى" : "Reassign to"}
                          <select required name="owner">
                            {options(people)}
                          </select>
                        </label>
                        <input
                          type="date"
                          name="due"
                          aria-label="New deadline"
                        />
                        {reply()}
                        <button>{ar ? "إعادة الإسناد" : "Reassign"}</button>
                      </form>
                    )}
                  </details>
                ))}
              </>
            )}
            {(tab === "Agents" || tab === "Inbox") && (
              <OperationsCentre
                api={api}
                revision={revision}
                refresh={refresh}
                detail={open}
                role={actor.role}
                ar={state.settings.language === "ar"}
              />
            )}
            {tab === "Agents" && (
              <>
                <h3>
                  {data.online ? "Worker online" : "No recent worker heartbeat"}
                </h3>
                <p>
                  {data.pulse && new Date(data.pulse).toLocaleString()} ·{" "}
                  {admin ? "Company" : "Personal"} delegated jobs · Page{" "}
                  {jobPage + 1}, active first
                </p>
                <div className="team-tabs">
                  <button
                    disabled={!jobPage}
                    onClick={() => changePage(jobPage - 1)}
                  >
                    {ar ? "الأعمال السابقة" : "Previous jobs"}
                  </button>
                  <button
                    disabled={!data.moreJobs}
                    onClick={() => changePage(jobPage + 1)}
                  >
                    {ar ? "الأعمال التالية" : "Next jobs"}
                  </button>
                </div>
                {actor.automate && (
                  <>
                    <button onClick={() => run()}>
                      {ar ? "تخطيط عمل جديد" : "Plan new work"}
                    </button>
                    <details>
                      <summary>
                        {ar
                          ? "سير العمل المتاح · معاينة قبل التأكيد"
                          : "Available workflows · preview before confirmation"}
                      </summary>
                      <div className="team-tabs">
                        {agentActions
                          .filter(
                            ([key, en, ar, roles, hint]) =>
                              roles.split(" ").includes(actor.role) &&
                              search(en + " " + hint),
                          )
                          .map(([key, en, ar]) => (
                            <button key={key} onClick={() => run(key)}>
                              {state.settings.language === "ar" ? ar : en}
                            </button>
                          ))}
                      </div>
                    </details>
                  </>
                )}
                {data.jobs
                  .filter((j: Row) =>
                    search([j.id, j.goal, j.status, person(j.owner)].join(" ")),
                  )
                  .map((j: Row) => (
                    <details key={j.id}>
                      <summary>
                        {j.goal} · {j.status} · {person(j.owner)}
                      </summary>
                      <p>
                        {j.id} · {j.confirmedAt} · {j.reason}{" "}
                        {j.recovery?.recommendation} {j.stepCount} steps{" "}
                        {j.records?.join(", ")}
                        {j.scope?.map((s: Row, n: number) => (
                          <span key={n}>
                            <br />
                            {s.task} · {s.action} · {s.references?.join(", ")}
                          </span>
                        ))}
                      </p>
                      {j.recovery && j.owner === actor.id && !actor.custom && (
                        <button
                          onClick={() =>
                            run(
                              (
                                {
                                  orders: "purchase",
                                  forecast: "forecast",
                                  replenish: "replenish",
                                  submit: "submit",
                                  invite: "rfqDraft",
                                  chase: "followups",
                                  rfqSend: "rfqSend",
                                } as Record<string, string>
                              )[j.goal],
                            )
                          }
                        >
                          {ar ? "بدء مراجعة جديدة" : "Start fresh review"}
                        </button>
                      )}
                      {admin && (
                        <button
                          onClick={() => {
                            pick({ id: j.id, _collection: "jobs" });
                            view("Tasks");
                          }}
                        >
                          {ar ? "إسناد المراجعة" : "Assign review"}
                        </button>
                      )}
                      {admin &&
                        ["Queued", "Waiting for approval"].includes(
                          j.status,
                        ) && (
                          <form
                            onSubmit={(e) => {
                              const b = fields(e);
                              if (
                                confirm(
                                  "Cancel pending work? Completed steps will be retained.",
                                )
                              )
                                void send({ ...b, id: j.id, action: "cancel" });
                            }}
                          >
                            {reply()}
                            <button>
                              {ar
                                ? "إلغاء العمل المعلق"
                                : "Cancel pending work"}
                            </button>
                          </form>
                        )}
                    </details>
                  ))}
              </>
            )}
          </fieldset>
        )}
      </section>
    </div>
  );
}
