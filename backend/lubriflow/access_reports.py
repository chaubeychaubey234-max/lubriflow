"""Explicit report denials and export grants within a company's base role."""

from fastapi import HTTPException
from .domain import require

REPORT_ROUTES = {
    "finance": ("/api/finance",),
    "inventory": ("/api/inventory-report", "/api/stock-trace"),
    "purchasing": ("/api/procurement-insights",),
    "tax": (
        "/api/uae-vat/reconciliation",
        "/api/uae-compliance/corporate-tax-foundation",
        "/api/uae-compliance/einvoice-readiness",
    ),
    "cash": ("/api/assist/cash", "/api/assist/cash/outlook"),
}
FINANCIAL = {"trial", "ledgerDrilldown", "ageing", "reconciliation", "budgetPerformance", "cashFlow"}
REPORT_EXPORTS = {"report." + key for key in FINANCIAL} | {"report.openInvoices"}


def validate_grants(body, modules):
    exports = set(body.exports)
    blocked = set(body.blockReports)
    require(blocked <= REPORT_ROUTES.keys(), "Unknown report restriction.")
    if body.scope != "standard":
        require(exports <= set(body.modules), "Only visible modules can be exported.")
    else:
        require(exports <= modules | REPORT_EXPORTS, "Unknown export.")
    if exports & REPORT_EXPORTS:
        require(body.base == "finance", "Financial exports require a finance role.")
        require(
            "finance" not in blocked or not (exports & (REPORT_EXPORTS - {"report.openInvoices"})),
            "Financial reports are disabled.",
        )
        require("cash" not in blocked or "report.openInvoices" not in exports, "Cash reports are disabled.")
    return dict(exports=sorted(exports), blockReports=sorted(blocked))


def check_report(access, path):
    if any(path in REPORT_ROUTES.get(group, ()) for group in access.get("blockReports", ())):
        raise HTTPException(403, "This report is disabled for your role.")


def export_rights(user):
    return None if user.custom is None else user.access.get("exports", [])


def authorize(user, key):
    grants = export_rights(user)
    if grants is not None and key not in grants:
        raise HTTPException(403, "This export is disabled for your role.")
