"""Cross-worker scheduler for daily, workspace-scoped ephemeral retention."""
from datetime import datetime, timedelta, timezone

from .db import connect, many
from .data_retention import run_ephemeral_retention


def run_scheduled_retention(*, now=None, lease_seconds=21600):
    """Run daily retention once across all worker replicas using a DB lease.

    The lease is claimed atomically in SQLite and PostgreSQL. A crashed worker
    releases the schedule after the bounded lease expires; the next worker can
    safely retry because each workspace cleanup is idempotent.
    """
    if isinstance(lease_seconds, bool) or not isinstance(lease_seconds, int) or not 60 <= lease_seconds <= 86400:
        raise ValueError("lease_seconds must be between 60 and 86400")
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    stamp = current.astimezone(timezone.utc).isoformat()
    due_before = (current.astimezone(timezone.utc) - timedelta(hours=24)).isoformat()
    lease_until = (current.astimezone(timezone.utc) + timedelta(seconds=lease_seconds)).isoformat()

    with connect() as conn:
        conn.execute(
            "INSERT INTO maintenance_leases(lease_key,lease_expires_at,last_completed_at,updated_at) "
            "VALUES(?,NULL,NULL,?) ON CONFLICT(lease_key) DO NOTHING",
            ("ephemeral-retention-daily", stamp),
        )
        claimed = conn.execute(
            "UPDATE maintenance_leases SET lease_expires_at=?,updated_at=? "
            "WHERE lease_key=? AND (lease_expires_at IS NULL OR lease_expires_at<=?) "
            "AND (last_completed_at IS NULL OR last_completed_at<=?)",
            (lease_until, stamp, "ephemeral-retention-daily", stamp, due_before),
        )
        if claimed.rowcount != 1:
            return {"ran": False, "reason": "not_due_or_already_claimed"}

    totals = {}
    try:
        with connect() as conn:
            workspace_ids = [row["id"] for row in many(conn, "SELECT id FROM workspaces ORDER BY id")]
        for workspace_id in workspace_ids:
            result = run_ephemeral_retention(workspace_id=workspace_id, now=stamp)
            for key, count in result["removed"].items():
                totals[key] = totals.get(key, 0) + count
    except Exception:
        with connect() as conn:
            conn.execute(
                "UPDATE maintenance_leases SET lease_expires_at=NULL,updated_at=? "
                "WHERE lease_key=? AND lease_expires_at=?",
                (datetime.now(timezone.utc).isoformat(), "ephemeral-retention-daily", lease_until),
            )
        raise

    with connect() as conn:
        conn.execute(
            "UPDATE maintenance_leases SET lease_expires_at=NULL,last_completed_at=?,updated_at=? "
            "WHERE lease_key=? AND lease_expires_at=?",
            (stamp, stamp, "ephemeral-retention-daily", lease_until),
        )
    return {"ran": True, "workspace_count": len(workspace_ids), "removed": totals}
