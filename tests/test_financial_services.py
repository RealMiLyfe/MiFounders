from __future__ import annotations
import sqlite3
from pathlib import Path
import pytest

from app.finance_ledger import LedgerError, create_account, post_journal_entry, reverse_journal_entry, verify_audit_chain, post_ai_provider_expense
from app.ai_cost_meter import MeterError, estimate_micro_usd, reserve_request, settle_request, release_request

ROOT=Path(__file__).resolve().parents[1]

@pytest.fixture
def db():
    conn=sqlite3.connect(":memory:")
    conn.row_factory=sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.executescript((ROOT/"migrations/0001_initial.sql").read_text())
    conn.executescript((ROOT/"migrations/0016_financial_ledger_and_ai_cost_metering.sql").read_text())
    conn.executescript((ROOT/"migrations/0019_cached_input_usage_settlement.sql").read_text())
    conn.executescript((ROOT/"migrations/0020_model_price_input_tier_caps.sql").read_text())
    conn.execute("INSERT INTO organizations(id,name,created_at) VALUES('org','Org','2026-01-01')")
    conn.execute("INSERT INTO users(id,email,name,password_hash,created_at) VALUES('u','u@example.com','U','x','2026-01-01')")
    conn.execute("INSERT INTO workspaces(id,organization_id,name,created_at) VALUES('ws','org','Workspace','2026-01-01')")
    yield conn
    conn.close()

def test_double_entry_posting_and_idempotency(db):
    cash=create_account(db,workspace_id="ws",code="1000",name="Cash",account_type="asset")
    income=create_account(db,workspace_id="ws",code="4000",name="Revenue",account_type="revenue")
    args=dict(workspace_id="ws",actor_id="u",source_type="manual",source_id="sale-1",idempotency_key="sale-1",
              description="Record sale",currency="USD",lines=[{"account_id":cash,"debit_minor":2500},{"account_id":income,"credit_minor":2500}])
    entry=post_journal_entry(db,**args)
    assert post_journal_entry(db,**args)==entry
    assert db.execute("SELECT COUNT(*) FROM finance_journal_entries").fetchone()[0]==1
    assert sum(r["debit_minor"] for r in db.execute("SELECT * FROM finance_journal_lines WHERE entry_id=?",(entry,)))==2500

def test_reject_unbalanced_cross_workspace_and_changed_idempotency(db):
    cash=create_account(db,workspace_id="ws",code="1000",name="Cash",account_type="asset")
    income=create_account(db,workspace_id="ws",code="4000",name="Revenue",account_type="revenue")
    with pytest.raises(LedgerError,match="balance"):
        post_journal_entry(db,workspace_id="ws",actor_id="u",source_type="manual",source_id="1",idempotency_key="bad",description="bad",currency="USD",
            lines=[{"account_id":cash,"debit_minor":100},{"account_id":income,"credit_minor":90}])
    args=dict(workspace_id="ws",actor_id="u",source_type="manual",source_id="2",idempotency_key="same",description="sale",currency="USD",
        lines=[{"account_id":cash,"debit_minor":100},{"account_id":income,"credit_minor":100}])
    post_journal_entry(db,**args)
    args["source_id"]="different"
    with pytest.raises(LedgerError,match="different journal payload"): post_journal_entry(db,**args)

def test_reversal_creates_opposite_entry_and_audit_verifies(db):
    cash=create_account(db,workspace_id="ws",code="1000",name="Cash",account_type="asset")
    income=create_account(db,workspace_id="ws",code="4000",name="Revenue",account_type="revenue")
    entry=post_journal_entry(db,workspace_id="ws",actor_id="u",source_type="manual",source_id="x",idempotency_key="x",description="sale",currency="USD",
        lines=[{"account_id":cash,"debit_minor":1000},{"account_id":income,"credit_minor":1000}])
    reversal=reverse_journal_entry(db,workspace_id="ws",actor_id="u",entry_id=entry,idempotency_key="reverse-x",reason="refund")
    lines=db.execute("SELECT debit_minor,credit_minor FROM finance_journal_lines WHERE entry_id=?",(reversal,)).fetchall()
    assert sorted((r["debit_minor"],r["credit_minor"]) for r in lines)==[(0,1000),(1000,0)]
    assert verify_audit_chain(db,"ws")["valid"] is True

def test_cost_estimate_and_budget_reservation_settlement(db):
    assert estimate_micro_usd(1_000_000,500_000,1_000_000,2_000_000)==2_000_000
    db.execute("INSERT INTO model_catalog(id,provider,model_name,model_tier,status,created_at) VALUES('m','test','small','economy','enabled','2026-01-01')")
    db.execute("INSERT INTO model_price_versions(id,model_id,input_micro_usd_per_million,output_micro_usd_per_million,effective_from,created_at) VALUES('p','m',1000000,2000000,'2020-01-01','2020-01-01')")
    db.execute("INSERT INTO ai_cost_budgets(id,scope_type,scope_id,period_type,period_start,limit_micro_usd,updated_at) VALUES('w','workspace','ws','monthly','2026-12-01',10000000,'2026-12-01')")
    db.execute("INSERT INTO ai_cost_budgets(id,scope_type,scope_id,period_type,period_start,limit_micro_usd,updated_at) VALUES('g','platform','global','monthly','2026-12-01',20000000,'2026-12-01')")
    request=reserve_request(db,idempotency_key="req-1",workspace_id="ws",user_id="u",venture_id=None,agent_id=None,workflow_id=None,
        model_id="m",price_version_id="p",task_class="planning",input_tokens=1000,output_token_cap=1000,budget_ids=["w","g"])
    assert db.execute("SELECT reserved_micro_usd FROM ai_cost_budgets WHERE id='w'").fetchone()[0]==3000
    result=settle_request(db,request_id=request,input_tokens=900,output_tokens=500,provider_receipt_id="provider-1")
    assert result["actual_micro_usd"]==1900
    assert db.execute("SELECT spent_micro_usd FROM ai_cost_budgets WHERE id='g'").fetchone()[0]==1900
    with pytest.raises(MeterError,match="already been settled"): settle_request(db,request_id=request,input_tokens=900,output_tokens=500)

def test_cost_budget_denies_overspend_and_releases_failed_request(db):
    db.execute("INSERT INTO model_catalog(id,provider,model_name,model_tier,status,created_at) VALUES('m','test','small','economy','enabled','2026-01-01')")
    db.execute("INSERT INTO model_price_versions(id,model_id,input_micro_usd_per_million,output_micro_usd_per_million,effective_from,created_at) VALUES('p','m',1000000,1000000,'2020-01-01','2020-01-01')")
    db.execute("INSERT INTO ai_cost_budgets(id,scope_type,scope_id,period_type,period_start,limit_micro_usd,updated_at) VALUES('w','workspace','ws','monthly','2026-12-01',100,'2026-12-01')")
    db.execute("INSERT INTO ai_cost_budgets(id,scope_type,scope_id,period_type,period_start,limit_micro_usd,updated_at) VALUES('g','platform','global','monthly','2026-12-01',1000,'2026-12-01')")
    with pytest.raises(MeterError,match="budget exceeded"):
        reserve_request(db,idempotency_key="too-big",workspace_id="ws",user_id="u",venture_id=None,agent_id=None,workflow_id=None,
            model_id="m",price_version_id="p",task_class="planning",input_tokens=100,output_token_cap=100,budget_ids=["w","g"])
    db.execute("UPDATE ai_cost_budgets SET limit_micro_usd=1000 WHERE id='w'")
    request=reserve_request(db,idempotency_key="will-fail",workspace_id="ws",user_id="u",venture_id=None,agent_id=None,workflow_id=None,
        model_id="m",price_version_id="p",task_class="planning",input_tokens=10,output_token_cap=10,budget_ids=["w","g"])
    release_request(db,request_id=request)
    assert db.execute("SELECT reserved_micro_usd FROM ai_cost_budgets WHERE id='w'").fetchone()[0]==0


def test_metered_ai_expense_posts_idempotent_gl_entry_and_preserves_subcent_precision(db):
    entry=post_ai_provider_expense(db,workspace_id="ws",actor_id="u",request_id="ai-req-1",actual_micro_usd=15678)
    assert entry==post_ai_provider_expense(db,workspace_id="ws",actor_id="u",request_id="ai-req-1",actual_micro_usd=15678)
    lines=db.execute("SELECT debit_minor,credit_minor FROM finance_journal_lines WHERE entry_id=?",(entry,)).fetchall()
    assert sorted((r["debit_minor"],r["credit_minor"]) for r in lines)==[(0,2),(2,0)]
    assert db.execute("SELECT COUNT(*) FROM finance_journal_entries WHERE source_type='ai_provider_usage'").fetchone()[0]==1
    assert post_ai_provider_expense(db,workspace_id="ws",actor_id="u",request_id="ai-req-subcent",actual_micro_usd=4000) is None

def test_ai_provider_expense_posts_rounded_gl_entry_idempotently(db):
    # Exact sub-cent usage stays in FIN-2; the cent-denominated GL does not
    # invent a minimum one-cent expense.
    assert post_ai_provider_expense(
        db, workspace_id="ws", actor_id="u", request_id="sub-cent", actual_micro_usd=4999
    ) is None
    assert db.execute("SELECT COUNT(*) FROM finance_journal_entries").fetchone()[0] == 0

    first = post_ai_provider_expense(
        db, workspace_id="ws", actor_id="u", request_id="rounded", actual_micro_usd=155000
    )
    second = post_ai_provider_expense(
        db, workspace_id="ws", actor_id="u", request_id="rounded", actual_micro_usd=155000
    )
    assert first == second
    assert db.execute("SELECT COUNT(*) FROM finance_journal_entries").fetchone()[0] == 1
    lines = db.execute("SELECT debit_minor,credit_minor FROM finance_journal_lines WHERE entry_id=?", (first,)).fetchall()
    assert sum(row["debit_minor"] for row in lines) == 16
    assert sum(row["credit_minor"] for row in lines) == 16

def test_ai_subcent_usage_accumulates_before_gl_rounding(db):
    db.execute("INSERT INTO model_catalog(id,provider,model_name,model_tier,status,created_at) VALUES('m','test','small','economy','disabled','2026-01-01')")
    db.execute("INSERT INTO model_price_versions(id,model_id,input_micro_usd_per_million,output_micro_usd_per_million,effective_from,created_at) VALUES('p','m',1,1,'2020-01-01','2020-01-01')")

    def add_settlement(request_id, amount):
        db.execute(
            "INSERT INTO ai_model_requests(id,idempotency_key,request_sha256,workspace_id,user_id,model_id,price_version_id,task_class,status,input_tokens,output_token_cap,estimated_micro_usd,actual_micro_usd,created_at,settled_at) "
            "VALUES(?,?,?,'ws','u','m','p','test','succeeded',0,0,0,?,?,?)",
            (request_id, request_id, request_id, amount, "2026-12-10", "2026-12-10"),
        )
        db.execute(
            "INSERT INTO ai_usage_settlements(id,request_id,input_tokens,output_tokens,actual_micro_usd,price_version_id,created_at) "
            "VALUES(?,?,0,0,?,'p','2026-12-10')",
            ("settle-"+request_id, request_id, amount),
        )

    add_settlement("r1", 4000)
    assert post_ai_provider_expense(db,workspace_id="ws",actor_id="u",request_id="r1",actual_micro_usd=4000) is None
    add_settlement("r2", 4000)
    entry=post_ai_provider_expense(db,workspace_id="ws",actor_id="u",request_id="r2",actual_micro_usd=4000)
    assert entry is not None
    add_settlement("r3", 4000)
    assert post_ai_provider_expense(db,workspace_id="ws",actor_id="u",request_id="r3",actual_micro_usd=4000) is None
    add_settlement("r4", 4000)
    post_ai_provider_expense(db,workspace_id="ws",actor_id="u",request_id="r4",actual_micro_usd=4000)
    total=db.execute(
        "SELECT COALESCE(SUM(l.debit_minor-l.credit_minor),0) AS cents FROM finance_journal_lines l "
        "JOIN finance_accounts a ON a.id=l.account_id WHERE l.workspace_id='ws' AND a.code='5100'"
    ).fetchone()["cents"]
    assert total == 2  # 1.6 cents accumulated rounds to 2 cents, not 0.

