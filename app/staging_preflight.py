"""Fail-closed configuration checks for the staging/container runtime."""
from __future__ import annotations

import argparse
import os
import re
from urllib.parse import urlsplit


_PLACEHOLDER_HOSTS = {"example.com", "example.invalid", "localhost", "127.0.0.1", "::1"}
_WORKER_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{2,63}$")


def _database_errors(dsn: str) -> list[str]:
    errors: list[str] = []
    try:
        parsed = urlsplit(dsn)
        host = (parsed.hostname or "").lower()
        database = parsed.path.lstrip("/")
        if parsed.scheme not in {"postgresql", "postgres"}:
            raise ValueError
        if not host or not database or not parsed.username or parsed.password is None:
            raise ValueError
        if host in _PLACEHOLDER_HOSTS or host.endswith((".invalid", ".example")):
            errors.append("MIFOUNDERS_DATABASE_URL must not use a local or placeholder host.")
        allowed_query = {"sslmode", "application_name", "connect_timeout"}
        if parsed.query and any(
            part.split("=", 1)[0] not in allowed_query for part in parsed.query.split("&")
        ):
            errors.append("MIFOUNDERS_DATABASE_URL contains an unsupported query parameter.")
    except (TypeError, ValueError):
        errors.append(
            "MIFOUNDERS_DATABASE_URL must be a complete PostgreSQL DSN with host, database, username, and password."
        )
    return errors


def validate(*, worker: bool = False) -> dict:
    errors: list[str] = []
    dsn = os.getenv("MIFOUNDERS_DATABASE_URL", "").strip()
    errors.extend(_database_errors(dsn))

    secret = os.getenv("MIFOUNDERS_SECRET_KEY", "")
    if (
        len(secret) < 48
        or len(set(secret)) < 16
        or secret.lower().startswith(("replace-", "change-me", "local-only"))
        or any(ch.isspace() for ch in secret)
    ):
        errors.append(
            "MIFOUNDERS_SECRET_KEY must be a unique, high-entropy secret of at least 48 non-whitespace characters."
        )

    base = os.getenv("MIFOUNDERS_PUBLIC_BASE_URL", "").strip()
    try:
        parsed = urlsplit(base)
        host = (parsed.hostname or "").lower()
        if (
            parsed.scheme != "https"
            or not host
            or parsed.path not in ("", "/")
            or parsed.query
            or parsed.fragment
            or host in _PLACEHOLDER_HOSTS
            or host.endswith((".invalid", ".example"))
        ):
            raise ValueError
    except ValueError:
        errors.append(
            "MIFOUNDERS_PUBLIC_BASE_URL must be a real HTTPS origin (no path, query, fragment, or placeholder host)."
        )

    if os.getenv("MIFOUNDERS_COOKIE_SECURE", "").lower() != "true":
        errors.append("MIFOUNDERS_COOKIE_SECURE must be true outside local development.")
    environment = os.getenv("MIFOUNDERS_ENV", "").lower()
    if environment not in {"staging", "production"}:
        errors.append("MIFOUNDERS_ENV must be staging or production.")

    if environment == "staging" and os.getenv("MIFOUNDERS_BETA_INVITE_ONLY", "").lower() != "true":
        errors.append(
            "Staging must keep MIFOUNDERS_BETA_INVITE_ONLY=true until controlled-beta admission is explicitly approved."
        )
    if environment == "staging":
        if os.getenv("MIFOUNDERS_REQUIRE_VERIFIED_EMAIL", "").lower() != "true":
            errors.append("Staging must require verified email before account access.")
        if not os.getenv("MIFOUNDERS_SMTP_HOST", "").strip() or not os.getenv("MIFOUNDERS_SMTP_FROM", "").strip():
            errors.append("Staging requires configured transactional email host and sender.")
        try:
            smtp_port = int(os.getenv("MIFOUNDERS_SMTP_PORT", "587"))
            if not 1 <= smtp_port <= 65535:
                raise ValueError
        except ValueError:
            errors.append("MIFOUNDERS_SMTP_PORT must be a valid TCP port.")
        if bool(os.getenv("MIFOUNDERS_SMTP_USERNAME")) != bool(os.getenv("MIFOUNDERS_SMTP_PASSWORD")):
            errors.append("SMTP username and password must be configured together.")
        if os.getenv("MIFOUNDERS_SMTP_STARTTLS", "true").lower() != "true":
            errors.append("Staging SMTP must use STARTTLS.")

    whop_values = [
        os.getenv(k, "").strip()
        for k in ("WHOP_API_KEY", "WHOP_WEBHOOK_SECRET", "WHOP_ACCOUNT_ID")
    ]
    if any(whop_values) and not all(whop_values):
        errors.append("Whop requires WHOP_API_KEY, WHOP_WEBHOOK_SECRET, and WHOP_ACCOUNT_ID together.")
    if any(whop_values) and os.getenv("WHOP_ENVIRONMENT", "sandbox").lower() != "sandbox":
        errors.append("Staging preflight only permits WHOP_ENVIRONMENT=sandbox.")

    if worker:
        if os.getenv("MIFOUNDERS_WORKER_ENABLED", "").lower() != "true":
            errors.append("Worker service requires MIFOUNDERS_WORKER_ENABLED=true.")
        worker_id = os.getenv("MIFOUNDERS_WORKER_ID", "").strip()
        if not _WORKER_ID.fullmatch(worker_id):
            errors.append("MIFOUNDERS_WORKER_ID must be 3–64 safe identifier characters.")

    ai_enabled = os.getenv("MIFOUNDERS_AI_ENABLED", "false").lower() == "true"
    if ai_enabled:
        gateway = os.getenv("MIFOUNDERS_MODEL_BASE_URL", "").strip()
        key = os.getenv("MIFOUNDERS_MODEL_API_KEY", "").strip()
        try:
            parsed_gateway = urlsplit(gateway)
            gateway_ok = (
                parsed_gateway.scheme == "https"
                and bool(parsed_gateway.hostname)
                and not parsed_gateway.username
                and not parsed_gateway.password
                and not parsed_gateway.query
                and not parsed_gateway.fragment
            )
        except ValueError:
            gateway_ok = False
        if not gateway_ok:
            errors.append(
                "Enabled AI requires a fixed private HTTPS LiteLLM URL without embedded credentials, query, or fragment."
            )
        if not key or key.lower() in {"master-key", "sk-master", "litellm-master-key"}:
            errors.append("Enabled AI requires a scoped LiteLLM virtual key, never the master key.")
        if os.getenv("MIFOUNDERS_AI_PROVIDER_REVIEW_APPROVED", "").lower() != "true":
            errors.append("Enabled AI requires recorded provider/privacy review approval.")
        if os.getenv("MIFOUNDERS_AI_DATA_NOTICE_APPROVED", "").lower() != "true":
            errors.append("Enabled AI requires an approved user data-processing notice.")
        if os.getenv("MIFOUNDERS_AI_BUDGETS_CONFIGURED", "").lower() != "true":
            errors.append("Enabled AI requires verified workspace and platform budgets.")
        if environment == "staging" and os.getenv("MIFOUNDERS_AI_STAGING_APPROVED", "").lower() != "true":
            errors.append(
                "Staging AI dispatch requires explicit MIFOUNDERS_AI_STAGING_APPROVED=true after model, key, price and budget verification."
            )

    if errors:
        raise SystemExit("Staging preflight failed:\n- " + "\n- ".join(errors))
    return {"database": "postgresql", "https": True, "worker": worker}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker", action="store_true")
    args = parser.parse_args()
    validate(worker=args.worker)
    print("MiFounders staging configuration checks passed.")
