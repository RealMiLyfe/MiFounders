"""Persistent, workspace-scoped AI Workforce job storage, leases, retries, and audit events."""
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
    details_json=_json(details or {})
    previous=one(db,"SELECT event_seq,event_hash FROM agent_job_events WHERE job_id=? AND event_seq>0 ORDER BY event_seq DESC LIMIT 1",(job_id,))
    previous_hash=previous["event_hash"] if previous else ""
    event_seq=int(previous["event_seq"])+1 if previous else 1
    created_at=_now()
    canonical={"workspace_id":workspace_id,"job_id":job_id,"actor_id":actor_id or "",
               "event_type":event_type,"details":json.loads(details_json),
               "created_at":created_at,"previous_hash":previous_hash,"event_seq":event_seq}
    event_hash=hashlib.sha256(_json(canonical).encode()).hexdigest()
    db.execute("INSERT INTO agent_job_events(id,workspace_id,job_id,actor_id,event_type,details_json,created_at,previous_hash,event_hash,event_seq) VALUES(?,?,?,?,?,?,?,?,?,?)",
        (str(uuid.uuid4()),workspace_id,job_id,actor_id,event_type,details_json,created_at,previous_hash,event_hash,event_seq))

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
            if existing:
                if (existing["payload_sha256"]!=job["payload_sha256"] or existing["agent_id"]!=job["agent_id"]
                    or existing["agent_version"]!=job["agent_version"] or existing["capability_id"]!=job["capability_id"]
                    or existing["action"]!=job["action"] or existing["data_scope"]!=job["data_scope"]
                    or existing["requested_by"]!=job["requested_by"]):
                    raise JobStoreError("Idempotency key was already used for a different job specification or payload.")
                return _decode(existing)
        db.execute("""INSERT INTO agent_jobs(id,workspace_id,agent_id,agent_version,capability_id,action,data_scope,requested_by,payload_json,payload_sha256,status,approval_required,attempt,idempotency_key,created_at,updated_at,available_at)
        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",(job["id"],workspace_id,job["agent_id"],job["agent_version"],job["capability_id"],job["action"],job["data_scope"],job["requested_by"],_json(job["payload"]),job["payload_sha256"],job["state"],1 if job["state"]=="awaiting_approval" else 0,int(job.get("attempt",0)),idempotency_key,job["created_at"],job["updated_at"],job["created_at"]))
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
        rows=many(db,"SELECT id,actor_id,event_type,details_json,created_at,previous_hash,event_hash,event_seq FROM agent_job_events WHERE workspace_id=? AND job_id=? ORDER BY CASE WHEN event_seq=0 THEN 0 ELSE 1 END,event_seq,created_at,id",(workspace_id,job_id))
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
        if decision == "reject":
            _settle_parent_after_child(db,workspace_id,job_id,reviewer_id)
        return _decode(one(db,"SELECT * FROM agent_jobs WHERE workspace_id=? AND id=?",(workspace_id,job_id)))

def claim_job(workspace_id,job_id,*,worker_id,lease_seconds=60):
    if not worker_id or len(worker_id)>128 or not 5<=lease_seconds<=900: raise JobStoreError("Invalid worker identity or lease duration.")
    now=datetime.now(timezone.utc); stamp=now.isoformat(); expires=(now+timedelta(seconds=lease_seconds)).isoformat()
    with connect() as db:
        row=one(db,"SELECT id FROM agent_jobs WHERE workspace_id=? AND id=?",(workspace_id,job_id))
        if not row: raise JobStoreError("Job not found.")
        cur=db.execute("""UPDATE agent_jobs SET status='running',lease_worker_id=?,lease_expires_at=?,attempt=attempt+1,available_at=NULL,updated_at=?
        WHERE workspace_id=? AND id=? AND (approval_required=0 OR approval_decision='approve')
        AND ((status='queued' AND waiting_for_children=0 AND (available_at IS NULL OR available_at<=?)) OR (status='running' AND lease_expires_at<=?))""",(worker_id,expires,stamp,workspace_id,job_id,stamp,stamp))
        if cur.rowcount!=1: raise JobStoreError("Job is not queued or its lease is still active.")
        _event(db,workspace_id,job_id,worker_id,"job.claimed",{"worker_id":worker_id,"lease_expires_at":expires})
        return _decode(one(db,"SELECT * FROM agent_jobs WHERE workspace_id=? AND id=?",(workspace_id,job_id)))

def _settle_parent_after_child(db, workspace_id, child_job_id, actor_id):
    relation = one(db, "SELECT parent_job_id FROM agent_job_children WHERE workspace_id=? AND child_job_id=?",
                   (workspace_id, child_job_id))
    if not relation:
        return
    parent_id = relation["parent_job_id"]
    parent = one(db, "SELECT status,waiting_for_children,result_json FROM agent_jobs WHERE workspace_id=? AND id=?",
                 (workspace_id, parent_id))
    if not parent:
        return
    required = many(db, """SELECT j.id,j.agent_id,j.status,j.result_json FROM agent_job_children c
                           JOIN agent_jobs j ON j.id=c.child_job_id AND j.workspace_id=c.workspace_id
                           WHERE c.workspace_id=? AND c.parent_job_id=? AND c.required=1
                           ORDER BY c.created_at,j.id""",
                    (workspace_id, parent_id))
    if any(row["status"] in {"failed", "cancelled"} for row in required):
        if parent["status"] not in {"failed", "cancelled", "succeeded"}:
            db.execute("UPDATE agent_jobs SET status='failed',waiting_for_children=0,lease_worker_id=NULL,lease_expires_at=NULL,error_code='required_child_failed',updated_at=? WHERE workspace_id=? AND id=?",
                       (_now(), workspace_id, parent_id))
            _event(db, workspace_id, parent_id, actor_id, "agent.parent_failed_required_child",
                   {"child_job_id": child_job_id})
    elif parent["waiting_for_children"] and all(row["status"] == "succeeded" for row in required):
        parent_result = json.loads(parent["result_json"]) if parent["result_json"] else {}
        specialist_results = []
        for row in required:
            specialist_results.append({
                "job_id": row["id"],
                "agent_id": row["agent_id"],
                "result": json.loads(row["result_json"]) if row["result_json"] else None,
            })
        parent_result["specialist_results"] = specialist_results
        encoded_result = _json(parent_result)
        if len(encoded_result.encode("utf-8")) > 32000:
            db.execute("UPDATE agent_jobs SET status='failed',waiting_for_children=0,error_code='specialist_result_overflow',updated_at=? WHERE workspace_id=? AND id=? AND waiting_for_children=1",
                       (_now(), workspace_id, parent_id))
            _event(db, workspace_id, parent_id, actor_id, "agent.parent_failed_result_overflow",
                   {"required_child_count": len(required)})
        else:
            db.execute("UPDATE agent_jobs SET status='succeeded',waiting_for_children=0,result_json=?,updated_at=? WHERE workspace_id=? AND id=? AND waiting_for_children=1",
                       (encoded_result, _now(), workspace_id, parent_id))
            _event(db, workspace_id, parent_id, actor_id, "agent.parent_completed_all_children",
                   {"required_child_count": len(required),
                    "specialist_job_ids": [row["id"] for row in required]})

def complete_job(workspace_id,job_id,*,worker_id,result):
    if not isinstance(result,dict) or len(_json(result))>32000: raise JobStoreError("Result must be an object no larger than 32 KB.")
    now=_now()
    with connect() as db:
        lease=one(db,"SELECT id FROM agent_jobs WHERE workspace_id=? AND id=? AND status='running' AND lease_worker_id=? AND lease_expires_at>?",(workspace_id,job_id,worker_id,now))
        if not lease: raise JobStoreError("Only the worker holding an unexpired lease can complete this job.")
        required=many(db,"""SELECT j.id,j.status FROM agent_job_children c
                            JOIN agent_jobs j ON j.id=c.child_job_id AND j.workspace_id=c.workspace_id
                            WHERE c.workspace_id=? AND c.parent_job_id=? AND c.required=1""",(workspace_id,job_id))
        failed=any(row["status"] in {"failed","cancelled"} for row in required)
        waiting=any(row["status"] not in {"succeeded"} for row in required) and not failed
        status="failed" if failed else ("queued" if waiting else "succeeded")
        error="required_child_failed" if failed else None
        cur=db.execute("""UPDATE agent_jobs SET status=?,result_json=?,error_code=?,waiting_for_children=?,lease_worker_id=NULL,lease_expires_at=NULL,available_at=NULL,updated_at=?
            WHERE workspace_id=? AND id=? AND status='running' AND lease_worker_id=? AND lease_expires_at>?""",
            (status,_json(result),error,1 if waiting else 0,now,workspace_id,job_id,worker_id,now))
        if cur.rowcount!=1: raise JobStoreError("Job lease changed before completion could be recorded.")
        event="agent.parent_waiting_for_children" if waiting else ("agent.parent_failed_required_child" if failed else "job.succeeded")
        _event(db,workspace_id,job_id,worker_id,event,{"result_sha256":hashlib.sha256(_json(result).encode()).hexdigest(),
            "required_child_count":len(required),"pending_children":sum(1 for row in required if row["status"] not in {"succeeded","failed","cancelled"})})
        _settle_parent_after_child(db,workspace_id,job_id,worker_id)
        return _decode(one(db,"SELECT * FROM agent_jobs WHERE workspace_id=? AND id=?",(workspace_id,job_id)))

def _backoff_seconds(attempt):
    return min(300, 5 * (2 ** max(0, min(int(attempt)-1, 6))))

def claim_next_job(*,worker_id,lease_seconds=60):
    """Claim the oldest ready job. Concurrent workers race safely on the conditional update."""
    recover_expired_jobs(worker_id=worker_id)
    for _ in range(5):
        with connect() as db:
            stamp=_now()
            candidate=one(db,"SELECT workspace_id,id FROM agent_jobs WHERE status='queued' AND waiting_for_children=0 AND approval_decision='approve' AND (available_at IS NULL OR available_at<=?) ORDER BY COALESCE(available_at,created_at),created_at,id LIMIT 1",(stamp,))
        if not candidate: return None
        try:
            return claim_job(candidate["workspace_id"],candidate["id"],worker_id=worker_id,lease_seconds=lease_seconds)
        except JobStoreError:
            continue
    return None

def recover_expired_jobs(*,worker_id="recovery",limit=100):
    """Requeue expired leases with bounded backoff or dead-letter exhausted jobs."""
    recovered=[]
    with connect() as db:
        stamp=datetime.now(timezone.utc)
        rows=many(db,"SELECT * FROM agent_jobs WHERE status='running' AND lease_expires_at<=? ORDER BY lease_expires_at LIMIT ?",(stamp.isoformat(),max(1,min(limit,500))))
        for row in rows:
            attempt=int(row["attempt"]); exhausted=attempt>=int(row.get("max_attempts",3))
            available=(stamp+timedelta(seconds=_backoff_seconds(attempt))).isoformat()
            status="failed" if exhausted else "queued"
            dead=stamp.isoformat() if exhausted else None
            cur=db.execute("UPDATE agent_jobs SET status=?,lease_worker_id=NULL,lease_expires_at=NULL,available_at=?,dead_lettered_at=?,last_error_code='lease_expired',updated_at=? WHERE id=? AND workspace_id=? AND status='running' AND lease_expires_at<=?",(status,None if exhausted else available,dead,stamp.isoformat(),row["id"],row["workspace_id"],stamp.isoformat()))
            if cur.rowcount==1:
                event="job.dead_lettered" if exhausted else "job.lease_expired_retry_scheduled"
                _event(db,row["workspace_id"],row["id"],worker_id,event,{"attempt":attempt,"available_at":available if not exhausted else None,"error_code":"lease_expired"})
                # A dead-lettered delegated child is terminal. Settle its parent
                # in the same transaction so required-child parents cannot wait forever.
                if exhausted:
                    _settle_parent_after_child(db,row["workspace_id"],row["id"],worker_id)
                recovered.append(row["id"])
    return recovered

def renew_job_lease(workspace_id,job_id,*,worker_id,lease_seconds=60):
    if not 5<=lease_seconds<=900: raise JobStoreError("Invalid lease duration.")
    now=datetime.now(timezone.utc); stamp=now.isoformat(); expires=(now+timedelta(seconds=lease_seconds)).isoformat()
    with connect() as db:
        cur=db.execute("UPDATE agent_jobs SET lease_expires_at=?,updated_at=? WHERE workspace_id=? AND id=? AND status='running' AND lease_worker_id=? AND lease_expires_at>?",(expires,stamp,workspace_id,job_id,worker_id,stamp))
        if cur.rowcount!=1: raise JobStoreError("Only the worker holding an unexpired lease can renew it.")
        _event(db,workspace_id,job_id,worker_id,"job.lease_renewed",{"lease_expires_at":expires})
        return _decode(one(db,"SELECT * FROM agent_jobs WHERE workspace_id=? AND id=?",(workspace_id,job_id)))

def hmac_compare(left,right):
    import hmac
    return hmac.compare_digest(left,right)

def verify_job_event_chain(workspace_id,job_id):
    events=list_job_events(workspace_id,job_id)
    previous_hash=""; checked=0
    for event in events:
        event_hash=event.get("event_hash","")
        if not event_hash: continue
        canonical={"workspace_id":workspace_id,"job_id":job_id,"actor_id":event.get("actor_id") or "",
                   "event_type":event["event_type"],"details":event["details"],
                   "created_at":event["created_at"],"previous_hash":event.get("previous_hash",""),"event_seq":event.get("event_seq",0)}
        expected=hashlib.sha256(_json(canonical).encode()).hexdigest()
        if event.get("previous_hash","")!=previous_hash or not hmac_compare(event_hash,expected):
            return {"valid":False,"checked_events":checked,"failed_event_id":event["id"]}
        previous_hash=event_hash; checked+=1
    return {"valid":True,"checked_events":checked,"failed_event_id":None}

def fail_job(workspace_id,job_id,*,worker_id,error_code,retryable=False):
    now=datetime.now(timezone.utc)
    code=(error_code or "worker_error")[:80]
    with connect() as db:
        row=one(db,"SELECT attempt,max_attempts FROM agent_jobs WHERE workspace_id=? AND id=? AND status='running' AND lease_worker_id=? AND lease_expires_at>?",(workspace_id,job_id,worker_id,now.isoformat()))
        if not row: raise JobStoreError("Only the worker holding an unexpired lease can fail this job.")
        attempt=int(row["attempt"]); exhausted=attempt>=int(row["max_attempts"])
        schedule_retry=bool(retryable and not exhausted)
        available=(now+timedelta(seconds=_backoff_seconds(attempt))).isoformat() if schedule_retry else None
        status="queued" if schedule_retry else "failed"
        dead=now.isoformat() if (retryable and exhausted) else None
        cur=db.execute("UPDATE agent_jobs SET status=?,error_code=?,last_error_code=?,lease_worker_id=NULL,lease_expires_at=NULL,available_at=?,dead_lettered_at=?,updated_at=? WHERE workspace_id=? AND id=? AND status='running' AND lease_worker_id=? AND lease_expires_at>?",(status,code,code,available,dead,now.isoformat(),workspace_id,job_id,worker_id,now.isoformat()))
        if cur.rowcount!=1: raise JobStoreError("Job lease changed before failure could be recorded.")
        event="job.retry_scheduled" if schedule_retry else ("job.dead_lettered" if dead else "job.failed")
        _event(db,workspace_id,job_id,worker_id,event,{"error_code":code,"attempt":attempt,"available_at":available,"max_attempts":row["max_attempts"]})
        if status == "failed":
            _settle_parent_after_child(db,workspace_id,job_id,worker_id)
        return _decode(one(db,"SELECT * FROM agent_jobs WHERE workspace_id=? AND id=?",(workspace_id,job_id)))

def cancel_job(workspace_id,job_id,*,actor_id,reason=""):
    """Cancel an unstarted job and its unstarted descendants with audit events."""
    with connect() as db:
        root=one(db,"SELECT * FROM agent_jobs WHERE workspace_id=? AND id=?",(workspace_id,job_id))
        if not root: raise JobStoreError("Job not found.")
        if root["status"] in {"running","succeeded","failed"}:
            raise JobStoreError("Running or terminal jobs cannot be cancelled directly.")
        running=many(db,"""WITH RECURSIVE descendants(id) AS (
            SELECT child_job_id FROM agent_job_children WHERE workspace_id=? AND parent_job_id=?
            UNION ALL SELECT c.child_job_id FROM agent_job_children c JOIN descendants d ON c.parent_job_id=d.id
            WHERE c.workspace_id=?) SELECT j.id FROM descendants d JOIN agent_jobs j ON j.id=d.id
            WHERE j.workspace_id=? AND j.status='running'""",(workspace_id,job_id,workspace_id,workspace_id))
        if running:
            raise JobStoreError("A running child must finish or fail before this job can be cancelled.")
        pending=[job_id]; cancelled=[]
        while pending:
            current=pending.pop()
            row=one(db,"SELECT status FROM agent_jobs WHERE workspace_id=? AND id=?",(workspace_id,current))
            if not row or row["status"] not in {"queued","awaiting_approval"}:
                continue
            children=many(db,"SELECT child_job_id FROM agent_job_children WHERE workspace_id=? AND parent_job_id=?",(workspace_id,current))
            pending.extend(item["child_job_id"] for item in children)
            cur=db.execute("UPDATE agent_jobs SET status='cancelled',waiting_for_children=0,updated_at=? WHERE workspace_id=? AND id=? AND status IN ('queued','awaiting_approval')",(_now(),workspace_id,current))
            if cur.rowcount==1:
                _event(db,workspace_id,current,actor_id,"job.cancelled",{"reason":(reason or "")[:500],"cancelled_by_parent":current!=job_id})
                cancelled.append(current)
        _settle_parent_after_child(db,workspace_id,job_id,actor_id)
        return {"job_id":job_id,"cancelled_job_ids":cancelled,"state":one(db,"SELECT status FROM agent_jobs WHERE workspace_id=? AND id=?",(workspace_id,job_id))["status"]}


def record_worker_heartbeat(*, worker_id, status="idle", current_job_id=None,
                            completed_delta=0, failed_delta=0, error_code=None, new_process=False):
    """Persist worker liveness and coarse execution counters without tenant payload data."""
    if not worker_id or len(worker_id) > 64 or status not in {"idle", "busy", "stopped"}:
        raise JobStoreError("Invalid worker heartbeat identity or status.")
    if isinstance(completed_delta, bool) or not isinstance(completed_delta, int) or completed_delta < 0:
        raise JobStoreError("Completed counter increment must be a non-negative integer.")
    if isinstance(failed_delta, bool) or not isinstance(failed_delta, int) or failed_delta < 0:
        raise JobStoreError("Failed counter increment must be a non-negative integer.")
    if current_job_id is not None and (not isinstance(current_job_id, str) or len(current_job_id) > 128):
        raise JobStoreError("Invalid current job reference.")
    if error_code is not None and (not isinstance(error_code, str) or len(error_code) > 80):
        raise JobStoreError("Invalid worker error code.")
    if not isinstance(new_process, bool):
        raise JobStoreError("new_process must be boolean.")
    stamp = _now()
    with connect() as db:
        db.execute(
            "INSERT INTO agent_worker_heartbeats(worker_id,status,started_at,last_seen_at,current_job_id,jobs_completed,jobs_failed,last_error_code,updated_at) "
            "VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(worker_id) DO UPDATE SET "
            "status=excluded.status,started_at=CASE WHEN ? THEN excluded.started_at ELSE agent_worker_heartbeats.started_at END,"
            "last_seen_at=excluded.last_seen_at,current_job_id=excluded.current_job_id,"
            "jobs_completed=agent_worker_heartbeats.jobs_completed+excluded.jobs_completed,"
            "jobs_failed=agent_worker_heartbeats.jobs_failed+excluded.jobs_failed,"
            "last_error_code=COALESCE(excluded.last_error_code,agent_worker_heartbeats.last_error_code),"
            "updated_at=excluded.updated_at",
            (worker_id,status,stamp,stamp,current_job_id,completed_delta,failed_delta,error_code,stamp,new_process),
        )
        return one(db,"SELECT worker_id,status,started_at,last_seen_at,current_job_id,jobs_completed,jobs_failed,last_error_code,updated_at "
                      "FROM agent_worker_heartbeats WHERE worker_id=?",(worker_id,))


def list_worker_heartbeats():
    with connect() as db:
        return many(db,"SELECT worker_id,status,started_at,last_seen_at,jobs_completed,jobs_failed,last_error_code,updated_at "
                       "FROM agent_worker_heartbeats ORDER BY last_seen_at DESC,worker_id")
