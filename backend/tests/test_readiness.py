from types import SimpleNamespace

from lubriflow.readiness import deployment_readiness


def test_verified_backup_marker_rejects_stale_future_and_malformed_evidence(tmp_path):
    import json
    from datetime import datetime, timedelta, timezone
    from lubriflow.readiness import recent_backup
    marker = tmp_path / "latest.json"
    assert not recent_backup(marker)
    marker.write_text("incomplete")
    assert not recent_backup(marker)
    for minutes, expected in [(10, True), (65, False), (-10, False)]:
        timestamp = datetime.now(timezone.utc) - timedelta(minutes=minutes)
        marker.write_text(json.dumps({"verifiedAt": timestamp.isoformat()}))
        assert recent_backup(marker) is expected


def test_production_readiness_identifies_missing_operational_controls():
    result = deployment_readiness(
        SimpleNamespace(
            app_origin="https://erp.example.test",
            environment="production",
            mfa_encryption_key="",
            backup_encryption_key="",
            backup_bucket="",
            s3_bucket="",
            azure_document_endpoint="",
            messaging_live=False,
            smtp_host="",
            twilio_account_sid="",
            oidc_only=False,
            oidc_issuer="",
            aws_default_region="me-central-1",
        )
    )
    assert result["readyForConfiguredEnvironment"] is False
    assert len(result["blockers"]) == 3
    assert "Independent security assessment" in result["externalAcceptanceRequired"]


def test_development_readiness_reports_status_without_claiming_production_acceptance():
    result = deployment_readiness(
        SimpleNamespace(
            app_origin="http://localhost:3000",
            environment="development",
            mfa_encryption_key="",
            backup_encryption_key="",
            backup_bucket="",
            s3_bucket="",
            azure_document_endpoint="",
            messaging_live=False,
            smtp_host="",
            twilio_account_sid="",
            oidc_only=False,
            oidc_issuer="",
            aws_default_region="me-central-1",
        )
    )
    assert result["readyForConfiguredEnvironment"] is True
    assert result["checks"]["httpsOrigin"] is False


def test_ocr_is_separate_from_storage_and_partial_live_email_blocks_release():
    from lubriflow.config import Settings
    cfg = Settings(_env_file=None, azure_document_endpoint="https://example.invalid",
                   azure_document_key="test", smtp_host="smtp.example.invalid")
    cfg.environment = "production"
    cfg.messaging_live = True
    result = deployment_readiness(cfg)
    assert result["checks"]["ocrConfigured"]
    assert not result["checks"]["documentObjectStore"]
    assert not result["checks"]["messagingSandboxOrLive"]
    assert any("Live messaging" in error for error in result["blockers"])
