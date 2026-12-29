#!/usr/bin/env python3
"""Fail CI when FastAPI route decorators drift from the reviewed route inventory."""
from __future__ import annotations

import csv
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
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

    if errors:
        print("API route inventory validation failed:")
        for error in errors:
            print(f"- {error}")
        return 1

    print(f"API route inventory current: {len(source_routes)} routes; all routes have mapped test evidence.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
