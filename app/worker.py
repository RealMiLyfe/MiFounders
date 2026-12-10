"""Long-running MiFounders worker process.

Run as a separate process/container sharing the application PostgreSQL database.
It is opt-in and processes only independently approved, allowlisted jobs.
"""
from __future__ import annotations
import argparse, logging, os, signal, time
from app.db import initialize
from app.agent_job_store import claim_next_job, complete_job, fail_job, record_worker_heartbeat, JobStoreError
from app.tool_executor import execute_approved_job, ToolExecutionError

LOG=logging.getLogger("mifounders.worker")
_STOP=False

def _heartbeat(**kwargs):
    try:
        record_worker_heartbeat(**kwargs)
    except Exception:
        LOG.exception("could not persist worker heartbeat")

def _stop(_signum,_frame):
    global _STOP
    _STOP=True

def run_once(*,worker_id,lease_seconds=120):
    job=claim_next_job(worker_id=worker_id,lease_seconds=lease_seconds)
    if not job:
        _heartbeat(worker_id=worker_id,status="idle")
        return False
    workspace_id=job["workspace_id"]; job_id=job["id"]
    _heartbeat(worker_id=worker_id,status="busy",current_job_id=job_id)
    LOG.info("claimed job_id=%s action=%s attempt=%s",job_id,job["action"],job["attempt"])
    try:
        result=execute_approved_job(workspace_id,job_id,worker_id=worker_id)
        complete_job(workspace_id,job_id,worker_id=worker_id,result=result)
        _heartbeat(worker_id=worker_id,status="idle",completed_delta=1)
        LOG.info("completed job_id=%s",job_id)
    except ToolExecutionError as exc:
        try: fail_job(workspace_id,job_id,worker_id=worker_id,error_code=exc.code,retryable=exc.retryable)
        except JobStoreError: LOG.exception("could not persist tool failure job_id=%s",job_id)
        _heartbeat(worker_id=worker_id,status="idle",failed_delta=1,error_code=exc.code)
        LOG.warning("tool rejected job_id=%s code=%s",job_id,exc.code)
    except Exception:
        try: fail_job(workspace_id,job_id,worker_id=worker_id,error_code="worker_internal_error",retryable=True)
        except JobStoreError: LOG.exception("could not persist worker failure job_id=%s",job_id)
        _heartbeat(worker_id=worker_id,status="idle",failed_delta=1,error_code="worker_internal_error")
        LOG.exception("worker execution failed job_id=%s",job_id)
    return True

def main():
    global _STOP
    parser=argparse.ArgumentParser(description="MiFounders approved job worker")
    parser.add_argument("--once",action="store_true")
    parser.add_argument("--poll-seconds",type=float,default=float(os.getenv("MIFOUNDERS_WORKER_POLL_SECONDS","2")))
    parser.add_argument("--max-jobs",type=int,default=0,help="0 means run until stopped")
    args=parser.parse_args()
    if os.getenv("MIFOUNDERS_WORKER_ENABLED","").lower()!="true":
        raise SystemExit("Worker is disabled. Set MIFOUNDERS_WORKER_ENABLED=true on the worker service only.")
    worker_id=os.getenv("MIFOUNDERS_WORKER_ID","").strip()
    if not worker_id: raise SystemExit("MIFOUNDERS_WORKER_ID is required.")
    if not 0.2<=args.poll_seconds<=60: raise SystemExit("--poll-seconds must be between 0.2 and 60.")
    if args.max_jobs<0: raise SystemExit("--max-jobs cannot be negative.")
    logging.basicConfig(level=os.getenv("LOG_LEVEL","INFO").upper(),format="%(asctime)s %(levelname)s %(name)s %(message)s")
    signal.signal(signal.SIGTERM,_stop); signal.signal(signal.SIGINT,_stop)
    initialize(); record_worker_heartbeat(worker_id=worker_id,status='idle',new_process=True); processed=0
    while not _STOP:
        worked=run_once(worker_id=worker_id)
        if worked: processed+=1
        elif args.once: break
        else: time.sleep(args.poll_seconds)
        if args.max_jobs and processed>=args.max_jobs: break
    record_worker_heartbeat(worker_id=worker_id,status="stopped")
    LOG.info("worker stopped processed=%s",processed)

if __name__=="__main__": main()
