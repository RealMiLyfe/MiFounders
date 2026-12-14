"""FIN-4: recognize ad, marketplace and venture revenue in the authoritative workspace ledger."""
from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone

from .finance_ledger import LedgerError, create_account, post_journal_entry


SOURCE_TYPES = {
    "advertising": ("4400", "Advertising revenue"),
    "marketplace_commission": ("4500", "Marketplace commission revenue"),
    "venture_management_fee": ("4600", "Venture management fee revenue"),
    "venture_participation_share": ("4610", "Venture participation revenue"),
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _uid() -> str:
    return str(uuid.uuid4())


def _integer(value, label: str, *, positive: bool = False) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < (1 if positive else 0):
        raise LedgerError(f"{label} must be a {'positive' if positive else 'non-negative'} integer minor-unit amount")
    return value


def _account(conn, workspace_id: str, actor_id: str, code: str, name: str, kind: str) -> str:
    row = conn.execute("SELECT id FROM finance_accounts WHERE workspace_id=? AND code=? AND currency='USD'",
                       (workspace_id, code)).fetchone()
    if row:
        return row["id"]
    return create_account(conn, workspace_id=workspace_id, actor_id=actor_id, code=code, name=name,
                          account_type=kind, currency="USD", is_system=True)


def record_revenue_event(conn, *, workspace_id: str, actor_id: str, source_type: str, source_id: str,
                         idempotency_key: str, gross_amount_minor: int, platform_revenue_minor: int,
                         partner_payable_minor: int = 0, tax_liability_minor: int = 0,
                         settlement_state: str = "collected", venture_id: str | None = None,
                         approval_reference: str | None = None, currency: str = "USD") -> dict:
    if source_type not in SOURCE_TYPES:
        raise LedgerError("Unsupported monetization revenue source type")
    if currency != "USD":
        raise LedgerError("Monetization revenue currently supports USD only")
    if settlement_state not in {"collected", "receivable"}:
        raise LedgerError("Settlement state must be collected or receivable")
    if not isinstance(source_id, str) or not source_id.strip() or len(source_id) > 200:
        raise LedgerError("A bounded source reference is required")
    if not isinstance(idempotency_key, str) or not idempotency_key.strip() or len(idempotency_key) > 180:
        raise LedgerError("A bounded idempotency key is required")
    gross = _integer(gross_amount_minor, "Gross amount", positive=True)
    platform = _integer(platform_revenue_minor, "Platform revenue", positive=True)
    partner = _integer(partner_payable_minor, "Partner payable")
    tax = _integer(tax_liability_minor, "Tax liability")
    if source_type in {"venture_management_fee", "venture_participation_share"}:
        if not venture_id or not approval_reference or len(approval_reference) > 200:
            raise LedgerError("Venture revenue requires a venture ID and an approved agreement or statement reference")
        venture = conn.execute("SELECT id FROM businesses WHERE id=? AND workspace_id=?", (venture_id, workspace_id)).fetchone()
        if not venture:
            raise LedgerError("Venture must belong to the same workspace")
        if partner:
            raise LedgerError("Venture fee/share recognition cannot create an uncontracted publisher payable")
    elif venture_id:
        venture = conn.execute("SELECT id FROM businesses WHERE id=? AND workspace_id=?", (venture_id, workspace_id)).fetchone()
        if not venture:
            raise LedgerError("Venture must belong to the same workspace")
    if gross != platform + partner + tax:
        raise LedgerError("Gross amount must equal platform revenue plus partner payable plus tax liability")
    payload = {
        "source_type": source_type, "source_id": source_id, "gross_amount_minor": gross,
        "platform_revenue_minor": platform, "partner_payable_minor": partner, "tax_liability_minor": tax,
        "settlement_state": settlement_state, "venture_id": venture_id,
        "approval_reference": approval_reference, "currency": currency,
    }
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    existing = conn.execute("SELECT id,payload_sha256,journal_entry_id FROM monetization_revenue_events "
                            "WHERE workspace_id=? AND idempotency_key=?", (workspace_id, idempotency_key)).fetchone()
    if existing:
        if existing["payload_sha256"] != digest:
            raise LedgerError("Revenue idempotency key was already used with a different payload")
        return {"event_id": existing["id"], "journal_entry_id": existing["journal_entry_id"], "idempotent": True}
    source_existing = conn.execute("SELECT id FROM monetization_revenue_events WHERE workspace_id=? AND source_type=? AND source_id=?",
                                   (workspace_id, source_type, source_id)).fetchone()
    if source_existing:
        raise LedgerError("Revenue source was already recognized under another idempotency key")

    cash_or_receivable = (_account(conn, workspace_id, actor_id, "1020", "Monetization settlement clearing", "asset")
                          if settlement_state == "collected" else
                          _account(conn, workspace_id, actor_id, "1200", "Accounts receivable", "asset"))
    revenue_code, revenue_name = SOURCE_TYPES[source_type]
    revenue = _account(conn, workspace_id, actor_id, revenue_code, revenue_name, "revenue")
    lines = [{"account_id": cash_or_receivable, "debit_minor": gross, "credit_minor": 0,
              "memo": "Collected monetization receipt" if settlement_state == "collected" else "Recognized monetization receivable"},
             {"account_id": revenue, "debit_minor": 0, "credit_minor": platform,
              "memo": "Platform revenue recognized from approved source"}]
    if partner:
        payable = _account(conn, workspace_id, actor_id, "2300", "Marketplace and publisher payable", "liability")
        lines.append({"account_id": payable, "debit_minor": 0, "credit_minor": partner, "memo": "Partner/publisher payable"})
    if tax:
        tax_account = _account(conn, workspace_id, actor_id, "2400", "Sales tax payable", "liability")
        lines.append({"account_id": tax_account, "debit_minor": 0, "credit_minor": tax, "memo": "Tax collected; excluded from platform revenue"})
    event_id = _uid()
    journal_id = post_journal_entry(
        conn, workspace_id=workspace_id, actor_id=actor_id, source_type="monetization_revenue",
        source_id=event_id, idempotency_key="monetization-revenue:" + idempotency_key,
        description=f"Recognize {source_type} revenue from {source_id}", currency=currency, lines=lines,
    )
    conn.execute(
        "INSERT INTO monetization_revenue_events(id,workspace_id,venture_id,source_type,source_id,idempotency_key,currency,"
        "gross_amount_minor,platform_revenue_minor,partner_payable_minor,tax_liability_minor,settlement_state,approval_reference,"
        "journal_entry_id,payload_sha256,created_by,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (event_id, workspace_id, venture_id, source_type, source_id, idempotency_key, currency, gross, platform,
         partner, tax, settlement_state, approval_reference, journal_id, digest, actor_id, _now()),
    )
    return {"event_id": event_id, "journal_entry_id": journal_id, "idempotent": False}
