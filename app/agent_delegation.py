"""Permission-checked, bounded agent-to-agent delegation.

Delegation creates ordinary durable child jobs. It never bypasses target-agent
capabilities, independent approval requirements, workspace boundaries or leases.
"""
from __future__ import annotations
import json
from pathlib import Path
from app.db import connect, one, many
from app.agent_runtime import prepare_job, RuntimePolicyError
from app.agent_job_store import JobStoreError, _json, _now, _event

ROOT = Path(__file__).resolve().parent
AGENTS = json.loads((ROOT / "agents" / "founding_agents.json").read_text(encoding="utf-8"))
CAPABILITIES = json.loads((ROOT / "agents" / "capability_catalog.json").read_text(encoding="utf-8"))
POLICY = json.loads((ROOT / "agents" / "delegation_policy.json").read_text(encoding="utf-8"))
AGENT_BY_ID = {item["id"]: item for item in AGENTS}
CAPABILITY_BY_ID = {item["id"]: item for item in CAPABILITIES}
DELEGATION_BY_ID = {item["agent_id"]: item for item in POLICY["agents"]}

class DelegationError(ValueError):
    pass

def delegate_job(workspace_id: str, parent_job_id: str, *, worker_id: str,
                 target_agent_id: str, capability_id: str, action: str,
                 data_scope: str, payload: dict, required: bool = True,
                 idempotency_key: str | None = None) -> dict:
    """Create one child job under a live parent lease, with bounded policy checks."""
    if not isinstance(payload, dict) or len(_json(payload)) > 12000:
        raise DelegationError("Delegated payload must be an object no larger than 12 KB.")
    if not isinstance(required, bool):
        raise DelegationError("required must be boolean.")
    stamp = _now()
    with connect() as db:
        parent = one(db, "SELECT * FROM agent_jobs WHERE workspace_id=? AND id=?",
                     (workspace_id, parent_job_id))
        if not parent:
            raise DelegationError("Parent job not found in this workspace.")
        if parent["status"] != "running" or parent["lease_worker_id"] != worker_id or not parent["lease_expires_at"] or parent["lease_expires_at"] <= stamp:
            raise DelegationError("Delegation requires the active parent worker lease.")
        depth = int(parent.get("delegation_depth", 0))
        if depth >= int(POLICY["max_depth"]):
            raise DelegationError("Maximum delegation depth reached.")
        source = one(db, "SELECT spec_id,spec_version,status FROM agents WHERE id=? AND workspace_id=?",
                     (parent["agent_id"], workspace_id))
        if not source or source["status"] != "active" or source["spec_version"] != parent["agent_version"]:
            raise DelegationError("Parent agent is inactive or its specification changed.")
        source_policy = DELEGATION_BY_ID.get(source["spec_id"])
        if not source_policy or source_policy.get("delegation_capability") != "agent.delegate":
            raise DelegationError("Parent agent lacks the agent.delegate capability.")
        source_spec = AGENT_BY_ID.get(source["spec_id"])
        if not source_spec or "agent.delegate" not in source_spec.get("capability_grants", []):
            raise DelegationError("Parent agent has not been granted agent.delegate in its versioned specification.")
        if idempotency_key is not None:
            if not isinstance(idempotency_key, str) or not idempotency_key.strip() or len(idempotency_key) > 200:
                raise DelegationError("Delegation idempotency key is invalid.")
            existing = one(db, "SELECT * FROM agent_jobs WHERE workspace_id=? AND idempotency_key=?",
                           (workspace_id, idempotency_key))
            if existing:
                relation = one(db, "SELECT parent_job_id,required FROM agent_job_children WHERE workspace_id=? AND child_job_id=?",
                               (workspace_id, existing["id"]))
                if not relation or relation["parent_job_id"] != parent_job_id or existing["agent_id"] != target_agent_id:
                    raise DelegationError("Delegation idempotency key was already used for different work.")
                return {"job_id": existing["id"], "parent_job_id": parent_job_id,
                        "status": existing["status"], "approval_required": existing["approval_required"] == 1,
                        "required": relation["required"] == 1,
                        "delegation_depth": int(existing.get("delegation_depth", depth))}
        if target_agent_id == parent["agent_id"]:
            raise DelegationError("An agent cannot delegate a child job to itself.")
        target = one(db, "SELECT id,spec_id,spec_version,status FROM agents WHERE id=? AND workspace_id=?",
                     (target_agent_id, workspace_id))
        if not target or target["status"] != "active":
            raise DelegationError("Target agent is not active in this workspace.")
        if target["spec_id"] not in source_policy.get("allowed_targets", []):
            raise DelegationError("Target agent is outside the source agent's delegation allowlist.")
        target_spec = AGENT_BY_ID.get(target["spec_id"])
        capability = CAPABILITY_BY_ID.get(capability_id)
        if not target_spec or target["spec_version"] != target_spec["version"]:
            raise DelegationError("Target agent specification is unavailable or has changed.")
        if not capability or capability_id not in target_spec.get("capability_grants", []):
            raise DelegationError("Target agent has not been granted the requested capability.")
        if action not in capability.get("allowed_actions", []) or data_scope not in capability.get("allowed_data_scopes", []):
            raise DelegationError("Delegated action or data scope is outside the capability catalog.")
        current_children = one(db, "SELECT COUNT(*) AS n FROM agent_job_children WHERE workspace_id=? AND parent_job_id=?",
                               (workspace_id, parent_job_id))
        if int(current_children["n"]) >= int(POLICY["max_children_per_parent"]):
            raise DelegationError("Maximum child-job count reached for this parent.")
        try:
            prepared = prepare_job(agent_id=target["spec_id"], capability_id=capability_id,
                action=action, data_scope=data_scope, payload=payload,
                requested_by=parent["requested_by"], agent_specs=AGENTS,
                capability_catalog=CAPABILITIES,
                grants={target_spec["id"]: target_spec.get("capability_grants", [])})
        except RuntimePolicyError as exc:
            raise DelegationError(str(exc)) from exc
        prepared["agent_id"] = target_agent_id
        prepared["agent_version"] = target["spec_version"]
        prepared["payload"]["delegation"] = {"parent_job_id": parent_job_id, "depth": depth + 1}
        # Recompute the payload digest after attaching immutable lineage metadata.
        import hashlib
        prepared["payload_sha256"] = hashlib.sha256(_json(prepared["payload"]).encode("utf-8")).hexdigest()
        child_id = prepared["id"]
        db.execute(
            """INSERT INTO agent_jobs(id,workspace_id,agent_id,agent_version,capability_id,action,data_scope,
               requested_by,payload_json,payload_sha256,status,approval_required,attempt,idempotency_key,
               created_at,updated_at,available_at,delegation_depth)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (child_id, workspace_id, target_agent_id, target["spec_version"], capability_id, action,
             data_scope, parent["requested_by"], _json(prepared["payload"]), prepared["payload_sha256"],
             prepared["state"], 1 if prepared["state"] == "awaiting_approval" else 0, 0, idempotency_key,
             stamp, stamp, stamp, depth + 1))
        db.execute(
            """INSERT INTO agent_job_children(workspace_id,parent_job_id,child_job_id,required,delegated_by,created_at)
               VALUES(?,?,?,?,?,?)""",
            (workspace_id, parent_job_id, child_id, 1 if required else 0, source["spec_id"], stamp))
        details = {"child_job_id": child_id, "target_agent_id": target_agent_id,
                   "target_spec_id": target["spec_id"], "capability_id": capability_id,
                   "required": required, "depth": depth + 1, "payload_sha256": prepared["payload_sha256"]}
        _event(db, workspace_id, parent_job_id, worker_id, "agent.delegation_created", details)
        _event(db, workspace_id, child_id, worker_id, "job.delegated", {
            "parent_job_id": parent_job_id, "delegated_by_agent": source["spec_id"],
            "required": required, "depth": depth + 1, "payload_sha256": prepared["payload_sha256"]})
        return {"job_id": child_id, "parent_job_id": parent_job_id, "status": prepared["state"],
                "approval_required": prepared["state"] == "awaiting_approval",
                "required": required, "delegation_depth": depth + 1}

def list_child_jobs(workspace_id: str, parent_job_id: str) -> list[dict]:
    with connect() as db:
        parent = one(db, "SELECT id FROM agent_jobs WHERE workspace_id=? AND id=?", (workspace_id, parent_job_id))
        if not parent:
            raise DelegationError("Parent job not found in this workspace.")
        rows = many(db, """SELECT j.id,j.agent_id,j.agent_version,j.capability_id,j.action,j.status,
                           c.required,c.created_at FROM agent_job_children c
                           JOIN agent_jobs j ON j.id=c.child_job_id AND j.workspace_id=c.workspace_id
                           WHERE c.workspace_id=? AND c.parent_job_id=?
                           ORDER BY c.created_at,j.id""", (workspace_id, parent_job_id))
        return rows
