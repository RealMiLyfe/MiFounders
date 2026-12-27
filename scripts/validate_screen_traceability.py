#!/usr/bin/env python3
"""Validate the 143-screen design-to-implementation traceability register."""
from __future__ import annotations

import csv
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEST_FILES = (
    "tests/test_app.py",
    "tests/test_planning_gateway.py",
    "tests/test_financial_services.py",
    "tests/test_agent_job_store.py",
    "tests/test_tool_executor.py",
    "tests/test_revenue_ledger.py",
    "tests/test_whop_billing.py",
    "tests/test_staging_preflight.py",
)
TEST_NAME_PATTERN = re.compile(r"^\s*def\s+(test_[A-Za-z0-9_]+)\s*\(", re.MULTILINE)
ALLOWED_EVIDENCE_FILES = {"scripts/controlled_account_flow_smoke.py"}
EXPECTED_DIVISIONS = {
    "FHQ": 9, "VST": 10, "BLD": 13, "FIN": 14,
    "MKT": 11, "SGR": 11, "OPS": 14, "PPL": 11,
    "AIW": 14, "AUT": 13, "GOV": 12, "ANA": 11,
}
REQUIRED_FIELDS = (
    "screen_id", "division_code", "screen_name", "design_source",
    "implementation_status", "notes",
)
IMPLEMENTED_FIELDS = (
    "route", "ui_component", "api_contract", "permission_scope",
    "acceptance_test_ids",
)
ACCEPTED_FIELDS = (
    *IMPLEMENTED_FIELDS, "responsive_variants", "states_and_error_paths",
    "accessibility_evidence", "security_privacy_evidence",
)


def main() -> int:
    register = ROOT / "docs" / "SCREEN_TRACEABILITY_REGISTER.csv"
    with register.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))

    errors = []
    ids = [row.get("screen_id", "").strip() for row in rows]
    if len(rows) != sum(EXPECTED_DIVISIONS.values()):
        errors.append(f"expected 143 screen rows, found {len(rows)}")
    if len(set(ids)) != len(ids) or any(not value for value in ids):
        errors.append("screen IDs must be non-empty and unique")

    counts = Counter(row.get("division_code", "").strip() for row in rows)
    if dict(counts) != EXPECTED_DIVISIONS:
        errors.append(f"division screen counts differ from the canonical register: {dict(counts)}")

    sequences = defaultdict(list)
    for row in rows:
        screen_id = row.get("screen_id", "").strip()
        division = row.get("division_code", "").strip()
        if not all(row.get(field, "").strip() for field in REQUIRED_FIELDS):
            errors.append(f"{screen_id or '<blank>'}: missing required identity/status/note field")
        if not screen_id.startswith(f"MF-{division}-"):
            errors.append(f"{screen_id}: ID prefix does not match division {division}")
            continue
        try:
            sequences[division].append(int(screen_id.rsplit("-", 1)[1]))
        except ValueError:
            errors.append(f"{screen_id}: invalid numeric sequence")

        status = row.get("implementation_status", "").strip()
        if status not in {"tested_with_gaps", "inventory_registered_traceability_pending", "accepted", "deferred"}:
            errors.append(f"{screen_id}: unknown implementation status {status!r}")
        if status == "tested_with_gaps":
            for field in IMPLEMENTED_FIELDS:
                if not row.get(field, "").strip():
                    errors.append(f"{screen_id}: tested_with_gaps requires {field}")
        if status == "accepted":
            for field in ACCEPTED_FIELDS:
                if not row.get(field, "").strip():
                    errors.append(f"{screen_id}: accepted requires {field}")

    for division, expected in EXPECTED_DIVISIONS.items():
        actual = sorted(sequences.get(division, []))
        if actual != list(range(1, expected + 1)):
            errors.append(f"{division}: screen IDs must run 001 through {expected:03d}, found {actual}")

    available_tests = set()
    for relative_path in TEST_FILES:
        test_source = (ROOT / relative_path).read_text(encoding="utf-8")
        available_tests.update(TEST_NAME_PATTERN.findall(test_source))

    api_register = ROOT / "docs" / "API_ROUTE_INVENTORY.csv"
    with api_register.open("r", encoding="utf-8-sig", newline="") as handle:
        api_rows = list(csv.DictReader(handle))
    api_routes = {
        f"{row.get('method', '').strip().upper()} {row.get('path', '').strip()}"
        for row in api_rows
    }
    ui_sources = [
        (ROOT / "app" / "static" / "app.js").read_text(encoding="utf-8"),
        (ROOT / "app" / "static" / "index.html").read_text(encoding="utf-8"),
        (ROOT / "app" / "static" / "styles.css").read_text(encoding="utf-8"),
    ]
    missing_api_routes = []
    missing_ui_components = []
    for row in rows:
        if row.get("implementation_status") not in {"tested_with_gaps", "accepted"}:
            continue
        screen_id = row.get("screen_id", "")
        for route in row.get("route", "").split(";"):
            route = route.strip()
            if route and route not in api_routes:
                missing_api_routes.append((screen_id, route))
        for component in row.get("ui_component", "").split(";"):
            component = component.strip()
            if component and not any(
                re.search(rf"\\b{re.escape(component)}\\b", source)
                for source in ui_sources
            ):
                missing_ui_components.append((screen_id, component))

    unknown_evidence = []
    for row in rows:
        screen_id = row.get("screen_id", "")
        for reference in row.get("acceptance_test_ids", "").split(";"):
            reference = reference.strip()
            if not reference:
                continue
            if reference.startswith("test_") and reference not in available_tests:
                unknown_evidence.append((screen_id, reference))
            elif not reference.startswith("test_") and reference not in ALLOWED_EVIDENCE_FILES:
                unknown_evidence.append((screen_id, reference))
    if unknown_evidence:
        errors.append(f"screen acceptance references do not resolve: {unknown_evidence}")
    if missing_api_routes:
        errors.append(f"screen route references do not resolve to API inventory entries: {missing_api_routes}")
    if missing_ui_components:
        errors.append(f"screen UI component references do not resolve to frontend code: {missing_ui_components}")

    if errors:
        print("Screen traceability validation failed:")
        for error in errors:
            print(f"- {error}")
        return 1

    status_counts = Counter(row["implementation_status"] for row in rows)
    print(f"Screen traceability current: {len(rows)} stable IDs across 12 divisions; {dict(status_counts)}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
