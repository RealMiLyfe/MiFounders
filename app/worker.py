"""Long-running MiFounders worker process.

Run as a separate process/container sharing the application PostgreSQL database.
It is opt-in and processes only independently approved, allowlisted jobs.
"""
from __future__ import annotations

import argparse
import logging
import os
import signal
import threading
import time

from app.db import initialize
from app.agent_job_store import (
    claim_next_job, complete_job, fail_job, record_worker_heartbeat,
    renew_job_lease, JobStoreError,
)
from app.tool_executor import execute_approved_job, ToolExecutionError
from app.retention_scheduler import run_scheduled_retention
from app.automation_engine import process_automation_events, process_due_automation_schedules

LOG = logging.getLogger("mifounders.worker")
_STOP = False


def _heartbeat(**kwargs):
    try:
        record_worker_heartbeat(**kwargs)
    except Exception:
        LOG.exception("could not persist worker heartbeat")


def _stop(_signum, _frame):
    global _STOP
    _STOP = True


def _lease_pulse(workspace_id, job_id, worker_id, lease_seconds, interval,
                 stop_event, lease_lost):
    """Keep the job lease and process heartbeat fresh during bounded tool work."""
    while not stop_event.wait(interval):
        try:
            renew_job_lease(workspace_id, job_id, worker_id=worker_id,
                            lease_seconds=lease_seconds)
            record_worker_heartbeat(worker_id=worker_id, status="busy",
                                     current_job_id=job_id)
        except Exception:
            lease_lost.set()
            LOG.exception("worker lease/heartbeat pulse failed job_id=%s", job_id)
            return


def run_once(*, worker_id, lease_seconds=120, heartbeat_interval=20):
    if not 5 <= lease_seconds <= 900:
        raise ValueError("lease_seconds must be between 5 and 900.")
    if not 0 < heartbeat_interval < lease_seconds:
        raise ValueError("heartbeat_interval must be positive and shorter than the lease.")
    job = claim_next_job(worker_id=worker_id, lease_seconds=lease_seconds)
    if not job:
        _heartbeat(worker_id=worker_id, status="idle")
        return False

    workspace_id, job_id = job["workspace_id"], job["id"]
    _heartbeat(worker_id=worker_id, status="busy", current_job_id=job_id)
    LOG.info("claimed job_id=%s action=%s attempt=%s", job_id, job["action"], job["attempt"])

    pulse_stop, lease_lost = threading.Event(), threading.Event()
    pulse = threading.Thread(
        target=_lease_pulse,
        args=(workspace_id, job_id, worker_id, lease_seconds,
              heartbeat_interval, pulse_stop, lease_lost),
        name=f"mifounders-lease-{job_id[:8]}",
        daemon=True,
    )
    pulse.start()
    try:
        result = execute_approved_job(workspace_id, job_id, worker_id=worker_id)
        # Stop the pulse before completion so it cannot race a terminal state update.
        pulse_stop.set()
        pulse.join(timeout=min(5, heartbeat_interval + 1))
        if lease_lost.is_set():
            raise JobStoreError("Worker lease was lost during tool execution.")
        complete_job(workspace_id, job_id, worker_id=worker_id, result=result)
        _heartbeat(worker_id=worker_id, status="idle", completed_delta=1)
        LOG.info("completed job_id=%s", job_id)
    except ToolExecutionError as exc:
        try:
            fail_job(workspace_id, job_id, worker_id=worker_id,
                     error_code=exc.code, retryable=exc.retryable)
        except JobStoreError:
            LOG.exception("could not persist tool failure job_id=%s", job_id)
        _heartbeat(worker_id=worker_id, status="idle", failed_delta=1, error_code=exc.code)
        LOG.warning("tool rejected job_id=%s code=%s", job_id, exc.code)
    except Exception:
        try:
            fail_job(workspace_id, job_id, worker_id=worker_id,
                     error_code="worker_internal_error", retryable=True)
        except JobStoreError:
            LOG.exception("could not persist worker failure job_id=%s", job_id)
        _heartbeat(worker_id=worker_id, status="idle", failed_delta=1,
                   error_code="worker_internal_error")
        LOG.exception("worker execution failed job_id=%s", job_id)
    finally:
        pulse_stop.set()
        pulse.join(timeout=min(5, heartbeat_interval + 1))
    return True


def main():
    global _STOP
    parser = argparse.ArgumentParser(description="MiFounders approved job worker")
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--poll-seconds", type=float,
                        default=float(os.getenv("MIFOUNDERS_WORKER_POLL_SECONDS", "2")))
    parser.add_argument("--max-jobs", type=int, default=0, help="0 means run until stopped")
    parser.add_argument("--lease-seconds", type=int,
                        default=int(os.getenv("MIFOUNDERS_WORKER_LEASE_SECONDS", "120")))
    parser.add_argument("--heartbeat-seconds", type=float,
                        default=float(os.getenv("MIFOUNDERS_WORKER_HEARTBEAT_SECONDS", "20")))
    args = parser.parse_args()
    if os.getenv("MIFOUNDERS_WORKER_ENABLED", "").lower() != "true":
        raise SystemExit("Worker is disabled. Set MIFOUNDERS_WORKER_ENABLED=true on the worker service only.")
    worker_id = os.getenv("MIFOUNDERS_WORKER_ID", "").strip()
    if not worker_id:
        raise SystemExit("MIFOUNDERS_WORKER_ID is required.")
    if not 0.2 <= args.poll_seconds <= 60:
        raise SystemExit("--poll-seconds must be between 0.2 and 60.")
    if args.max_jobs < 0:
        raise SystemExit("--max-jobs cannot be negative.")
    if not 5 <= args.lease_seconds <= 900:
        raise SystemExit("--lease-seconds must be between 5 and 900.")
    if not 1 <= args.heartbeat_seconds <= min(60, args.lease_seconds / 3):
        raise SystemExit("--heartbeat-seconds must be 1..min(60, lease-seconds/3).")

    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO").upper(),
                        format="%(asctime)s %(levelname)s %(name)s %(message)s")
    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)
    initialize()
    record_worker_heartbeat(worker_id=worker_id, status="idle", new_process=True)
    processed = 0
    next_maintenance_check = 0.0
    next_automation_check = 0.0
    while not _STOP:
        monotonic_now = time.monotonic()
        if monotonic_now >= next_automation_check:
            next_automation_check = monotonic_now + 5.0
            try:
                event_result = process_automation_events(worker_id=worker_id, limit=25)
                schedule_result = process_due_automation_schedules(worker_id=worker_id, limit=25)
                if event_result.get("processed") or schedule_result.get("runs_created"):
                    LOG.info("automation triggers processed events=%s scheduled_runs=%s",
                             event_result.get("processed", 0), schedule_result.get("runs_created", 0))
            except Exception:
                LOG.exception("automation trigger processing failed; pending events/schedules remain recoverable")
        if monotonic_now >= next_maintenance_check:
            next_maintenance_check = monotonic_now + 60.0
            try:
                maintenance = run_scheduled_retention()
                if maintenance.get("ran"):
                    LOG.info("daily retention completed workspaces=%s removed=%s",
                             maintenance.get("workspace_count", 0),
                             maintenance.get("removed", {}))
            except Exception:
                LOG.exception("scheduled ephemeral retention failed; lease will expire or be released")
        worked = run_once(worker_id=worker_id, lease_seconds=args.lease_seconds,
                          heartbeat_interval=args.heartbeat_seconds)
        if worked:
            processed += 1
        elif args.once:
            break
        else:
            time.sleep(args.poll_seconds)
        if args.max_jobs and processed >= args.max_jobs:
            break
    record_worker_heartbeat(worker_id=worker_id, status="stopped")
    LOG.info("worker stopped processed=%s", processed)


if __name__ == "__main__":
    main()
