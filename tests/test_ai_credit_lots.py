from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from app.ai_credit_meter import (
    CreditError, capture_credits, expire_credit_lots, grant_credit_lot,
    reserve_credits, revoke_purchase_credits,
)

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def db():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.executescript((ROOT / "migrations/0001_initial.sql").read_text())
    for version in range(16, 29):
        migration = next(ROOT.glob(f"migrations/{version:04d}_*.sql"))
        conn.executescript(migration.read_text())
    conn.execute("INSERT INTO organizations(id,name,created_at) VALUES('org','Org','2026-01-01')")
    conn.execute("INSERT INTO users(id,email,name,password_hash,created_at) VALUES('u','u@example.com','U','x','2026-01-01')")
    conn.execute("INSERT INTO workspaces(id,organization_id,name,created_at) VALUES('ws','org','Workspace','2026-01-01')")
    yield conn
    conn.close()


def _request(conn, request_id):
    conn.execute(
        "INSERT INTO ai_model_requests(id,idempotency_key,request_sha256,workspace_id,user_id,model_id,price_version_id,"
        "task_class,status,input_tokens,output_token_cap,estimated_micro_usd,created_at) "
        "VALUES(?,?,?,?,?,?,?,'planning','reserved',1,1,1,?)",
        (request_id, "idem-" + request_id, "a" * 64, "ws", "u", "model-openai-economy",
         "price-openai-economy-20261210-v2", datetime.now(timezone.utc).isoformat()),
    )


def test_grants_are_idempotent_and_conflicting_replay_is_rejected(db):
    first = grant_credit_lot(db, workspace_id="ws", user_id="u", source_type="purchase",
                             source_id="order-1", units=2_000_000)
    replay = grant_credit_lot(db, workspace_id="ws", user_id="u", source_type="purchase",
                              source_id="order-1", units=2_000_000)
    assert first["lot_id"] == replay["lot_id"] and replay["idempotent"] is True
    with pytest.raises(CreditError, match="different terms"):
        grant_credit_lot(db, workspace_id="ws", user_id="u", source_type="purchase",
                         source_id="order-1", units=3_000_000)
    assert db.execute("SELECT balance_units FROM ai_credit_accounts").fetchone()[0] == 2_000_000


def test_reservation_uses_earliest_expiry_and_capture_releases_to_original_lots(db):
    soon = (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()
    grant_credit_lot(db, workspace_id="ws", user_id="u", source_type="subscription_allowance",
                     source_id="membership-1:period-1", units=500, expires_at=soon)
    grant_credit_lot(db, workspace_id="ws", user_id="u", source_type="purchase",
                     source_id="order-1", units=1_000)
    _request(db, "request-1")
    reserve_credits(db, request_id="request-1", workspace_id="ws", user_id="u", amount_micro_usd=700)
    allocations = db.execute(
        "SELECT l.source_type,a.allocated_units FROM ai_credit_reservation_lot_allocations a "
        "JOIN ai_credit_lots l ON l.id=a.lot_id WHERE a.reservation_id=(SELECT id FROM ai_credit_reservations WHERE request_id='request-1') "
        "ORDER BY a.allocation_order"
    ).fetchall()
    assert [(x["source_type"], x["allocated_units"]) for x in allocations] == [
        ("subscription_allowance", 500), ("purchase", 200)
    ]
    result = capture_credits(db, request_id="request-1", actual_micro_usd=300)
    assert result == {"captured_micro_usd": 300, "released_micro_usd": 400, "idempotent": False}
    lots = db.execute("SELECT source_type,remaining_units FROM ai_credit_lots ORDER BY source_type").fetchall()
    assert [(x["source_type"], x["remaining_units"]) for x in lots] == [
        ("purchase", 1000), ("subscription_allowance", 200)
    ]
    assert db.execute("SELECT balance_units FROM ai_credit_accounts").fetchone()[0] == 1_200
    assert capture_credits(db, request_id="request-1", actual_micro_usd=300)["idempotent"] is True


def test_expired_allowance_is_removed_before_balance_can_be_spent(db):
    grant_credit_lot(db, workspace_id="ws", user_id="u", source_type="subscription_allowance",
                     source_id="membership-2:period-1", units=900)
    db.execute("UPDATE ai_credit_lots SET expires_at=?",
               ((datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat(),))
    assert expire_credit_lots(db, workspace_id="ws", user_id="u") == 900
    assert db.execute("SELECT balance_units FROM ai_credit_accounts").fetchone()[0] == 0
    assert db.execute("SELECT remaining_units FROM ai_credit_lots").fetchone()[0] == 0


def test_purchase_refund_never_consumes_unrelated_credit_lots(db):
    grant_credit_lot(db, workspace_id="ws", user_id="u", source_type="purchase",
                     source_id="refunded-order", units=400)
    grant_credit_lot(db, workspace_id="ws", user_id="u", source_type="manual",
                     source_id="goodwill", units=600)
    with pytest.raises(CreditError, match="already been spent"):
        revoke_purchase_credits(db, workspace_id="ws", user_id="u", order_id="refunded-order", units=500)
    assert revoke_purchase_credits(db, workspace_id="ws", user_id="u", order_id="refunded-order", units=400) == 400
    assert db.execute("SELECT balance_units FROM ai_credit_accounts").fetchone()[0] == 600


def test_pre_migration_reservation_release_is_restored_as_legacy_lot(db):
    grant_credit_lot(db, workspace_id="ws", user_id="u", source_type="manual", source_id="pre-migration-credit", units=1_000)
    _request(db, "legacy-request")
    lot = db.execute("SELECT id FROM ai_credit_lots WHERE source_id='pre-migration-credit'").fetchone()
    db.execute("UPDATE ai_credit_lots SET remaining_units=500 WHERE id=?", (lot["id"],))
    db.execute("UPDATE ai_credit_accounts SET balance_units=500 WHERE workspace_id='ws' AND user_id='u'")
    db.execute(
        "INSERT INTO ai_credit_reservations(id,request_id,workspace_id,user_id,reserved_micro_usd,status,created_at) "
        "VALUES('legacy-res','legacy-request','ws','u',500,'reserved','2026-01-01')"
    )
    result = capture_credits(db, request_id="legacy-request", actual_micro_usd=300)
    assert result["released_micro_usd"] == 200
    assert db.execute("SELECT balance_units FROM ai_credit_accounts").fetchone()[0] == 700
    assert db.execute("SELECT SUM(remaining_units) FROM ai_credit_lots").fetchone()[0] == 700


def test_insufficient_lots_block_reservation_without_changing_balance(db):
    grant_credit_lot(db, workspace_id="ws", user_id="u", source_type="manual",
                     source_id="small", units=100)
    _request(db, "request-small")
    with pytest.raises(CreditError, match="Insufficient"):
        reserve_credits(db, request_id="request-small", workspace_id="ws", user_id="u", amount_micro_usd=101)
    assert db.execute("SELECT balance_units FROM ai_credit_accounts").fetchone()[0] == 100
    assert db.execute("SELECT COUNT(*) FROM ai_credit_reservations").fetchone()[0] == 0
