"""Invoice extraction and review. Treat extracted fields as unverified supplier input."""

import re
from uuid import uuid4
from urllib.parse import urlparse
import httpx
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from .auth import staff, role
from .config import settings
from .db import database
from .domain import require, get
from .repository import tenant_lock, load, save
from .storage import read_document

router = APIRouter(prefix="/api/ocr")


def endpoint():
    cfg = settings()
    require(
        bool(cfg.azure_document_key)
        and bool(
            re.fullmatch(
                r"https://[a-zA-Z0-9-]+\.cognitiveservices\.azure\.com/?", cfg.azure_document_endpoint
            )
        ),
        "Configure the Azure document endpoint and key on the server.",
    )
    return cfg.azure_document_endpoint.rstrip("/")


class OCRRequest(BaseModel):
    document: str
    action: str


@router.get("")
def status(user=Depends(staff), db=Depends(database)):
    role(user, "admin", "finance")
    s = load(db, tenant_lock(db, user.tenant_id))
    return dict(
        configured=bool(settings().azure_document_endpoint and settings().azure_document_key),
        jobs=[
            dict(
                document=d["id"],
                name=d["name"],
                **{k: v for k, v in d.get("ocr", {}).items() if k not in {"operation", "reservation"}},
            )
            for d in s["attachments"]
        ],
    )


@router.post("")
def capture(body: OCRRequest, user=Depends(staff), db=Depends(database)):
    role(user, "admin", "finance")
    base = endpoint()
    tenant = tenant_lock(db, user.tenant_id)
    s = load(db, tenant)
    doc = get(s, "attachments", body.document)
    headers = {"Ocp-Apim-Subscription-Key": settings().azure_document_key}
    if body.action == "start":
        require(s["settings"].get("aiProcessingConsent") is True,
                "An administrator must authorize external invoice extraction for this company.")
        require(not s["settings"].get("automationPaused"), "Automation is paused.")
        require(not doc.get("ocr"), "Extraction already started; check its result.")
        # Persist a reservation before an external call. Unknown outcomes are never retried blindly.
        reservation = str(uuid4())
        doc["ocr"] = {"status": "Starting", "reservation": reservation}
        save(db, tenant, s)
        db.commit()
        try:
            response = httpx.post(
                base + "/documentintelligence/documentModels/prebuilt-invoice:analyze?api-version=2024-11-30",
                content=read_document(user.tenant_id, doc["key"]),
                headers={**headers, "Content-Type": doc["type"]},
                timeout=30,
                follow_redirects=False,
            )
            require(response.status_code == 202, "Provider rejected extraction.")
            operation = response.headers.get("operation-location", "")
            parsed = urlparse(operation)
            require(
                parsed.scheme == "https"
                and parsed.netloc == urlparse(base).netloc
                and parsed.path.startswith(
                    "/documentintelligence/documentModels/prebuilt-invoice/analyzeResults/"
                ),
                "Unexpected OCR result location.",
            )
            result = {"status": "Running", "operation": operation}
        except Exception:
            result = {
                "status": "Failed / outcome unknown",
                "error": "Check provider logs before retrying to avoid duplicate charges.",
            }
    else:
        require(body.action == "poll" and doc.get("ocr", {}).get("operation"), "No running extraction found.")
        operation = doc["ocr"]["operation"]
        require(
            operation.startswith(
                base + "/documentintelligence/documentModels/prebuilt-invoice/analyzeResults/"
            ),
            "Invalid OCR result location.",
        )
        db.commit()
        try:
            response = httpx.get(operation, headers=headers, timeout=15, follow_redirects=False)
        except httpx.RequestError:
            require(False, "Extraction status unavailable. Poll again without resubmitting.")
        require(
            response.status_code == 200 and len(response.content) <= 5_000_000,
            "OCR result unavailable or too large.",
        )
        try:
            out = response.json()
        except ValueError:
            require(False, "Invalid extraction response. Poll again without resubmitting.")
        require(isinstance(out, dict), "Invalid extraction response.")
        if out.get("status") in {"running", "notStarted"}:
            return {"status": "Running"}
        require(out.get("status") in {"succeeded", "failed"}, "Unknown extraction status.")
        result = doc["ocr"]
        if out.get("status") == "succeeded":
            documents = out.get("analyzeResult", {}).get("documents", [])
            require(isinstance(documents, list) and len(documents) == 1 and isinstance(documents[0], dict),
                    "Review the source manually. Expected one invoice in this document.")
            fields = documents[0].get("fields", {})
            require(isinstance(fields, dict) and all(isinstance(v, dict) for v in fields.values()),
                    "Malformed extracted fields.")
            result = dict(
                status="Ready for review",
                fields={
                    k: dict(
                        value=v.get(
                            "valueString",
                            v.get(
                                "valueDate", (v.get("valueCurrency") or {}).get("amount", v.get("content", ""))
                            ),
                        ),
                        confidence=v.get("confidence"),
                    )
                    for k, v in fields.items()
                    if k in {"InvoiceId", "InvoiceDate", "DueDate", "VendorName", "InvoiceTotal", "TotalTax"}
                },
            )
        elif out.get("status") == "failed":
            result = {"status": "Failed", "error": "Provider could not extract the document."}
    tenant = tenant_lock(db, user.tenant_id)
    s = load(db, tenant)
    current = get(s, "attachments", body.document)
    expected = {"reservation": reservation} if body.action == "start" else {"operation": operation}
    require(current["key"] == doc["key"] and all(current.get("ocr", {}).get(k) == v for k, v in expected.items()),
            "Extraction changed. Refresh the document list.")
    current["ocr"] = result
    save(db, tenant, s)
    db.commit()
    return {k: v for k, v in result.items() if k != "operation"}
