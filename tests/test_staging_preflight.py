from __future__ import annotations
import pytest
from app import staging_preflight as preflight


@pytest.fixture
def valid_env(monkeypatch):
    values = {
        "MIFOUNDERS_DATABASE_URL": "postgresql://mifounders:long-db-password@db.internal:5432/mifounders",
        "MIFOUNDERS_SECRET_KEY": "aB3!dE6@gH9#jK2$mN5%pQ8&rT1*xW4-zC7+fL0=vS3?yU6k",
        "MIFOUNDERS_PUBLIC_BASE_URL": "https://staging.mifounders.example.net",
        "MIFOUNDERS_COOKIE_SECURE": "true",
        "MIFOUNDERS_ENV": "staging",
        "MIFOUNDERS_WORKER_ENABLED": "true",
        "MIFOUNDERS_WORKER_ID": "mifounders-worker-01",
        "WHOP_ENVIRONMENT": "sandbox",
        "MIFOUNDERS_AI_ENABLED": "false",
    }
    for key, value in values.items():
        monkeypatch.setenv(key, value)
    return values


def test_valid_staging_api_and_worker_preflight(valid_env):
    assert preflight.validate() == {"database": "postgresql", "https": True, "worker": False, "ai_enabled": False}
    assert preflight.validate(worker=True)["worker"] is True


@pytest.mark.parametrize("dsn", [
    "postgresql://mifounders@db.internal/mifounders",
    "postgresql://mifounders:pw@localhost/mifounders",
    "sqlite:///tmp/app.db",
    "postgresql://mifounders:pw@db.internal/",
])
def test_database_dsn_rejects_incomplete_or_local_hosts(valid_env, monkeypatch, dsn):
    monkeypatch.setenv("MIFOUNDERS_DATABASE_URL", dsn)
    with pytest.raises(SystemExit, match="Staging preflight failed"):
        preflight.validate()


@pytest.mark.parametrize("secret", [
    "replace-with-at-least-48-random-characters",
    "a" * 64,
    "short",
])
def test_secret_rejects_placeholders_low_entropy_and_short_values(valid_env, monkeypatch, secret):
    monkeypatch.setenv("MIFOUNDERS_SECRET_KEY", secret)
    with pytest.raises(SystemExit, match="MIFOUNDERS_SECRET_KEY"):
        preflight.validate()


def test_public_origin_rejects_placeholder_or_path(valid_env, monkeypatch):
    for origin in ("https://staging.example.invalid", "https://staging.example.net/app", "http://staging.example.net"):
        monkeypatch.setenv("MIFOUNDERS_PUBLIC_BASE_URL", origin)
        with pytest.raises(SystemExit, match="MIFOUNDERS_PUBLIC_BASE_URL"):
            preflight.validate()


def test_worker_id_must_be_safe_and_bounded(valid_env, monkeypatch):
    monkeypatch.setenv("MIFOUNDERS_WORKER_ID", "../../other-service")
    with pytest.raises(SystemExit, match="MIFOUNDERS_WORKER_ID"):
        preflight.validate(worker=True)


def test_enabled_ai_requires_all_review_and_metering_gates(valid_env, monkeypatch):
    monkeypatch.setenv("MIFOUNDERS_AI_ENABLED", "true")
    monkeypatch.setenv("MIFOUNDERS_MODEL_BASE_URL", "https://litellm.internal/v1")
    monkeypatch.setenv("MIFOUNDERS_MODEL_API_KEY", "scoped-virtual-key")
    with pytest.raises(SystemExit) as exc:
        preflight.validate()
    assert "provider/privacy review approval" in str(exc.value)
    assert "user data-processing notice" in str(exc.value)
    assert "workspace and platform budgets" in str(exc.value)


def test_enabled_ai_accepts_only_scoped_key_after_all_gates(valid_env, monkeypatch):
    monkeypatch.setenv("MIFOUNDERS_AI_ENABLED", "true")
    monkeypatch.setenv("MIFOUNDERS_MODEL_BASE_URL", "https://litellm.internal/v1")
    monkeypatch.setenv("MIFOUNDERS_MODEL_API_KEY", "scoped-virtual-key")
    for key in ("MIFOUNDERS_AI_PROVIDER_REVIEW_APPROVED", "MIFOUNDERS_AI_DATA_NOTICE_APPROVED", "MIFOUNDERS_AI_BUDGETS_CONFIGURED"):
        monkeypatch.setenv(key, "true")
    assert preflight.validate()["ai_enabled"] is True
    monkeypatch.setenv("MIFOUNDERS_MODEL_API_KEY", "litellm-master-key")
    with pytest.raises(SystemExit, match="scoped LiteLLM"):
        preflight.validate()


def test_whop_production_credentials_are_rejected_in_staging(valid_env, monkeypatch):
    monkeypatch.setenv("WHOP_API_KEY", "prod-key")
    monkeypatch.setenv("WHOP_WEBHOOK_SECRET", "prod-secret")
    monkeypatch.setenv("WHOP_ACCOUNT_ID", "biz_prod")
    monkeypatch.setenv("WHOP_ENVIRONMENT", "production")
    with pytest.raises(SystemExit, match="sandbox"):
        preflight.validate()
