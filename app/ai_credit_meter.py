"""FIN-3: reserve and capture prepaid AI credits in integer micro-USD units."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone


class CreditError(ValueError):
    pass


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _uid() -> str:
    return str(uuid.uuid4())


def reserve_credits(conn, *, request_id: str, workspace_id: str, user_id: str, amount_micro_usd: int) -> str:
    if isinstance(amount_micro_usd, bool) or not isinstance(amount_micro_usd, int) or amount_micro_usd < 0:
        raise CreditError("AI credit reservation must be a non-negative integer micro-USD amount")
    existing = conn.execute("SELECT id,reserved_micro_usd,workspace_id,user_id FROM ai_credit_reservations WHERE request_id=?", (request_id,)).fetchone()
    if existing:
        if (existing["reserved_micro_usd"], existing["workspace_id"], existing["user_id"]) != (amount_micro_usd, workspace_id, user_id):
            raise CreditError("AI request already has a different credit reservation")
        return existing["id"]
    account = conn.execute("SELECT id,balance_units FROM ai_credit_accounts WHERE workspace_id=? AND user_id=?", (workspace_id, user_id)).fetchone()
    if not account:
        raise CreditError("Prepaid AI credits are required before model dispatch")
    if getattr(conn, "is_postgres", False):
        account = conn.execute("SELECT id,balance_units FROM ai_credit_accounts WHERE workspace_id=? AND user_id=? FOR UPDATE", (workspace_id, user_id)).fetchone()
    changed = conn.execute(
        "UPDATE ai_credit_accounts SET balance_units=balance_units-?,updated_at=? WHERE id=? AND balance_units>=?",
        (amount_micro_usd, _now(), account["id"], amount_micro_usd),
    )
    if changed.rowcount != 1:
        raise CreditError("Insufficient prepaid AI credit balance")
    balance = conn.execute("SELECT balance_units FROM ai_credit_accounts WHERE id=?", (account["id"],)).fetchone()["balance_units"]
    reservation_id = _uid()
    stamp = _now()
    conn.execute(
        "INSERT INTO ai_credit_reservations(id,request_id,workspace_id,user_id,reserved_micro_usd,status,created_at) VALUES(?,?,?,?,?,'reserved',?)",
        (reservation_id, request_id, workspace_id, user_id, amount_micro_usd, stamp),
    )
    conn.execute(
        "INSERT INTO ai_credit_reservation_events(id,reservation_id,request_id,workspace_id,user_id,event_type,units_micro_usd,available_balance_after_micro_usd,created_at) VALUES(?,?,?,?,?,'reserved',?,?,?)",
        (_uid(), reservation_id, request_id, workspace_id, user_id, amount_micro_usd, balance, stamp),
    )
    return reservation_id


def capture_credits(conn, *, request_id: str, actual_micro_usd: int) -> dict:
    if isinstance(actual_micro_usd, bool) or not isinstance(actual_micro_usd, int) or actual_micro_usd < 0:
        raise CreditError("Captured AI credit usage must be a non-negative integer micro-USD amount")
    reservation = conn.execute("SELECT * FROM ai_credit_reservations WHERE request_id=?", (request_id,)).fetchone()
    if not reservation:
        raise CreditError("AI credit reservation not found")
    if reservation["status"] == "captured":
        if reservation["captured_micro_usd"] != actual_micro_usd:
            raise CreditError("AI credit request was already captured at a different amount")
        return {"captured_micro_usd": actual_micro_usd, "released_micro_usd": reservation["released_micro_usd"], "idempotent": True}
    if reservation["status"] != "reserved":
        raise CreditError("AI credit reservation is held for manual reconciliation")
    if actual_micro_usd > reservation["reserved_micro_usd"]:
        raise CreditError("Actual AI usage exceeds reserved prepaid credits")
    release = reservation["reserved_micro_usd"] - actual_micro_usd
    account = conn.execute("SELECT id,balance_units FROM ai_credit_accounts WHERE workspace_id=? AND user_id=?", (reservation["workspace_id"], reservation["user_id"])).fetchone()
    if not account:
        raise CreditError("Prepaid AI credit account is unavailable")
    if release:
        conn.execute("UPDATE ai_credit_accounts SET balance_units=balance_units+?,updated_at=? WHERE id=?", (release, _now(), account["id"]))
    balance = conn.execute("SELECT balance_units FROM ai_credit_accounts WHERE id=?", (account["id"],)).fetchone()["balance_units"]
    stamp = _now()
    conn.execute("UPDATE ai_credit_reservations SET captured_micro_usd=?,released_micro_usd=?,status='captured',settled_at=? WHERE id=? AND status='reserved'",
                 (actual_micro_usd, release, stamp, reservation["id"]))
    if actual_micro_usd:
        conn.execute(
            "INSERT INTO ai_credit_events(id,workspace_id,user_id,event_type,units,balance_after,order_id,idempotency_key,created_at) VALUES(?,?,?,'usage_capture',?,?,NULL,?,?)",
            (_uid(), reservation["workspace_id"], reservation["user_id"], actual_micro_usd, balance, "ai-credit-capture:" + request_id, stamp),
        )
    conn.execute(
        "INSERT INTO ai_credit_reservation_events(id,reservation_id,request_id,workspace_id,user_id,event_type,units_micro_usd,available_balance_after_micro_usd,created_at) VALUES(?,?,?,?,?,'captured',?,?,?)",
        (_uid(), reservation["id"], request_id, reservation["workspace_id"], reservation["user_id"], actual_micro_usd, balance, stamp),
    )
    if release:
        conn.execute(
            "INSERT INTO ai_credit_reservation_events(id,reservation_id,request_id,workspace_id,user_id,event_type,units_micro_usd,available_balance_after_micro_usd,created_at) VALUES(?,?,?,?,?,'released',?,?,?)",
            (_uid(), reservation["id"], request_id, reservation["workspace_id"], reservation["user_id"], release, balance, stamp),
        )
    return {"captured_micro_usd": actual_micro_usd, "released_micro_usd": release, "idempotent": False}


def hold_credits(conn, *, request_id: str, reason: str = "provider_outcome_uncertain") -> None:
    reservation = conn.execute("SELECT * FROM ai_credit_reservations WHERE request_id=?", (request_id,)).fetchone()
    if not reservation or reservation["status"] != "reserved":
        return
    stamp = _now()
    conn.execute("UPDATE ai_credit_reservations SET status='unreconciled',settled_at=? WHERE id=? AND status='reserved'", (stamp, reservation["id"]))
    account = conn.execute("SELECT balance_units FROM ai_credit_accounts WHERE workspace_id=? AND user_id=?", (reservation["workspace_id"], reservation["user_id"])).fetchone()
    balance = int(account["balance_units"] or 0) if account else 0
    conn.execute(
        "INSERT INTO ai_credit_reservation_events(id,reservation_id,request_id,workspace_id,user_id,event_type,units_micro_usd,available_balance_after_micro_usd,created_at) VALUES(?,?,?,?,?,'held',?,?,?) ON CONFLICT(request_id,event_type) DO NOTHING",
        (_uid(), reservation["id"], request_id, reservation["workspace_id"], reservation["user_id"], reservation["reserved_micro_usd"], balance, stamp),
    )
