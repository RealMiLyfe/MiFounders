#!/usr/bin/env python3
"""Check Whop sandbox configuration without making network calls or printing secrets."""
from __future__ import annotations

import os
import sys
from urllib.parse import urlsplit

REQUIRED = (
    "WHOP_API_KEY",
    "WHOP_WEBHOOK_SECRET",
    "WHOP_ACCOUNT_ID",
    "WHOP_VARIANT_FOUNDER_MONTHLY",
    "WHOP_VARIANT_PROFESSIONAL_MONTHLY",
    "WHOP_VARIANT_BUSINESS_MONTHLY",
    "WHOP_VARIANT_AI_CREDITS_SMALL",
    "WHOP_VARIANT_AI_CREDITS_MEDIUM",
    "WHOP_VARIANT_AI_CREDITS_LARGE",
    "WHOP_VARIANT_SERVICE",
)
CREDIT_UNIT_VARS = (
    "WHOP_CREDITS_SMALL_UNITS",
    "WHOP_CREDITS_MEDIUM_UNITS",
    "WHOP_CREDITS_LARGE_UNITS",
)


def main() -> int:
    environment = os.getenv("WHOP_ENVIRONMENT", "sandbox").strip().lower()
    if environment != "sandbox":
        print("FAIL: WHOP_ENVIRONMENT must be sandbox; this preflight never authorizes production.")
        return 1

    missing = [name for name in REQUIRED if not os.getenv(name, "").strip()]
    invalid_units = []
    for name in CREDIT_UNIT_VARS:
        value = os.getenv(name, "").strip()
        try:
            if int(value) <= 0:
                invalid_units.append(name)
        except (TypeError, ValueError):
            invalid_units.append(name)

    public_url = os.getenv("MIFOUNDERS_PUBLIC_BASE_URL", "").strip()
    parsed = urlsplit(public_url)
    hostname = (parsed.hostname or "").lower()
    valid_public_url = bool(
        parsed.scheme == "https"
        and hostname
        and parsed.username is None
        and parsed.password is None
        and hostname != "localhost"
        and not hostname.endswith((".invalid", ".example", ".test", ".localhost"))
    )
    invalid_ids = []
    account_id = os.getenv("WHOP_ACCOUNT_ID", "").strip()
    if account_id and not account_id.startswith("biz_"):
        invalid_ids.append("WHOP_ACCOUNT_ID")
    for name in REQUIRED:
        if name.startswith("WHOP_VARIANT_"):
            value = os.getenv(name, "").strip()
            if value and not value.startswith("plan_"):
                invalid_ids.append(name)

    if missing or invalid_units or invalid_ids or not valid_public_url:
        print("Whop sandbox preflight: NOT READY")
        if missing:
            print("Missing required variables: " + ", ".join(missing))
        if invalid_units:
            print("Credit unit values must be positive integers: " + ", ".join(invalid_units))
        if invalid_ids:
            print("Account/variant identifiers have invalid prefixes: " + ", ".join(invalid_ids))
        if not valid_public_url:
            print("MIFOUNDERS_PUBLIC_BASE_URL must be a real HTTPS staging URL (not a placeholder).")
        print("No values or secrets were printed. No network request was made.")
        return 1

    api_version = os.getenv("WHOP_API_VERSION_DATE", "2026-12-23").strip()
    print("Whop sandbox preflight: READY")
    print(f"Environment: {environment}")
    print(f"API version date: {api_version}")
    print("Required credentials, variant IDs, credit units and HTTPS public URL are present.")
    print("No values or secrets were printed. No network request was made.")
    print("READY is configuration-only; it does not prove checkout, webhook or ledger acceptance.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
