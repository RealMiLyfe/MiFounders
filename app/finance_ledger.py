"""FIN-1: append-only double-entry ledger with per-workspace hash-chained audit events."""
from __future__ import annotations
import hashlib, json, uuid
from datetime import datetime, timezone

class LedgerError(ValueError): pass

def _now():
    return datetime.now(timezone.utc).isoformat()

def _uid():
    return str(uuid.uuid4())

def _audit(conn, workspace_id, actor_id, event_type, details):
    row = conn.execute("SELECT event_seq,event_hash FROM finance_audit_events WHERE workspace_id=? ORDER BY event_seq DESC LIMIT 1",(workspace_id,)).fetchone()
    seq = (row["event_seq"] if row else 0) + 1
    previous = row["event_hash"] if row else ""
    created = _now()
    body = {"workspace_id":workspace_id,"actor_id":actor_id,"event_type":event_type,"details":details,"event_seq":seq,"previous_hash":previous,"created_at":created}
    digest = hashlib.sha256(json.dumps(body,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    conn.execute("INSERT INTO finance_audit_events(id,workspace_id,actor_id,event_type,details_json,event_seq,previous_hash,event_hash,created_at) VALUES(?,?,?,?,?,?,?,?,?)",
        (_uid(),workspace_id,actor_id,event_type,json.dumps(details,sort_keys=True),seq,previous,digest,created))

def create_account(conn, *, workspace_id, code, name, account_type, currency="USD", is_system=False, actor_id=None):
    if account_type not in {"asset","liability","equity","revenue","expense"}: raise LedgerError("Invalid account type")
    if not code.strip() or not name.strip() or len(currency)!=3 or not currency.isalpha(): raise LedgerError("Invalid account details")
    account_id=_uid()
    conn.execute("INSERT INTO finance_accounts(id,workspace_id,code,name,account_type,currency,is_system,created_at) VALUES(?,?,?,?,?,?,?,?)",
        (account_id,workspace_id,code.strip(),name.strip(),account_type,currency.upper(),int(is_system),_now()))
    _audit(conn,workspace_id,actor_id,"finance.account.created",{"account_id":account_id,"code":code.strip(),"account_type":account_type,"currency":currency.upper()})
    return account_id

def post_journal_entry(conn, *, workspace_id, actor_id, source_type, source_id, idempotency_key, description, currency, lines, effective_at=None):
    """Post balanced integer-minor-unit lines atomically. Posted lines are never edited."""
    currency=currency.upper()
    if not idempotency_key or len(idempotency_key)>200: raise LedgerError("A bounded idempotency key is required")
    if not isinstance(lines,list) or len(lines)<2: raise LedgerError("At least two journal lines are required")
    payload={"source_type":source_type,"source_id":source_id,"description":description,"currency":currency.upper(),"lines":lines,"effective_at":effective_at}
    payload_hash=hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    existing=conn.execute("SELECT id,payload_sha256 FROM finance_journal_entries WHERE workspace_id=? AND idempotency_key=?",(workspace_id,idempotency_key)).fetchone()
    if existing:
        if existing["payload_sha256"]!=payload_hash: raise LedgerError("Idempotency key was already used for a different journal payload")
        return existing["id"]
    debit=credit=0
    normalized=[]
    for line in lines:
        account_id=line.get("account_id"); d=line.get("debit_minor",0); c=line.get("credit_minor",0)
        if isinstance(d,bool) or isinstance(c,bool) or not isinstance(d,int) or not isinstance(c,int) or d<0 or c<0 or (d>0)==(c>0):
            raise LedgerError("Each line must contain exactly one positive integer debit or credit")
        account=conn.execute("SELECT id,status FROM finance_accounts WHERE id=? AND workspace_id=? AND currency=?",(account_id,workspace_id,currency)).fetchone()
        if not account or account["status"]!="active": raise LedgerError("Account is unavailable in this workspace/currency")
        debit+=d; credit+=c; normalized.append((account_id,d,c,str(line.get("memo",""))[:500]))
    if debit<=0 or debit!=credit: raise LedgerError("Journal entry must balance to a positive amount")
    entry_id=_uid(); stamp=_now()
    conn.execute("INSERT INTO finance_journal_entries(id,workspace_id,source_type,source_id,idempotency_key,description,payload_sha256,currency,status,effective_at,posted_at,posted_by) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
        (entry_id,workspace_id,source_type[:80],source_id[:200],idempotency_key,description[:500],payload_hash,currency,"posted",effective_at or stamp,stamp,actor_id))
    for account_id,d,c,memo in normalized:
        conn.execute("INSERT INTO finance_journal_lines(id,entry_id,workspace_id,account_id,currency,debit_minor,credit_minor,memo) VALUES(?,?,?,?,?,?,?,?)",
            (_uid(),entry_id,workspace_id,account_id,currency,d,c,memo))
    _audit(conn,workspace_id,actor_id,"finance.journal.posted",{"entry_id":entry_id,"source_type":source_type,"source_id":source_id,"currency":currency,"debit_minor":debit,"credit_minor":credit})
    return entry_id

def verify_audit_chain(conn, workspace_id):
    rows=conn.execute("SELECT * FROM finance_audit_events WHERE workspace_id=? ORDER BY event_seq",(workspace_id,)).fetchall()
    previous=""; expected=1
    for row in rows:
        body={"workspace_id":workspace_id,"actor_id":row["actor_id"],"event_type":row["event_type"],"details":json.loads(row["details_json"]),"event_seq":row["event_seq"],"previous_hash":row["previous_hash"],"created_at":row["created_at"]}
        digest=hashlib.sha256(json.dumps(body,sort_keys=True,separators=(",",":")).encode()).hexdigest()
        if row["event_seq"]!=expected or row["previous_hash"]!=previous or row["event_hash"]!=digest: return {"valid":False,"checked":expected-1}
        previous=digest; expected+=1
    return {"valid":True,"checked":len(rows)}

def reverse_journal_entry(conn, *, workspace_id, actor_id, entry_id, idempotency_key, reason):
    original=conn.execute("SELECT * FROM finance_journal_entries WHERE id=? AND workspace_id=?",(entry_id,workspace_id)).fetchone()
    if not original: raise LedgerError("Journal entry not found")
    if original["status"]=="reversed" and original["reversal_of"]:
        existing=conn.execute("SELECT id FROM finance_journal_entries WHERE id=? AND workspace_id=?",(original["reversal_of"],workspace_id)).fetchone()
        if existing: return existing["id"]
    if original["status"]!="posted": raise LedgerError("Only a posted entry can be reversed")
    rows=conn.execute("SELECT account_id,debit_minor,credit_minor,memo FROM finance_journal_lines WHERE entry_id=? ORDER BY id",(entry_id,)).fetchall()
    reversal_lines=[{"account_id":r["account_id"],"debit_minor":r["credit_minor"],"credit_minor":r["debit_minor"],"memo":"Reversal: "+r["memo"]} for r in rows]
    reversal_id=post_journal_entry(conn,workspace_id=workspace_id,actor_id=actor_id,source_type="reversal",source_id=entry_id,
        idempotency_key=idempotency_key,description=("Reversal: "+reason)[:500],currency=original["currency"],lines=reversal_lines)
    changed=conn.execute("UPDATE finance_journal_entries SET status='reversed',reversal_of=? WHERE id=? AND workspace_id=? AND status='posted'",
        (reversal_id,entry_id,workspace_id))
    if changed.rowcount!=1: raise LedgerError("Entry was reversed concurrently; transaction must be rolled back")
    _audit(conn,workspace_id,actor_id,"finance.journal.reversed",{"entry_id":entry_id,"reversal_entry_id":reversal_id,"reason":reason[:500]})
    return reversal_id


def post_ai_provider_expense(conn, *, workspace_id, actor_id, request_id, actual_micro_usd):
    """Accrue exact workspace AI usage and post only the incremental rounded USD cents."""
    if isinstance(actual_micro_usd,bool) or not isinstance(actual_micro_usd,int) or actual_micro_usd<0:
        raise LedgerError("AI provider cost must be a non-negative integer micro-USD amount")
    prior=conn.execute("SELECT id FROM finance_journal_entries WHERE workspace_id=? AND idempotency_key=?",
        (workspace_id,"ai-provider-cost:"+request_id)).fetchone()
    if prior:
        return prior["id"]

    # The meter settlement is authoritative. Aggregate exact micro-USD across the
    # workspace before rounding so many sub-cent requests are not silently omitted.
    settled=conn.execute(
        "SELECT COALESCE(SUM(s.actual_micro_usd),0) AS total FROM ai_usage_settlements s "
        "JOIN ai_model_requests r ON r.id=s.request_id WHERE r.workspace_id=?",
        (workspace_id,),
    ).fetchone()
    total_micro=int(settled["total"] or 0)
    # Preserve direct service compatibility for callers/tests without a meter row;
    # the production gateway always creates the settlement before calling this.
    has_request=conn.execute("SELECT 1 FROM ai_usage_settlements s JOIN ai_model_requests r ON r.id=s.request_id WHERE r.id=? AND r.workspace_id=?",
        (request_id,workspace_id)).fetchone()
    if not has_request:
        total_micro=actual_micro_usd

    # Serialize first-time account creation and the workspace accrual calculation
    # on PostgreSQL. SQLite's write transaction already serializes writers.
    if getattr(conn,"is_postgres",False):
        conn.execute("SELECT id FROM workspaces WHERE id=? FOR UPDATE",(workspace_id,)).fetchone()

    def account(code,name,kind):
        row=conn.execute("SELECT id FROM finance_accounts WHERE workspace_id=? AND code=? AND currency='USD'",(workspace_id,code)).fetchone()
        if row: return row["id"]
        return create_account(conn,workspace_id=workspace_id,actor_id=actor_id,code=code,name=name,account_type=kind,currency="USD",is_system=True)

    expense=account("5100","AI model inference expense","expense")
    payable=account("2100","Accrued AI provider payable","liability")
    posted=conn.execute(
        "SELECT COALESCE(SUM(l.debit_minor-l.credit_minor),0) AS total FROM finance_journal_lines l "
        "JOIN finance_journal_entries e ON e.id=l.entry_id WHERE l.workspace_id=? AND l.account_id=?",
        (workspace_id,expense),
    ).fetchone()
    desired_minor=(total_micro+5000)//10000
    delta_minor=desired_minor-int(posted["total"] or 0)
    if delta_minor<=0:
        return None
    return post_journal_entry(conn,workspace_id=workspace_id,actor_id=actor_id,source_type="ai_provider_usage",source_id=request_id,
        idempotency_key="ai-provider-cost:"+request_id,description="Aggregated metered AI provider expense through "+request_id,currency="USD",
        lines=[{"account_id":expense,"debit_minor":delta_minor,"credit_minor":0,"memo":"Cumulative provider inference cost, rounded half-up from exact micro-USD"},
               {"account_id":payable,"debit_minor":0,"credit_minor":delta_minor,"memo":"Accrued provider payable"}])
