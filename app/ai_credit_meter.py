"""FIN-3: source-aware prepaid AI credits in integer micro-USD units."""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone


class CreditError(ValueError):
    pass


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _uid() -> str:
    return str(uuid.uuid4())


def _parse_utc_timestamp(value: str, label: str) -> datetime:
    if not isinstance(value, str) or not value:
        raise CreditError(f"{label} must be an offset-aware ISO-8601 timestamp")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise ValueError
        return parsed.astimezone(timezone.utc)
    except (TypeError, ValueError):
        raise CreditError(f"{label} must be an offset-aware ISO-8601 timestamp")


def _available_credit_lots(conn, *, workspace_id: str, user_id: str, at: str):
    cutoff = _parse_utc_timestamp(at, "Credit expiry cutoff")
    rows = conn.execute(
        "SELECT * FROM ai_credit_lots WHERE workspace_id=? AND user_id=? "
        "AND status='active' AND remaining_units>0 ORDER BY created_at,id",
        (workspace_id, user_id),
    ).fetchall()
    available = []
    for lot in rows:
        expiry = _parse_utc_timestamp(lot["expires_at"], "Credit lot expiry") if lot["expires_at"] else None
        if expiry is None or expiry > cutoff:
            available.append(lot)
    available.sort(key=lambda lot: (
        lot["expires_at"] is None,
        _parse_utc_timestamp(lot["expires_at"], "Credit lot expiry")
        if lot["expires_at"] else datetime.max.replace(tzinfo=timezone.utc),
        lot["created_at"], lot["id"],
    ))
    return available


def _lot_event(conn, lot, event_type: str, units: int, idempotency_key: str, details=None):
    conn.execute(
        "INSERT INTO ai_credit_lot_events(id,lot_id,workspace_id,user_id,event_type,units,idempotency_key,details_json,created_at) VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(idempotency_key) DO NOTHING",
        (_uid(), lot["id"], lot["workspace_id"], lot["user_id"], event_type, units,
         idempotency_key, json.dumps(details or {}, separators=(",", ":")), _now()),
    )


def expire_credit_lots(conn, *, workspace_id: str | None = None, user_id: str | None = None, at: str | None = None) -> int:
    """Expire only unreserved units; reserved units stay held and are never reissued after expiry."""
    stamp = at or _now()
    cutoff = _parse_utc_timestamp(stamp, "Credit expiry cutoff")
    clauses = ["status='active'", "expires_at IS NOT NULL"]
    params = []
    if workspace_id:
        clauses.append("workspace_id=?"); params.append(workspace_id)
    if user_id:
        clauses.append("user_id=?"); params.append(user_id)
    if getattr(conn, "is_postgres", False):
        # Lock aggregate accounts before lots, matching every other credit mutation.
        account_clauses = []
        account_params = []
        if workspace_id:
            account_clauses.append("workspace_id=?")
            account_params.append(workspace_id)
        if user_id:
            account_clauses.append("user_id=?")
            account_params.append(user_id)
        account_query = "SELECT id FROM ai_credit_accounts"
        if account_clauses:
            account_query += " WHERE " + " AND ".join(account_clauses)
        account_query += " ORDER BY workspace_id,user_id,id FOR UPDATE"
        conn.execute(account_query, tuple(account_params)).fetchall()

    query = "SELECT * FROM ai_credit_lots WHERE " + " AND ".join(clauses) + " ORDER BY created_at,id"
    if getattr(conn, "is_postgres", False):
        query += " FOR UPDATE"
    lots = conn.execute(query, tuple(params)).fetchall()
    expired = 0
    for lot in lots:
        expiry = _parse_utc_timestamp(lot["expires_at"], "Credit lot expiry")
        if expiry > cutoff:
            continue
        units = int(lot["remaining_units"])
        changed_lot = conn.execute(
            "UPDATE ai_credit_lots SET remaining_units=0,status='expired',updated_at=? "
            "WHERE id=? AND status='active' AND expires_at=?",
            (stamp, lot["id"], lot["expires_at"]),
        )
        if changed_lot.rowcount != 1:
            continue
        if units:
            changed = conn.execute(
                "UPDATE ai_credit_accounts SET balance_units=balance_units-?,updated_at=? WHERE workspace_id=? AND user_id=? AND balance_units>=?",
                (units, stamp, lot["workspace_id"], lot["user_id"], units),
            )
            if changed.rowcount != 1:
                raise CreditError("AI credit lot expiry would make the account balance inconsistent")
            expired += units
        _lot_event(conn, lot, "expire", units, "credit-lot-expire:" + lot["id"], {"expires_at": lot["expires_at"]})
    return expired

def grant_credit_lot(conn, *, workspace_id: str, user_id: str, units: int, source_type: str,
                     source_id: str | None, idempotency_key: str, expires_at: str | None = None,
                     source_order_id: str | None = None, source_period_start: str | None = None) -> str:
    if isinstance(units, bool) or not isinstance(units, int) or units <= 0:
        raise CreditError("AI credit grant must be a positive integer micro-USD amount")
    if source_type not in {"purchase", "subscription_allowance", "manual", "legacy"}:
        raise CreditError("Unsupported AI credit lot source")
    if not idempotency_key or len(idempotency_key) > 200:
        raise CreditError("AI credit grant requires a bounded idempotency key")
    stamp = _now()
    if source_type == "purchase" and source_order_id is None:
        source_order_id = source_id
    if expires_at:
        expiry = _parse_utc_timestamp(expires_at, "AI credit grant expiry")
        if expiry <= _parse_utc_timestamp(stamp, "Current time"):
            raise CreditError("AI credit grant expiry must be in the future")
        expires_at = expiry.isoformat()
    existing = conn.execute("SELECT id,workspace_id,user_id,source_type,source_id,source_order_id,source_period_start,granted_units,expires_at FROM ai_credit_lots WHERE idempotency_key=?", (idempotency_key,)).fetchone()
    if existing:
        expected=(workspace_id,user_id,source_type,source_id,source_order_id,source_period_start,units,expires_at)
        actual=(existing["workspace_id"],existing["user_id"],existing["source_type"],existing["source_id"],existing["source_order_id"],existing["source_period_start"],existing["granted_units"],existing["expires_at"])
        if actual != expected:
            raise CreditError("AI credit grant idempotency key was reused with different terms")
        return existing["id"]
    account = conn.execute("SELECT id,balance_units FROM ai_credit_accounts WHERE workspace_id=? AND user_id=?",
                           (workspace_id, user_id)).fetchone()
    if not account:
        account_id = _uid()
        conn.execute("INSERT INTO ai_credit_accounts(id,workspace_id,user_id,balance_units,updated_at) VALUES(?,?,?,0,?)",
                     (account_id, workspace_id, user_id, stamp))
        account = {"id": account_id, "balance_units": 0}
    if getattr(conn, "is_postgres", False):
        account = conn.execute("SELECT id,balance_units FROM ai_credit_accounts WHERE id=? FOR UPDATE", (account["id"],)).fetchone()
    lot_id = _uid()
    conn.execute("UPDATE ai_credit_accounts SET balance_units=balance_units+?,updated_at=? WHERE id=?",
                 (units, stamp, account["id"]))
    conn.execute(
        "INSERT INTO ai_credit_lots(id,workspace_id,user_id,source_type,source_id,source_order_id,source_period_start,idempotency_key,granted_units,remaining_units,expires_at,status,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,'active',?,?)",
        (lot_id, workspace_id, user_id, source_type, source_id, source_order_id, source_period_start, idempotency_key, units, units, expires_at, stamp, stamp),
    )
    order_id = source_id if source_type == "purchase" else None
    conn.execute(
        "INSERT INTO ai_credit_events(id,workspace_id,user_id,event_type,units,balance_after,order_id,idempotency_key,created_at) VALUES(?,?,?,'purchase_grant',?,?,?,?,?)",
        (_uid(), workspace_id, user_id, units,
         int(account["balance_units"] or 0) + units, order_id, idempotency_key, stamp),
    )
    lot = {"id": lot_id, "workspace_id": workspace_id, "user_id": user_id}
    _lot_event(conn, lot, "grant", units, "credit-lot-grant:" + idempotency_key,
               {"source_type": source_type, "source_id": source_id, "expires_at": expires_at})
    return lot_id


def reverse_purchased_credit_lots(conn, *, workspace_id: str, user_id: str, order_id: str,
                                  units: int, idempotency_key: str) -> int:
    """Reverse unspent source credits. On a shortfall, freeze that source lot pending review."""
    if units <= 0:
        return 0
    account = conn.execute("SELECT id,balance_units FROM ai_credit_accounts WHERE workspace_id=? AND user_id=?",
                           (workspace_id, user_id)).fetchone()
    if not account:
        return 0
    if getattr(conn, "is_postgres", False):
        account = conn.execute("SELECT id,balance_units FROM ai_credit_accounts WHERE id=? FOR UPDATE",
                               (account["id"],)).fetchone()
    purchase_lots = conn.execute(
        "SELECT * FROM ai_credit_lots WHERE workspace_id=? AND user_id=? AND source_type='purchase' AND source_id=? ORDER BY created_at,id",
        (workspace_id, user_id, order_id),
    ).fetchall()
    source_lots = purchase_lots
    if not source_lots:
        source_lots = conn.execute(
            "SELECT * FROM ai_credit_lots WHERE workspace_id=? AND user_id=? AND source_type='legacy' ORDER BY created_at,id",
            (workspace_id, user_id),
        ).fetchall()
    active_lots = [lot for lot in source_lots if lot["status"] == "active" and int(lot["remaining_units"]) > 0]
    remaining = units
    deducted = 0
    stamp = _now()
    for lot in active_lots:
        take = min(int(lot["remaining_units"]), remaining)
        if not take:
            continue
        conn.execute("UPDATE ai_credit_lots SET remaining_units=remaining_units-?,status=CASE WHEN remaining_units-?=0 THEN 'revoked' ELSE status END,updated_at=? WHERE id=? AND remaining_units>=?",
                     (take, take, stamp, lot["id"], take))
        _lot_event(conn, lot, "refund_reversal", take, "credit-lot-refund:" + idempotency_key + ":" + lot["id"],
                   {"order_id": order_id})
        deducted += take
        remaining -= take
        if not remaining:
            break

    # If a refund exceeds the available, unreserved source balance, freeze all
    # remaining units in that source. This prevents a later worker release from
    # restoring credits after a refund; the order is sent to manual reconciliation.
    held = 0
    if remaining:
        fresh = conn.execute(
            "SELECT * FROM ai_credit_lots WHERE workspace_id=? AND user_id=? AND status='active' AND source_type=? AND source_id=? ORDER BY created_at,id",
            (workspace_id, user_id, "purchase", order_id),
        ).fetchall() if purchase_lots else conn.execute(
            "SELECT * FROM ai_credit_lots WHERE workspace_id=? AND user_id=? AND status='active' AND source_type='legacy' ORDER BY created_at,id",
            (workspace_id, user_id),
        ).fetchall()
        for lot in fresh:
            available = int(lot["remaining_units"])
            held += available
            conn.execute("UPDATE ai_credit_lots SET remaining_units=0,status='revoked',updated_at=? WHERE id=? AND status='active'",
                         (stamp, lot["id"]))
            _lot_event(conn, lot, "revoke", available,
                       "credit-lot-refund-hold:" + idempotency_key + ":" + lot["id"],
                       {"order_id": order_id, "reason": "refund_shortfall_manual_reconciliation"})
    total_debit = deducted + held
    if total_debit:
        changed = conn.execute(
            "UPDATE ai_credit_accounts SET balance_units=balance_units-?,updated_at=? WHERE workspace_id=? AND user_id=? AND balance_units>=?",
            (total_debit, stamp, workspace_id, user_id, total_debit),
        )
        if changed.rowcount != 1:
            raise CreditError("AI credit refund reversal would make the account balance inconsistent")
        balance = conn.execute("SELECT balance_units FROM ai_credit_accounts WHERE workspace_id=? AND user_id=?",
                               (workspace_id, user_id)).fetchone()["balance_units"]
        if deducted:
            conn.execute(
                "INSERT INTO ai_credit_events(id,workspace_id,user_id,event_type,units,balance_after,order_id,idempotency_key,created_at) VALUES(?,?,?,'refund_reversal',?,?,?,?,?)",
                (_uid(), workspace_id, user_id, deducted, balance, order_id, idempotency_key, stamp),
            )
        if held:
            conn.execute(
                "INSERT INTO ai_credit_events(id,workspace_id,user_id,event_type,units,balance_after,order_id,idempotency_key,created_at) VALUES(?,?,?,'manual_adjustment',?,?,?,?,?)",
                (_uid(), workspace_id, user_id, held, balance, order_id, idempotency_key + ":hold", stamp),
            )
    return deducted


def revoke_subscription_allowances(conn, *, workspace_id: str, user_id: str, membership_id: str, order_id: str) -> dict:
    if getattr(conn, "is_postgres", False):
        conn.execute("SELECT id FROM ai_credit_accounts WHERE workspace_id=? AND user_id=? FOR UPDATE",
                     (workspace_id, user_id)).fetchone()
    rows = conn.execute(
        "SELECT * FROM ai_credit_lots WHERE workspace_id=? AND user_id=? AND source_type='subscription_allowance' AND source_id=? AND source_order_id=? AND status='active' ORDER BY created_at,id",
        (workspace_id, user_id, membership_id, order_id),
    ).fetchall()
    available = sum(int(row["remaining_units"]) for row in rows)
    used_or_reserved = sum(max(0, int(row["granted_units"]) - int(row["remaining_units"])) for row in rows)
    stamp = _now()
    if available:
        changed = conn.execute(
            "UPDATE ai_credit_accounts SET balance_units=balance_units-?,updated_at=? WHERE workspace_id=? AND user_id=? AND balance_units>=?",
            (available, stamp, workspace_id, user_id, available),
        )
        if changed.rowcount != 1:
            raise CreditError("Subscription allowance reversal would make the account balance inconsistent")
    for lot in rows:
        conn.execute("UPDATE ai_credit_lots SET remaining_units=0,status='revoked',updated_at=? WHERE id=?",
                     (stamp, lot["id"]))
        _lot_event(conn, lot, "revoke", int(lot["remaining_units"]),
                   "credit-lot-revoke:" + membership_id + ":" + lot["id"])
    return {"revoked_units": available, "used_or_reserved_units": used_or_reserved}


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
    expire_credit_lots(conn, workspace_id=workspace_id, user_id=user_id)
    account = conn.execute("SELECT id,balance_units FROM ai_credit_accounts WHERE id=?", (account["id"],)).fetchone()
    stamp = _now()
    lots = _available_credit_lots(conn, workspace_id=workspace_id, user_id=user_id, at=stamp)
    available = sum(int(row["remaining_units"]) for row in lots)
    account_balance = int(account["balance_units"] or 0)
    if available < account_balance:
        # Compatibility bridge for balances created before the lot migration or
        # by legacy administrative adjustments. It is non-expiring and auditable.
        remainder = account_balance - available
        legacy_id = _uid()
        legacy_key = "legacy-remainder:" + legacy_id
        conn.execute(
            "INSERT INTO ai_credit_lots(id,workspace_id,user_id,source_type,source_id,source_order_id,source_period_start,idempotency_key,granted_units,remaining_units,expires_at,status,created_at,updated_at) VALUES(?,?,?,'legacy',?,NULL,NULL,?,?,?,NULL,'active',?,?)",
            (legacy_id, workspace_id, user_id, account["id"], legacy_key, remainder, remainder, stamp, stamp),
        )
        _lot_event(conn, {"id": legacy_id, "workspace_id": workspace_id, "user_id": user_id},
                   "grant", remainder, "credit-lot-grant:" + legacy_key,
                   {"source_type": "legacy", "source_id": account["id"]})
        lots = _available_credit_lots(conn, workspace_id=workspace_id, user_id=user_id, at=stamp)
        available = sum(int(row["remaining_units"]) for row in lots)
    if available < amount_micro_usd:
        raise CreditError("Insufficient prepaid AI credit balance")
    if available > account_balance:
        raise CreditError("AI credit lots exceed the aggregate account balance")
    changed = conn.execute(
        "UPDATE ai_credit_accounts SET balance_units=balance_units-?,updated_at=? WHERE id=? AND balance_units>=?",
        (amount_micro_usd, stamp, account["id"], amount_micro_usd),
    )
    if changed.rowcount != 1:
        raise CreditError("Insufficient prepaid AI credit balance")
    reservation_id = _uid()
    conn.execute(
        "INSERT INTO ai_credit_reservations(id,request_id,workspace_id,user_id,reserved_micro_usd,status,created_at) VALUES(?,?,?,?,?,'reserved',?)",
        (reservation_id, request_id, workspace_id, user_id, amount_micro_usd, stamp),
    )
    remaining = amount_micro_usd
    for lot in lots:
        take = min(int(lot["remaining_units"]), remaining)
        if not take:
            continue
        changed = conn.execute("UPDATE ai_credit_lots SET remaining_units=remaining_units-?,updated_at=? WHERE id=? AND remaining_units>=?",
                               (take, stamp, lot["id"], take))
        if changed.rowcount != 1:
            raise CreditError("AI credit lot changed during reservation")
        conn.execute(
            "INSERT INTO ai_credit_reservation_lot_allocations(id,reservation_id,lot_id,reserved_units,created_at) VALUES(?,?,?,?,?)",
            (_uid(), reservation_id, lot["id"], take, stamp),
        )
        _lot_event(conn, lot, "reserve", take, "credit-lot-reserve:" + request_id + ":" + lot["id"])
        remaining -= take
        if not remaining:
            break
    if remaining:
        raise CreditError("AI credit lot allocation did not cover the reservation")
    balance = conn.execute("SELECT balance_units FROM ai_credit_accounts WHERE id=?", (account["id"],)).fetchone()["balance_units"]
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
    stamp = _now()
    if getattr(conn, "is_postgres", False):
        conn.execute("SELECT id FROM ai_credit_accounts WHERE workspace_id=? AND user_id=? FOR UPDATE",
                     (reservation["workspace_id"], reservation["user_id"])).fetchone()
    expire_credit_lots(conn, workspace_id=reservation["workspace_id"], user_id=reservation["user_id"], at=stamp)
    allocations = conn.execute(
        "SELECT a.*,l.workspace_id,l.user_id,l.expires_at,l.status AS lot_status FROM ai_credit_reservation_lot_allocations a JOIN ai_credit_lots l ON l.id=a.lot_id WHERE a.reservation_id=? ORDER BY CASE WHEN l.expires_at IS NULL THEN 1 ELSE 0 END,l.expires_at,l.created_at,l.id",
        (reservation["id"],),
    ).fetchall()
    returned = 0
    if allocations:
        remaining_usage = actual_micro_usd
        released_total = 0
        for allocation in allocations:
            consumed = min(int(allocation["reserved_units"]), remaining_usage)
            release = int(allocation["reserved_units"]) - consumed
            remaining_usage -= consumed
            can_return = (allocation["lot_status"] == "active" and
                          (not allocation["expires_at"] or
                           _parse_utc_timestamp(allocation["expires_at"], "Credit lot expiry") >
                           _parse_utc_timestamp(stamp, "Settlement time")))
            lot = {"id": allocation["lot_id"], "workspace_id": allocation["workspace_id"], "user_id": allocation["user_id"]}
            if consumed:
                _lot_event(conn, lot, "capture", consumed, "credit-lot-capture:" + request_id + ":" + allocation["lot_id"])
            if release and can_return:
                conn.execute("UPDATE ai_credit_lots SET remaining_units=remaining_units+?,updated_at=? WHERE id=?",
                             (release, stamp, allocation["lot_id"]))
                returned += release
                _lot_event(conn, lot, "release", release, "credit-lot-release:" + request_id + ":" + allocation["lot_id"])
            elif release:
                event_type = "expire" if allocation["lot_status"] == "expired" or (allocation["expires_at"] and allocation["expires_at"] <= stamp) else "revoke"
                _lot_event(conn, lot, event_type, release, "credit-lot-unreturned-release:" + request_id + ":" + allocation["lot_id"],
                           {"reason": "expired_or_revoked_lot"})
            conn.execute("UPDATE ai_credit_reservation_lot_allocations SET consumed_units=?,released_units=? WHERE id=?",
                         (consumed, release, allocation["id"]))
            released_total += release
        if returned:
            conn.execute("UPDATE ai_credit_accounts SET balance_units=balance_units+?,updated_at=? WHERE workspace_id=? AND user_id=?",
                         (returned, stamp, reservation["workspace_id"], reservation["user_id"]))
        release = released_total
    else:
        # Compatibility for a reservation created before source-aware lot tracking.
        release = reservation["reserved_micro_usd"] - actual_micro_usd
        if release:
            conn.execute("UPDATE ai_credit_accounts SET balance_units=balance_units+?,updated_at=? WHERE workspace_id=? AND user_id=?",
                         (release, stamp, reservation["workspace_id"], reservation["user_id"]))
        returned = release
    account = conn.execute("SELECT id,balance_units FROM ai_credit_accounts WHERE workspace_id=? AND user_id=?",
                           (reservation["workspace_id"], reservation["user_id"])).fetchone()
    if not account:
        raise CreditError("Prepaid AI credit account is unavailable")
    balance = int(account["balance_units"] or 0)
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
