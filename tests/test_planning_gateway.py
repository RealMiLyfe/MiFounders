from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import pytest
import httpx

from app import planning_gateway as gateway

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


@pytest.fixture
def db(monkeypatch):
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.executescript((ROOT / "migrations/0001_initial.sql").read_text())
    conn.executescript((ROOT / "migrations/0016_financial_ledger_and_ai_cost_metering.sql").read_text())
    conn.executescript((ROOT / "migrations/0017_ai_dispatch_claim.sql").read_text())
    conn.executescript((ROOT / "migrations/0018_seed_initial_model_catalog.sql").read_text())
    conn.executescript((ROOT / "migrations/0019_cached_input_usage_settlement.sql").read_text())
    conn.executescript((ROOT / "migrations/0020_model_price_input_tier_caps.sql").read_text())
    conn.executescript((ROOT / "migrations/0021_whop_billing_entitlements_and_credits.sql").read_text())
    conn.executescript((ROOT / "migrations/0026_ai_credit_usage_reservations.sql").read_text())
    conn.executescript((ROOT / "migrations/0027_verified_provider_model_ids_and_prices.sql").read_text())
    conn.executescript((ROOT / "migrations/0028_current_anthropic_model_aliases.sql").read_text())
    conn.executescript((ROOT / "migrations/0029_current_provider_catalog_refresh.sql").read_text())
    conn.executescript((ROOT / "migrations/0030_correct_openai_standard_model_and_price.sql").read_text())
    conn.execute("INSERT INTO organizations(id,name,created_at) VALUES('org','Org','2026-01-01')")
    conn.execute("INSERT INTO users(id,email,name,password_hash,created_at) VALUES('u','u@example.com','U','x','2026-01-01')")
    conn.execute("INSERT INTO workspaces(id,organization_id,name,created_at) VALUES('ws','org','Workspace','2026-01-01')")
    conn.execute("INSERT INTO ai_credit_accounts(id,workspace_id,user_id,balance_units,updated_at) VALUES('credit','ws','u',10000000,'2026-01-01')")
    conn.execute("INSERT INTO model_catalog(id,provider,model_name,model_tier,status,created_at) VALUES('m','litellm','planning-model','economy','enabled','2026-01-01')")
    conn.execute("INSERT INTO model_price_versions(id,model_id,input_micro_usd_per_million,output_micro_usd_per_million,cached_input_micro_usd_per_million,effective_from,created_at) VALUES('p','m',1000000,1000000,100000,'2020-01-01','2020-01-01')")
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




def test_provider_aliases_map_to_verified_model_ids_and_versioned_prices(db):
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
    current=db.execute("SELECT input_micro_usd_per_million,output_micro_usd_per_million,cached_input_micro_usd_per_million FROM model_price_versions WHERE id='price-openai-standard-20261213-v5'").fetchone()
    prior=db.execute("SELECT effective_to FROM model_price_versions WHERE id='price-openai-standard-20261213-v4'").fetchone()
    assert (current["input_micro_usd_per_million"],current["output_micro_usd_per_million"],current["cached_input_micro_usd_per_million"])==(2000000,10000000,100000)
    assert prior["effective_to"]=="2026-12-13T19:45:00+00:00"
    assert db.execute("SELECT status FROM model_catalog WHERE id='model-openai-standard'").fetchone()["status"]=="disabled"
    future=db.execute("SELECT input_micro_usd_per_million,output_micro_usd_per_million FROM model_price_versions WHERE id='price-gemini-standard-20270101-v3'").fetchone()
    assert (future["input_micro_usd_per_million"],future["output_micro_usd_per_million"])==(4000000,20000000)
    sonnet=db.execute("SELECT input_micro_usd_per_million,output_micro_usd_per_million,cached_input_micro_usd_per_million FROM model_price_versions WHERE id='price-anthropic-standard-20261210-v3'").fetchone()
    opus=db.execute("SELECT input_micro_usd_per_million,output_micro_usd_per_million,cached_input_micro_usd_per_million FROM model_price_versions WHERE id='price-anthropic-premium-20261210-v3'").fetchone()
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
