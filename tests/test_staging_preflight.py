from __future__ import annotations

import pytest

from app import staging_preflight


def configure_staging(monkeypatch):
    monkeypatch.setenv("MIFOUNDERS_DATABASE_URL", "postgresql://app:secret@db.example.test:5432/mifounders")
    monkeypatch.setenv("MIFOUNDERS_SECRET_KEY", "s" * 64)
    monkeypatch.setenv("MIFOUNDERS_PUBLIC_BASE_URL", "https://staging.mifounders.example")
    monkeypatch.setenv("MIFOUNDERS_COOKIE_SECURE", "true")
    monkeypatch.setenv("MIFOUNDERS_ENV", "staging")
    monkeypatch.setenv("MIFOUNDERS_BETA_INVITE_ONLY", "true")
    monkeypatch.setenv("MIFOUNDERS_REQUIRE_VERIFIED_EMAIL","true")
    monkeypatch.setenv("MIFOUNDERS_SMTP_HOST","smtp.example.test")
    monkeypatch.setenv("MIFOUNDERS_SMTP_FROM","MiFounders <noreply@example.test>")
    monkeypatch.setenv("MIFOUNDERS_SMTP_STARTTLS","true")
    monkeypatch.setenv("MIFOUNDERS_WORKER_ENABLED", "true")
    monkeypatch.setenv("MIFOUNDERS_WORKER_ID", "staging-worker-1")
    monkeypatch.setenv("WHOP_ENVIRONMENT", "sandbox")


def test_staging_preflight_accepts_secure_postgres_worker_configuration(monkeypatch):
    configure_staging(monkeypatch)
    assert staging_preflight.validate(worker=True) == {
        "database": "postgresql", "https": True, "worker": True
    }


def test_staging_preflight_rejects_weak_or_insecure_configuration(monkeypatch):
    configure_staging(monkeypatch)
    monkeypatch.setenv("MIFOUNDERS_SECRET_KEY", "short")
    monkeypatch.setenv("MIFOUNDERS_PUBLIC_BASE_URL", "http://staging.example.test")
    monkeypatch.setenv("MIFOUNDERS_COOKIE_SECURE", "false")
    with pytest.raises(SystemExit, match="Staging preflight failed"):
        staging_preflight.validate(worker=True)


def test_staging_preflight_rejects_partial_whop_credentials(monkeypatch):
    configure_staging(monkeypatch)
    monkeypatch.setenv("WHOP_API_KEY", "sandbox-key")
    monkeypatch.delenv("WHOP_WEBHOOK_SECRET", raising=False)
    monkeypatch.delenv("WHOP_ACCOUNT_ID", raising=False)
    with pytest.raises(SystemExit, match="Whop requires"):
        staging_preflight.validate()


def test_staging_preflight_rejects_production_whop_environment(monkeypatch):
    configure_staging(monkeypatch)
    monkeypatch.setenv("WHOP_API_KEY", "sandbox-key")
    monkeypatch.setenv("WHOP_WEBHOOK_SECRET", "sandbox-webhook-secret")
    monkeypatch.setenv("WHOP_ACCOUNT_ID", "acct_sandbox")
    monkeypatch.setenv("WHOP_ENVIRONMENT", "production")
    with pytest.raises(SystemExit, match="sandbox"):
        staging_preflight.validate()


def test_staging_preflight_requires_invite_only_signup(monkeypatch):
    configure_staging(monkeypatch)
    monkeypatch.setenv("MIFOUNDERS_BETA_INVITE_ONLY","false")
    with pytest.raises(SystemExit,match="MIFOUNDERS_BETA_INVITE_ONLY"):
        staging_preflight.validate()


def test_staging_preflight_rejects_missing_transactional_email(monkeypatch):
    configure_staging(monkeypatch)
    monkeypatch.delenv("MIFOUNDERS_SMTP_HOST",raising=False)
    with pytest.raises(SystemExit,match="transactional email"):
        staging_preflight.validate()


def test_staging_preflight_requires_explicit_ai_dispatch_approval(monkeypatch):
    configure_staging(monkeypatch)
    monkeypatch.setenv("MIFOUNDERS_AI_ENABLED","true")
    monkeypatch.delenv("MIFOUNDERS_AI_STAGING_APPROVED",raising=False)
    with pytest.raises(SystemExit,match="MIFOUNDERS_AI_STAGING_APPROVED"):
        staging_preflight.validate()

def test_enabled_ai_accepts_private_gateway_and_scoped_key_after_all_staging_approvals(monkeypatch):
    configure_staging(monkeypatch)
    monkeypatch.setenv("MIFOUNDERS_AI_ENABLED", "true")
    monkeypatch.setenv("MIFOUNDERS_AI_STAGING_APPROVED", "true")
    monkeypatch.setenv("MIFOUNDERS_MODEL_BASE_URL", "https://litellm.internal/v1")
    monkeypatch.setenv("MIFOUNDERS_MODEL_API_KEY", "least-privilege-scoped-virtual-key")
    monkeypatch.setenv("MIFOUNDERS_AI_PROVIDER_REVIEW_APPROVED", "true")
    monkeypatch.setenv("MIFOUNDERS_AI_DATA_NOTICE_APPROVED", "true")
    monkeypatch.setenv("MIFOUNDERS_AI_BUDGETS_CONFIGURED", "true")

    assert staging_preflight.validate() == {
        "database": "postgresql", "https": True, "worker": False
    }
