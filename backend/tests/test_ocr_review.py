import httpx
from types import SimpleNamespace
from test_api import client, setup_order, mutation  # noqa: F401
from lubriflow import ocr
from lubriflow.db import Session
from lubriflow.models import User


def test_ocr_poll_retry_and_attachment_privacy(client, monkeypatch):  # noqa: F811
    _, _, order = setup_order(client)
    workspace = client.get("/api/workspace").json()
    doc = client.post("/api/documents", data=dict(collection="orders", target=order,
        revision=workspace["revision"]), files={"file": ("demo.pdf", b"%PDF-test", "application/pdf")}).json()["id"]
    base = "https://fictional.cognitiveservices.azure.com"
    monkeypatch.setattr(ocr, "settings", lambda: SimpleNamespace(
        azure_document_endpoint=base, azure_document_key="test"))
    operation = base + "/documentintelligence/documentModels/prebuilt-invoice/analyzeResults/test"
    monkeypatch.setattr(ocr.httpx, "post", lambda *a, **kw: httpx.Response(
        202, headers={"operation-location": operation}))
    def capture(action):
        return client.post("/api/ocr", json=dict(action=action, document=doc))
    assert capture("start").status_code == 400
    assert mutation(client, "settings", {"aiProcessingConsent": True}).is_success
    assert capture("start").json() == {"status": "Running"}
    assert capture("start").status_code == 400
    current = client.get("/api/workspace").json()
    attachment = current["state"]["attachments"][0]
    assert "key" not in attachment and "operation" not in attachment["ocr"]
    def unavailable(*args, **kwargs):
        raise httpx.ReadTimeout("test")
    monkeypatch.setattr(ocr.httpx, "get", unavailable)
    assert capture("poll").status_code == 400
    monkeypatch.setattr(ocr.httpx, "get", lambda *a, **kw: httpx.Response(200, json={"status": "running"}))
    assert capture("poll").json()["status"] == "Running"
    assert client.get("/api/workspace").json()["revision"] == current["revision"]
    fields = {"InvoiceId": {"valueString": "INV-TEST", "confidence": 0.98}}
    result = dict(status="succeeded", analyzeResult=dict(documents=[dict(fields=fields)]))
    monkeypatch.setattr(ocr.httpx, "get", lambda *a, **kw: httpx.Response(200, json=result))
    assert capture("poll").json()["fields"]["InvoiceId"]["value"] == "INV-TEST"
    with Session.begin() as db:
        user = db.get(User, workspace["actor"]["id"])
        user.role = "viewer"
    assert client.get("/api/ocr").status_code == 403
    assert "ocr" not in client.get("/api/workspace").json()["state"]["attachments"][0]
