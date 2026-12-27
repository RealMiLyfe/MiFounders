#!/usr/bin/env python3
"""Fail CI when FastAPI route decorators drift from the reviewed route inventory."""
from __future__ import annotations

import csv
import re
import sys
from collections import Counter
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
ROUTE_PATTERN = re.compile(
    r"""@app\.(get|post|put|patch|delete)\(\s*["']([^"']+)["']""",
    re.IGNORECASE,
)


def main() -> int:
    source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
    source_routes = [
        (method.upper(), path)
        for method, path in ROUTE_PATTERN.findall(source)
    ]
    inventory_path = ROOT / "docs" / "API_ROUTE_INVENTORY.csv"
    with inventory_path.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))

    inventory_routes = [
        (row.get("method", "").strip().upper(), row.get("path", "").strip())
        for row in rows
    ]
    route_ids = [row.get("route_id", "").strip() for row in rows]
    duplicate_source = [
        route for route, count in Counter(source_routes).items() if count > 1
    ]
    duplicate_inventory = [
        route for route, count in Counter(inventory_routes).items() if count > 1
    ]
    missing = sorted(set(source_routes) - set(inventory_routes))
    stale = sorted(set(inventory_routes) - set(source_routes))
    duplicate_ids = [
        route_id for route_id, count in Counter(route_ids).items()
        if not route_id or count > 1
    ]
    expected_ids = [f"API-{index:03d}" for index in range(1, len(rows) + 1)]
    missing_test_evidence = [
        row.get("route_id", "") for row in rows
        if not row.get("test_evidence", "").strip()
    ]
    missing_alternative_boundary = [
        row.get("route_id", "") for row in rows
        if row.get("direct_member_workspace_check", "").strip().lower() == "no"
        and not row.get("authorization_evidence", "").strip()
    ]
    available_tests = set()
    for relative_path in TEST_FILES:
        test_source = (ROOT / relative_path).read_text(encoding="utf-8")
        available_tests.update(TEST_NAME_PATTERN.findall(test_source))
    unknown_test_evidence = []
    for row in rows:
        for reference in row.get("test_evidence", "").split(";"):
            reference = reference.strip()
            if not reference:
                continue
            if reference.startswith("test_") and reference not in available_tests:
                unknown_test_evidence.append((row.get("route_id", ""), reference))
            elif not reference.startswith("test_") and reference not in ALLOWED_EVIDENCE_FILES:
                unknown_test_evidence.append((row.get("route_id", ""), reference))

    errors = []
    if duplicate_source:
        errors.append(f"duplicate FastAPI route decorators: {duplicate_source}")
    if duplicate_inventory:
        errors.append(f"duplicate route inventory entries: {duplicate_inventory}")
    if missing:
        errors.append(f"routes missing from inventory: {missing}")
    if stale:
        errors.append(f"inventory entries absent from app/main.py: {stale}")
    if duplicate_ids:
        errors.append(f"empty or duplicate route IDs: {duplicate_ids}")
    if route_ids != expected_ids:
        errors.append("route IDs must be unique, contiguous, and ordered API-001 onward")
    if missing_test_evidence:
        errors.append(f"routes missing mapped test evidence: {missing_test_evidence}")
    if missing_alternative_boundary:
        errors.append(f"routes without direct workspace membership need explicit alternative authorization evidence: {missing_alternative_boundary}")
    if unknown_test_evidence:
        errors.append(f"test evidence references do not resolve to a test function or allowed smoke script: {unknown_test_evidence}")

    if errors:
        print("API route inventory validation failed:")
        for error in errors:
            print(f"- {error}")
        return 1

    print(f"API route inventory current: {len(source_routes)} routes; test evidence and alternate authorization boundaries resolve.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
