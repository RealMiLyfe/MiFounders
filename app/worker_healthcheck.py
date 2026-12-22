"""Container health probe for the separate MiFounders worker process."""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
from app.db import connect, one


def healthy(worker_id: str, max_age_seconds: int = 60) -> bool:
    if not worker_id or not 1 <= max_age_seconds <= 600:
        return False
    try:
        with connect() as db:
            row = one(db, "SELECT status,last_seen_at FROM agent_worker_heartbeats WHERE worker_id=?", (worker_id,))
        if not row or row["status"] not in {"idle", "busy"}:
            return False
        seen = datetime.fromisoformat(row["last_seen_at"].replace("Z", "+00:00"))
        if seen.tzinfo is None:
            return False
        age = (datetime.now(timezone.utc) - seen.astimezone(timezone.utc)).total_seconds()
        return -5 <= age <= max_age_seconds
    except Exception:
        return False


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker-id", required=True)
    parser.add_argument("--max-age-seconds", type=int, default=60)
    args = parser.parse_args()
    if not healthy(args.worker_id, args.max_age_seconds):
        raise SystemExit(1)
    print("MiFounders worker heartbeat is fresh.")


if __name__ == "__main__":
    main()
