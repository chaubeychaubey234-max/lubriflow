"use client";
import {TeamCentre,SupplierDesk} from "./team-centre";
import FieldEditor from "./field-editor";
import AmendmentForm from "./amendment-form";
import PurchasingView from "./purchasing-view";
import CashReview from "./cash-review";
import OperationsCentre from "./operations-centre";
import { arabicLabel } from "./arabic";
import { voucher } from "./voucher.mjs";
import AccountingWorkbench from "./accounting-workbench";
import ProcurementDashboard from "./procurement-dashboard";
import MaterialPlanner from "./material-planner";
import CompanySetup from "./company-setup";
import BankSplit from "./bank-split";
import { useEffect, useState, useCallback, useRef } from "react";
import AccountSecurity from "./security";
import { useDialogFocus } from "./use-dialog-focus";
import AssistPanel from "./assist-panel";
import Overview from "./overview";
import {tasks,contexts,type Launch} from "./workspace-actions";
import {FileText,Inbox,Send,Users,Boxes,Truck,ShoppingCart,BookOpen,Receipt,Tags,ChartNoAxesCombined,CreditCard,RotateCcw,Landmark,Factory,ScrollText,MessageCircle,Clock3,FileCheck2,ClipboardCheck,Archive,FilePlus2,PackageOpen,Handshake,Layers3,Sparkles} from "lucide-react";
import { visiblePage } from "./navigation.mjs";
import {
  ArrowUpRight,
  ChevronRight,
  Plus,
  Search,
  RefreshCw,
  LogOut,
  Package,
  ClipboardList,
  Settings,
  CheckCircle2,
  LayoutDashboard,
  X,
  Download,
  Workflow,
  Wallet,
} from "lucide-react";
import {
  forms,
  labels,
  pages,
  Row,
  Field,
  total,
  money,
  localDate,
} from "./forms";

class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
  ) {
    super(message);
  }
}

function companyHeaders(): Record<string, string> {
  const company = sessionStorage.getItem('lubriflow-company');
  return company ? {'X-Lubriflow-Company': company} : {};
}

async function downloadDocument(id: string, name: string) {
  const response = await fetch('/api/documents/' + encodeURIComponent(id), {credentials: 'same-origin', headers: companyHeaders()});
  if (!response.ok) throw new Error('Document access failed. Refresh company access and retry.');
  const url = URL.createObjectURL(await response.blob());
  const link = document.createElement('a');
  link.href = url;
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

async function api(path: string, body?: unknown, method?: string) {
  if (['/auth/login', '/auth/logout'].includes(path)) sessionStorage.removeItem('lubriflow-company');
  const isFile = body instanceof FormData;
  const startup = ["/auth/me", "/auth/sso/config", "/auth/login", "/companies", "/workspace", "/portal"].includes(path);
  const controller = startup ? new AbortController() : undefined;
  const timer = controller && window.setTimeout(() => controller.abort(), path === "/auth/me" ? 12000 : 30000);
  try {
  const response = await fetch("/api" + path, {
    signal: controller?.signal,
    method: method || (body ? "POST" : "GET"),
    credentials: "same-origin",
    headers: {
      ...(!path.startsWith('/auth/') ? companyHeaders() : {}),
      ...(body ? { "X-Lubriflow-Request": "1" } : {}),
      ...(body && !isFile ? { "Content-Type": "application/json" } : {}),
    },
    body: body ? (isFile ? body : JSON.stringify(body)) : undefined,
  });
  const out = await response.json();
  if (!response.ok)
    throw new ApiError(
      typeof out.detail === "string"
        ? out.detail
        : JSON.stringify(out.detail || "Request failed."),
      response.status,
    );
  return out;
  } catch (error) {
    if (controller?.signal.aborted) throw new Error("Connection timed out. Reload the page to check your session.");
    if (startup && (error instanceof SyntaxError || error instanceof TypeError))
      throw new Error("Could not reach LubriFlow. Check your connection and reload the page.");
    throw error;
  } finally {
    window.clearTimeout(timer);
  }
}
const permissions: Record<string, string[]> = {
  requester: ["adjustRequest","requisition", "comment"],
  buyer: ["adjustRequest","reschedulePO",
    "createRFQ", "closeRFQ", "queueSupplierMessage", "cancelSupplierMessage",
    "supplier",
    "editSupplier",
    "item",
    "editItem",
    "requisition",
    "quote",
    "award",
    "order",
    "editOrder",
    "submit",
    "convert",
    "dispatch",
    "ack",
    "cancel",
    "close",
    "preclose",
    "priceAgreement",
    "comment",
  ],
  approver: ["approvePR", "rejectPR", "approve", "reject", "comment", "approveStockCount"],
  stores: ["receipt", "return", "stockIssue", "stockTransfer", "comment", "stockCount", "reserveStock", "releaseReservation", "relocateStock", "consumeProduction", "finishProduction"],
  production: ["bom", "productionOrder", "releaseProduction", "consumeProduction", "finishProduction", "cancelProduction", "reserveStock", "releaseReservation"],
  quality: ["accept", "rejectReceipt", "comment", "stockDisposition"],
  sales: ["salesOrder", "deliverSale", "salesInvoice", "customerPayment", "comment", "salesQuote", "convertSalesQuote", "salesReturn", "customerCredit", "reserveStock", "releaseReservation", "closeSalesOrder"],
  finance: ["changeBillDue",
    "landedCost", "customerCredit", "confirmOpeningCost",
    "approve",
    "invoice",
    "editInvoice",
    "voidInvoice",
    "match",
    "post",
    "pay",
    "reversePayment",
    "credit",
    "journal",
    "reverseJournal",
    "account",
    "linkSubmission",
    "rejectSubmission",
    "bankStatement",
    "bankStatementImport",
    "reconcileBank",
    "reconcileBankGroup",
    "asset",
    "depreciate",
    "exchangeRate",
    "taxWorkpaper",
    "closePeriod",
    "closeYear",
    "comment",
  ],
};
const can = (actor: Row | null, action: string) =>
  actor?.custom ? actor.custom.includes(action) : actor?.role === "admin" || !!permissions[actor?.role || ""]?.includes(action);
const currencyStep = (currency: string) =>
  ["BHD", "IQD", "JOD", "KWD", "LYD", "OMR", "TND"].includes(currency.toUpperCase()) ? "0.001" :
  ["BIF", "CLP", "DJF", "GNF", "JPY", "KMF", "KRW", "PYG", "RWF", "UGX", "VND", "VUV", "XAF", "XOF", "XPF"].includes(currency.toUpperCase()) ? "1" : "0.01";
const arabicPageTitles: Record<string, string> = {
  stockCounts: "جرد المخزون", reservations: "حجوزات المخزون", landedCosts: "تكاليف الاستيراد والشحن",
  salesQuotes: "عروض أسعار العملاء", salesReturns: "مرتجعات العملاء", customerCredits: "إشعارات دائنة للعملاء",
  boms: "قوائم المواد", productionOrders: "أوامر الإنتاج", rfqs: "طلبات عروض الأسعار",
  communications: "رسائل الموردين", returns: "مرتجعات الموردين", credits: "إشعارات دائنة من الموردين",
  payments: "سجل المدفوعات", deliveries: "تسليمات العملاء", customerPayments: "مقبوضات العملاء",
  bankStatements: "التسوية المصرفية", assets: "الأصول الثابتة", suppliers: "الموردون",
  prices: "اتفاقيات الأسعار", portalSubmissions: "التعاون مع الموردين", drafts: "المسودات", audit: "سجل التدقيق",
  overview: "نظرة عامة", requisitions: "طلبات الشراء", quotes: "عروض الموردين", orders: "أوامر الشراء",
  receipts: "استلام البضائع", invoices: "فواتير الموردين", items: "المواد والمخزون", stockPositions: "مواقع المخزون",
  salesOrders: "طلبات المبيعات", salesInvoices: "فواتير المبيعات", books: "الحسابات", automation: "الأتمتة",
  procurementInsights: "تحليلات المشتريات", settings: "الإعدادات", documents: "المستندات",
};
const roleQueues: Record<string,[string,string,...string[]]>={
 admin:["Administration","الإدارة","overview","automation","audit","settings"],
 buyer:["Purchasing","المشتريات","overview","requisitions","rfqs","quotes","orders","communications"],
 approver:["Approvals","الموافقات","overview","orders","requisitions"],
 stores:["Receiving and stock","الاستلام والمخزون","overview","orders","receipts","stockPositions","stockCounts","returns"],
 quality:["Quality checks","فحص الجودة","overview","receipts","returns","stockPositions"],
 finance:["Finance","المالية","overview","invoices","books","payments","bankStatements","credits"],
 requester:["Purchase requests","طلبات الشراء","overview","requisitions","drafts"],
 sales:["Sales","المبيعات","overview","salesQuotes","salesOrders","deliveries","salesInvoices","customerPayments"],
};
const sections = [
 ["Workspace","مساحة العمل","overview","drafts","procurementInsights","automation"],
 ["Purchasing","المشتريات","requisitions","rfqs","quotes","orders","receipts","invoices","returns","credits","suppliers","prices","communications","portalSubmissions","documents"],
 ["Inventory","المخزون","items","stockPositions","stockCounts","reservations","landedCosts","boms","productionOrders"],
 ["Finance","المالية","books","payments","bankStatements","assets"],
 ["Sales","المبيعات","salesQuotes","salesOrders","deliveries","salesInvoices","salesReturns","customerCredits","customerPayments"],
 ["Administration","الإدارة","audit","settings"]
];
const icons:Record<string,typeof ClipboardList>={overview:LayoutDashboard,automation:Workflow,settings:Settings,items:Package,books:BookOpen,procurementInsights:ChartNoAxesCombined,orders:ShoppingCart,requisitions:FilePlus2,rfqs:Send,quotes:FileText,receipts:PackageOpen,invoices:Receipt,returns:RotateCcw,credits:CreditCard,payments:Wallet,bankStatements:Landmark,suppliers:Users,prices:Tags,documents:Archive,communications:MessageCircle,portalSubmissions:Handshake,stockPositions:Boxes,stockCounts:ClipboardCheck,reservations:Clock3,boms:Layers3,productionOrders:Factory,deliveries:Truck,drafts:Inbox,audit:ScrollText,salesOrders:ShoppingCart,salesInvoices:FileCheck2};
export default function Workspace() {
  const refreshVersion = useRef(0);
  const [ready, setReady] = useState(false);
  useEffect(() => { setReady(true); }, []);
  const [launch,assist]=useState<Launch|null>(null);
  const [financeStart,seedFinance]=useState<{key:string;data:Row;stamp:number}>();
  function prepareForm(key:string,data:Row){
    if(key.startsWith("finance/")){
      seedFinance({key:key.slice(8),data,stamp:Date.now()});navigate("books");
    }else open(key,data);
  }
  const [team,setTeam]=useState<Row|null>(null);
  const lastTeamRead=useRef("");
  const [badge,setBadge]=useState(0);
  const [syncHint,hint]=useState("");
  const [signal,signalChange]=useState(0);
  const [navSearch,filterNav]=useState("");
  const navigate=(p:string)=>{setPage(p);setSearch("");filterNav("");window.scrollTo(0,0);};
  const [sso, setSso] = useState({ enabled: false, passwordEnabled: true });
  useEffect(() => { api("/auth/sso/config").then(setSso).catch(() => {}); }, []);
  const [actor, setActor] = useState<Row | null>(null),
    [state, setState] = useState<Row | null>(null),
    [revision, setRevision] = useState(0),
    [page, setPage] = useState("overview"),
    [search, setSearch] = useState(""),
    [message, setMessage] = useState(""),
    [busy, setBusy] = useState(false),
    [loading, setLoading] = useState(true);
  const [modal, setModal] = useState<{ action: string; data: Row } | null>(
      null,
    ),
    [values, setValues] = useState<Row>({}),
    [detail, setDetail] = useState<Row | null>(null),
    [finance, setFinance] = useState<Row | null>(null),
    [uaeVatRecon, setUaeVatRecon] = useState<Row | null>(null),
    [uaeCompliance, setUaeCompliance] = useState<Row | null>(null),
    [inventory, setInventory] = useState<Row | null>(null),
    [trace, setTrace] = useState<Row | null>(null),
    [runs, setRuns] = useState<Row[]>([]),
    [automationPreview, setAutomationPreview] = useState<Row | null>(null),
    [users, setUsers] = useState<Row[]>([]),
    [memberships, setMemberships] = useState<Row[]>([]),
    [ocr, setOcr] = useState<Row | null>(null),
    [portal, setPortal] = useState<Row | null>(null);
  const [period, setPeriod] = useState({
    start: localDate().slice(0, 4) + "-01-01",
    end: localDate(),
  });
  const [bankMatches, setBankMatches] = useState<Row | null>(null);
  const [companies, setCompanies] = useState<Row[]>([]);
  const [selectedCompany, setSelectedCompany] = useState('');
  const [mfaRequired, setMfaRequired] = useState(false);
  useEffect(()=>{
    if(!actor||actor.role==="supplier"||mfaRequired||!selectedCompany)return;
    const controller=new AbortController();
    async function listen(){
      while(!controller.signal.aborted){
        try{
          const r=await fetch("/api/team/events",{headers:companyHeaders(),signal:controller.signal});
          if(!r.ok||!r.body)return;
          const reader=r.body.getReader();
          const decoder=new TextDecoder();
          let pending="";
          while(true){
            const chunk=await reader.read();if(chunk.done)break;
            pending+=decoder.decode(chunk.value,{stream:true});
            const events=pending.split("\n\n");pending=events.pop()||"";
            if(events.some(s=>s.includes("data: refresh")))window.dispatchEvent(new Event("lf-update"))
          }
        }catch{if(controller.signal.aborted)return}
        await new Promise(resolve=>setTimeout(resolve,1500))
      }
    }
    void listen();return ()=>controller.abort()
  },[actor?.id,selectedCompany,mfaRequired])
  const [bankSelected, setBankSelected] = useState<string[]>([]);
  const [tablePages, setTablePages] = useState<Record<string, number>>({});
  useEffect(()=>{
    if(!actor||!state||actor.role==="supplier"||mfaRequired||loading)return;
    let stopped=false,checking=false;
    const check=async()=>{
      if(stopped||checking||document.hidden)return;
      checking=true;
      try{
        const clock=await api("/team/clock");
        if(stopped)return;
        if(clock.role!==actor.role||(actor.rights&&clock.rights!==actor.rights)){window.location.reload();return}
        const key=actor.id+":"+selectedCompany+":"+clock.day+":"+clock.version;
        if(!state.restricted&&lastTeamRead.current!==key){
          const summary=await api("/team");
          if(stopped)return;
          setBadge(summary.muted?0:summary.tasks.filter((x:Row)=>x.unread&&!x.snoozed).length);
          lastTeamRead.current=key;
        }
        if(clock.revision>revision||JSON.stringify(clock.custom)!==JSON.stringify(actor.custom??null)){
          if(busy||modal||detail||team||document.querySelector(".lf-veil,form:focus-within")||page!=="overview"){
            hint("Workspace updated. Finish editing and refresh.");return
          }
          const next=await api("/workspace");
          if(stopped||next.revision<revision)return;
          setState(next.state);setRevision(next.revision);setActor(next.actor);
        }
        hint("");
      }catch(e){if(!stopped)hint("Sync interrupted. Refresh your session.")}
      finally{checking=false}
    }
    void check();const id=setInterval(check,6000);window.addEventListener("lf-update",check);
    return ()=>{stopped=true;clearInterval(id);window.removeEventListener("lf-update",check)}
  },[actor,selectedCompany,revision,loading,mfaRequired,busy,modal,detail,team,page,signal,!!state]);
  const voucherDialogRef = useDialogFocus(Boolean(modal));
  const detailDialogRef = useDialogFocus(Boolean(detail));
  useEffect(() => {setTablePages({}); setBankMatches(null); setBankSelected([]);}, [page, search]);
  const saveGuard = useRef(false),
    searchRef = useRef<HTMLInputElement>(null);
  const [loginArabic,setLoginArabic] = useState(false);
  const language = (actor ? state?.settings.language === "ar" : loginArabic) ? "ar" : "en";
  const t = (s:string) => language === "ar" ? arabicLabel(s) : s;
  const pageTitle = (key: string, fallback: string) => language === "ar" ? (arabicPageTitles[key] || fallback) : fallback;
  useEffect(() => {
    document.documentElement.lang = language;
    document.documentElement.dir = language === "ar" ? "rtl" : "ltr";
  }, [language]);
  const refresh = useCallback(async () => {
    const version = ++refreshVersion.current;
    try {
      const user = await api("/auth/me");
      if (version !== refreshVersion.current) return;
      setActor((current:Row|null)=>current?.id===user.id?current:user);
      if (user.role === "supplier") {
        sessionStorage.removeItem('lubriflow-company');
        setPortal(await api("/portal"));
        return;
      }
      const directory = await api('/companies');
      if (version !== refreshVersion.current) return;
      setCompanies(directory.companies);
      let selected = sessionStorage.getItem('lubriflow-company') || '';
      if (!directory.companies.some((company: Row) => company.id === selected)) {
        selected = directory.companies.find((company: Row) => company.current)?.id || '';
        if (selected) sessionStorage.setItem('lubriflow-company', selected);
        else sessionStorage.removeItem('lubriflow-company');
      }
      setSelectedCompany(selected);
      const out = await api("/workspace");
      if (version !== refreshVersion.current) return;
      setActor(out.actor);
      setState(out.state);
      setRevision(out.revision);
      setMfaRequired(false);
    } catch (e) {
      if (version !== refreshVersion.current) return;
      const error = (e as Error).message;
      if (error === 'MFA enrollment required before privileged company access.') setMfaRequired(true);
      if (error === "Sign in required.") setActor(null);
      else setMessage(error);
    } finally {
      if (version === refreshVersion.current) setLoading(false);
    }
  }, []);
  useEffect(() => {
    refresh();
  }, [refresh]);
  useEffect(() => {
    setUaeVatRecon(null);
    setUaeCompliance(null);
  }, [selectedCompany, revision, period.start, period.end]);
  useEffect(() => {
    if (!actor || !state) {setFinance(null);return;}
    let currentRequest = true;
    const run = async () => {
      try {
        if (page === "books" && !actor.blockReports?.includes("finance") && ["admin","finance"].includes(actor.role)) {
          const result=await api("/finance?start=" + period.start + "&end=" + period.end);
          if(currentRequest) setFinance(result);
        }
        if (page === "automation") {
          setRuns(await api("/automation"));
          setAutomationPreview(await api("/automation/preview"));
        }
        if (page === "stockPositions" && !actor.blockReports?.includes("inventory")) setInventory(await api("/inventory-report"));
        if (["settings", "orders", "overview"].includes(page) && actor.role === "admin")
          setUsers(await api("/users"));
        if (page === "settings" && actor.role === "admin")
          setMemberships(await api("/companies/members"));
        if (page === "documents" && ["admin", "finance"].includes(actor.role))
          setOcr(await api("/ocr"));
      } catch (e) {
        setMessage((e as Error).message);
      }
    };
    run();
    return () => {currentRequest=false;};
  }, [page, revision, selectedCompany, actor?.id, actor?.role, period.start, period.end]);
  useEffect(()=>{setFinance(null);},[actor?.id,actor?.role,selectedCompany,period.start,period.end]);
  const open = (action: string, data: Row = {}) => {
    const today = localDate();
    setValues({
      date: today,
      supplierDate: today,
      tax: state?.settings.defaultTax || 0,
      freight: 0,
      discount: 0,
      creditDays: 30,
      leadDays: 7,
      paymentDays: 30,
      warehouse: "WH-MAIN",
      costCentre: "CC-OPS",
      purchaseLedger: "LED-PUR",
      bankLedger: "LED-BANK",
      fromWarehouse: "WH-MAIN",
      unit: "pcs",
      stock: 0,
      reorder: 0,
      target: 1,
      packSize: 1,
      minOrder: 1,
      active: true,
      collection: "warehouses",
      type: "purchase",
      channel: "email",
      intervalDays: 3,
      maxReminders: 3,
      outputQty: 1,
      conversionCost: 0,
      tracking: "none",
      sourceKind: "salesOrders",
      lines: [{ item: "", qty: 1, price: 0, discount: 0 }],
      entries: [
        { account: "LED-BANK", debit: 0, credit: 0 },
        { account: "SYS-AP", debit: 0, credit: 0 },
      ],
      ...data,
    });
    setDetail(null);
    setModal({ action, data });
    setMessage("");
  };
  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if(state?.restricted)return;
      if(team){if(e.key==="Escape")setTeam(null);return}
      if ((e.metaKey||e.ctrlKey)&&e.key.toLowerCase()==="k"&&actor&&!modal&&!detail){
        e.preventDefault();assist({});return;
      }
      if (document.querySelector(".lf-veil"))return;
      if (e.key === "Escape") {
        setModal(null);
        setDetail(null);
      }
      if (e.altKey && e.key.toLowerCase() === "g") {
        e.preventDefault();
        searchRef.current?.focus();
      }
      if (e.key === "F9") {
        e.preventDefault();
        if (can(actor, e.ctrlKey ? "invoice" : "order"))
          open(e.ctrlKey ? "invoice" : "order");
      }
      if (e.key === "F5") {
        e.preventDefault();
        refresh();
      }
      if (e.ctrlKey && e.key.toLowerCase() === "s" && modal) {
        e.preventDefault();
        document
          .querySelector<HTMLFormElement>("#voucher-form")
          ?.requestSubmit();
      }
    };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, [actor, modal, detail, state, team]);
  const pendingCommand = useRef<{
    signature: string;
    requestId: string;
  } | null>(null);
  async function command(action: string, data: Row, close = true) {
    if (saveGuard.current) return;
    saveGuard.current = true;
    setBusy(true);
    setMessage("");
    const signature = JSON.stringify([action, data]);
    if (pendingCommand.current?.signature !== signature)
      pendingCommand.current = { signature, requestId: crypto.randomUUID() };
    try {
      const out = await api("/workspace", {
        action,
        data,
        requestId: pendingCommand.current.requestId,
        revision,
      });
      setState(out.state);
      setUaeVatRecon(null);
      setRevision(out.revision);
      if (close) setModal(null);
      setDetail(null);
      setMessage("Saved successfully.");
      pendingCommand.current = null;
      return true;
    } catch (e) {
      setMessage((e as Error).message);
      if (e instanceof ApiError && e.status < 500)
        pendingCommand.current = null;
      return false;
    } finally {
      saveGuard.current = false;
      setBusy(false);
    }
  }
  async function task(fn: () => Promise<unknown>) {
    if (saveGuard.current) return;
    saveGuard.current = true;
    setBusy(true);
    setMessage("");
    try {
      await fn();
      await refresh();
      setMessage("Completed successfully.");
    } catch (e) {
      setMessage((e as Error).message);
    } finally {
      saveGuard.current = false;
      setBusy(false);
    }
  }
  function selectField(key: string, value: string) {
    setValues((old) => {
      const next = { ...old, [key]: value };
      if (key === "supplier") {
        const supplier = state?.suppliers.find((v: Row) => v.id === value);
        if (supplier)
          Object.assign(next, {
            paymentDays: supplier.creditDays,
            paymentTerms: supplier.terms,
            contact: supplier.contact,
            due: addDays(old.date || localDate(), supplier.leadDays),
            billingAddress: state?.settings.address,
            deliveryAddress:
              state?.warehouses.find((w: Row) => w.id === old.warehouse)
                ?.address || "",
          });
      }
      if (["po", "receipt", "invoice"].includes(key)) {
        const source = state?.[
          key === "po" ? "orders" : key === "receipt" ? "receipts" : "invoices"
        ].find((v: Row) => v.id === value);
        if (source) {
          const po =
            key === "po"
              ? source
              : state?.orders.find((o: Row) => o.id === source.po);
          Object.assign(next, {
            lines: source.lines.map((l: Row) => ({ ...l })),
            tax: po?.tax || 0,
            currency: po?.currency || state?.settings.currency,
            freight: source.freight || 0,
            amount: total(source),
            due: addDays(old.date || localDate(), po?.paymentDays || 30),
          });
        }
      }
      return next;
    });
  }
  function itemLine(index: number, itemId: string) {
    const item = state?.items.find((v: Row) => v.id === itemId);
    if (!item) return;
    const agreement = state?.prices.find(
      (p: Row) =>
        p.item === itemId &&
        p.supplier === values.supplier &&
        p.validFrom <= (values.date || localDate()) &&
        p.validUntil >= (values.date || localDate()),
    );
    const previous = state?.orders
      .filter(
        (o: Row) =>
          o.supplier === values.supplier &&
          [
            "Approved",
            "Issued",
            "Acknowledged",
            "Part received",
            "Received",
            "Closed",
          ].includes(o.status),
      )
      .flatMap((o: Row) => o.lines)
      .find((l: Row) => l.item === itemId);
    const source = agreement || previous || item;
    setValues((v) => ({
      ...v,
      lines: v.lines.map((l: Row, i: number) =>
        i === index
          ? {
              ...l,
              item: itemId,
              price: source.price,
              discount: source.discount || 0,
              taxRate: source.taxRate ?? item.taxRate,
              description: item.specification,
            }
          : l,
      ),
    }));
  }
  const name = (collection: string, id: string) =>
    state?.[collection]?.find((r: Row) => r.id === id)?.name || id;
  function actions(collection: string, r: Row) {
    const list: [string, string, Row?][] = [];
    if (collection === "items") list.push(["itemTracking", "Tracking / barcode", {item: r.id, tracking: r.tracking || "none", barcode: r.barcode || ""}]);
    if (collection === "stockPositions") list.push(["stockCount", "Count", {position: r.id, counted: r.qty}], ["reserveStock", "Reserve", {position: r.id}]);
    if (collection === "stockPositions") {
      list.push(["stockDisposition", "Quarantine / release", {position: r.id, status: r.status}]);
      if (r.costBasis === "Provisional opening item price" && r.version === 0) list.push(["confirmOpeningCost", "Confirm opening cost", {position: r.id, value: r.value}]);
    }
    if (collection === "stockCounts" && r.status === "Pending") list.push(["approveStockCount", "Approve variance"]);
    if (collection === "reservations" && r.status === "Active") list.push(["releaseReservation", "Release"]);
    if (collection === "salesQuotes" && r.status === "Open") list.push(["convertSalesQuote", "Convert to order"]);
    if (collection === "salesOrders" && r.status === "Open") list.push(["deliverSale", "Deliver", {order: r.id, lines: r.lines}], ["salesInvoice", "Invoice", {order: r.id, lines: r.lines}], ["closeSalesOrder", "Close"]);
    if (collection === "deliveries") list.push(["salesReturn", "Return goods", {delivery: r.id}]);
    if (collection === "salesReturns") list.push(["customerCredit", "Credit return", {return: r.id, qty: r.qty}]);
    if (collection === "salesInvoices") list.push(["customerPayment", "Record receipt", {invoice: r.id}]);
    if (collection === "productionOrders") {
      if (r.status === "Draft") list.push(["releaseProduction", "Release"]);
      if (["Released", "In progress"].includes(r.status)) {
        const remaining = r.lines.map((l: Row) => ({...l, qty: Number(l.qty) - (r.consumption || []).filter((c: Row) => c.item === l.item).reduce((n: number, c: Row) => n + Number(c.qty), 0)})).filter((l: Row) => l.qty > 0);
        if (remaining.length) list.push(["consumeProduction", "Consume materials", {id: r.id, lines: remaining}]);
        list.push(["finishProduction", "Post production output", {id: r.id, outputQty: Number(r.qty) - Number(r.outputQty || 0)}]);
      }
      if (["Draft", "Released"].includes(r.status)) list.push(["cancelProduction", "Cancel"]);
    }
    if (collection === "suppliers") list.push(["supplierMessaging", "Messaging permission", {supplier: r.id}]);
    if (collection === "rfqs" && r.status === "Open") {
      list.push(["queueSupplierMessage", "Send RFQ", {source: r.id, purpose: "rfq"}], ["closeRFQ", "Close"]);
      list.push(["quote", "Record response", {supplier: r.supplier, rfq: r.id, lines: r.lines}]);
    }
    if (collection === "orders" && ["Approved", "Issued", "Acknowledged", "Part received"].includes(r.status)) list.push(["queueSupplierMessage", "Send to supplier", {source: r.id, purpose: "po"}]);
    if (collection === "communications" && ["Queued", "Retry"].includes(r.status)) list.push(["cancelSupplierMessage", "Cancel"]);
    if (collection === "suppliers") {
      list.push(
        ["editSupplier", "Edit", r],
        [
          "approveSupplier",
          "Review qualification",
          { id: r.id, approved: r.approved, qualificationUntil: r.qualificationUntil || "", reason: "" },
        ],
      );
    }
    if (collection === "items")
      list.push(
        ["editItem", "Edit", r],
        ["stockIssue", "Issue stock", { item: r.id }],
        ["stockTransfer", "Transfer", { item: r.id }],
      );
    if (collection === "requisitions") {
      if (r.status === "Pending")
        list.push(["approvePR", "Approve"], ["rejectPR", "Reject"]);
      if (r.status === "Approved") list.push(["convert", "Create POs"]);
    }
    if (collection === "quotes" && r.status === "Received")
      list.push(["award", "Award"]);
    if (collection === "orders") {
      if (r.status === "Draft") list.push(["submit", "Submit"]);
      if (r.status === "Pending approval")
        list.push(["approve", "Approve stage"], ["reject", "Reject"]);
      if (r.status === "Pending approval" && actor?.role === "admin") {
        list.push(["delegateApproval", "Assign substitute", {id: r.id, validHours: 24}]);
        if (r.approvalDelegate) list.push(["revokeApprovalDelegation", "Revoke substitute"]);
      }
      if (r.status === "Approved") list.push(["dispatch", "Record dispatch"]);
      if (r.status === "Issued") list.push(["ack", "Acknowledge"]);
      if (
        ["Issued", "Acknowledged", "Part received", "Received"].includes(
          r.status,
        )
      )
        list.push(
          ["receipt", "Receive", { po: r.id, lines: r.lines }],
          [
            "invoice",
            "Enter bill",
            { po: r.id, lines: r.lines, currency:r.currency, freight:r.freight || 0, tax: r.tax, amount: total(r), due:addDays(localDate(),r.paymentDays ?? 30) },
          ],
          ["preclose", "Preclose", { id: r.id, lines: r.lines }],
        );
      if (r.status === "Received") list.push(["close", "Close order"]);
      if (!["Closed", "Cancelled"].includes(r.status))
        list.push(["editOrder", "Amend", r], ["cancel", "Cancel"]);
    }
    if (collection === "receipts") {
      if (["Inspection hold", "Quality hold"].includes(r.status))
        list.push(
          ["accept", "Accept inspection"],
          ["rejectReceipt", "Reject inspection"],
        );
      if (r.status === "Accepted")
        list.push(["return", "Return", { receipt: r.id, lines: r.lines }]);
    }
    if (collection === "invoices") {
      if (["Pending match", "Exception", "Matched"].includes(r.status))
        list.push(
          ["editInvoice", "Edit", r],
          ["match", "Match"],
          ["voidInvoice", "Void"],
        );
      if (r.status === "Matched") list.push(["post", "Post"]);
      if (["Posted", "Part paid"].includes(r.status))
        list.push(
          ["pay", "Record payment"],
          ["credit", "Credit", { invoice: r.id, lines: r.lines }],
        );
    }
    if (collection === "payments" && r.status !== "Reversed")
      list.push(["reversePayment", "Reverse"]);
    if (
      collection === "journal" &&
      r.manual &&
      !state?.journal.some((j: Row) => j.reversalOf === r.id)
    )
      list.push(["reverseJournal", "Reverse"]);
    if (
      collection === "portalSubmissions" &&
      r.status === "Awaiting finance review"
    )
      list.push(
        [
          "invoice",
          "Prepare voucher",
          {
            po: r.po,
            number: r.number,
            amount: r.amount,
            lines: state?.orders.find((o: Row) => o.id === r.po)?.lines || [],
          },
        ],
        ["linkSubmission", "Link voucher"],
        ["rejectSubmission", "Reject"],
      );
    return list
      .filter(([a]) => can(actor, a))
      .map(([action, label, data]) => (
        <button
          key={action}
          className="small"
          disabled={busy}
          onClick={() =>
            forms[action]
              ? open(action, data || { id: r.id })
              : command(action, data || { id: r.id })
          }
        >
          {t(label)}
        </button>
      ));
  }
  function rowsTable(collection: string, rows: Row[]) {
    const filtered = rows.filter((r) =>
      JSON.stringify(r).toLowerCase().includes(search.toLowerCase()),
    );
    const tableKey = `${page}:${collection}`;
    const pageCount = Math.max(1, Math.ceil(filtered.length / 50));
    const currentPage = Math.min(tablePages[tableKey] || 0, pageCount - 1);
    const visible = filtered.slice(currentPage * 50, (currentPage + 1) * 50);
    return (
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>{language === "ar" ? "المرجع / الاسم" : "Reference / name"}</th>
              <th>{language === "ar" ? "التاريخ / المورد" : "Date / supplier"}</th>
              <th>{language === "ar" ? "الحالة" : "Status"}</th>
              <th className="numeric">{language === "ar" ? "القيمة / الكمية" : "Value / quantity"}</th>
              <th>{language === "ar" ? "الإجراءات" : "Actions"}</th>
            </tr>
          </thead>
          <tbody>
            {visible.map((r) => (
              <tr key={r.id}>
                <td>
                  <button
                    className="link"
                    onClick={() => setDetail({ ...r, _collection: collection })}
                  >
                    {r.name || r.number || r.id}
                  </button>
                  <small>
                    {r.name || r.number ? r.id : r.note || r.action || ""}
                  </small>
                </td>
                <td>
                  {r.supplier
                    ? name("suppliers", r.supplier)
                    : r.date || r.at?.slice(0, 10) || r.actor || "—"}
                  <small>{r.po || r.reference || ""}</small>
                </td>
                <td>
                  <span
                    className={
                      "badge " +
                      (r.status === "Exception" || r.status === "Rejected"
                        ? "danger"
                        : "")
                    }
                  >
                    {t(r.status ||
                      (r.approved !== undefined
                        ? r.approved && (!r.qualificationUntil || r.qualificationUntil >= localDate())
                          ? "Qualified"
                          : r.approved ? "Qualification expired" : "Unqualified"
                        : r.active !== undefined
                          ? r.active
                            ? "Active"
                            : "Inactive"
                          : "Recorded"))}
                  </span>
                </td>
                <td className="numeric">
                  {collection === "items"
                    ? `${r.stock} ${r.unit}`
                    : r.amount !== undefined
                      ? money(r.amount,r.currency)
                      : r.lines
                        ? money(total(r),r.currency)
                        : r.price !== undefined
                          ? money(r.price)
                          : "—"}
                </td>
                <td>
                  <div className="row-actions">
                    {collection === "drafts" ? (
                      <button
                        onClick={() =>
                          open(r.kind, {
                            ...r.values,
                            id: r.record || undefined,
                          })
                        }
                      >
                        Resume draft
                      </button>
                    ) : (
                      actions(collection, r)
                    )}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {filtered.length > 50 && <nav aria-label={`${collection} pages`} className="row-actions">
          <button disabled={currentPage === 0} onClick={() => setTablePages(p => ({...p, [tableKey]: currentPage - 1}))}>Previous</button>
          <span>Page {currentPage + 1} of {pageCount} · {filtered.length} records</span>
          <button disabled={currentPage + 1 >= pageCount} onClick={() => setTablePages(p => ({...p, [tableKey]: currentPage + 1}))}>Next</button>
        </nav>}
        {!filtered.length && (
          <div className="empty">
            <FileText />
            <h3>{language === "ar" ? "لا توجد سجلات للعرض" : "No records to show"}</h3>
            <p>{language === "ar" ? "أضف سجلاً أو عدّل البحث." : "Create your first entry or adjust the search."}</p>
          </div>
        )}
      </div>
    );
  }
  function field(field: Field) {
    const key = field.key;
    const val = values[key] ?? "";
    if (field.type === "lines")
      return (
        <div className="full" key={key}>
          <h3>Item lines</h3>
          <label>{language === "ar" ? "امسح الرمز الشريطي أو رمز الصنف واضغط على إدخال" : "Scan item barcode / SKU and press Enter"}
            <input aria-label="Scan item barcode" onKeyDown={async e => {
              if (e.key !== "Enter") return;
              e.preventDefault();
              const code = e.currentTarget.value;
              e.currentTarget.value = "";
              await task(async () => {
                const result = await api("/barcode?code=" + encodeURIComponent(code));
                const item = result.item;
                setValues(v => {
                  const lines = [...(v.lines || [])];
                  const existing = lines.findIndex((l: Row) => l.item === item.id);
                  if (existing >= 0) lines[existing] = {...lines[existing], qty: Number(lines[existing].qty) + 1};
                  else { const blank = lines.findIndex((l: Row) => !l.item); const line = {item: item.id, qty: 1, price: item.price, discount: 0, taxRate: item.taxRate}; if (blank >= 0) lines[blank] = line; else lines.push(line); }
                  return {...v, lines};
                });
              });
            }} />
          </label>
          <div className="line-scroll">
            <table>
              <thead>
                <tr>
                  <th>{t("Item")}</th>
                  <th>{t("Unit")}</th>
                  <th>{t("Quantity")}</th>
                  <th>{t("Rate")}</th>
                  <th>{t("Discount %")}</th>
                  <th>{t("Tax %")}</th>
                  <th>{t("Tax treatment")}</th>
                  <th>{t("Tax profile")}</th>
                  <th>{t("Input VAT recovery %")}</th>
                  <th>{t("Bin / lot / serial / reservation")}</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {(values.lines || []).map((line: Row, index: number) => (
                  <tr key={index}>
                    <td>
                      <select
                        aria-label={t("Item")}
                        required
                        value={line.item}
                        onChange={(e) => itemLine(index, e.target.value)}
                      >
                        <option value="">{language === "ar" ? "اختر الصنف" : "Choose item"}</option>
                        {state?.items.map((i: Row) => (
                          <option key={i.id} value={i.id}>
                            {i.name} · {i.unit}
                          </option>
                        ))}
                      </select>
                    </td>
                    <td>
                      {(() => {
                        const item = state?.items.find((candidate: Row) => candidate.id === line.item);
                        const units = item ? [item.unit, ...(item.uomConversions || []).map((conversion: Row) => conversion.unit)] : [];
                        return <select aria-label="Unit" value={line.unit || item?.unit || ""} disabled={!item}
                          onChange={e => setValues(v => ({...v, lines: v.lines.map((current: Row, n: number) => n === index ? {...current, unit: e.target.value} : current)}))}>
                          {units.map((unit: string) => <option key={unit} value={unit}>{unit}</option>)}
                        </select>;
                      })()}
                    </td>
                    {["qty", "price", "discount", "taxRate"].map((k) => (
                      <td key={k}>
                        <input
                          aria-label={k}
                          type="number"
                          min={k === "qty" ? "0.000001" : "0"}
                          step={k === "qty" ? "0.000001" : k === "price" ? currencyStep(values.currency || state?.settings.currency || "AED") : "0.01"}
                          value={line[k] ?? ""}
                          onChange={(e) =>
                            setValues((v) => ({
                              ...v,
                              lines: v.lines.map((l: Row, n: number) =>
                                n === index
                                  ? {
                                      ...l,
                                      [k]:
                                        e.target.value === ""
                                          ? undefined
                                          : Number(e.target.value),
                                    }
                                  : l,
                              ),
                            }))
                          }
                        />
                      </td>
                    ))}
                    <td>
                      <select aria-label="Tax treatment" value={line.taxTreatment || ""} onChange={e => setValues(v => ({...v, lines: v.lines.map((l: Row, n: number) => n === index ? {...l, taxTreatment: e.target.value || undefined} : l)}))}>
                        <option value="">Review / unspecified</option>
                        <option value="standard">Standard-rated</option>
                        <option value="zero">Zero-rated</option>
                        <option value="exempt">Exempt</option>
                        <option value="out-of-scope">Out of scope</option>
                      </select>
                    </td>
                    <td>
                      <select aria-label="Tax profile" value={line.taxProfile || ""} onChange={e => { const profile = state?.taxProfiles.find((p: Row) => p.id === e.target.value); setValues(v => ({...v, lines: v.lines.map((l: Row, n: number) => n === index ? {...l, taxProfile: e.target.value || undefined, ...(profile ? {taxRate: profile.rate, taxTreatment: profile.treatment} : {})} : l)})); }}>
                        <option value="">Manual / no profile</option>
                        {(state?.taxProfiles || []).filter((profile: Row) => profile.active !== false).map((profile: Row) => <option key={profile.id} value={profile.id}>{profile.name} · {profile.treatment} · {profile.rate}%</option>)}
                      </select>
                    </td>
                    <td><input aria-label="Input VAT recovery percentage" type="number" min="0" max="100" step="any" value={line.inputTaxRecoveryPercent ?? ""} onChange={e => setValues(v => ({...v, lines: v.lines.map((l: Row, n: number) => n === index ? {...l, inputTaxRecoveryPercent: e.target.value === "" ? undefined : Number(e.target.value)} : l)}))} /></td>
                    <td>
                      <select aria-label="Line bin" value={line.bin || ""} onChange={e => setValues(v => ({...v, lines: v.lines.map((l: Row, n: number) => n === index ? {...l, bin: e.target.value} : l)}))}>
                        <option value="">Unassigned / automatic pick</option>
                        {state?.bins.map((b: Row) => <option key={b.id} value={b.id}>{b.name} · {name("warehouses", b.warehouse)}</option>)}
                      </select>
                      {["lot", "serial", "expiry", "reservation"].map(k => <input key={k} aria-label={"Line " + k} placeholder={k} type={k === "expiry" ? "date" : "text"} value={line[k] || ""} onChange={e => setValues(v => ({...v, lines: v.lines.map((l: Row, n: number) => n === index ? {...l, [k]: e.target.value} : l)}))} />)}
                    </td>
                    <td>
                      <button
                        type="button"
                        aria-label="Remove line"
                        onClick={() =>
                          setValues((v) => ({
                            ...v,
                            lines: v.lines.filter(
                              (_: Row, n: number) => n !== index,
                            ),
                          }))
                        }
                      >
                        <X size={14} />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <button
            type="button"
            className="small"
            onClick={() =>
              setValues((v) => ({
                ...v,
                lines: [
                  ...v.lines,
                  { item: "", qty: 1, price: 0, discount: 0 },
                ],
              }))
            }
          >
            Add item line
          </button>
          <strong className="total">
            {language==="ar"?"الإجمالي المحسوب":"Calculated total"} {money(total(values),values.currency)} {values.currency || state?.settings.currency}
          </strong>
          <p className="hint">
            Rates prefill from a valid agreement, last approved purchase, or
            item master. Review the remaining quantities before saving.
          </p>
        </div>
      );
    if (field.type === "journal")
      return (
        <div className="full" key={key}>
          {(values.entries || []).map((line: Row, n: number) => (
            <div className="journal-row" key={n}>
              <select
                aria-label="Account"
                value={line.account}
                onChange={(e) =>
                  setValues((v) => ({
                    ...v,
                    entries: v.entries.map((l: Row, i: number) =>
                      i === n ? { ...l, account: e.target.value } : l,
                    ),
                  }))
                }
              >
                {finance?.accounts.map((a: Row) => (
                  <option value={a.id} key={a.id}>
                    {a.name}
                  </option>
                ))}
              </select>
              {["debit", "credit"].map((k) => (
                <input
                  key={k}
                  aria-label={k}
                  placeholder={k}
                  type="number"
                  step=".01"
                  min="0"
                  value={line[k]}
                  onChange={(e) =>
                    setValues((v) => ({
                      ...v,
                      entries: v.entries.map((l: Row, i: number) =>
                        i === n ? { ...l, [k]: e.target.value } : l,
                      ),
                    }))
                  }
                />
              ))}
            </div>
          ))}
          <button
            type="button"
            onClick={() =>
              setValues((v) => ({
                ...v,
                entries: [
                  ...v.entries,
                  { account: "LED-BANK", debit: 0, credit: 0 },
                ],
              }))
            }
          >
            Add journal line
          </button>
        </div>
      );
    return (
      <label key={key} className={field.type === "textarea" ? "full" : ""}>
        {t(field.label)}
        {field.type === "checkbox" ? (
          <input
            type="checkbox"
            checked={!!val}
            onChange={(e) =>
              setValues((v) => ({ ...v, [key]: e.target.checked }))
            }
          />
        ) : field.type === "select" || field.type === "options" ? (
          <select
            value={val}
            onChange={(e) => selectField(key, e.target.value)}
          >
            <option value="">{language === "ar" ? "اختر…" : "Choose…"}</option>
            {(field.options || (field.source === "approvalUsers" ? users.filter(u => u.active) : key === "bankLedger" ? state?.ledgers.filter((l: Row) => l.active !== false && ["bank", "cash"].includes(l.type)) : state?.[field.source || ""]) || []).map(
              (r: Row | string) =>
                typeof r === "string" ? (
                  <option key={r} value={r}>
                    {r}
                  </option>
                ) : (
                  <option key={r.id} value={r.id}>
                    {r.name || r.number || r.id}
                    {r.status ? " · " + t(r.status) : ""}
                  </option>
                ),
            )}
          </select>
        ) : field.type === "textarea" ? (
          <textarea
            value={val}
            onChange={(e) =>
              setValues((v) => ({ ...v, [key]: e.target.value }))
            }
          />
        ) : (
          <input
            type={field.type || "text"}
            step="any"
            value={val}
            onChange={(e) =>
              setValues((v) => ({
                ...v,
                [key]:
                  field.type === "number" && e.target.value !== ""
                    ? Number(e.target.value)
                    : e.target.value,
              }))
            }
          />
        )}
      </label>
    );
  }
  if (loading && actor) return <main className="loading"><div role="status">
    {loginArabic ? "جارٍ فتح مساحة العمل…" : "Opening your workspace…"}{" "}
    <a href="/?retry=workspace">{loginArabic ? "إعادة التحميل" : "Reload"}</a>
  </div></main>;
  if (actor && mfaRequired) return <main className="panel"><h1>Secure your company access</h1><p>Enable two-step verification to use your administrator or finance role.</p><AccountSecurity /><button onClick={() => refresh()}>Continue after setup</button><button onClick={async () => {await api('/auth/logout', {}); window.location.reload();}}>Sign out</button></main>;
  if (!actor)
    return (
      <main className="login" dir={language==="ar"?"rtl":"ltr"}>
        <div className="login-art">
          <span className="brand-mark">LF</span>
          <h1>
            {loginArabic ? "تحكّم في كل" : "Control every"}
            <br />
            {loginArabic ? "عملية شراء." : "purchase."}
          </h1>
          <p>{loginArabic ? "من أول طلب حتى الاستلام النهائي." : "From the first request to the final receipt."}</p>
          <div className="login-rule" />
          <span>{loginArabic ? "المشتريات · المخزون · المالية" : "PROCUREMENT · INVENTORY · FINANCE"}</span>
        </div>
        <form
          className="login-card"
          method="post"
          onSubmit={async (e) => {
            e.preventDefault();
            if (!ready || busy) return;
            refreshVersion.current += 1;
            const data = new FormData(e.currentTarget);
            setMessage("");
            setBusy(true);
            try {
              await api("/auth/login", Object.fromEntries(data));
              setLoading(true);
              await refresh();
            } catch (err) {
              setLoading(false);
              setMessage((err as Error).message);
            } finally {
              setBusy(false);
            }
          }}
        >
          <button type="button" lang={loginArabic?"en":"ar"} onClick={()=>setLoginArabic(!loginArabic)}>{loginArabic?"English":"العربية"}</button>
          <span className="eyebrow">{loginArabic?"مساحة عمل LubriFlow":"LUBRIFLOW WORKSPACE"}</span>
          <h2>{loginArabic?"مرحباً بعودتك":"Welcome back"}</h2>
          <p>{loginArabic?"سجّل الدخول بحساب الشركة.":"Sign in with your company account."}</p>
          {sso.enabled && <a className="primary" href="/api/auth/sso/login">{loginArabic?"الدخول الموحد للشركة":"Continue with company SSO"}</a>}
          {sso.passwordEnabled && <>
          <label>
            {t("Email")}
            <input name="email" type="email" autoComplete="username" disabled={!ready} required />
          </label>
          <label>
            {loginArabic?"كلمة المرور":"Password"}
            <input
              name="password"
              disabled={!ready}
              type="password"
              autoComplete="current-password"
              required
            />
          </label>
          <label>
            {loginArabic?"رمز المصادقة أو الاسترداد (اختياري)":"Authenticator or recovery code (optional)"}
            <input
              name="code"
              type="password"
              disabled={!ready}
              maxLength={100}
              autoComplete="one-time-code"
              autoCapitalize="none"
              placeholder={loginArabic ? "اتركه فارغاً عند الدخول لأول مرة" : "Leave blank for first sign-in"}
              spellCheck={false}
            />
            <small>{loginArabic ? "مطلوب فقط إذا فعّلت المصادقة الثنائية مسبقاً. بعد الدخول، سيُطلب من المسؤول إعدادها." : "Only required if you already enabled two-step verification. New administrators set it up after signing in."}</small>
          </label>
          <button className="primary" disabled={busy || !ready}>
            {loginArabic ? (busy?"جارٍ تسجيل الدخول…":"تسجيل الدخول") : (busy ? "Signing in…" : "Sign in")}
            <ArrowUpRight size={18} />
          </button>
          </>}
          {!ready && <p role="status">
            {loginArabic ? "جارٍ تجهيز تسجيل الدخول…" : "Preparing sign-in…"}{" "}
            <a href="/?retry=signin">{loginArabic ? "إعادة التحميل" : "Reload sign-in"}</a>
          </p>}
          <noscript>Enable JavaScript and reload this page to sign in.</noscript>
          {message && (
            <p role="alert" className="error">
              {message}
            </p>
          )}
          <small>{loginArabic?"يدير المسؤول صلاحيات الوصول إلى الشركة.":"Your administrator manages company access."}</small>
        </form>
      </main>
    );
  if (actor.role === "supplier")
    return (
      <main className="portal">
        <header>
          <h1>{portal?.company} · Supplier portal</h1>
          <button
            onClick={() =>
              task(async () => {
                await api("/auth/logout", {});
                setActor(null);
              })
            }
          >
            Sign out
          </button>
        </header>
        {portal&&<SupplierDesk api={api} portal={portal} refresh={refresh}/>}
        <p>{portal?.supplier} · Your orders and invoice submissions</p>
        <AccountSecurity />
        {message && (
          <p role="status" className="notice">
            {message}
          </p>
        )}
        {portal?.invitations?.map((invite: Row) => (
          <section className="panel" key={invite.id}>
            <h2>Request for quotation · {invite.id}</h2>
            <p>Respond by {invite.due}. Enter prices in {invite.currency} before tax. Payment terms are 30 days.</p>
            <form onSubmit={e=>{
              e.preventDefault();
              const form = new FormData(e.currentTarget);
              const prices = Object.fromEntries(invite.lines.map((l: Row)=>[l.item,form.get(l.item)]));
              task(()=>api("/portal",{action:"quote",revision:portal.revision,requestId:crypto.randomUUID(),
                data:{rfq:invite.id,prices,valid:form.get("valid"),leadDays:form.get("leadDays"),
                      freight:form.get("freight"),note:form.get("note")}}));
            }}>
              {invite.lines.map((line: Row)=><label key={line.item}>
                {line.name} · {line.qty} {line.unit} · Unit price
                <input type="number" name={line.item} min="0.01" step="0.01" required/>
              </label>)}
              <label>Freight<input type="number" name="freight" min="0" step="0.01" defaultValue="0" required/></label>
              <label>Lead time in days<input type="number" name="leadDays" min="0" max="3650" required/></label>
              <label>Offer valid through<input type="date" name="valid" required/></label>
              <label>Notes<input name="note"/></label>
              <button disabled={busy}>Submit quotation</button>
            </form>
          </section>
        ))}
        {portal?.orders.map((o: Row) => (
          <section className="panel" key={o.id}>
            <h2>
              {o.id} <span className="badge">{o.status}</span>
            </h2>
            <p>
              Delivery {o.due} · {o.paymentTerms}
            </p>
            <table>
              <thead>
                <tr>
                  <th>Item</th>
                  <th>Quantity</th>
                  <th>Price</th>
                </tr>
              </thead>
              <tbody>
                {o.lines.map((l: Row) => (
                  <tr key={l.item}>
                    <td>{l.name}</td>
                    <td>
                      {l.qty} {l.unit}
                    </td>
                    <td>{money(l.price)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {o.status === "Issued" && !o.response && (
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  const data = Object.fromEntries(
                    new FormData(e.currentTarget),
                  );
                  task(() =>
                    api("/portal", {
                      action: "respond",
                      data: { po: o.id, ...data },
                      revision: portal.revision,
                      requestId: crypto.randomUUID(),
                    }),
                  );
                }}
              >
                <label>
                  Decision
                  <select name="decision">
                    <option value="accept">Accept order</option>
                    <option value="decline">Decline order</option>
                  </select>
                </label>
                <label>
                  Reason / note
                  <input name="note" />
                </label>
                <button disabled={busy}>Send response</button>
              </form>
            )}
            <form
              onSubmit={(e) => {
                e.preventDefault();
                const data = Object.fromEntries(new FormData(e.currentTarget));
                task(() =>
                  api("/portal", {
                    action: "submitInvoice",
                    data: { po: o.id, ...data },
                    revision: portal.revision,
                    requestId: crypto.randomUUID(),
                  }),
                );
              }}
            >
              <h3>Submit invoice for review</h3>
              <div className="grid">
                <label>
                  Invoice reference
                  <input name="number" required />
                </label>
                <label>
                  Total
                  <input
                    name="amount"
                    type="number"
                    step=".01"
                    min=".01"
                    required
                  />
                </label>
                <label>
                  Notes
                  <input name="note" />
                </label>
              </div>
              <button disabled={busy}>Submit for finance review</button>
            </form>
          </section>
        ))}
        <section className="panel">
          <h2>Submitted invoices</h2>
          {portal?.submissions.map((s: Row) => (
            <p key={s.id}>
              {s.number} · {money(s.amount)} · {s.status} {s.reviewNote}
            </p>
          ))}
        </section>
      </main>
    );
  if (!state)
    return (
      <main>
        <p role="alert">{message || "Unable to load workspace."}</p>
        <button onClick={refresh}>Retry</button>
      </main>
    );
  const permitsCSV=(key:string)=>actor.exports===null||actor.exports?.includes(key);
  const exportGroup=async(key:string,name=key)=>{
    const params=new URLSearchParams({key,revision:String(revision),start:period.start,end:period.end});
    const result=await api("/export?"+params);
    downloadCSV(name,result.rows);
  };
  if(state.restricted)return <PurchasingView exportGroup={exportGroup} state={state} actor={actor} api={api} refresh={refresh} revision={revision} companies={companies} company={selectedCompany}/>;
  const current = pages[page];
  const shortcuts=tasks.filter(([key,,,roles])=>contexts[page]?.includes(key)&&roles.split(" ").includes(actor.role));
  return (
    <div className="shell" dir={language === "ar" ? "rtl" : "ltr"}>
      <aside className="sidebar">
        <div className="brand">
          <span className="brand-mark">LF</span>
          <div>
            LubriFlow<small>{roleQueues[actor.role]?.[language==="ar"?1:0]||actor.role}</small>
          </div>
        </div>
        <div className="company">
          <span className="avatar">
            {state.settings.company.slice(0, 2).toUpperCase()}
          </span>
          <div>
            {state.settings.company}
            <small>{state.settings.currency || "Currency"} · {state.settings.country || "Global"}</small>
          </div>
        </div>
        <nav>
          {companies.length > 1 && <label>Company<select value={selectedCompany} disabled={busy || !!modal || !!detail} onChange={e => {
            sessionStorage.setItem('lubriflow-company', e.target.value);
            window.location.reload();
          }}>{companies.map(company => <option key={company.id} value={company.id}>{company.name} · {company.role}</option>)}</select></label>}
          <button onClick={()=>setTeam({})}><Users size={16}/>{language==="ar"?"مركز الفريق":"Team centre"} {badge||""}</button>
          <input className="lf-filter" placeholder={language==="ar"?"كل الوحدات":"Search all modules…"} aria-label="Find a module" value={navSearch} onChange={e=>filterNav(e.target.value)}/>
          {[[ "My daily work","عملي اليومي",...(roleQueues[actor.role]?.slice(2)||[])],...sections.map(([en,ar,...keys])=>[en,ar,...keys.filter(k=>!roleQueues[actor.role]?.slice(2).includes(k))])].map(([en,ar,...keys])=>{
            const links=keys.filter(k=>pages[k]&&visiblePage(k,actor.role,state.settings.modules)&&
             (pages[k].title+" "+pageTitle(k,pages[k].title)).toLowerCase().includes(navSearch.trim().toLowerCase()));
            if(!links.length)return null;
            return <div key={en} className="lf-navgroup"><small>{language==="ar"?ar:en}</small>
             {links.map(key=>{
               const Icon=icons[key]||ClipboardList;
               const title=pageTitle(key,pages[key].title);
               return <button key={key} title={title} aria-label={title} aria-current={page===key?"page":undefined} className={page===key?"active":""} onClick={()=>navigate(key)}>
               <Icon size={16}/>{title}<ChevronRight size={12}/></button>
             })}</div>
          })}
        </nav>
        <div className="sidebar-bottom">
          <span className="status-dot" />{" "}
          {state.settings.automationPaused?"Automation paused":state.settings.mode==="automatic"?"Automation enabled":"Review before saving"}
          <small>Policy controls apply to every entry</small>
        </div>
      </aside>
      <div className="main">
        <header className="topbar">
          <div className="breadcrumb">
            {language === "ar" ? "مساحة العمل" : "Workspace"} <ChevronRight size={13} /> {pageTitle(page, current.title)}
          </div>
          <div className="top-actions">
            <FieldEditor key={actor.id+":"+selectedCompany+":"+actor.rights} actor={actor} records={state} revision={revision} initial={current.collection} ar={language==="ar"} api={api} refresh={refresh}/>
            <AssistPanel manualOnly={actor.manualOnly||[]} workflowAllowed={!!actor.automate} revision={revision} download={downloadCSV} scope={actor.id+":"+selectedCompany} launch={launch} can={a=>can(actor,a)} page={page} title={pageTitle} navigate={navigate} detail={setDetail} create={prepareForm} key={actor.id + ":" + selectedCompany} api={api} refresh={refresh} role={actor.role} state={state} ar={language === "ar"} reviewInvoice={fields => open("invoice", {
              number: fields.InvoiceId?.value ?? "", amount: fields.InvoiceTotal?.value ?? "",
              supplierDate: fields.InvoiceDate?.value ?? "", due: fields.DueDate?.value ?? "",
            })} />
            {actor.role === "admin" && <label className="locale-select">{language === "ar" ? "اللغة" : "Language"}<select value={language} disabled={busy}
              onChange={e => command("settings", {language: e.target.value})}><option value="en">English</option><option value="ar">العربية</option></select></label>}
            <button
              className="icon-button"
              title="Refresh · F5"
              onClick={refresh}
            >
              <RefreshCw size={16} />
            </button>
            <span className="user">
              {actor.name}
              <small>{actor.role}</small>
            </span>
            <button
              className="icon-button"
              aria-label="Sign out"
              onClick={() =>
                task(async () => {
                  await api("/auth/logout", {});
                  window.location.reload();
                })
              }
            >
              <LogOut size={17} />
            </button>
          </div>
        </header>
        <main className="content">
          {syncHint&&<button role="status" className="notice" onClick={()=>refresh()}>{syncHint}</button>}
          {page!=="overview"&&<div className="page-heading">
            <div>
              <span className="eyebrow">{localDate()} · {language === "ar" ? "مساحة عمل الشركة" : "COMPANY WORKSPACE"}</span>
              <h1>{pageTitle(page, current.title)}</h1>
              <p>{current.sub}</p>
            </div>
            {current.create && can(actor, current.create) && (
              <button className="primary" onClick={() => open(current.create!)}>
                <Plus size={17} />
                {language === "ar" ? "إنشاء " : "New "}{t(labels[current.create])}
              </button>
            )}
          </div>}
          {page!=="overview"&&<div className="lf-strip">
             <button onClick={()=>assist({query:shortcuts.length?"":current.title})}><Sparkles size={15}/>{language==="ar"?"مساعدة":"Work with assistant"}</button>
             {shortcuts.map(([key,en,ar])=><button key={key} onClick={()=>assist({task:key})}>{language==="ar"?ar:en}</button>)}
          </div>}
          {page === "bankStatements" && can(actor, "bankStatementImport") && <section className="panel row-actions">
            <button disabled={busy} onClick={() => open("bankStatementImport", {bankLedger: "LED-BANK", statementCurrency: state.settings.currency, openingBalance: ""})}>Import statement CSV</button>
            <button onClick={() => setPage("books")}>Review suggested payment matches in Financial books</button>
          </section>}
          {["orders", "overview"].includes(page) && ["admin", "finance", "approver"].includes(actor.role) && state.orders.some((o: Row) => o.status === "Pending approval" && o.approvalEscalation) && (
            <section className="panel"><h2>Overdue approvals</h2>
              {state.orders.filter((o: Row) => o.status === "Pending approval" && o.approvalEscalation).map((o: Row) => (
                <div className="list-row" key={o.id}><span>{o.id} · Escalated to {o.approvalEscalation.role} · Due {new Date(o.approvalDueAt).toLocaleString()}</span>
                  <button onClick={() => setDetail({...o, _collection: "orders"})}>Review order</button>
                </div>
              ))}
            </section>
          )}
          {message && (
            <div role="status" className="notice">
              {message}
              <button
                aria-label="Dismiss message"
                onClick={() => setMessage("")}
              >
                <X size={14} />
              </button>
            </div>
          )}
          {page==="overview" && <OperationsCentre key={actor.id+":"+selectedCompany} role={actor.role} ar={language==="ar"} api={api} revision={revision} refresh={refresh} detail={setDetail}/>}
          {page==="overview" && <Overview state={state} role={actor.role} ar={language==="ar"} assist={assist} go={navigate} create={open} can={key=>can(actor,key)} detail={setDetail}/>}
          {current.collection && (
            <section className="panel">
              <div className="section-heading">
                <div className="search">
                  <Search size={16} />
                  <input
                    ref={searchRef}
                    aria-label="Search records"
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                    placeholder="Search records · Alt G"
                  />
                </div>
                <button
                  className="small"
                  disabled={!permitsCSV(current.collection!)} onClick={()=>exportGroup(current.collection!).catch(e=>setMessage(e.message))}
                >
                  <Download size={15} />
                  Export CSV
                </button>
              </div>
              <AmendmentForm key={current.collection+revision} group={current.collection} rows={state[current.collection]} actor={actor.id} can={k=>can(actor,k)} save={(a,d)=>command(a,d,false)} ar={language==="ar"} busy={busy}/>
              {rowsTable(current.collection, state[current.collection])}
            </section>
          )}
          {page === "communications" && (
            <section className="panel">
              <h2>Supplier communication controls</h2>
              <p>Automatic messages require automatic processing mode, this policy enabled, an authorised supplier contact, and configured live providers. Manual queueing works in either mode.</p>
              <p>Accepted means the provider accepted the message. Email delivery is not confirmed by SMTP acceptance. Uncertain messages require provider-log review and are never automatically resent.</p>
              <p>Policy: {state.settings.supplierMessaging?.enabled ? "Enabled" : "Disabled"} · Channel: {state.settings.supplierMessaging?.channel || "email"}</p>
              {can(actor, "messagingPolicy") && <button onClick={() => open("messagingPolicy", state.settings.supplierMessaging || {})}>Configure automation</button>}
              {can(actor, "supplierMessaging") && <button onClick={() => open("supplierMessaging")}>Supplier permissions</button>}
            </section>
          )}
          {page === "stockPositions" && inventory && <section className="panel">
            <h2>Available stock and cost</h2><p>{inventory.method} · Total recorded value: {money(inventory.value)} {state.settings.currency}</p>
            <div className="table-wrap"><table><thead><tr><th>Position / item</th><th>Warehouse / bin</th><th>Lot / serial</th><th>Expiry</th><th>On hand</th><th>Reserved</th><th>Available</th><th>Value</th><th>Trace</th></tr></thead><tbody>
              {inventory.positions.map((p: Row) => <tr key={p.id}><td>{p.id}<br />{name("items", p.item)}</td><td>{name("warehouses", p.warehouse)} / {name("bins", p.bin) || "Unassigned"}</td><td>{p.lot || "—"} / {p.serial || "—"}</td><td>{p.expiry || "—"}</td><td>{p.qty}</td><td>{p.reserved}</td><td>{p.available}</td><td>{money(p.value)}</td><td><button onClick={() => task(async () => setTrace(await api(`/stock-trace?item=${encodeURIComponent(p.item)}&lot=${encodeURIComponent(p.lot)}&serial=${encodeURIComponent(p.serial)}`)))}>Trace</button></td></tr>)}
            </tbody></table></div>
            {trace && <><h3>Movements</h3>{rowsTable("stockMoves", trace.movements)}<h3>Linked production</h3>{rowsTable("productionOrders", trace.production)}<h3>Component and output movements</h3>{rowsTable("stockMoves", trace.genealogy)}<h3>Customer deliveries</h3>{rowsTable("deliveries", trace.deliveries)}<h3>Supplier receipts</h3>{rowsTable("receipts", trace.receipts)}</>}
            <p>Opening costs imported from item prices are provisional. Reconcile them before relying on valuation. These operational values are separate from general-ledger inventory accounting.</p>
          </section>}
          {page === "books" && (
            <>
              <div className="toolbar">
                <label>
                  {language==="ar"?"من":"From"}
                  <input
                    type="date"
                    value={period.start}
                    onChange={(e) =>
                      setPeriod((v) => ({ ...v, start: e.target.value }))
                    }
                  />
                </label>
                <label>
                  {language==="ar"?"إلى":"To"}
                  <input
                    type="date"
                    value={period.end}
                    onChange={(e) =>
                      setPeriod((v) => ({ ...v, end: e.target.value }))
                    }
                  />
                </label>
                <button onClick={() => open("account")}>{language==="ar"?"حساب جديد":"New account"}</button>
                <button className="primary" onClick={() => open("journal")}>
                  {language==="ar"?"قيد جديد":"New journal"}
                </button>
                <button onClick={() => open("asset")}>{language==="ar"?"رسملة أصل":"Capitalise asset"}</button>
                <button onClick={() => open("depreciate")}>{language==="ar"?"الإهلاك":"Depreciation"}</button>
                <button onClick={() => open("taxWorkpaper")}>{language==="ar"?"ورقة الضريبة":"Tax workpaper"}</button>
                {state.settings.country === "AE" && !actor.blockReports?.includes("tax") && ["admin", "finance"].includes(actor.role) && <button onClick={() => task(async () => setUaeVatRecon(await api(`/uae-vat/reconciliation?start=${encodeURIComponent(period.start)}&end=${encodeURIComponent(period.end)}`)))}>{language==="ar"?"تسوية ضريبة القيمة المضافة":"UAE VAT reconciliation"}</button>}
                {state.settings.country === "AE" && !actor.blockReports?.includes("tax") && ["admin", "finance"].includes(actor.role) && <button onClick={() => task(async () => setUaeCompliance({corporateTax: await api(`/uae-compliance/corporate-tax-foundation?start=${encodeURIComponent(period.start)}&end=${encodeURIComponent(period.end)}`), einvoice: await api('/uae-compliance/einvoice-readiness')}))}>{language==="ar"?"فحوص الجاهزية الإماراتية":"UAE readiness checks"}</button>}
                <button onClick={() => open("closePeriod")}>{language==="ar"?"إغلاق الفترة":"Close period"}</button>
              </div>
              {actor.blockReports?.includes("finance")&&<p role="status">Financial reports are disabled for this role.</p>}
              {!actor.blockReports?.includes("cash")&&["admin","finance"].includes(actor.role) && <CashReview key={actor.id+":"+selectedCompany} revision={revision} company={state.settings.company} ar={language==="ar"} api={api} download={downloadCSV} refresh={refresh}/>}
              {finance && (
                <>
                  <section className="panel">
                    <h2>{language==="ar"?"تصدير التقارير":"Export reports"}</h2>
                    <p>{period.start} – {period.end} · {state.settings.currency}</p>
                    {([["trial","Trial balance","ميزان المراجعة"],["ledgerDrilldown","General ledger","دفتر الأستاذ"],["ageing","Invoice ageing","أعمار الفواتير"],["reconciliation","Control balances","أرصدة الحسابات الرقابية"],["budgetPerformance","Budget performance","أداء الموازنة"],["cashFlow","Cash movements","الحركات النقدية"]] as const).map(([id,en,ar])=>{
                      const rows=id==="cashFlow"?finance.reports.cashFlow.entries:finance.reports[id];
                      return <button key={id} disabled={!rows.length||!permitsCSV("report."+id)} onClick={()=>exportGroup("report."+id,id+"-"+period.start+"-"+period.end).catch(e=>setMessage(e.message))}>{language==="ar"?ar:en} CSV</button>
                    })}
                  </section>
                  <AccountingWorkbench key={financeStart?.stamp} initial={financeStart} state={state} finance={finance} busy={busy} submit={(a,d)=>command(a,d,false)} />
                  {uaeVatRecon && <section className="panel">
                    <h2>{language === "ar" ? "تسوية ضريبة القيمة المضافة" : "UAE VAT reconciliation"}</h2>
                    <div className="table-wrap"><table><thead><tr>
                      {(language === "ar" ? ["الحساب", "دفتر الأستاذ", "سجل الضريبة", "الفرق"] : ["Account", "Ledger", "VAT register", "Difference"]).map(label => <th key={label}>{label}</th>)}
                    </tr></thead><tbody>
                      {uaeVatRecon.ledgerControls?.map((r: Row) => <tr key={r.account}>
                        <td>{language === "ar" ? (r.account === "Input tax" ? "ضريبة المدخلات" : "ضريبة المخرجات") : r.account}</td>
                        <td>{money(r.ledger)}</td><td>{money(r.register)}</td><td>{money(r.difference)}</td>
                      </tr>)}
                    </tbody></table></div>
                    <p>{uaeVatRecon.status} · {uaeVatRecon.start} to {uaeVatRecon.end} · AED</p>
                    <div className="stats">
                      <section className="stat"><small>Output VAT</small><strong>{money(uaeVatRecon.reconciliation.outputVat)}</strong></section>
                      <section className="stat"><small>Recorded input VAT</small><strong>{money(uaeVatRecon.reconciliation.inputVatRecorded)}</strong></section>
                      <section className="stat"><small>Input VAT marked recoverable</small><strong>{money(uaeVatRecon.reconciliation.recoverableInputVat)}</strong></section>
                      <section className="stat"><small>Net after recorded recovery</small><strong>{money(uaeVatRecon.reconciliation.netVatAfterRecordedRecovery)}</strong></section>
                      <section className="stat"><small>Items requiring review</small><strong>{uaeVatRecon.reviewIssues.length}</strong></section>
                    </div>
                    {uaeVatRecon.reviewIssues.length > 0 && <div className="warning">Review required: {uaeVatRecon.reviewIssues.map((issue: Row) => `${issue.id}: ${issue.issue}`).join(" · ")}</div>}
                    <p>This is an internal reconciliation draft. It is not a filed UAE VAT return and does not decide input-tax recovery.</p>
                  </section>}
                  {uaeCompliance && <section className="panel">
                    <h2>UAE accounting-data readiness</h2>
                    <p>Corporate tax: {uaeCompliance.corporateTax.status}</p>
                    <div className="stats">
                      <section className="stat"><small>Accounting profit before tax</small><strong>{money(uaeCompliance.corporateTax.accountingProfitBeforeTax)}</strong></section>
                      <section className="stat"><small>Unreviewed accounting basis</small><strong>{money(uaeCompliance.corporateTax.unreviewedTaxableIncomeBasis)}</strong></section>
                      <section className="stat"><small>E-invoice records checked</small><strong>{uaeCompliance.einvoice.invoicesChecked}</strong></section>
                      <section className="stat"><small>E-invoice data issues</small><strong>{uaeCompliance.einvoice.issues.length}</strong></section>
                    </div>
                    <p>{uaeCompliance.einvoice.status}</p>
                    {uaeCompliance.einvoice.issues.length > 0 && <div className="warning">Review required: {uaeCompliance.einvoice.issues.map((issue: Row) => `${issue.scope}: ${issue.issue}`).join(" · ")}</div>}
                    <p>These checks prepare accounting data only. They do not calculate or file Corporate Tax, transmit e-invoices, or certify legal compliance.</p>
                  </section>}
                  <div className="stats">
                    {Object.entries(finance.reports.profitAndLoss).map(
                      ([key, val]) => (
                        <section className="stat" key={key}>
                          <small>{key}</small>
                          <strong>{money(val)}</strong>
                        </section>
                      ),
                    )}
                    <section className="stat">
                      <small>Trial balance difference</small>
                      <strong>
                        {money(finance.reports.balanceDifference)}
                      </strong>
                    </section>
                  </div>
                  <section className="panel">
                    <h2>Trial balance</h2>
                    <div className="table-wrap">
                      <table>
                        <thead>
                          <tr>
                            <th>Account</th>
                            <th>Type</th>
                            <th>Opening</th>
                            <th>Debit</th>
                            <th>Credit</th>
                            <th>Closing</th>
                          </tr>
                        </thead>
                        <tbody>
                          {finance.reports.trial.map((a: Row) => (
                            <tr key={a.id}>
                              <td>{a.name}</td>
                              <td>{a.type}</td>
                              <td>{money(a.opening)}</td>
                              <td>{money(a.debit)}</td>
                              <td>{money(a.credit)}</td>
                              <td>{money(a.closing)}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                    <p className="hint">
                      Statements reflect recorded entries. Opening balances,
                      sales and adjustments must be complete before relying on
                      these reports.
                    </p>
                  </section>
                  <section className="panel">
                    <h2>Balance sheet</h2>
                    <div className="stats">
                      {Object.entries(finance.reports.balanceSheet).map(
                        ([key, val]) => (
                          <div key={key}>
                            <small>{key}</small>
                            <strong>{money(val)}</strong>
                          </div>
                        ),
                      )}
                    </div>
                  </section>
                  <section className="panel">
                    <h2>Journal register</h2>
                    {rowsTable("journal", state.journal)}
                  </section>
                  <section className="panel">
                    <h2>Open payables</h2>
                    {rowsTable(
                      "invoices",
                      finance.reports.payables.filter(
                        (i: Row) => i.balance > 0,
                      ),
                    )}
                  </section>
                  <section className="panel">
                    <h2>Open receivables</h2>
                    {rowsTable("salesInvoices", finance.reports.receivables.filter((i: Row) => i.balance > 0))}
                  </section>
                  <section className="panel">
                    <h2>Bank reconciliation</h2>
                    <BankSplit state={state} busy={busy} command={command} />
                    <button disabled={busy} onClick={() => open("bankStatementImport", {bankLedger: "LED-BANK", statementCurrency: state.settings.currency, openingBalance: ""})}>Import statement CSV</button>
                    <div className="stats">
                      {Object.entries(finance.reports.bankReconciliation.byCurrency as Record<string,Row>).map(([code,values])=><div key={code}>
                         <small>{code} · {language==="ar"?"مدين / دائن":"Statement debits / credits"}</small>
                         <strong dir="ltr">{values.debit} / {values.credit}</strong>
                      </div>)}
                    </div>
                    {rowsTable("bankStatements", finance.reports.bankReconciliation.unreconciled)}
                    <label>Find possible payment matches<select disabled={busy} value={bankMatches?.statement || ""} onChange={e => {
                      const id = e.target.value;
                      setBankMatches(null);
                      setBankSelected([]);
                      if (id) task(async () => setBankMatches(await api(`/bank-match-suggestions/${encodeURIComponent(id)}`)));
                    }}><option value="">Choose an unmatched statement line</option>{finance.reports.bankReconciliation.unreconciled.map((r: Row) => <option key={r.id} value={r.id}>{r.date} · {r.reference} · {r.currency} {r.amount}</option>)}</select></label>
                    {bankMatches && <div>
                      <p>{bankMatches.candidates.length ? "Select one or more recorded transactions. Nothing is matched until the selected total equals the statement." : "No eligible recorded payment found within seven days."}</p>
                      {bankMatches.searchLimited && <p role="alert">{language==="ar"?"البحث جزئي. راجع يدوياً قبل المطابقة.":"Combination search limited. Review manually before matching."}</p>}
                      {bankMatches.ambiguous && <p>More than one exact combination is possible. Confirm the correct transactions.</p>}
                      {bankMatches.candidates.map((r: Row) => {
                        const key = `${r.collection}:${r.transaction}`;
                        return <label key={key} className="check"><input type="checkbox" disabled={busy} checked={bankSelected.includes(key)} onChange={e => setBankSelected(old => e.target.checked ? [...old, key] : old.filter(item => item !== key))}/><span>{r.date} · {r.transaction} · {r.reference || "No reference"} · {r.currency} {r.amount} · {r.daysApart} {language==="ar"?"يوم":"days apart"} · {r.exactReference && r.reference?.trim() ? (language==="ar"?"مرجع مطابق":"Same reference") : r.normalizedReference ? (language==="ar"?"مرجع متشابه فقط":"Similar reference only") : (language==="ar"?"تحقق من المرجع":"Check reference")}</span></label>;
                      })}
                      {bankMatches.candidates.length > 0 && (() => {
                        const selected = bankMatches.candidates.filter((r: Row) => bankSelected.includes(`${r.collection}:${r.transaction}`));
                        const minor=(value:number)=>BigInt(Number(value).toFixed(bankMatches.scale).replace(".",""));
                        const total=selected.reduce((sum:bigint,r:Row)=>sum+minor(r.amount),0n);
                        const exact=total===minor(bankMatches.statementAmount);
                        const display=(value:bigint)=>{const digits=value.toString().padStart(bankMatches.scale+1,"0");return bankMatches.scale?digits.slice(0,-bankMatches.scale)+"."+digits.slice(-bankMatches.scale):digits};
                        return <div><p>{language==="ar"?"المحدد":"Selected"} {bankMatches.currency} {display(total)} / {display(minor(bankMatches.statementAmount))}</p><button disabled={busy || !exact} onClick={async () => {
                          const saved = await command("reconcileBankGroup", {statement: bankMatches.statement, matches: selected.map((r: Row) => ({collection: r.collection, transaction: r.transaction}))}, false);
                          if (saved) {setBankMatches(null); setBankSelected([]);}
                        }}>Reconcile selected transactions</button></div>;
                      })()}
                    </div>}
                  </section>
                  <section className="panel">
                    <h2>Fixed asset register</h2>
                    {rowsTable("assets", finance.reports.fixedAssets)}
                  </section>
                </>
              )}
            </>
          )}
          {page === "productionOrders" && state.settings.modules.manufacturing && ["admin", "production"].includes(actor.role) && <MaterialPlanner state={state} revision={revision} busy={busy} api={api} command={command} />}
          {page === "procurementInsights" && <ProcurementDashboard state={state} actor={actor} revision={revision} busy={busy} api={api} command={command} />}
          {page === "automation" && (
            <>
              <section className="panel">
                <div className="section-heading">
                  <h2>Workflow runner</h2>
                  <div className="button-row">
                    <button disabled={busy} onClick={() => task(async () => setAutomationPreview(await api("/automation/preview")))}>Simulate current policy</button>
                    <button disabled={busy} onClick={() => command("settings", {automationPaused: !state.settings.automationPaused})}>
                      {state.settings.automationPaused ? "Resume automation" : "Emergency pause"}
                    </button>
                    <button
                      className="primary"
                      disabled={busy || state.settings.mode !== "automatic" || state.settings.automationPaused}
                      onClick={() =>
                        task(async () => {
                          await api("/automation", {});
                          setRuns(await api("/automation"));
                        })
                      }
                    >
                      Queue automation run
                    </button>
                  </div>
                </div>
                <p>
                  Runs execute the saved replenishment, conversion, approval and
                  matching rules. Human approvals remain in the purchase
                  workflow whenever policy requires them.
                </p>
                <div className="list-row">
                  <span>Processing mode</span>
                  <strong>{state.settings.mode}</strong>
                </div>
                <div className="list-row"><span>Emergency kill switch</span><span className="badge">{state.settings.automationPaused ? "Paused" : "Ready"}</span></div>
                {["autoReorder", "autoPO", "autoApprove", "autoMatch"].map(
                  (k) => (
                    <div key={k} className="list-row">
                      <span>{k}</span>
                      <span className="badge">
                        {state.settings[k] ? "Enabled" : "Disabled"}
                      </span>
                    </div>
                  ),
                )}
                <p className="hint">
                  The background worker must be running for queued and scheduled
                  work. Automatic cycles run every five minutes.
                </p>
                {automationPreview && <div className="notice"><strong>Simulation: </strong>{automationPreview.reason}<br />
                  {automationPreview.commands?.length ? <ul>{automationPreview.commands.map((r: Row, i: number) => <li key={i}>{r.action} · {JSON.stringify(r.data)}</li>)}</ul> : <span>No actions are currently proposed.</span>}
                </div>}
              </section>
              <section className="panel">
                <div className="section-heading">
                  <h2>Run history</h2>
                  <button
                    onClick={() =>
                      task(async () => setRuns(await api("/automation")))
                    }
                  >
                    Refresh runs
                  </button>
                </div>
                {runs.map((r) => (
                  <div key={r.id} className="run">
                    <strong>{r.status}</strong>
                    <span>{r.createdAt}</span>
                    <small>{r.id}</small>
                    <p>{r.result?.completed ?? 0} completed actions</p>
                    {r.result?.skipped?.map((s: string, i: number) => (
                      <p className="hint" key={i}>
                        {s}
                      </p>
                    ))}
                    {r.result?.error && (
                      <p className="error">{r.result.error}</p>
                    )}
                  </div>
                ))}
                {!runs.length && (
                  <p className="muted">No automation runs yet.</p>
                )}
              </section>
              <section className="panel">
                <h2>Automation exception queue</h2>
                <p>Automation never retries a failed business action blindly. Assign and resolve each exception after reviewing the source document.</p>
                {!state.automationExceptions?.length && <p className="muted">No recorded automation exceptions.</p>}
                {state.automationExceptions?.map((item: Row) => <div className="run" key={item.id}>
                  <strong>{item.status}</strong><small>{item.action} · {item.id}</small>
                  <p>{item.reason}</p><p className="hint">Owner: {item.assignedTo || "Unassigned"}</p>
                  {item.status === "Open" && actor.role === "admin" && <div className="row-actions">
                    <button disabled={busy} onClick={() => open("assignAutomationException", {id: item.id, assignedTo: item.assignedTo || ""})}>Assign</button>
                    <button disabled={busy} onClick={() => open("resolveAutomationException", {id: item.id, resolution: ""})}>Resolve</button>
                  </div>}
                  {item.status === "Resolved" && <p className="hint">Resolved by {item.resolvedBy}: {item.resolution}</p>}
                </div>)}
              </section>
            </>
          )}
          {page === "documents" && (
            <>
              <section className="panel">
                <h2>Document library</h2>
                <p>
                  Attach PDF, PNG or JPEG files from a voucher’s detail view.
                  Maximum file size is 10 MB.
                </p>
                {state.attachments.map((d: Row) => (
                  <div className="list-row" key={d.id}>
                    <div>
                      <button disabled={busy} onClick={() => task(() => downloadDocument(d.id, d.name))}>{d.name}</button>
                      <small>
                        {d.target} · {(d.size / 1024).toFixed(1)} KB
                      </small>
                    </div>
                    {["admin", "finance"].includes(actor.role) && (
                      <button
                        disabled={
                          busy ||
                          !ocr?.configured ||
                          (!d.ocr && (!state.settings.aiProcessingConsent || state.settings.automationPaused)) ||
                          [
                            "Starting",
                            "Failed / outcome unknown",
                            "Ready for review",
                            "Failed",
                          ].includes(d.ocr?.status)
                        }
                        onClick={() =>
                          task(() =>
                            api("/ocr", {
                              document: d.id,
                              action: d.ocr ? "poll" : "start",
                            }),
                          )
                        }
                      >
                        {d.ocr?.status || "Extract invoice"}
                      </button>
                    )}
                  </div>
                ))}
                {!state.attachments.length && (
                  <p className="muted">No documents attached.</p>
                )}
              </section>
              {["admin", "finance"].includes(actor.role) && (
                <section className="panel">
                  <h2>Invoice extraction review</h2>
                  <p>
                    {!state.settings.aiProcessingConsent && <p className="warning">{language === "ar" ? "يلزم إذن مسؤول الشركة لإرسال الفواتير إلى مزود الاستخراج." : "An administrator must enable external invoice extraction in Company & controls."}</p>}
                    {ocr?.configured
                      ? "Extraction sends the chosen document to your configured Azure resource. Review the results before voucher entry."
                      : "OCR is not connected. Ask your administrator to configure the provider credentials."}
                  </p>
                  {ocr?.jobs
                    .filter((j: Row) => j.fields)
                    .map((j: Row) => (
                      <article className="run" key={j.document}>
                        <h3>{j.name}</h3>
                        {Object.entries(j.fields).map(([key, v]) => (
                          <div className="list-row" key={key}>
                            <span>{key}</span>
                            <span>
                              {String((v as Row).value)} ·{" "}
                              {Math.round(((v as Row).confidence || 0) * 100)}%
                            </span>
                          </div>
                        ))}
                        <button
                          onClick={() =>
                            open("invoice", {
                              number: j.fields.InvoiceId?.value || "",
                              amount: j.fields.InvoiceTotal?.value || 0,
                              supplierDate:
                                j.fields.InvoiceDate?.value || localDate(),
                              due: j.fields.DueDate?.value || "",
                            })
                          }
                        >
                          Prefill voucher for review
                        </button>
                      </article>
                    ))}
                </section>
              )}
            </>
          )}
          {page === "settings" && (
            <>
              {actor.role === 'admin' && <CompanySetup settings={state.settings} busy={busy} command={command} />}
              <AccountSecurity />
              <section className="panel">
                <h2>Account security</h2>
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    const data = Object.fromEntries(
                      new FormData(e.currentTarget),
                    );
                    task(async () => {
                      await api("/auth/password", data);
                      window.location.reload();
                    });
                  }}
                >
                  <div className="grid">
                    <label>
                      Current password
                      <input
                        name="current_password"
                        type="password"
                        required
                        autoComplete="current-password"
                      />
                    </label>
                    <label>
                      New password
                      <input
                        name="new_password"
                        type="password"
                        minLength={12}
                        maxLength={128}
                        required
                        autoComplete="new-password"
                      />
                    </label>
                    <label>
                      Authenticator or recovery code (if enabled)
                      <input
                        name="code"
                        type="password"
                        maxLength={100}
                        autoComplete="one-time-code"
                        spellCheck={false}
                      />
                    </label>
                  </div>
                  <button disabled={busy}>
                    Change password and sign out all sessions
                  </button>
                </form>
              </section>
              <section className="panel">
                <h2>Company and policy</h2>
                {actor.role === "admin" && <label className="check-label">
                  <input type="checkbox" checked={!!state.settings.aiProcessingConsent} disabled={busy}
                    onChange={e => command("settings", {aiProcessingConsent: e.target.checked})} />
                  {language === "ar" ? "السماح بإرسال الفواتير المحددة إلى خدمة Azure لاستخراج البيانات" : "Allow selected invoices to be sent to the configured Azure extraction service"}
                </label>}
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    const fd = new FormData(e.currentTarget);
                    const d: Row = Object.fromEntries(fd);
                    for (const k of [
                      "autoPO",
                      "autoApprove",
                      "autoMatch",
                      "autoReorder",
                      "separation",
                    ])
                      d[k] = fd.has(k);
                    d.modules = Object.fromEntries(
                      Object.keys(state.settings.modules || {}).map((module) => [
                        module,
                        fd.has(`module-${module}`),
                      ]),
                    );
                    for (const k of [
                      "limit",
                      "financeThreshold",
                      "budgetMonthly",
                      "priceTolerance",
                      "invoiceTolerance",
                      "defaultTax",
                      "paymentDays",
                    ])
                      d[k] = Number(d[k]);
                    command("settings", d);
                  }}
                >
                  <div className="grid">
                    {[
                      "company",
                      "address",
                      "phone",
                      "email",
                      "legalEntityType",
                      "industryTemplate",
                      "taxRegistrationStatus",
                      "timezone",
                      "fiscalYearStart",
                    ].map((k) => (
                      <label key={k}>
                        {k}
                        <input
                          name={k}
                          defaultValue={state.settings[k]}
                          disabled={actor.role !== "admin"}
                        />
                      </label>
                    ))}
                    <label>
                      Processing mode
                      <select
                        name="mode"
                        defaultValue={state.settings.mode}
                        disabled={actor.role !== "admin"}
                      >
                        <option value="manual">Manual</option>
                        <option value="automatic">Automatic</option>
                      </select>
                    </label>
                    {[
                      "limit",
                      "financeThreshold",
                      "budgetMonthly",
                      "priceTolerance",
                      "invoiceTolerance",
                      "paymentDays",
                    ].map((k) => (
                      <label key={k}>
                        {k}
                        <input
                          name={k}
                          type="number"
                          step="any"
                          defaultValue={state.settings[k]}
                          disabled={actor.role !== "admin"}
                        />
                      </label>
                    ))}
                    {[
                      "autoPO",
                      "autoApprove",
                      "autoMatch",
                      "autoReorder",
                      "separation",
                    ].map((k) => (
                      <label className="check-label" key={k}>
                        <input
                          name={k}
                          type="checkbox"
                          defaultChecked={state.settings[k]}
                          disabled={actor.role !== "admin"}
                        />
                        {k}
                      </label>
                    ))}
                  </div>
                  <p className={state.settings.onboardingCompleted ? "success" : "warning"}>{state.settings.onboardingCompleted ? "Company setup is complete. Country and industry rules can still be refined through configuration packages." : "Complete company, country, legal entity, industry and tax settings to finish onboarding."}</p>
                  <h3>Enabled modules</h3>
                  <div className="grid">
                    {Object.entries(state.settings.modules || {}).map(
                      ([module, enabled]) => (
                        <label className="check-label" key={module}>
                          <input
                            name={`module-${module}`}
                            type="checkbox"
                            defaultChecked={Boolean(enabled)}
                            disabled={actor.role !== "admin" || ["procurement", "inventory", "accounting"].includes(module)}
                          />
                          {module}
                        </label>
                      ),
                    )}
                  </div>
                  {actor.role === "admin" && (
                    <button className="primary" disabled={busy}>
                      Save company controls
                    </button>
                  )}
                </form>
              </section>
              {["admin", "finance"].includes(actor.role) && <section className="panel">
                <h2>Sensitive finance and tax settings</h2>
                <p>These settings require a request and approval by a different administrator or finance reviewer.</p>
                <form onSubmit={e => {e.preventDefault(); const d = Object.fromEntries(new FormData(e.currentTarget)); command('requestSettingsChange', {changes: {taxId: d.taxId, country: d.country, currency: d.currency, taxRegime: d.taxRegime, defaultTax: Number(d.defaultTax), lockedThrough: d.lockedThrough}, reason: d.reason});}}>
                  <div className="grid">
                    <label>Tax registration number<input name="taxId" defaultValue={state.settings.taxId} /></label>
                    <label>Country code<input name="country" defaultValue={state.settings.country} maxLength={2} /></label>
                    <label>Base currency<input name="currency" defaultValue={state.settings.currency} maxLength={3} /></label>
                    <label>Tax regime<input name="taxRegime" defaultValue={state.settings.taxRegime} /></label>
                    <label>Default tax percentage<input name="defaultTax" type="number" step="any" defaultValue={state.settings.defaultTax} /></label>
                    <label>Lock period through<input name="lockedThrough" type="date" defaultValue={state.settings.lockedThrough} /></label>
                    <label>Reason<input name="reason" required /></label>
                  </div>
                  <button disabled={busy}>Request review</button>
                </form>
                {(state.settingsChangeRequests || []).filter((r: Row) => r.status === 'Pending').map((r: Row) => <div className="list-row" key={r.id}><span>{r.id} · requested by {r.requestedBy} · {r.reason}</span><button disabled={busy || r.requestedBy === actor.id} onClick={() => {const reason = window.prompt('Approval reason'); if (reason) command('approveSettingsChange', {id: r.id, reason});}}>Approve</button></div>)}
              </section>}
              {actor.role === "admin" && <section className="panel">
                <h2>Company access</h2>
                <p>Give an existing active employee access to this company only. Their role in other companies is unchanged.</p>
                <form onSubmit={(e) => { e.preventDefault(); const data = Object.fromEntries(new FormData(e.currentTarget)); task(async () => { await api('/companies/members', data); setMemberships(await api('/companies/members')); (e.currentTarget as HTMLFormElement).reset(); }); }}>
                  <div className="grid">
                    <label>Employee email<input name="email" type="email" required autoComplete="off" /></label>
                    <label>Company role<select name="role" defaultValue="viewer"><option value="admin">Administrator</option><option value="buyer">Buyer</option><option value="requester">Requester</option><option value="approver">Approver</option><option value="stores">Stores</option><option value="quality">Quality</option><option value="production">Production</option><option value="sales">Sales</option><option value="finance">Finance</option><option value="viewer">Viewer</option></select></label>
                  </div>
                  <button className="primary" disabled={busy}>Grant or update access</button>
                </form>
                <div className="list">
                  {memberships.map((member: Row) => <div className="list-row" key={member.id}><span>{member.name} · {member.email} · {member.role} · {member.active ? 'Active' : 'Revoked'}{member.explicit ? '' : ' · inherited home-company access'}</span>{member.explicit && member.active && member.id !== actor.id && <button disabled={busy} onClick={() => task(async () => { await api('/companies/members/' + encodeURIComponent(member.id) + '/revoke', {}); setMemberships(await api('/companies/members')); })}>Revoke</button>}</div>)}
                </div>
              </section>}
              {actor.role === "admin" && (
                <>
                  <section className="panel">
                    <h2>Bank statement column mappings</h2>
                    <p>Save reusable mappings for bank CSV files. Required source headers are date, reference, money in and money out equivalents.</p>
                    {(state.settings.bankImportMappings || []).map((m: Row) => <div className="list-row" key={m.id}><span>{m.name} · delimiter “{m.delimiter === "\t" ? "TAB" : m.delimiter}”</span></div>)}
                    <form onSubmit={e => {e.preventDefault(); const d = Object.fromEntries(new FormData(e.currentTarget)); command("bankImportMapping", {name: d.name, delimiter: d.separator, dateFormat: d.dateFormat, decimalSeparator: d.decimalSeparator, thousandsSeparator: d.thousandsSeparator, columns: {date: d.date, reference: d.reference, money_in: d.money_in, money_out: d.money_out, description: d.description, balance: d.balance}});}}>
                      <div className="grid">
                        <label>Decimal separator<select name="decimalSeparator"><option value=".">Dot: 1234.56</option><option value=",">Comma: 1234,56</option></select></label>
                        <label>Thousands separator<select name="thousandsSeparator"><option value="">None</option><option value=",">Comma: 1,234</option><option value=".">Dot: 1.234</option><option value=" ">Space: 1 234</option></select></label>
                        <label>Date format<select name="dateFormat"><option>YYYY-MM-DD</option><option>DD/MM/YYYY</option><option>MM/DD/YYYY</option></select></label>
                        <label>File separator<select name="separator"><option value=",">Comma (CSV)</option><option value=";">Semicolon</option><option value={'\t'}>Tab (TSV)</option><option value="|">Pipe</option></select></label>
                        {[["name", "Mapping name", "bank-export"], ["date", "Date header", "date"], ["reference", "Reference header", "reference"], ["money_in", "Money-in header", "credit"], ["money_out", "Money-out header", "debit"], ["description", "Description header", "description"], ["balance", "Balance header", "balance"]].map(([key, label, value]) => <label key={key}>{label}<input name={key} defaultValue={value} maxLength={100} required={!["description", "balance"].includes(key)} /></label>)}
                      </div>
                      <button className="primary" disabled={busy}>Save column mapping</button>
                    </form>
                  </section>
                  <section className="panel">
                    <div className="section-heading">
                      <h2>Masters</h2>
                      <button onClick={() => open("master")}>
                        Create master
                      </button>
                    </div>
                    {["branches", "warehouses", "bins", "costCentres", "ledgers", "taxProfiles", "customers", "contracts", "approvalPolicies", "automationRules"].map((c) => (
                      <div key={c}>
                        <h3>{c}</h3>
                        {state[c].map((r: Row) => (
                          <div className="list-row" key={r.id}>
                            <span>
                              {r.name} · {c === "approvalPolicies" ? (r.policyVersion
                                ? `${r.minAmount} ≤ total < ${r.maxAmount} ${state.settings.currency} · ${r.approvalStages} · ${r.active ? "Active" : "Inactive"} · ${r.allowAutomatic ? "Automatic permitted within limits" : "Human approval required"}`
                                : "Description only — edit to configure an approval range") : (r.type || r.address)}
                            </span>
                            <button
                              onClick={() =>
                                open("master", { ...r, collection: c })
                              }
                            >
                              Edit
                            </button>
                          </div>
                        ))}
                      </div>
                    ))}
                  </section>
                  <section className="panel">
                    <h2>Staff and supplier accounts</h2>
                    <p>
                      Create named accounts and share initial credentials
                      through your company’s secure channel.
                    </p>
                    {users.map((u) => (
                      <div className="list-row" key={u.id}>
                        <span>
                          {u.name} · {u.email} · {u.role}
                        </span>
                        <button
                          disabled={u.id === actor.id || !u.active || busy}
                          onClick={() =>
                            task(async () => {
                              await api("/users/" + u.id + "/disable", {});
                              setUsers(await api("/users"));
                            })
                          }
                        >
                          {u.active ? "Disable" : "Disabled"}
                        </button>
                      </div>
                    ))}
                    <form
                      onSubmit={(e) => {
                        e.preventDefault();
                        const form = e.currentTarget;
                        const data = Object.fromEntries(new FormData(form));
                        task(async () => {
                          await api("/users", {
                            ...data,
                            supplier_id: data.supplier_id || null,
                          });
                          form.reset();
                          setUsers(await api("/users"));
                        });
                      }}
                    >
                      <div className="grid">
                        <label>
                          Name
                          <input name="name" required />
                        </label>
                        <label>
                          Email
                          <input name="email" type="email" required />
                        </label>
                        <label>
                          Initial password
                          <input
                            name="password"
                            type="password"
                            minLength={12}
                            required
                            autoComplete="new-password"
                          />
                        </label>
                        <label>
                          Role
                          <select name="role">
                            {[
                              "buyer",
                              "requester",
                              "approver",
                              "stores",
                              "quality",
                              "production",
                              "sales",
                              "finance",
                              "viewer",
                              "admin",
                              "supplier",
                            ].map((r) => (
                              <option key={r}>{r}</option>
                            ))}
                          </select>
                        </label>
                        <label>
                          Supplier assignment
                          <select name="supplier_id">
                            <option value="">Staff account</option>
                            {state.suppliers.map((s: Row) => (
                              <option value={s.id} key={s.id}>
                                {s.name}
                              </option>
                            ))}
                          </select>
                        </label>
                      </div>
                      <button disabled={busy}>Create account</button>
                    </form>
                  </section>
                  <DataTools
                    key={selectedCompany}
                    ar={language === "ar"}
                    revision={revision}
                    company={state.settings.company}
                    task={task}
                  />
                </>
              )}
            </>
          )}
        </main>
        <footer className="footer">
          <span>
            <CheckCircle2 size={13} /> Server-backed workspace · revision{" "}
            {revision}
          </span>
          <span>
            F9 Purchase order · Ctrl F9 Invoice · Ctrl S Save · F5 Refresh
          </span>
        </footer>
      </div>
      {team&&<TeamCentre revision={revision} refresh={refresh} api={api} actor={actor} state={state} initial={team} close={()=>setTeam(null)} open={r=>{setTeam(null);setDetail(r)}} run={task=>{setTeam(null);assist({task})}} updated={()=>signalChange(n=>n+1)}/>}
      {modal && (
        <div className="overlay">
          <section
            className="dialog"
            role="dialog"
            aria-modal="true"
            aria-label={t(labels[modal.action] || modal.action)}
            ref={voucherDialogRef}
            tabIndex={-1}
          >
            <header>
              <div>
                <span className="eyebrow">{language === "ar" ? "إدخال سند" : "VOUCHER ENTRY"}</span>
                <h2>{t(labels[modal.action] || modal.action)}</h2>
              </div>
              <button aria-label="Close" onClick={() => setModal(null)}>
                <X />
              </button>
            </header>
            <form
              id="voucher-form"
              onSubmit={async (e) => {
                e.preventDefault();
                await command(modal.action, values);
              }}
            >
              {modal.action === "queueSupplierMessage" && <section className="panel">
                <button type="button" disabled={busy} onClick={() => task(async () => {
                  const preview = await api("/supplier-message-preview", {source: values.source, purpose: values.purpose, channel: values.channel});
                  setValues(v => ({...v, messagePreview: `${preview.recipient}\n${preview.subject}\n\n${preview.body}`}));
                })}>Preview message</button>
                <pre style={{whiteSpace: "pre-wrap"}}>{values.messagePreview || "Preview the supplier, document and message before queueing."}</pre>
              </section>}
              {modal.action === "bankStatementImport" && <section className="panel">
                <p>Choose a saved mapping for your bank's headers, separator and date format. Standard files use YYYY-MM-DD; mapped files can also use DD/MM/YYYY or MM/DD/YYYY. Keep entries oldest first. Up to 500 rows / 1 MB. Money in increases the bank balance.</p>
                <label>Column mapping<select value={values.mappingId || ""} disabled={busy} onChange={e => setValues(v => ({...v, mappingId: e.target.value, previewHash: "", bankPreview: null}))}><option value="">Standard date/reference/money_in/money_out</option>{(state.settings.bankImportMappings || []).filter((m: Row) => m.active !== false).map((m: Row) => <option value={m.id} key={m.id}>{m.name}</option>)}</select></label>
                <label>Statement CSV / TSV<input type="file" accept=".csv,.tsv,text/csv,text/tab-separated-values" disabled={busy} onChange={e => {
                  const file = e.target.files?.[0];
                  setValues(v => ({...v, csv: "", previewHash: "", bankPreview: null}));
                  if (!file) return;
                  task(async () => {
                    if (file.size > 1000000) throw new Error("Choose a CSV no larger than 1 MB.");
                    const csv = await file.text();
                    setValues(v => ({...v, csv, previewHash: "", bankPreview: null}));
                  });
                }}/></label>
                <button type="button" disabled={busy || !values.csv} onClick={() => task(async () => {
                  const preview = await api("/bank-import-preview", {csv: values.csv, bankLedger: values.bankLedger, statementCurrency: values.statementCurrency, openingBalance: values.openingBalance === "" ? null : values.openingBalance ?? null, mappingId: values.mappingId || null});
                  setValues(v => ({...v, previewHash: preview.previewHash, bankPreview: preview}));
                })}>Validate and preview</button>
                {values.bankPreview && <div><p>{values.bankPreview.rowCount} rows · Money in {values.bankPreview.moneyIn} · Money out {values.bankPreview.moneyOut} · Closing balance {values.bankPreview.closingBalance ?? "not supplied"} {values.bankPreview.currency}</p><p>Changing the file or settings requires another preview. Import records statement lines only.</p>
                  <div style={{maxHeight: 240, overflow: "auto"}}><table><thead><tr><th>Date</th><th>Reference</th><th>Direction</th><th>Amount</th></tr></thead><tbody>{values.bankPreview.rows.map((r: Row) => <tr key={r.reference}><td>{r.date}</td><td>{r.reference}</td><td>{r.direction}</td><td>{r.amount}</td></tr>)}</tbody></table></div></div>}
              </section>}
              <div className="form-body grid">
                {forms[modal.action]?.filter(f => {
                  if (modal.action !== "master") return true;
                  const approvalFields = ["minAmount", "maxAmount", "approvalStages", "allowAutomatic", "approvalHours", "escalationRole"];
                  if (values.collection === "approvalPolicies") {
                    return ["collection", "name", "description", "active", ...approvalFields].includes(f.key);
                  }
                  if (values.collection === "taxProfiles") {
                    return ["collection", "name", "rate", "treatment", "effectiveFrom", "effectiveTo", "jurisdiction", "active"].includes(f.key);
                  }
                  return !approvalFields.includes(f.key);
                }).map(field)}
              </div>
              {message && (
                <p className="notice" role="alert">
                  {message}
                </p>
              )}
              <footer>
                {[
                  "order",
                  "editOrder",
                  "invoice",
                  "editInvoice",
                  "requisition",
                  "quote",
                  "supplier",
                  "item",
                ].includes(modal.action) && (
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() =>
                      command("saveDraft", {
                        kind: modal.action,
                        record: values.id || "",
                        values,
                      })
                    }
                  >
                    {language === "ar"?"حفظ المسودة":"Save draft"}
                  </button>
                )}
                <button type="button" onClick={() => setModal(null)}>
                  {t("Cancel")}
                </button>
                <button className="primary" disabled={busy || (modal.action === "bankStatementImport" && !values.previewHash)}>
                  {language === "ar" ? (busy?"جارٍ الحفظ…":"حفظ السند") : (busy ? "Saving…" : "Save voucher")}
                </button>
              </footer>
            </form>
          </section>
        </div>
      )}
      {detail && (
        <div className="overlay">
          <section
            className="dialog"
            role="dialog"
            aria-modal="true"
            aria-label="Record details"
            ref={detailDialogRef}
            tabIndex={-1}
          >
            <header>
              <h2>{detail.name || detail.number || detail.id}</h2>
              <button aria-label="Close" onClick={() => setDetail(null)}>
                <X />
              </button>
            </header>
            <div className="form-body">
              <div className="detail-grid">
                {Object.entries(detail)
                  .filter(
                    ([k, v]) => !k.startsWith("_") && typeof v !== "object",
                  )
                  .map(([k, v]) => (
                    <div key={k}>
                      <small>{k}</small>
                      <span>{String(v)}</span>
                    </div>
                  ))}
              </div>
              {detail._collection === "productionOrders" && <section>
                <h3>Production cost and dependencies</h3>
                <p>Issued material cost: {money(detail.materialCost || 0)} · Allocated to output: {money(detail.allocatedMaterialCost || 0)} · Remaining material WIP: {money(Number(detail.materialCost || 0) - Number(detail.allocatedMaterialCost || 0))}</p>
                {detail.planningReference && <p>Material plan: {detail.planningReference}</p>}
                {detail.planningDependencies?.length > 0 && <p>Component production orders: {detail.planningDependencies.join(", ")}</p>}
                {detail.plannedOrders?.length > 0 && <p>All planned production orders: {detail.plannedOrders.join(", ")}</p>}
                {detail.purchaseRequests?.length > 0 && <p>Pending purchase requests: {detail.purchaseRequests.join(", ")}</p>}
                {(detail.outputs || []).map((o: Row) => <div key={o.movement}><p>{o.date} · Output {o.qty} · Material {money(o.materialCost)} · Conversion {money(o.conversionCost)} · {o.final ? "Final" : "Partial"}</p>
                  {(o.materialAllocations || []).map((a: Row) => <small key={a.movement}>{name("items",a.item)} · input {a.movement} · quantity {a.qty} · cost {money(a.cost)}<br /></small>)}
                </div>)}
              </section>}
              {detail.lines && (
                <table>
                  <thead>
                    <tr>
                      <th>Item</th>
                      <th>Qty</th>
                      <th>Price</th>
                      <th>Discount</th>
                      <th>Tax</th>
                    </tr>
                  </thead>
                  <tbody>
                    {detail.lines.map((l: Row) => (
                      <tr key={l.item}>
                        <td>{name("items", l.item)}</td>
                        <td>{l.qty}</td>
                        <td>{money(l.price)}</td>
                        <td>{l.discount || 0}%</td>
                        <td>{l.taxRate ?? detail.tax ?? 0}%</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
              {detail._collection === "communications" && (
                <section>
                  <h3>Message preview</h3><pre style={{whiteSpace: "pre-wrap"}}>{detail.body}</pre>
                  <h3>Delivery history</h3>
                  {(detail.events || []).map((e: Row, i: number) => <p key={i}>{e.at} · {e.status} · {e.detail}</p>)}
                </section>
              )}
              {detail.entries && (
                <table>
                  <thead>
                    <tr>
                      <th>Account</th>
                      <th>Debit</th>
                      <th>Credit</th>
                    </tr>
                  </thead>
                  <tbody>
                    {detail.entries.map((e: Row, i: number) => (
                      <tr key={i}>
                        <td>{e.account}</td>
                        <td>{money(e.debit)}</td>
                        <td>{money(e.credit)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
              {detail.approvalRoute && (
                <p>Required approval sequence: {detail.approvalRoute.stages.join(" → ")}
                  {detail.status === "Pending approval" && ` · Next stage: ${detail.approvalRoute.stages[detail.approvals?.length || 0]}`}
                </p>
              )}
              {detail.status === "Pending approval" && detail.approvalDueAt && <p>Approval due: {new Date(detail.approvalDueAt).toLocaleString()}</p>}
              {detail.status === "Pending approval" && detail.approvalEscalation && <p role="status">Overdue approval escalated to {detail.approvalEscalation.role}. Approval is still required.</p>}
              {detail.status === "Pending approval" && detail.approvalDelegate && <p>Assigned substitute: {detail.approvalDelegate.name} · Expires {new Date(detail.approvalDelegate.expiresAt).toLocaleString()}</p>}
              {detail.approvalEvents?.length > 0 && <section><h3>Approval routing history</h3>{detail.approvalEvents.map((event: Row, index: number) => <p key={index}>{event.kind} · stage {event.stage + 1} · {new Date(event.at).toLocaleString()} · {event.name || event.role || ""} {event.reason || ""}</p>)}</section>}
              {detail.approvals?.length > 0 && (
                <>
                  <h3>Approvals</h3>
                  {detail.approvals.map((a: Row, i: number) => (
                    <p key={i}>
                      {a.role} · {a.actor} · revision {a.revision}
                    </p>
                  ))}
                </>
              )}
              {[
                "orders",
                "requisitions",
                "quotes",
                "receipts",
                "invoices",
              ].includes(detail._collection) && (
                <>
                  <h3>Attachments</h3>
                  {state.attachments
                    .filter((a: Row) => a.target === detail.id)
                    .map((a: Row) => (
                      <p key={a.id}>
                        <button disabled={busy} onClick={() => task(() => downloadDocument(a.id, a.name))}>{a.name}</button>
                      </p>
                    ))}
                  <label>
                    Attach supporting document
                    <input
                      type="file"
                      accept="application/pdf,image/png,image/jpeg"
                      disabled={busy}
                      onChange={(e) => {
                        const file = e.target.files?.[0];
                        if (!file) return;
                        const data = new FormData();
                        data.set("file", file);
                        data.set("target", detail.id);
                        data.set("collection", detail._collection);
                        data.set("revision", String(revision));
                        task(() => api("/documents", data));
                      }}
                    />
                  </label>
                </>
              )}
              {["orders", "requisitions", "receipts", "invoices"].includes(
                detail._collection,
              ) && (
                <>
                  {can(actor,"comment")&&<button onClick={()=>{setTeam(detail);setDetail(null)}}>Assign follow-up</button>}
                  <h3>Comments</h3>
                  {state.comments
                    .filter((c: Row) => c.target === detail.id)
                    .map((c: Row) => (
                      <p key={c.id}>{c.text}</p>
                    ))}
                  {can(actor, "comment") && (
                    <button
                      onClick={() =>
                        open("comment", {
                          id: detail.id,
                          collection: detail._collection,
                        })
                      }
                    >
                      Add comment
                    </button>
                  )}
                </>
              )}
            </div>
            <footer>
              {detail._collection === "orders" && (
                <button onClick={() => printOrder(detail, state)}>
                  Print purchase order
                </button>
              )}
              {["salesInvoices", "customerCredits", "invoices", "credits"].includes(detail._collection) && (
                <button onClick={() => printTaxDocument(detail, detail._collection, state)}>
                  Print tax document
                </button>
              )}
              {actions(detail._collection, detail)}
            </footer>
          </section>
        </div>
      )}
    </div>
  );
}

function addDays(day: string, days: number) {
  const d = new Date(day + "T12:00:00Z");
  d.setUTCDate(d.getUTCDate() + Number(days));
  return d.toISOString().slice(0, 10);
}
function download(name: string, contents: string, type = "application/json") {
  const url = URL.createObjectURL(new Blob([contents], { type }));
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
function downloadCSV(name: string, rows: Row[]) {
  const keys = [
    ...new Set(
      rows.flatMap((r) =>
        Object.keys(r).filter((k) => typeof r[k] !== "object"),
      ),
    ),
  ];
  const cell = (v: unknown) => {
    let str = String(v ?? "");
    if (typeof v==="string" && /^\s*[=+@\-]|^[\t\r\n]/.test(str)) str = "'" + str;
    return '"' + str.replaceAll('"', '""') + '"';
  };
  download(
    name + ".csv",
    [
      keys.map(cell).join(","),
      ...rows.map((r) => keys.map((k) => cell(r[k])).join(",")),
    ].join("\r\n"),
    "text/csv",
  );
}
function printOrder(order: Row, state: Row) {
  printTaxDocument(order,"orders",state);
}
function printTaxDocument(document: Row, collection: string, state: Row) {
  const w = window.open("", "_blank");
  if (!w) return;
  w.opener=null;
  const escape = (value: unknown) => String(value ?? "").replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;").replaceAll('"', "&quot;");
  const ar=state.settings.language==="ar";
  const tr=(en:string,arabic:string)=>ar?arabic:en;
  const order=collection==="orders";
  const outgoing = ["salesInvoices", "customerCredits"].includes(collection);
  const credit = ["customerCredits", "credits"].includes(collection);
  const party = outgoing ? state.customers.find((row: Row) => row.id === document.customer) : state.suppliers.find((row: Row) => row.id === document.supplier);
  const currency=document.currency||state.settings.currency;
  const v=voucher({...document,currency});
  const fmt=(n:number)=>escape(money(n,currency));
  const title=order?tr("Purchase order","أمر الشراء"):credit?tr("Tax credit note","إشعار دائن ضريبي"):tr("Tax invoice","فاتورة ضريبية");
  const cells=(tag:string,items:string[])=>"<tr>"+items.map(i=>"<"+tag+">"+i+"</"+tag+">").join("")+"</tr>";
  const lines=(document.lines||[]).map((l:Row,i:number)=>cells("td",[
    escape(state.items.find((item:Row)=>item.id===l.item)?.name||l.item),escape(l.qty),fmt(l.price),escape(l.discount||0)+"%",
    escape(l.taxTreatment||tr("Review required","يلزم التحقق")),escape(l.taxRate??document.tax??0)+"%",fmt(v.netLines[i])
  ])).join("");
  const trn=(entity?:Row)=>escape(entity?.address)+"<br>TRN "+escape(entity?.taxId||tr("Not recorded","غير مسجّل"));
  const recorded=document.amount??v.total;
  const warning=Number(recorded)!==v.total?tr("Recorded amount differs from calculated lines. Review before use.","يختلف المبلغ المسجل عن مجموع البنود. راجع المستند قبل استخدامه."):"";
  w.document.write([
    '<!doctype html><html lang="'+(ar?'ar':'en')+'" dir="'+(ar?'rtl':'ltr')+'"><head><title>'+title+'</title>',
    '<style>body{font:14px Arial;padding:32px;color:#231e29}table{border-collapse:collapse;width:100%;margin-block:16px}td,th{padding:9px;text-align:start;border-bottom:1px solid #ddd}strong{color:#952d21}tr{break-inside:avoid}</style></head><body>',
    "<h1>"+escape(state.settings.company)+"</h1>",trn(state.settings),
    "<h2>"+title+" · "+escape(document.number||document.id)+"</h2>",escape(document.date)+" · "+escape(currency),
    "<h3>"+(outgoing?tr("Customer","العميل"):tr("Supplier","المورد"))+" · "+escape(party?.name||document.customer||document.supplier)+"</h3>",trn(party),
    order?"<p>"+tr("Delivery","التسليم")+" · "+escape(document.due)+" · "+escape(document.deliveryAddress)+"</p>":"",
    "<table>"+cells("th",ar?["الصنف أو الخدمة","الكمية","السعر","الخصم","المعاملة الضريبية","الضريبة","الصافي"]:["Item / service","Quantity","Price","Discount","Tax treatment","Tax rate","Net"])+lines+"</table>",
    "<table>"+cells("td",[tr("Net amount","المبلغ الصافي"),fmt(v.subtotal)])+cells("td",[tr("VAT / tax","الضريبة"),fmt(v.tax)])+
    cells("td",[tr("Freight","الشحن"),fmt(v.freight)])+cells("th",[tr("Total","الإجمالي"),fmt(recorded)])+"</table>",
    "<strong>"+warning+"</strong><p>"+escape(document.paymentTerms)+"</p><p>"+escape(document.note)+"</p>",
    order?"":tr("Tax treatment and statutory validity require qualified review.","تتطلب المعاملة الضريبية وصحة المستند مراجعة مختص."),
    "</body></html>"
  ].join(""));
  w.document.close();
  if(order){w.focus();w.print();}
}
function DataTools({
  ar,
  revision,
  company,
  task,
}: {
  ar: boolean;
  revision: number;
  company: string;
  task: (fn: () => Promise<unknown>) => Promise<void>;
}) {
  const [pass, setPass] = useState(""),
    [backup, setBackup] = useState<Row | null>(null),
    [preview, setPreview] = useState<Row | null>(null),
    [confirmation, setConfirmation] = useState("");
  const [kind, setKind] = useState("supplier"),
    [csv, setCsv] = useState(""),
    [checked, setChecked] = useState(false);
  const [batch, setBatch] = useState<Row | null>(null);
  const templates: Record<string,string> = {
    journal: "reference,date,reason,account,debit,credit",
    invoice: "side,party,reference,date,due,account,amount,taxAmount,gross,reason",
    settlement: "reference,date,side,party,invoice,bankLedger,amount,total",
    movement: "reference,date,item,qty,fromWarehouse,toWarehouse,bin,toBin,lot,serial,amount,reason",
  };
  const template = templates[kind];
  const historical = Boolean(template);
  function parseCSV(input: string) {
    const rows: string[][] = [];
    let row: string[] = [],
      cell = "",
      quoted = false;
    for (let i = 0; i < input.length; i++) {
      const c = input[i];
      if (c === '"') {
        if (quoted && input[i + 1] === '"') {
          cell += '"';
          i++;
        } else quoted = !quoted;
      } else if (c === "," && !quoted) {
        row.push(cell);
        cell = "";
      } else if ((c === "\n" || c === "\r") && !quoted) {
        if (c === "\r" && input[i + 1] === "\n") i++;
        row.push(cell);
        if (row.some(Boolean)) rows.push(row);
        row = [];
        cell = "";
      } else cell += c;
    }
    if (quoted) throw Error("Unclosed CSV quote.");
    row.push(cell);
    if (row.some(Boolean)) rows.push(row);
    const keys = (rows.shift() || []).map(key => key.trim());
    if (
      new Set(keys).size !== keys.length ||
      (historical ? !template.split(",").every(key => keys.includes(key)) : !keys.includes("name")) ||
      keys.some((k) => ["__proto__", "constructor", "prototype"].includes(k))
    )
      throw Error("Use the headers from the CSV template.");
    if (rows.some(row => row.length !== keys.length)) throw Error("CSV row length differs from header.");
    return rows.map((row) =>
      Object.fromEntries(keys.map((key, i) => [key.trim(), row[i] || ""])),
    );
  }
  return (
    <>
      <section className="panel">
        <h2>{ar ? "استيراد البيانات والفواتير" : "Import records and invoices"}</h2>
        <select
          aria-label="Import type"
          value={kind}
          onChange={(e) => {
            setKind(e.target.value);
            setBatch(null);
            setCsv("");
            setChecked(false);
          }}
        >
          <option value="supplier">{ar ? "الموردون" : "Suppliers"}</option>
          <option value="item">{ar ? "الأصناف" : "Items"}</option>
          <option value="settlement">{ar ? "المدفوعات والمقبوضات السابقة" : "Historical payments and receipts"}</option>
          <option value="movement">{ar ? "تحويلات وصرف المخزون السابقة" : "Historical stock transfers and issues"}</option>
          <option value="invoice">{ar ? "فواتير الخدمات المفتوحة بالدرهم" : "Open service invoices in AED"}</option>
          <option value="journal">{ar ? "قيود افتتاحية وتاريخية بالدرهم" : "Opening and historical journals in AED"}</option>
        </select>
        {kind === "invoice" && <p>{ar ? "استخدم معرف الطرف والحساب. راجع القيود قبل ترحيل الفواتير غير المسددة." : "Import up to 100 unpaid service invoices. Use supplier or customer for side, existing party and ledger IDs, ISO dates, net amount, tax and gross in AED. Confirming posts the invoices and journals."}</p>}
        {kind === "journal" && <p>{ar ? "اجمع سطور كل قيد تحت مرجع وتاريخ وبيان واحد. يجب تساوي المدين والدائن." : "Use the same reference, date and narration for each voucher’s lines. Debits and credits must balance per voucher. Use linked workflows for payables, receivables and stock."}</p>}
        {kind === "settlement" && <p>{ar ? "سجل دفعات سابقة فقط. استخدم معرف الفاتورة والطرف والحساب. كرر مرجع الدفعة وإجماليها لكل تخصيص. لن يتم إرسال أموال." : "Record completed payments only. No money will be sent. Use supplier or customer, party ID, invoice ID and bank ledger ID. Repeat the payment reference and total on each allocation. Use AED and YYYY-MM-DD dates. Up to 100 rows."}</p>}
        {kind === "movement" && <p>{ar ? "استخدم معرف الصنف والمستودع والقيمة الإجمالية بالتكلفة. اترك المستودع الهدف فارغاً للصرف فقط. رتب الحركات زمنياً." : "Use item and warehouse IDs, YYYY-MM-DD dates in order and the total AED cost of each movement. Leave toWarehouse empty only for an issue. Blank source bin allows automatic selection. Up to 100 rows."}</p>}
        <button
          onClick={() =>
            download(
              kind + "-template.csv",
              historical ? template + "\n" : kind === "supplier"
                ? "name,email,terms,creditDays,leadDays\n"
                : "name,sku,unit,supplier,price,stock,reorder,target,inspectionRequired\n",
              "text/csv",
            )
          }
        >
          {ar ? "تنزيل نموذج CSV" : "Download CSV template"}
        </button>
        <label>
          {ar ? "ملف CSV" : "CSV file"}
          <input
            type="file"
            accept=".csv,text/csv"
            key={kind}
            onChange={async (e) => {
              const f = e.target.files?.[0];
              setBatch(null);
              setChecked(false);
              setCsv("");
              if (f && f.size <= 1_000_000) {
                setCsv(await f.text());
                setChecked(false);
              }
            }}
          />
        </label>
        {historical ? <>
          <button disabled={!csv} onClick={() => task(async () => {
            setBatch(null);
            setBatch(await api("/assist/" + kind + "-import", {revision, rows: parseCSV(csv)}));
          })}>{ar ? "معاينة القيود" : kind === "journal" ? "Preview journals" : kind === "settlement" ? "Preview settlements" : kind === "movement" ? "Preview stock movements" : "Preview invoice postings"}</button>
          {batch && batch.revision === revision && <>
            {batch.steps.map(({effects: [bill]}: Row) => <article key={bill.id}>
              {kind === "movement" ? <>
                <strong>{bill.reference} · {bill.date} · {bill.item} · {money(bill.amount)} AED</strong>
                <p>{bill.reason}</p>
                {bill.movements.map((m:Row)=><p key={m.id}>{m.warehouse} · {m.qty} · {m.allocations.map((a:Row)=>[a.position,a.bin,a.lot,a.serial].filter(Boolean).join(" / ")).join(", ")}</p>)}
              </> : kind === "settlement" ? <>
                <strong>{bill.reference} · {bill.date} · {bill.party} · {bill.bankLedger} · {money(bill.amount)} AED</strong>
                <p>{bill.side === "supplier" ? (ar ? "دفعة مورد" : "Supplier payment") : (ar ? "مقبوضات عميل" : "Customer receipt")}</p>
                {bill.allocations.map((a:Row)=><p key={a.invoice}>{a.invoice} · {money(a.amount)} AED</p>)}
              </> : kind === "journal" ? <strong>{bill.reference} · {bill.date} · {bill.description} · AED</strong> : <>
                <strong>{bill.number} · {bill.supplier || bill.customer} · {bill.date} · {money(bill.amount)} AED</strong>
                <p>{bill.reason} · {ar ? "الاستحقاق" : "Due"} {bill.due}</p>
              </>}
              {bill.entries.map((line: Row, index: number) => <p key={index}>{line.account} · {line.debit ? (ar ? "مدين" : "Debit") : (ar ? "دائن" : "Credit")} {money(line.debit || line.credit || 0)}</p>)}
            </article>)}
            <button onClick={() => task(async () => {
              await api("/assist/plans/" + batch.id + "/confirm", {});
              setBatch(null);
              setCsv("");
            })}>{ar ? "تأكيد الترحيل" : kind === "journal" ? "Confirm journal postings" : kind === "settlement" ? "Confirm settlements" : kind === "movement" ? "Confirm stock movements" : "Confirm invoice postings"} ({batch.steps.length})</button>
          </>}
        </> : <><button
          disabled={!csv}
          onClick={() =>
            task(async () => {
              await api("/imports", {
                action: kind,
                data: { rows: parseCSV(csv), preview: true },
                revision,
                requestId: crypto.randomUUID(),
              });
              setChecked(true);
            })
          }
        >
          Validate import
        </button>
        <button
          disabled={!checked}
          onClick={() =>
            task(async () => {
              await api("/imports", {
                action: kind,
                data: { rows: parseCSV(csv), preview: false },
                revision,
                requestId: crypto.randomUUID(),
              });
              setChecked(false);
              setCsv("");
            })
          }
        >
          Import validated rows
        </button></>}
        <p className="hint">
          Imports are atomic. New suppliers still require qualification.
        </p>
      </section>
      <section className="panel">
        <h2>Encrypted backup & recovery</h2>
        <p>
          Keep backups in independent storage. The passphrase cannot be
          recovered. Portable exports support up to 10 MB of attachments.
        </p>
        <label>
          Backup passphrase
          <input
            type="password"
            minLength={12}
            value={pass}
            onChange={(e) => {
              setPass(e.target.value);
              setPreview(null);
            }}
            autoComplete="off"
          />
        </label>
        <button
          disabled={pass.length < 12}
          onClick={() =>
            task(async () => {
              const result = await api("/backup/export", { passphrase: pass });
              download(
                "lubriflow-" + localDate() + ".encrypted.json",
                JSON.stringify(result),
              );
              setPass("");
            })
          }
        >
          Download encrypted backup
        </button>
        <label>
          Restore file
          <input
            type="file"
            accept=".json"
            onChange={async (e) => {
              const file = e.target.files?.[0];
              setPreview(null);
              if (file && file.size <= 20_000_000) {
                try {
                  setBackup(JSON.parse(await file.text()));
                } catch {
                  setBackup(null);
                }
              }
            }}
          />
        </label>
        <button
          disabled={!backup || pass.length < 12}
          onClick={() =>
            task(async () =>
              setPreview(
                await api("/backup/restore", {
                  passphrase: pass,
                  envelope: backup,
                  revision,
                  preview: true,
                }),
              ),
            )
          }
        >
          Verify backup
        </button>
        {preview && (
          <>
            <p>
              Verified: {preview.orders} orders · {preview.invoices} invoices ·{" "}
              {preview.documents} documents. Restoration replaces current
              business records.
            </p>
            <label>
              Type “{company}” to confirm
              <input
                value={confirmation}
                onChange={(e) => setConfirmation(e.target.value)}
              />
            </label>
            <button
              className="danger-button"
              disabled={confirmation !== company}
              onClick={() =>
                task(async () => {
                  await api("/backup/restore", {
                    passphrase: pass,
                    envelope: backup,
                    revision,
                    preview: false,
                    company: confirmation,
                  });
                  setPreview(null);
                  setBackup(null);
                  setPass("");
                })
              }
            >
              Restore verified backup
            </button>
          </>
        )}
      </section>
    </>
  );
}
