"""Persistent, workspace-scoped AI Workforce job storage; no tool execution."""
from __future__ import annotations
from datetime import datetime, timedelta, timezone
from typing import Any
import hashlib, json, uuid
from app.db import connect, one, many

class JobStoreError(ValueError):
    pass

def _now():
    return datetime.now(timezone.utc).isoformat()

def _json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)

def _decode(row):
    if row is None: return None
    item=dict(row)
    item["payload"]=json.loads(item.pop("payload_json"))
    raw_result=item.pop("result_json")
    item["result"]=json.loads(raw_result) if raw_result else None
    item["approval"]=None
    if item.get("approval_decision"):
        item["approval"]={"reviewer_id":item["reviewer_id"],"decision":item["approval_decision"],"notes":item["approval_notes"],"reviewed_at":item["approved_at"],"payload_sha256":item["payload_sha256"]}
    item["lease"]={"worker_id":item["lease_worker_id"],"expires_at":item["lease_expires_at"]} if item.get("lease_worker_id") else None
    return item

def _event(db, workspace_id, job_id, actor_id, event_type, details=None):
    db.execute("INSERT INTO agent_job_events(id,workspace_id,job_id,actor_id,event_type,details_json,created_at) VALUES(?,?,?,?,?,?,?)",
        (str(uuid.uuid4()),workspace_id,job_id,actor_id,event_type,_json(details or {}),_now()))

def _role(db, workspace_id, user_id):
    row=one(db,"SELECT m.role FROM workspaces w JOIN memberships m ON m.organization_id=w.organization_id WHERE w.id=? AND m.user_id=?",(workspace_id,user_id))
    return row["role"] if row else None

def create_job(job: dict[str,Any], *, workspace_id: str, idempotency_key: str|None=None):
    if not workspace_id or len(workspace_id)>128: raise JobStoreError("A valid workspace is required.")
    if idempotency_key is not None and (not idempotency_key.strip() or len(idempotency_key)>200): raise JobStoreError("Invalid idempotency key.")
    with connect() as db:
        if not _role(db,workspace_id,job.get("requested_by","")): raise JobStoreError("Workspace not found or requester is not a member.")
        if idempotency_key:
            existing=one(db,"SELECT * FROM agent_jobs WHERE workspace_id=? AND idempotency_key=?",(workspace_id,idempotency_key))
            if existing: return _decode(existing)
        db.execute("""INSERT INTO agent_jobs(id,workspace_id,agent_id,agent_version,capability_id,action,data_scope,requested_by,payload_json,payload_sha256,status,approval_required,attempt,idempotency_key,created_at,updated_at)
        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",(job["id"],workspace_id,job["agent_id"],job["agent_version"],job["capability_id"],job["action"],job["data_scope"],job["requested_by"],_json(job["payload"]),job["payload_sha256"],job["state"],1 if job["state"]=="awaiting_approval" else 0,int(job.get("attempt",0)),idempotency_key,job["created_at"],job["updated_at"]))
        _event(db,workspace_id,job["id"],job["requested_by"],"job.created",{"agent_id":job["agent_id"],"capability_id":job["capability_id"],"action":job["action"],"payload_sha256":job["payload_sha256"],"status":job["state"]})
        return _decode(one(db,"SELECT * FROM agent_jobs WHERE id=?",(job["id"],)))

def get_job(workspace_id,job_id):
    with connect() as db: return _decode(one(db,"SELECT * FROM agent_jobs WHERE workspace_id=? AND id=?",(workspace_id,job_id)))

def list_jobs(workspace_id,*,status=None,limit=100):
    if not 1<=limit<=200: raise JobStoreError("Limit must be between 1 and 200.")
    with connect() as db:
        rows=many(db,"SELECT * FROM agent_jobs WHERE workspace_id=? AND status=? ORDER BY created_at DESC LIMIT ?",(workspace_id,status,limit)) if status else many(db,"SELECT * FROM agent_jobs WHERE workspace_id=? ORDER BY created_at DESC LIMIT ?",(workspace_id,limit))
        return [_decode(row) for row in rows]

def list_job_events(workspace_id,job_id):
    with connect() as db:
        rows=many(db,"SELECT id,actor_id,event_type,details_json,created_at FROM agent_job_events WHERE workspace_id=? AND job_id=? ORDER BY created_at,id",(workspace_id,job_id))
        for row in rows: row["details"]=json.loads(row.pop("details_json"))
        return rows

def review_job(workspace_id,job_id,*,reviewer_id,decision,notes=""):
    if decision not in {"approve","reject"}: raise JobStoreError("Decision must be approve or reject.")
    with connect() as db:
        row=one(db,"SELECT * FROM agent_jobs WHERE workspace_id=? AND id=?",(workspace_id,job_id))
        if not row: raise JobStoreError("Job not found.")
        if row["status"]!="awaiting_approval": raise JobStoreError("Job is not awaiting approval.")
        if reviewer_id==row["requested_by"]: raise JobStoreError("Requester cannot approve their own job.")
        if _role(db,workspace_id,reviewer_id) not in {"owner","admin"}: raise JobStoreError("An owner or admin reviewer is required.")
        now=_now(); status="queued" if decision=="approve" else "cancelled"
        cur=db.execute("""UPDATE agent_jobs SET status=?,reviewer_id=?,approval_decision=?,approval_notes=?,approved_at=?,updated_at=?
        WHERE id=? AND workspace_id=? AND status='awaiting_approval'""",(status,reviewer_id,decision,notes[:2000],now,now,job_id,workspace_id))
        if cur.rowcount!=1: raise JobStoreError("Job approval state changed; reload and retry.")
        _event(db,workspace_id,job_id,reviewer_id,"job.approved" if decision=="approve" else "job.rejected",{"decision":decision,"payload_sha256":row["payload_sha256"]})
        return _decode(one(db,"SELECT * FROM agent_jobs WHERE workspace_id=? AND id=?",(workspace_id,job_id)))

def claim_job(workspace_id,job_id,*,worker_id,lease_seconds=60):
    if not worker_id or len(worker_id)>128 or not 5<=lease_seconds<=900: raise JobStoreError("Invalid worker identity or lease duration.")
    now=datetime.now(timezone.utc); stamp=now.isoformat(); expires=(now+timedelta(seconds=lease_seconds)).isoformat()
    with connect() as db:
        row=one(db,"SELECT id FROM agent_jobs WHERE workspace_id=? AND id=?",(workspace_id,job_id))
        if not row: raise JobStoreError("Job not found.")
        cur=db.execute("""UPDATE agent_jobs SET status='running',lease_worker_id=?,lease_expires_at=?,attempt=attempt+1,updated_at=?
        WHERE workspace_id=? AND id=? AND (status='queued' OR (status='running' AND lease_expires_at<=?))""",(worker_id,expires,stamp,workspace_id,job_id,stamp))
        if cur.rowcount!=1: raise JobStoreError("Job is not queued or its lease is still active.")
        _event(db,workspace_id,job_id,worker_id,"job.claimed",{"worker_id":worker_id,"lease_expires_at":expires})
        return _decode(one(db,"SELECT * FROM agent_jobs WHERE workspace_id=? AND id=?",(workspace_id,job_id)))

def complete_job(workspace_id,job_id,*,worker_id,result):
    if not isinstance(result,dict) or len(_json(result))>32000: raise JobStoreError("Result must be an object no larger than 32 KB.")
    now=_now()
    with connect() as db:
        cur=db.execute("""UPDATE agent_jobs SET status='succeeded',result_json=?,lease_worker_id=NULL,lease_expires_at=NULL,updated_at=?
        WHERE workspace_id=? AND id=? AND status='running' AND lease_worker_id=? AND lease_expires_at>?""",(_json(result),now,workspace_id,job_id,worker_id,now))
        if cur.rowcount!=1: raise JobStoreError("Only the worker holding an unexpired lease can complete this job.")
        _event(db,workspace_id,job_id,worker_id,"job.succeeded",{"result_sha256":hashlib.sha256(_json(result).encode()).hexdigest()})
        return _decode(one(db,"SELECT * FROM agent_jobs WHERE workspace_id=? AND id=?",(workspace_id,job_id)))

def fail_job(workspace_id,job_id,*,worker_id,error_code):
    now=_now(); code=(error_code or "worker_error")[:80]
    with connect() as db:
        cur=db.execute("""UPDATE agent_jobs SET status='failed',error_code=?,lease_worker_id=NULL,lease_expires_at=NULL,updated_at=?
        WHERE workspace_id=? AND id=? AND status='running' AND lease_worker_id=? AND lease_expires_at>?""",(code,now,workspace_id,job_id,worker_id,now))
        if cur.rowcount!=1: raise JobStoreError("Only the worker holding an unexpired lease can fail this job.")
        _event(db,workspace_id,job_id,worker_id,"job.failed",{"error_code":code})
        return _decode(one(db,"SELECT * FROM agent_jobs WHERE workspace_id=? AND id=?",(workspace_id,job_id)))
