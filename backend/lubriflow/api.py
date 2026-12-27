"""FastAPI composition and HTTP boundaries. Business changes enter through authenticated company context."""

from copy import deepcopy
from collections import OrderedDict
from threading import Lock
from time import monotonic
import hashlib
import logging
from uuid import uuid4
from fastapi import FastAPI, Depends, Request, Response, UploadFile, File, Form
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, delete, text as sql_text
from sqlalchemy.exc import IntegrityError
from .team import router as team_router
from .corrections import Correction, queue as correction_queue
from .team_access import enforce
from .field_edits import catalog as field_catalog
from .visibility import restricted, project, command_data, MODULES
from .access_reports import authorize, export_rights, FINANCIAL
from .config import settings
from .db import database
from .models import Tenant, User, LoginSession, AutomationRun, now
from .security import router as security_router
from .auth import current_user, staff, authenticate, actor, role, hash_password, digest
from .domain import RuleError, require, get, today, text, amount, identifier, allowed, procurement_insights
from .repository import load, save, tenant_lock, execute, replay_command, remember_command
from .finance import chart, reports
from .storage import put_document, read_document, remove_document
from .backup import router as backup_router
from .ocr import router as ocr_router
from .sso import router as sso_router
from .companies import router as companies_router
from .uae_tax_api import router as uae_tax_router
from .uae_compliance_api import router as uae_compliance_router
from .control import router as control_router
from .assist import router as assist_router
from starlette.middleware.sessions import SessionMiddleware

from .team_events import lifespan

app = FastAPI(lifespan=lifespan,title="LubriFlow API", version="0.1.0", docs_url="/api/docs", openapi_url="/api/openapi.json")
logger = logging.getLogger("lubriflow")


class BodyLimit:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        chunks, size = [], 0
        while True:
            event = await receive()
            if event["type"] == "http.disconnect":
                return
            size += len(event.get("body", b""))
            if size > 20_000_000:
                return await JSONResponse({"detail": "Request is too large."}, status_code=413)(
                    scope, receive, send
                )
            chunks.append(event)
            if not event.get("more_body", False):
                break

        async def replay():
            return chunks.pop(0) if chunks else await receive()

        await self.app(scope, replay, send)


app.add_middleware(BodyLimit)
if settings().oidc_issuer:
    app.add_middleware(SessionMiddleware, secret_key=settings().oidc_session_secret,
                       session_cookie="lubriflow_oidc", max_age=300, same_site="lax",
                       https_only=settings().environment == "production")

app.include_router(backup_router)
app.include_router(ocr_router)
app.include_router(security_router)
app.include_router(sso_router)
app.include_router(companies_router)
app.include_router(uae_tax_router)
app.include_router(uae_compliance_router)
app.include_router(assist_router)
app.include_router(team_router)
app.include_router(control_router)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        if (
            request.headers.get("x-lubriflow-request") != "1"
            or request.headers.get("origin") != settings().app_origin
        ):
            return JSONResponse({"detail": "Untrusted request origin."}, status_code=403)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "same-origin"
    if settings().environment == "production":
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
    return response


@app.exception_handler(RuleError)
@app.exception_handler(ValueError)
async def domain_error(request, exc):
    return JSONResponse({"detail": str(exc)}, status_code=409 if "Workspace changed" in str(exc) else 400)


@app.exception_handler(IntegrityError)
async def integrity_error(request, exc):
    return JSONResponse(
        {"detail": "A conflicting or duplicate record exists. Refresh and retry."}, status_code=409
    )


@app.exception_handler(KeyError)
async def missing_field(request, exc):
    return JSONResponse(
        {"detail": "A required field is missing. Review the voucher fields."}, status_code=400
    )


class Login(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)
    code: str = Field(default="", max_length=100)


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=12, max_length=128)
    code: str = Field(default="", max_length=100)


class Command(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: str = Field(pattern=r"^[A-Za-z]{1,40}$")
    data: dict = Field(default_factory=dict)
    requestId: str = Field(pattern=r"^[A-Za-z0-9_-]{8,120}$")
    revision: int = Field(ge=0)


class BankImportPreview(BaseModel):
    model_config = ConfigDict(extra="forbid")
    csv: str = Field(min_length=1, max_length=1_000_000)
    bankLedger: str
    statementCurrency: str
    openingBalance: str | float | None = None
    mappingId: str | None = None
    mapping: dict[str, str] = Field(default_factory=dict, max_length=20)


class MaterialPlanPreview(BaseModel):
    model_config = ConfigDict(extra="forbid")
    bom: str = Field(max_length=100)
    qty: float = Field(gt=0, le=1_000_000_000)
    warehouse: str = Field(max_length=100)
    reference: str = Field(min_length=1, max_length=100)
    bomSelections: dict[str, str] = Field(default_factory=dict, max_length=200)
    createPurchaseRequests: bool = False


@app.post('/api/material-plan-preview')
def material_plan_preview(body: MaterialPlanPreview, user=Depends(staff), db=Depends(database)):
    from .material_planning import plan
    role(user, 'admin', 'production')
    return plan(load(db, tenant_lock(db, user.tenant_id)), body.model_dump())


@app.post("/api/bank-import-preview")
def bank_import_preview(body: BankImportPreview, user=Depends(staff), db=Depends(database)):
    from .bank_import import import_statement
    role(user, "admin", "finance")
    s = load(db, tenant_lock(db, user.tenant_id))
    return import_statement(s, body.model_dump(), actor(user), preview=True)


@app.get("/api/bank-match-suggestions/{statement_id}")
def bank_match_suggestions(statement_id: str, user=Depends(staff), db=Depends(database)):
    from .bank_import import suggestions
    role(user, "admin", "finance")
    return suggestions(load(db, tenant_lock(db, user.tenant_id)), statement_id)


def visible_document(user, doc):
    if user.role in {"admin", "finance"}:
        return True
    if doc.get("portalSupplier"):
        return False
    return doc["collection"] != "invoices" and (
        user.role in {"buyer", "approver"} or doc.get("actor") == user.id
        or (doc["collection"] == "receipts" and user.role in {"stores", "quality"})
    )


def snapshot(db, tenant, user, state=None):
    if state is None:
        state = load(db, tenant)
    state["attachments"] = [d for d in state["attachments"] if visible_document(user, d)]
    for doc in state["attachments"]:
        doc.pop("key", None)
        if user.role not in {"admin", "finance"}:
            doc.pop("ocr", None)
        elif doc.get("ocr"):
            doc["ocr"].pop("operation", None)
            doc["ocr"].pop("reservation", None)
    if user.role not in {"admin", "buyer", "approver", "finance"}:
        state["communications"] = []
        for supplier in state["suppliers"]:
            supplier.pop("messaging", None)
    if user.role not in {"admin","finance"}:
        for collection in (
            "accountingDocuments", "bankFxMovements", "voucherTypes", "financeBudgets",
            "partyFunds", "fundAllocations", "fundRefunds", "financeSchedules", "fxRevaluations",
            "paymentProposals", "bankStatements", "journal", "payments", "assets",
            "depreciationRuns", "taxReturns",
        ):
            state[collection]=[]
    state["drafts"] = [d for d in state["drafts"] if d["actor"] == user.id]
    if user.role not in {"admin", "finance", "sales"}:
        state["customerPayments"] = []
    if user.role != "admin":
        state["accounts"] = state["accounts"] if user.role == "finance" else []
    if restricted(user):
        return dict(state=project(db,user,state),revision=tenant.revision,actor=dict(actor(user),canCorrect=allowed(actor(user),"requestCorrection"),editFields=field_catalog(user),exports=export_rights(user),blockReports=user.access.get("blockReports",[]),rights=user.rights))
    return dict(state=state, revision=tenant.revision, actor=dict(actor(user),canCorrect=allowed(actor(user),"requestCorrection"),editFields=field_catalog(user),exports=export_rights(user),blockReports=user.access.get("blockReports",[]),rights=user.rights,manualOnly=user.access.get("manualOnly",[]),automate=user.custom is None or user.access.get("automate",False)))


@app.get("/api/health")
def health(db=Depends(database)):
    db.execute(sql_text("SELECT 1"))
    return {"status": "ok", "service": "lubriflow-api"}


@app.get("/api/readiness")
def readiness(user=Depends(staff)):
    from .readiness import deployment_readiness

    role(user, "admin")
    return deployment_readiness(settings())


@app.post("/api/auth/login")
def login(data: Login, response: Response, db=Depends(database)):
    require(not settings().oidc_only, "Password sign-in is disabled. Use company SSO.")
    user, token = authenticate(db, data.email.strip(), data.password, data.code)
    response.set_cookie(
        "lubriflow_session",
        token,
        httponly=True,
        secure=settings().environment == "production",
        samesite="strict",
        max_age=8 * 3600,
        path="/",
    )
    return actor(user)


@app.get("/api/auth/me")
def me(user=Depends(current_user)):
    return actor(user)


@app.post("/api/auth/password")
def change_password(
    body: PasswordChange, response: Response, user=Depends(current_user), db=Depends(database)
):
    from .security import proof
    user = proof(db, user, body.current_password, body.code)
    user.password_hash = hash_password(body.new_password)
    db.execute(delete(LoginSession).where(LoginSession.user_id == user.id))
    tenant = tenant_lock(db, user.tenant_id)
    state = load(db, tenant)
    audit(state, user, "Password changed", "Existing sessions revoked.")
    save(db, tenant, state)
    db.commit()
    response.delete_cookie("lubriflow_session", path="/")
    return {"ok": True, "message": "Password changed. Sign in again."}


@app.post("/api/auth/logout")
def logout(request: Request, response: Response, user=Depends(current_user), db=Depends(database)):
    db.execute(
        delete(LoginSession).where(
            LoginSession.token_hash == digest(request.cookies.get("lubriflow_session", ""))
        )
    )
    db.commit()
    response.delete_cookie("lubriflow_session", path="/")
    return {"ok": True}


_workspace_cache = OrderedDict()
_workspace_lock = Lock()


@app.get("/api/corrections")
def correction_list(user=Depends(staff), db=Depends(database)):
    return correction_queue(db, user, snapshot)


@app.post("/api/corrections")
def correction_request(body: Correction, user=Depends(staff), db=Depends(database)):
    return correction_queue(db, user, snapshot, body)


@app.get("/api/workspace")
def workspace(user=Depends(staff), db=Depends(database)):
    tenant = tenant_lock(db, user.tenant_id, read_only=True)
    from .auth import verify_current_rights
    verify_current_rights(db,user)
    if restricted(user):
        return snapshot(db,tenant,user)
    # Authenticate and resolve membership on every request, including warm reads.
    key = (tenant.id, tenant.revision, user.id, user.role, user.name, user.rights)
    with _workspace_lock:
        cached = _workspace_cache.get(key)
        if cached and cached[0] > monotonic():
            _workspace_cache.move_to_end(key)
            return Response(cached[1], media_type="application/json")
    response = JSONResponse(snapshot(db, tenant, user))
    if len(response.body) <= 8_000_000:
        with _workspace_lock:
            _workspace_cache[key] = (monotonic() + 20, response.body)
            while len(_workspace_cache) > 8:
                _workspace_cache.popitem(last=False)
    return response


@app.post("/api/workspace")
def command(body: Command, user=Depends(staff), db=Depends(database)):
    # Filter the command's flushed state through the same role checks as a GET.
    # Replayed requests need the current workspace, not the historical response.
    tenant=tenant_lock(db,user.tenant_id)
    from .auth import verify_current_rights
    verify_current_rights(db,user)
    enforce(db,user,body.action)
    payload=command_data(db,user,load(db,tenant),body.action,body.data) if restricted(user) else body.data
    saved = {}
    result, revision, duplicate = execute(
        db, user.tenant_id, actor(user), body.action, payload, body.requestId, body.revision,
        saved_state=saved,
    )
    output = snapshot(db, db.get(Tenant, user.tenant_id), user, None if duplicate else saved)
    if restricted(user):
        result={"id":result.get("id")}
    response = JSONResponse(dict(**output, result=result, duplicate=duplicate))
    db.commit()
    return response


@app.get("/api/export")
def export_rows(key:str,revision:int,currency:str="",start:str="2000-01-01",end:str|None=None,user=Depends(staff),db=Depends(database)):
    from .auth import verify_current_rights
    tenant=tenant_lock(db,user.tenant_id,read_only=True)
    verify_current_rights(db,user)
    authorize(user,key)
    require(revision==tenant.revision,"The data changed. Refresh before exporting.")
    if key.startswith("report."):
        role(user,"admin","finance")
        name=key.removeprefix("report.")
        require(not restricted(user),"Unsupported report.")
        if name=="openInvoices":
            from .cash_review import outlook
            state=load(db,tenant)
            result=outlook(state,today())
            return {"rows":[dict(row,company=state["settings"]["company"],asOf=result["asOf"],events=" | ".join(" ".join(str(event[k]) for k in ("date","kind","id","amount")) for event in row["activity"])) for row in result["rows"] if row["currency"]==currency]}
        require(name in FINANCIAL,"Unsupported report.")
        rows=reports(load(db,tenant),start,end or today())[name]
        if name=="cashFlow": rows=rows["entries"]
    else:
        require(key in MODULES,"Unknown collection.")
        state=snapshot(db,tenant,user)["state"]
        records=state["records"] if restricted(user) else state
        require(key in records,"Collection unavailable.")
        rows=records[key]
    # Match the scalar columns of the browser CSV. Never return nested credentials or internal keys.
    return {"rows":[{k:v for k,v in row.items() if isinstance(v,(str,int,float,bool))} for row in rows]}


@app.get("/api/finance")
def financial_reports(
    start: str = "2000-01-01", end: str | None = None, user=Depends(staff), db=Depends(database)
):
    role(user, "admin", "finance")
    s = load(db, tenant_lock(db, user.tenant_id))
    return dict(accounts=chart(s), reports=reports(s, start, end or today()))


@app.get("/api/inventory-report")
def inventory_report_endpoint(user=Depends(staff), db=Depends(database)):
    from .inventory import inventory_report
    return inventory_report(load(db, tenant_lock(db, user.tenant_id)))


@app.get("/api/barcode")
def barcode_lookup(code: str, user=Depends(staff), db=Depends(database)):
    require(0 < len(code) <= 200, "Scan a valid barcode.")
    s = load(db, tenant_lock(db, user.tenant_id))
    matches = [i for i in s["items"] if code in {i.get("barcode"), i.get("sku")}]
    require(len(matches) == 1, "Barcode is unknown or ambiguous.")
    return dict(item=matches[0], positions=[p for p in s["stockPositions"] if p["item"] == matches[0]["id"]])


@app.get("/api/stock-trace")
def stock_trace(item: str, lot: str = "", serial: str = "", user=Depends(staff), db=Depends(database)):
    s = load(db, tenant_lock(db, user.tenant_id))
    get(s, "items", item)
    moves = [m for m in s["stockMoves"] if m["item"] == item and
             (not lot and not serial or any((not lot or a["lot"] == lot) and (not serial or a["serial"] == serial) for a in m.get("allocations", [])))]
    references = {m["reference"] for m in moves}
    production = [p for p in s["productionOrders"] if p["id"] in references]
    related_ids = {p.get("outputMovement") for p in production} | {c["movement"] for p in production for c in p["consumption"]}
    genealogy = [m for m in s["stockMoves"] if m["id"] in related_ids]
    related_references = references | {m["reference"] for m in genealogy}
    return dict(movements=moves, production=production, genealogy=genealogy,
                receipts=[r for r in s["receipts"] if r["id"] in related_references],
                deliveries=[r for r in s["deliveries"] if r["id"] in related_references],
                returns=[r for r in s["salesReturns"] if r["id"] in related_references])


class MessagePreview(BaseModel):
    model_config = ConfigDict(extra="forbid")
    purpose: str = Field(max_length=30)
    source: str = Field(max_length=100)
    channel: str = Field(max_length=20)


@app.post("/api/supplier-message-preview")
def supplier_message_preview(body: MessagePreview, user=Depends(staff), db=Depends(database)):
    from .messaging import queue
    role(user, "admin", "buyer")
    s = load(db, tenant_lock(db, user.tenant_id))
    # In-memory preview only: no save, queue persistence or network side effects.
    return queue(s, body.purpose, body.source, body.channel, actor(user))


@app.get("/api/procurement-insights")
def procurement_reports(lookback_days: int = 90, user=Depends(staff), db=Depends(database)):
    role(user, "admin", "buyer", "approver", "finance")
    return procurement_insights(load(db, tenant_lock(db, user.tenant_id)), lookback_days)


class UserInput(BaseModel):
    email: str = Field(max_length=254)
    name: str = Field(min_length=1, max_length=200)
    role: str
    password: str = Field(min_length=12, max_length=128)
    supplier_id: str | None = None


@app.get("/api/users")
def users(user=Depends(staff), db=Depends(database)):
    role(user, "admin")
    return [
        dict(id=u.id, name=u.name, email=u.email, role=u.role, active=u.active, supplier_id=u.supplier_id)
        for u in db.scalars(select(User).where(User.tenant_id == user.tenant_id))
    ]


@app.post("/api/users")
def add_user(body: UserInput, user=Depends(staff), db=Depends(database)):
    role(user, "admin")
    require(
        body.role
        in {"admin", "buyer", "requester", "approver", "stores", "quality", "production", "sales", "finance", "viewer", "supplier"},
        "Unknown role.",
    )
    import re

    require(re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", body.email.strip()), "Invalid email.")
    tenant = tenant_lock(db, user.tenant_id)
    s = load(db, tenant)
    if body.role == "supplier":
        get(s, "suppliers", body.supplier_id)
    created = User(
        tenant_id=user.tenant_id,
        email=body.email.strip().casefold(),
        name=body.name,
        role=body.role,
        supplier_id=body.supplier_id if body.role == "supplier" else None,
        password_hash=hash_password(body.password),
    )
    db.add(created)
    audit(s, user, "User created", body.email)
    save(db, tenant, s)
    db.commit()
    return {"id": created.id}


@app.post("/api/users/{user_id}/disable")
def disable_user(user_id: str, user=Depends(staff), db=Depends(database)):
    role(user, "admin")
    require(user_id != user.id, "You cannot disable your own account.")
    tenant = tenant_lock(db, user.tenant_id)
    target = db.scalar(select(User).where(User.id == user_id, User.tenant_id == user.tenant_id))
    require(target is not None, "User not found.")
    from .team import offboard
    offboard(db,user,user_id)
    target.active = False
    db.execute(delete(LoginSession).where(LoginSession.user_id == target.id))
    s = load(db, tenant)
    audit(s, user, "User disabled", target.email)
    save(db, tenant, s)
    db.commit()
    return {"ok": True}


def audit(s, user, action, detail):
    s["audit"].insert(
        0,
        dict(
            id="EV-" + str(uuid4()),
            at=now().isoformat(),
            actor=user.name,
            actorId=user.id,
            action=action,
            detail=detail,
        ),
    )


@app.post("/api/documents")
async def upload(
    collection: str = Form(),
    target: str = Form(),
    revision: int = Form(),
    file: UploadFile = File(),
    user=Depends(staff),
    db=Depends(database),
):
    actions = {
        "orders": "order",
        "requisitions": "requisition",
        "quotes": "quote",
        "receipts": "receipt",
        "invoices": "invoice",
    }
    require(
        collection in actions and allowed(actor(user), actions[collection]),
        "Your role cannot attach to this record.",
    )
    return await store_file(collection,target,revision,file,user,db)


@app.post("/api/portal/file")
async def supplier_file(target:str=Form(),revision:int=Form(),file:UploadFile=File(),user=Depends(current_user),db=Depends(database)):
    role(user,"supplier")
    return await store_file("portalSubmissions",target,revision,file,user,db)


async def store_file(collection,target,revision,file,user,db):
    data = await file.read(10_000_001)
    require(0 < len(data) <= 10_000_000, "File must be between 1 byte and 10 MB.")
    kind = (
        "application/pdf"
        if data.startswith(b"%PDF-")
        else "image/png"
        if data.startswith(b"\x89PNG\r\n\x1a\n")
        else "image/jpeg"
        if data.startswith(b"\xff\xd8\xff")
        else None
    )
    require(kind is not None, "Upload a PDF, PNG or JPEG document.")
    from .file_review import inspect_file
    scan=await inspect_file(data,settings())
    tenant = tenant_lock(db, user.tenant_id)
    require(tenant.revision == revision, "Workspace changed. Refresh before saving.")
    s = load(db, tenant)
    target_record=get(s, collection, target)
    if user.role=="supplier":
        require(target_record.get("supplier")==user.supplier_id,"Submission unavailable.")
    key = put_document(user.tenant_id, data)
    try:
        doc = dict(
            id=identifier(s, "DOC"),scan=scan,
            collection=collection,
            target=target,
            key=key,
            name=(file.filename or "document").replace("\r", "").replace("\n", "")[:200],
            type=kind,
            size=len(data),
            sha256=hashlib.sha256(data).hexdigest(),
            actor=user.id,
        )
        if user.role=="supplier":
            doc["portalSupplier"]=user.supplier_id
        s["attachments"].insert(0, doc)
        audit(s, user, "Document uploaded", doc["id"])
        save(db, tenant, s)
        db.commit()
        return {"id": doc["id"]}
    except Exception:
        remove_document(user.tenant_id, key)
        raise


@app.get("/api/documents/{document_id}")
def download(document_id: str, user=Depends(staff), db=Depends(database)):
    s = load(db, tenant_lock(db, user.tenant_id))
    doc = get(s, "attachments", document_id)
    if not visible_document(user, doc):
        from fastapi import HTTPException
        raise HTTPException(404, "Document unavailable.")
    return Response(
        read_document(user.tenant_id, doc["key"]),
        media_type=doc["type"],
        headers={"Content-Disposition": 'attachment; filename="document"'},
    )


def supplier_invitations(state, supplier_id):
    from .domain import qualified
    supplier = get(state, "suppliers", supplier_id)
    if not qualified(supplier):
        return []
    sent = {m["source"] for m in state["communications"]
            if m["supplier"] == supplier_id and m["purpose"] == "rfq"
            and m["status"] in {"Accepted", "Sent", "Delivered", "Read"}}
    return [r for r in state["rfqs"] if r["supplier"] == supplier_id and r["id"] in sent
            and r["status"] == "Open" and r["due"] >= today()]


def supplier_quote(state, user, data):
    from .domain import record_request, dec
    invitation = next((r for r in supplier_invitations(state,user.supplier_id) if r["id"] == data.get("rfq")),None)
    require(invitation is not None, "Invitation unavailable.")
    prices = data.get("prices")
    require(isinstance(prices,dict) and set(prices) == {line["item"] for line in invitation["lines"]},
            "Provide a price for each requested item.")
    from .currency_precision import currency_exponent
    scale = currency_exponent(state["settings"]["currency"])
    freight = amount(data.get("freight",0))
    require(dec(freight) == dec(data.get("freight",0)), "Freight must match the supported precision.")
    values = []
    for line in invitation["lines"]:
        price = amount(prices[line["item"]], True, scale)
        require(dec(price) == dec(prices[line["item"]]), "Use positive prices at the company currency precision.")
        values.append(dict(item=line["item"], qty=line["qty"], price=price))
    lead = dec(data.get("leadDays"))
    require(0 <= lead <= 3650 and lead == int(lead), "Choose a valid lead time.")
    require(isinstance(data.get("valid"),str), "Choose a validity date.")
    return record_request(state,"quote",dict(supplier=user.supplier_id, rfq=invitation["id"],
            lines=values, leadDays=int(lead), valid=data["valid"], paymentDays=30,
            freight=freight,note=text(data.get("note",""))),actor(user))


@app.get("/api/portal")
def portal(user=Depends(current_user), db=Depends(database)):
    role(user, "supplier")
    tenant = tenant_lock(db, user.tenant_id)
    s = load(db, tenant)
    supplier = get(s, "suppliers", user.supplier_id)
    orders = [
        dict(
            id=o["id"],
            date=o["date"],
            due=o["due"],
            status=o["status"],
            tax=o["tax"],
            freight=o["freight"],
            paymentTerms=o["paymentTerms"],
            deliveryAddress=o["deliveryAddress"],
            response=o.get("supplierResponse"),
            lines=[
                dict(**l, name=get(s, "items", l["item"])["name"], unit=get(s, "items", l["item"])["unit"])
                for l in o["lines"]
            ],
        )
        for o in s["orders"]
        if o["supplier"] == supplier["id"]
        and o["status"] in {"Issued", "Acknowledged", "Part received", "Received", "Closed"}
    ]
    return dict(
        company=tenant.name,
        supplier=supplier["name"],
        revision=tenant.revision,
        orders=orders,
        invitations=[dict(id=r["id"],due=r["due"],currency=s["settings"]["currency"],
                          lines=[dict(item=l["item"],qty=l["qty"],name=get(s,"items",l["item"])["name"],
                                      unit=get(s,"items",l["item"])["unit"]) for l in r["lines"]])
                     for r in supplier_invitations(s,user.supplier_id)],
        submissions=[v for v in s["portalSubmissions"] if v["supplier"] == user.supplier_id],
    )


@app.post("/api/portal")
def portal_command(body: Command, user=Depends(current_user), db=Depends(database)):
    role(user, "supplier")
    tenant = tenant_lock(db, user.tenant_id)
    previous, fingerprint = replay_command(db, user.tenant_id, user.id, "portal", body)
    if previous is not None:
        return previous
    require(tenant.revision == body.revision, "Workspace changed. Refresh before saving.")
    s = load(db, tenant)
    if body.action == "quote":
        quote = supplier_quote(s,user,body.data)
        audit(s,user,"Supplier quote",quote["id"])
        save(db,tenant,s)
        result = dict(ok=True,id=quote["id"])
        remember_command(db,user.tenant_id,user.id,body,fingerprint,result)
        db.commit()
        return result
    po = get(s, "orders", body.data.get("po"))
    require(
        po["supplier"] == user.supplier_id
        and po["status"] in {"Issued", "Acknowledged", "Part received", "Received"},
        "Order is unavailable.",
    )
    if body.action == "respond":
        require(
            po["status"] == "Issued"
            and not po.get("supplierResponse")
            and body.data.get("decision") in {"accept", "decline"},
            "Order cannot receive this decision.",
        )
        note = text(body.data.get("note", ""), "Reason", body.data["decision"] == "decline")
        po["supplierResponse"] = dict(decision=body.data["decision"], note=note, actor=user.id)
        if body.data["decision"] == "accept":
            po["status"] = "Acknowledged"
    elif body.action == "submitInvoice":
        number = text(body.data.get("number"), "Invoice reference", True)
        require(
            not any(
                v["supplier"] == user.supplier_id and v["number"].casefold() == number.casefold()
                for v in s["portalSubmissions"] + s["invoices"]
            ),
            "Invoice reference already exists.",
        )
        s["portalSubmissions"].insert(
            0,
            dict(
                id=identifier(s, "SUB"),
                po=po["id"],
                supplier=user.supplier_id,
                number=number,
                amount=amount(body.data.get("amount"), True),
                date=today(),
                status="Awaiting finance review",
                note=text(body.data.get("note", "")),
            ),
        )
    else:
        raise RuleError("Unsupported supplier action.")
    audit(s, user, "Supplier " + body.action, po["id"])
    save(db, tenant, s)
    remember_command(db, user.tenant_id, user.id, body, fingerprint, {"ok": True})
    db.commit()
    return {"ok": True}


@app.get("/api/automation")
def runs(user=Depends(staff), db=Depends(database)):
    role(user, "admin")
    return [
        dict(id=r.id, status=r.status, result=r.result, createdAt=r.created_at.isoformat())
        for r in db.scalars(
            select(AutomationRun)
            .where(AutomationRun.tenant_id == user.tenant_id)
            .order_by(AutomationRun.created_at.desc())
            .limit(50)
        )
    ]


@app.get("/api/automation/preview")
def automation_preview_endpoint(user=Depends(staff), db=Depends(database)):
    from .domain import automation_preview
    role(user, "admin")
    return automation_preview(load(db, tenant_lock(db, user.tenant_id)))


@app.post("/api/automation")
def enqueue(user=Depends(staff), db=Depends(database)):
    role(user, "admin")
    tenant = tenant_lock(db, user.tenant_id)
    require(tenant.settings.get("mode") == "automatic", "Switch to automatic mode first.")
    require(not tenant.settings.get("automationPaused", False), "Automation is paused by the emergency kill switch.")
    existing = db.scalar(
        select(AutomationRun).where(
            AutomationRun.tenant_id == user.tenant_id, AutomationRun.status.in_(["Queued", "Running"])
        )
    )
    if existing:
        return {"id": existing.id, "status": existing.status}
    run = AutomationRun(tenant_id=user.tenant_id, requested_by=user.id)
    db.add(run)
    db.commit()
    return {"id": run.id, "status": run.status}


@app.post("/api/imports")
def import_masters(body: Command, user=Depends(staff), db=Depends(database)):
    from .domain import act

    role(user, "admin")
    require(body.action in {"supplier", "item"}, "Import suppliers or items.")
    rows = body.data.get("rows")
    require(isinstance(rows, list) and 1 <= len(rows) <= 500, "Provide 1–500 rows.")
    tenant = tenant_lock(db, user.tenant_id)
    previous, fingerprint = replay_command(db, user.tenant_id, user.id, "imports", body)
    if previous is not None:
        return previous
    require(tenant.revision == body.revision, "Workspace changed. Refresh before saving.")
    s = load(db, tenant)
    for row in rows:
        if body.action == "item":
            row = deepcopy(row)
            supplier = next((v for v in s["suppliers"] if row.get("supplier") in {v["id"], v["name"]}), None)
            require(supplier is not None, "Unknown supplier in import.")
            row["supplier"] = supplier["id"]
            row["inspectionRequired"] = str(
                row.get("inspectionRequired", row.get("quality", ""))
            ).lower() in {"true", "yes", "1"}
        else:
            require(
                not any(v["name"].casefold() == str(row.get("name", "")).casefold() for v in s["suppliers"]),
                "Duplicate supplier in import.",
            )
        act(s, body.action, row, actor(user))
    if body.data.get("preview", True):
        return {"valid": True, "rows": len(rows)}
    save(db, tenant, s)
    remember_command(db, user.tenant_id, user.id, body, fingerprint, {"imported": len(rows)})
    db.commit()
    return {"imported": len(rows)}
