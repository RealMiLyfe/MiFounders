"""Event and schedule trigger orchestration for approval-gated automation plans.

This module only creates immutable run records. It never executes configured actions.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import json
import uuid

from app.db import connect, one, many

AUTOMATION_TRIGGER_EVENT_TYPES = {
    "task.created", "business.created", "opportunity.created",
    "opportunity.stage_changed", "project.created",
    "marketing.campaign_submitted", "sop.published", "people.team_created",
}
EVENT_INPUT_FIELDS = {
    "task.created": ("task_id",),
    "business.created": ("business_id",),
    "opportunity.created": ("opportunity_id", "stage"),
    "opportunity.stage_changed": ("opportunity_id", "from_stage", "to_stage"),
    "project.created": ("project_id",),
    "marketing.campaign_submitted": ("campaign_id",),
    "sop.published": ("sop_id", "version"),
    "people.team_created": ("team_id",),
}


def _now():
    return datetime.now(timezone.utc).isoformat()


def _uid():
    return str(uuid.uuid4())


def _matches(conditions, inputs):
    for condition in conditions:
        key = condition["field"][6:]
        actual, expected, op = inputs.get(key), condition["value"], condition["operator"]
        if op == "equals":
            matched = actual == expected
        elif op == "not_equals":
            matched = actual != expected
        elif op == "contains":
            matched = isinstance(actual, str) and expected in actual
        elif op == "in":
            matched = isinstance(expected, list) and actual in expected
        else:
            matched = False
        if not matched:
            return False
    return True


def enqueue_audit_event(conn, event_id, workspace_id, event_type, created_at):
    """Snapshot every matching published event subscription into the durable outbox."""
    if not workspace_id or event_type not in AUTOMATION_TRIGGER_EVENT_TYPES:
        return 0
    subscribers = many(conn, """SELECT w.id,w.name,v.id AS version_id,v.trigger_config_json
        FROM automation_workflows w
        JOIN automation_workflow_versions v ON v.workflow_id=w.id AND v.version=w.current_version
        WHERE w.workspace_id=? AND w.status='published' AND v.state='published'
          AND v.trigger_type='event' ORDER BY w.id,v.id""", (workspace_id,))
    enqueued = 0
    for subscriber in subscribers:
        config = json.loads(subscriber["trigger_config_json"])
        if config.get("event_type") != event_type:
            continue
        conn.execute("""INSERT INTO automation_event_outbox
            (id,audit_event_id,workflow_version_id,workflow_name,workspace_id,event_type,status,attempts,available_at,created_at)
            VALUES(?,?,?,?,?,?,'pending',0,?,?)""",
            (_uid(), event_id, subscriber["version_id"], subscriber["name"], workspace_id,
             event_type, created_at, created_at))
        enqueued += 1
    return enqueued


def _insert_run(conn, workflow, version, inputs, requested_by, idempotency_key):
    conditions = json.loads(version["conditions_json"])
    actions = json.loads(version["actions_json"])
    config = json.loads(version["trigger_config_json"])
    matched = _matches(conditions, inputs)
    snapshot = {
        "workflow_id": workflow["id"],
        "workflow_name": workflow["name"],
        "version": version["version"],
        "workflow_content_sha256": version["content_sha256"],
        "trigger_type": version["trigger_type"],
        "trigger_config": config,
        "conditions": conditions,
        "actions": actions,
        "approval_policy": version["approval_policy"],
    }
    payload = {"snapshot": snapshot, "inputs": inputs, "condition_matched": matched}
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()
    existing = one(conn, "SELECT id,status,payload_sha256 FROM automation_workflow_runs WHERE workspace_id=? AND idempotency_key=?",
                   (workflow["workspace_id"], idempotency_key))
    if existing:
        if existing["payload_sha256"] != digest:
            raise ValueError("Automation idempotency key collision with a different payload.")
        return existing["id"], False
    run_id = _uid()
    stamp = _now()
    status = "awaiting_approval" if matched else "skipped_condition"
    conn.execute("""INSERT INTO automation_workflow_runs
        (id,workspace_id,workflow_id,workflow_version_id,requested_by,status,inputs_json,snapshot_json,payload_sha256,idempotency_key,created_at,updated_at)
        VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
        (run_id, workflow["workspace_id"], workflow["id"], version["id"], requested_by, status,
         json.dumps(inputs, sort_keys=True, separators=(",", ":"), ensure_ascii=False),
         json.dumps(snapshot, sort_keys=True, separators=(",", ":"), ensure_ascii=False),
         digest, idempotency_key, stamp, stamp))
    details = json.dumps({"run_id": run_id, "workflow_id": workflow["id"], "version": version["version"],
                          "status": status, "payload_sha256": digest, "execution_enabled": False},
                         sort_keys=True, separators=(",", ":"))
    conn.execute("INSERT INTO audit_events VALUES(?,?,?,?,?,?,?)",
                 (_uid(), workflow["organization_id"], workflow["workspace_id"], requested_by,
                  "automation.workflow_run_created", details, stamp))
    return run_id, True


def process_automation_events(*, worker_id, limit=25, lease_seconds=60):
    """Claim and process outbox rows; expired claims are recoverable after worker crashes."""
    if not worker_id or not 5 <= lease_seconds <= 900 or not 1 <= limit <= 100:
        raise ValueError("Invalid automation event worker settings.")
    stamp = _now()
    lease = (datetime.now(timezone.utc) + timedelta(seconds=lease_seconds)).isoformat()
    claimed = []
    with connect() as conn:
        candidates = many(conn, """SELECT id FROM automation_event_outbox
            WHERE (status='pending' AND available_at<=?)
               OR (status='processing' AND lease_expires_at<=?)
            ORDER BY created_at,id LIMIT ?""", (stamp, stamp, limit))
        for candidate in candidates:
            row = one(conn, """UPDATE automation_event_outbox
                SET status='processing',claimed_by=?,lease_expires_at=?,attempts=attempts+1
                WHERE id=? AND ((status='pending' AND available_at<=?)
                    OR (status='processing' AND lease_expires_at<=?))
                RETURNING id,attempts""", (worker_id, lease, candidate["id"], stamp, stamp))
            if row:
                claimed.append((row["id"], row["attempts"]))
    processed = created = skipped = retried = dead_lettered = 0
    for outbox_id, attempts in claimed:
        try:
            event_created = event_skipped = 0
            with connect() as conn:
                outbox = one(conn, """SELECT o.*,e.actor_id,e.created_at AS event_created_at,e.details,
                    w.id AS workflow_id,w.workspace_id,w.created_by,ws.organization_id,
                    v.id AS version_id,v.version,v.trigger_type,v.trigger_config_json,v.conditions_json,
                    v.actions_json,v.approval_policy,v.content_sha256
                    FROM automation_event_outbox o
                    JOIN audit_events e ON e.id=o.audit_event_id
                    JOIN automation_workflow_versions v ON v.id=o.workflow_version_id
                    JOIN automation_workflows w ON w.id=v.workflow_id
                    JOIN workspaces ws ON ws.id=w.workspace_id
                    WHERE o.id=? AND o.status='processing' AND o.claimed_by=?
                      AND v.state IN ('published','superseded')""", (outbox_id, worker_id))
                if not outbox:
                    continue
                details = json.loads(outbox["details"] or "{}")
                inputs = {"event_type": outbox["event_type"], "event_id": outbox["audit_event_id"],
                          "occurred_at": outbox["event_created_at"]}
                for field in EVENT_INPUT_FIELDS.get(outbox["event_type"], ()):
                    if field in details and isinstance(details[field], (str, int, float, bool)):
                        inputs[field] = details[field]
                workflow = {"id":outbox["workflow_id"],"workspace_id":outbox["workspace_id"],
                    "name":outbox["workflow_name"],"created_by":outbox["created_by"],
                    "organization_id":outbox["organization_id"]}
                version = {"id":outbox["version_id"],"version":outbox["version"],
                    "trigger_type":outbox["trigger_type"],"trigger_config_json":outbox["trigger_config_json"],
                    "conditions_json":outbox["conditions_json"],"actions_json":outbox["actions_json"],
                    "approval_policy":outbox["approval_policy"],"content_sha256":outbox["content_sha256"]}
                key = f"event:{outbox['audit_event_id']}:{outbox['version_id']}"
                _, was_created = _insert_run(conn, workflow, version, inputs, outbox["actor_id"], key)
                event_created += int(was_created)
                event_skipped += int(not _matches(json.loads(version["conditions_json"]), inputs))
                conn.execute("""UPDATE automation_event_outbox SET status='processed',claimed_by=NULL,
                    lease_expires_at=NULL,processed_at=?,last_error=NULL WHERE id=? AND claimed_by=?""",
                    (_now(), outbox_id, worker_id))
            processed += 1
            created += event_created
            skipped += event_skipped
        except Exception as exc:
            delay = min(3600, 15 * (2 ** max(0, attempts - 1)))
            next_attempt = (datetime.now(timezone.utc) + timedelta(seconds=delay)).isoformat()
            status = "dead_letter" if attempts >= 5 else "pending"
            with connect() as conn:
                conn.execute("""UPDATE automation_event_outbox SET status=?,claimed_by=NULL,lease_expires_at=NULL,
                    available_at=?,last_error=? WHERE id=? AND status='processing' AND claimed_by=?""",
                    (status, next_attempt, type(exc).__name__, outbox_id, worker_id))
            if status == "dead_letter":
                dead_lettered += 1
            else:
                retried += 1
    return {"claimed": len(claimed), "processed": processed, "runs_created": created,
            "condition_skips": skipped, "retried": retried, "dead_lettered": dead_lettered}


def process_due_automation_schedules(*, worker_id, limit=25):
    """Create one approval-gated run per due schedule; missed intervals are coalesced."""
    if not worker_id or not 1 <= limit <= 100:
        raise ValueError("Invalid automation schedule worker settings.")
    stamp = _now()
    created = skipped = claimed = 0
    with connect() as conn:
        due = many(conn, """SELECT w.id,w.workspace_id,w.name,w.created_by,ws.organization_id,w.current_version,w.next_trigger_at,
            v.id AS version_id,v.version,v.trigger_type,v.trigger_config_json,v.conditions_json,v.actions_json,
            v.approval_policy,v.content_sha256
            FROM automation_workflows w JOIN workspaces ws ON ws.id=w.workspace_id
            JOIN automation_workflow_versions v ON v.workflow_id=w.id AND v.version=w.current_version
            WHERE w.status='published' AND v.state='published' AND v.trigger_type='schedule'
              AND w.next_trigger_at IS NOT NULL AND w.next_trigger_at<=?
            ORDER BY w.next_trigger_at,w.id LIMIT ?""", (stamp, limit))
        for item in due:
            config = json.loads(item["trigger_config_json"])
            interval = int(config["interval_minutes"])
            scheduled_for = item["next_trigger_at"]
            next_at = (datetime.now(timezone.utc) + timedelta(minutes=interval)).isoformat()
            changed = one(conn, """UPDATE automation_workflows SET next_trigger_at=?,last_triggered_at=?,updated_at=?
                WHERE id=? AND status='published' AND next_trigger_at=? RETURNING id""",
                (next_at, scheduled_for, stamp, item["id"], scheduled_for))
            if not changed:
                continue
            claimed += 1
            workflow = dict(item)
            workflow["version_id"] = workflow.pop("version_id")
            version = {"id": workflow["version_id"], "version": workflow["version"],
                       "trigger_type": workflow["trigger_type"], "trigger_config_json": item["trigger_config_json"],
                       "conditions_json": item["conditions_json"], "actions_json": item["actions_json"],
                       "approval_policy": workflow["approval_policy"], "content_sha256": workflow["content_sha256"]}
            inputs = {"scheduled_for": scheduled_for, "trigger_type": "schedule"}
            key = f"schedule:{workflow['id']}:v{version['version']}:{scheduled_for}"
            _, was_created = _insert_run(conn, workflow, version, inputs, workflow["created_by"], key)
            created += int(was_created)
            skipped += int(not _matches(json.loads(version["conditions_json"]), inputs))
    return {"claimed": claimed, "runs_created": created, "condition_skips": skipped}
