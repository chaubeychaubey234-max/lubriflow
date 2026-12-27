import { StockPicker, QuotationInbox, JobControls } from "./agent-review";
import { InvoiceEvidence } from "./invoice-checks";
import CashReview from "./cash-review";
import { procurementExamples } from "./agent-examples";
import { useOrderHistory } from "./use-order-history";
import { useState, useEffect, useMemo } from "react";
import { useDialogFocus } from "./use-dialog-focus";
import type { Row } from "./forms";
import RecordAnswer from "./record-answer";

import {
  Sparkles,
  ArrowUpRight,
  Search,
  X,
  Check,
  Play,
  FilePlus2,
  ChartColumn,
  ArrowRight,
  CircleHelp,
} from "lucide-react";
import {
  choices,
  exceptions,
  rank,
  prefill,
  interpret,
  type Choice,
  type Launch,
} from "./workspace-actions";
import { pages, localDate } from "./forms";
import { ready, suggestActions } from "./local-planner";
import { arabicLabel } from "./arabic";
type Props = {
  manualOnly?: string[];
  workflowAllowed: boolean;
  revision: number;
  download: (name: string, rows: Row[]) => void;
  scope: string;
  page: string;
  launch: Launch | null;
  can: (key: string) => boolean;
  title: (key: string, fallback: string) => string;
  navigate: (key: string) => void;
  create: (key: string, data: Row) => void;
  detail: (row: Row) => void;
  api: (path: string, body?: unknown) => Promise<Row>;
  refresh: () => Promise<unknown>;
  role: string;
  state: Row;
  ar: boolean;
  reviewInvoice: (fields: Row) => void;
};

export default function AssistPanel({
  manualOnly = [],
  workflowAllowed,
  api,
  refresh,
  role,
  state,
  ar,
  reviewInvoice,
  revision,
  download,
  scope,
  page,
  launch,
  can,
  title,
  navigate,
  create,
  detail,
}: Props) {
  const [open, show] = useState(false);
  const canRun = (a: string) => can(a) && !manualOnly.includes(a);
  const [append, appendMode] = useState(false);
  const canDelegate = can("convert") && can("submit");
  const [providerReady, setProviderReady] = useState(false);
  const [candidate, setCandidate] = useState("");
  const [instruction, instruct] = useState("");
  const [delivery, setDelivery] = useState<Row | null>(null);
  const [refs, selectRefs] = useState("");
  const [importing, setImporting] = useState(false);
  const [clarification, clarify] = useState("");
  const history = useOrderHistory(api, scope, open && canDelegate);
  const { jobs, historyError, reloadJobs } = history;
  const sample = state.items.find(
    (i: Row) =>
      i.active !== false &&
      state.suppliers.some(
        (v: Row) =>
          v.approved &&
          v.id === i.supplier &&
          (!v.qualificationUntil || v.qualificationUntil >= localDate()),
      ),
  );
  const examples = procurementExamples.slice();
  if (sample)
    examples.push([
      "Buy 20 units of " + sample.id,
      "اطلب ٢٠ وحدة من " + sample.id,
    ]);
  async function openRecord(collection: string, id: string) {
    working(true);
    try {
      const fresh = await api("/workspace");
      const row = fresh.state[collection]?.find((r: Row) => r.id === id);
      if (!row) throw Error(text("Record unavailable", "السجل غير متاح"));
      await refresh();
      show(false);
      detail({ ...row, _collection: collection });
    } catch (e) {
      notify((e as Error).message);
    } finally {
      working(false);
    }
  }
  async function cancelJob(id: string) {
    working(true);
    try {
      await api("/assist/orders/" + id + "/cancel", {});
      reloadJobs();
    } catch (error) {
      notify((error as Error).message);
    } finally {
      working(false);
    }
  }
  const [plan, review] = useState<Row | null>(null);
  const [message, notify] = useState("");
  const [busy, working] = useState(false);
  const [comparisons, compare] = useState<Row | null>(null);
  const [documents, setDocuments] = useState<Row[]>([]);
  const dialog = useDialogFocus(open);
  const text = (en: string, arabic: string) => (ar ? arabic : en);
  const [query, setQuery] = useState("");
  const [modelReady, enableModel] = useState(false);
  const [suggested, suggest] = useState<Choice[]>([]);
  useEffect(() => {
    if (open) void ready().then(enableModel);
  }, [open]);
  async function planLocally() {
    if (!query.trim() || busy) return;
    working(true);
    notify("");
    suggest([]);
    try {
      const selected = await suggestActions(query, options);
      suggest(selected);
      if (!selected.length)
        notify(
          text(
            "No matching plan. Choose a listed action.",
            "لم يتم العثور على خطة مطابقة.",
          ),
        );
    } catch {
      notify(
        text(
          "Local AI unavailable. Choose a suggested action below.",
          "الذكاء المحلي غير متاح. اختر إجراءً أدناه.",
        ),
      );
    } finally {
      working(false);
    }
  }
  const [answer, setAnswer] = useState<{
    heading: string;
    rows: Row[];
    collection: string;
  } | null>(null);
  const [diagnostics, inspect] = useState<Row | null>(null);
  const [taskKey, setTask] = useState("");
  const [selected, pick] = useState<string[]>([]);
  const [blocked, setBlocked] = useState<Row[]>([]);
  const [tab, setTab] = useState(
    ["admin", "buyer", "finance", "requester"].includes(role)
      ? "task"
      : "answer",
  );
  const options = useMemo(
    () => choices(role, state, ar, can, title),
    [role, state, ar],
  );
  const bundleOptions = options.filter(
    (c) =>
      c.kind === "task" &&
      [
        "replenish",
        "forecast",
        "purchase",
        "rfqDraft",
        "submit",
        "match",
        "bank",
        "payments",
      ].includes(c.key),
  );
  const setting = "lf-routine-" + scope + "-" + role;
  const [routine, customize] = useState<string[]>([]);
  const [custom, setCustom] = useState<string[]>([]);
  useEffect(() => {
    try {
      const value = JSON.parse(localStorage.getItem(setting) || "[]");
      if (Array.isArray(value))
        customize(
          bundleOptions
            .map((o) => o.key)
            .filter((k) => value.includes(k))
            .slice(0, 4),
        );
    } catch {
      customize([]);
    }
  }, [setting]);
  const available = useMemo(() => {
    const best = interpret(query, options);
    const list = rank(options, query, page);
    if (best) {
      const i = list.indexOf(best);
      if (i >= 0) list.splice(i, 1);
      list.unshift(best);
    }
    if (!query.trim()) return list.filter((c) => c.kind === tab);
    const matches: Choice[] = [];
    const q = query.trim().toLowerCase();
    if (q.length > 1)
      for (const c of options.filter((c) => c.kind === "page")) {
        const collection = pages[c.key]?.collection;
        if (!collection) continue;
        for (const row of state[collection] || []) {
          if (
            [row.id, row.name, row.sku, row.number].some(
              (v) => v && String(v).toLowerCase().includes(q),
            )
          )
            matches.push({
              kind: "record",
              key: collection + row.id,
              page: collection,
              row,
              label: row.name || row.number || row.id,
              hint: c.label + " · " + row.id,
            });
          if (matches.length === 8) break;
        }
        if (matches.length === 8) break;
      }
    return [...matches, ...list.slice(0, 12)];
  }, [options, query, page, tab, state]);
  function reset() {
    inspect(null);
    suggest([]);
    review(null);
    compare(null);
    setDocuments([]);
    notify("");
    setAnswer(null);
    setBlocked([]);
    pick([]);
    setTask("");
  }
  function start(input: Launch = {}) {
    if (busy) return;
    reset();
    if (delivery) {
      instruct("");
      selectRefs("");
      clarify("");
      setDelivery(null);
    }
    setQuery(input.query || "");
    setTab(options.some((c) => c.kind === "task") ? "task" : "answer");
    show(true);
    if (input.query?.trim()) {
      const parts = input.query
        .split(/\s+(?:and then|then|and|ثم)\s+|[;,]/i)
        .map((p) => p.trim())
        .filter(Boolean);
      if (parts.length > 1 && parts.length <= 4) {
        const batch = parts.map((p) => interpret(p, options));
        if (batch.every((c) => !!c && bundleOptions.includes(c))) {
          void run(
            "routine",
            undefined,
            undefined,
            batch.map((c) => c!.key),
          );
          return;
        }
      }
      const intent = interpret(input.query, options);
      if (intent) {
        void choose(intent, input.query);
        return;
      }
    }
    if (
      input.task &&
      options.some((c) => c.kind === "task" && c.key === input.task)
    )
      void run(input.task);
  }
  useEffect(() => {
    if (launch) start(launch);
  }, [launch]);
  useEffect(() => {
    if (!open) return;
    const escape = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !busy) show(false);
    };
    document.addEventListener("keydown", escape);
    return () => document.removeEventListener("keydown", escape);
  }, [open, busy]);
  const [savedRoutines, setSavedRoutines] = useState<Row[]>([]);
  useEffect(() => {
    if (open && workflowAllowed)
      api("/assist/recipes")
        .then((rows) => setSavedRoutines(rows as Row[]))
        .catch(() => setSavedRoutines([]));
  }, [open, workflowAllowed, scope]);
  async function scheduleRoutine(r: Row) {
    if (
      busy ||
      (!r.daily &&
        !confirm(
          text(
            "Check this routine each day in Dubai time? Each run only counts eligible actions. You will still review and confirm changes.",
            "تشغيل فحص يومي بتوقيت دبي دون تنفيذ أي تغييرات؟",
          ),
        ))
    )
      return;
    working(true);
    try {
      const rows = await api("/assist/recipes", {
        schedule: r.id,
        version: r.version || 0,
        daily: !r.daily,
      });
      setSavedRoutines(rows as Row[]);
    } catch (e) {
      notify((e as Error).message);
    } finally {
      working(false);
    }
  }
  async function reviseRoutine(r: Row) {
    if (busy) return;
    const name = prompt(text("Routine name", "اسم الإجراء"), r.name)?.trim();
    if (!name) return;
    const instruction = prompt(
      text(
        "Edit the instructions. Saving pauses daily checks.",
        "عدّل التعليمات. يوقف الحفظ الفحص اليومي.",
      ),
      r.instruction,
    )?.trim();
    if (
      !instruction ||
      !confirm(
        text(
          "Save these instructions and pause daily checks?",
          "حفظ التعليمات وإيقاف الفحص اليومي؟",
        ) +
          "\n" +
          instruction,
      )
    )
      return;
    working(true);
    try {
      const result = await api("/assist/recipes", {
        replace: r.id,
        version: r.version || 0,
        name,
        instruction,
      });
      reset();
      setSavedRoutines(result as Row[]);
      setQuery(instruction);
      notify(
        text(
          "Saved. Preview before confirming.",
          "تم الحفظ. راجع قبل التأكيد.",
        ),
      );
    } catch (e) {
      notify((e as Error).message);
    } finally {
      working(false);
    }
  }
  async function changeRoutine(remove?: string, version = 0) {
    if (busy) return;
    const name = remove ? "" : prompt(text("Name this routine", "اسم الإجراء"));
    if (
      remove
        ? !confirm(text("Remove this saved routine?", "حذف الإجراء؟"))
        : !name?.trim()
    )
      return;
    working(true);
    try {
      const rows = await api(
        "/assist/recipes",
        remove ? { remove, version } : { name, instruction: query.trim() },
      );
      setSavedRoutines(rows as Row[]);
      notify(text("Personal routines updated.", "تم تحديث الإجراءات الشخصية."));
    } catch (e) {
      notify((e as Error).message);
    } finally {
      working(false);
    }
  }
  async function previewWorkflow(request: string) {
    if (!request.trim() || busy || !workflowAllowed) return;
    reset();
    working(true);
    try {
      const result = await api("/assist/workflow", {
        instruction: request,
        revision,
      });
      if (!result.id) {
        notify(
          text(
            "No eligible actions. Nothing was changed.",
            "لا توجد إجراءات مؤهلة.",
          ),
        );
        return;
      }
      setTask("workflow");
      pick(result.steps.map((s: Row) => s.token));
      review(result);
    } catch (e) {
      notify((e as Error).message);
    } finally {
      working(false);
    }
  }
  async function submitSearch() {
    if (busy) return;
    let request = query.trim();
    if (!request) return;
    if (
      workflowAllowed &&
      /^(?:(?:please|can you|could you|would you|kindly|من فضلك|لو سمحت) )*(?:change|set|update|adjust|modify|عدّل|غيّر|عدل|غير) .+ (?:to|إلى|الى) .+/i.test(
        request,
      ) &&
      !/;|؛| then | ثم | and | (?:because|since|reason|بسبب) /i.test(request)
    ) {
      const reason = prompt(
        text("What is the reason for this change?", "ما سبب هذا التعديل؟"),
      )?.trim();
      if (!reason) return;
      if (reason.includes('"') || reason.length < 2 || reason.length > 180) {
        notify(
          text(
            "Use 2–180 characters without quotation marks.",
            "استخدم من حرفين إلى ١٨٠ حرفًا دون علامات اقتباس.",
          ),
        );
        return;
      }
      request += ' because "' + reason + '"';
      setQuery(request);
      await previewWorkflow(request);
      return;
    }
    if (
      workflowAllowed &&
      /(?:;|؛| then | ثم |^(?:please |kindly |could you |would you |can you |من فضلك |لو سمحت )*(?:i need |we need |i want you to |i would like to request |request |اطلب |أنشئ طلب شراء |(?:match|check) (?:bill|invoice) bill-|(?:send|submit) po-|(?:create|draft|make|prepare|raise) (?:a |an )?(?:rfq|po|purchase order) (?:for|from) pr-|أحتاج |نحتاج |غير |عدل |adjust |modify |(?:raise|prepare|make|draft|create) (?:a )?(?:pr|purchase requisition|purchase request|requisition) (?:for|with) |(?:set|change|update) .+ (?:because|since|reason) |(?:convert|turn) pr-)|^(?:set|update|change) .+ (?:to|إلى) .+ (?:because|بسبب) |^(?:please |can you |could you )?(?:request |requisition |raise a purchase request |create a requisition |اطلب |أنشئ طلب شراء )|^reschedule |^move (?:po|bill)-|^change due date |^(?:set|change) pr-|^عدّل |^غيّر موعد |^queue |^convert sales |^release (?:production|reservation)|^close rfq |^cancel payment proposal |^حوّل |^أطلق |^حرر |^أغلق |^ألغ |^جهز (?:تذكيرات|دعوات|رسائل)|^match bill-|^submit po-|^draft (?:po|rfq) for pr-)/i.test(
        request,
      )
    ) {
      await previewWorkflow(request);
      return;
    }
    if (
      ["admin", "finance"].includes(role) &&
      /^(?:(?:prepare|draft) (?:due )?payments for|جهز دفعات المورد) /i.test(
        request,
      )
    ) {
      reset();
      working(true);
      setDelivery(null);
      try {
        const result = await api("/assist/cash/instruction", {
          instruction: request,
          revision,
        });
        setTask("payments");
        pick(["scoped"]);
        review(result);
      } catch (e) {
        notify((e as Error).message);
      } finally {
        working(false);
      }
      return;
    }
    const intent = interpret(request, options);
    if (intent) {
      await choose(intent, request);
      return;
    }
    const exact = available.filter(
      (c) =>
        c.kind === "record" &&
        c.row?.id?.toLowerCase() === request.toLowerCase(),
    );
    if (exact.length === 1) {
      await choose(exact[0]);
      return;
    }
    notify(
      text(
        "Choose an action explicitly or clarify your request. Nothing was prepared.",
        "اختر إجراءً أو وضح طلبك. لم يتم إعداد أي إجراء.",
      ),
    );
  }
  async function choose(c: Choice, request = query) {
    if (busy) return;
    if (c.kind === "task") {
      await run(c.key);
      return;
    }
    if (c.kind === "answer") {
      reset();
      if (c.key === "overdue") {
        working(true);
        try {
          const result = await api("/finance");
          setAnswer({
            heading: c.label,
            collection: "books",
            rows: result.reports.receivables.filter(
              (r: Row) => r.balance > 0 && r.due < localDate(),
            ),
          });
        } catch (e) {
          notify((e as Error).message);
        } finally {
          working(false);
        }
      } else {
        const [collection, rows] = exceptions(state)[c.key];
        setAnswer({ heading: c.label, rows, collection });
      }
      return;
    }
    show(false);
    if (c.kind === "form") create(c.key, prefill(c.key, request, state));
    else if (c.kind === "record") detail({ ...c.row, _collection: c.page });
    else navigate(c.key);
  }
  async function readOffers(file?: File, digest?: string) {
    if (busy) return;
    working(true);
    reset();
    clarify("");
    setTask("routeOrders");
    try {
      const upload = new FormData();
      if (file) upload.append("file", file);
      const preview = await api(
        digest
          ? "/assist/quotes/monitor/" + digest
          : file
            ? "/assist/quotes/email"
            : "/assist/quotes/inbox",
        file ? upload : {},
      );
      if (preview.id) review(preview);
      else
        clarify(
          text(
            "No eligible offers. Check the sender, reply format and open invitation.",
            "لا توجد عروض مؤهلة. تحقق من المرسل والتنسيق والدعوة.",
          ),
        );
    } catch (error) {
      clarify((error as Error).message);
    } finally {
      working(false);
    }
  }
  async function run(
    task?: string,
    quote?: string,
    selection?: string[],
    bundle?: string[],
    itemIds?: string[],
  ) {
    working(true);
    notify("");
    try {
      if (task) {
        reset();
        if (task !== "routeOrders" || !quote) setDelivery(null);
        setTask(task);
        setCustom(bundle || []);
        if (task === "routeOrders" && quote) {
          clarify("");
          setCandidate("");
          setProviderReady(false);
          try {
            const preview = await api("/assist/goals/preview", {
              instruction: quote,
              deliveries: delivery
                ? {
                    company: delivery.company,
                    revision: delivery.revision,
                    supplier: delivery.supplier,
                    selected: delivery.selected,
                  }
                : undefined,
              references: refs
                .trim()
                .split(/[,،\s]+/)
                .filter(Boolean),
            });
            if (preview.deliveries) {
              setDelivery(preview.deliveries);
              instruct("");
              return;
            }
            if (preview.clarify) {
              setProviderReady(!!preview.modelAvailable);
              clarify(
                text("Check task ", "راجع المهمة ") +
                  preview.task +
                  " · " +
                  preview.phrase +
                  " — " +
                  text(
                    "Which action do you want? Pick an example below and add document IDs to narrow the scope. No changes made.",
                    "اختر إجراءً من الأمثلة وأضف أرقام المستندات لتحديد النطاق. لم يتم إجراء تغييرات.",
                  ),
              );
            } else if (preview.id)
              review({
                ...preview,
                original: quote,
                attached: delivery ? delivery.selected.join(", ") : refs,
              });
            else if (preview.method === "forecast")
              clarify(
                text(
                  "No eligible demand forecast. Check demand history, pending supply and threshold planning.",
                  "لا توجد توصية توقع مؤهلة. راجع الطلب والتوريد وحدود المخزون.",
                ),
              );
            else
              clarify(
                text(
                  "No eligible records. Check approvals, supplier consent and reminder dates.",
                  "لا توجد سجلات مؤهلة. راجع الموافقات وموافقة المورد ومواعيد التذكير.",
                ),
              );
          } catch (error) {
            clarify((error as Error).message);
          }
          return;
        }
        if (task === "routeOrders") {
          const preview = await api("/assist/orders/preview", {});
          if (preview.id) review(preview);
          else
            notify(
              text(
                "No eligible approved requests.",
                "لا توجد طلبات معتمدة مؤهلة.",
              ),
            );
          return;
        }
        if (task === "cashReview") return;
        if (task === "invoiceChecks") {
          inspect(await api("/assist/invoice-checks"));
          return;
        }
        if (task === "ocr") {
          const result = await api("/ocr");
          const ready = result.jobs.filter(
            (j: Row) => j.status === "Ready for review" && j.fields,
          );
          setDocuments(ready);
          if (!ready.length)
            notify(
              text(
                "No extracted invoices are ready for review.",
                "لا توجد فواتير مستخرجة جاهزة للمراجعة.",
              ),
            );
          return;
        }
        if (task === "compare") {
          const result = await api("/procurement-insights");
          compare(result);
          if (!result.basketComparisons.length)
            notify(text("No current quotations.", "لا توجد عروض أسعار سارية."));
          return;
        }
        const result = await api("/assist/plans", {
          task,
          quote,
          selected: selection,
          routine: bundle,
          itemIds,
        });
        setBlocked(result.blocked || []);
        pick(result.steps.map((step: Row) => step.token));
        review(result.id ? { ...result, itemIds, quote } : null);
        if (!result.id)
          notify(text("No eligible records.", "لا توجد سجلات مؤهلة."));
      } else if (plan) {
        if (taskKey === "routeOrders") {
          await api("/assist/orders/" + plan.id + "/delegate", {});
          review(null);
          setDelivery(null);
          instruct("");
          selectRefs("");
          clarify("");
          reloadJobs();
          notify(
            text(
              "Check delegated orders below for the result.",
              "تحقق من نتيجة الأوامر المفوضة أدناه.",
            ),
          );
          return;
        }
        const receipt = await api("/assist/plans/" + plan.id + "/confirm", {});
        review(null);
        notify(
          text("Completed actions", "الإجراءات المكتملة") +
            " · " +
            receipt.completed,
        );
        await refresh();
        reloadJobs();
      }
    } catch (error) {
      notify((error as Error).message);
    } finally {
      working(false);
    }
  }
  const active = options.find((c) => c.kind === "task" && c.key === taskKey);
  const dirty =
    plan && taskKey !== "routeOrders" && selected.length !== plan.steps.length;
  const catalog =
    !diagnostics &&
    taskKey !== "cashReview" &&
    !plan &&
    !answer &&
    !documents.length &&
    !comparisons;
  const actionNames: Record<string, string> = {
    quote: text("Record supplier quotation", "تسجيل عرض المورد"),
    afterApproval: text(
      "Queue only after approval",
      "الإرسال بعد الموافقة فقط",
    ),
    submit: "Submit",
    match: "Match",
    convert: "Purchase order",
    requisition: "Purchase requisition",
    forecastRequisition: "Purchase requisition",
    reconcileBank: "Reconcile bank transaction",
    createRFQ: "Request for quotation",
    award: "Award",
    queueSupplierMessage: "Supplier message",
    paymentProposal: "Payment proposal",
  };
  const icons = {
    form: FilePlus2,
    page: ArrowUpRight,
    answer: ChartColumn,
    record: Search,
    task: Play,
  };
  return (
    <>
      <button
        className="lf-trigger"
        aria-label={text("Assist me", "المساعد")}
        onClick={() => start()}
      >
        <Sparkles size={15} />
        {text("Assist me", "المساعد")}
        <kbd>⌘ K</kbd>
      </button>
      {open && (
        <div className="overlay lf-veil">
          <section
            ref={dialog}
            className="dialog lf-assistant"
            role="dialog"
            aria-modal="true"
            aria-label={text("Assist me", "المساعد")}
            tabIndex={-1}
            onKeyDown={(e) => {
              if (e.key === "Escape" && !busy) show(false);
            }}
          >
            <header>
              <div>
                <span className="lf-overline">{state.settings.company}</span>
                <h2>
                  <Sparkles size={20} />
                  {text("LubriFlow assistant", "مساعد LubriFlow")}
                </h2>
              </div>
              <button
                aria-label={text("Close", "إغلاق")}
                disabled={busy}
                onClick={() => show(false)}
              >
                <X size={19} />
              </button>
            </header>
            <div className="form-body">
              {canDelegate && catalog && (
                <section className="lf-preview lf-agent">
                  <strong>{text("Procurement agent", "وكيل المشتريات")}</strong>
                  {!delivery ? (
                    <button
                      type="button"
                      disabled={busy || importing || !!refs.trim()}
                      onClick={() => {
                        const prompt = text(
                          "Show overdue purchase orders",
                          "اعرض أوامر الشراء المتأخرة",
                        );
                        instruct(prompt);
                        void run("routeOrders", prompt);
                      }}
                    >
                      {text(
                        "Review overdue deliveries",
                        "مراجعة التوريدات المتأخرة",
                      )}
                    </button>
                  ) : (
                    <section className="lf-review">
                      <strong>
                        {text("Overdue orders", "الأوامر المتأخرة")} ·{" "}
                        {delivery.rows.length}
                      </strong>
                      <p>
                        {text(
                          "Narrow the list with “Only from” and an exact supplier name or ID. Select up to ten orders. Clear this list to change tasks.",
                          "اكتب «فقط من» ثم اسم المورد الكامل أو رقمه. اختر حتى عشرة أوامر. امسح القائمة لتغيير المهمة.",
                        )}
                      </p>
                      <div style={{ maxHeight: 240, overflowY: "auto" }}>
                        {delivery.rows.map((r: Row) => (
                          <label key={r.id} className="lf-stock-row">
                            <input
                              type="checkbox"
                              checked={delivery.selected.includes(r.id)}
                              disabled={
                                busy ||
                                (!delivery.selected.includes(r.id) &&
                                  delivery.selected.length >= 10)
                              }
                              onChange={(e) => {
                                setDelivery({
                                  ...delivery,
                                  selected: e.target.checked
                                    ? [...delivery.selected, r.id]
                                    : delivery.selected.filter(
                                        (id: string) => id !== r.id,
                                      ),
                                });
                                clarify("");
                              }}
                            />
                            {r.id} · {r.name} ({r.supplier}) · {r.due}
                          </label>
                        ))}
                      </div>
                      <button
                        disabled={
                          busy ||
                          importing ||
                          !delivery.selected.length ||
                          !!instruction.trim() ||
                          !!refs.trim()
                        }
                        onClick={() =>
                          void run(
                            "routeOrders",
                            text(
                              "Remind selected suppliers",
                              "ذكر الموردين المحددين",
                            ),
                          )
                        }
                      >
                        {text("Preview reminders", "معاينة التذكيرات")} (
                        {delivery.selected.length})
                      </button>
                      <button
                        disabled={busy}
                        onClick={() => {
                          setDelivery(null);
                          instruct("");
                          selectRefs("");
                          clarify("");
                          reset();
                        }}
                      >
                        {text("Clear delivery review", "مسح مراجعة التوريدات")}
                      </button>
                    </section>
                  )}
                  <form
                    onSubmit={(e) => {
                      e.preventDefault();
                      if (!busy && !importing && instruction.trim())
                        void run("routeOrders", instruction.trim());
                    }}
                  >
                    <label>
                      {text("What should I do?", "ماذا تريدني أن أفعل؟")}
                      <textarea
                        rows={3}
                        style={{
                          width: "100%",
                          resize: "vertical",
                          lineHeight: 1.5,
                        }}
                        maxLength={1600}
                        value={instruction}
                        disabled={busy}
                        placeholder={text(
                          "Create and submit POs for PR-000001",
                          "أنشئ أوامر الشراء وأرسلها للموافقة",
                        )}
                        onChange={(e) => {
                          instruct(e.target.value);
                          clarify("");
                        }}
                      />
                    </label>
                    <p>
                      {text(
                        "Combine up to eight tasks. Put IDs next to each task. For example, “Draft POs for PR-000001, then create RFQs for PR-000002”.",
                        "اجمع حتى ثماني مهام واكتب أرقام المستندات بجانب كل مهمة. مثال، أنشئ أوامر شراء PR-000001 ثم جهز طلبات عروض الأسعار PR-000002.",
                      )}
                    </p>
                    <label>
                      {text(
                        "Document IDs · optional, up to 10",
                        "أرقام المستندات · اختياري حتى عشرة",
                      )}
                      <input
                        value={refs}
                        disabled={busy || importing}
                        maxLength={240}
                        placeholder="PR-000001, PR-000002"
                        onChange={(e) => selectRefs(e.target.value)}
                      />
                    </label>
                    <details>
                      <summary>
                        {text(
                          "Import IDs from CSV or text",
                          "استيراد الأرقام من ملف نصي أو CSV",
                        )}
                      </summary>
                      <input
                        type="file"
                        accept=".csv,.txt"
                        disabled={busy || importing}
                        onChange={async (e) => {
                          const file = e.currentTarget.files?.[0];
                          e.currentTarget.value = "";
                          if (!file) return;
                          setImporting(true);
                          try {
                            if (file.size > 4096) throw Error();
                            const ids = (await file.text())
                              .trim()
                              .replace(/^id\s*\n/i, "")
                              .split(/[\s,،]+/);
                            if (
                              ids.length > 10 ||
                              ids.some(
                                (id) =>
                                  !/^(PR|PO|RFQ|REQQUOTE)-[0-9]{6,}$/i.test(id),
                              )
                            )
                              throw Error();
                            selectRefs(ids.join(", "));
                            clarify("");
                          } catch {
                            clarify(
                              text(
                                "Use a single column of up to 10 document IDs. Previous selection retained.",
                                "استخدم عموداً واحداً حتى عشرة أرقام. تم الاحتفاظ بالتحديد السابق.",
                              ),
                            );
                          } finally {
                            setImporting(false);
                          }
                        }}
                      />
                    </details>
                    <p>
                      {text(
                        delivery
                          ? "Only checked orders can enter a reminder preview."
                          : "Without IDs, the preview covers all eligible records. Review before confirming.",
                        delivery
                          ? "تقتصر معاينة التذكيرات على الأوامر المحددة."
                          : "بدون أرقام، تشمل المعاينة كل السجلات المؤهلة. راجعها قبل التأكيد.",
                      )}
                    </p>
                    <button
                      className="primary"
                      disabled={busy || importing || !instruction.trim()}
                    >
                      {text("Preview agent plan", "معاينة خطة الوكيل")}
                    </button>
                  </form>
                  <details>
                    <summary>
                      {text(
                        "Review emailed quotations",
                        "مراجعة عروض البريد الإلكتروني",
                      )}
                    </summary>
                    <p>
                      {text(
                        "Upload a plain-text .eml reply or check the last ten matching messages in the configured inbox. Check the sender independently before confirming.",
                        "ارفع رد البريد بصيغة .eml أو افحص آخر عشر رسائل مطابقة. تحقق من المرسل قبل التأكيد.",
                      )}
                    </p>
                    <input
                      aria-label={text("Quotation email", "رسالة العرض")}
                      type="file"
                      accept=".eml,message/rfc822"
                      disabled={busy}
                      onChange={(e) => {
                        const f = e.currentTarget.files?.[0];
                        e.currentTarget.value = "";
                        if (f && f.size <= 262144) void readOffers(f);
                        else if (f)
                          clarify(
                            text(
                              "Maximum size 256 KB",
                              "الحجم الأقصى ٢٥٦ كيلوبايت",
                            ),
                          );
                      }}
                    />
                    <button disabled={busy} onClick={() => readOffers()}>
                      {text("Check quotation inbox", "فحص بريد العروض")}
                    </button>
                  </details>
                  {clarification && <p role="alert">{clarification}</p>}
                  {clarification && providerReady && (
                    <button
                      disabled={busy || !!refs.trim()}
                      onClick={async () => {
                        working(true);
                        try {
                          const response = await api(
                            "/assist/goals/interpret",
                            { instruction },
                          );
                          setCandidate(response.suggestion);
                        } catch (error) {
                          clarify((error as Error).message);
                        } finally {
                          working(false);
                        }
                      }}
                    >
                      {text(
                        "Send this instruction to the company AI for a rewrite",
                        "إرسال التعليمات إلى ذكاء الشركة لإعادة صياغتها",
                      )}
                    </button>
                  )}
                  {clarification && candidate && (
                    <p>
                      {text(
                        "Suggested task only. Check any conditions and enter the document IDs before previewing.",
                        "اقتراح فقط. راجع الشروط وأدخل أرقام المستندات قبل المعاينة.",
                      )}
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => {
                          if (
                            !window.confirm(
                              text(
                                "Replace the instruction and review a fresh preview?",
                                "استبدال التعليمات ومراجعة معاينة جديدة؟",
                              ),
                            )
                          )
                            return;
                          selectRefs("");
                          instruct(candidate);
                          setCandidate("");
                          clarify("");
                        }}
                        style={{ whiteSpace: "pre-line" }}
                      >
                        {candidate}
                      </button>
                    </p>
                  )}
                  <details open={!!clarification}>
                    <summary>
                      {text("Choose an example", "اختر مثالاً")}
                    </summary>
                    {sample && (
                      <p>
                        {sample.id} · {sample.name} ({sample.unit})
                      </p>
                    )}
                    {examples.map(([en, arabic]) => (
                      <button
                        key={en}
                        disabled={busy}
                        onClick={() => {
                          selectRefs("");
                          if (en.startsWith("Award")) {
                            const ref = window
                              .prompt(
                                text(
                                  "Enter the quotation ID (RFQ-…)",
                                  "أدخل رقم عرض السعر",
                                ),
                              )
                              ?.trim();
                            if (!ref) return;
                            selectRefs(ref);
                          }
                          instruct(text(en, arabic));
                          setCandidate("");
                          clarify("");
                        }}
                      >
                        {text(en, arabic)}
                      </button>
                    ))}
                  </details>
                  <p>
                    {text(
                      "Create POs from up to 10 approved requests and submit them for approval. Existing drafts stay untouched.",
                      "إنشاء أوامر شراء من عشرة طلبات معتمدة كحد أقصى وإرسالها للموافقة دون تعديل المسودات الحالية.",
                    )}
                  </p>
                  <button
                    className="primary"
                    disabled={busy}
                    onClick={() => run("routeOrders")}
                  >
                    {text(
                      "Preview orders and approval routes",
                      "معاينة الأوامر ومسارات الموافقة",
                    )}
                  </button>
                  <button disabled={busy} onClick={() => run("compare")}>
                    {text(
                      "Compare current supplier offers",
                      "قارن عروض الموردين الحالية",
                    )}
                  </button>
                  <StockPicker
                    api={api}
                    state={state}
                    busy={busy}
                    ar={ar}
                    preview={(ids) =>
                      run("replenish", undefined, undefined, undefined, ids)
                    }
                  />
                  <QuotationInbox
                    api={api}
                    state={state}
                    busy={busy}
                    ar={ar}
                    monitor={history.data?.monitor}
                    open={openRecord}
                    review={(digest) => readOffers(undefined, digest)}
                    reload={reloadJobs}
                  />
                  <JobControls history={history} ar={ar} />
                  {historyError && (
                    <button onClick={() => reloadJobs()}>
                      {text("Retry job history", "إعادة تحميل السجل")}
                    </button>
                  )}
                  {jobs.length > 0 && (
                    <details open>
                      <summary>
                        {text("Delegated work", "المهام المفوضة")}
                      </summary>
                      {jobs.map((j) => (
                        <section key={j.id} className="lf-review">
                          <details>
                            <summary>
                              {j.goal} · {j.id}
                            </summary>
                            {j.scope?.map((r: Row, i: number) => (
                              <p key={i}>
                                {i + 1}. {r.action} · {r.references.join(", ")}
                              </p>
                            ))}
                            {[
                              ["confirmedAt", "Confirmed", "تم التأكيد"],
                              ["startedAt", "Worker started", "بدء التنفيذ"],
                              [
                                "waitingSince",
                                "Approval requested",
                                "طلب الموافقة",
                              ],
                              ["lastCheckedAt", "Last worker check", "آخر فحص"],
                              [
                                "nextCheck",
                                "Next approval check",
                                "الفحص القادم",
                              ],
                              ["finishedAt", "Finished", "انتهت المهمة"],
                            ].map(
                              ([key, en, arabic]) =>
                                j[key] &&
                                (key !== "nextCheck" ||
                                  j.status === "Waiting for approval") && (
                                  <p key={key}>
                                    {text(en, arabic)} ·{" "}
                                    {new Date(j[key]).toLocaleString(
                                      ar ? "ar-AE" : "en",
                                    )}
                                  </p>
                                ),
                            )}
                          </details>
                          {j.recovery && (
                            <p role="alert">
                              {j.recovery.code} · {j.recovery.task || "—"} ·{" "}
                              {j.recovery.recommendation} ·{" "}
                              {text("Committed steps", "الخطوات المنجزة")}{" "}
                              {j.recovery.committedSteps.length} ·{" "}
                              {text("Remaining", "المتبقي")}{" "}
                              {j.recovery.remaining}
                            </p>
                          )}
                          {j.deadline &&
                            j.status === "Waiting for approval" &&
                            Date.parse(j.deadline) - Date.now() < 86400000 && (
                              <strong>
                                {text(
                                  "Approval due within 24 hours",
                                  "الموافقة مطلوبة خلال ٢٤ ساعة",
                                )}
                              </strong>
                            )}
                          {new Date(j.confirmedAt).toLocaleString(
                            ar ? "ar-AE" : "en",
                          )}{" "}
                          ·{" "}
                          {ar
                            ? (
                                {
                                  "Waiting for approval": "بانتظار الموافقة",
                                  Completed: "مكتمل",
                                  Outbox: "صندوق الصادر",
                                  Queued: "في الانتظار",
                                  Submitted: "أرسلت للموافقة",
                                  Cancelled: "ملغاة",
                                  Failed: "فشلت",
                                  "Review required": "تحتاج للمراجعة",
                                } as Record<string, string>
                              )[j.status]
                            : j.status}
                          {j.tasks?.length > 1
                            ? j.tasks.map((t: Row) => (
                                <span style={{ display: "block" }} key={t.task}>
                                  {text("Task ", "المهمة ")}
                                  {t.task} · {t.records.join(", ")}
                                </span>
                              ))
                            : " · " + (j.records || j.orders || []).join(", ")}
                          {j.deadline &&
                            j.status === "Waiting for approval" &&
                            " · " + new Date(j.deadline).toLocaleString()}
                          {(j.records || j.orders || []).map((id: string) => {
                            const collection =
                              j.updates?.find((r: Row) => r.id === id)
                                ?.collection ||
                              (id.startsWith("PO-") ? "orders" : null);
                            return (
                              collection && (
                                <button
                                  key={id}
                                  disabled={busy}
                                  onClick={() => openRecord(collection, id)}
                                >
                                  {text("Open", "فتح")} {id}
                                </button>
                              )
                            );
                          })}
                          {j.updates?.map((u: Row) => (
                            <span key={u.id}>
                              {" "}
                              · {u.id} {u.status} {u.error}{" "}
                              {u.quote && (
                                <button
                                  disabled={busy}
                                  onClick={() => {
                                    selectRefs(u.quote);
                                    instruct(
                                      text(
                                        "Award quote and submit",
                                        "اعتمد عرض السعر وأرسل للموافقة",
                                      ),
                                    );
                                    clarify("");
                                  }}
                                >
                                  {text("Review quote", "مراجعة العرض")}{" "}
                                  {u.quote}
                                </button>
                              )}
                            </span>
                          ))}
                          {j.status === "Outbox" && (
                            <button
                              disabled={busy}
                              onClick={async () => {
                                await refresh();
                                show(false);
                                navigate("communications");
                              }}
                            >
                              {text("Supplier messages", "رسائل الموردين")}
                            </button>
                          )}
                          {j.status === "Outbox" && (
                            <button
                              disabled={busy}
                              onClick={() => reloadJobs()}
                            >
                              {text(
                                "Check delivery and replies",
                                "تحقق من التسليم والردود",
                              )}
                            </button>
                          )}
                          {j.status === "Waiting for approval" && (
                            <button
                              disabled={busy}
                              onClick={() => cancelJob(j.id)}
                            >
                              {text(
                                "Stop future send",
                                "إيقاف الإرسال المستقبلي",
                              )}
                            </button>
                          )}
                          {j.status === "Queued" && (
                            <button
                              disabled={busy}
                              onClick={() => cancelJob(j.id)}
                            >
                              {text("Cancel queued work", "إلغاء المهمة")}
                            </button>
                          )}
                          {j.status === "Submitted" && (
                            <button
                              disabled={busy}
                              onClick={async () => {
                                await refresh();
                                show(false);
                                navigate("orders");
                              }}
                            >
                              {text("Open orders", "فتح الأوامر")}
                            </button>
                          )}
                          {["Failed", "Review required"].includes(j.status) &&
                            text(
                              " · Check existing records before preparing another preview.",
                              " · راجع السجلات قبل إعداد معاينة جديدة.",
                            )}
                        </section>
                      ))}
                    </details>
                  )}
                </section>
              )}
              {!catalog && (
                <button
                  className="lf-back"
                  disabled={busy}
                  onClick={() => {
                    reset();
                    setQuery("");
                  }}
                >
                  {text("All actions", "جميع الإجراءات")}
                </button>
              )}
              {catalog && (
                <>
                  <div className="lf-search">
                    <Search size={17} />
                    <input
                      disabled={busy}
                      maxLength={800}
                      aria-label={text("Describe a task", "اكتب طلبك")}
                      placeholder={text(
                        "Ask a question, find a record or describe a task…",
                        "اسأل أو ابحث عن سجل أو مهمة…",
                      )}
                      value={query}
                      onChange={(e) => {
                        setQuery(e.target.value);
                        suggest([]);
                        notify("");
                        setBlocked([]);
                      }}
                      onKeyDown={(e) => {
                        if (e.key === "Enter" && !e.nativeEvent.isComposing) {
                          e.preventDefault();
                          void submitSearch();
                        }
                      }}
                    />
                  </div>
                  <RecordAnswer records={state} query={query} ar={ar} />
                  {workflowAllowed && (
                    <details className="lf-review">
                      <summary>
                        {text(
                          "Multi-step workflows and saved routines",
                          "سير عمل متعدد الخطوات وإجراءات محفوظة",
                        )}
                      </summary>
                      <p>
                        {text(
                          "Combine up to eight steps with “then”. Review up to 25 changes in one confirmation. Approvals and payment releases stay separate.",
                          "اجمع حتى ثماني خطوات باستخدام ثم. راجع حتى ٢٥ تغييرًا بتأكيد واحد.",
                        )}
                      </p>
                      <p>
                        {text(
                          "Try “We need 4 Cartons and 2 Labels” or “Change the category of Cartons to Packaging because audit then set its item lead time to 5 days because new terms”. Use your exact item names or IDs.",
                          "جرّب «نحتاج ٤ صناديق و٢ ملصقات» أو «غير فئة الصنف ITM-000001 إلى تغليف بسبب المراجعة».",
                        )}
                      </p>
                      <label>
                        <input
                          type="checkbox"
                          checked={append}
                          onChange={(e) => appendMode(e.target.checked)}
                        />
                        {text(
                          "Append selected tasks to one workflow",
                          "أضف المهام المحددة إلى سير عمل واحد",
                        )}
                      </label>
                      {manualOnly.length > 0 && (
                        <p>
                          {text("Manual only", "يدوي فقط")} ·{" "}
                          {manualOnly.join(", ")}
                        </p>
                      )}
                      <div className="lf-routines">
                        {[
                          ...(canRun("convert") &&
                          canRun("order") &&
                          canRun("submit")
                            ? [
                                text(
                                  "Draft purchase orders then submit them for approval",
                                  "أنشئ أوامر شراء ثم أرسلها للموافقة",
                                ),
                              ]
                            : []),
                          ...(canRun("match") && canRun("reconcileBank")
                            ? [
                                text(
                                  "Match supplier invoices then reconcile exact bank matches",
                                  "طابق الفواتير ثم طابق المعاملات البنكية",
                                ),
                              ]
                            : []),
                          ...(canRun("requisition")
                            ? [
                                text(
                                  "Handle stock shortages",
                                  "عالج نقص المخزون",
                                ),
                              ]
                            : []),
                          ...(canRun("queueSupplierMessage")
                            ? [
                                text(
                                  "Queue supplier reminders",
                                  "جهز تذكيرات الموردين",
                                ),
                                text(
                                  "Queue purchase order messages",
                                  "جهز رسائل أوامر الشراء",
                                ),
                                ...(canRun("createRFQ")
                                  ? [
                                      text(
                                        "Draft RFQs then queue those invitations",
                                        "جهز طلبات عروض الأسعار ثم جهز دعواتها",
                                      ),
                                    ]
                                  : []),
                              ]
                            : []),
                          ...(canRun("convertSalesQuote") &&
                          canRun("salesOrder")
                            ? state.salesQuotes
                                .filter((x: Row) => x.status === "Open")
                                .slice(0, 4)
                                .map(
                                  (x: Row) =>
                                    text(
                                      "Convert sales quote ",
                                      "حوّل عرض البيع ",
                                    ) + x.id,
                                )
                            : []),
                          ...(canRun("releaseProduction")
                            ? state.productionOrders
                                .filter((x: Row) => x.status === "Draft")
                                .slice(0, 4)
                                .map(
                                  (x: Row) =>
                                    text(
                                      "Release production order ",
                                      "أطلق أمر الإنتاج ",
                                    ) + x.id,
                                )
                            : []),
                          ...(canRun("closeRFQ")
                            ? state.rfqs
                                .filter((r: Row) => r.status === "Open")
                                .slice(0, 3)
                                .map(
                                  (r: Row) =>
                                    text("Close RFQ ", "أغلق طلب التسعير ") +
                                    r.id +
                                    text(' because ""', ' بسبب ""'),
                                )
                            : []),
                          ...(canRun("releaseReservation")
                            ? state.reservations
                                .filter((r: Row) => r.status === "Active")
                                .slice(0, 3)
                                .map(
                                  (r: Row) =>
                                    text("Release reservation ", "حرر الحجز ") +
                                    r.id +
                                    text(' because ""', ' بسبب ""'),
                                )
                            : []),
                          ...(canRun("cancelPaymentProposal")
                            ? state.paymentProposals
                                .filter((r: Row) =>
                                  ["Pending review", "Approved"].includes(
                                    r.status,
                                  ),
                                )
                                .slice(0, 3)
                                .map(
                                  (r: Row) =>
                                    text(
                                      "Cancel payment proposal ",
                                      "ألغ مقترح الدفع ",
                                    ) +
                                    r.id +
                                    text(' because ""', ' بسبب ""'),
                                )
                            : []),
                          ...(canRun("requisition") && state.items?.length
                            ? [
                                text("Request 1 ", "اطلب 1 ") +
                                  state.items[0].id,
                              ]
                            : []),
                          ...(canRun("paymentProposal")
                            ? [text("Draft due payments", "جهز مقترحات الدفع")]
                            : []),
                          ...(canRun("createRFQ")
                            ? [text("Draft RFQs", "جهز طلبات عروض الأسعار")]
                            : []),
                        ].map((example) => (
                          <button
                            key={example}
                            disabled={busy}
                            onClick={() => {
                              let next = example;
                              if (next.endsWith('""')) {
                                const reason = prompt(
                                  text("Enter a reason", "أدخل السبب"),
                                )?.trim();
                                if (!reason || /[";؛]/.test(reason)) return;
                                next = next.slice(0, -1) + reason + '"';
                              }
                              setQuery(
                                append && query.trim()
                                  ? query.trim() +
                                      (ar ? " ثم " : " then ") +
                                      next
                                  : next,
                              );
                            }}
                          >
                            {example}
                          </button>
                        ))}
                      </div>
                      <p>
                        <button
                          disabled={busy || !query.trim()}
                          onClick={() => previewWorkflow(query)}
                        >
                          {text("Preview workflow", "معاينة سير العمل")}
                        </button>
                        <button
                          disabled={busy || !query.trim()}
                          onClick={() => changeRoutine()}
                        >
                          {text("Save routine", "حفظ الإجراء")}
                        </button>
                      </p>
                      <p>
                        {text(
                          'Limit a step with an exact supplier name, for example Draft purchase orders for supplier "Dune Packaging" then submit them for approval. Payment proposals use up to 25 due invoices and never release funds.',
                          "حدد اسم المورد بدقة. مقترحات الدفع تشمل حتى ٢٥ فاتورة ولا تصرف أموالاً.",
                        )}
                      </p>
                      {savedRoutines.map((r) => (
                        <p key={r.id}>
                          <button
                            disabled={busy}
                            onClick={() => {
                              setQuery(r.instruction);
                              void previewWorkflow(r.instruction);
                            }}
                          >
                            {r.name}
                          </button>{" "}
                          {r.instruction}{" "}
                          <button
                            disabled={busy}
                            onClick={() => reviseRoutine(r)}
                          >
                            {text("Edit routine", "تعديل الإجراء")}
                          </button>
                          <button
                            disabled={busy}
                            onClick={() => scheduleRoutine(r)}
                          >
                            {r.daily
                              ? text("Stop daily check", "إيقاف الفحص اليومي")
                              : text("Check daily", "فحص يومي")}
                          </button>
                          {r.daily && (
                            <span>
                              {" "}
                              {r.outcome} · {r.checked} · {r.eligible || 0}{" "}
                              {r.revision !== undefined &&
                              r.revision !== revision
                                ? text(" · Recheck required", " · أعد الفحص")
                                : ""}
                            </span>
                          )}
                          <button
                            disabled={busy}
                            onClick={() => changeRoutine(r.id, r.version || 0)}
                          >
                            {text("Remove", "حذف")}
                          </button>
                        </p>
                      ))}
                    </details>
                  )}
                  {["admin", "finance"].includes(role) && (
                    <p className="lf-helper">
                      {text(
                        "Try “Show cash forecast”, “Explain invoice differences” or “Prepare payments for” followed by an exact supplier name or ID.",
                        "جرب «اعرض توقعات النقد» أو «شرح فروقات الفواتير» أو «جهز دفعات المورد» ثم الاسم أو الرقم.",
                      )}
                      <button
                        disabled={busy || !query.trim()}
                        onClick={submitSearch}
                      >
                        {text("Review request", "مراجعة الطلب")}
                      </button>
                    </p>
                  )}
                  <p className="lf-helper">
                    {text(
                      "Try “buy 20 units of Cartons” or “which orders are late?” Review every suggestion before saving.",
                      "جرّب طلب ٢٠ وحدة أو استعرض التوريدات المتأخرة. راجع المقترحات قبل الحفظ.",
                    )}
                  </p>
                  {query.trim() && modelReady && (
                    <div className="lf-routines">
                      <button disabled={busy} onClick={planLocally}>
                        <Sparkles size={15} />
                        {text("Plan with on-device AI", "تخطيط بالذكاء المحلي")}
                      </button>
                      <p className="lf-helper">
                        {text(
                          "Uses your typed request and permitted action names only.",
                          "يستخدم الطلب المكتوب وأسماء الإجراءات المتاحة فقط.",
                        )}
                      </p>
                      {suggested.length > 0 && (
                        <div className="lf-catalog">
                          {suggested.map((c, i) => (
                            <button
                              key={c.kind + c.key}
                              disabled={busy}
                              onClick={() => choose(c)}
                            >
                              {i + 1}. {c.label}
                              <ArrowRight size={15} />
                            </button>
                          ))}
                          {suggested.length > 1 &&
                            suggested.every((c) =>
                              bundleOptions.includes(c),
                            ) && (
                              <button
                                onClick={() =>
                                  run(
                                    "routine",
                                    undefined,
                                    undefined,
                                    suggested.map((c) => c.key),
                                  )
                                }
                              >
                                {text(
                                  "Preview combined plan",
                                  "معاينة الخطة المجمعة",
                                )}
                              </button>
                            )}
                        </div>
                      )}
                    </div>
                  )}
                  {!query && (
                    <div className="lf-tabs">
                      {[
                        ["task", "Automate", "أتمتة"],
                        ["form", "Create", "إنشاء"],
                        ["answer", "Ask", "استفسار"],
                        ["page", "Go to", "انتقال"],
                      ].map(([id, en, arabic]) => (
                        <button
                          key={id}
                          aria-pressed={tab === id}
                          onClick={() => setTab(id)}
                        >
                          {text(en, arabic)}
                        </button>
                      ))}
                    </div>
                  )}
                </>
              )}
              {state.settings.automationPaused && (
                <p className="warning">
                  {text(
                    "Automation paused. Record search and manual entry remain available.",
                    "الأتمتة متوقفة. البحث والإدخال اليدوي متاحان.",
                  )}
                </p>
              )}
              <div role="status" className="lf-result">
                {busy ? text("Preparing…", "جارٍ التحضير…") : message}
              </div>
              {blocked.map((b, i) => (
                <p key={i} className="warning">
                  {b.reference} · {b.reason}
                </p>
              ))}
              {catalog &&
                !query &&
                tab === "task" &&
                bundleOptions.length > 0 && (
                  <div className="lf-routines">
                    {routine.length > 0 && (
                      <button
                        style={{ marginBottom: 10 }}
                        disabled={busy}
                        onClick={() =>
                          run("routine", undefined, undefined, routine)
                        }
                      >
                        <Play size={14} />
                        {text("Preview my routine", "معاينة روتيني")} (
                        {routine.length})
                      </button>
                    )}
                    <details>
                      <summary>
                        {text("Customize my routine", "تخصيص روتيني")}
                      </summary>
                      <p className="lf-helper">
                        {text(
                          "Choose up to four tasks. Saved on this browser. Every run needs confirmation.",
                          "اختر أربع مهام كحد أقصى. تحفظ في المتصفح وتتطلب التأكيد.",
                        )}
                      </p>
                      {bundleOptions.map((c) => (
                        <label key={c.key}>
                          <input
                            type="checkbox"
                            checked={routine.includes(c.key)}
                            disabled={
                              busy ||
                              (!routine.includes(c.key) && routine.length >= 4)
                            }
                            onChange={() => {
                              const alternatives: Record<string, string> = {
                                replenish: "forecast",
                                forecast: "replenish",
                                purchase: "rfqDraft",
                                rfqDraft: "purchase",
                              };
                              const next = routine.includes(c.key)
                                ? routine.filter((k) => k !== c.key)
                                : [
                                    ...routine.filter(
                                      (k) => k !== alternatives[c.key],
                                    ),
                                    c.key,
                                  ];
                              customize(next);
                              try {
                                localStorage.setItem(
                                  setting,
                                  JSON.stringify(next),
                                );
                              } catch {
                                notify(
                                  text(
                                    "Available for this session only.",
                                    "متاح لهذه الجلسة فقط.",
                                  ),
                                );
                              }
                            }}
                          />
                          {c.label}
                        </label>
                      ))}
                    </details>
                  </div>
                )}
              {catalog && (
                <div className="lf-catalog">
                  {available.map((c) => {
                    const Icon = icons[c.kind];
                    return (
                      <button
                        key={c.kind + c.key}
                        disabled={busy}
                        onClick={() => choose(c)}
                      >
                        <Icon size={16} />
                        <span>
                          {c.label}
                          {c.kind === "record" && <small>{c.hint}</small>}
                        </span>
                        <ArrowRight size={15} />
                      </button>
                    );
                  })}
                  {!available.length && (
                    <p>
                      <CircleHelp size={16} />{" "}
                      {text(
                        "No matching actions for this role. Try a record ID or another category.",
                        "لا توجد إجراءات مطابقة. جرّب معرف السجل أو فئة أخرى.",
                      )}
                    </p>
                  )}
                </div>
              )}
              {answer && (
                <>
                  <h3>
                    {answer.heading} · {answer.rows.length}
                  </h3>
                  <div className="lf-catalog">
                    {answer.rows.slice(0, 25).map((r) => (
                      <button
                        key={r.id}
                        onClick={() => {
                          show(false);
                          if (answer.collection === "books") navigate("books");
                          else detail({ ...r, _collection: answer.collection });
                        }}
                      >
                        <span>
                          {r.name || r.number || r.id}
                          <small>
                            {[
                              r.reason,
                              r.due || r.expiry || r.valid,
                              r.stock != null ? r.stock + " " + r.unit : "",
                              r.balance != null
                                ? r.balance + " " + r.currency
                                : "",
                              r.supplier &&
                                state.suppliers.find(
                                  (s: Row) => s.id === r.supplier,
                                )?.name,
                            ]
                              .filter(Boolean)
                              .join(" · ")}
                          </small>
                        </span>
                        <ArrowUpRight size={16} />
                      </button>
                    ))}
                  </div>
                  <button
                    onClick={() => {
                      show(false);
                      navigate(answer.collection);
                    }}
                  >
                    {text("Open register", "فتح السجل")}
                  </button>
                </>
              )}
              {active && !catalog && <h3>{active.label}</h3>}
              {taskKey === "cashReview" && (
                <CashReview
                  initial
                  ar={ar}
                  revision={revision}
                  company={state.settings.company}
                  api={api}
                  refresh={refresh}
                  download={download}
                />
              )}
              {diagnostics && (
                <section>
                  <p>
                    {text(
                      "Read-only checks. Expand a bill to inspect its sources. Matching never posts or pays a bill.",
                      "فحص للقراءة فقط. افتح الفاتورة لمراجعة مصادرها. لا تقوم المطابقة بالترحيل أو الدفع.",
                    )}
                  </p>
                  <button disabled={busy} onClick={() => run("invoiceChecks")}>
                    {text("Refresh checks", "تحديث الفحص")}
                  </button>
                  {diagnostics.revision !== revision ? (
                    <p>
                      {text(
                        "Refresh changed records.",
                        "حدث السجلات المتغيرة.",
                      )}
                    </p>
                  ) : (
                    <>
                      <p>
                        {diagnostics.rows.length} ·{" "}
                        {text("Need review", "تحتاج مراجعة")}{" "}
                        {
                          diagnostics.rows.filter((r: Row) => r.errors.length)
                            .length
                        }
                      </p>
                      {diagnostics.rows.some((r: Row) => r.needsRefresh) && (
                        <button disabled={busy} onClick={() => run("match")}>
                          {text(
                            "Preview updated matches",
                            "معاينة المطابقات المحدثة",
                          )}
                        </button>
                      )}
                      {diagnostics.rows.map((r: Row) => (
                        <InvoiceEvidence
                          key={r.invoice}
                          r={r}
                          ar={ar}
                          open={openRecord}
                        />
                      ))}
                    </>
                  )}
                </section>
              )}
              {taskKey === "rfqDraft" && plan && (
                <p>
                  {text(
                    "One qualified assigned supplier per request. Deadline in seven days. No messages will be sent.",
                    "مورد مؤهل واحد لكل طلب. المهلة سبعة أيام. لن ترسل رسائل.",
                  )}
                </p>
              )}
              {taskKey === "routine" && plan && (
                <p>
                  {text(
                    "Up to six per category. No message delivery, approval or payment release.",
                    "حتى ستة لكل فئة. لا إرسال أو اعتماد أو صرف دفعات.",
                  )}
                </p>
              )}
              {documents.map((job) => (
                <section key={job.document}>
                  <h3>{job.name}</h3>
                  {Object.entries(job.fields).map(([key, field]) => {
                    const { value, confidence } = field as Row;
                    return (
                      <p key={key}>
                        {key} · {String(value ?? "")}{" "}
                        {typeof confidence === "number" && (
                          <>
                            · {text("Confidence", "درجة الثقة")}{" "}
                            {Math.round(confidence * 100)}%
                          </>
                        )}
                      </p>
                    );
                  })}
                  <button
                    disabled={busy}
                    onClick={() => {
                      show(false);
                      reviewInvoice(job.fields);
                    }}
                  >
                    {text(
                      "Review invoice details and select PO",
                      "مراجعة بيانات الفاتورة واختيار أمر الشراء",
                    )}
                  </button>
                </section>
              ))}
              {comparisons?.basketComparisons.map(
                (basket: Row, index: number) => (
                  <section key={index}>
                    <h3>
                      {basket.lines
                        .map((l: Row) =>
                          [
                            state.items.find((item: Row) => item.id === l.item)
                              ?.name || l.item,
                            l.qty,
                          ].join(" × "),
                        )
                        .join(" · ")}
                    </h3>
                    {basket.offers.map((o: Row) => (
                      <p key={o.quote}>
                        {
                          state.suppliers.find((s: Row) => s.id === o.supplier)
                            ?.name
                        }{" "}
                        · {o.quote} · {o.total} {o.currency} · {o.baseTotal}{" "}
                        {comparisons.baseCurrency} ·{" "}
                        {text("Lead time (days)", "مدة التوريد بالأيام")}{" "}
                        {o.leadDays} ·{" "}
                        {text("Payment terms (days)", "أجل السداد بالأيام")}{" "}
                        {o.paymentDays} ·{" "}
                        <button
                          disabled={busy || !o.qualified}
                          onClick={() => run("award", o.quote)}
                        >
                          {o.qualified
                            ? text(
                                "Preview draft PO",
                                "معاينة مسودة أمر الشراء",
                              )
                            : text(
                                "Qualification required",
                                "يلزم تأهيل المورد",
                              )}
                        </button>
                      </p>
                    ))}
                  </section>
                ),
              )}
              {plan && (
                <>
                  {plan.instruction && (
                    <section className="lf-review">
                      <strong>{plan.instruction}</strong>
                      {plan.report.map((row: Row, index: number) => (
                        <p key={index}>
                          {index + 1}. {actionNames[row.action] || row.action}{" "}
                          {row.target} · {row.count} {text("eligible", "مؤهل")}
                        </p>
                      ))}
                      <p>
                        {text(
                          "Confirm the entire sequence together. A changed record cancels this preview.",
                          "تأكيد كامل الخطوات. أي تعديل في السجلات يلغي هذه المعاينة.",
                        )}
                      </p>
                    </section>
                  )}
                  {plan.original && (
                    <section className="lf-review">
                      <strong>
                        {text("Original request", "الطلب الأصلي")}
                      </strong>
                      <p>
                        {plan.original} {plan.attached}
                      </p>
                      {plan.scopeRows ? (
                        <>
                          <p>
                            {text(
                              "Proposal only. Requires independent approval. No bank transfer.",
                              "مقترح فقط. يتطلب موافقة مستقلة دون تحويل مصرفي.",
                            )}
                          </p>
                          {plan.scopeRows.map((r: Row) => (
                            <p key={r.key}>
                              {r.name} · {r.id} · {r.number} · {r.due} ·{" "}
                              <bdi dir="ltr">
                                {r.gross} − {r.applied} = {r.balance}{" "}
                                {r.currency}
                              </bdi>
                            </p>
                          ))}
                        </>
                      ) : (
                        <>
                          {text("Recipients", "المستلمون")}{" "}
                          {
                            new Set(
                              plan.steps
                                .flatMap((s: Row) =>
                                  s.effects.map((e: Row) => e.recipient),
                                )
                                .filter(Boolean),
                            ).size
                          }
                        </>
                      )}
                    </section>
                  )}
                  {plan.eligible != null && (
                    <p>
                      {plan.method || ""} · {text("Eligible", "مؤهل")}{" "}
                      {plan.eligible} · {text("Selected", "محدد")}{" "}
                      {plan.selected} · {text("Remaining", "متبقي")}{" "}
                      {plan.remaining}
                    </p>
                  )}
                  <p className="lf-helper">
                    {text("Preview expires", "تنتهي المعاينة")}{" "}
                    {new Date(plan.expires).toLocaleTimeString(
                      ar ? "ar-AE" : "en",
                      { hour: "2-digit", minute: "2-digit" },
                    )}{" "}
                    · {text("No changes yet", "لم يتم حفظ أي تغييرات")}
                  </p>
                  {taskKey === "routeOrders" && !plan.intent && (
                    <p className="notice">
                      {text(
                        "Confirm to create and submit these orders in the background. The agent stops at approval. Requests outside this batch",
                        "أكد لإنشاء هذه الأوامر وإرسالها في الخلفية. يتوقف الوكيل عند الموافقة. الطلبات خارج الدفعة",
                      )}{" "}
                      · {plan.remaining}
                    </p>
                  )}
                  {plan.intent === "itemRequest" && (
                    <p>
                      {text(
                        "Creates a requisition for approval. Quantity is in the item’s base unit.",
                        "إنشاء طلب شراء للموافقة بالوحدة الأساسية للصنف.",
                      )}
                    </p>
                  )}
                  {plan.tasks?.length > 0 && (
                    <div className="notice">
                      <strong>
                        {plan.tasks.length}{" "}
                        {text("tasks in one confirmation", "مهام بتأكيد واحد")}
                      </strong>
                      <ol>
                        {plan.tasks.map((task: Row) => (
                          <li key={task.task}>
                            {task.instruction} · {task.count}{" "}
                            {text("steps", "خطوات")}
                          </li>
                        ))}
                      </ol>
                      {plan.intent !== "emailQuote" && (
                        <button disabled={busy} onClick={() => reset()}>
                          {text("Edit instructions", "تعديل التعليمات")}
                        </button>
                      )}
                      {plan.intent === "emailQuote" && (
                        <p>
                          {text(
                            "These offers have not been authenticated. Verify terms and supplier identity. Skipped messages",
                            "تحقق من هوية المورد وشروط العرض. الرسائل المتخطاة",
                          )}{" "}
                          · {plan.rejected}
                        </p>
                      )}
                    </div>
                  )}
                  {plan.steps.some(
                    (s: Row) => s.action === "afterApproval",
                  ) && (
                    <p className="warning">
                      {text(
                        "Wait up to seven days for every order in this batch to be approved, then queue the displayed messages. Stopping the wait leaves submitted orders in place.",
                        "انتظار موافقة جميع الأوامر حتى سبعة أيام ثم إدراج الرسائل المعروضة للإرسال. إيقاف الانتظار لا يلغي الأوامر.",
                      )}
                    </p>
                  )}
                  {plan.steps.some(
                    (s: Row) => s.action === "queueSupplierMessage",
                  ) && (
                    <p className="warning">
                      {text(
                        "Confirmation queues these messages for delivery through the configured provider.",
                        "سيتم وضع الرسائل في قائمة الإرسال بعد التأكيد.",
                      )}
                    </p>
                  )}
                  <h3>
                    {text(
                      "Review proposed changes",
                      "مراجعة التغييرات المقترحة",
                    )}
                  </h3>
                  {plan.steps.map((step: Row, i: number) => (
                    <section className="lf-preview" key={i}>
                      {step.task && (
                        <small>
                          {text("Task ", "المهمة ")}
                          {step.task} · {text("Step ", "الخطوة ")}
                          {i + 1}
                        </small>
                      )}
                      {step.evidence && (
                        <InvoiceEvidence
                          r={step.evidence}
                          ar={ar}
                          open={openRecord}
                        />
                      )}
                      {step.action === "quote" && (
                        <p>
                          {step.data.rfq} · {text("Valid through", "صالح حتى")}{" "}
                          {step.data.valid} ·{" "}
                          {text("Lead days", "أيام التوريد")}{" "}
                          {step.data.leadDays} ·{" "}
                          {text("Payment days", "أيام السداد")}{" "}
                          {step.data.paymentDays} · {text("Freight", "الشحن")}{" "}
                          {step.data.freight} {step.data.currency} ·{" "}
                          {text("Tax", "الضريبة")} {step.data.tax}%
                        </p>
                      )}
                      {taskKey !== "routeOrders" &&
                        !plan.instruction &&
                        plan.steps.length > 1 && (
                          <label className="lf-check">
                            <input
                              type="checkbox"
                              disabled={busy}
                              checked={selected.includes(step.token)}
                              onChange={() =>
                                pick((prev) =>
                                  prev.includes(step.token)
                                    ? prev.filter((v) => v !== step.token)
                                    : [...prev, step.token],
                                )
                              }
                            />
                            {text("Include", "تضمين")}
                          </label>
                        )}
                      <small>
                        {ar
                          ? arabicLabel(actionNames[step.action] || step.action)
                          : actionNames[step.action] || step.action}
                      </small>
                      <strong>
                        {step.data.id ||
                          step.data.item ||
                          step.data.source ||
                          step.data.statement ||
                          step.data.note ||
                          (step.action === "paymentProposal"
                            ? text(
                                "Payment proposal for independent review",
                                "مقترح سداد للمراجعة المستقلة",
                              )
                            : text("Stock shortage", "نقص المخزون"))}
                      </strong>
                      {step.effects.map((r: Row) => (
                        <div key={r.id}>
                          <p>
                            {r.number || r.id}
                            {r.status ? " · " + r.status : ""}{" "}
                            {r.reason ? " · " + r.reason : ""}{" "}
                            {
                              state.suppliers.find(
                                (s: Row) => s.id === r.supplier,
                              )?.name
                            }{" "}
                            {r.total ?? r.amount} {r.currency}
                          </p>
                          {r.before != null && (
                            <p>
                              {step.data.item} · {r.before} → {r.after}
                            </p>
                          )}
                          {step.data.reason && <p>{step.data.reason}</p>}
                          {r.customer && <p>{r.customer}</p>}
                          {(r.item || r.output) && (
                            <p>
                              {r.item || r.output} · {r.remaining ?? r.qty}{" "}
                              {r.warehouse}
                            </p>
                          )}
                          {r.due && (
                            <p>
                              {text("Due", "الاستحقاق")} · {r.due}
                            </p>
                          )}
                          {r.approvalRoute && (
                            <p>{r.approvalRoute.stages.join(" → ")}</p>
                          )}
                          {r.bankLedger && (
                            <p>
                              {state.ledgers.find(
                                (l: Row) => l.id === r.bankLedger,
                              )?.name || r.bankLedger}{" "}
                              · {r.scheduledFor || r.date} · {r.reference}{" "}
                              {r.transaction}
                            </p>
                          )}
                          {r.recipient && (
                            <div>
                              <p>
                                {r.channel} · {r.recipient}
                              </p>
                              <strong>{r.subject}</strong>
                              <p style={{ whiteSpace: "pre-wrap" }}>{r.body}</p>
                            </div>
                          )}
                          {r.lines?.map((l: Row, n: number) => (
                            <p key={n}>
                              {l.invoice ? (
                                [
                                  l.invoice,
                                  state.suppliers.find(
                                    (s: Row) => s.id === l.supplier,
                                  )?.name,
                                  l.amount,
                                  l.currency,
                                  l.due,
                                ].join(" · ")
                              ) : (
                                <>
                                  {state.items.find((s: Row) => s.id === l.item)
                                    ?.name || l.item}{" "}
                                  · {l.qty}{" "}
                                  {
                                    state.items.find(
                                      (i: Row) => i.id === l.item,
                                    )?.unit
                                  }{" "}
                                  × {l.price}
                                </>
                              )}
                            </p>
                          ))}
                        </div>
                      ))}
                    </section>
                  ))}
                  {dirty ? (
                    <button
                      className="primary"
                      disabled={!selected.length || busy}
                      onClick={() =>
                        run(
                          taskKey,
                          plan.quote,
                          selected,
                          custom.length ? custom : undefined,
                          plan.itemIds,
                        )
                      }
                    >
                      {text("Refresh selected preview", "تحديث المعاينة")} (
                      {selected.length})
                    </button>
                  ) : (
                    <button
                      className="primary lf-confirm"
                      disabled={busy}
                      onClick={() => run()}
                    >
                      <Check size={15} />
                      {text(
                        taskKey === "routeOrders"
                          ? "Confirm and delegate"
                          : "Confirm reviewed actions",
                        "تأكيد الإجراءات المعروضة",
                      )}{" "}
                      ({plan.steps.length})
                    </button>
                  )}
                </>
              )}
            </div>
          </section>
        </div>
      )}
    </>
  );
}
