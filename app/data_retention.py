"""Workspace-scoped cleanup for expired ephemeral MiFounders records.

Business records, financial ledgers, agent job history, and audit events are
intentionally outside this cleanup. Authentication rate-limit fingerprints are
global and are deliberately not deleted by a workspace owner-triggered action.
"""
from datetime import datetime, timedelta, timezone

from .db import connect


def run_ephemeral_retention(*, workspace_id, now=None):
    if not workspace_id:
        raise ValueError("workspace_id is required")
    current = datetime.fromisoformat(
        (now or datetime.now(timezone.utc).isoformat()).replace("Z", "+00:00")
    )
    stamp = current.isoformat()
    cutoff = (current - timedelta(days=30)).isoformat()
    usage_cutoff = (current - timedelta(days=90)).date().isoformat()
    removed = {}
    with connect() as conn:
        hold = conn.execute(
            "SELECT id FROM workspace_retention_holds WHERE workspace_id=? "
            "AND released_at IS NULL AND starts_at<=? "
            "AND (ends_at IS NULL OR ends_at>?) ORDER BY starts_at LIMIT 1",
            (workspace_id, stamp, stamp),
        ).fetchone()
        if hold:
            return {
                "removed": {
                    "expired_sessions": 0,
                    "expired_or_old_consumed_email_tokens": 0,
                    "expired_uncommitted_planning_previews": 0,
                    "old_ai_planning_usage_counters": 0,
                },
                "held": True,
                "policy": {
                    "legal_hold": "active workspace retention hold; no records deleted",
                    "auth_rate_limit_fingerprints": "global; not deleted",
                    "audit_and_financial_records": "not deleted",
                },
            }
        workspace_users = (
            "SELECT m.user_id FROM memberships m "
            "JOIN workspaces w ON w.organization_id=m.organization_id "
            "WHERE w.id=?"
        )
        cur = conn.execute(
            "DELETE FROM sessions WHERE expires_at <= ? AND user_id IN (" +
            workspace_users + ")",
            (stamp, workspace_id),
        )
        removed["expired_sessions"] = max(cur.rowcount, 0)
        cur = conn.execute(
            "DELETE FROM email_action_tokens WHERE (expires_at <= ? OR "
            "(consumed_at IS NOT NULL AND consumed_at <= ?)) AND user_id IN (" +
            workspace_users + ")",
            (stamp, cutoff, workspace_id),
        )
        removed["expired_or_old_consumed_email_tokens"] = max(cur.rowcount, 0)
        cur = conn.execute(
            "DELETE FROM planning_previews WHERE workspace_id=? "
            "AND status IN ('draft','expired') AND expires_at <= ? AND created_at <= ? "
            "AND NOT EXISTS (SELECT 1 FROM workflow_runs r "
            "WHERE r.source_preview_id=planning_previews.id)",
            (workspace_id, stamp, cutoff),
        )
        removed["expired_uncommitted_planning_previews"] = max(cur.rowcount, 0)
        cur = conn.execute(
            "DELETE FROM ai_planning_usage WHERE workspace_id=? AND utc_day < ?",
            (workspace_id, usage_cutoff),
        )
        removed["old_ai_planning_usage_counters"] = max(cur.rowcount, 0)
    return {
        "removed": removed,
        "held": False,
        "policy": {
            "expired_sessions": "workspace-member sessions purged after expiry",
            "email_action_tokens": "workspace-member tokens purged after expiry; consumed tokens after 30 days",
            "uncommitted_planning_previews": "workspace previews purged 30 days after expiry",
            "ai_planning_usage_counters": "workspace counters retained 90 days",
            "auth_rate_limit_fingerprints": "global; not deleted by workspace owner action",
            "audit_and_financial_records": "not deleted by this job",
        },
    }
