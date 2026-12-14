from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from app.finance_ledger import verify_audit_chain
from app.revenue_ledger import record_revenue_event
from app.finance_ledger import LedgerError

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def db():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.executescript((ROOT / "migrations/0001_initial.sql").read_text())
    for migration in sorted(ROOT.glob("migrations/*.sql")):
        if migration.name == "0001_initial.sql":
            continue
        conn.executescript(migration.read_text())
    conn.execute("INSERT INTO organizations(id,name,created_at) VALUES('org','Org','2026-01-01')")
    conn.execute("INSERT INTO users(id,email,name,password_hash,created_at) VALUES('u','u@example.com','U','x','2026-01-01')")
    conn.execute("INSERT INTO workspaces(id,organization_id,name,created_at) VALUES('ws','org','Workspace','2026-01-01')")
    conn.execute("INSERT INTO businesses(id,workspace_id,name,stage,created_at) VALUES('venture','ws','Northstar','active','2026-01-01')")
    yield conn
    conn.close()


def _event(conn, **overrides):
    args = dict(
        workspace_id="ws", actor_id="u", source_type="advertising", source_id="ad-invoice-1",
        idempotency_key="ad-1", gross_amount_minor=10_000, platform_revenue_minor=7_000,
        partner_payable_minor=2_500, tax_liability_minor=500, settlement_state="collected",
    )
    args.update(overrides)
    return record_revenue_event(conn, **args)


def test_advertising_revenue_posts_balanced_gross_partner_tax_and_platform_share(db):
    result = _event(db)
    assert result["idempotent"] is False
    lines = db.execute(
        "SELECT a.code,l.debit_minor,l.credit_minor FROM finance_journal_lines l "
        "JOIN finance_accounts a ON a.id=l.account_id WHERE l.entry_id=? ORDER BY a.code",
        (result["journal_entry_id"],),
    ).fetchall()
    assert sum(x["debit_minor"] for x in lines) == 10_000
    assert sum(x["credit_minor"] for x in lines) == 10_000
    assert {x["code"]: (x["debit_minor"], x["credit_minor"]) for x in lines} == {
        "1010": (10_000, 0), "2300": (0, 2_500), "2400": (0, 500), "4400": (0, 7_000)
    }
    assert verify_audit_chain(db, "ws")["valid"] is True


def test_revenue_event_is_idempotent_but_rejects_changed_payload(db):
    first = _event(db)
    replay = _event(db)
    assert replay == {**first, "idempotent": True}
    with pytest.raises(LedgerError, match="different payload"):
        _event(db, platform_revenue_minor=6_900, partner_payable_minor=2_600)


def test_marketplace_commission_can_be_recognized_as_receivable(db):
    result = _event(db, source_type="marketplace_commission", source_id="market-order-1",
                    idempotency_key="market-1", gross_amount_minor=20_000,
                    platform_revenue_minor=2_000, partner_payable_minor=17_000,
                    tax_liability_minor=1_000, settlement_state="receivable")
    debit = db.execute(
        "SELECT a.code,l.debit_minor FROM finance_journal_lines l JOIN finance_accounts a ON a.id=l.account_id "
        "WHERE l.entry_id=? AND l.debit_minor>0", (result["journal_entry_id"],)
    ).fetchone()
    assert (debit["code"], debit["debit_minor"]) == ("1200", 20_000)


@pytest.mark.parametrize("source_type", ["venture_management_fee", "venture_participation_share"])
def test_venture_revenue_requires_venture_and_approved_agreement_reference(db, source_type):
    with pytest.raises(LedgerError, match="approved agreement"):
        _event(db, source_type=source_type, source_id="venture-statement-1", idempotency_key="venture-missing",
               venture_id="venture", gross_amount_minor=5_000, platform_revenue_minor=5_000)
    result = _event(db, source_type=source_type, source_id="venture-statement-1", idempotency_key="venture-valid",
                    venture_id="venture", approval_reference="signed-agreement-2026-12",
                    gross_amount_minor=5_000, platform_revenue_minor=4_500, tax_liability_minor=500,
                    partner_payable_minor=0)
    assert result["journal_entry_id"]


def test_venture_revenue_rejects_cross_workspace_and_uncontracted_payable(db):
    with pytest.raises(LedgerError, match="same workspace"):
        _event(db, source_type="venture_management_fee", source_id="v-1", idempotency_key="v-1",
               venture_id="other-workspace", approval_reference="contract-1",
               gross_amount_minor=100, platform_revenue_minor=100)
    with pytest.raises(LedgerError, match="cannot create"):
        _event(db, source_type="venture_participation_share", source_id="v-2", idempotency_key="v-2",
               venture_id="venture", approval_reference="contract-2",
               gross_amount_minor=100, platform_revenue_minor=90, partner_payable_minor=10)


def test_revenue_event_requires_exact_allocation_and_unique_source(db):
    with pytest.raises(LedgerError, match="must equal"):
        _event(db, gross_amount_minor=100, platform_revenue_minor=80, partner_payable_minor=10)
    _event(db)
    with pytest.raises(LedgerError, match="already recognized"):
        _event(db, idempotency_key="another-key")
