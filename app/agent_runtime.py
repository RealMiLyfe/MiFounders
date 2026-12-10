"""Permission-checked AI workforce job lifecycle.

This module deliberately does not execute arbitrary tools or call model providers.
It validates agent capability grants and models the approval/worker lifecycle so a
future adapter can be attached behind an explicit allowlist.
"""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timedelta, timezone
from typing import Any
import hashlib
import json
import uuid


class RuntimePolicyError(ValueError):
    """Raised when a requested job violates runtime policy."""


TERMINAL_STATES = {"succeeded", "failed", "cancelled"}
ACTIVE_STATES = {"queued", "running", "awaiting_approval"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _digest(payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _index(items: list[dict[str, Any]], key: str) -> dict[str, dict[str, Any]]:
    return {item[key]: item for item in items if isinstance(item, dict) and key in item}


def prepare_job(
    *,
    agent_id: str,
    capability_id: str,
    action: str,
    data_scope: str,
    payload: dict[str, Any],
    requested_by: str,
    agent_specs: list[dict[str, Any]],
    capability_catalog: list[dict[str, Any]],
    grants: dict[str, list[str]],
) -> dict[str, Any]:
    """Validate a request and return a durable-job-shaped record, not an execution."""
    if not isinstance(payload, dict) or len(json.dumps(payload, default=str)) > 32_000:
        raise RuntimePolicyError("Job payload must be an object no larger than 32 KB.")
    if not requested_by or len(requested_by) > 128:
        raise RuntimePolicyError("A valid requesting user is required.")
    agents = _index(agent_specs, "id")
    capabilities = _index(capability_catalog, "id")
    agent = agents.get(agent_id)
    capability = capabilities.get(capability_id)
    if not agent or not capability:
        raise RuntimePolicyError("Unknown agent or capability.")
    if capability_id not in grants.get(agent_id, []):
        raise RuntimePolicyError("Capability has not been granted to this agent.")
    if action not in capability.get("allowed_actions", []):
        raise RuntimePolicyError("Action is outside the capability allowlist.")
    if data_scope not in capability.get("allowed_data_scopes", []):
        raise RuntimePolicyError("Data scope is outside the capability allowlist.")

    approval_required = action in capability.get("human_review_required_actions", [])
    stamp = _now()
    job_payload = deepcopy(payload)
    return {
        "id": str(uuid.uuid4()),
        "agent_id": agent_id,
        "agent_version": agent.get("version", "unknown"),
        "capability_id": capability_id,
        "action": action,
        "data_scope": data_scope,
        "requested_by": requested_by,
        "payload": job_payload,
        "payload_sha256": _digest(job_payload),
        "state": "awaiting_approval" if approval_required else "queued",
        "approval": None,
        "lease": None,
        "attempt": 0,
        "result": None,
        "error_code": None,
        "created_at": stamp,
        "updated_at": stamp,
    }


def approve_job(job: dict[str, Any], *, reviewer_id: str, decision: str, notes: str = "") -> dict[str, Any]:
    """Only a human reviewer distinct from the requester may approve a gated job."""
    if job.get("state") != "awaiting_approval":
        raise RuntimePolicyError("Only jobs awaiting approval can be reviewed.")
    if not reviewer_id or reviewer_id == job.get("requested_by"):
        raise RuntimePolicyError("A separate authorized human reviewer is required.")
    if decision not in {"approve", "reject"}:
        raise RuntimePolicyError("Decision must be approve or reject.")
    updated = deepcopy(job)
    updated["approval"] = {
        "reviewer_id": reviewer_id,
        "decision": decision,
        "notes": notes[:2000],
        "reviewed_at": _now(),
        "payload_sha256": job["payload_sha256"],
    }
    updated["state"] = "queued" if decision == "approve" else "cancelled"
    updated["updated_at"] = _now()
    return updated


def claim_job(job: dict[str, Any], *, worker_id: str, lease_seconds: int = 60) -> dict[str, Any]:
    """Claim queued work with a bounded lease; this does not run the job."""
    if job.get("state") != "queued":
        raise RuntimePolicyError("Only queued jobs can be claimed.")
    if not worker_id or len(worker_id) > 128 or not 5 <= lease_seconds <= 900:
        raise RuntimePolicyError("Invalid worker identity or lease duration.")
    updated = deepcopy(job)
    stamp = datetime.now(timezone.utc)
    updated["attempt"] = int(job.get("attempt", 0)) + 1
    updated["lease"] = {
        "worker_id": worker_id,
        "claimed_at": stamp.isoformat(),
        "expires_at": (stamp + timedelta(seconds=lease_seconds)).isoformat(),
    }
    updated["state"] = "running"
    updated["updated_at"] = stamp.isoformat()
    return updated


def complete_job(job: dict[str, Any], *, worker_id: str, result: dict[str, Any]) -> dict[str, Any]:
    if job.get("state") != "running" or not job.get("lease") or job["lease"].get("worker_id") != worker_id:
        raise RuntimePolicyError("Only the worker holding the active lease can complete this job.")
    if not isinstance(result, dict) or len(json.dumps(result, default=str)) > 32_000:
        raise RuntimePolicyError("Result must be an object no larger than 32 KB.")
    updated = deepcopy(job)
    updated["state"] = "succeeded"
    updated["result"] = deepcopy(result)
    updated["lease"] = None
    updated["updated_at"] = _now()
    return updated


def fail_job(job: dict[str, Any], *, worker_id: str, error_code: str) -> dict[str, Any]:
    if job.get("state") != "running" or not job.get("lease") or job["lease"].get("worker_id") != worker_id:
        raise RuntimePolicyError("Only the worker holding the active lease can fail this job.")
    updated = deepcopy(job)
    updated["state"] = "failed"
    updated["error_code"] = (error_code or "worker_error")[:80]
    updated["lease"] = None
    updated["updated_at"] = _now()
    return updated
