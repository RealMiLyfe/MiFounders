from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import httpx

from app import planning_gateway as gateway
from app import ai_credit_meter as credit_meter
from app import agent_model_gateway as agent_gateway

ROOT = Path(__file__).resolve().parents[1]


class FakeResponse:
    def __init__(self, body, status=200):
        self.body = body
        self.status = status

    def raise_for_status(self):
        if self.status >= 400:
            raise httpx.HTTPStatusError("provider error", request=None, response=None)

    def json(self):
        return self.body


class FakeClient:
    calls = []
    response = None
    error = None

    def __init__(self, **kwargs):
        self.kwargs = kwargs

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def post(self, url, **kwargs):
        type(self).calls.append((url, self.kwargs, kwargs))
        if type(self).error:
            raise type(self).error
        return type(self).response



def _insert_credit_request(db, request_id, amount):
    stamp=datetime.now(timezone.utc).isoformat()
    db.execute(
        "INSERT INTO ai_model_requests(id,idempotency_key,request_sha256,workspace_id,user_id,model_id,price_version_id,task_class,status,input_tokens,output_token_cap,estimated_micro_usd,created_at) VALUES(?,?,?,'ws','u','m','p','agent_execution','reserved',0,0,?,?)",
        (request_id,"credit-test:"+request_id,"test-sha",amount,stamp),
    )

@pytest.fixture
def db(monkeypatch):
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.executescript((ROOT / "migrations/0001_initial.sql").read_text())
    conn.executescript((ROOT / "migrations/0013_agent_workforce_jobs.sql").read_text())
    conn.executescript((ROOT / "migrations/0014_agent_job_recovery.sql").read_text())
    conn.executescript((ROOT / "migrations/0015_agent_tool_execution_audit.sql").read_text())
    conn.executescript((ROOT / "migrations/0016_financial_ledger_and_ai_cost_metering.sql").read_text())
    conn.executescript((ROOT / "migrations/0017_ai_dispatch_claim.sql").read_text())
    conn.executescript((ROOT / "migrations/0018_seed_initial_model_catalog.sql").read_text())
    conn.executescript((ROOT / "migrations/0019_cached_input_usage_settlement.sql").read_text())
    conn.executescript((ROOT / "migrations/0020_model_price_input_tier_caps.sql").read_text())
    conn.executescript((ROOT / "migrations/0021_whop_billing_entitlements_and_credits.sql").read_text())
    conn.executescript((ROOT / "migrations/0026_ai_credit_usage_reservations.sql").read_text())
    conn.executescript((ROOT / "migrations/0027_verified_provider_model_ids_and_prices.sql").read_text())
    conn.executescript((ROOT / "migrations/0028_current_anthropic_model_aliases.sql").read_text())
    conn.executescript((ROOT / "migrations/0029_ai_agent_model_outputs.sql").read_text())
    conn.executescript((ROOT / "migrations/0030_ai_credit_lots_and_expiry.sql").read_text())
    conn.executescript((ROOT / "migrations/0033_current_provider_catalog_refresh.sql").read_text())
    conn.executescript((ROOT / "migrations/0034_correct_openai_standard_model_and_price.sql").read_text())
    conn.executescript((ROOT / "migrations/0048_ai_model_privacy_approvals.sql").read_text())
    conn.execute("INSERT INTO organizations(id,name,created_at) VALUES('org','Org','2026-01-01')")
    conn.execute("INSERT INTO users(id,email,name,password_hash,created_at) VALUES('u','u@example.com','U','x','2026-01-01')")
    conn.execute("INSERT INTO workspaces(id,organization_id,name,created_at) VALUES('ws','org','Workspace','2026-01-01')")
    conn.execute("INSERT INTO ai_credit_accounts(id,workspace_id,user_id,balance_units,updated_at) VALUES('credit','ws','u',10000000,'2026-01-01')")
    conn.execute("INSERT INTO model_catalog(id,provider,model_name,model_tier,status,created_at) VALUES('m','litellm','planning-model','economy','enabled','2026-01-01')")
    conn.execute("INSERT INTO model_price_versions(id,model_id,input_micro_usd_per_million,output_micro_usd_per_million,cached_input_micro_usd_per_million,effective_from,created_at) VALUES('p','m',1000000,1000000,100000,'2020-01-01','2020-01-01')")
    conn.execute(
        "INSERT INTO ai_model_privacy_approvals(id,model_id,status,terms_url,terms_version,retention_policy,residency_region,training_use,subprocessors_reviewed,attribution_method,attribution_evidence_ref,approved_by,approved_at,created_at) "
        "VALUES('privacy','m','approved','https://provider.example/terms','v1','30 days maximum','US','no_training',1,'provider_usage','provider-usage-evidence','u','2026-01-01','2026-01-01')"
    )
    today = datetime.now(timezone.utc).date()
    conn.execute("INSERT INTO ai_cost_budgets(id,scope_type,scope_id,period_type,period_start,limit_micro_usd,updated_at) VALUES('w','workspace','ws','monthly',?,10000000,?)",(today.replace(day=1).isoformat(),today.isoformat()))
    conn.execute("INSERT INTO ai_cost_budgets(id,scope_type,scope_id,period_type,period_start,limit_micro_usd,updated_at) VALUES('g','platform','global','monthly',?,20000000,?)",(today.replace(day=1).isoformat(),today.isoformat()))
    conn.commit()
    monkeypatch.setattr(gateway, "connect", lambda: conn)
    yield conn
    conn.close()


def configured(monkeypatch):
    monkeypatch.setenv("MIFOUNDERS_AI_ENABLED", "true")
    monkeypatch.setenv("MIFOUNDERS_ENV", "staging")
    monkeypatch.setenv("MIFOUNDERS_AI_STAGING_APPROVED", "true")
    monkeypatch.setenv("MIFOUNDERS_MODEL_BASE_URL", "https://litellm.internal/v1")
    monkeypatch.setenv("MIFOUNDERS_MODEL_NAME", "planning-model")
    monkeypatch.setenv("MIFOUNDERS_MODEL_ID", "m")
    monkeypatch.setenv("MIFOUNDERS_MODEL_PRICE_VERSION_ID", "p")
    monkeypatch.setenv("MIFOUNDERS_MODEL_API_KEY", "server-only-virtual-key")
    monkeypatch.setenv("MIFOUNDERS_MODEL_TIMEOUT_SECONDS", "9")
    monkeypatch.setenv("MIFOUNDERS_AI_DAILY_LIMIT", "3")
    FakeClient.calls = []
    FakeClient.error = None
    FakeClient.response = FakeResponse({
        "id": "litellm-request-1",
        "usage": {"prompt_tokens": 100, "completion_tokens": 50, "total_tokens": 150, "prompt_tokens_details": {"cached_tokens": 40}},
        "choices": [{"message": {"content": json.dumps({"tasks": [
            {"title": "Confirm the customer segment", "division_id": "venture-studio"}
        ]})}}],
    })
    monkeypatch.setattr(gateway.httpx, "Client", FakeClient)


def test_metered_litellm_success_reserves_then_settles_and_attributes(monkeypatch, db):
    configured(monkeypatch)
    tasks, model = gateway.generate_plan(
        "Plan a local cleaning service", workspace_id="ws", user_id="u", idempotency_key="plan-1"
    )
    assert model == "planning-model"
    assert tasks == [{"title": "Confirm the customer segment", "division_id": "venture-studio", "status": "suggested"}]
    url, client_opts, request = FakeClient.calls[0]
    assert url == "https://litellm.internal/v1/chat/completions"
    assert client_opts["follow_redirects"] is False and client_opts["trust_env"] is False and client_opts["timeout"] == 9
    assert request["headers"]["Authorization"] == "Bearer server-only-virtual-key"
    assert request["json"]["model"] == "planning-model"
    assert request["json"]["max_tokens"] == 900
    saved = db.execute("SELECT * FROM ai_model_requests WHERE idempotency_key='plan-1'").fetchone()
    assert saved["status"] == "succeeded"
    assert saved["workspace_id"] == "ws" and saved["user_id"] == "u"
    assert saved["actual_input_tokens"] == 100 and saved["actual_output_tokens"] == 50
    assert db.execute("SELECT spent_micro_usd FROM ai_cost_budgets WHERE id='w'").fetchone()[0] == 114
    assert db.execute("SELECT reserved_micro_usd FROM ai_cost_budgets WHERE id='w'").fetchone()[0] == 0
    settlement = db.execute("SELECT cached_input_tokens,actual_micro_usd FROM ai_usage_settlements").fetchone()
    assert settlement["cached_input_tokens"] == 40 and settlement["actual_micro_usd"] == 114
    assert db.execute("SELECT balance_units FROM ai_credit_accounts WHERE id='credit'").fetchone()[0] == 10000000-114
    credit_reservation=db.execute("SELECT reserved_micro_usd,captured_micro_usd,released_micro_usd,status FROM ai_credit_reservations WHERE request_id=(SELECT id FROM ai_model_requests WHERE idempotency_key='plan-1')").fetchone()
    assert credit_reservation["status"]=="captured" and credit_reservation["captured_micro_usd"]==114
    assert credit_reservation["released_micro_usd"]==credit_reservation["reserved_micro_usd"]-114
    assert db.execute("SELECT COUNT(*) FROM ai_credit_events WHERE event_type='usage_capture'").fetchone()[0]==1




def test_provider_aliases_map_to_latest_disabled_models_and_versioned_prices(db):
    expected={
        "mifounders-openai-economy":"gpt-6-luna",
        "mifounders-openai-standard":"gpt-6.2-sol",
        "mifounders-openai-premium":"gpt-6.3-astra",
        "mifounders-anthropic-economy":"claude-haiku-5-5",
        "mifounders-anthropic-standard":"claude-sonnet-5-5",
        "mifounders-anthropic-premium":"claude-opus-5-5",
        "mifounders-gemini-economy":"gemini-4-hydrogen",
        "mifounders-gemini-standard":"gemini-4-carbon",
        "mifounders-gemini-premium":"gemini-4-argon",
    }
    rows=db.execute("SELECT model_name,provider_model_name,status FROM model_catalog WHERE provider_model_name IS NOT NULL").fetchall()
    assert {row["model_name"]:row["provider_model_name"] for row in rows}==expected
    assert all(row["status"]=="disabled" for row in rows)
    current=db.execute("SELECT input_micro_usd_per_million,output_micro_usd_per_million FROM model_price_versions WHERE id='price-gemini-standard-20261213-v3'").fetchone()
    future=db.execute("SELECT input_micro_usd_per_million,output_micro_usd_per_million FROM model_price_versions WHERE id='price-gemini-standard-20270101-v3'").fetchone()
    assert (current["input_micro_usd_per_million"],current["output_micro_usd_per_million"])==(4000000,20000000)
    assert (future["input_micro_usd_per_million"],future["output_micro_usd_per_million"])==(4000000,20000000)
    sonnet=db.execute("SELECT input_micro_usd_per_million,output_micro_usd_per_million,cached_input_micro_usd_per_million FROM model_price_versions WHERE id='price-anthropic-standard-20261213-v4'").fetchone()
    opus=db.execute("SELECT input_micro_usd_per_million,output_micro_usd_per_million,cached_input_micro_usd_per_million FROM model_price_versions WHERE id='price-anthropic-premium-20261213-v4'").fetchone()
    assert tuple(sonnet)==(2000000,10000000,100000)
    assert tuple(opus)==(4000000,20000000,200000)


def test_insufficient_prepaid_credits_prevents_provider_dispatch(monkeypatch,db):
    configured(monkeypatch)
    db.execute("UPDATE ai_credit_accounts SET balance_units=0 WHERE id='credit'")
    db.commit()
    with pytest.raises(gateway.GatewayUnavailable,match="Prepaid AI credit reservation failed"):
        gateway.generate_plan("Plan a local service",workspace_id="ws",user_id="u",idempotency_key="no-credit")
    assert FakeClient.calls==[]
    assert db.execute("SELECT COUNT(*) FROM ai_model_requests WHERE idempotency_key='no-credit'").fetchone()[0]==0

def test_budget_or_catalog_failure_prevents_provider_dispatch(monkeypatch, db):
    configured(monkeypatch)
    db.execute("UPDATE ai_cost_budgets SET limit_micro_usd=0 WHERE id='w'")
    db.commit()
    with pytest.raises(gateway.GatewayUnavailable):
        gateway.generate_plan("Plan a local service", workspace_id="ws", user_id="u", idempotency_key="denied")
    assert FakeClient.calls == []
    db.execute("UPDATE ai_cost_budgets SET limit_micro_usd=10000000 WHERE id='w'")
    db.execute("UPDATE model_catalog SET status='disabled' WHERE id='m'")
    db.commit()
    with pytest.raises(gateway.GatewayUnavailable):
        gateway.generate_plan("Plan a local service", workspace_id="ws", user_id="u", idempotency_key="disabled")
    assert FakeClient.calls == []


def test_uncertain_provider_failure_keeps_reservation_for_reconciliation(monkeypatch, db):
    configured(monkeypatch)
    FakeClient.error = httpx.TimeoutException("timeout")
    with pytest.raises(gateway.GatewayUnavailable, match="reserved budget remains held"):
        gateway.generate_plan("Plan a local service", workspace_id="ws", user_id="u", idempotency_key="uncertain")
    row = db.execute("SELECT status,error_code FROM ai_model_requests WHERE idempotency_key='uncertain'").fetchone()
    assert row["status"] == "unreconciled"
    assert row["error_code"] == "provider_outcome_uncertain"
    assert db.execute("SELECT reserved_micro_usd FROM ai_cost_budgets WHERE id='w'").fetchone()[0] > 0
    assert db.execute("SELECT spent_micro_usd FROM ai_cost_budgets WHERE id='w'").fetchone()[0] == 0
    credit_reservation=db.execute("SELECT status FROM ai_credit_reservations WHERE request_id=(SELECT id FROM ai_model_requests WHERE idempotency_key='uncertain')").fetchone()
    assert credit_reservation["status"]=="unreconciled"
    assert db.execute("SELECT COUNT(*) FROM ai_credit_reservation_events WHERE event_type='held'").fetchone()[0]==1


def test_missing_usage_is_not_silently_released(monkeypatch, db):
    configured(monkeypatch)
    FakeClient.response = FakeResponse({
        "id": "no-usage",
        "choices": [{"message": {"content": "{}"}}],
    })
    with pytest.raises(gateway.GatewayUnavailable):
        gateway.generate_plan("Plan a local service", workspace_id="ws", user_id="u", idempotency_key="no-usage")
    row = db.execute("SELECT status FROM ai_model_requests WHERE idempotency_key='no-usage'").fetchone()
    assert row["status"] == "unreconciled"
    assert db.execute("SELECT reserved_micro_usd FROM ai_cost_budgets WHERE id='w'").fetchone()[0] > 0
    credit_reservation=db.execute("SELECT status FROM ai_credit_reservations WHERE request_id=(SELECT id FROM ai_model_requests WHERE idempotency_key='no-usage')").fetchone()
    assert credit_reservation["status"]=="unreconciled"


def test_unsafe_endpoint_missing_meter_config_and_idempotent_retry_are_blocked(monkeypatch, db):
    configured(monkeypatch)
    monkeypatch.setenv("MIFOUNDERS_MODEL_BASE_URL", "http://public.example.test/v1")
    assert gateway.settings()["enabled"] is False
    monkeypatch.setenv("MIFOUNDERS_MODEL_BASE_URL", "https://litellm.internal/v1")
    monkeypatch.delenv("MIFOUNDERS_MODEL_PRICE_VERSION_ID")
    assert gateway.settings()["enabled"] is False
    configured(monkeypatch)
    gateway.generate_plan("Plan a local service", workspace_id="ws", user_id="u", idempotency_key="same")
    with pytest.raises(gateway.GatewayUnavailable, match="already attempted"):
        gateway.generate_plan("Plan a local service", workspace_id="ws", user_id="u", idempotency_key="same")
    assert len(FakeClient.calls) == 1



def test_reserved_request_claimed_for_dispatch_cannot_be_dispatched_twice(monkeypatch, db):
    configured(monkeypatch)
    from app.ai_cost_meter import reserve_request
    from datetime import datetime, timezone
    objective = "Plan a local service"
    messages = [
        {"role": "system", "content": gateway._SYSTEM_PROMPT + " Allowed division_id values: " + ", ".join(sorted(gateway._ALLOWED_DIVISIONS)[:12]) + "."},
        {"role": "user", "content": objective},
    ]
    input_token_cap = sum(len(item["content"].encode("utf-8")) for item in messages) + 64
    request_id = reserve_request(
        db, idempotency_key="claimed-before-crash", workspace_id="ws", user_id="u",
        venture_id=None, agent_id=None, workflow_id=None, model_id="m", price_version_id="p",
        task_class="planning_preview", input_tokens=input_token_cap, output_token_cap=900, budget_ids=["w", "g"],
    )
    db.execute("UPDATE ai_model_requests SET dispatch_started_at=? WHERE id=?",
               (datetime.now(timezone.utc).isoformat(), request_id))
    with pytest.raises(gateway.GatewayUnavailable, match="already attempted"):
        gateway.generate_plan("Plan a local service", workspace_id="ws", user_id="u",
                              idempotency_key="claimed-before-crash")
    assert FakeClient.calls == []



def test_anthropic_cache_read_usage_uses_litellm_normalized_prompt_tokens(monkeypatch, db):
    configured(monkeypatch)
    FakeClient.response = FakeResponse({
        "id": "anthropic-cache-read",
        "usage": {"prompt_tokens": 100, "completion_tokens": 50, "prompt_tokens_details": {"cached_tokens": 40}, "cache_creation_input_tokens": 0},
        "choices": [{"message": {"content": json.dumps({"tasks": [
            {"title": "Confirm the customer segment", "division_id": "venture-studio"}
        ]})}}],
    })
    gateway.generate_plan("Plan a local cleaning service", workspace_id="ws", user_id="u", idempotency_key="anthropic-cache")
    request = db.execute("SELECT actual_input_tokens,actual_micro_usd FROM ai_model_requests WHERE idempotency_key='anthropic-cache'").fetchone()
    settlement = db.execute("SELECT cached_input_tokens,actual_micro_usd FROM ai_usage_settlements WHERE request_id=(SELECT id FROM ai_model_requests WHERE idempotency_key='anthropic-cache')").fetchone()
    assert request["actual_input_tokens"] == 100
    assert settlement["cached_input_tokens"] == 40
    assert settlement["actual_micro_usd"] == 114


def test_unpriced_cache_creation_usage_is_held_for_reconciliation(monkeypatch, db):
    configured(monkeypatch)
    FakeClient.response = FakeResponse({
        "id": "cache-write-unpriced",
        "usage": {"prompt_tokens": 100, "completion_tokens": 50, "prompt_tokens_details": {"cached_tokens": 40}, "cache_creation_input_tokens": 10},
        "choices": [{"message": {"content": "{}"}}],
    })
    with pytest.raises(gateway.GatewayUnavailable):
        gateway.generate_plan("Plan a local cleaning service", workspace_id="ws", user_id="u", idempotency_key="cache-write")
    row = db.execute("SELECT status FROM ai_model_requests WHERE idempotency_key='cache-write'").fetchone()
    assert row["status"] == "unreconciled"
    assert db.execute("SELECT reserved_micro_usd FROM ai_cost_budgets WHERE id='w'").fetchone()[0] > 0



def test_model_price_tier_input_cap_blocks_dispatch(monkeypatch, db):
    configured(monkeypatch)
    db.execute("UPDATE model_catalog SET max_input_tokens=1 WHERE id='m'")
    with pytest.raises(gateway.GatewayUnavailable, match="budget reservation or model price validation failed"):
        gateway.generate_plan("Plan a local cleaning service", workspace_id="ws", user_id="u", idempotency_key="input-tier-cap")
    assert FakeClient.calls == []
    assert db.execute("SELECT COUNT(*) FROM ai_model_requests WHERE idempotency_key='input-tier-cap'").fetchone()[0] == 0


def test_credit_lots_allocate_capture_and_release_without_balance_drift(db):
    from datetime import timedelta

    expiry=(datetime.now(timezone.utc)+timedelta(days=2)).isoformat()
    lot_id=credit_meter.grant_credit_lot(
        db,workspace_id="ws",user_id="u",units=1000,source_type="manual",
        source_id="manual-grant",idempotency_key="purchase-lot:one",expires_at=expiry)
    _insert_credit_request(db,"lot-request",500)
    reservation_id=credit_meter.reserve_credits(
        db,request_id="lot-request",workspace_id="ws",user_id="u",amount_micro_usd=500)
    allocation=db.execute(
        "SELECT lot_id,reserved_units FROM ai_credit_reservation_lot_allocations WHERE reservation_id=?",
        (reservation_id,)).fetchone()
    assert allocation["lot_id"]==lot_id and allocation["reserved_units"]==500
    result=credit_meter.capture_credits(db,request_id="lot-request",actual_micro_usd=200)
    lot=db.execute("SELECT remaining_units FROM ai_credit_lots WHERE id=?",(lot_id,)).fetchone()
    assert result["captured_micro_usd"]==200 and result["released_micro_usd"]==300
    assert lot["remaining_units"]==800


def test_credit_lot_expiry_removes_only_unreserved_available_units(db):
    from datetime import timedelta

    expiry=(datetime.now(timezone.utc)+timedelta(days=1)).isoformat()
    lot_id=credit_meter.grant_credit_lot(
        db,workspace_id="ws",user_id="u",units=700,source_type="subscription_allowance",
        source_id="membership-1",idempotency_key="allowance:period-1",expires_at=expiry)
    before=db.execute("SELECT balance_units FROM ai_credit_accounts WHERE id='credit'").fetchone()[0]
    expired=credit_meter.expire_credit_lots(
        db,workspace_id="ws",user_id="u",
        at=(datetime.now(timezone.utc)+timedelta(days=3)).isoformat())
    after=db.execute("SELECT balance_units FROM ai_credit_accounts WHERE id='credit'").fetchone()[0]
    lot=db.execute("SELECT status,remaining_units FROM ai_credit_lots WHERE id=?",(lot_id,)).fetchone()
    assert expired==700 and after==before-700 and lot["status"]=="expired" and lot["remaining_units"]==0


def test_purchase_refund_reverses_only_unspent_source_lot_units(db):
    from datetime import timedelta

    stamp=datetime.now(timezone.utc).isoformat()
    db.execute("INSERT INTO billing_orders(id,workspace_id,user_id,order_type,product_key,amount_minor,currency,credit_units,status,idempotency_key,metadata_json,created_at,updated_at) VALUES('order-1','ws','u','ai_credits','ai_credits_small',100,'USD',1000,'paid','order-key','{}',?,?)",(stamp,stamp))
    lot_id=credit_meter.grant_credit_lot(
        db,workspace_id="ws",user_id="u",units=1000,source_type="purchase",
        source_id="order-1",idempotency_key="purchase-order-1")
    _insert_credit_request(db,"purchase-use",400)
    reservation_id=credit_meter.reserve_credits(
        db,request_id="purchase-use",workspace_id="ws",user_id="u",amount_micro_usd=400)
    credit_meter.capture_credits(db,request_id="purchase-use",actual_micro_usd=300)
    deducted=credit_meter.reverse_purchased_credit_lots(
        db,workspace_id="ws",user_id="u",order_id="order-1",units=500,
        idempotency_key="refund-one")
    lot=db.execute("SELECT remaining_units FROM ai_credit_lots WHERE id=?",(lot_id,)).fetchone()
    assert deducted==500 and lot["remaining_units"]==200


def test_subscription_allowance_revoke_reports_already_used_units(db):
    from datetime import timedelta

    expiry=(datetime.now(timezone.utc)+timedelta(days=2)).isoformat()
    stamp=datetime.now(timezone.utc).isoformat()
    db.execute("INSERT INTO billing_orders(id,workspace_id,user_id,order_type,product_key,amount_minor,currency,credit_units,status,idempotency_key,metadata_json,created_at,updated_at) VALUES('allowance-order-2','ws','u','subscription','founder_monthly',0,'USD',0,'paid','allowance-order-key','{}',?,?)",(stamp,stamp))
    lot_id=credit_meter.grant_credit_lot(
        db,workspace_id="ws",user_id="u",units=1000,source_type="subscription_allowance",
        source_id="membership-2",idempotency_key="allowance:membership-2:period",expires_at=expiry,
        source_order_id="allowance-order-2",source_period_start="2026-12-01T00:00:00Z")
    _insert_credit_request(db,"allowance-use",400)
    credit_meter.reserve_credits(
        db,request_id="allowance-use",workspace_id="ws",user_id="u",amount_micro_usd=400)
    credit_meter.capture_credits(db,request_id="allowance-use",actual_micro_usd=300)
    result=credit_meter.revoke_subscription_allowances(
        db,workspace_id="ws",user_id="u",membership_id="membership-2",order_id="allowance-order-2")
    lot=db.execute("SELECT status,remaining_units FROM ai_credit_lots WHERE id=?",(lot_id,)).fetchone()
    assert result=={"revoked_units":700,"used_or_reserved_units":300}
    assert lot["status"]=="revoked" and lot["remaining_units"]==0


def test_full_refund_freezes_reserved_purchase_lot_so_release_cannot_restore_credits(db):
    stamp=datetime.now(timezone.utc).isoformat()
    db.execute("INSERT INTO billing_orders(id,workspace_id,user_id,order_type,product_key,amount_minor,currency,credit_units,status,idempotency_key,metadata_json,created_at,updated_at) VALUES('order-held','ws','u','ai_credits','ai_credits_small',100,'USD',1000,'paid','order-held-key','{}',?,?)",(stamp,stamp))
    lot_id=credit_meter.grant_credit_lot(
        db,workspace_id="ws",user_id="u",units=1000,source_type="purchase",
        source_id="order-held",idempotency_key="purchase-order-held")
    _insert_credit_request(db,"held-purchase-use",400)
    credit_meter.reserve_credits(
        db,request_id="held-purchase-use",workspace_id="ws",user_id="u",amount_micro_usd=400)
    deducted=credit_meter.reverse_purchased_credit_lots(
        db,workspace_id="ws",user_id="u",order_id="order-held",units=1000,
        idempotency_key="refund-held-purchase")
    lot=db.execute("SELECT status,remaining_units FROM ai_credit_lots WHERE id=?",(lot_id,)).fetchone()
    balance_before_capture=db.execute("SELECT balance_units FROM ai_credit_accounts WHERE id='credit'").fetchone()[0]
    assert deducted==600 and lot["status"]=="revoked" and lot["remaining_units"]==0
    credit_meter.capture_credits(db,request_id="held-purchase-use",actual_micro_usd=200)
    balance_after_capture=db.execute("SELECT balance_units FROM ai_credit_accounts WHERE id='credit'").fetchone()[0]
    assert balance_after_capture==balance_before_capture


def test_approved_agent_output_uses_meter_settlement_ledger_and_one_provider_dispatch(monkeypatch,db):
    configured(monkeypatch)
    monkeypatch.setattr(agent_gateway,"connect",lambda:db)
    ledger_posts=[]
    monkeypatch.setattr(agent_gateway,"post_ai_provider_expense",
                        lambda conn,**kwargs: ledger_posts.append(kwargs))
    FakeClient.calls=[]
    FakeClient.response=FakeResponse({
        "id":"agent-litellm-receipt",
        "usage":{"prompt_tokens":120,"completion_tokens":45,"total_tokens":165,
                 "prompt_tokens_details":{"cached_tokens":20}},
        "choices":[{"message":{"content":json.dumps({
            "summary":"The target segment is promising but needs validation.",
            "recommendations":["Interview ten target customers","Test willingness to pay"],
            "deliverables":{
                "objective_brief":"Assess the first customer segment.",
                "prioritized_plan":"Interview ten target customers, then test willingness to pay.",
                "risks_and_assumptions":"Demand and willingness to pay remain unverified."
            }
        })}}],
    })
    job={"id":"agent-job-metered-1","workspace_id":"ws","requested_by":"u","agent_id":"chief-strategy","agent_version":"1.1.0",
         "payload":{"workflow_id":"venture-validation","arguments":{
             "objective":"Assess the first customer segment and recommend validation steps.",
             "context":"Only use this approved workspace context."
         }}}
    stamp=datetime.now(timezone.utc).isoformat()
    db.execute(
        "INSERT INTO agent_jobs(id,workspace_id,agent_id,agent_version,capability_id,action,data_scope,requested_by,payload_json,payload_sha256,status,approval_required,reviewer_id,approval_decision,approved_at,lease_worker_id,lease_expires_at,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,'running',1,'u','approve',?,?,?, ?,?)",
        (job["id"],"ws","chief-strategy","1.0.0","agent.model.execute","generate_model_output","workspace_summary","u",
         json.dumps(job["payload"]), "test-payload-sha",stamp,"worker-test",(datetime.now(timezone.utc)+timedelta(minutes=5)).isoformat(),stamp,stamp),
    )
    first=agent_gateway.generate_agent_output(job)
    assert first["summary"].startswith("The target segment")
    system_message=FakeClient.calls[0][2]["json"]["messages"][0]["content"]
    assert "Strategic planning and founder support" in system_message
    assert "Translate founder goals into prioritized, measurable plans" in system_message
    assert "Clarify assumptions before making recommendations." in system_message
    assert len(FakeClient.calls)==1
    assert FakeClient.calls[0][0]=="https://litellm.internal/v1/chat/completions"
    request=db.execute("SELECT id,status,actual_micro_usd FROM ai_model_requests WHERE idempotency_key=?",
                       ("agent-job:"+job["id"],)).fetchone()
    receipt=db.execute("SELECT provider_receipt_id FROM ai_usage_settlements WHERE request_id=?",
                       (request["id"],)).fetchone()
    assert request["status"]=="succeeded" and request["actual_micro_usd"]>0
    assert receipt["provider_receipt_id"]=="agent-litellm-receipt"
    assert len(ledger_posts)==1 and ledger_posts[0]["request_id"]==request["id"]
    output=db.execute("SELECT status,output_sha256 FROM ai_agent_model_outputs WHERE job_id=?",(job["id"],)).fetchone()
    assert output["status"]=="succeeded" and len(output["output_sha256"])==64
    second=agent_gateway.generate_agent_output(job)
    assert second==first and len(FakeClient.calls)==1 and len(ledger_posts)==1


def test_provider_aliases_map_to_latest_disabled_models_and_price_versions(db):
    expected = {
        "mifounders-openai-economy": "gpt-6-luna",
        "mifounders-openai-standard": "gpt-6.2-sol",
        "mifounders-openai-premium": "gpt-6.3-astra",
        "mifounders-anthropic-economy": "claude-haiku-5-5",
        "mifounders-anthropic-standard": "claude-sonnet-5-5",
        "mifounders-anthropic-premium": "claude-opus-5-5",
        "mifounders-gemini-economy": "gemini-4-hydrogen",
        "mifounders-gemini-standard": "gemini-4-carbon",
        "mifounders-gemini-premium": "gemini-4-argon",
    }
    rows = db.execute("SELECT model_name,provider_model_name,status,max_input_tokens FROM model_catalog WHERE provider_model_name IS NOT NULL").fetchall()
    assert {row["model_name"]: row["provider_model_name"] for row in rows} == expected
    assert all(row["status"] == "disabled" for row in rows)
    current = db.execute("SELECT input_micro_usd_per_million,output_micro_usd_per_million,cached_input_micro_usd_per_million FROM model_price_versions WHERE id='price-openai-standard-20261213-v5'").fetchone()
    prior = db.execute("SELECT effective_to FROM model_price_versions WHERE id='price-openai-standard-20261213-v4'").fetchone()
    assert tuple(current) == (2000000,10000000,100000)
    assert prior["effective_to"] == "2026-12-13T19:36:30+00:00"


def test_agent_gateway_rejects_unknown_or_changed_agent_spec_before_dispatch(monkeypatch,db):
    configured(monkeypatch)
    monkeypatch.setattr(agent_gateway,"connect",lambda:db)
    job={"id":"agent-job-invalid-spec","workspace_id":"ws","requested_by":"u",
         "agent_id":"chief-strategy","agent_version":"1.0.0",
         "payload":{"arguments":{"objective":"Assess the market opportunity","context":""}}}
    with pytest.raises(agent_gateway.GatewayUnavailable,match="specification"):
        agent_gateway.generate_agent_output(job)
    assert FakeClient.calls == []


# Regression coverage ported from the stabilization branch. These tests use
# the current source-aware credit-lot schema and protect expiry-first FIFO
# settlement without importing the superseded PR #7 migration or schema.

def test_credit_lot_grants_are_idempotent_and_reject_changed_replay_terms(db):
    db.execute("UPDATE ai_credit_accounts SET balance_units=0 WHERE id='credit'")
    first = credit_meter.grant_credit_lot(
        db, workspace_id="ws", user_id="u", units=2_000,
        source_type="manual", source_id="manual-idempotent",
        idempotency_key="credit-grant-idempotent",
    )
    replay = credit_meter.grant_credit_lot(
        db, workspace_id="ws", user_id="u", units=2_000,
        source_type="manual", source_id="manual-idempotent",
        idempotency_key="credit-grant-idempotent",
    )
    assert replay == first
    with pytest.raises(credit_meter.CreditError, match="different terms"):
        credit_meter.grant_credit_lot(
            db, workspace_id="ws", user_id="u", units=3_000,
            source_type="manual", source_id="manual-idempotent",
            idempotency_key="credit-grant-idempotent",
        )
    assert db.execute("SELECT balance_units FROM ai_credit_accounts WHERE id='credit'").fetchone()[0] == 2_000
    assert db.execute("SELECT COUNT(*) FROM ai_credit_lots WHERE idempotency_key='credit-grant-idempotent'").fetchone()[0] == 1


def test_credit_reservation_consumes_earliest_expiry_first_and_restores_source_lots(db):
    expiry_soon = (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()
    db.execute("UPDATE ai_credit_accounts SET balance_units=0 WHERE id='credit'")
    allowance_id = credit_meter.grant_credit_lot(
        db, workspace_id="ws", user_id="u", units=500,
        source_type="subscription_allowance", source_id="membership-period-1",
        idempotency_key="allowance-expiring-first", expires_at=expiry_soon,
    )
    purchase_id = credit_meter.grant_credit_lot(
        db, workspace_id="ws", user_id="u", units=1_000,
        source_type="manual", source_id="manual-after-allowance",
        idempotency_key="purchase-non-expiring",
    )
    _insert_credit_request(db, "credit-fifo-request", 700)
    reservation_id = credit_meter.reserve_credits(
        db, request_id="credit-fifo-request", workspace_id="ws", user_id="u",
        amount_micro_usd=700,
    )
    allocations = db.execute(
        "SELECT lot_id,reserved_units FROM ai_credit_reservation_lot_allocations "
        "WHERE reservation_id=? ORDER BY created_at,id",
        (reservation_id,),
    ).fetchall()
    allocations_by_lot = {row["lot_id"]: row["reserved_units"] for row in allocations}
    assert allocations_by_lot == {allowance_id: 500, purchase_id: 200}
    result = credit_meter.capture_credits(db, request_id="credit-fifo-request", actual_micro_usd=300)
    assert result["captured_micro_usd"] == 300
    assert result["released_micro_usd"] == 400
    remaining = {
        row["id"]: row["remaining_units"]
        for row in db.execute("SELECT id,remaining_units FROM ai_credit_lots").fetchall()
    }
    assert remaining == {allowance_id: 200, purchase_id: 1_000}
    assert db.execute("SELECT balance_units FROM ai_credit_accounts WHERE id='credit'").fetchone()[0] == 1_200


def test_insufficient_credit_lots_do_not_leave_a_partial_reservation(db):
    db.execute("UPDATE ai_credit_accounts SET balance_units=0 WHERE id='credit'")
    lot_id = credit_meter.grant_credit_lot(
        db, workspace_id="ws", user_id="u", units=100,
        source_type="manual", source_id="small-grant",
        idempotency_key="small-grant-idempotency",
    )
    _insert_credit_request(db, "credit-insufficient-request", 101)
    with pytest.raises(credit_meter.CreditError, match="Insufficient prepaid AI credit balance"):
        credit_meter.reserve_credits(
            db, request_id="credit-insufficient-request", workspace_id="ws", user_id="u",
            amount_micro_usd=101,
        )
    assert db.execute("SELECT balance_units FROM ai_credit_accounts WHERE id='credit'").fetchone()[0] == 100
    assert db.execute("SELECT remaining_units FROM ai_credit_lots WHERE id=?", (lot_id,)).fetchone()[0] == 100
    assert db.execute("SELECT COUNT(*) FROM ai_credit_reservations WHERE request_id='credit-insufficient-request'").fetchone()[0] == 0

def test_postgres_credit_expiry_locks_accounts_before_lots():
    class Cursor:
        rowcount = 0

        def fetchall(self):
            return []

    class PostgresLockOrderProbe:
        is_postgres = True

        def __init__(self):
            self.statements = []

        def execute(self, sql, params=()):
            self.statements.append(" ".join(sql.split()))
            return Cursor()

    conn = PostgresLockOrderProbe()
    assert credit_meter.expire_credit_lots(conn, workspace_id="ws", user_id="u") == 0
    assert len(conn.statements) == 2
    assert "FROM ai_credit_accounts" in conn.statements[0]
    assert "ORDER BY workspace_id,user_id,id FOR UPDATE" in conn.statements[0]
    assert "FROM ai_credit_lots" in conn.statements[1]
    assert conn.statements[1].endswith("FOR UPDATE")

def test_credit_lot_grant_compares_expiry_as_utc_and_normalizes_offsets(db):
    db.execute("UPDATE ai_credit_accounts SET balance_units=0 WHERE id='credit'")
    now_utc = datetime.now(timezone.utc)
    expired_offset = (now_utc - timedelta(hours=1)).astimezone(
        timezone(timedelta(hours=2))
    ).isoformat()
    with pytest.raises(credit_meter.CreditError, match="expiry must be in the future"):
        credit_meter.grant_credit_lot(
            db, workspace_id="ws", user_id="u", units=100,
            source_type="manual", source_id="already-expired",
            idempotency_key="already-expired-offset", expires_at=expired_offset,
        )

    future_utc = now_utc + timedelta(hours=1)
    future_offset = future_utc.astimezone(timezone(timedelta(hours=2))).isoformat()
    lot_id = credit_meter.grant_credit_lot(
        db, workspace_id="ws", user_id="u", units=100,
        source_type="manual", source_id="future-offset",
        idempotency_key="future-offset", expires_at=future_offset,
    )
    stored = db.execute("SELECT expires_at FROM ai_credit_lots WHERE id=?", (lot_id,)).fetchone()["expires_at"]
    assert datetime.fromisoformat(stored) == future_utc.replace(microsecond=future_utc.microsecond)


def test_credit_expiry_recognizes_existing_offset_timestamp_before_reservation(db):
    db.execute("UPDATE ai_credit_accounts SET balance_units=0 WHERE id='credit'")
    lot_id = credit_meter.grant_credit_lot(
        db, workspace_id="ws", user_id="u", units=100,
        source_type="manual", source_id="legacy-offset-expiry",
        idempotency_key="legacy-offset-expiry",
    )
    expired_offset = (datetime.now(timezone.utc) - timedelta(hours=1)).astimezone(
        timezone(timedelta(hours=2))
    ).isoformat()
    db.execute("UPDATE ai_credit_lots SET expires_at=? WHERE id=?", (expired_offset, lot_id))
    _insert_credit_request(db, "legacy-offset-expiry-request", 50)
    with pytest.raises(credit_meter.CreditError, match="Insufficient prepaid AI credit balance"):
        credit_meter.reserve_credits(
            db, request_id="legacy-offset-expiry-request", workspace_id="ws",
            user_id="u", amount_micro_usd=50,
        )
    lot = db.execute("SELECT remaining_units,status FROM ai_credit_lots WHERE id=?", (lot_id,)).fetchone()
    assert (lot["remaining_units"], lot["status"]) == (0, "expired")
    assert db.execute("SELECT balance_units FROM ai_credit_accounts WHERE id='credit'").fetchone()[0] == 0
    assert db.execute("SELECT COUNT(*) FROM ai_credit_reservations WHERE request_id='legacy-offset-expiry-request'").fetchone()[0] == 0

def test_planning_dispatch_requires_active_model_privacy_approval(monkeypatch, db):
    configured(monkeypatch)
    db.execute(
        "UPDATE ai_model_privacy_approvals SET status='revoked',revoked_by='u',revoked_at='2026-01-02' WHERE id='privacy'"
    )
    db.commit()
    with pytest.raises(gateway.GatewayUnavailable, match="privacy approval"):
        gateway.generate_plan(
            "Plan a local cleaning service", workspace_id="ws", user_id="u", idempotency_key="privacy-revoked-plan"
        )
    assert FakeClient.calls == []
    assert db.execute(
        "SELECT COUNT(*) FROM ai_model_requests WHERE idempotency_key='privacy-revoked-plan'"
    ).fetchone()[0] == 0


def test_agent_dispatch_requires_active_model_privacy_approval(monkeypatch, db):
    configured(monkeypatch)
    monkeypatch.setattr(agent_gateway, "connect", lambda: db)
    db.execute(
        "UPDATE ai_model_privacy_approvals SET status='revoked',revoked_by='u',revoked_at='2026-01-02' WHERE id='privacy'"
    )
    db.commit()
    job = {
        "id": "privacy-revoked-agent-job",
        "workspace_id": "ws",
        "requested_by": "u",
        "agent_id": "chief-strategy",
        "agent_version": "1.1.0",
        "payload": {"arguments": {"objective": "Assess the customer segment and recommend validation steps.", "context": ""}},
    }
    with pytest.raises(gateway.GatewayUnavailable, match="privacy approval"):
        agent_gateway.generate_agent_output(job)
    assert FakeClient.calls == []
    assert db.execute(
        "SELECT COUNT(*) FROM ai_model_requests WHERE idempotency_key='agent-job:privacy-revoked-agent-job'"
    ).fetchone()[0] == 0
