from __future__ import annotations

import pytest

from app import staging_preflight


def configure_staging(monkeypatch):
    monkeypatch.setenv("MIFOUNDERS_DATABASE_URL", "postgresql://app:secret@db.example.test:5432/mifounders")
    monkeypatch.setenv("MIFOUNDERS_SECRET_KEY", "aB3!dE6@gH9#jK2$mN5%pQ8&rT1*xW4-zC7+fL0=vS3?yU6k")
    monkeypatch.setenv("MIFOUNDERS_PUBLIC_BASE_URL", "https://staging.mifounders.test")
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



@pytest.mark.parametrize(
    "dsn",
    [
        "postgresql://app@db.internal/mifounders",
        "postgresql://app:secret@localhost/mifounders",
        "sqlite:///tmp/mifounders.db",
        "postgresql://app:secret@db.example/mifounders",
    ],
)
def test_preflight_rejects_incomplete_local_and_placeholder_database_dsn(monkeypatch, dsn):
    configure_staging(monkeypatch)
    monkeypatch.setenv("MIFOUNDERS_DATABASE_URL", dsn)
    with pytest.raises(SystemExit, match="Staging preflight failed"):
        staging_preflight.validate()


@pytest.mark.parametrize(
    "secret",
    ["replace-with-at-least-48-random-characters", "a" * 64, "short", " " * 64],
)
def test_preflight_rejects_placeholder_low_entropy_and_whitespace_secrets(monkeypatch, secret):
    configure_staging(monkeypatch)
    monkeypatch.setenv("MIFOUNDERS_SECRET_KEY", secret)
    with pytest.raises(SystemExit, match="MIFOUNDERS_SECRET_KEY"):
        staging_preflight.validate()


@pytest.mark.parametrize(
    "origin",
    ["https://staging.example.invalid", "https://staging.mifounders.example", "https://staging.mifounders.test/app", "http://staging.mifounders.test"],
)
def test_preflight_rejects_placeholder_or_non_origin_public_url(monkeypatch, origin):
    configure_staging(monkeypatch)
    monkeypatch.setenv("MIFOUNDERS_PUBLIC_BASE_URL", origin)
    with pytest.raises(SystemExit, match="MIFOUNDERS_PUBLIC_BASE_URL"):
        staging_preflight.validate()


def test_preflight_rejects_unsafe_worker_identifier(monkeypatch):
    configure_staging(monkeypatch)
    monkeypatch.setenv("MIFOUNDERS_WORKER_ID", "../../other-service")
    with pytest.raises(SystemExit, match="MIFOUNDERS_WORKER_ID"):
        staging_preflight.validate(worker=True)


def test_enabled_ai_requires_private_gateway_scoped_key_and_all_approvals(monkeypatch):
    configure_staging(monkeypatch)
    monkeypatch.setenv("MIFOUNDERS_AI_ENABLED", "true")
    monkeypatch.setenv("MIFOUNDERS_AI_STAGING_APPROVED", "true")
    monkeypatch.setenv("MIFOUNDERS_MODEL_BASE_URL", "https://litellm.internal/v1")
    monkeypatch.setenv("MIFOUNDERS_MODEL_API_KEY", "scoped-virtual-key")
    with pytest.raises(SystemExit) as exc:
        staging_preflight.validate()
    assert "provider/privacy review approval" in str(exc.value)
    assert "user data-processing notice" in str(exc.value)
    assert "workspace and platform budgets" in str(exc.value)

    for key in (
        "MIFOUNDERS_AI_PROVIDER_REVIEW_APPROVED",
        "MIFOUNDERS_AI_DATA_NOTICE_APPROVED",
        "MIFOUNDERS_AI_BUDGETS_CONFIGURED",
    ):
        monkeypatch.setenv(key, "true")
    monkeypatch.setenv("MIFOUNDERS_MODEL_API_KEY", "litellm-master-key")
    with pytest.raises(SystemExit, match="scoped LiteLLM"):
        staging_preflight.validate()
