"""FIN-2: fail-closed model price metering and budget reservation/settlement."""
from __future__ import annotations
import math, uuid, hashlib, json
from datetime import datetime, timezone

class MeterError(ValueError): pass

def _now(): return datetime.now(timezone.utc).isoformat()
def _uid(): return str(uuid.uuid4())

def estimate_micro_usd(input_tokens, output_token_cap, input_rate_per_million, output_rate_per_million):
    values=(input_tokens,output_token_cap,input_rate_per_million,output_rate_per_million)
    if any(isinstance(v,bool) or not isinstance(v,int) or v<0 for v in values): raise MeterError("Token counts and prices must be non-negative integers")
    return math.ceil((input_tokens*input_rate_per_million + output_token_cap*output_rate_per_million)/1_000_000)

def reserve_request(conn, *, idempotency_key, workspace_id, user_id, venture_id, agent_id, workflow_id,
                    model_id, price_version_id, task_class, input_tokens, output_token_cap, budget_ids):
    if not idempotency_key or len(idempotency_key)>200: raise MeterError("A bounded idempotency key is required")
    request_payload={"workspace_id":workspace_id,"user_id":user_id,"venture_id":venture_id,"agent_id":agent_id,"workflow_id":workflow_id,"model_id":model_id,"price_version_id":price_version_id,"task_class":task_class,"input_tokens":input_tokens,"output_token_cap":output_token_cap,"budget_ids":sorted(budget_ids) if isinstance(budget_ids,list) else budget_ids}
    request_hash=hashlib.sha256(json.dumps(request_payload,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    existing=conn.execute("SELECT id,request_sha256 FROM ai_model_requests WHERE idempotency_key=?",(idempotency_key,)).fetchone()
    if existing:
        if existing["request_sha256"]!=request_hash: raise MeterError("Idempotency key was already used for a different AI request")
        return existing["id"]
    price=conn.execute("SELECT p.*,m.status AS model_status,m.max_input_tokens FROM model_price_versions p JOIN model_catalog m ON m.id=p.model_id WHERE p.id=? AND p.model_id=? AND p.effective_from<=? AND (p.effective_to IS NULL OR p.effective_to>?)",
        (price_version_id,model_id,_now(),_now())).fetchone()
    if not price or price["model_status"]!="enabled": raise MeterError("Model or current price version is not enabled")
    if input_tokens>price["max_input_tokens"]: raise MeterError("Input token cap exceeds the configured price-tier limit for this model")
    if not isinstance(budget_ids,list) or len(budget_ids)<2 or len(set(budget_ids))!=len(budget_ids): raise MeterError("Workspace and platform budgets are both required")
    budgets=[]
    today=datetime.now(timezone.utc).date()
    for budget_id in budget_ids:
        budget=conn.execute("SELECT * FROM ai_cost_budgets WHERE id=? AND status='active'",(budget_id,)).fetchone()
        if not budget or budget["scope_type"] not in {"workspace","platform"} or (budget["scope_type"]=="workspace" and budget["scope_id"]!=workspace_id) or (budget["scope_type"]=="platform" and budget["scope_id"]!="global"):
            raise MeterError("An active matching workspace/platform budget is required")
        expected_start=today.isoformat() if budget["period_type"]=="daily" else today.replace(day=1).isoformat()
        if budget["period_start"]!=expected_start: raise MeterError("Budget period is not the current UTC period")
        budgets.append(budget)
    if not any(b["scope_type"]=="workspace" for b in budgets) or not any(b["scope_type"]=="platform" for b in budgets): raise MeterError("Workspace and platform budgets are both required")
    estimate=estimate_micro_usd(input_tokens,output_token_cap,price["input_micro_usd_per_million"],price["output_micro_usd_per_million"])
    for budget in budgets:
        if budget["spent_micro_usd"]+budget["reserved_micro_usd"]+estimate>budget["limit_micro_usd"]: raise MeterError("AI spend budget exceeded")
    request_id=_uid(); stamp=_now()
    for budget in budgets:
        changed=conn.execute("UPDATE ai_cost_budgets SET reserved_micro_usd=reserved_micro_usd+?,updated_at=? WHERE id=? AND status='active' AND spent_micro_usd+reserved_micro_usd+?<=limit_micro_usd",
            (estimate,stamp,budget["id"],estimate))
        if changed.rowcount!=1: raise MeterError("Budget reservation failed; transaction must be rolled back")
    conn.execute("INSERT INTO ai_model_requests(id,idempotency_key,request_sha256,workspace_id,user_id,venture_id,agent_id,workflow_id,model_id,price_version_id,task_class,status,input_tokens,output_token_cap,estimated_micro_usd,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (request_id,idempotency_key,request_hash,workspace_id,user_id,venture_id,agent_id,workflow_id,model_id,price_version_id,task_class,"reserved",input_tokens,output_token_cap,estimate,stamp))
    for budget in budgets:
        conn.execute("INSERT INTO ai_cost_reservations(id,request_id,budget_id,amount_micro_usd,state,created_at) VALUES(?,?,?,?,?,?)",
            (_uid(),request_id,budget["id"],estimate,"reserved",stamp))
    return request_id

def settle_request(conn, *, request_id, input_tokens, output_tokens, cached_input_tokens=0, provider_receipt_id=None):
    if any(isinstance(v,bool) or not isinstance(v,int) or v<0 for v in (input_tokens,output_tokens,cached_input_tokens)) or cached_input_tokens>input_tokens: raise MeterError("Actual token counts must be non-negative integers and cached input cannot exceed total input")
    row=conn.execute("SELECT r.*,p.input_micro_usd_per_million,p.output_micro_usd_per_million,p.cached_input_micro_usd_per_million FROM ai_model_requests r JOIN model_price_versions p ON p.id=r.price_version_id WHERE r.id=?",(request_id,)).fetchone()
    reservations=conn.execute("SELECT * FROM ai_cost_reservations WHERE request_id=? ORDER BY budget_id",(request_id,)).fetchall()
    if not row or not reservations: raise MeterError("Request reservation not found")
    if row["status"]!="reserved" or any(r["state"]!="reserved" for r in reservations): raise MeterError("Request has already been settled")
    if input_tokens>row["input_tokens"] or output_tokens>row["output_token_cap"]: raise MeterError("Provider usage exceeds reserved token caps; mark unreconciled for manual review")
    cached_rate=row["cached_input_micro_usd_per_million"] or row["input_micro_usd_per_million"]
    billable_input=input_tokens-cached_input_tokens
    actual=math.ceil((billable_input*row["input_micro_usd_per_million"] + cached_input_tokens*cached_rate + output_tokens*row["output_micro_usd_per_million"])/1_000_000)
    if any(actual>r["amount_micro_usd"] for r in reservations): raise MeterError("Actual provider cost exceeds reserved amount; manual reconciliation required")
    for reservation in reservations:
        changed=conn.execute("UPDATE ai_cost_budgets SET reserved_micro_usd=reserved_micro_usd-?,spent_micro_usd=spent_micro_usd+?,updated_at=? WHERE id=? AND reserved_micro_usd>=?",
            (reservation["amount_micro_usd"],actual,_now(),reservation["budget_id"],reservation["amount_micro_usd"]))
        if changed.rowcount!=1: raise MeterError("Budget settlement failed; transaction must be rolled back")
        conn.execute("UPDATE ai_cost_reservations SET state='captured',settled_at=? WHERE id=? AND state='reserved'",(_now(),reservation["id"]))
    conn.execute("UPDATE ai_model_requests SET status='succeeded',actual_input_tokens=?,actual_output_tokens=?,actual_micro_usd=?,provider_request_id=?,settled_at=? WHERE id=? AND status='reserved'",
        (input_tokens,output_tokens,actual,provider_receipt_id,_now(),request_id))
    conn.execute("INSERT INTO ai_usage_settlements(id,request_id,provider_receipt_id,input_tokens,cached_input_tokens,output_tokens,actual_micro_usd,price_version_id,created_at) VALUES(?,?,?,?,?,?,?,?,?)",
        (_uid(),request_id,provider_receipt_id,input_tokens,cached_input_tokens,output_tokens,actual,row["price_version_id"],_now()))
    return {"request_id":request_id,"estimated_micro_usd":row["estimated_micro_usd"],"actual_micro_usd":actual,"cached_input_tokens":cached_input_tokens,"currency":"USD"}

def release_request(conn, *, request_id, error_code="provider_failed"):
    row=conn.execute("SELECT * FROM ai_model_requests WHERE id=?",(request_id,)).fetchone()
    reservations=conn.execute("SELECT * FROM ai_cost_reservations WHERE request_id=? ORDER BY budget_id",(request_id,)).fetchall()
    if not row or not reservations: raise MeterError("Request reservation not found")
    if row["status"]!="reserved" or any(r["state"]!="reserved" for r in reservations): raise MeterError("Request has already been settled")
    for reservation in reservations:
        changed=conn.execute("UPDATE ai_cost_budgets SET reserved_micro_usd=reserved_micro_usd-?,updated_at=? WHERE id=? AND reserved_micro_usd>=?",
            (reservation["amount_micro_usd"],_now(),reservation["budget_id"],reservation["amount_micro_usd"]))
        if changed.rowcount!=1: raise MeterError("Budget release failed; transaction must be rolled back")
        conn.execute("UPDATE ai_cost_reservations SET state='released',settled_at=? WHERE id=? AND state='reserved'",(_now(),reservation["id"]))
    conn.execute("UPDATE ai_model_requests SET status='failed',error_code=?,settled_at=? WHERE id=? AND status='reserved'",(error_code[:100],_now(),request_id))
