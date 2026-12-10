"""FIN-3: source-attributed, expiring AI credit lots and metered reservations."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone


class CreditError(ValueError):
    pass


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _uid() -> str:
    return str(uuid.uuid4())


def _validate_units(value: int, label: str) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise CreditError(f"{label} must be a non-negative integer micro-USD amount")


def _ensure_account(conn, workspace_id: str, user_id: str) -> dict:
    account = conn.execute("SELECT id,balance_units FROM ai_credit_accounts WHERE workspace_id=? AND user_id=?",
                           (workspace_id, user_id)).fetchone()
    if not account:
        account_id = _uid()
        conn.execute("INSERT INTO ai_credit_accounts(id,workspace_id,user_id,balance_units,updated_at) VALUES(?,?,?,0,?)",
                     (account_id, workspace_id, user_id, _now()))
        account = conn.execute("SELECT id,balance_units FROM ai_credit_accounts WHERE id=?", (account_id,)).fetchone()
    if getattr(conn, "is_postgres", False):
        account = conn.execute("SELECT id,balance_units FROM ai_credit_accounts WHERE id=? FOR UPDATE",
                               (account["id"],)).fetchone()
    return dict(account)


def _lot_event(conn, *, lot_id, workspace_id, user_id, event_type, units, balance, source_id, idempotency_key):
    if units <= 0:
        return
    conn.execute(
        "INSERT INTO ai_credit_lot_events(id,lot_id,workspace_id,user_id,event_type,units,balance_after,source_id,idempotency_key,created_at) "
        "VALUES(?,?,?,?,?,?,?,?,?,?) ON CONFLICT(workspace_id,user_id,idempotency_key) DO NOTHING",
        (_uid(), lot_id, workspace_id, user_id, event_type, units, balance, source_id, idempotency_key, _now()),
    )


def expire_credit_lots(conn, *, workspace_id: str, user_id: str) -> int:
    """Expire unreserved lot balances before exposing or spending the aggregate balance."""
    stamp = _now()
    account = _ensure_account(conn, workspace_id, user_id)
    rows = conn.execute(
        "SELECT * FROM ai_credit_lots WHERE workspace_id=? AND user_id=? AND remaining_units>0 "
        "AND expires_at IS NOT NULL AND expires_at<=? ORDER BY expires_at,created_at,id",
        (workspace_id, user_id, stamp),
    ).fetchall()
    expired = 0
    for lot in rows:
        units = int(lot["remaining_units"])
        changed = conn.execute("UPDATE ai_credit_lots SET remaining_units=0 WHERE id=? AND remaining_units=?",
                               (lot["id"], units))
        if changed.rowcount != 1:
            raise CreditError("Credit lot changed concurrently; retry the transaction")
        debit = conn.execute("UPDATE ai_credit_accounts SET balance_units=balance_units-?,updated_at=? "
                             "WHERE id=? AND balance_units>=?", (units, stamp, account["id"], units))
        if debit.rowcount != 1:
            raise CreditError("Credit account does not reconcile to its available lots")
        balance = int(conn.execute("SELECT balance_units FROM ai_credit_accounts WHERE id=?", (account["id"],)).fetchone()["balance_units"])
        _lot_event(conn, lot_id=lot["id"], workspace_id=workspace_id, user_id=user_id,
                   event_type="expire", units=units, balance=balance, source_id=lot["source_id"],
                   idempotency_key=f"expire:{lot['id']}")
        expired += units
    return expired


def grant_credit_lot(conn, *, workspace_id: str, user_id: str, source_type: str, source_id: str,
                     units: int, expires_at: str | None = None) -> dict:
    _validate_units(units, "Credit grant")
    if units <= 0 or source_type not in {"purchase", "subscription_allowance", "manual"}:
        raise CreditError("Credit grant source or amount is invalid")
    if not source_id or len(source_id) > 240:
        raise CreditError("Credit grant source ID is required and bounded")
    if expires_at is not None:
        try:
            parsed = datetime.fromisoformat(expires_at.replace("Z", "+00:00"))
            if parsed.tzinfo is None:
                raise ValueError
            expires_at = parsed.astimezone(timezone.utc).isoformat()
        except (TypeError, ValueError):
            raise CreditError("Credit expiry must be an offset-aware ISO-8601 timestamp")
        if expires_at <= _now():
            raise CreditError("Cannot grant already-expired credits")
    account = _ensure_account(conn, workspace_id, user_id)
    existing = conn.execute(
        "SELECT id,granted_units,expires_at FROM ai_credit_lots WHERE workspace_id=? AND user_id=? AND source_type=? AND source_id=?",
        (workspace_id, user_id, source_type, source_id),
    ).fetchone()
    if existing:
        if int(existing["granted_units"]) != units or existing["expires_at"] != expires_at:
            raise CreditError("Credit grant source was already used with different terms")
        return {"lot_id": existing["id"], "idempotent": True}
    lot_id = _uid()
    stamp = _now()
    conn.execute(
        "INSERT INTO ai_credit_lots(id,workspace_id,user_id,source_type,source_id,granted_units,remaining_units,expires_at,created_at) "
        "VALUES(?,?,?,?,?,?,?,?,?)",
        (lot_id, workspace_id, user_id, source_type, source_id, units, units, expires_at, stamp),
    )
    conn.execute("UPDATE ai_credit_accounts SET balance_units=balance_units+?,updated_at=? WHERE id=?",
                 (units, stamp, account["id"]))
    balance = int(conn.execute("SELECT balance_units FROM ai_credit_accounts WHERE id=?", (account["id"],)).fetchone()["balance_units"])
    _lot_event(conn, lot_id=lot_id, workspace_id=workspace_id, user_id=user_id, event_type="grant",
               units=units, balance=balance, source_id=source_id, idempotency_key=f"grant:{source_type}:{source_id}")
    return {"lot_id": lot_id, "idempotent": False}


def revoke_purchase_credits(conn, *, workspace_id: str, user_id: str, order_id: str, units: int) -> int:
    """Reverse only still-available credits from the refunded purchase; never consume unrelated lots."""
    _validate_units(units, "Credit reversal")
    if units == 0:
        return 0
    account = _ensure_account(conn, workspace_id, user_id)
    lots = conn.execute(
        "SELECT * FROM ai_credit_lots WHERE workspace_id=? AND user_id=? AND source_type='purchase' AND source_id=? "
        "AND remaining_units>0 ORDER BY created_at,id",
        (workspace_id, user_id, order_id),
    ).fetchall()
    available = sum(int(row["remaining_units"]) for row in lots)
    if available < units:
        raise CreditError("Refunded purchase credits have already been spent, reserved, or are unavailable; manual reconciliation is required")
    remaining = units
    for lot in lots:
        take = min(remaining, int(lot["remaining_units"]))
        if not take:
            continue
        conn.execute("UPDATE ai_credit_lots SET remaining_units=remaining_units-? WHERE id=? AND remaining_units>=?",
                     (take, lot["id"], take))
        conn.execute("UPDATE ai_credit_accounts SET balance_units=balance_units-?,updated_at=? WHERE id=? AND balance_units>=?",
                     (take, _now(), account["id"], take))
        balance = int(conn.execute("SELECT balance_units FROM ai_credit_accounts WHERE id=?", (account["id"],)).fetchone()["balance_units"])
        _lot_event(conn, lot_id=lot["id"], workspace_id=workspace_id, user_id=user_id, event_type="refund_reversal",
                   units=take, balance=balance, source_id=order_id, idempotency_key=f"refund:{order_id}:{units}:{lot['id']}")
        remaining -= take
        if not remaining:
            break
    return units


def reserve_credits(conn, *, request_id: str, workspace_id: str, user_id: str, amount_micro_usd: int) -> str:
    _validate_units(amount_micro_usd, "AI credit reservation")
    existing = conn.execute("SELECT id,reserved_micro_usd,workspace_id,user_id FROM ai_credit_reservations WHERE request_id=?",
                             (request_id,)).fetchone()
    if existing:
        if (existing["reserved_micro_usd"], existing["workspace_id"], existing["user_id"]) != (amount_micro_usd, workspace_id, user_id):
            raise CreditError("AI request already has a different credit reservation")
        return existing["id"]
    expire_credit_lots(conn, workspace_id=workspace_id, user_id=user_id)
    account = _ensure_account(conn, workspace_id, user_id)
    lots = conn.execute(
        "SELECT * FROM ai_credit_lots WHERE workspace_id=? AND user_id=? AND remaining_units>0 "
        "AND (expires_at IS NULL OR expires_at>?) "
        "ORDER BY CASE WHEN expires_at IS NULL THEN 1 ELSE 0 END,expires_at,created_at,id",
        (workspace_id, user_id, _now()),
    ).fetchall()
    available = sum(int(row["remaining_units"]) for row in lots)
    if available < amount_micro_usd:
        raise CreditError("Insufficient prepaid AI credit balance")
    reservation_id = _uid()
    stamp = _now()
    conn.execute(
        "INSERT INTO ai_credit_reservations(id,request_id,workspace_id,user_id,reserved_micro_usd,status,created_at) "
        "VALUES(?,?,?,?,?,'reserved',?)",
        (reservation_id, request_id, workspace_id, user_id, amount_micro_usd, stamp),
    )
    remaining = amount_micro_usd
    for lot in lots:
        take = min(remaining, int(lot["remaining_units"]))
        if not take:
            continue
        changed = conn.execute("UPDATE ai_credit_lots SET remaining_units=remaining_units-? WHERE id=? AND remaining_units>=?",
                               (take, lot["id"], take))
        if changed.rowcount != 1:
            raise CreditError("Credit lot changed concurrently; retry the transaction")
        conn.execute(
            "INSERT INTO ai_credit_reservation_lot_allocations(id,reservation_id,lot_id,allocated_units,allocation_order,created_at) VALUES(?,?,?,?,?,?)",
            (_uid(), reservation_id, lot["id"], take, amount_micro_usd - remaining, stamp),
        )
        remaining -= take
        if not remaining:
            break
    changed = conn.execute("UPDATE ai_credit_accounts SET balance_units=balance_units-?,updated_at=? WHERE id=? AND balance_units>=?",
                           (amount_micro_usd, stamp, account["id"], amount_micro_usd))
    if changed.rowcount != 1:
        raise CreditError("Credit account does not reconcile to its available lots")
    balance = int(conn.execute("SELECT balance_units FROM ai_credit_accounts WHERE id=?", (account["id"],)).fetchone()["balance_units"])
    conn.execute(
        "INSERT INTO ai_credit_reservation_events(id,reservation_id,request_id,workspace_id,user_id,event_type,units_micro_usd,available_balance_after_micro_usd,created_at) "
        "VALUES(?,?,?,?,?,'reserved',?,?,?)",
        (_uid(), reservation_id, request_id, workspace_id, user_id, amount_micro_usd, balance, stamp),
    )
    for allocation in conn.execute("SELECT a.*,l.source_id FROM ai_credit_reservation_lot_allocations a JOIN ai_credit_lots l ON l.id=a.lot_id WHERE a.reservation_id=?",
                                   (reservation_id,)).fetchall():
        _lot_event(conn, lot_id=allocation["lot_id"], workspace_id=workspace_id, user_id=user_id,
                   event_type="reserve", units=int(allocation["allocated_units"]), balance=balance,
                   source_id=allocation["source_id"], idempotency_key=f"reserve:{request_id}:{allocation['lot_id']}")
    return reservation_id


def capture_credits(conn, *, request_id: str, actual_micro_usd: int) -> dict:
    _validate_units(actual_micro_usd, "Captured AI usage")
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
    allocations = conn.execute(
        "SELECT a.*,l.expires_at,l.source_id FROM ai_credit_reservation_lot_allocations a "
        "JOIN ai_credit_lots l ON l.id=a.lot_id WHERE a.reservation_id=? ORDER BY a.allocation_order",
        (reservation["id"],),
    ).fetchall()
    release = reservation["reserved_micro_usd"] - actual_micro_usd
    account = _ensure_account(conn, reservation["workspace_id"], reservation["user_id"])
    stamp = _now()
    if allocations:
        remaining_capture = actual_micro_usd
        returned = 0
        lot_events = []
        for allocation in allocations:
            allocated = int(allocation["allocated_units"])
            captured = min(allocated, remaining_capture)
            remaining_capture -= captured
            unspent = allocated - captured
            can_release = unspent if allocation["expires_at"] is None or allocation["expires_at"] > stamp else 0
            if can_release:
                conn.execute("UPDATE ai_credit_lots SET remaining_units=remaining_units+? WHERE id=?",
                             (can_release, allocation["lot_id"]))
                returned += can_release
            conn.execute("UPDATE ai_credit_reservation_lot_allocations SET captured_units=?,released_units=? WHERE id=?",
                         (captured, can_release, allocation["id"]))
            if captured:
                lot_events.append((allocation, "capture", captured, f"capture:{request_id}:{allocation['lot_id']}"))
            if can_release:
                lot_events.append((allocation, "release", can_release, f"release:{request_id}:{allocation['lot_id']}"))
            if unspent > can_release:
                lot_events.append((allocation, "expire", unspent - can_release, f"expire-held:{request_id}:{allocation['lot_id']}"))
        if remaining_capture:
            raise CreditError("Reservation allocations do not cover settled usage")
        if returned:
            conn.execute("UPDATE ai_credit_accounts SET balance_units=balance_units+?,updated_at=? WHERE id=?",
                         (returned, stamp, account["id"]))
        released = returned
    else:
        # Backward compatibility for reservations created before source-lot migration.
        if release:
            legacy_lot_id = _uid()
            legacy_source = "pre-lot-reservation-release:" + request_id
            conn.execute(
                "INSERT INTO ai_credit_lots(id,workspace_id,user_id,source_type,source_id,granted_units,remaining_units,expires_at,created_at) "
                "VALUES(?,?,?,'legacy',?,?,?,NULL,?)",
                (legacy_lot_id, reservation["workspace_id"], reservation["user_id"], legacy_source, release, release, stamp),
            )
            conn.execute("UPDATE ai_credit_accounts SET balance_units=balance_units+?,updated_at=? WHERE id=?",
                         (release, stamp, account["id"]))
            balance_after_release = int(conn.execute("SELECT balance_units FROM ai_credit_accounts WHERE id=?", (account["id"],)).fetchone()["balance_units"])
            _lot_event(conn, lot_id=legacy_lot_id, workspace_id=reservation["workspace_id"], user_id=reservation["user_id"],
                       event_type="release", units=release, balance=balance_after_release, source_id=legacy_source,
                       idempotency_key="legacy-release:" + request_id)
        released = release
    balance = int(conn.execute("SELECT balance_units FROM ai_credit_accounts WHERE id=?", (account["id"],)).fetchone()["balance_units"])
    if allocations:
        for allocation, event_type, units, key in lot_events:
            _lot_event(conn, lot_id=allocation["lot_id"], workspace_id=reservation["workspace_id"],
                       user_id=reservation["user_id"], event_type=event_type, units=units,
                       balance=balance, source_id=allocation["source_id"], idempotency_key=key)
    conn.execute("UPDATE ai_credit_reservations SET captured_micro_usd=?,released_micro_usd=?,status='captured',settled_at=? WHERE id=? AND status='reserved'",
                 (actual_micro_usd, released, stamp, reservation["id"]))
    if actual_micro_usd:
        conn.execute(
            "INSERT INTO ai_credit_events(id,workspace_id,user_id,event_type,units,balance_after,order_id,idempotency_key,created_at) "
            "VALUES(?,?,?,'usage_capture',?,?,NULL,?,?)",
            (_uid(), reservation["workspace_id"], reservation["user_id"], actual_micro_usd, balance, "ai-credit-capture:" + request_id, stamp),
        )
    conn.execute(
        "INSERT INTO ai_credit_reservation_events(id,reservation_id,request_id,workspace_id,user_id,event_type,units_micro_usd,available_balance_after_micro_usd,created_at) "
        "VALUES(?,?,?,?,?,'captured',?,?,?)",
        (_uid(), reservation["id"], request_id, reservation["workspace_id"], reservation["user_id"], actual_micro_usd, balance, stamp),
    )
    if released:
        conn.execute(
            "INSERT INTO ai_credit_reservation_events(id,reservation_id,request_id,workspace_id,user_id,event_type,units_micro_usd,available_balance_after_micro_usd,created_at) "
            "VALUES(?,?,?,?,?,'released',?,?,?)",
            (_uid(), reservation["id"], request_id, reservation["workspace_id"], reservation["user_id"], released, balance, stamp),
        )
    return {"captured_micro_usd": actual_micro_usd, "released_micro_usd": released, "idempotent": False}


def hold_credits(conn, *, request_id: str, reason: str = "provider_outcome_uncertain") -> None:
    reservation = conn.execute("SELECT * FROM ai_credit_reservations WHERE request_id=?", (request_id,)).fetchone()
    if not reservation or reservation["status"] != "reserved":
        return
    stamp = _now()
    conn.execute("UPDATE ai_credit_reservations SET status='unreconciled',settled_at=? WHERE id=? AND status='reserved'",
                 (stamp, reservation["id"]))
    account = conn.execute("SELECT balance_units FROM ai_credit_accounts WHERE workspace_id=? AND user_id=?",
                           (reservation["workspace_id"], reservation["user_id"])).fetchone()
    balance = int(account["balance_units"] or 0) if account else 0
    conn.execute(
        "INSERT INTO ai_credit_reservation_events(id,reservation_id,request_id,workspace_id,user_id,event_type,units_micro_usd,available_balance_after_micro_usd,created_at) "
        "VALUES(?,?,?,?,?,'held',?,?,?) ON CONFLICT(request_id,event_type) DO NOTHING",
        (_uid(), reservation["id"], request_id, reservation["workspace_id"], reservation["user_id"],
         reservation["reserved_micro_usd"], balance, stamp),
    )
