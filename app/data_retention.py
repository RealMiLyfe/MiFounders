"""Bounded cleanup for expired ephemeral MiFounders records.

Business records, financial ledgers, agent job history, and audit events are
intentionally outside this cleanup. Their deletion requires a separate,
explicit retention and legal-hold policy.
"""
from datetime import datetime, timedelta, timezone

from .db import connect


def run_ephemeral_retention(*, now=None):
    stamp = now or datetime.now(timezone.utc).isoformat()
    cutoff = (datetime.fromisoformat(stamp.replace("Z", "+00:00")) -
              timedelta(days=30)).isoformat()
    usage_cutoff = (datetime.fromisoformat(stamp.replace("Z", "+00:00")) -
                    timedelta(days=90)).date().isoformat()
    removed = {}
    with connect() as conn:
        cur = conn.execute("DELETE FROM sessions WHERE expires_at <= ?", (stamp,))
        removed["expired_sessions"] = max(cur.rowcount, 0)
        cur = conn.execute(
            "DELETE FROM email_action_tokens WHERE expires_at <= ? OR "
            "(consumed_at IS NOT NULL AND consumed_at <= ?)",
            (stamp, cutoff),
        )
        removed["expired_or_old_consumed_email_tokens"] = max(cur.rowcount, 0)
        cur = conn.execute(
            "DELETE FROM planning_previews WHERE status IN ('draft','expired') "
            "AND expires_at <= ? AND created_at <= ? "
            "AND NOT EXISTS (SELECT 1 FROM workflow_runs r WHERE r.source_preview_id=planning_previews.id)",
            (stamp, cutoff),
        )
        removed["expired_uncommitted_planning_previews"] = max(cur.rowcount, 0)
        cur = conn.execute("DELETE FROM auth_rate_limits WHERE window_start <= ?", (cutoff,))
        removed["stale_auth_rate_limit_fingerprints"] = max(cur.rowcount, 0)
        cur = conn.execute("DELETE FROM ai_planning_usage WHERE utc_day < ?", (usage_cutoff,))
        removed["old_ai_planning_usage_counters"] = max(cur.rowcount, 0)
    return {
        "removed": removed,
        "policy": {
            "expired_sessions": "purge after expiry",
            "email_action_tokens": "purge after expiry; consumed tokens after 30 days",
            "uncommitted_planning_previews": "purge 30 days after expiry",
            "auth_rate_limit_fingerprints": "purge after 30 days",
            "ai_planning_usage_counters": "retain 90 days",
            "audit_and_financial_records": "not deleted by this job",
        },
    }
