"""Deployment-readiness status without exposing operational secrets."""

from urllib.parse import urlparse
from datetime import datetime, timezone, timedelta
from pathlib import Path
import json


def recent_backup(path):
    try:
        timestamp = json.loads(Path(path).read_text())["verifiedAt"]
        age = datetime.now(timezone.utc) - datetime.fromisoformat(timestamp)
        return timedelta(0) <= age <= timedelta(hours=1)
    except (OSError, TypeError, KeyError, ValueError):
        return False


def deployment_readiness(cfg):
    """Report configuration evidence; it is never a production acceptance claim."""
    origin = urlparse(cfg.app_origin)
    from .message_delivery import configured
    email = bool(cfg.messaging_live and configured({"channel": "email"}, cfg))
    whatsapp = bool(cfg.messaging_live and any(
        configured({"channel": "whatsapp", "purpose": purpose}, cfg)
        for purpose in cfg.whatsapp_templates
    ))
    checks = {
        "httpsOrigin": origin.scheme == "https",
        "mfaKey": bool(cfg.mfa_encryption_key),
        "backupEncryption": bool(cfg.backup_encryption_key),
        "offsiteBackup": bool(cfg.backup_bucket),
        "documentObjectStore": bool(cfg.s3_bucket),
        "ocrConfigured": bool(cfg.azure_document_endpoint and getattr(cfg, "azure_document_key", "")),
        "liveEmailConfigured": email,
        "liveWhatsAppConfigured": whatsapp,
        "messagingSandboxOrLive": not cfg.messaging_live or (bool(cfg.messaging_tenant_ids) and (email or whatsapp)),
        "oidc": not cfg.oidc_only or bool(cfg.oidc_issuer),
    }
    marker = getattr(cfg, "backup_status_path", "")
    if marker:
        verified = recent_backup(marker)
        checks.update(backupEncryption=verified, offsiteBackup=verified, recentVerifiedUpload=verified)
    blockers = []
    if cfg.environment == "production":
        required = {
            "httpsOrigin": "Production APP_ORIGIN must use HTTPS.",
            "mfaKey": "Set MFA_ENCRYPTION_KEY before production access.",
            "backupEncryption": "Set BACKUP_ENCRYPTION_KEY for encrypted recovery bundles.",
            "offsiteBackup": "Configure an independent BACKUP_BUCKET before production launch.",
            "messagingSandboxOrLive": "Live messaging requires an authorized tenant and a configured channel.",
        }
        if marker:
            del required["backupEncryption"], required["offsiteBackup"]
            required["recentVerifiedUpload"] = "No verified encrypted backup upload in the last hour."
        blockers = [message for key, message in required.items() if not checks[key]]
    return {
        "environment": cfg.environment,
        "region": getattr(cfg, "aws_default_region", ""),
        "checks": checks,
        "readyForConfiguredEnvironment": not blockers,
        "blockers": blockers,
        "externalAcceptanceRequired": [
            "Independent security assessment",
            "Backup restore drill in independent infrastructure",
            "Real-company UAT and accountant/tax approval",
            "Provider sandbox or production acceptance",
        ],
    }
