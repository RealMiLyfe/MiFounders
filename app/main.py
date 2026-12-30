from __future__ import annotations
import hashlib, hmac, json, os, secrets, uuid, smtplib, ssl, logging, time
from email.message import EmailMessage
from datetime import datetime, timedelta, timezone
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional, Literal, Annotated
from fastapi import FastAPI, Depends, Header, Cookie, HTTPException, Request, Response, BackgroundTasks
from fastapi.exceptions import RequestValidationError
from urllib.parse import urlsplit, urlencode
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from email_validator import validate_email, EmailNotValidError
from pydantic import AfterValidator, BaseModel, Field
from .db import connect, initialize, one, many
from .data_retention import run_ephemeral_retention
from .finance_ledger import LedgerError, create_account as create_finance_account, post_journal_entry, reverse_journal_entry, verify_audit_chain
from .revenue_ledger import record_revenue_event
from .divisions import DIVISIONS
from .planning_gateway import GatewayUnavailable, generate_plan as generate_ai_plan, settings as planning_gateway_settings
from .division_workflows import DIVISION_WORKFLOWS, WORKFLOW_BY_DIVISION
from .automation_engine import enqueue_audit_event
from .agent_runtime import prepare_job, RuntimePolicyError
from .agent_delegation import delegate_job as create_delegated_job, list_child_jobs, DelegationError
from .ai_credit_meter import grant_credit_lot, expire_credit_lots, reverse_purchased_credit_lots, revoke_subscription_allowances
from .tool_executor import TOOLS as REGISTERED_TOOLS
from .agent_job_store import (JobStoreError, create_job as persist_agent_job, get_job as read_agent_job,
    list_jobs as read_agent_jobs, list_job_events as read_agent_job_events,
    review_job as review_persisted_job, claim_job as claim_persisted_job,
    complete_job as complete_persisted_job, fail_job as fail_persisted_job,
    list_worker_heartbeats, cancel_job as cancel_persisted_job)

ROOT = Path(__file__).resolve().parent.parent
AGENT_SPECS = json.loads((Path(__file__).parent / "agents" / "founding_agents.json").read_text(encoding="utf-8"))
AGENT_CAPABILITIES = json.loads((Path(__file__).parent / "agents" / "capability_catalog.json").read_text(encoding="utf-8"))
AGENT_CAPABILITY_BY_ID = {item["id"]: item for item in AGENT_CAPABILITIES}
SECRET = os.getenv("MIFOUNDERS_SECRET_KEY", "local-only-change-me").encode()
AUTH_LOG = logging.getLogger("mifounders.auth")
@asynccontextmanager
async def lifespan(_app):
    initialize()
    yield

app = FastAPI(title="MiLyfe: MiFounders", version="0.9.0-dev", description="Independent founder operating system bootstrap; unreleased development build", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=str(Path(__file__).parent / "static")), name="static")

@app.exception_handler(RequestValidationError)
async def safe_validation_error_response(_request: Request, exc: RequestValidationError):
    """Return useful field errors without echoing submitted values or validator context."""
    safe_errors=[]
    for error in exc.errors():
        loc=[str(part)[:120] for part in error.get("loc",())[:10]]
        msg=str(error.get("msg","Invalid request")).replace("\r"," ").replace("\n"," ").strip()
        if msg.startswith("Value error, "): msg=msg[len("Value error, "):]
        msg=msg[:500]
        kind=str(error.get("type","value_error"))[:100]
        safe_errors.append({"loc":loc,"msg":msg,"type":kind})
    return JSONResponse(status_code=422,content={"detail":safe_errors})

@app.exception_handler(Exception)
async def safe_unhandled_error_response(_request: Request, exc: Exception):
    """Return a generic JSON body for unexpected failures; never echo the exception text."""
    AUTH_LOG.error("unhandled application error (%s)", type(exc).__name__)
    return JSONResponse(status_code=500,content={"detail":"An internal error occurred. No change was confirmed; try again."})

@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer" if request.url.path == "/account-action" else "strict-origin-when-cross-origin"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
        response.headers["Pragma"] = "no-cache"
    return response

def now(): return datetime.now(timezone.utc).isoformat()
def uid(): return str(uuid.uuid4())
def password_hash(password: str, salt: Optional[bytes] = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 310_000)
    return f"pbkdf2_sha256${salt.hex()}${digest.hex()}"
def token_digest(token: str) -> str:
    return hmac.new(SECRET, token.encode(), hashlib.sha256).hexdigest()

def csrf_for_session(token: str) -> str:
    return hmac.new(SECRET, b"mifounders-csrf:" + token.encode(), hashlib.sha256).hexdigest()

def secure_cookie_enabled(request: Request) -> bool:
    configured = os.getenv("MIFOUNDERS_COOKIE_SECURE", "auto").lower()
    return configured == "true" or (configured == "auto" and request.url.scheme == "https")

def set_session_cookies(response: Response, request: Request, token: str):
    response.set_cookie("mf_session", token, max_age=43200, httponly=True, secure=secure_cookie_enabled(request), samesite="lax", path="/")

def email_delivery_configured() -> bool:
    host = os.getenv("MIFOUNDERS_SMTP_HOST", "").strip()
    sender = os.getenv("MIFOUNDERS_SMTP_FROM", "").strip()
    username, password = os.getenv("MIFOUNDERS_SMTP_USERNAME"), os.getenv("MIFOUNDERS_SMTP_PASSWORD")
    try:
        port = int(os.getenv("MIFOUNDERS_SMTP_PORT", "587"))
    except ValueError:
        return False
    if not (host and sender and trusted_public_base_url() and 1 <= port <= 65535): return False
    if bool(username) != bool(password): return False
    if os.getenv("MIFOUNDERS_ENV", "development").lower() == "production" and os.getenv("MIFOUNDERS_SMTP_STARTTLS", "true").lower() != "true": return False
    return True

def trusted_public_base_url() -> Optional[str]:
    base = os.getenv("MIFOUNDERS_PUBLIC_BASE_URL", "").strip().rstrip("/")
    if not base: return None
    parsed = urlsplit(base)
    dev_http = os.getenv("MIFOUNDERS_ENV", "development").lower() == "development" and parsed.hostname in {"localhost", "127.0.0.1"}
    if parsed.scheme != "https" and not (parsed.scheme == "http" and dev_http): return None
    if not parsed.netloc or parsed.username or parsed.password or parsed.query or parsed.fragment: return None
    return base

def send_action_email(email: str, purpose: str, token: str) -> bool:
    """Synchronous SMTP adapter. Tokens are never persisted or logged in plaintext."""
    base = trusted_public_base_url()
    host = os.getenv("MIFOUNDERS_SMTP_HOST")
    sender = os.getenv("MIFOUNDERS_SMTP_FROM")
    if not (base and host and sender): return False
    action = "verify_email" if purpose == "verify_email" else "reset_password"
    link = f"{base}/account-action#{urlencode({'action': action, 'token': token})}"
    subject = "Verify your MiFounders email" if purpose == "verify_email" else "Reset your MiFounders password"
    content = (f"Use this one-time link within 30 minutes:\n\n{link}\n\n"
               "If you did not request this, you can ignore this message. MiFounders will never ask you to email your password or this link.\n")
    message = EmailMessage(); message["Subject"] = subject; message["From"] = sender; message["To"] = email; message.set_content(content)
    port = int(os.getenv("MIFOUNDERS_SMTP_PORT", "587"))
    username, password = os.getenv("MIFOUNDERS_SMTP_USERNAME"), os.getenv("MIFOUNDERS_SMTP_PASSWORD")
    if bool(username) != bool(password): return False
    try:
        with smtplib.SMTP(host, port, timeout=10) as smtp:
            smtp.ehlo()
            if os.getenv("MIFOUNDERS_SMTP_STARTTLS", "true").lower() == "true":
                smtp.starttls(context=ssl.create_default_context()); smtp.ehlo()
            if username: smtp.login(username, password)
            smtp.send_message(message)
        return True
    except Exception as exc:
        AUTH_LOG.warning("transactional email delivery failed (%s)", type(exc).__name__)
        return False

def send_workspace_invitation_notice(email: str, workspace_name: str, role: str) -> bool:
    base = trusted_public_base_url()
    host = os.getenv("MIFOUNDERS_SMTP_HOST")
    sender = os.getenv("MIFOUNDERS_SMTP_FROM")
    if not (base and host and sender): return False
    message = EmailMessage()
    message["Subject"] = f"Invitation to join {workspace_name} on MiFounders"
    message["From"] = sender
    message["To"] = email
    message.set_content(
        f"You have been invited to join the {workspace_name} workspace on MiFounders as a {role}.\n\n"
        f"Sign in or create an account at {base} using this email address, then open Governance to review and accept or decline the invitation. "
        "The invitation expires in seven days. If you were not expecting this, you can ignore this message.\n"
    )
    username, password = os.getenv("MIFOUNDERS_SMTP_USERNAME"), os.getenv("MIFOUNDERS_SMTP_PASSWORD")
    if bool(username) != bool(password): return False
    try:
        with smtplib.SMTP(host, int(os.getenv("MIFOUNDERS_SMTP_PORT", "587")), timeout=10) as smtp:
            smtp.ehlo()
            if os.getenv("MIFOUNDERS_SMTP_STARTTLS", "true").lower() == "true":
                smtp.starttls(context=ssl.create_default_context()); smtp.ehlo()
            if username: smtp.login(username, password)
            smtp.send_message(message)
        return True
    except Exception as exc:
        AUTH_LOG.warning("workspace invitation email delivery failed (%s)", type(exc).__name__)
        return False

def send_password_changed_notice(email: str):
    host=os.getenv("MIFOUNDERS_SMTP_HOST"); sender=os.getenv("MIFOUNDERS_SMTP_FROM")
    if not (host and sender): return False
    message=EmailMessage(); message["Subject"]="Your MiFounders password was changed"; message["From"]=sender; message["To"]=email
    message.set_content("The password for your MiFounders account was changed. If this was not you, contact your workspace administrator and secure your email account.")
    username,password=os.getenv("MIFOUNDERS_SMTP_USERNAME"),os.getenv("MIFOUNDERS_SMTP_PASSWORD")
    if bool(username)!=bool(password): return False
    try:
        with smtplib.SMTP(host,int(os.getenv("MIFOUNDERS_SMTP_PORT","587")),timeout=10) as smtp:
            smtp.ehlo()
            if os.getenv("MIFOUNDERS_SMTP_STARTTLS","true").lower()=="true": smtp.starttls(context=ssl.create_default_context()); smtp.ehlo()
            if username: smtp.login(username,password)
            smtp.send_message(message)
        return True
    except Exception as exc:
        AUTH_LOG.warning("password-change notification failed (%s)",type(exc).__name__)
        return False

def new_email_action(conn, user_id: str, purpose: str) -> str:
    token = secrets.token_urlsafe(32)
    stamp = now()
    conn.execute("UPDATE email_action_tokens SET consumed_at=? WHERE user_id=? AND purpose=? AND consumed_at IS NULL", (stamp,user_id,purpose))
    conn.execute("INSERT INTO email_action_tokens VALUES(?,?,?,?,?,?,?)", (uid(),user_id,purpose,hashlib.sha256(token.encode()).hexdigest(),(datetime.now(timezone.utc)+timedelta(minutes=30)).isoformat(),None,stamp))
    return token

def burn_email_action(conn, user_id: str, purpose: str):
    conn.execute("UPDATE email_action_tokens SET consumed_at=? WHERE user_id=? AND purpose=? AND consumed_at IS NULL", (now(),user_id,purpose))

def deliver_action_email(email: str, purpose: str, token: str, user_id: str):
    if not send_action_email(email,purpose,token):
        with connect() as conn: burn_email_action(conn,user_id,purpose)

def auth_action_fingerprint(request: Request, action: str, identity: str) -> str:
    address = request.client.host if request.client else "unknown"
    return hmac.new(SECRET, f"{action}:{address}:{identity.lower()}".encode(), hashlib.sha256).hexdigest()

def throttle_action(conn, fingerprint: str, limit: int = 5) -> bool:
    stamp = datetime.now(timezone.utc); cutoff = (stamp - timedelta(minutes=15)).isoformat()
    row = one(conn,"SELECT * FROM auth_rate_limits WHERE fingerprint=?",(fingerprint,))
    if row and row["blocked_until"] and row["blocked_until"] > stamp.isoformat(): return True
    attempts = row["attempts"] if row and row["window_start"] >= cutoff else 0
    start = row["window_start"] if row and row["window_start"] >= cutoff else stamp.isoformat()
    attempts += 1
    blocked = (stamp+timedelta(minutes=15)).isoformat() if attempts > limit else None
    conn.execute("INSERT INTO auth_rate_limits(fingerprint,window_start,attempts,blocked_until) VALUES(?,?,?,?) ON CONFLICT(fingerprint) DO UPDATE SET window_start=excluded.window_start,attempts=excluded.attempts,blocked_until=excluded.blocked_until",(fingerprint,start,attempts,blocked))
    return blocked is not None

def password_ok(password: str, stored: str) -> bool:
    try:
        alg, salt, digest = stored.split("$")
        return alg == "pbkdf2_sha256" and hmac.compare_digest(password_hash(password, bytes.fromhex(salt)).split("$")[2], digest)
    except Exception: return False

def audit(conn, user_id, org_id, workspace_id, event_type, details=None):
    event_id=uid(); stamp=now()
    conn.execute("INSERT INTO audit_events VALUES(?,?,?,?,?,?,?)", (event_id, org_id, workspace_id, user_id, event_type, json.dumps(details or {}, separators=(",", ":")), stamp))
    enqueue_audit_event(conn,event_id,workspace_id,event_type,stamp)

def get_user(request: Request, authorization: Optional[str] = Header(default=None), mf_session: Optional[str] = Cookie(default=None), x_csrf_token: Optional[str] = Header(default=None)):
    cookie_auth = not (authorization and authorization.startswith("Bearer "))
    token = mf_session if cookie_auth else authorization[7:]
    if not token:
        raise HTTPException(401, "Sign in required")
    if cookie_auth and request.method not in {"GET", "HEAD", "OPTIONS"}:
        expected_csrf = csrf_for_session(token)
        if not x_csrf_token or not hmac.compare_digest(x_csrf_token, expected_csrf):
            raise HTTPException(403, "Missing or invalid CSRF token")
        origin = request.headers.get("origin")
        referer = request.headers.get("referer")
        actual = origin or (f"{urlsplit(referer).scheme}://{urlsplit(referer).netloc}" if referer else None)
        expected_origins = {f"{request.url.scheme}://{request.url.netloc}".rstrip("/").lower()}
        configured_base = trusted_public_base_url()
        if configured_base:
            configured = urlsplit(configured_base)
            expected_origins.add(f"{configured.scheme}://{configured.netloc}".rstrip("/").lower())
        if actual and actual.rstrip("/").lower() not in expected_origins:
            raise HTTPException(403, "Cross-origin state change rejected")
        if request.headers.get("sec-fetch-site") == "cross-site":
            raise HTTPException(403, "Cross-site state change rejected")
    digest = token_digest(token)
    with connect() as conn:
        row = one(conn, "SELECT u.id,u.email,u.name,u.email_verified_at,s.expires_at FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token_hash=?", (digest,))
        if not row or row["expires_at"] <= now():
            if row: conn.execute("DELETE FROM sessions WHERE token_hash=?", (digest,))
            raise HTTPException(401, "Session expired; sign in again")
        require_verified = os.getenv("MIFOUNDERS_REQUIRE_VERIFIED_EMAIL", "false").lower() == "true"
        allowed_unverified_paths = {"/api/auth/me", "/api/auth/logout", "/api/auth/verification/request"}
        if require_verified and not row["email_verified_at"] and request.url.path not in allowed_unverified_paths:
            raise HTTPException(403, "Verify your email before using this workspace")
        user = {k: row[k] for k in ("id", "email", "name", "email_verified_at")}
        user["_csrf_token"] = csrf_for_session(token) if cookie_auth else None
        return user


def login_fingerprint(request: Request, email: str) -> str:
    address = request.client.host if request.client else "unknown"
    payload = f"login:{address}:{email.lower()}".encode()
    return hmac.new(SECRET, payload, hashlib.sha256).hexdigest()

def login_is_limited(conn, fingerprint: str) -> bool:
    stamp = datetime.now(timezone.utc)
    row = one(conn, "SELECT * FROM auth_rate_limits WHERE fingerprint=?", (fingerprint,))
    if row and row["blocked_until"] and row["blocked_until"] > stamp.isoformat(): return True
    cutoff = (stamp - timedelta(minutes=15)).isoformat()
    if not row or row["window_start"] < cutoff:
        conn.execute("INSERT INTO auth_rate_limits(fingerprint,window_start,attempts,blocked_until) VALUES(?,?,?,?) ON CONFLICT(fingerprint) DO UPDATE SET window_start=excluded.window_start,attempts=excluded.attempts,blocked_until=NULL", (fingerprint, stamp.isoformat(), 0, None))
    return False

def record_login_failure(conn, fingerprint: str):
    stamp = datetime.now(timezone.utc)
    row = one(conn, "SELECT * FROM auth_rate_limits WHERE fingerprint=?", (fingerprint,))
    cutoff = (stamp - timedelta(minutes=15)).isoformat()
    attempts = (row["attempts"] + 1) if row and row["window_start"] >= cutoff else 1
    start = row["window_start"] if row and row["window_start"] >= cutoff else stamp.isoformat()
    blocked = (stamp + timedelta(minutes=15)).isoformat() if attempts >= 8 else None
    conn.execute("INSERT INTO auth_rate_limits(fingerprint,window_start,attempts,blocked_until) VALUES(?,?,?,?) ON CONFLICT(fingerprint) DO UPDATE SET window_start=excluded.window_start,attempts=excluded.attempts,blocked_until=excluded.blocked_until", (fingerprint, start, attempts, blocked))

def member_workspace(conn, user_id, workspace_id):
    row = one(conn, "SELECT w.*,m.role FROM workspaces w JOIN memberships m ON m.organization_id=w.organization_id WHERE w.id=? AND m.user_id=?", (workspace_id, user_id))
    if not row: raise HTTPException(404, "Workspace not found")
    return row

def owner_required(workspace):
    if workspace["role"] not in ("owner", "admin"):
        raise HTTPException(403, "Workspace owner or admin role required")

def editor_required(workspace):
    if workspace["role"] == "viewer":
        raise HTTPException(403, "Viewer role is read-only; ask an owner, admin, or member to make this change")

def is_unique_violation(exc: Exception) -> bool:
    """Detect a unique-constraint failure on SQLite or PostgreSQL without binding to either driver."""
    if type(exc).__name__ in ("IntegrityError", "UniqueViolation"):
        return True
    if getattr(exc, "sqlstate", None) == "23505" or getattr(getattr(exc, "diag", None), "sqlstate", None) == "23505":
        return True
    text = str(exc).lower()
    return "unique constraint failed" in text or "duplicate key value" in text

def validate_account_email(value: str) -> str:
    """Normalize email and allow reserved test domains only in explicitly opted-in local/test runs."""
    local_test_mode = os.getenv("MIFOUNDERS_ENV", "development").strip().lower() in {"development", "test"}
    allow_test_domains = local_test_mode and os.getenv("MIFOUNDERS_ALLOW_TEST_EMAILS", "").strip().lower() == "true"
    try:
        return validate_email(value, check_deliverability=False, test_environment=allow_test_domains).normalized
    except EmailNotValidError as exc:
        raise ValueError(str(exc)) from exc

AccountEmail = Annotated[str, AfterValidator(validate_account_email)]

class RegisterIn(BaseModel):
    email: AccountEmail
    password: str = Field(min_length=12, max_length=256)
    name: str = Field(min_length=1, max_length=100)
    organization_name: str = Field(min_length=2, max_length=120)
class LoginIn(BaseModel): email: AccountEmail; password: str = Field(min_length=1, max_length=256)
class PasswordResetRequestIn(BaseModel): email: AccountEmail
class EmailActionTokenIn(BaseModel): token: str = Field(min_length=30, max_length=256)
class PasswordResetIn(EmailActionTokenIn): password: str = Field(min_length=12, max_length=256)
class WorkspaceIn(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    organization_id: Optional[str] = Field(default=None, min_length=1, max_length=100)
class WorkspaceRenameIn(BaseModel): name: str = Field(min_length=2, max_length=100)
class MembershipRoleIn(BaseModel): role: Literal["admin", "member", "viewer"]
class OwnershipTransferIn(BaseModel): new_owner_id: str = Field(min_length=1, max_length=100)
class InvitationIn(BaseModel): email: AccountEmail; role: Literal["admin", "member", "viewer"] = "member"
class TeamCreateIn(BaseModel):
    workspace_id: str
    name: str = Field(min_length=2, max_length=100)
    purpose: str = Field(default="", max_length=1000)
class TeamUpdateIn(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=100)
    purpose: Optional[str] = Field(default=None, max_length=1000)
class TeamAssignmentIn(BaseModel):
    user_id: str = Field(min_length=1, max_length=100)
    assignment_title: str = Field(default="", max_length=120)
    team_role: Literal["lead", "member", "observer"] = "member"
    responsibilities: str = Field(default="", max_length=1500)
class TeamAssignmentUpdateIn(BaseModel):
    assignment_title: Optional[str] = Field(default=None, max_length=120)
    team_role: Optional[Literal["lead", "member", "observer"]] = None
    responsibilities: Optional[str] = Field(default=None, max_length=1500)
class BusinessIn(BaseModel):
    workspace_id: str
    name: str = Field(min_length=2, max_length=140)
    stage: str = Field(default="idea", max_length=40)
    description: str = Field(default="", max_length=2000)
    objective: str = Field(default="", max_length=2000)
    target_date: Optional[str] = Field(default=None, max_length=10)
class BusinessUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=140)
    stage: Optional[Literal["idea","validating","building","launched","paused"]] = None
    description: Optional[str] = Field(default=None, max_length=2000)
    objective: Optional[str] = Field(default=None, max_length=2000)
    owner_user_id: Optional[str] = None
    target_date: Optional[str] = Field(default=None, max_length=10)
class BusinessBlueprintIn(BaseModel):
    customer_segments: str = Field(default="", max_length=3000)
    channels: str = Field(default="", max_length=2000)
    revenue_model: str = Field(default="", max_length=3000)
    cost_drivers: str = Field(default="", max_length=3000)
    key_activities: str = Field(default="", max_length=3000)
    key_resources: str = Field(default="", max_length=3000)
    delivery_model: str = Field(default="", max_length=3000)
    dependencies: str = Field(default="", max_length=3000)
    operating_objectives: str = Field(default="", max_length=3000)
class VentureAssessmentIn(BaseModel):
    title: str = Field(default="Opportunity validation", min_length=2, max_length=160)
    customer_problem: str = Field(default="", max_length=3000)
    target_customer: str = Field(default="", max_length=2000)
    proposed_solution: str = Field(default="", max_length=3000)
    value_proposition: str = Field(default="", max_length=2000)
    alternatives: str = Field(default="", max_length=2000)
    evidence_summary: str = Field(default="", max_length=4000)
    assumptions: str = Field(default="", max_length=3000)
    risks: str = Field(default="", max_length=3000)
    experiment: str = Field(default="", max_length=3000)
    success_metric: str = Field(default="", max_length=1000)
    decision: Literal["explore","validate","build","hold","stop"] = "explore"
class VentureExperimentIn(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    hypothesis: str = Field(default="", max_length=1500)
    method: str = Field(default="", max_length=2000)
    success_criteria: str = Field(default="", max_length=1500)
    owner_user_id: Optional[str] = None
    due_date: Optional[str] = Field(default=None, max_length=10)
class VentureExperimentUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=2, max_length=160)
    hypothesis: Optional[str] = Field(default=None, max_length=1500)
    method: Optional[str] = Field(default=None, max_length=2000)
    success_criteria: Optional[str] = Field(default=None, max_length=1500)
    result_notes: Optional[str] = Field(default=None, max_length=3000)
    outcome: Optional[Literal["planned","in_progress","validated","invalidated","inconclusive"]] = None
    owner_user_id: Optional[str] = None
    due_date: Optional[str] = Field(default=None, max_length=10)
class VentureEvidenceIn(BaseModel):
    title: str = Field(min_length=2, max_length=180)
    evidence_type: Literal["customer_interview","survey","prototype_test","market_research","usage_analytics","financial_record","regulatory","other"]
    source_name: str = Field(min_length=2, max_length=160)
    source_reference: str = Field(default="", max_length=1000)
    source_url: str = Field(default="", max_length=2048)
    summary: str = Field(min_length=5, max_length=4000)
    experiment_id: Optional[str] = None
    observed_at: Optional[str] = Field(default=None, max_length=40)
    checksum_sha256: Optional[str] = Field(default=None, max_length=64)
    provenance: dict[str, str] = Field(default_factory=dict)

class VentureEvidenceUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=2, max_length=180)
    evidence_type: Optional[Literal["customer_interview","survey","prototype_test","market_research","usage_analytics","financial_record","regulatory","other"]] = None
    source_name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    source_reference: Optional[str] = Field(default=None, max_length=1000)
    source_url: Optional[str] = Field(default=None, max_length=2048)
    summary: Optional[str] = Field(default=None, min_length=5, max_length=4000)
    experiment_id: Optional[str] = None
    observed_at: Optional[str] = Field(default=None, max_length=40)
    checksum_sha256: Optional[str] = Field(default=None, max_length=64)
    provenance: Optional[dict[str, str]] = None

class VentureEvidenceReviewIn(BaseModel):
    decision: Literal["accepted","rejected","changes_requested"]
    reason: str = Field(default="", max_length=2000)

class VentureStageGateIn(BaseModel):
    proposed_business_stage: Literal["validating","building","launched","paused"]
    rationale: str = Field(min_length=5, max_length=1000)
    evidence_ids: list[str] = Field(default_factory=list, max_length=25)

class ContactIn(BaseModel):
    workspace_id: str
    name: str = Field(min_length=2, max_length=140)
    email: str = Field(default="", max_length=254)
    company: str = Field(default="", max_length=160)
    role_title: str = Field(default="", max_length=120)
    relationship: Literal["lead","customer","partner","other"] = "lead"
    notes: str = Field(default="", max_length=3000)
class OpportunityIn(BaseModel):
    workspace_id: str
    name: str = Field(min_length=2, max_length=160)
    contact_id: Optional[str] = None
    stage: Literal["qualification","proposal","negotiation","won","lost"] = "qualification"
    estimated_value_cents: Optional[int] = Field(default=None, ge=0, le=100000000000)
    currency: str = Field(default="USD", pattern=r"^[A-Z]{3}$")
    expected_close_date: Optional[str] = Field(default=None, max_length=10)
    owner_user_id: Optional[str] = None
    next_step: str = Field(default="", max_length=1000)
    follow_up_date: Optional[str] = Field(default=None, max_length=10)
    notes: str = Field(default="", max_length=3000)
class OpportunityActivityIn(BaseModel):
    activity_type: Literal["note","call","meeting","email","follow_up"] = "note"
    subject: str = Field(min_length=2, max_length=160)
    body: str = Field(default="", max_length=4000)
    occurred_at: Optional[str] = Field(default=None, max_length=35)
class MilestoneIn(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    due_date: Optional[str] = Field(default=None, max_length=10)
    status: Literal["planned","active","done","cancelled"] = "planned"
    owner_user_id: Optional[str] = None
    notes: str = Field(default="", max_length=3000)
class MilestoneUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=2, max_length=160)
    due_date: Optional[str] = Field(default=None, max_length=10)
    status: Optional[Literal["planned","active","done","cancelled"]] = None
    owner_user_id: Optional[str] = None
    notes: Optional[str] = Field(default=None, max_length=3000)
class TaskDependencyIn(BaseModel):
    depends_on_task_id: str = Field(min_length=1, max_length=100)
class ProjectIn(BaseModel):
    workspace_id: str
    name: str = Field(min_length=2, max_length=160)
    description: str = Field(default="", max_length=3000)
    owner_user_id: Optional[str] = None
    due_date: Optional[str] = Field(default=None, max_length=10)
class ProjectUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    description: Optional[str] = Field(default=None, max_length=3000)
    status: Optional[Literal["planned","active","blocked","completed","cancelled"]] = None
    owner_user_id: Optional[str] = None
    due_date: Optional[str] = Field(default=None, max_length=10)
class SOPIn(BaseModel):
    workspace_id: str
    title: str = Field(min_length=3, max_length=180)
    content: str = Field(min_length=10, max_length=12000)
class SOPVersionIn(BaseModel):
    title: str = Field(min_length=3, max_length=180)
    content: str = Field(min_length=10, max_length=12000)
class ContactUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=140)
    email: Optional[str] = Field(default=None, max_length=254)
    company: Optional[str] = Field(default=None, max_length=160)
    role_title: Optional[str] = Field(default=None, max_length=120)
    relationship: Optional[Literal["lead","customer","partner","other"]] = None
    notes: Optional[str] = Field(default=None, max_length=3000)
class OpportunityUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    contact_id: Optional[str] = None
    stage: Optional[Literal["qualification","proposal","negotiation","won","lost"]] = None
    estimated_value_cents: Optional[int] = Field(default=None, ge=0, le=100000000000)
    expected_close_date: Optional[str] = Field(default=None, max_length=10)
    owner_user_id: Optional[str] = None
    next_step: Optional[str] = Field(default=None, max_length=1000)
    follow_up_date: Optional[str] = Field(default=None, max_length=10)
    notes: Optional[str] = Field(default=None, max_length=3000)
class TaskIn(BaseModel):
    workspace_id: str
    title: str = Field(min_length=2, max_length=200)
    description: str = Field(default="", max_length=4000)
    division_id: str = "operations-center"
    priority: str = "normal"
    due_date: Optional[str] = Field(default=None, max_length=10)
    assigned_to: Optional[str] = None
class TaskUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=2, max_length=200)
    description: Optional[str] = Field(default=None, max_length=4000)
    status: Optional[str] = None
    priority: Optional[str] = None
    due_date: Optional[str] = Field(default=None, max_length=10)
    assigned_to: Optional[str] = None
class TaskCommentIn(BaseModel):
    body: str = Field(min_length=1, max_length=4000)
class CommandIn(BaseModel):
    workspace_id: str
    objective: str = Field(min_length=5, max_length=2000)
    use_ai: bool = False
    data_consent: bool = False
class PlanningCommitIn(BaseModel): confirm: Literal[True]

class AgentIn(BaseModel): workspace_id: str; spec_id: Optional[str] = None; spec_version_id: Optional[str] = None; name: Optional[str] = Field(default=None, max_length=120)
class AgentUpdate(BaseModel): status: Literal["active", "paused", "retired"]
class DivisionWorkflowIn(BaseModel):
    workspace_id: str
    objective: str = Field(min_length=5, max_length=2000)
    inputs: dict = Field(default_factory=dict)

class AutomationWorkflowIn(BaseModel):
    workspace_id: str
    name: str = Field(min_length=2, max_length=120)
    description: str = Field(default="", max_length=1000)
    trigger_type: Literal["manual","event","schedule"] = "manual"
    trigger_config: dict = Field(default_factory=dict)
    conditions: list[dict] = Field(default_factory=list, max_length=12)
    actions: list[dict] = Field(min_length=1, max_length=12)

class AutomationWorkflowRunIn(BaseModel):
    workspace_id: str
    inputs: dict = Field(default_factory=dict)

class RetentionHoldCreateIn(BaseModel):
    reason: str = Field(min_length=5,max_length=1000)
    reference: Optional[str] = Field(default=None,max_length=200)
    starts_at: Optional[str] = Field(default=None,max_length=40)
    ends_at: Optional[str] = Field(default=None,max_length=40)

class RetentionHoldReleaseIn(BaseModel):
    release_note: str = Field(default="",max_length=500)

class AutomationWorkflowReviewIn(BaseModel):
    decision: Literal["approve","reject"]
    notes: str = Field(default="", max_length=2000)

class MarketingCampaignIn(BaseModel):
    workspace_id: str
    name: str = Field(min_length=2, max_length=160)
    objective: str = Field(min_length=5, max_length=2000)
    audience: str = Field(default="", max_length=1000)
    channels: list[Literal["website","email","social","paid_ads","events","partner","other"]] = Field(default_factory=list, max_length=8)
    content_draft: str = Field(default="", max_length=12000)
    measurement_plan: str = Field(default="", max_length=3000)

class MarketingCampaignUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    objective: Optional[str] = Field(default=None, min_length=5, max_length=2000)
    audience: Optional[str] = Field(default=None, max_length=1000)
    channels: Optional[list[Literal["website","email","social","paid_ads","events","partner","other"]]] = Field(default=None, max_length=8)
    content_draft: Optional[str] = Field(default=None, max_length=12000)
    measurement_plan: Optional[str] = Field(default=None, max_length=3000)

class MarketingCampaignReviewIn(BaseModel):
    decision: Literal["approve","request_changes"]
    notes: str = Field(default="", max_length=2000)

class AgentJobReviewIn(BaseModel):
    workspace_id: str
    decision: Literal["approve", "reject"]
    notes: str = Field(default="", max_length=2000)
class WorkerClaimIn(BaseModel):
    workspace_id: str
    lease_seconds: int = Field(default=120, ge=5, le=900)
class WorkerCompleteIn(BaseModel):
    workspace_id: str
    result: dict
class WorkerFailIn(BaseModel):
    workspace_id: str
    error_code: str = Field(min_length=1, max_length=80)
class AgentDelegateIn(BaseModel):
    workspace_id: str
    target_agent_id: str = Field(min_length=1, max_length=128)
    capability_id: str = Field(min_length=1, max_length=128)
    action: str = Field(min_length=1, max_length=128)
    data_scope: str = Field(min_length=1, max_length=128)
    payload: dict = Field(default_factory=dict)
    required: bool = True
class AgentJobCancelIn(BaseModel):
    workspace_id: str
    reason: str = Field(default="", max_length=500)
class AgentToolJobIn(BaseModel):
    workspace_id: str
    agent_id: str
    tool_name: Literal["workspace.task.create"]
    arguments: dict


class AgentSpecDraftIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    role_definition: str = Field(min_length=5, max_length=5000)
    mission: str = Field(min_length=10, max_length=3000)
    instructions: list[str] = Field(default_factory=list, max_length=30)
    model_selection: Optional[str] = Field(default=None, max_length=120)
    requested_capabilities: list[str] = Field(default_factory=list, max_length=20)
    allowed_data_scopes: list[str] = Field(default_factory=list, max_length=20)
    proposed_actions: list[str] = Field(default_factory=list, max_length=20)
    human_approval_actions: list[str] = Field(default_factory=list, max_length=20)
class AgentSpecReviewIn(BaseModel): decision: Literal["approve", "request_changes"]; notes: str = Field(min_length=3, max_length=2000)
class AgentSpecRollbackIn(BaseModel): version: int = Field(ge=1)
class ApprovalIn(BaseModel): workspace_id: str; action: str = Field(min_length=3, max_length=100); summary: str = Field(min_length=5, max_length=1200)
class ApprovalUpdate(BaseModel): status: str

@app.get("/")
def home(): return FileResponse(Path(__file__).parent / "static" / "index.html")
@app.get("/account-action")
def account_action_page():
    return FileResponse(Path(__file__).parent / "static" / "account-action.html",headers={"Referrer-Policy":"no-referrer","Cache-Control":"no-store"})
@app.get("/health")
def health():
    from .db import DATABASE_URL
    return {"status":"ok", "product":"MiFounders", "version":"0.9.0-dev", "database":"postgresql" if DATABASE_URL.startswith(("postgresql://","postgres://")) else "sqlite-local"}

@app.get("/ready")
def readiness():
    from .db import DATABASE_URL, MIGRATIONS
    try:
        with connect() as conn:
            conn.execute("SELECT 1").fetchone()
            applied=one(conn,"SELECT COUNT(*) AS n FROM schema_migrations")["n"]
        expected=len(MIGRATIONS)
        if applied<expected: return JSONResponse(status_code=503,content={"status":"not_ready","reason":"migrations_incomplete"})
        return {"status":"ready","database":"postgresql" if DATABASE_URL.startswith(("postgresql://","postgres://")) else "sqlite-local","migrations_applied":applied}
    except Exception as exc:
        AUTH_LOG.warning("readiness check failed (%s)",type(exc).__name__)
        return JSONResponse(status_code=503,content={"status":"not_ready","reason":"database_unavailable"})

@app.post("/api/auth/register")
def register(body: RegisterIn, request: Request, response: Response, background_tasks: BackgroundTasks):
    if os.getenv("MIFOUNDERS_BETA_INVITE_ONLY", "false").lower() == "true":
        allowed_emails={value.strip().lower() for value in os.getenv("MIFOUNDERS_BETA_ALLOWED_EMAILS","").split(",") if value.strip()}
        if body.email.strip().lower() not in allowed_emails:
            raise HTTPException(403, "MiFounders beta access is invite-only")
    if os.getenv("MIFOUNDERS_REQUIRE_VERIFIED_EMAIL", "false").lower() == "true" and not email_delivery_configured():
        raise HTTPException(503, "Email verification is required but transactional email is not configured")
    user_id, org_id, workspace_id = uid(), uid(), uid()
    verification_token = None
    with connect() as conn:
        if one(conn, "SELECT id FROM users WHERE email=?", (body.email.lower(),)):
            raise HTTPException(409, "An account with this email already exists")
        conn.execute("INSERT INTO users(id,email,name,password_hash,created_at,email_verified_at) VALUES(?,?,?,?,?,?)", (user_id, body.email.lower(), body.name.strip(), password_hash(body.password), now(), None))
        conn.execute("INSERT INTO organizations VALUES(?,?,?)", (org_id, body.organization_name.strip(), now()))
        conn.execute("INSERT INTO memberships VALUES(?,?,?)", (user_id, org_id, "owner"))
        conn.execute("INSERT INTO workspaces VALUES(?,?,?,?)", (workspace_id, org_id, "My first workspace", now()))
        audit(conn, user_id, org_id, workspace_id, "account.registered", {"email": body.email.lower()})
        token = secrets.token_urlsafe(40)
        conn.execute("INSERT INTO sessions VALUES(?,?,?,?)", (token_digest(token), user_id, (datetime.now(timezone.utc)+timedelta(hours=12)).isoformat(), now()))
        if email_delivery_configured(): verification_token = new_email_action(conn,user_id,"verify_email")
    if verification_token:
        background_tasks.add_task(deliver_action_email,body.email.lower(),"verify_email",verification_token,user_id)
    set_session_cookies(response, request, token)
    return {"csrf_token":csrf_for_session(token),"user":{"id":user_id,"name":body.name.strip(),"email":body.email.lower(),"email_verified_at":None},"workspace_id":workspace_id,"email_delivery_configured":email_delivery_configured(),"verification_email_queued":bool(verification_token)}

@app.post("/api/auth/login")
def login(body: LoginIn, request: Request, response: Response):
    fingerprint = login_fingerprint(request, body.email)
    limited = invalid = False
    user_row = ws = None
    with connect() as conn:
        if login_is_limited(conn, fingerprint):
            limited = True
        else:
            user_row = one(conn, "SELECT * FROM users WHERE email=?", (body.email.lower(),))
            if not user_row or not password_ok(body.password, user_row["password_hash"]):
                record_login_failure(conn, fingerprint)
                invalid = True
            else:
                conn.execute("DELETE FROM auth_rate_limits WHERE fingerprint=?", (fingerprint,))
                token = secrets.token_urlsafe(40)
                conn.execute("INSERT INTO sessions VALUES(?,?,?,?)", (token_digest(token), user_row["id"], (datetime.now(timezone.utc)+timedelta(hours=12)).isoformat(), now()))
                ws = one(conn, "SELECT w.id FROM workspaces w JOIN memberships m ON m.organization_id=w.organization_id WHERE m.user_id=? ORDER BY w.created_at LIMIT 1", (user_row["id"],))
    if limited: raise HTTPException(429, "Too many sign-in attempts. Try again after 15 minutes.", headers={"Retry-After":"900"})
    if invalid: raise HTTPException(401, "Email or password is incorrect")
    set_session_cookies(response, request, token)
    return {"csrf_token":csrf_for_session(token),"user":{"id":user_row["id"],"name":user_row["name"],"email":user_row["email"],"email_verified_at":user_row["email_verified_at"]},"workspace_id":ws["id"] if ws else None}

@app.get("/api/auth/me")
def me(user=Depends(get_user)):
    with connect() as conn:
        workspaces = many(conn, "SELECT w.id,w.name,w.organization_id,m.role FROM workspaces w JOIN memberships m ON m.organization_id=w.organization_id WHERE m.user_id=? ORDER BY w.created_at", (user["id"],))
    return {"user":{k:user[k] for k in ("id","email","name","email_verified_at")},"csrf_token":user.get("_csrf_token"),"workspaces":workspaces,"email_delivery_configured":email_delivery_configured(),"require_email_verification":os.getenv("MIFOUNDERS_REQUIRE_VERIFIED_EMAIL","false").lower()=="true"}

@app.get("/api/organizations")
def list_my_organizations(user=Depends(get_user)):
    """Return only organizations where the signed-in user can administer workspaces."""
    with connect() as conn:
        return many(conn,"""SELECT o.id,o.name,m.role FROM organizations o
            JOIN memberships m ON m.organization_id=o.id
            WHERE m.user_id=? AND m.role IN ('owner','admin') ORDER BY o.name,o.id""",(user["id"],))

@app.post("/api/auth/verification/request", status_code=202)
def request_verification(request: Request, background_tasks: BackgroundTasks, user=Depends(get_user)):
    queued = False
    fingerprint = auth_action_fingerprint(request,"verify_email",user["id"])
    with connect() as conn:
        limited = throttle_action(conn,fingerprint)
        if not limited and not user.get("email_verified_at") and email_delivery_configured():
            token = new_email_action(conn,user["id"],"verify_email")
            background_tasks.add_task(deliver_action_email,user["email"],"verify_email",token,user["id"])
            queued = True
    return {"message":"If verification email delivery is configured, a one-time link will be sent.","queued":queued}

@app.post("/api/auth/verification/confirm")
def confirm_verification(body: EmailActionTokenIn, request: Request):
    digest = hashlib.sha256(body.token.encode()).hexdigest(); stamp=now()
    with connect() as conn:
        row = one(conn,"UPDATE email_action_tokens SET consumed_at=? WHERE token_hash=? AND purpose='verify_email' AND consumed_at IS NULL AND expires_at>? RETURNING user_id",(stamp,digest,stamp))
        if not row: raise HTTPException(400,"That link is invalid or expired. Request a new one.")
        conn.execute("UPDATE users SET email_verified_at=? WHERE id=?",(stamp,row["user_id"]))
    return {"verified":True,"message":"Email verified. You can return to MiFounders."}

@app.post("/api/auth/password-reset/request", status_code=202)
def request_password_reset(body: PasswordResetRequestIn, request: Request, background_tasks: BackgroundTasks):
    fingerprint=auth_action_fingerprint(request,"reset_password",body.email)
    with connect() as conn:
        limited=throttle_action(conn,fingerprint)
        user_row=one(conn,"SELECT id,email FROM users WHERE email=?",(body.email.lower(),)) if not limited else None
        if user_row and email_delivery_configured():
            token=new_email_action(conn,user_row["id"],"reset_password")
            background_tasks.add_task(deliver_action_email,user_row["email"],"reset_password",token,user_row["id"])
    return {"message":"If that account exists and email delivery is configured, a reset link will be sent."}

@app.post("/api/auth/password-reset/confirm")
def confirm_password_reset(body: PasswordResetIn, request: Request, response: Response, background_tasks: BackgroundTasks):
    digest=hashlib.sha256(body.token.encode()).hexdigest(); stamp=now()
    with connect() as conn:
        row=one(conn,"UPDATE email_action_tokens SET consumed_at=? WHERE token_hash=? AND purpose='reset_password' AND consumed_at IS NULL AND expires_at>? RETURNING user_id",(stamp,digest,stamp))
        if not row: raise HTTPException(400,"That link is invalid or expired. Request a new one.")
        user=one(conn,"SELECT email FROM users WHERE id=?",(row["user_id"],))
        conn.execute("UPDATE users SET password_hash=? WHERE id=?",(password_hash(body.password),row["user_id"]))
        conn.execute("DELETE FROM sessions WHERE user_id=?",(row["user_id"],))
    response.delete_cookie("mf_session",path="/",httponly=True,samesite="lax",secure=secure_cookie_enabled(request))
    if user: background_tasks.add_task(send_password_changed_notice,user["email"])
    return {"reset":True,"message":"Password updated. Sign in with your new password."}

@app.post("/api/auth/logout")
def logout(request: Request, response: Response, authorization: Optional[str] = Header(default=None), user=Depends(get_user)):
    token = authorization[7:] if authorization and authorization.startswith("Bearer ") else request.cookies.get("mf_session")
    if token:
        with connect() as conn: conn.execute("DELETE FROM sessions WHERE token_hash=?", (token_digest(token),))
    response.delete_cookie("mf_session", path="/", httponly=True, samesite="lax", secure=secure_cookie_enabled(request))
    return {"ok":True}

@app.get("/api/auth/sessions")
def list_sessions(request:Request,user=Depends(get_user)):
    current=request.cookies.get("mf_session")
    current_hash=token_digest(current) if current else None
    with connect() as conn:
        rows=many(conn,"SELECT created_at,expires_at,token_hash FROM sessions WHERE user_id=? AND expires_at>? ORDER BY created_at DESC",(user["id"],now()))
        return [{"created_at":r["created_at"],"expires_at":r["expires_at"],"current":bool(current_hash and hmac.compare_digest(r["token_hash"],current_hash))} for r in rows]

@app.post("/api/auth/sessions/rotate")
def rotate_current_session(request:Request,response:Response,user=Depends(get_user)):
    current=request.cookies.get("mf_session")
    if not current: raise HTTPException(400,"Session rotation is available for browser-cookie sessions")
    replacement=secrets.token_urlsafe(40); stamp=now(); expiry=(datetime.now(timezone.utc)+timedelta(hours=12)).isoformat()
    with connect() as conn:
        changed=one(conn,"UPDATE sessions SET token_hash=?,expires_at=?,created_at=? WHERE token_hash=? AND user_id=? AND expires_at>? RETURNING user_id",(token_digest(replacement),expiry,stamp,token_digest(current),user["id"],stamp))
        if not changed: raise HTTPException(401,"Session expired; sign in again")
    set_session_cookies(response,request,replacement)
    return {"ok":True,"csrf_token":csrf_for_session(replacement),"expires_at":expiry}

@app.post("/api/auth/sessions/revoke-others")
def revoke_other_sessions(request:Request,user=Depends(get_user)):
    current=request.cookies.get("mf_session")
    if not current: raise HTTPException(400,"Session management is available for browser-cookie sessions")
    with connect() as conn:
        result=conn.execute("DELETE FROM sessions WHERE user_id=? AND token_hash<>?",(user["id"],token_digest(current)))
        return {"ok":True,"revoked_count":result.rowcount}

@app.get("/api/divisions")
def divisions(user=Depends(get_user)): return DIVISIONS

@app.get("/api/divisions/workflows")
def division_workflow_catalog(user=Depends(get_user)):
    return {"items": DIVISION_WORKFLOWS, "execution_enabled": False,
            "note": "Each workflow creates a persistent approval-gated job; no external side effects are enabled."}

@app.get("/api/workspaces/{workspace_id}/workforce/registry")
def workspace_workforce_registry(workspace_id: str, user=Depends(get_user)):
    with connect() as conn:
        member_workspace(conn, user["id"], workspace_id)
        instances = many(conn, "SELECT id,spec_id,name,status,spec_version,custom_specification_id FROM agents WHERE workspace_id=? ORDER BY created_at", (workspace_id,))
    by_spec = {}
    for item in instances:
        by_spec.setdefault(item["spec_id"], []).append(item)
    registry = []
    for spec in AGENT_SPECS:
        registry.append({**spec, "instances": by_spec.get(spec["id"], []),
                         "workflow": WORKFLOW_BY_DIVISION.get(spec["division"]),
                         "registered": bool(by_spec.get(spec["id"]))})
    return {"agents": registry, "capabilities": AGENT_CAPABILITIES,
            "divisions": DIVISION_WORKFLOWS, "execution_enabled": False,
            "runtime": "persistent-jobs-with-human-approval"}


def _prepare_division_job(workspace_id: str, division_id: str, objective: str, inputs: dict, requested_by: str):
    workflow = WORKFLOW_BY_DIVISION.get(division_id)
    if not workflow:
        raise HTTPException(404, "Division workflow not found")
    if len(json.dumps(inputs, default=str)) > 12000:
        raise HTTPException(422, "Workflow inputs must be no larger than 12 KB")
    spec = next((item for item in AGENT_SPECS if item["id"] == workflow["agent_spec_id"]), None)
    if not spec:
        raise HTTPException(500, "Workflow agent specification is unavailable")
    prepared = prepare_job(
        agent_id=spec["id"], capability_id="division.workflow.draft",
        action="draft_division_workflow", data_scope="workspace_summary",
        payload={"division_id": division_id, "workflow_id": workflow["id"],
                 "workflow_name": workflow["name"], "workflow_version": workflow["version"], "objective": objective.strip(),
                 "inputs": inputs, "steps": workflow["steps"], "expected_outputs": workflow["outputs"]},
        requested_by=requested_by, agent_specs=AGENT_SPECS,
        capability_catalog=AGENT_CAPABILITIES,
        grants={spec["id"]: spec.get("capability_grants", [])})
    return prepared, workflow

@app.post("/api/divisions/{division_id}/workflows", status_code=201)
def create_division_workflow(division_id: str, body: DivisionWorkflowIn,
                             idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
                             user=Depends(get_user)):
    workflow = WORKFLOW_BY_DIVISION.get(division_id)
    if not workflow:
        raise HTTPException(404, "Division workflow not found")
    with connect() as conn:
        ws = member_workspace(conn, user["id"], body.workspace_id)
        editor_required(ws)
        agent = one(conn, "SELECT * FROM agents WHERE workspace_id=? AND spec_id=? AND status='active' ORDER BY created_at LIMIT 1",
                    (body.workspace_id, workflow["agent_spec_id"]))
        if not agent:
            raise HTTPException(409, "Activate the division's assigned founding agent before starting this workflow")
        try:
            prepared, _ = _prepare_division_job(body.workspace_id, division_id, body.objective, body.inputs, user["id"])
        except RuntimePolicyError as exc:
            raise HTTPException(403, str(exc))
        prepared["agent_id"] = agent["id"]
        try:
            job = persist_agent_job(prepared, workspace_id=body.workspace_id, idempotency_key=idempotency_key)
        except JobStoreError as exc:
            raise HTTPException(409, str(exc))
        audit(conn, user["id"], ws["organization_id"], body.workspace_id, "division.workflow_job_created",
              {"job_id": job["id"], "division_id": division_id, "workflow_id": workflow["id"],
               "agent_id": agent["id"], "payload_sha256": job["payload_sha256"]})
        return {"job": job, "workflow": workflow, "execution_enabled": False}

def _automation_scalar(value):
    return value is None or isinstance(value,(str,int,float,bool))

def _automation_normalize(body: AutomationWorkflowIn):
    trigger_config=body.trigger_config
    if body.trigger_type=="manual" and trigger_config:
        raise HTTPException(422,"Manual triggers do not accept trigger configuration.")
    if body.trigger_type=="event":
        allowed_events={"task.created","business.created","opportunity.created","opportunity.stage_changed","project.created","marketing.campaign_submitted","sop.published","people.team_created"}
        if set(trigger_config)!={"event_type"} or trigger_config.get("event_type") not in allowed_events:
            raise HTTPException(422,"Choose a supported internal audit event trigger.")
    if body.trigger_type=="schedule":
        interval=trigger_config.get("interval_minutes")
        if set(trigger_config)!={"interval_minutes"} or isinstance(interval,bool) or not isinstance(interval,int) or not 60<=interval<=10080:
            raise HTTPException(422,"Schedule triggers require interval_minutes from 60 to 10080; schedules use UTC.")
    conditions=[]
    for item in body.conditions:
        if set(item)!={"field","operator","value"}:
            raise HTTPException(422,"Each condition must contain only field, operator and value.")
        field=item.get("field")
        if not isinstance(field,str) or not field.startswith("input.") or not field[6:].replace("_","").isalnum() or len(field)>80:
            raise HTTPException(422,"Conditions may reference only simple input.field names.")
        op=item.get("operator"); value=item.get("value")
        if op not in {"equals","not_equals","contains","in"}:
            raise HTTPException(422,"Unsupported condition operator.")
        if op=="in":
            if not isinstance(value,list) or not 1<=len(value)<=20 or not all(_automation_scalar(x) for x in value):
                raise HTTPException(422,"The 'in' operator requires a list of up to 20 simple values.")
        elif not _automation_scalar(value) or (isinstance(value,str) and len(value)>500):
            raise HTTPException(422,"Condition values must be simple values of at most 500 characters.")
        if op=="contains" and not isinstance(value,str):
            raise HTTPException(422,"The 'contains' operator requires a text value.")
        conditions.append({"field":field,"operator":op,"value":value})
    actions=[]
    valid_divisions={d["id"] for d in DIVISIONS}
    for item in body.actions:
        if not isinstance(item,dict):
            raise HTTPException(422,"Each action must be a structured object.")
        kind=item.get("type")
        if kind=="draft_task":
            if set(item)-{"type","title","description","division_id"}:
                raise HTTPException(422,"Task draft actions contain unsupported fields.")
            title=item.get("title"); description=item.get("description",""); division=item.get("division_id")
            if not isinstance(title,str) or not 2<=len(title.strip())<=160 or not isinstance(description,str) or len(description)>2000 or division not in valid_divisions:
                raise HTTPException(422,"Task draft action requires a title, optional description and valid division.")
            actions.append({"type":kind,"title":title.strip(),"description":description,"division_id":division})
        elif kind=="draft_agent_job":
            if set(item)-{"type","objective","division_id"}:
                raise HTTPException(422,"Agent job draft actions contain unsupported fields.")
            objective=item.get("objective"); division=item.get("division_id")
            if not isinstance(objective,str) or not 5<=len(objective.strip())<=2000 or division not in valid_divisions:
                raise HTTPException(422,"Agent job draft action requires an objective and valid division.")
            actions.append({"type":kind,"objective":objective.strip(),"division_id":division})
        elif kind=="request_approval":
            if set(item)-{"type","summary"}:
                raise HTTPException(422,"Approval request actions contain unsupported fields.")
            summary=item.get("summary")
            if not isinstance(summary,str) or not 5<=len(summary.strip())<=1000:
                raise HTTPException(422,"Approval request action requires a 5–1000 character summary.")
            actions.append({"type":kind,"summary":summary.strip()})
        else:
            raise HTTPException(422,"Action type is not in the reviewed internal action catalog.")
    content={"name":body.name.strip(),"description":body.description.strip(),"trigger_type":body.trigger_type,
        "trigger_config":trigger_config,"conditions":conditions,"actions":actions,"approval_policy":"always"}
    encoded=json.dumps(content,sort_keys=True,separators=(",",":"),ensure_ascii=False)
    if len(encoded)>16000: raise HTTPException(422,"Workflow definition is too large.")
    content["content_sha256"]=hashlib.sha256(encoded.encode()).hexdigest()
    return content

def _automation_version(row):
    item=dict(row)
    for field in ("trigger_config_json","conditions_json","actions_json"):
        raw=item.pop(field)
        item[field.removesuffix("_json")]=json.loads(raw)
    return item

@app.get("/api/automation/workflows")
def list_automation_workflows(workspace_id:str,user=Depends(get_user)):
    with connect() as conn:
        member_workspace(conn,user["id"],workspace_id)
        rows=many(conn,"""SELECT w.id,w.workspace_id,w.name,w.description,w.status,w.current_version,w.next_trigger_at,w.last_triggered_at,w.created_by,w.updated_by,w.created_at,w.updated_at,
            v.id AS version_id,v.trigger_type,v.trigger_config_json,v.conditions_json,v.actions_json,v.approval_policy,v.content_sha256,v.state AS version_state,v.created_at AS version_created_at
            FROM automation_workflows w JOIN automation_workflow_versions v ON v.workflow_id=w.id AND v.version=w.current_version
            WHERE w.workspace_id=? ORDER BY w.updated_at DESC""",(workspace_id,))
        return [_automation_version(row) for row in rows]

@app.get("/api/automation/workflows/{workflow_id}/versions")
def list_automation_workflow_versions(workflow_id:str,workspace_id:str,user=Depends(get_user)):
    with connect() as conn:
        member_workspace(conn,user["id"],workspace_id)
        rows=many(conn,"""SELECT v.* FROM automation_workflow_versions v JOIN automation_workflows w ON w.id=v.workflow_id
            WHERE w.id=? AND w.workspace_id=? ORDER BY v.version DESC""",(workflow_id,workspace_id))
        return [_automation_version(row) for row in rows]

@app.post("/api/automation/workflows",status_code=201)
def create_automation_workflow(body:AutomationWorkflowIn,user=Depends(get_user)):
    content=_automation_normalize(body)
    with connect() as conn:
        ws=member_workspace(conn,user["id"],body.workspace_id); owner_required(ws)
        duplicate=one(conn,"SELECT id FROM automation_workflows WHERE workspace_id=? AND lower(name)=lower(?)",(body.workspace_id,content["name"]))
        if duplicate: raise HTTPException(409,"A workflow with this name already exists in the workspace.")
        workflow_id=uid(); version_id=uid(); stamp=now()
        conn.execute("""INSERT INTO automation_workflows(id,workspace_id,name,description,status,current_version,created_by,updated_by,created_at,updated_at)
            VALUES(?,?,?,?,'draft',1,?,?,?,?)""",(workflow_id,body.workspace_id,content["name"],content["description"],user["id"],user["id"],stamp,stamp))
        conn.execute("""INSERT INTO automation_workflow_versions(id,workflow_id,version,trigger_type,trigger_config_json,conditions_json,actions_json,approval_policy,content_sha256,state,author_id,created_at,updated_at)
            VALUES(?,?,1,?,?,?,?,?,?,'draft',?,?,?)""",(version_id,workflow_id,content["trigger_type"],json.dumps(content["trigger_config"],sort_keys=True),json.dumps(content["conditions"],sort_keys=True),json.dumps(content["actions"],sort_keys=True),content["approval_policy"],content["content_sha256"],user["id"],stamp,stamp))
        audit(conn,user["id"],ws["organization_id"],body.workspace_id,"automation.workflow_created",{"workflow_id":workflow_id,"version":1,"content_sha256":content["content_sha256"]})
        return {"id":workflow_id,"version_id":version_id,"version":1,"status":"draft","content_sha256":content["content_sha256"],"execution_enabled":False}

@app.patch("/api/automation/workflows/{workflow_id}")
def update_automation_workflow(workflow_id:str,body:AutomationWorkflowIn,user=Depends(get_user)):
    content=_automation_normalize(body)
    with connect() as conn:
        ws=member_workspace(conn,user["id"],body.workspace_id); owner_required(ws)
        workflow=one(conn,"SELECT * FROM automation_workflows WHERE id=? AND workspace_id=?",(workflow_id,body.workspace_id))
        if not workflow: raise HTTPException(404,"Automation workflow not found")
        version=one(conn,"SELECT * FROM automation_workflow_versions WHERE workflow_id=? AND version=?",(workflow_id,workflow["current_version"]))
        if not version or version["state"]!="draft": raise HTTPException(409,"Only the current draft version can be edited; create a new version first.")
        stamp=now()
        conn.execute("""UPDATE automation_workflow_versions SET trigger_type=?,trigger_config_json=?,conditions_json=?,actions_json=?,approval_policy='always',content_sha256=?,updated_at=? WHERE id=? AND state='draft'""",
            (content["trigger_type"],json.dumps(content["trigger_config"],sort_keys=True),json.dumps(content["conditions"],sort_keys=True),json.dumps(content["actions"],sort_keys=True),content["content_sha256"],stamp,version["id"]))
        conn.execute("UPDATE automation_workflows SET name=?,description=?,updated_by=?,updated_at=? WHERE id=?",(content["name"],content["description"],user["id"],stamp,workflow_id))
        audit(conn,user["id"],ws["organization_id"],body.workspace_id,"automation.workflow_updated",{"workflow_id":workflow_id,"version":workflow["current_version"],"content_sha256":content["content_sha256"]})
        return {"id":workflow_id,"version":workflow["current_version"],"status":"draft","content_sha256":content["content_sha256"],"execution_enabled":False}

@app.post("/api/automation/workflows/{workflow_id}/versions",status_code=201)
def create_automation_workflow_version(workflow_id:str,body:AutomationWorkflowIn,user=Depends(get_user)):
    content=_automation_normalize(body)
    with connect() as conn:
        ws=member_workspace(conn,user["id"],body.workspace_id); owner_required(ws)
        workflow=one(conn,"SELECT * FROM automation_workflows WHERE id=? AND workspace_id=?",(workflow_id,body.workspace_id))
        if not workflow: raise HTTPException(404,"Automation workflow not found")
        current=one(conn,"SELECT state FROM automation_workflow_versions WHERE workflow_id=? AND version=?",(workflow_id,workflow["current_version"]))
        if current and current["state"]=="draft": raise HTTPException(409,"Finish or publish the current draft before creating another version.")
        version=int(workflow["current_version"])+1; version_id=uid(); stamp=now()
        conn.execute("""INSERT INTO automation_workflow_versions(id,workflow_id,version,trigger_type,trigger_config_json,conditions_json,actions_json,approval_policy,content_sha256,state,author_id,created_at,updated_at)
            VALUES(?,?,?,?,?,?,?,?,?,'draft',?,?,?)""",(version_id,workflow_id,version,content["trigger_type"],json.dumps(content["trigger_config"],sort_keys=True),json.dumps(content["conditions"],sort_keys=True),json.dumps(content["actions"],sort_keys=True),content["approval_policy"],content["content_sha256"],user["id"],stamp,stamp))
        conn.execute("UPDATE automation_workflows SET name=?,description=?,status='draft',current_version=?,updated_by=?,updated_at=? WHERE id=?",(content["name"],content["description"],version,user["id"],stamp,workflow_id))
        audit(conn,user["id"],ws["organization_id"],body.workspace_id,"automation.workflow_version_created",{"workflow_id":workflow_id,"version":version,"content_sha256":content["content_sha256"]})
        return {"id":workflow_id,"version_id":version_id,"version":version,"status":"draft","content_sha256":content["content_sha256"],"execution_enabled":False}

@app.post("/api/automation/workflows/{workflow_id}/publish")
def publish_automation_workflow(workflow_id:str,workspace_id:str,user=Depends(get_user)):
    with connect() as conn:
        ws=member_workspace(conn,user["id"],workspace_id); owner_required(ws)
        workflow=one(conn,"SELECT * FROM automation_workflows WHERE id=? AND workspace_id=?",(workflow_id,workspace_id))
        if not workflow: raise HTTPException(404,"Automation workflow not found")
        version=one(conn,"SELECT * FROM automation_workflow_versions WHERE workflow_id=? AND version=?",(workflow_id,workflow["current_version"]))
        if not version or version["state"]!="draft": raise HTTPException(409,"Only the current draft can be published.")
        stamp=now()
        conn.execute("UPDATE automation_workflow_versions SET state='superseded',updated_at=? WHERE workflow_id=? AND state='published'",(stamp,workflow_id))
        changed=one(conn,"UPDATE automation_workflow_versions SET state='published',published_at=?,updated_at=? WHERE id=? AND state='draft' RETURNING id",(stamp,stamp,version["id"]))
        if not changed: raise HTTPException(409,"Workflow version changed concurrently.")
        next_trigger_at=None
        if version["trigger_type"]=="schedule":
            interval=json.loads(version["trigger_config_json"])["interval_minutes"]
            next_trigger_at=(datetime.now(timezone.utc)+timedelta(minutes=interval)).isoformat()
        conn.execute("UPDATE automation_workflows SET status='published',next_trigger_at=?,last_triggered_at=NULL,updated_by=?,updated_at=? WHERE id=?",(next_trigger_at,user["id"],stamp,workflow_id))
        audit(conn,user["id"],ws["organization_id"],workspace_id,"automation.workflow_published",{"workflow_id":workflow_id,"version":workflow["current_version"],"content_sha256":version["content_sha256"]})
        return {"id":workflow_id,"version":workflow["current_version"],"status":"published","execution_enabled":False}

@app.post("/api/automation/workflows/{workflow_id}/runs",status_code=201)
def create_automation_workflow_run(workflow_id:str,body:AutomationWorkflowRunIn,
        idempotency_key:Optional[str]=Header(default=None,alias="Idempotency-Key"),user=Depends(get_user)):
    if idempotency_key is not None and (not idempotency_key.strip() or len(idempotency_key)>200):
        raise HTTPException(422,"Invalid idempotency key.")
    encoded_inputs=json.dumps(body.inputs,sort_keys=True,separators=(",",":"),ensure_ascii=False)
    if len(encoded_inputs)>8000: raise HTTPException(422,"Workflow run inputs are too large.")
    with connect() as conn:
        ws=member_workspace(conn,user["id"],body.workspace_id); editor_required(ws)
        workflow=one(conn,"SELECT * FROM automation_workflows WHERE id=? AND workspace_id=?",(workflow_id,body.workspace_id))
        if not workflow: raise HTTPException(404,"Automation workflow not found")
        version=one(conn,"SELECT * FROM automation_workflow_versions WHERE workflow_id=? AND version=?",(workflow_id,workflow["current_version"]))
        if not version or version["state"]!="published": raise HTTPException(409,"Publish a workflow version before starting a run.")
        if version["trigger_type"]!="manual": raise HTTPException(409,"Only manual-trigger workflows can be started directly; this workflow is event/schedule driven.")
        conditions=json.loads(version["conditions_json"]); actions=json.loads(version["actions_json"])
        passed=True
        for condition in conditions:
            key=condition["field"][6:]; actual=body.inputs.get(key); expected=condition["value"]; op=condition["operator"]
            if op=="equals": matched=actual==expected
            elif op=="not_equals": matched=actual!=expected
            elif op=="contains": matched=isinstance(actual,str) and expected in actual
            else: matched=actual in expected if isinstance(expected,list) else False
            if not matched: passed=False; break
        snapshot={"workflow_id":workflow_id,"workflow_name":workflow["name"],"version":version["version"],
            "workflow_content_sha256":version["content_sha256"],"trigger_type":"manual","trigger_config":{},
            "conditions":conditions,"actions":actions,"approval_policy":"always"}
        payload={"snapshot":snapshot,"inputs":body.inputs,"condition_matched":passed}
        payload_json=json.dumps(payload,sort_keys=True,separators=(",",":"),ensure_ascii=False)
        digest=hashlib.sha256(payload_json.encode()).hexdigest()
        if idempotency_key:
            existing=one(conn,"SELECT * FROM automation_workflow_runs WHERE workspace_id=? AND idempotency_key=?",(body.workspace_id,idempotency_key))
            if existing:
                if existing["payload_sha256"]!=digest: raise HTTPException(409,"Idempotency key was already used for a different workflow run.")
                return {"id":existing["id"],"status":existing["status"],"payload_sha256":digest,"idempotent_replay":True,"execution_enabled":False}
        run_id=uid(); stamp=now(); status="awaiting_approval" if passed else "skipped_condition"
        conn.execute("""INSERT INTO automation_workflow_runs(id,workspace_id,workflow_id,workflow_version_id,requested_by,status,inputs_json,snapshot_json,payload_sha256,idempotency_key,created_at,updated_at)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",(run_id,body.workspace_id,workflow_id,version["id"],user["id"],status,encoded_inputs,json.dumps(snapshot,sort_keys=True),digest,idempotency_key,stamp,stamp))
        audit(conn,user["id"],ws["organization_id"],body.workspace_id,"automation.workflow_run_created",{"run_id":run_id,"workflow_id":workflow_id,"version":version["version"],"status":status,"payload_sha256":digest})
        return {"id":run_id,"status":status,"payload_sha256":digest,"approval_required":passed,"execution_enabled":False,
            "note":"A matching run waits for independent approval. Approval records authorization only; it does not execute actions."}

@app.get("/api/automation/runs")
def list_automation_workflow_runs(workspace_id:str,user=Depends(get_user)):
    with connect() as conn:
        member_workspace(conn,user["id"],workspace_id)
        rows=many(conn,"""SELECT r.id,r.workflow_id,w.name AS workflow_name,r.workflow_version_id,r.requested_by,r.status,r.inputs_json,r.snapshot_json,r.payload_sha256,r.reviewer_id,r.review_notes,r.reviewed_at,r.created_at,r.updated_at
            FROM automation_workflow_runs r JOIN automation_workflows w ON w.id=r.workflow_id
            WHERE r.workspace_id=? ORDER BY r.created_at DESC LIMIT 200""",(workspace_id,))
        for row in rows:
            row["inputs"]=json.loads(row.pop("inputs_json")); row["snapshot"]=json.loads(row.pop("snapshot_json"))
        return rows

@app.post("/api/automation/runs/{run_id}/review")
def review_automation_workflow_run(run_id:str,body:AutomationWorkflowReviewIn,user=Depends(get_user)):
    with connect() as conn:
        run=one(conn,"SELECT * FROM automation_workflow_runs WHERE id=?",(run_id,))
        if not run: raise HTTPException(404,"Automation workflow run not found")
        ws=member_workspace(conn,user["id"],run["workspace_id"]); owner_required(ws)
        if run["status"]!="awaiting_approval": raise HTTPException(409,"Workflow run is not awaiting approval.")
        if run["requested_by"]==user["id"]: raise HTTPException(403,"The requester cannot approve their own workflow run.")
        snapshot=json.loads(run["snapshot_json"]); digest=hashlib.sha256(json.dumps({"snapshot":snapshot,"inputs":json.loads(run["inputs_json"]),"condition_matched":True},sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()).hexdigest()
        if digest!=run["payload_sha256"]: raise HTTPException(409,"Workflow run snapshot integrity check failed.")
        decision="approved_not_executed" if body.decision=="approve" else "rejected"; stamp=now()
        changed=one(conn,"UPDATE automation_workflow_runs SET status=?,reviewer_id=?,review_notes=?,reviewed_at=?,updated_at=? WHERE id=? AND status='awaiting_approval' RETURNING id",
            (decision,user["id"],body.notes.strip(),stamp,stamp,run_id))
        if not changed: raise HTTPException(409,"Workflow run changed concurrently.")
        audit(conn,user["id"],ws["organization_id"],run["workspace_id"],"automation.workflow_run_reviewed",{"run_id":run_id,"decision":body.decision,"payload_sha256":run["payload_sha256"],"execution_enabled":False})
        return {"id":run_id,"status":decision,"execution_enabled":False,"note":"Approval is recorded for the exact workflow snapshot. Actions remain unexecuted."}

@app.get("/api/automation/events")
def list_automation_event_outbox(workspace_id:str,user=Depends(get_user)):
    with connect() as conn:
        member_workspace(conn,user["id"],workspace_id)
        return many(conn,"""SELECT id,audit_event_id,workflow_version_id,workflow_name,event_type,status,attempts,
            available_at,lease_expires_at,last_error,created_at,processed_at
            FROM automation_event_outbox WHERE workspace_id=? ORDER BY created_at DESC LIMIT 100""",(workspace_id,))

@app.post("/api/automation/events/{outbox_id}/retry")
def retry_automation_event(outbox_id:str,user=Depends(get_user)):
    with connect() as conn:
        row=one(conn,"SELECT * FROM automation_event_outbox WHERE id=?",(outbox_id,))
        if not row: raise HTTPException(404,"Automation event not found")
        ws=member_workspace(conn,user["id"],row["workspace_id"]); owner_required(ws)
        if row["status"]!="dead_letter": raise HTTPException(409,"Only a dead-lettered automation event can be retried.")
        stamp=now()
        changed=one(conn,"""UPDATE automation_event_outbox SET status='pending',attempts=0,available_at=?,
            claimed_by=NULL,lease_expires_at=NULL,last_error=NULL,processed_at=NULL
            WHERE id=? AND status='dead_letter' RETURNING id""",(stamp,outbox_id))
        if not changed: raise HTTPException(409,"Automation event state changed concurrently.")
        audit(conn,user["id"],ws["organization_id"],row["workspace_id"],"automation.event_requeued",
              {"outbox_id":outbox_id,"audit_event_id":row["audit_event_id"],"workflow_version_id":row["workflow_version_id"]})
        return {"id":outbox_id,"status":"pending","execution_enabled":False,"note":"The original event snapshot was requeued; any resulting run still requires independent approval."}

@app.post("/api/automation/runs/{run_id}/cancel")
def cancel_automation_workflow_run(run_id:str,user=Depends(get_user)):
    with connect() as conn:
        run=one(conn,"SELECT * FROM automation_workflow_runs WHERE id=?",(run_id,))
        if not run: raise HTTPException(404,"Automation workflow run not found")
        ws=member_workspace(conn,user["id"],run["workspace_id"])
        if run["requested_by"]!=user["id"] and ws["role"] not in {"owner","admin"}:
            raise HTTPException(403,"Only the requester or an owner/admin can cancel this run.")
        if run["status"]!="awaiting_approval": raise HTTPException(409,"Only a pending workflow run can be cancelled.")
        stamp=now()
        changed=one(conn,"UPDATE automation_workflow_runs SET status='cancelled',updated_at=? WHERE id=? AND status='awaiting_approval' RETURNING id",(stamp,run_id))
        if not changed: raise HTTPException(409,"Workflow run changed concurrently.")
        audit(conn,user["id"],ws["organization_id"],run["workspace_id"],"automation.workflow_run_cancelled",{"run_id":run_id,"payload_sha256":run["payload_sha256"]})
        return {"id":run_id,"status":"cancelled","execution_enabled":False}

@app.get("/api/admin/workers/health")
def admin_worker_health(workspace_id: str, user=Depends(get_user)):
    with connect() as conn:
        ws=member_workspace(conn,user["id"],workspace_id)
        owner_required(ws)
        rows=list_worker_heartbeats()
        return {"workers":rows,"note":"Worker status is global process telemetry; job payloads and tenant data are not exposed."}


def _retention_timestamp(value,field_name):
    if not value: return None
    try:
        parsed=datetime.fromisoformat(value.replace("Z","+00:00"))
    except (TypeError,ValueError):
        raise HTTPException(422,f"{field_name} must be an ISO-8601 timestamp")
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise HTTPException(422,f"{field_name} must include a timezone")
    return parsed.astimezone(timezone.utc).isoformat()

@app.get("/api/workspaces/{workspace_id}/retention-holds")
def list_workspace_retention_holds(workspace_id:str,user=Depends(get_user)):
    with connect() as conn:
        ws=member_workspace(conn,user["id"],workspace_id); owner_required(ws)
        rows=many(conn,"SELECT id,reason,reference,created_by,starts_at,ends_at,released_at,released_by,created_at FROM workspace_retention_holds WHERE workspace_id=? ORDER BY starts_at DESC,created_at DESC",(workspace_id,))
        stamp=now()
        for row in rows:
            row["status"]="released" if row["released_at"] else ("scheduled" if row["starts_at"]>stamp else ("expired" if row["ends_at"] and row["ends_at"]<=stamp else "active"))
        lease=one(conn,"SELECT last_completed_at FROM maintenance_leases WHERE lease_key='ephemeral-retention-daily'")
        return {"items":rows,"last_daily_cleanup_at":lease["last_completed_at"] if lease else None,
            "policy":{"expired_sessions":"deleted after expiry","email_action_tokens":"deleted after expiry; consumed tokens after 30 days",
                "uncommitted_planning_previews":"deleted 30 days after expiry","ai_planning_usage_counters":"retained 90 days",
                "audit_events":"not deleted by ephemeral cleanup","financial_ledger":"not deleted by ephemeral cleanup",
                "business_and_operational_records":"not deleted by ephemeral cleanup","agent_job_history":"not deleted by ephemeral cleanup",
                "legal_hold_effect":"all ephemeral cleanup is suspended for the workspace while a hold is active"}}

@app.post("/api/workspaces/{workspace_id}/retention-holds",status_code=201)
def create_workspace_retention_hold(workspace_id:str,body:RetentionHoldCreateIn,user=Depends(get_user)):
    reason=body.reason.strip()
    if len(reason)<5: raise HTTPException(422,"reason must contain at least five non-whitespace characters")
    starts_at=_retention_timestamp(body.starts_at,"starts_at") or now()
    ends_at=_retention_timestamp(body.ends_at,"ends_at")
    if ends_at and ends_at<=starts_at: raise HTTPException(422,"ends_at must be later than starts_at")
    with connect() as conn:
        ws=member_workspace(conn,user["id"],workspace_id); owner_required(ws)
        hold_id=uid(); stamp=now()
        conn.execute("INSERT INTO workspace_retention_holds(id,workspace_id,reason,reference,created_by,starts_at,ends_at,released_at,released_by,created_at) VALUES(?,?,?,?,?,?,?,NULL,NULL,?)",
            (hold_id,workspace_id,reason,body.reference.strip() if body.reference and body.reference.strip() else None,user["id"],starts_at,ends_at,stamp))
        audit(conn,user["id"],ws["organization_id"],workspace_id,"workspace.retention_hold_created",{"hold_id":hold_id,"has_reference":bool(body.reference)})
        status="scheduled" if starts_at>stamp else "active"
        return {"id":hold_id,"workspace_id":workspace_id,"reason":reason,"reference":body.reference.strip() if body.reference and body.reference.strip() else None,"starts_at":starts_at,"ends_at":ends_at,"status":status,"created_at":stamp}

@app.post("/api/workspaces/{workspace_id}/retention-holds/{hold_id}/release")
def release_workspace_retention_hold(workspace_id:str,hold_id:str,body:RetentionHoldReleaseIn,user=Depends(get_user)):
    with connect() as conn:
        ws=member_workspace(conn,user["id"],workspace_id); owner_required(ws)
        hold=one(conn,"SELECT id,released_at FROM workspace_retention_holds WHERE id=? AND workspace_id=?",(hold_id,workspace_id))
        if not hold: raise HTTPException(404,"Retention hold not found")
        if hold["released_at"]: raise HTTPException(409,"Retention hold has already been released")
        stamp=now()
        changed=one(conn,"UPDATE workspace_retention_holds SET released_at=?,released_by=? WHERE id=? AND workspace_id=? AND released_at IS NULL RETURNING id",(stamp,user["id"],hold_id,workspace_id))
        if not changed: raise HTTPException(409,"Retention hold state changed concurrently")
        audit(conn,user["id"],ws["organization_id"],workspace_id,"workspace.retention_hold_released",{"hold_id":hold_id,"has_release_note":bool(body.release_note.strip())})
        return {"id":hold_id,"status":"released","released_at":stamp,"execution_enabled":False}

@app.post("/api/admin/data-retention/run")
def admin_run_data_retention(workspace_id: str, user=Depends(get_user)):
    """Owner-only trigger for bounded cleanup of expired ephemeral records."""
    with connect() as conn:
        ws=member_workspace(conn,user["id"],workspace_id)
        owner_required(ws)
    return {"workspace_id":workspace_id, **run_ephemeral_retention(workspace_id=workspace_id)}


@app.get("/api/admin/operations/summary")
def admin_operations_summary(workspace_id: str, user=Depends(get_user)):
    """Owner-only, tenant-scoped operational counters; never returns job payloads."""
    with connect() as conn:
        ws=member_workspace(conn,user["id"],workspace_id)
        owner_required(ws)
        status_rows=many(conn,"SELECT status,COUNT(*) AS count FROM agent_jobs WHERE workspace_id=? GROUP BY status",(workspace_id,))
        totals={row["status"]:int(row["count"]) for row in status_rows}
        queued=one(conn,"SELECT COUNT(*) AS count FROM agent_jobs WHERE workspace_id=? AND status='queued' AND waiting_for_children=0",(workspace_id,))
        approvals=one(conn,"SELECT COUNT(*) AS count FROM agent_jobs WHERE workspace_id=? AND approval_required=1 AND approval_decision IS NULL AND status IN ('queued','running')",(workspace_id,))
        dead=one(conn,"SELECT COUNT(*) AS count FROM agent_jobs WHERE workspace_id=? AND dead_lettered_at IS NOT NULL",(workspace_id,))
        recent_failures=many(conn,"SELECT id,agent_id,action,error_code,updated_at FROM agent_jobs WHERE workspace_id=? AND status='failed' ORDER BY updated_at DESC LIMIT 10",(workspace_id,))
        workers=list_worker_heartbeats()
        return {
            "workspace_id":workspace_id,
            "jobs_by_status":totals,
            "queued_ready":int(queued["count"] or 0),
            "awaiting_approval":int(approvals["count"] or 0),
            "dead_lettered":int(dead["count"] or 0),
            "recent_failures":recent_failures,
            "workers":workers,
            "worker_scope_note":"Worker heartbeats are process-level telemetry; job payloads and other workspace data are not exposed."
        }


@app.get("/api/agent-jobs")
def list_agent_jobs(workspace_id: str, status: Optional[str] = None, limit: int = 100, user=Depends(get_user)):
    with connect() as conn:
        member_workspace(conn, user["id"], workspace_id)
    try:
        return read_agent_jobs(workspace_id, status=status, limit=limit)
    except JobStoreError as exc:
        raise HTTPException(422, str(exc))

@app.get("/api/agent-jobs/{job_id}")
def get_agent_job(job_id: str, workspace_id: str, user=Depends(get_user)):
    with connect() as conn:
        member_workspace(conn, user["id"], workspace_id)
    job = read_agent_job(workspace_id, job_id)
    if not job:
        raise HTTPException(404, "Agent job not found")
    return job

@app.get("/api/agent-jobs/{job_id}/events")
def get_agent_job_events(job_id: str, workspace_id: str, user=Depends(get_user)):
    with connect() as conn:
        member_workspace(conn, user["id"], workspace_id)
    if not read_agent_job(workspace_id, job_id):
        raise HTTPException(404, "Agent job not found")
    return read_agent_job_events(workspace_id, job_id)

@app.get("/api/agent-jobs/{job_id}/verify-audit")
def verify_agent_job_audit(job_id: str, workspace_id: str, user=Depends(get_user)):
    with connect() as conn:
        member_workspace(conn,user["id"],workspace_id)
    if not read_agent_job(workspace_id,job_id):
        raise HTTPException(404,"Agent job not found")
    from .agent_job_store import verify_job_event_chain
    return verify_job_event_chain(workspace_id,job_id)

@app.post("/api/agent-tools/jobs",status_code=201)
def create_agent_tool_job(body: AgentToolJobIn,
                          idempotency_key: Optional[str]=Header(default=None,alias="Idempotency-Key"),
                          user=Depends(get_user)):
    tool=next((item for item in REGISTERED_TOOLS if item["id"]==body.tool_name),None)
    if not tool or not tool.get("human_approval_required"):
        raise HTTPException(404,"Tool is not registered for execution")
    if not isinstance(body.arguments,dict) or len(json.dumps(body.arguments,default=str))>12000:
        raise HTTPException(422,"Tool arguments must be an object no larger than 12 KB")
    required=set(tool["arguments"]["required"]); allowed=set(tool["arguments"]["allowed"])
    if set(body.arguments)-allowed or not required.issubset(body.arguments):
        raise HTTPException(422,"Tool arguments do not match the registered schema")
    with connect() as conn:
        ws=member_workspace(conn,user["id"],body.workspace_id); owner_required(ws)
        agent=one(conn,"SELECT * FROM agents WHERE id=? AND workspace_id=? AND status='active'",(body.agent_id,body.workspace_id))
        if not agent: raise HTTPException(404,"Active workspace agent not found")
        spec=next((item for item in AGENT_SPECS if item["id"]==agent["spec_id"]),None)
        if not spec or agent["spec_version"]!=spec["version"]:
            raise HTTPException(409,"Agent specification is unavailable or has changed")
        capability_id="workspace.task.create"
        try:
            prepared=prepare_job(agent_id=spec["id"],capability_id=capability_id,action=tool["action"],
                data_scope=tool["data_scope"],payload={"tool_name":tool["id"],"arguments":body.arguments},
                requested_by=user["id"],agent_specs=AGENT_SPECS,capability_catalog=AGENT_CAPABILITIES,
                grants={spec["id"]:spec.get("capability_grants",[])})
        except RuntimePolicyError as exc:
            raise HTTPException(403,str(exc))
        prepared["agent_id"]=agent["id"]; prepared["agent_version"]=agent["spec_version"]
        try:
            job=persist_agent_job(prepared,workspace_id=body.workspace_id,idempotency_key=idempotency_key)
        except JobStoreError as exc:
            raise HTTPException(409,str(exc))
        audit(conn,user["id"],ws["organization_id"],body.workspace_id,"agent_tool.proposed",
              {"job_id":job["id"],"agent_id":agent["id"],"tool_id":tool["id"],"payload_sha256":job["payload_sha256"]})
        return {"job":job,"tool":tool,"execution_enabled":False,"approval_required":True}

@app.get("/api/agent-jobs/{job_id}/children")
def get_agent_job_children(job_id: str, workspace_id: str, user=Depends(get_user)):
    with connect() as conn:
        member_workspace(conn,user["id"],workspace_id)
    try:
        return list_child_jobs(workspace_id,job_id)
    except DelegationError as exc:
        raise HTTPException(404,str(exc))

@app.post("/api/agent-jobs/{job_id}/cancel")
def cancel_agent_job(job_id: str, body: AgentJobCancelIn, user=Depends(get_user)):
    with connect() as conn:
        ws=member_workspace(conn,user["id"],body.workspace_id)
        owner_required(ws)
        try:
            result=cancel_persisted_job(body.workspace_id,job_id,actor_id=user["id"],reason=body.reason)
        except JobStoreError as exc:
            raise HTTPException(409,str(exc))
        audit(conn,user["id"],ws["organization_id"],body.workspace_id,"agent_job.cancellation_requested",
              {"job_id":job_id,"cancelled_job_ids":result["cancelled_job_ids"]})
        return result

@app.post("/api/agent-jobs/{job_id}/review")
def review_agent_job(job_id: str, body: AgentJobReviewIn, user=Depends(get_user)):
    with connect() as conn:
        ws = member_workspace(conn, user["id"], body.workspace_id)
        owner_required(ws)
        try:
            job = review_persisted_job(body.workspace_id, job_id, reviewer_id=user["id"],
                                       decision=body.decision, notes=body.notes)
        except JobStoreError as exc:
            message = str(exc)
            raise HTTPException(403 if "cannot approve their own job" in message else 409, message)
        audit(conn, user["id"], ws["organization_id"], body.workspace_id, "agent_job.reviewed",
              {"job_id": job_id, "decision": body.decision, "payload_sha256": job["payload_sha256"]})
        return {"job": job, "execution_enabled": False}

def require_worker(x_worker_token: Optional[str] = Header(default=None, alias="X-MiFounders-Worker-Token")):
    configured = os.getenv("MIFOUNDERS_WORKER_TOKEN", "")
    worker_id = os.getenv("MIFOUNDERS_WORKER_ID", "")
    if len(configured) < 32 or not worker_id:
        raise HTTPException(503, "Worker gateway is not configured")
    if not x_worker_token or not hmac.compare_digest(x_worker_token, configured):
        raise HTTPException(401, "Worker authentication required")
    return worker_id

@app.post("/internal/agent-jobs/{job_id}/delegate", status_code=201)
def worker_delegate_agent_job(job_id: str, body: AgentDelegateIn, worker_id=Depends(require_worker)):
    try:
        return create_delegated_job(body.workspace_id, job_id, worker_id=worker_id,
            target_agent_id=body.target_agent_id, capability_id=body.capability_id,
            action=body.action, data_scope=body.data_scope, payload=body.payload,
            required=body.required)
    except DelegationError as exc:
        message=str(exc)
        raise HTTPException(403 if "capability" in message or "allowlist" in message else 409,message)

@app.post("/internal/agent-jobs/{job_id}/claim")
def worker_claim_agent_job(job_id: str, body: WorkerClaimIn, worker_id=Depends(require_worker)):
    try:
        return claim_persisted_job(body.workspace_id, job_id, worker_id=worker_id, lease_seconds=body.lease_seconds)
    except JobStoreError as exc:
        raise HTTPException(409, str(exc))

@app.post("/internal/agent-jobs/{job_id}/complete")
def worker_complete_agent_job(job_id: str, body: WorkerCompleteIn, worker_id=Depends(require_worker)):
    try:
        return complete_persisted_job(body.workspace_id, job_id, worker_id=worker_id, result=body.result)
    except JobStoreError as exc:
        raise HTTPException(409, str(exc))

@app.post("/internal/agent-jobs/{job_id}/fail")
def worker_fail_agent_job(job_id: str, body: WorkerFailIn, worker_id=Depends(require_worker)):
    try:
        return fail_persisted_job(body.workspace_id, job_id, worker_id=worker_id, error_code=body.error_code)
    except JobStoreError as exc:
        raise HTTPException(409, str(exc))


@app.get("/api/workspaces")
def list_workspaces(user=Depends(get_user)):
    with connect() as conn: return many(conn, "SELECT w.id,w.name,w.organization_id,m.role FROM workspaces w JOIN memberships m ON m.organization_id=w.organization_id WHERE m.user_id=? ORDER BY w.created_at", (user["id"],))

@app.get("/api/workspaces/{workspace_id}/members")
def list_workspace_members(workspace_id: str, user=Depends(get_user)):
    with connect() as conn:
        ws = member_workspace(conn,user["id"],workspace_id)
        return many(conn,"SELECT u.id,u.name,u.email,m.role FROM memberships m JOIN users u ON u.id=m.user_id WHERE m.organization_id=? ORDER BY CASE m.role WHEN 'owner' THEN 0 WHEN 'admin' THEN 1 WHEN 'member' THEN 2 ELSE 3 END,u.name",(ws["organization_id"],))

@app.get("/api/workspaces/{workspace_id}/invitations")
def list_workspace_invitations(workspace_id: str, user=Depends(get_user)):
    with connect() as conn:
        ws = member_workspace(conn, user["id"], workspace_id)
        stamp = now()
        return many(conn, "SELECT i.id,i.email,i.role,i.expires_at,i.created_at,u.name AS invited_by_name FROM organization_invitations i JOIN users u ON u.id=i.invited_by WHERE i.workspace_id=? AND i.accepted_at IS NULL AND i.revoked_at IS NULL AND i.declined_at IS NULL AND i.expires_at>? ORDER BY i.created_at DESC", (workspace_id, stamp))

@app.get("/api/invitations")
def list_my_invitations(user=Depends(get_user)):
    with connect() as conn:
        stamp = now()
        return many(conn, "SELECT i.id,i.email,i.role,i.expires_at,i.created_at,w.id AS workspace_id,w.name AS workspace_name,o.name AS organization_name,u.name AS invited_by_name FROM organization_invitations i JOIN workspaces w ON w.id=i.workspace_id JOIN organizations o ON o.id=i.organization_id JOIN users u ON u.id=i.invited_by WHERE lower(i.email)=? AND i.accepted_at IS NULL AND i.revoked_at IS NULL AND i.declined_at IS NULL AND i.expires_at>? ORDER BY i.created_at DESC", (user["email"].lower(), stamp))

@app.post("/api/workspaces/{workspace_id}/invitations", status_code=201)
def create_workspace_invitation(workspace_id: str, body: InvitationIn, request: Request, background_tasks: BackgroundTasks, user=Depends(get_user)):
    email = str(body.email).lower()
    with connect() as conn:
        ws = member_workspace(conn, user["id"], workspace_id)
        owner_required(ws)
        if ws["role"] == "admin" and body.role == "admin":
            raise HTTPException(403, "Only an owner can invite administrators")
        fingerprint = auth_action_fingerprint(request, "workspace_invite", f"{user['id']}:{workspace_id}")
        if throttle_action(conn, fingerprint, limit=10):
            raise HTTPException(429, "Too many invitations. Try again later.", headers={"Retry-After":"900"})
        existing_member = one(conn, "SELECT m.user_id FROM memberships m JOIN users u ON u.id=m.user_id WHERE m.organization_id=? AND lower(u.email)=?", (ws["organization_id"], email))
        if existing_member:
            raise HTTPException(409, "That account is already a member of this organization")
        stamp = now()
        pending = one(conn, "SELECT id FROM organization_invitations WHERE organization_id=? AND lower(email)=? AND accepted_at IS NULL AND revoked_at IS NULL AND declined_at IS NULL AND expires_at>?", (ws["organization_id"], email, stamp))
        if pending:
            raise HTTPException(409, "A pending invitation already exists for that email")
        expired = conn.execute("UPDATE organization_invitations SET revoked_at=? WHERE organization_id=? AND lower(email)=? AND accepted_at IS NULL AND revoked_at IS NULL AND declined_at IS NULL AND expires_at<=?", (stamp, ws["organization_id"], email, stamp))
        if expired.rowcount:
            audit(conn, user["id"], ws["organization_id"], workspace_id, "membership.invitation_expired_revoked", {"email":email,"count":expired.rowcount})
        invitation_id = uid()
        expiry = (datetime.now(timezone.utc) + timedelta(days=7)).isoformat()
        try:
            conn.execute("INSERT INTO organization_invitations(id,organization_id,workspace_id,email,role,invited_by,expires_at,created_at) VALUES(?,?,?,?,?,?,?,?)", (invitation_id, ws["organization_id"], workspace_id, email, body.role, user["id"], expiry, stamp))
        except Exception as exc:
            if not is_unique_violation(exc):
                raise
            raise HTTPException(409, "A pending invitation already exists for that email") from exc
        audit(conn, user["id"], ws["organization_id"], workspace_id, "membership.invitation_created", {"invitation_id":invitation_id,"role":body.role})
        workspace_name = ws["name"]
    queued = email_delivery_configured()
    if queued:
        background_tasks.add_task(send_workspace_invitation_notice, email, workspace_name, body.role)
    return {"id":invitation_id,"email":email,"role":body.role,"expires_at":expiry,"notification_queued":queued}

@app.delete("/api/workspaces/{workspace_id}/invitations/{invitation_id}")
def revoke_workspace_invitation(workspace_id: str, invitation_id: str, user=Depends(get_user)):
    with connect() as conn:
        ws = member_workspace(conn, user["id"], workspace_id)
        owner_required(ws)
        invite = one(conn, "SELECT role,accepted_at,revoked_at,declined_at,expires_at FROM organization_invitations WHERE id=? AND organization_id=? AND workspace_id=?", (invitation_id,ws["organization_id"],workspace_id))
        if not invite: raise HTTPException(404, "Invitation not found")
        if invite["accepted_at"] or invite["revoked_at"] or invite["declined_at"] or invite["expires_at"] <= now():
            raise HTTPException(409, "That invitation is no longer pending")
        if ws["role"] == "admin" and invite["role"] == "admin":
            raise HTTPException(403, "Only an owner can revoke an administrator invitation")
        stamp = now()
        changed = one(conn,"UPDATE organization_invitations SET revoked_at=? WHERE id=? AND accepted_at IS NULL AND revoked_at IS NULL AND declined_at IS NULL AND expires_at>? RETURNING id", (stamp,invitation_id,stamp))
        if not changed: raise HTTPException(409,"That invitation is no longer pending")
        audit(conn,user["id"],ws["organization_id"],workspace_id,"membership.invitation_revoked",{"invitation_id":invitation_id})
        return {"id":invitation_id,"revoked":True}

@app.post("/api/invitations/{invitation_id}/accept")
def accept_workspace_invitation(invitation_id: str, user=Depends(get_user)):
    if not user.get("email_verified_at"):
        raise HTTPException(403, "Verify your email before accepting a workspace invitation")
    with connect() as conn:
        invite = one(conn, "SELECT * FROM organization_invitations WHERE id=?", (invitation_id,))
        if not invite: raise HTTPException(404,"Invitation not found")
        if invite["email"].lower() != user["email"].lower():
            raise HTTPException(403,"This invitation was sent to a different email address")
        stamp = now()
        if invite["accepted_at"] or invite["revoked_at"] or invite["declined_at"] or invite["expires_at"] <= stamp:
            raise HTTPException(409,"That invitation is no longer pending")
        if one(conn,"SELECT user_id FROM memberships WHERE organization_id=? AND user_id=?",(invite["organization_id"],user["id"])):
            raise HTTPException(409,"You are already a member of this organization")
        claimed = one(conn,"UPDATE organization_invitations SET accepted_by=?,accepted_at=? WHERE id=? AND accepted_at IS NULL AND revoked_at IS NULL AND declined_at IS NULL AND expires_at>? RETURNING id",(user["id"],stamp,invitation_id,stamp))
        if not claimed: raise HTTPException(409,"That invitation is no longer pending")
        conn.execute("INSERT INTO memberships(user_id,organization_id,role) VALUES(?,?,?)",(user["id"],invite["organization_id"],invite["role"]))
        audit(conn,user["id"],invite["organization_id"],invite["workspace_id"],"membership.invitation_accepted",{"invitation_id":invitation_id,"role":invite["role"]})
        return {"id":invitation_id,"accepted":True,"role":invite["role"],"workspace_id":invite["workspace_id"]}

@app.post("/api/invitations/{invitation_id}/decline")
def decline_workspace_invitation(invitation_id: str, user=Depends(get_user)):
    with connect() as conn:
        invite=one(conn,"SELECT * FROM organization_invitations WHERE id=?",(invitation_id,))
        if not invite: raise HTTPException(404,"Invitation not found")
        if invite["email"].lower() != user["email"].lower(): raise HTTPException(403,"This invitation was sent to a different email address")
        stamp=now()
        if invite["accepted_at"] or invite["revoked_at"] or invite["declined_at"] or invite["expires_at"]<=stamp: raise HTTPException(409,"That invitation is no longer pending")
        changed=one(conn,"UPDATE organization_invitations SET declined_at=? WHERE id=? AND accepted_at IS NULL AND revoked_at IS NULL AND declined_at IS NULL AND expires_at>? RETURNING id",(stamp,invitation_id,stamp))
        if not changed: raise HTTPException(409,"That invitation is no longer pending")
        audit(conn,user["id"],invite["organization_id"],invite["workspace_id"],"membership.invitation_declined",{"invitation_id":invitation_id})
        return {"id":invitation_id,"declined":True}

@app.patch("/api/workspaces/{workspace_id}/members/{member_id}")
def update_workspace_member(workspace_id: str, member_id: str, body: MembershipRoleIn, user=Depends(get_user)):
    with connect() as conn:
        ws = member_workspace(conn,user["id"],workspace_id)
        owner_required(ws)
        target = one(conn,"SELECT role FROM memberships WHERE organization_id=? AND user_id=?",(ws["organization_id"],member_id))
        if not target: raise HTTPException(404,"Organization member not found")
        if member_id == user["id"]: raise HTTPException(409,"You cannot change your own organization role")
        if target["role"] == "owner": raise HTTPException(409,"Transfer ownership before changing an owner")
        if ws["role"] == "admin" and (target["role"] == "admin" or body.role == "admin"):
            raise HTTPException(403,"Only an owner can manage administrator roles")
        if target["role"] == body.role: return {"ok":True,"user_id":member_id,"role":body.role,"unchanged":True}
        conn.execute("UPDATE memberships SET role=? WHERE organization_id=? AND user_id=?",(body.role,ws["organization_id"],member_id))
        audit(conn,user["id"],ws["organization_id"],workspace_id,"membership.role_updated",{"member_id":member_id,"from":target["role"],"to":body.role})
        return {"ok":True,"user_id":member_id,"role":body.role}

@app.delete("/api/workspaces/{workspace_id}/members/{member_id}")
def remove_workspace_member(workspace_id: str, member_id: str, user=Depends(get_user)):
    with connect() as conn:
        ws = member_workspace(conn,user["id"],workspace_id)
        owner_required(ws)
        target = one(conn,"SELECT role FROM memberships WHERE organization_id=? AND user_id=?",(ws["organization_id"],member_id))
        if not target: raise HTTPException(404,"Organization member not found")
        if member_id == user["id"]: raise HTTPException(409,"Owners/admins cannot remove themselves here")
        if target["role"] == "owner": raise HTTPException(409,"Transfer ownership before removing an owner")
        if ws["role"] == "admin" and target["role"] == "admin":
            raise HTTPException(403,"Only an owner can remove another administrator")
        assignments=many(conn,"SELECT tm.id,tm.team_id,t.workspace_id FROM workspace_team_members tm JOIN workspace_teams t ON t.id=tm.team_id JOIN workspaces w ON w.id=t.workspace_id WHERE w.organization_id=? AND tm.user_id=?",(ws["organization_id"],member_id))
        for assignment in assignments:
            conn.execute("DELETE FROM workspace_team_members WHERE id=?",(assignment["id"],))
            audit(conn,user["id"],ws["organization_id"],assignment["workspace_id"],"people.team_member_removed",{"team_id":assignment["team_id"],"assignment_id":assignment["id"],"member_id":member_id,"reason":"organization_membership_removed"})
        conn.execute("DELETE FROM memberships WHERE organization_id=? AND user_id=?",(ws["organization_id"],member_id))
        audit(conn,user["id"],ws["organization_id"],workspace_id,"membership.removed",{"member_id":member_id,"role":target["role"],"team_assignments_removed":len(assignments)})
        return {"ok":True,"user_id":member_id,"removed":True}

@app.post("/api/organizations/{organization_id}/transfer-ownership")
def transfer_organization_ownership(organization_id:str,body:OwnershipTransferIn,user=Depends(get_user)):
    with connect() as conn:
        current=one(conn,"SELECT role FROM memberships WHERE organization_id=? AND user_id=?",(organization_id,user["id"]))
        if not current: raise HTTPException(404,"Organization not found")
        if current["role"]!="owner": raise HTTPException(403,"Only the organization owner can transfer ownership")
        if body.new_owner_id==user["id"]: raise HTTPException(422,"Choose another organization member")
        target=one(conn,"SELECT role FROM memberships WHERE organization_id=? AND user_id=?",(organization_id,body.new_owner_id))
        if not target: raise HTTPException(404,"Target member not found")
        changed=one(conn,"UPDATE memberships SET role='admin' WHERE organization_id=? AND user_id=? AND role='owner' RETURNING user_id",(organization_id,user["id"]))
        if not changed: raise HTTPException(409,"Ownership changed concurrently; refresh and try again")
        promoted=one(conn,"UPDATE memberships SET role='owner' WHERE organization_id=? AND user_id=? RETURNING user_id",(organization_id,body.new_owner_id))
        if not promoted: raise HTTPException(409,"Target membership changed concurrently; no transfer was completed")
        audit(conn,user["id"],organization_id,None,"organization.ownership_transferred",{"new_owner_id":body.new_owner_id,"previous_owner_id":user["id"]})
        return {"ok":True,"previous_owner_id":user["id"],"new_owner_id":body.new_owner_id,"previous_owner_role":"admin"}

@app.delete("/api/organizations/{organization_id}/membership/me")
def leave_organization(organization_id:str,request:Request,response:Response,user=Depends(get_user)):
    with connect() as conn:
        membership=one(conn,"SELECT role FROM memberships WHERE organization_id=? AND user_id=?",(organization_id,user["id"]))
        if not membership: raise HTTPException(404,"Organization membership not found")
        if membership["role"]=="owner": raise HTTPException(409,"Transfer ownership before leaving the organization")
        assignments=many(conn,"SELECT tm.id,tm.team_id,t.workspace_id FROM workspace_team_members tm JOIN workspace_teams t ON t.id=tm.team_id WHERE t.workspace_id IN (SELECT id FROM workspaces WHERE organization_id=?) AND tm.user_id=?",(organization_id,user["id"]))
        for assignment in assignments:
            conn.execute("DELETE FROM workspace_team_members WHERE id=?",(assignment["id"],))
            audit(conn,user["id"],organization_id,assignment["workspace_id"],"people.team_member_removed",{"team_id":assignment["team_id"],"assignment_id":assignment["id"],"member_id":user["id"],"reason":"organization_membership_left"})
        audit(conn,user["id"],organization_id,None,"organization.member_left",{"user_id":user["id"],"role":membership["role"],"team_assignments_removed":len(assignments)})
        conn.execute("DELETE FROM memberships WHERE organization_id=? AND user_id=?",(organization_id,user["id"]))
        remaining=one(conn,"SELECT COUNT(*) AS n FROM memberships WHERE user_id=?",(user["id"],))["n"]
        if remaining==0:
            conn.execute("DELETE FROM sessions WHERE user_id=?",(user["id"],))
            response.delete_cookie("mf_session",path="/",httponly=True,samesite="lax",secure=secure_cookie_enabled(request))
        return {"ok":True,"left":True,"signed_out":remaining==0}

@app.patch("/api/workspaces/{workspace_id}")
def rename_workspace(workspace_id: str, body: WorkspaceRenameIn, user=Depends(get_user)):
    name = body.name.strip()
    if len(name) < 2:
        raise HTTPException(422, "Workspace name must be at least 2 characters")
    with connect() as conn:
        ws = member_workspace(conn, user["id"], workspace_id)
        owner_required(ws)
        previous = ws["name"]
        if previous == name:
            return {"id": workspace_id, "name": name, "organization_id": ws["organization_id"], "unchanged": True}
        conn.execute("UPDATE workspaces SET name=? WHERE id=? AND organization_id=?", (name, workspace_id, ws["organization_id"]))
        audit(conn, user["id"], ws["organization_id"], workspace_id, "workspace.renamed", {"previous_name": previous, "name": name})
        return {"id": workspace_id, "name": name, "organization_id": ws["organization_id"]}

@app.post("/api/workspaces")
def create_workspace(body: WorkspaceIn, user=Depends(get_user)):
    with connect() as conn:
        if body.organization_id:
            org = one(conn, "SELECT organization_id FROM memberships WHERE user_id=? AND organization_id=? AND role IN ('owner','admin')", (user["id"],body.organization_id))
            if not org: raise HTTPException(404, "Organization not found")
        else:
            eligible = many(conn, "SELECT organization_id FROM memberships WHERE user_id=? AND role IN ('owner','admin') ORDER BY organization_id", (user["id"],))
            if not eligible: raise HTTPException(403, "An organization administrator is required")
            if len(eligible) != 1:
                raise HTTPException(422, "organization_id is required when you administer more than one organization")
            org = eligible[0]
        wid=uid(); conn.execute("INSERT INTO workspaces VALUES(?,?,?,?)", (wid,org["organization_id"],body.name.strip(),now()))
        audit(conn,user["id"],org["organization_id"],wid,"workspace.created",{"name":body.name})
        return {"id":wid,"name":body.name,"organization_id":org["organization_id"]}

@app.get("/api/dashboard")
def dashboard(workspace_id: str, user=Depends(get_user)):
    with connect() as conn:
        ws=member_workspace(conn,user["id"],workspace_id)
        stats={"businesses":one(conn,"SELECT COUNT(*) n FROM businesses WHERE workspace_id=?",(workspace_id,))["n"],"open_tasks":one(conn,"SELECT COUNT(*) n FROM tasks WHERE workspace_id=? AND status NOT IN ('done','cancelled')",(workspace_id,))["n"],"completed_tasks":one(conn,"SELECT COUNT(*) n FROM tasks WHERE workspace_id=? AND status='done'",(workspace_id,))["n"],"active_agents":one(conn,"SELECT COUNT(*) n FROM agents WHERE workspace_id=? AND status='active'",(workspace_id,))["n"],"pending_approvals":one(conn,"SELECT COUNT(*) n FROM approvals WHERE workspace_id=? AND status='pending'",(workspace_id,))["n"]}
        tasks=many(conn,"SELECT id,title,division_id,status,priority,created_at FROM tasks WHERE workspace_id=? ORDER BY CASE status WHEN 'doing' THEN 0 WHEN 'todo' THEN 1 ELSE 2 END,created_at DESC LIMIT 8",(workspace_id,))
        businesses=many(conn,"SELECT id,name,stage,created_at FROM businesses WHERE workspace_id=? ORDER BY created_at DESC LIMIT 5",(workspace_id,))
        agents=many(conn,"SELECT id,name,spec_id,status,spec_version FROM agents WHERE workspace_id=? ORDER BY created_at DESC LIMIT 6",(workspace_id,))
        return {"workspace":{"id":ws["id"],"name":ws["name"]},"stats":stats,"tasks":tasks,"businesses":businesses,"agents":agents,"financial_metrics":"unavailable â no financial records connected"}

@app.get("/api/analytics/overview")
def analytics_overview(workspace_id: str, user=Depends(get_user)):
    """Workspace-scoped operational snapshot; intentionally excludes financial estimates."""
    with connect() as conn:
        member_workspace(conn,user["id"],workspace_id)
        today=datetime.now(timezone.utc).date()
        today_text=today.isoformat()
        week_end=(today+timedelta(days=7)).isoformat()
        def count(sql,params=(workspace_id,)):
            return one(conn,sql,params)["n"]
        def grouped(sql):
            return many(conn,sql,(workspace_id,))
        businesses=count("SELECT COUNT(*) AS n FROM businesses WHERE workspace_id=?")
        tasks=count("SELECT COUNT(*) AS n FROM tasks WHERE workspace_id=?")
        open_tasks=count("SELECT COUNT(*) AS n FROM tasks WHERE workspace_id=? AND status NOT IN ('done','cancelled')")
        overdue_tasks=count("SELECT COUNT(*) AS n FROM tasks WHERE workspace_id=? AND due_date IS NOT NULL AND due_date<? AND status NOT IN ('done','cancelled')",(workspace_id,today_text))
        due_soon_tasks=count("SELECT COUNT(*) AS n FROM tasks WHERE workspace_id=? AND due_date BETWEEN ? AND ? AND status NOT IN ('done','cancelled')",(workspace_id,today_text,week_end))
        contacts=count("SELECT COUNT(*) AS n FROM contacts WHERE workspace_id=?")
        opportunities=count("SELECT COUNT(*) AS n FROM opportunities WHERE workspace_id=?")
        overdue_followups=count("SELECT COUNT(*) AS n FROM opportunities WHERE workspace_id=? AND follow_up_date IS NOT NULL AND follow_up_date<? AND stage NOT IN ('won','lost')",(workspace_id,today_text))
        followups_soon=count("SELECT COUNT(*) AS n FROM opportunities WHERE workspace_id=? AND follow_up_date BETWEEN ? AND ? AND stage NOT IN ('won','lost')",(workspace_id,today_text,week_end))
        projects=count("SELECT COUNT(*) AS n FROM projects WHERE workspace_id=?")
        active_projects=count("SELECT COUNT(*) AS n FROM projects WHERE workspace_id=? AND status='active'")
        pending_approvals=count("SELECT COUNT(*) AS n FROM approvals WHERE workspace_id=? AND status='pending'")
        published_sops=count("SELECT COUNT(*) AS n FROM sop_documents WHERE workspace_id=? AND status='published'")
        return {
            "workspace_id":workspace_id,"generated_at":now(),"as_of_date":today_text,
            "totals":{"businesses":businesses,"tasks":tasks,"open_tasks":open_tasks,"contacts":contacts,
                "opportunities":opportunities,"projects":projects,"active_projects":active_projects,
                "pending_approvals":pending_approvals,"published_sops":published_sops},
            "attention":{"overdue_tasks":overdue_tasks,"tasks_due_next_7_days":due_soon_tasks,
                "overdue_follow_ups":overdue_followups,"follow_ups_next_7_days":followups_soon},
            "breakdowns":{
                "business_stages":grouped("SELECT stage AS label,COUNT(*) AS count FROM businesses WHERE workspace_id=? GROUP BY stage ORDER BY stage"),
                "task_statuses":grouped("SELECT status AS label,COUNT(*) AS count FROM tasks WHERE workspace_id=? GROUP BY status ORDER BY status"),
                "task_divisions":grouped("SELECT division_id AS label,COUNT(*) AS count FROM tasks WHERE workspace_id=? GROUP BY division_id ORDER BY division_id"),
                "project_statuses":grouped("SELECT status AS label,COUNT(*) AS count FROM projects WHERE workspace_id=? GROUP BY status ORDER BY status"),
                "opportunity_stages":grouped("SELECT stage AS label,COUNT(*) AS count FROM opportunities WHERE workspace_id=? GROUP BY stage ORDER BY stage")},
            "data_quality":{"scope":"workspace_records_only","opportunity_values":"excluded",
                "external_sources_connected":False,"financial_performance":"not_provided"},
            "notice":"Operational record counts only. No revenue, profitability, forecasts, external analytics, or independently verified outcomes are inferred."
        }

@app.get("/api/workspaces/{workspace_id}/export")
def export_workspace(workspace_id:str,user=Depends(get_user)):
    with connect() as conn:
        ws=member_workspace(conn,user["id"],workspace_id)
        owner_required(ws)
        bundle={
            "format":"mifounders-workspace-export-v2",
            "generated_at":now(),
            "notice":"Workspace export can contain personal or confidential information. Store and share it securely.",
            "workspace":{"id":ws["id"],"name":ws["name"],"organization_id":ws["organization_id"]},
            "businesses":many(conn,"SELECT id,name,stage,description,objective,owner_user_id,target_date,created_at,updated_at FROM businesses WHERE workspace_id=? ORDER BY created_at",(workspace_id,)),
            "tasks":many(conn,"SELECT t.id,t.title,t.description,t.division_id,t.status,t.priority,t.due_date,t.assigned_to,u.name AS assignee_name,t.created_at,t.updated_at FROM tasks t LEFT JOIN users u ON u.id=t.assigned_to WHERE t.workspace_id=? ORDER BY t.created_at",(workspace_id,)),
            "task_comments":many(conn,"SELECT id,task_id,author_id,body,created_at FROM task_comments WHERE workspace_id=? ORDER BY created_at",(workspace_id,)),
            "business_milestones":many(conn,"SELECT id,business_id,title,due_date,status,owner_user_id,notes,created_by,created_at,updated_at FROM business_milestones WHERE workspace_id=? ORDER BY created_at",(workspace_id,)),
            "venture_assessments":many(conn,"SELECT id,business_id,title,customer_problem,target_customer,proposed_solution,value_proposition,alternatives,evidence_summary,assumptions,risks,experiment,success_metric,decision,created_by,updated_by,created_at,updated_at FROM venture_assessments WHERE workspace_id=? ORDER BY created_at",(workspace_id,)),
            "business_blueprints":many(conn,"SELECT id,business_id,customer_segments,channels,revenue_model,cost_drivers,key_activities,key_resources,delivery_model,dependencies,operating_objectives,created_by,updated_by,created_at,updated_at FROM business_blueprints WHERE workspace_id=? ORDER BY created_at",(workspace_id,)),
            "venture_experiments":many(conn,"SELECT id,assessment_id,title,hypothesis,method,success_criteria,result_notes,outcome,owner_user_id,due_date,created_by,created_at,updated_at,completed_at FROM venture_experiments WHERE workspace_id=? ORDER BY created_at",(workspace_id,)),
            "venture_stage_gate_requests":many(conn,"SELECT id,assessment_id,approval_id,current_business_stage,proposed_business_stage,rationale,evidence_ids_json,requested_by,status,reviewed_by,reviewed_at,created_at FROM venture_stage_gate_requests WHERE workspace_id=? ORDER BY created_at",(workspace_id,)),
            "venture_evidence":many(conn,"SELECT id,assessment_id,experiment_id,title,evidence_type,source_name,source_reference,source_url,summary,observed_at,checksum_sha256,provenance_json,status,review_notes,created_by,updated_by,submitted_by,submitted_at,reviewed_by,reviewed_at,created_at,updated_at FROM venture_evidence WHERE workspace_id=? ORDER BY created_at",(workspace_id,)),
            "venture_evidence_events":many(conn,"SELECT id,evidence_id,event_type,from_status,to_status,actor_user_id,reason,details_json,previous_hash,event_hash,created_at FROM venture_evidence_events WHERE workspace_id=? ORDER BY created_at,id",(workspace_id,)),
            "task_dependencies":many(conn,"SELECT task_id,depends_on_task_id,created_by,created_at FROM task_dependencies WHERE workspace_id=? ORDER BY created_at",(workspace_id,)),
            "project_status_history":many(conn,"SELECT id,project_id,from_status,to_status,changed_by,changed_at FROM project_status_events WHERE workspace_id=? ORDER BY changed_at",(workspace_id,)),
            "marketing_campaigns":many(conn,"SELECT id,name,objective,audience,channels_json,content_draft,measurement_plan,status,created_by,updated_by,submitted_at,submitted_by,reviewed_by,review_notes,reviewed_at,created_at,updated_at FROM marketing_campaigns WHERE workspace_id=? ORDER BY created_at",(workspace_id,)),
            "teams":many(conn,"SELECT id,name,purpose,created_by,created_at,updated_at,archived_at FROM workspace_teams WHERE workspace_id=? ORDER BY created_at",(workspace_id,)),
            "team_assignments":many(conn,"SELECT tm.id,tm.team_id,tm.user_id,tm.assignment_title,tm.team_role,tm.responsibilities,tm.assigned_by,tm.created_at,tm.updated_at FROM workspace_team_members tm JOIN workspace_teams t ON t.id=tm.team_id WHERE t.workspace_id=? ORDER BY tm.created_at",(workspace_id,)),
            "contacts":many(conn,"SELECT id,name,email,company,role_title,relationship,notes,created_by,created_at,updated_at FROM contacts WHERE workspace_id=? ORDER BY created_at",(workspace_id,)),
            "opportunities":many(conn,"SELECT id,contact_id,name,stage,estimated_value_cents,currency,expected_close_date,notes,created_by,created_at,updated_at,owner_user_id,next_step,follow_up_date FROM opportunities WHERE workspace_id=? ORDER BY created_at",(workspace_id,)),
            "opportunity_activities":many(conn,"SELECT id,opportunity_id,activity_type,subject,body,occurred_at,created_by,created_at FROM opportunity_activities WHERE workspace_id=? ORDER BY occurred_at",(workspace_id,)),
            "opportunity_stage_history":many(conn,"SELECT id,opportunity_id,from_stage,to_stage,changed_by,changed_at FROM opportunity_stage_events WHERE workspace_id=? ORDER BY changed_at",(workspace_id,)),
            "projects":many(conn,"SELECT id,name,description,status,owner_user_id,due_date,created_by,created_at,updated_at FROM projects WHERE workspace_id=? ORDER BY created_at",(workspace_id,)),
            "sops":many(conn,"SELECT d.id,d.current_version,d.status,d.created_by,d.created_at,d.updated_at,v.version,v.title,v.content,v.status AS version_status,v.authored_by,v.created_at AS version_created_at FROM sop_documents d JOIN sop_versions v ON v.sop_id=d.id WHERE d.workspace_id=? ORDER BY d.created_at,v.version",(workspace_id,)),
            "approvals":many(conn,"SELECT id,action,summary,status,requested_by,created_at,workflow_run_id,payload_sha256,expires_at,sop_id,sop_version FROM approvals WHERE workspace_id=? ORDER BY created_at",(workspace_id,)),
            "workflow_plans":many(conn,"SELECT id,created_by,source_preview_id,idempotency_key,payload_sha256,state,task_ids_json,created_at,updated_at FROM workflow_runs WHERE workspace_id=? ORDER BY created_at",(workspace_id,)),
            "automation_workflows":many(conn,"SELECT id,name,description,status,current_version,next_trigger_at,last_triggered_at,created_by,updated_by,created_at,updated_at FROM automation_workflows WHERE workspace_id=? ORDER BY created_at",(workspace_id,)),
            "automation_workflow_versions":many(conn,"SELECT v.id,v.workflow_id,v.version,v.trigger_type,v.trigger_config_json,v.conditions_json,v.actions_json,v.approval_policy,v.content_sha256,v.state,v.author_id,v.published_at,v.created_at,v.updated_at FROM automation_workflow_versions v JOIN automation_workflows w ON w.id=v.workflow_id WHERE w.workspace_id=? ORDER BY v.workflow_id,v.version",(workspace_id,)),
            "automation_workflow_runs":many(conn,"SELECT id,workflow_id,workflow_version_id,requested_by,status,inputs_json,snapshot_json,payload_sha256,idempotency_key,reviewer_id,review_notes,reviewed_at,created_at,updated_at FROM automation_workflow_runs WHERE workspace_id=? ORDER BY created_at",(workspace_id,)),
            "automation_event_outbox":many(conn,"SELECT id,audit_event_id,workflow_version_id,workflow_name,event_type,status,attempts,available_at,last_error,created_at,processed_at FROM automation_event_outbox WHERE workspace_id=? ORDER BY created_at",(workspace_id,)),
            "workspace_retention_holds":many(conn,"SELECT id,reason,reference,created_by,starts_at,ends_at,released_at,released_by,created_at FROM workspace_retention_holds WHERE workspace_id=? ORDER BY created_at",(workspace_id,)),
            "audit_events":many(conn,"SELECT id,actor_id,event_type,details,created_at FROM audit_events WHERE workspace_id=? ORDER BY created_at",(workspace_id,)),
            "organization_memberships":many(conn,"SELECT m.user_id,u.name,u.email,m.role FROM memberships m JOIN users u ON u.id=m.user_id WHERE m.organization_id=? ORDER BY m.user_id",(ws["organization_id"],)),
            "organization_invitations":many(conn,"SELECT id,email,role,invited_by,expires_at,accepted_by,accepted_at,revoked_at,declined_at,created_at FROM organization_invitations WHERE workspace_id=? ORDER BY created_at",(workspace_id,)),
            "agents":many(conn,"SELECT id,spec_id,name,status,spec_version,created_at FROM agents WHERE workspace_id=? ORDER BY created_at",(workspace_id,)),
            "agent_specifications":many(conn,"SELECT id,owner_id,name,status,current_version,published_version,created_at,updated_at FROM agent_specifications WHERE workspace_id=? ORDER BY created_at",(workspace_id,)),
            "agent_spec_versions":many(conn,"SELECT v.id,v.specification_id,v.version,v.state,v.role_definition,v.mission,v.instructions_json,v.model_selection,v.requested_capabilities_json,v.allowed_data_scopes_json,v.proposed_actions_json,v.human_approval_actions_json,v.author_id,v.reviewer_id,v.review_notes,v.created_at,v.updated_at,v.published_at FROM agent_spec_versions v JOIN agent_specifications s ON s.id=v.specification_id WHERE s.workspace_id=? ORDER BY s.created_at,v.version",(workspace_id,)),
            "planning_previews":many(conn,"SELECT id,requested_by,objective,draft_json,status,expires_at,created_at,committed_at,result_json FROM planning_previews WHERE workspace_id=? ORDER BY created_at",(workspace_id,)),
            "ai_planning_usage":many(conn,"SELECT user_id,utc_day,request_count,updated_at FROM ai_planning_usage WHERE workspace_id=? ORDER BY utc_day,user_id",(workspace_id,)),
            "agent_jobs":many(conn,"SELECT id,agent_id,agent_version,capability_id,action,data_scope,requested_by,payload_json,payload_sha256,status,approval_required,reviewer_id,approval_decision,approval_notes,approved_at,attempt,result_json,error_code,idempotency_key,created_at,updated_at FROM agent_jobs WHERE workspace_id=? ORDER BY created_at",(workspace_id,)),
            "agent_job_events":many(conn,"SELECT id,job_id,actor_id,event_type,details_json,created_at FROM agent_job_events WHERE workspace_id=? ORDER BY created_at",(workspace_id,)),
            "agent_job_children":many(conn,"SELECT parent_job_id,child_job_id,required,delegated_by,created_at FROM agent_job_children WHERE workspace_id=? ORDER BY created_at",(workspace_id,)),
            "agent_tool_executions":many(conn,"SELECT id,job_id,tool_name,tool_version,result_json,created_at FROM agent_tool_executions WHERE workspace_id=? ORDER BY created_at",(workspace_id,)),
            "ai_agent_model_outputs":many(conn,"SELECT id,job_id,request_id,output_json,output_sha256,status,error_code,created_at FROM ai_agent_model_outputs WHERE workspace_id=? ORDER BY created_at",(workspace_id,)),
            "finance_accounts":many(conn,"SELECT id,code,name,account_type,currency,is_system,status,created_at FROM finance_accounts WHERE workspace_id=? ORDER BY code,currency",(workspace_id,)),
            "finance_journal_entries":many(conn,"SELECT id,source_type,source_id,idempotency_key,description,payload_sha256,currency,status,effective_at,posted_at,posted_by,reversal_of FROM finance_journal_entries WHERE workspace_id=? ORDER BY posted_at",(workspace_id,)),
            "finance_journal_lines":many(conn,"SELECT id,entry_id,account_id,currency,debit_minor,credit_minor,memo FROM finance_journal_lines WHERE workspace_id=? ORDER BY entry_id,id",(workspace_id,)),
            "finance_audit_events":many(conn,"SELECT id,actor_id,event_type,details_json,event_seq,previous_hash,event_hash,created_at FROM finance_audit_events WHERE workspace_id=? ORDER BY event_seq",(workspace_id,)),
            "ai_model_requests":many(conn,"SELECT id,user_id,venture_id,agent_id,workflow_id,model_id,price_version_id,task_class,status,input_tokens,output_token_cap,actual_input_tokens,actual_output_tokens,estimated_micro_usd,actual_micro_usd,provider_request_id,error_code,created_at,settled_at,request_sha256 FROM ai_model_requests WHERE workspace_id=? ORDER BY created_at",(workspace_id,)),
            "model_catalog":many(conn,"SELECT * FROM model_catalog WHERE id IN (SELECT DISTINCT model_id FROM ai_model_requests WHERE workspace_id=?) ORDER BY provider,model_name",(workspace_id,)),
            "model_price_versions":many(conn,"SELECT * FROM model_price_versions WHERE id IN (SELECT DISTINCT price_version_id FROM ai_model_requests WHERE workspace_id=?) ORDER BY effective_from",(workspace_id,)),
            "ai_model_privacy_approvals":many(conn,"SELECT * FROM ai_model_privacy_approvals WHERE model_id IN (SELECT DISTINCT model_id FROM ai_model_requests WHERE workspace_id=?) ORDER BY approved_at",(workspace_id,)),
            "ai_cost_budgets":many(conn,"SELECT * FROM ai_cost_budgets WHERE (scope_type='workspace' AND scope_id=?) OR (scope_type='venture' AND scope_id IN (SELECT id FROM businesses WHERE workspace_id=?)) OR (scope_type='agent' AND scope_id IN (SELECT id FROM agents WHERE workspace_id=?)) ORDER BY scope_type,scope_id,period_start",(workspace_id,workspace_id,workspace_id)),
            "ai_cost_reservations":many(conn,"SELECT r.* FROM ai_cost_reservations r JOIN ai_model_requests q ON q.id=r.request_id WHERE q.workspace_id=? ORDER BY r.created_at",(workspace_id,)),
            "ai_usage_settlements":many(conn,"SELECT s.* FROM ai_usage_settlements s JOIN ai_model_requests q ON q.id=s.request_id WHERE q.workspace_id=? ORDER BY s.created_at",(workspace_id,)),
            "billing_orders":many(conn,"SELECT id,user_id,venture_id,order_type,product_key,currency,amount_minor,credit_units,status,whop_checkout_id,failure_code,whop_payment_id,whop_membership_id,idempotency_key,metadata_json,created_at,updated_at FROM billing_orders WHERE workspace_id=? ORDER BY created_at",(workspace_id,)),
            "billing_subscriptions":many(conn,"SELECT id,user_id,venture_id,membership_id,product_key,status,current_period_start,current_period_end,updated_at FROM billing_subscriptions WHERE workspace_id=? ORDER BY updated_at",(workspace_id,)),
            "billing_entitlements":many(conn,"SELECT id,user_id,product_key,status,source_membership_id,starts_at,ends_at,updated_at FROM billing_entitlements WHERE workspace_id=? ORDER BY updated_at",(workspace_id,)),
            "billing_refunds":many(conn,"SELECT r.* FROM billing_refunds r JOIN billing_orders o ON o.id=r.order_id WHERE o.workspace_id=? ORDER BY r.created_at",(workspace_id,)),
            "billing_payout_allocations":many(conn,"SELECT id,whop_payout_id,order_id,gross_amount_minor,fee_minor,markup_fee_minor,net_amount_minor,journal_entry_id,created_at FROM billing_payout_allocations WHERE workspace_id=? ORDER BY created_at",(workspace_id,)),
            "billing_payouts":many(conn,"SELECT p.* FROM billing_payouts p WHERE p.whop_payout_id IN (SELECT DISTINCT whop_payout_id FROM billing_payout_allocations WHERE workspace_id=?) ORDER BY p.created_at",(workspace_id,)),
            "billing_resolution_cases":many(conn,"SELECT id,order_id,payment_id,membership_id,outcome,refund,status,reason,amount_minor,currency,opened_at,closed_at,last_event_id,created_at,updated_at FROM billing_resolution_cases WHERE workspace_id=? ORDER BY created_at",(workspace_id,)),
            "billing_subscription_cancellation_state":many(conn,"SELECT c.* FROM billing_subscription_cancellation_state c JOIN billing_subscriptions s ON s.membership_id=c.membership_id WHERE s.workspace_id=? ORDER BY c.updated_at",(workspace_id,)),
            "ai_credit_accounts":many(conn,"SELECT id,user_id,balance_units,updated_at FROM ai_credit_accounts WHERE workspace_id=? ORDER BY user_id",(workspace_id,)),
            "ai_credit_events":many(conn,"SELECT id,user_id,event_type,units,balance_after,order_id,idempotency_key,created_at FROM ai_credit_events WHERE workspace_id=? ORDER BY created_at",(workspace_id,)),
            "ai_credit_reservations":many(conn,"SELECT id,request_id,user_id,reserved_micro_usd,captured_micro_usd,released_micro_usd,status,created_at,settled_at FROM ai_credit_reservations WHERE workspace_id=? ORDER BY created_at",(workspace_id,)),
            "ai_credit_reservation_events":many(conn,"SELECT id,reservation_id,request_id,user_id,event_type,units_micro_usd,available_balance_after_micro_usd,created_at FROM ai_credit_reservation_events WHERE workspace_id=? ORDER BY created_at",(workspace_id,)),
            "ai_credit_lots":many(conn,"SELECT id,user_id,source_type,source_id,source_order_id,source_period_start,idempotency_key,granted_units,remaining_units,expires_at,status,created_at,updated_at FROM ai_credit_lots WHERE workspace_id=? ORDER BY created_at",(workspace_id,)),
            "ai_credit_reservation_lot_allocations":many(conn,"SELECT a.* FROM ai_credit_reservation_lot_allocations a JOIN ai_credit_reservations r ON r.id=a.reservation_id WHERE r.workspace_id=? ORDER BY a.created_at",(workspace_id,)),
            "ai_credit_lot_events":many(conn,"SELECT id,lot_id,user_id,event_type,units,idempotency_key,details_json,created_at FROM ai_credit_lot_events WHERE workspace_id=? ORDER BY created_at",(workspace_id,)),
            "monetization_revenue_events":many(conn,"SELECT id,venture_id,source_type,source_id,currency,gross_amount_minor,platform_revenue_minor,partner_payable_minor,tax_liability_minor,settlement_state,approval_reference,journal_entry_id,payload_sha256,created_by,created_at FROM monetization_revenue_events WHERE workspace_id=? ORDER BY created_at",(workspace_id,)),
            "export_exclusions":[
                {"table":"sessions","reason":"Authentication sessions and session tokens are never exported."},
                {"table":"email_action_tokens","reason":"Verification and password-reset token hashes are security credentials and are never exported."},
                {"table":"whop_webhook_events","reason":"Whop-global webhook payloads have no workspace key; excluded to prevent cross-workspace data disclosure."},
                {"table":"agent_worker_heartbeats","reason":"Global worker liveness records are operational infrastructure, not workspace-owned data."},
                {"table":"ai_cost_budgets.platform","reason":"Platform-scoped budgets are excluded; workspace, member, venture and used-agent budgets are included."}
            ],
        }
        audit(conn,user["id"],ws["organization_id"],workspace_id,"workspace.exported",{"format":bundle["format"]})
    content=json.dumps(bundle,ensure_ascii=False,sort_keys=True,default=str)
    return Response(content=content,media_type="application/json",headers={"Content-Disposition":f'attachment; filename="mifounders-workspace-{workspace_id}.json"',"Cache-Control":"no-store"})

@app.get("/api/businesses")
def list_businesses(workspace_id: str,user=Depends(get_user)):
    with connect() as conn:
        member_workspace(conn,user["id"],workspace_id)
        return many(conn,"SELECT id,workspace_id,name,stage,description,objective,owner_user_id,target_date,created_at,updated_at FROM businesses WHERE workspace_id=? ORDER BY created_at DESC",(workspace_id,))
@app.post("/api/businesses")
def create_business(body: BusinessIn,user=Depends(get_user)):
    if body.stage not in {"idea","validating","building","launched","paused"}: raise HTTPException(422,"Unsupported business stage")
    with connect() as conn:
        ws=member_workspace(conn,user["id"],body.workspace_id); owner_required(ws)
        if body.target_date:
            try: datetime.strptime(body.target_date,"%Y-%m-%d")
            except ValueError: raise HTTPException(422,"target_date must use YYYY-MM-DD")
        bid=uid(); stamp=now()
        conn.execute("INSERT INTO businesses(id,workspace_id,name,stage,created_at,description,objective,owner_user_id,target_date,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?)",(bid,body.workspace_id,body.name.strip(),body.stage,stamp,body.description.strip(),body.objective.strip(),user["id"],body.target_date,stamp))
        audit(conn,user["id"],ws["organization_id"],body.workspace_id,"business.created",{"business_id":bid})
        return {"id":bid,"name":body.name.strip(),"stage":body.stage,"description":body.description,"objective":body.objective,"owner_user_id":user["id"],"target_date":body.target_date,"created_at":stamp,"updated_at":stamp}

@app.get("/api/businesses/{business_id}/milestones")
def list_business_milestones(business_id:str,user=Depends(get_user)):
    with connect() as conn:
        row=one(conn,"SELECT b.id,b.workspace_id FROM businesses b WHERE b.id=?",(business_id,))
        if not row: raise HTTPException(404,"Business not found")
        member_workspace(conn,user["id"],row["workspace_id"])
        return many(conn,"SELECT m.*,u.name AS owner_name FROM business_milestones m LEFT JOIN users u ON u.id=m.owner_user_id WHERE m.business_id=? AND m.workspace_id=? ORDER BY COALESCE(m.due_date,'9999-12-31'),m.created_at",(business_id,row["workspace_id"]))

@app.post("/api/businesses/{business_id}/milestones",status_code=201)
def create_business_milestone(business_id:str,body:MilestoneIn,user=Depends(get_user)):
    if len(body.title.strip()) < 2: raise HTTPException(422,"Milestone title must contain at least 2 non-space characters")
    if body.due_date:
        try:
            parsed=datetime.strptime(body.due_date,"%Y-%m-%d")
            if parsed.strftime("%Y-%m-%d") != body.due_date: raise ValueError
        except ValueError: raise HTTPException(422,"due_date must use YYYY-MM-DD")
    with connect() as conn:
        row=one(conn,"SELECT b.id,b.workspace_id,w.organization_id FROM businesses b JOIN workspaces w ON w.id=b.workspace_id WHERE b.id=?",(business_id,))
        if not row: raise HTTPException(404,"Business not found")
        ws=member_workspace(conn,user["id"],row["workspace_id"]); owner_required(ws)
        if body.owner_user_id and not one(conn,"SELECT user_id FROM memberships WHERE organization_id=? AND user_id=?",(row["organization_id"],body.owner_user_id)):
            raise HTTPException(422,"Milestone owner must be an organization member")
        mid=uid();stamp=now()
        conn.execute("INSERT INTO business_milestones(id,workspace_id,business_id,title,due_date,status,owner_user_id,notes,created_by,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)",(mid,row["workspace_id"],business_id,body.title.strip(),body.due_date,body.status,body.owner_user_id,body.notes.strip(),user["id"],stamp,stamp))
        audit(conn,user["id"],row["organization_id"],row["workspace_id"],"business.milestone_created",{"business_id":business_id,"milestone_id":mid})
        return {"id":mid,"workspace_id":row["workspace_id"],"business_id":business_id,"title":body.title.strip(),"due_date":body.due_date,"status":body.status,"owner_user_id":body.owner_user_id,"notes":body.notes.strip(),"created_at":stamp,"updated_at":stamp}

@app.patch("/api/milestones/{milestone_id}")
def update_business_milestone(milestone_id:str,body:MilestoneUpdate,user=Depends(get_user)):
    fields=body.model_dump(exclude_unset=True)
    if not fields: raise HTTPException(422,"At least one milestone field is required")
    if any(v is None for k,v in fields.items() if k not in {"due_date","owner_user_id"}): raise HTTPException(422,"Required milestone fields cannot be null")
    if "title" in fields and len(fields["title"].strip()) < 2: raise HTTPException(422,"Milestone title must contain at least 2 non-space characters")
    if fields.get("due_date"):
        try:
            parsed=datetime.strptime(fields["due_date"],"%Y-%m-%d")
            if parsed.strftime("%Y-%m-%d") != fields["due_date"]: raise ValueError
        except ValueError: raise HTTPException(422,"due_date must use YYYY-MM-DD")
    with connect() as conn:
        row=one(conn,"SELECT m.*,w.organization_id FROM business_milestones m JOIN workspaces w ON w.id=m.workspace_id WHERE m.id=?",(milestone_id,))
        if not row: raise HTTPException(404,"Milestone not found")
        ws=member_workspace(conn,user["id"],row["workspace_id"]); owner_required(ws)
        if fields.get("owner_user_id") == "": raise HTTPException(422,"Milestone owner must be null or a valid organization member")
        if fields.get("owner_user_id") is not None and not one(conn,"SELECT user_id FROM memberships WHERE organization_id=? AND user_id=?",(row["organization_id"],fields["owner_user_id"])):
            raise HTTPException(422,"Milestone owner must be an organization member")
        values={k:(v.strip() if isinstance(v,str) else v) for k,v in fields.items()}
        assignments=",".join(f"{k}=?" for k in values)
        conn.execute(f"UPDATE business_milestones SET {assignments},updated_at=? WHERE id=?",(*values.values(),now(),milestone_id))
        audit(conn,user["id"],row["organization_id"],row["workspace_id"],"business.milestone_updated",{"business_id":row["business_id"],"milestone_id":milestone_id,"fields":sorted(values)})
        return one(conn,"SELECT * FROM business_milestones WHERE id=?",(milestone_id,))

@app.delete("/api/milestones/{milestone_id}")
def delete_business_milestone(milestone_id:str,user=Depends(get_user)):
    with connect() as conn:
        row=one(conn,"SELECT m.*,w.organization_id FROM business_milestones m JOIN workspaces w ON w.id=m.workspace_id WHERE m.id=?",(milestone_id,))
        if not row: raise HTTPException(404,"Milestone not found")
        ws=member_workspace(conn,user["id"],row["workspace_id"]); owner_required(ws)
        conn.execute("DELETE FROM business_milestones WHERE id=?",(milestone_id,))
        audit(conn,user["id"],row["organization_id"],row["workspace_id"],"business.milestone_deleted",{"business_id":row["business_id"],"milestone_id":milestone_id})
        return {"id":milestone_id,"deleted":True}

@app.get("/api/businesses/{business_id}/blueprint")
def get_business_blueprint(business_id:str,user=Depends(get_user)):
    with connect() as conn:
        row=one(conn,"SELECT id,workspace_id FROM businesses WHERE id=?",(business_id,))
        if not row: raise HTTPException(404,"Business not found")
        member_workspace(conn,user["id"],row["workspace_id"])
        return one(conn,"SELECT * FROM business_blueprints WHERE business_id=? AND workspace_id=?",(business_id,row["workspace_id"])) or {"business_id":business_id,"workspace_id":row["workspace_id"]}

@app.put("/api/businesses/{business_id}/blueprint")
def save_business_blueprint(business_id:str,body:BusinessBlueprintIn,user=Depends(get_user)):
    values=body.model_dump()
    with connect() as conn:
        row=one(conn,"SELECT b.id,b.workspace_id,w.organization_id FROM businesses b JOIN workspaces w ON w.id=b.workspace_id WHERE b.id=?",(business_id,))
        if not row: raise HTTPException(404,"Business not found")
        ws=member_workspace(conn,user["id"],row["workspace_id"]); owner_required(ws)
        existing=one(conn,"SELECT id FROM business_blueprints WHERE business_id=? AND workspace_id=?",(business_id,row["workspace_id"]))
        stamp=now()
        if existing:
            assignments=",".join(f"{key}=?" for key in values)
            conn.execute(f"UPDATE business_blueprints SET {assignments},updated_by=?,updated_at=? WHERE id=?",
                         (*values.values(),user["id"],stamp,existing["id"]))
            blueprint_id=existing["id"]; event="business.blueprint_updated"
        else:
            blueprint_id=uid()
            columns=["id","workspace_id","business_id",*values.keys(),"created_by","updated_by","created_at","updated_at"]
            conn.execute(f"INSERT INTO business_blueprints({','.join(columns)}) VALUES({','.join('?' for _ in columns)})",
                         (blueprint_id,row["workspace_id"],business_id,*values.values(),user["id"],user["id"],stamp,stamp))
            event="business.blueprint_created"
        audit(conn,user["id"],row["organization_id"],row["workspace_id"],event,{"business_id":business_id,"blueprint_id":blueprint_id})
        return one(conn,"SELECT * FROM business_blueprints WHERE id=?",(blueprint_id,))

def _venture_pending_stage_gate(conn, assessment_id: str):
    return one(conn,"SELECT id FROM venture_stage_gate_requests WHERE assessment_id=? AND status='pending'",(assessment_id,))

def _normalize_venture_evidence_fields(fields: dict):
    for key in ("title","source_name","source_reference","source_url","summary"):
        if key in fields and fields[key] is None:
            if key in {"source_reference","source_url"}: fields[key]=""
            else: raise HTTPException(422,f"{key} cannot be null")
        if key in fields and isinstance(fields[key],str): fields[key]=fields[key].strip()
    for key,min_length in (("title",2),("source_name",2),("summary",5)):
        if key in fields and (not isinstance(fields[key],str) or len(fields[key])<min_length):
            raise HTTPException(422,f"{key} must contain at least {min_length} non-space characters")
    if "evidence_type" in fields and not fields["evidence_type"]:
        raise HTTPException(422,"evidence_type is required")
    if "source_url" in fields and fields["source_url"]:
        parsed=urlsplit(fields["source_url"])
        if parsed.scheme not in {"http","https"} or not parsed.netloc:
            raise HTTPException(422,"source_url must be an absolute HTTP or HTTPS URL")
    if "observed_at" in fields and fields["observed_at"]:
        try: datetime.fromisoformat(fields["observed_at"].replace("Z","+00:00"))
        except ValueError: raise HTTPException(422,"observed_at must use an ISO 8601 date or timestamp")
    if "checksum_sha256" in fields:
        value=(fields["checksum_sha256"] or "").strip().lower()
        if value and (len(value)!=64 or any(char not in "0123456789abcdef" for char in value)):
            raise HTTPException(422,"checksum_sha256 must contain exactly 64 hexadecimal characters")
        fields["checksum_sha256"]=value or None
    if "experiment_id" in fields and fields["experiment_id"]=="": fields["experiment_id"]=None
    if "provenance" in fields:
        provenance=fields.pop("provenance") or {}
        allowed={"capture_method","source_owner","consent_basis","notes"}
        if not isinstance(provenance,dict) or set(provenance)-allowed:
            raise HTTPException(422,"provenance may contain only capture_method, source_owner, consent_basis and notes")
        normalized={str(key):str(value).strip() for key,value in provenance.items() if str(value).strip()}
        if any(len(value)>1000 for value in normalized.values()):
            raise HTTPException(422,"Each provenance field must be 1000 characters or fewer")
        fields["provenance_json"]=json.dumps(normalized,sort_keys=True,separators=(",",":"))
    return fields

def _venture_evidence_event(conn,workspace_id,evidence_id,event_type,from_status,to_status,actor_user_id,reason="",details=None):
    previous=one(conn,"SELECT event_hash FROM venture_evidence_events WHERE evidence_id=? ORDER BY created_at DESC,id DESC LIMIT 1",(evidence_id,))
    previous_hash=previous["event_hash"] if previous else ""
    event_id=uid(); stamp=now()
    details_json=json.dumps(details or {},sort_keys=True,separators=(",",":"))
    payload={"id":event_id,"workspace_id":workspace_id,"evidence_id":evidence_id,"event_type":event_type,
             "from_status":from_status,"to_status":to_status,"actor_user_id":actor_user_id,"reason":reason,
             "details_json":details_json,"previous_hash":previous_hash,"created_at":stamp}
    event_hash=hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    conn.execute("""INSERT INTO venture_evidence_events
      (id,workspace_id,evidence_id,event_type,from_status,to_status,actor_user_id,reason,details_json,previous_hash,event_hash,created_at)
      VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
      (event_id,workspace_id,evidence_id,event_type,from_status,to_status,actor_user_id,reason,details_json,previous_hash,event_hash,stamp))
    return {"id":event_id,"event_hash":event_hash,"previous_hash":previous_hash,"created_at":stamp}

@app.get("/api/venture/assessments")
def list_venture_assessments(workspace_id: str, user=Depends(get_user)):
    with connect() as conn:
        member_workspace(conn,user["id"],workspace_id)
        rows=many(conn,"SELECT a.*,b.name AS business_name,b.stage AS business_stage FROM venture_assessments a JOIN businesses b ON b.id=a.business_id WHERE a.workspace_id=? ORDER BY a.updated_at DESC",(workspace_id,))
        for row in rows:
            row["experiments"]=many(conn,"SELECT e.*,u.name AS owner_name FROM venture_experiments e LEFT JOIN users u ON u.id=e.owner_user_id WHERE e.assessment_id=? AND e.workspace_id=? ORDER BY COALESCE(e.due_date,'9999-12-31'),e.created_at",(row["id"],workspace_id))
            row["evidence"]=many(conn,"""SELECT e.*,c.name AS creator_name,s.name AS submitter_name,r.name AS reviewer_name
              FROM venture_evidence e LEFT JOIN users c ON c.id=e.created_by
              LEFT JOIN users s ON s.id=e.submitted_by LEFT JOIN users r ON r.id=e.reviewed_by
              WHERE e.assessment_id=? AND e.workspace_id=? ORDER BY e.created_at DESC""",(row["id"],workspace_id))
            for evidence in row["evidence"]:
                evidence["provenance"]=json.loads(evidence.pop("provenance_json") or "{}")
                evidence["events"]=many(conn,"""SELECT ev.*,u.name AS actor_name FROM venture_evidence_events ev
                  LEFT JOIN users u ON u.id=ev.actor_user_id WHERE ev.evidence_id=? AND ev.workspace_id=?
                  ORDER BY ev.created_at,ev.id""",(evidence["id"],workspace_id))
                for event in evidence["events"]: event["details"]=json.loads(event.pop("details_json") or "{}")
            row["stage_gate_requests"]=many(conn,"SELECT g.*,u.name AS reviewer_name FROM venture_stage_gate_requests g LEFT JOIN users u ON u.id=g.reviewed_by WHERE g.assessment_id=? AND g.workspace_id=? ORDER BY g.created_at DESC",(row["id"],workspace_id))
            for gate in row["stage_gate_requests"]: gate["evidence_ids"]=json.loads(gate.pop("evidence_ids_json") or "[]")
        return rows

@app.post("/api/venture/assessments/{assessment_id}/evidence",status_code=201)
def create_venture_evidence(assessment_id:str,body:VentureEvidenceIn,user=Depends(get_user)):
    fields=_normalize_venture_evidence_fields(body.model_dump())
    if len(fields["title"])<2 or len(fields["source_name"])<2 or len(fields["summary"])<5:
        raise HTTPException(422,"Evidence title, source and summary must contain meaningful text")
    with connect() as conn:
        assessment=one(conn,"SELECT a.id,a.workspace_id,w.organization_id FROM venture_assessments a JOIN workspaces w ON w.id=a.workspace_id WHERE a.id=?",(assessment_id,))
        if not assessment: raise HTTPException(404,"Venture assessment not found")
        ws=member_workspace(conn,user["id"],assessment["workspace_id"]); owner_required(ws)
        if _venture_pending_stage_gate(conn,assessment_id): raise HTTPException(409,"Evidence is locked while stage-gate review is pending")
        experiment_id=fields.get("experiment_id")
        if experiment_id and not one(conn,"SELECT id FROM venture_experiments WHERE id=? AND assessment_id=? AND workspace_id=?",(experiment_id,assessment_id,assessment["workspace_id"])):
            raise HTTPException(422,"Evidence experiment must belong to this assessment")
        evidence_id=uid(); stamp=now()
        conn.execute("""INSERT INTO venture_evidence
          (id,workspace_id,assessment_id,experiment_id,title,evidence_type,source_name,source_reference,source_url,summary,
           observed_at,checksum_sha256,provenance_json,status,created_by,updated_by,created_at,updated_at)
          VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,'draft',?,?,?,?)""",
          (evidence_id,assessment["workspace_id"],assessment_id,experiment_id,fields["title"],fields["evidence_type"],
           fields["source_name"],fields.get("source_reference",""),fields.get("source_url",""),fields["summary"],
           fields.get("observed_at"),fields.get("checksum_sha256"),fields.get("provenance_json","{}"),
           user["id"],user["id"],stamp,stamp))
        event=_venture_evidence_event(conn,assessment["workspace_id"],evidence_id,"created",None,"draft",user["id"],details={"evidence_type":fields["evidence_type"],"source_name":fields["source_name"]})
        audit(conn,user["id"],ws["organization_id"],assessment["workspace_id"],"venture.evidence_created",{"assessment_id":assessment_id,"evidence_id":evidence_id,"event_hash":event["event_hash"]})
        result=one(conn,"SELECT * FROM venture_evidence WHERE id=?",(evidence_id,))
        result["provenance"]=json.loads(result.pop("provenance_json") or "{}")
        return result

@app.patch("/api/venture/evidence/{evidence_id}")
def update_venture_evidence(evidence_id:str,body:VentureEvidenceUpdate,user=Depends(get_user)):
    fields=body.model_dump(exclude_unset=True)
    if not fields: raise HTTPException(422,"At least one evidence field is required")
    fields=_normalize_venture_evidence_fields(fields)
    with connect() as conn:
        row=one(conn,"SELECT e.*,w.organization_id FROM venture_evidence e JOIN workspaces w ON w.id=e.workspace_id WHERE e.id=?",(evidence_id,))
        if not row: raise HTTPException(404,"Evidence record not found")
        ws=member_workspace(conn,user["id"],row["workspace_id"]); owner_required(ws)
        if _venture_pending_stage_gate(conn,row["assessment_id"]): raise HTTPException(409,"Evidence is locked while stage-gate review is pending")
        if row["status"] not in {"draft","changes_requested"}: raise HTTPException(409,"Only draft or changes-requested evidence can be edited")
        if fields.get("experiment_id") and not one(conn,"SELECT id FROM venture_experiments WHERE id=? AND assessment_id=? AND workspace_id=?",(fields["experiment_id"],row["assessment_id"],row["workspace_id"])):
            raise HTTPException(422,"Evidence experiment must belong to this assessment")
        values={key:(value.strip() if isinstance(value,str) else value) for key,value in fields.items()}
        assignments=",".join(f"{key}=?" for key in values); stamp=now()
        changed=conn.execute(f"UPDATE venture_evidence SET {assignments},updated_by=?,updated_at=? WHERE id=? AND status IN ('draft','changes_requested')",
                     (*values.values(),user["id"],stamp,evidence_id))
        if changed.rowcount!=1: raise HTTPException(409,"Evidence changed while the draft was being edited")
        event=_venture_evidence_event(conn,row["workspace_id"],evidence_id,"updated",row["status"],row["status"],user["id"],details={"fields":sorted(values)})
        audit(conn,user["id"],ws["organization_id"],row["workspace_id"],"venture.evidence_updated",{"assessment_id":row["assessment_id"],"evidence_id":evidence_id,"fields":sorted(values),"event_hash":event["event_hash"]})
        result=one(conn,"SELECT * FROM venture_evidence WHERE id=?",(evidence_id,))
        result["provenance"]=json.loads(result.pop("provenance_json") or "{}")
        return result

@app.post("/api/venture/evidence/{evidence_id}/submit")
def submit_venture_evidence(evidence_id:str,user=Depends(get_user)):
    with connect() as conn:
        row=one(conn,"SELECT e.*,w.organization_id FROM venture_evidence e JOIN workspaces w ON w.id=e.workspace_id WHERE e.id=?",(evidence_id,))
        if not row: raise HTTPException(404,"Evidence record not found")
        ws=member_workspace(conn,user["id"],row["workspace_id"]); owner_required(ws)
        if _venture_pending_stage_gate(conn,row["assessment_id"]): raise HTTPException(409,"Evidence is locked while stage-gate review is pending")
        if row["status"] not in {"draft","changes_requested"}: raise HTTPException(409,"Only draft or changes-requested evidence can be submitted")
        if len(row["source_name"].strip())<2 or len(row["summary"].strip())<5: raise HTTPException(422,"Evidence source and summary are required before review")
        stamp=now()
        changed=conn.execute("""UPDATE venture_evidence SET status='pending_review',submitted_by=?,submitted_at=?,
          reviewed_by=NULL,reviewed_at=NULL,review_notes='',updated_by=?,updated_at=? WHERE id=? AND status IN ('draft','changes_requested')""",
          (user["id"],stamp,user["id"],stamp,evidence_id))
        if changed.rowcount!=1: raise HTTPException(409,"Evidence changed before it could be submitted")
        event=_venture_evidence_event(conn,row["workspace_id"],evidence_id,"submitted",row["status"],"pending_review",user["id"])
        audit(conn,user["id"],ws["organization_id"],row["workspace_id"],"venture.evidence_submitted",{"assessment_id":row["assessment_id"],"evidence_id":evidence_id,"event_hash":event["event_hash"]})
        return {"id":evidence_id,"status":"pending_review","submitted_at":stamp}

@app.post("/api/venture/evidence/{evidence_id}/review")
def review_venture_evidence(evidence_id:str,body:VentureEvidenceReviewIn,user=Depends(get_user)):
    reason=body.reason.strip()
    if body.decision in {"rejected","changes_requested"} and len(reason)<5:
        raise HTTPException(422,"A review reason of at least 5 characters is required")
    with connect() as conn:
        row=one(conn,"SELECT e.*,w.organization_id FROM venture_evidence e JOIN workspaces w ON w.id=e.workspace_id WHERE e.id=?",(evidence_id,))
        if not row: raise HTTPException(404,"Evidence record not found")
        ws=member_workspace(conn,user["id"],row["workspace_id"]); owner_required(ws)
        if _venture_pending_stage_gate(conn,row["assessment_id"]): raise HTTPException(409,"Evidence is locked while stage-gate review is pending")
        if row["status"]!="pending_review": raise HTTPException(409,"Evidence is not awaiting review")
        if row["submitted_by"]==user["id"] or row["created_by"]==user["id"]: raise HTTPException(403,"The evidence author or submitter cannot review their own evidence")
        stamp=now()
        changed=conn.execute("""UPDATE venture_evidence SET status=?,reviewed_by=?,reviewed_at=?,review_notes=?,updated_by=?,updated_at=?
          WHERE id=? AND status='pending_review'""",
          (body.decision,user["id"],stamp,reason,user["id"],stamp,evidence_id))
        if changed.rowcount!=1: raise HTTPException(409,"Evidence review was already recorded by another reviewer")
        event=_venture_evidence_event(conn,row["workspace_id"],evidence_id,body.decision,"pending_review",body.decision,user["id"],reason)
        audit(conn,user["id"],ws["organization_id"],row["workspace_id"],"venture.evidence_reviewed",{"assessment_id":row["assessment_id"],"evidence_id":evidence_id,"decision":body.decision,"event_hash":event["event_hash"]})
        return {"id":evidence_id,"status":body.decision,"reviewed_by":user["id"],"reviewed_at":stamp,"review_notes":reason}

@app.get("/api/businesses/{business_id}/venture-assessment")
def get_venture_assessment(business_id: str, user=Depends(get_user)):
    with connect() as conn:
        row=one(conn,"SELECT id,workspace_id FROM businesses WHERE id=?",(business_id,))
        if not row: raise HTTPException(404,"Business not found")
        member_workspace(conn,user["id"],row["workspace_id"])
        assessment=one(conn,"SELECT * FROM venture_assessments WHERE business_id=? AND workspace_id=?",(business_id,row["workspace_id"]))
        return assessment or {"business_id":business_id,"workspace_id":row["workspace_id"],"title":"Opportunity validation","decision":"explore"}

@app.put("/api/businesses/{business_id}/venture-assessment")
def save_venture_assessment(business_id: str, body: VentureAssessmentIn, user=Depends(get_user)):
    if len(body.title.strip())<2: raise HTTPException(422,"Assessment title must contain at least 2 non-space characters")
    values=body.model_dump()
    with connect() as conn:
        row=one(conn,"SELECT b.id,b.workspace_id,w.organization_id FROM businesses b JOIN workspaces w ON w.id=b.workspace_id WHERE b.id=?",(business_id,))
        if not row: raise HTTPException(404,"Business not found")
        ws=member_workspace(conn,user["id"],row["workspace_id"]); owner_required(ws)
        existing=one(conn,"SELECT id,created_by,created_at FROM venture_assessments WHERE business_id=? AND workspace_id=?",(business_id,row["workspace_id"]))
        if existing and _venture_pending_stage_gate(conn,existing["id"]): raise HTTPException(409,"Assessment is locked while its stage-gate review is pending")
        stamp=now()
        if existing:
            assignments=",".join(f"{key}=?" for key in values)
            conn.execute(f"UPDATE venture_assessments SET {assignments},updated_by=?,updated_at=? WHERE id=?",
                         (*values.values(),user["id"],stamp,existing["id"]))
            assessment_id=existing["id"]
            event="venture.assessment_updated"
        else:
            assessment_id=uid()
            columns=["id","workspace_id","business_id",*values.keys(),"created_by","updated_by","created_at","updated_at"]
            placeholders=",".join("?" for _ in columns)
            conn.execute(f"INSERT INTO venture_assessments({','.join(columns)}) VALUES({placeholders})",
                         (assessment_id,row["workspace_id"],business_id,*values.values(),user["id"],user["id"],stamp,stamp))
            event="venture.assessment_created"
        audit(conn,user["id"],row["organization_id"],row["workspace_id"],event,
              {"business_id":business_id,"assessment_id":assessment_id,"decision":body.decision})
        return one(conn,"SELECT * FROM venture_assessments WHERE id=?",(assessment_id,))

@app.post("/api/venture/assessments/{assessment_id}/experiments",status_code=201)
def create_venture_experiment(assessment_id: str,body: VentureExperimentIn,user=Depends(get_user)):
    if len(body.title.strip())<2: raise HTTPException(422,"Experiment title must contain at least 2 non-space characters")
    if body.due_date:
        try:
            parsed=datetime.strptime(body.due_date,"%Y-%m-%d")
            if parsed.strftime("%Y-%m-%d")!=body.due_date: raise ValueError
        except ValueError: raise HTTPException(422,"due_date must use YYYY-MM-DD")
    with connect() as conn:
        assessment=one(conn,"SELECT a.*,w.organization_id FROM venture_assessments a JOIN workspaces w ON w.id=a.workspace_id WHERE a.id=?",(assessment_id,))
        if not assessment: raise HTTPException(404,"Venture assessment not found")
        ws=member_workspace(conn,user["id"],assessment["workspace_id"]); owner_required(ws)
        if _venture_pending_stage_gate(conn,assessment_id): raise HTTPException(409,"Experiments are locked while stage-gate review is pending")
        owner_user_id=body.owner_user_id or None
        if owner_user_id and not one(conn,"SELECT user_id FROM memberships WHERE organization_id=? AND user_id=?",(ws["organization_id"],owner_user_id)):
            raise HTTPException(422,"Experiment owner must be an organization member")
        experiment_id=uid(); stamp=now()
        conn.execute("""INSERT INTO venture_experiments
          (id,workspace_id,assessment_id,title,hypothesis,method,success_criteria,owner_user_id,due_date,created_by,created_at,updated_at)
          VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
          (experiment_id,assessment["workspace_id"],assessment_id,body.title.strip(),body.hypothesis.strip(),body.method.strip(),body.success_criteria.strip(),owner_user_id,body.due_date,user["id"],stamp,stamp))
        audit(conn,user["id"],ws["organization_id"],assessment["workspace_id"],"venture.experiment_created",{"assessment_id":assessment_id,"experiment_id":experiment_id})
        return one(conn,"SELECT * FROM venture_experiments WHERE id=?",(experiment_id,))

@app.patch("/api/venture/experiments/{experiment_id}")
def update_venture_experiment(experiment_id: str,body: VentureExperimentUpdate,user=Depends(get_user)):
    fields=body.model_dump(exclude_unset=True)
    if not fields: raise HTTPException(422,"At least one experiment field is required")
    if any(value is None for key,value in fields.items() if key not in {"owner_user_id","due_date"}):
        raise HTTPException(422,"Required experiment fields cannot be null")
    if "title" in fields and len(fields["title"].strip())<2: raise HTTPException(422,"Experiment title must contain at least 2 non-space characters")
    if fields.get("owner_user_id")=="": fields["owner_user_id"]=None
    if fields.get("due_date"):
        try:
            parsed=datetime.strptime(fields["due_date"],"%Y-%m-%d")
            if parsed.strftime("%Y-%m-%d")!=fields["due_date"]: raise ValueError
        except ValueError: raise HTTPException(422,"due_date must use YYYY-MM-DD")
    with connect() as conn:
        row=one(conn,"SELECT e.*,a.id AS assessment_id,w.organization_id FROM venture_experiments e JOIN venture_assessments a ON a.id=e.assessment_id JOIN workspaces w ON w.id=e.workspace_id WHERE e.id=?",(experiment_id,))
        if not row: raise HTTPException(404,"Venture experiment not found")
        ws=member_workspace(conn,user["id"],row["workspace_id"]); owner_required(ws)
        if _venture_pending_stage_gate(conn,row["assessment_id"]): raise HTTPException(409,"Experiments are locked while stage-gate review is pending")
        if fields.get("owner_user_id") and not one(conn,"SELECT user_id FROM memberships WHERE organization_id=? AND user_id=?",(ws["organization_id"],fields["owner_user_id"])):
            raise HTTPException(422,"Experiment owner must be an organization member")
        values={key:(value.strip() if isinstance(value,str) else value) for key,value in fields.items()}
        assignments=",".join(f"{key}=?" for key in values); stamp=now(); completed_at=row["completed_at"]
        if "outcome" in values: completed_at=stamp if values["outcome"] in {"validated","invalidated","inconclusive"} else None
        conn.execute(f"UPDATE venture_experiments SET {assignments},completed_at=?,updated_at=? WHERE id=?",(*values.values(),completed_at,stamp,experiment_id))
        audit(conn,user["id"],ws["organization_id"],row["workspace_id"],"venture.experiment_updated",{"assessment_id":row["assessment_id"],"experiment_id":experiment_id,"fields":sorted(values)})
        return one(conn,"SELECT * FROM venture_experiments WHERE id=?",(experiment_id,))

@app.post("/api/venture/assessments/{assessment_id}/stage-gates",status_code=201)
def request_venture_stage_gate(assessment_id: str,body: VentureStageGateIn,user=Depends(get_user)):
    if len(body.rationale.strip())<5: raise HTTPException(422,"Stage-gate rationale must contain at least 5 non-space characters")
    evidence_ids=list(dict.fromkeys(body.evidence_ids))
    with connect() as conn:
        assessment=one(conn,"SELECT a.*,w.organization_id,b.name AS business_name,b.stage AS business_stage FROM venture_assessments a JOIN workspaces w ON w.id=a.workspace_id JOIN businesses b ON b.id=a.business_id WHERE a.id=?",(assessment_id,))
        if not assessment: raise HTTPException(404,"Venture assessment not found")
        ws=member_workspace(conn,user["id"],assessment["workspace_id"]); owner_required(ws)
        if _venture_pending_stage_gate(conn,assessment_id): raise HTTPException(409,"A stage-gate review is already pending")
        allowed={"idea":{"validating","paused"},"validating":{"building","paused"},"building":{"launched","paused"},"paused":{"validating","building"},"launched":set()}
        if body.proposed_business_stage not in allowed.get(assessment["business_stage"],set()):
            raise HTTPException(409,f"Stage transition from {assessment['business_stage']} to {body.proposed_business_stage} is not allowed")
        accepted=[]
        if evidence_ids:
            placeholders=",".join("?" for _ in evidence_ids)
            accepted=many(conn,f"SELECT id,experiment_id FROM venture_evidence WHERE workspace_id=? AND assessment_id=? AND status='accepted' AND id IN ({placeholders})",
                          (assessment["workspace_id"],assessment_id,*evidence_ids))
            if {item["id"] for item in accepted}!=set(evidence_ids):
                raise HTTPException(409,"Every attached stage-gate evidence record must be independently accepted for this assessment")
        if body.proposed_business_stage in {"building","launched"}:
            if not evidence_ids:
                raise HTTPException(409,"Attach at least one independently accepted evidence record before requesting a build or launch stage")
            validated_experiments=many(conn,"SELECT id FROM venture_experiments WHERE assessment_id=? AND workspace_id=? AND outcome='validated'",(assessment_id,assessment["workspace_id"]))
            validated_ids={item["id"] for item in validated_experiments}
            if not validated_ids:
                raise HTTPException(409,"Complete at least one validated experiment before requesting a build or launch stage")
            if not any(item["experiment_id"] in validated_ids for item in accepted):
                raise HTTPException(409,"At least one attached accepted evidence record must be linked to a validated experiment")
        approval_id=uid(); request_id=uid(); stamp=now()
        summary=(f"Venture stage gate: {assessment['title']} — {assessment['business_stage']} → {body.proposed_business_stage}. "
          f"Problem: {assessment['customer_problem'][:180]}. Customer: {assessment['target_customer'][:120]}. "
          f"Accepted evidence records attached: {len(evidence_ids)}. "
          f"Rationale: {body.rationale.strip()}")[:1200]
        conn.execute("INSERT INTO approvals(id,workspace_id,action,summary,status,requested_by,reviewed_by,created_at,reviewed_at) VALUES(?,?,?,?,?,?,?,?,?)",
          (approval_id,assessment["workspace_id"],"venture.stage_gate",summary,"pending",user["id"],None,stamp,None))
        conn.execute("""INSERT INTO venture_stage_gate_requests
          (id,workspace_id,assessment_id,approval_id,current_business_stage,proposed_business_stage,rationale,evidence_ids_json,requested_by,status,created_at)
          VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
          (request_id,assessment["workspace_id"],assessment_id,approval_id,assessment["business_stage"],body.proposed_business_stage,body.rationale.strip(),
           json.dumps(evidence_ids,separators=(",",":")),user["id"],"pending",stamp))
        audit(conn,user["id"],ws["organization_id"],assessment["workspace_id"],"approval.requested",{"approval_id":approval_id,"action":"venture.stage_gate","assessment_id":assessment_id})
        audit(conn,user["id"],ws["organization_id"],assessment["workspace_id"],"venture.stage_gate_requested",{"assessment_id":assessment_id,"request_id":request_id,"approval_id":approval_id,"from_stage":assessment["business_stage"],"proposed_stage":body.proposed_business_stage,"evidence_ids":evidence_ids})
        return {"id":request_id,"approval_id":approval_id,"assessment_id":assessment_id,"status":"pending","current_business_stage":assessment["business_stage"],"proposed_business_stage":body.proposed_business_stage,"evidence_ids":evidence_ids,"created_at":stamp}

@app.get("/api/marketing/campaigns")
def list_marketing_campaigns(workspace_id: str,user=Depends(get_user)):
    with connect() as conn:
        member_workspace(conn,user["id"],workspace_id)
        rows=many(conn,"SELECT * FROM marketing_campaigns WHERE workspace_id=? ORDER BY updated_at DESC",(workspace_id,))
        for row in rows:
            row["channels"]=json.loads(row.pop("channels_json") or "[]")
        return rows

@app.post("/api/marketing/campaigns",status_code=201)
def create_marketing_campaign(body: MarketingCampaignIn,user=Depends(get_user)):
    with connect() as conn:
        ws=member_workspace(conn,user["id"],body.workspace_id); owner_required(ws)
        stamp=now(); campaign_id=uid()
        channels=list(dict.fromkeys(body.channels))
        conn.execute("""INSERT INTO marketing_campaigns
          (id,workspace_id,name,objective,audience,channels_json,content_draft,measurement_plan,status,
           created_by,updated_by,created_at,updated_at)
          VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
          (campaign_id,body.workspace_id,body.name.strip(),body.objective.strip(),body.audience.strip(),
           json.dumps(channels),body.content_draft.strip(),body.measurement_plan.strip(),"draft",
           user["id"],user["id"],stamp,stamp))
        audit(conn,user["id"],ws["organization_id"],body.workspace_id,"marketing.campaign_created",
              {"campaign_id":campaign_id,"channels":channels})
        row=one(conn,"SELECT * FROM marketing_campaigns WHERE id=?",(campaign_id,))
        row["channels"]=json.loads(row.pop("channels_json") or "[]")
        return row

@app.patch("/api/marketing/campaigns/{campaign_id}")
def update_marketing_campaign(campaign_id:str,body:MarketingCampaignUpdate,user=Depends(get_user)):
    fields=body.model_dump(exclude_unset=True)
    if not fields: raise HTTPException(422,"At least one campaign field is required")
    if any(value is None for value in fields.values()): raise HTTPException(422,"Campaign fields cannot be null; use an empty string to clear optional text")
    with connect() as conn:
        row=one(conn,"SELECT * FROM marketing_campaigns WHERE id=?",(campaign_id,))
        if not row: raise HTTPException(404,"Campaign not found")
        ws=member_workspace(conn,user["id"],row["workspace_id"]); owner_required(ws)
        if row["status"] not in ("draft","changes_requested"):
            raise HTTPException(409,"Only draft or changes-requested campaigns can be edited")
        if "name" in fields and fields["name"] is not None: fields["name"]=fields["name"].strip()
        if "objective" in fields and fields["objective"] is not None: fields["objective"]=fields["objective"].strip()
        if "audience" in fields and fields["audience"] is not None: fields["audience"]=fields["audience"].strip()
        if "content_draft" in fields and fields["content_draft"] is not None: fields["content_draft"]=fields["content_draft"].strip()
        if "measurement_plan" in fields and fields["measurement_plan"] is not None: fields["measurement_plan"]=fields["measurement_plan"].strip()
        if "channels" in fields:
            if fields["channels"] is None: raise HTTPException(422,"channels cannot be null")
            fields["channels_json"]=json.dumps(list(dict.fromkeys(fields.pop("channels"))))
        assignments=",".join(f"{key}=?" for key in fields)
        conn.execute(f"UPDATE marketing_campaigns SET {assignments},updated_by=?,updated_at=? WHERE id=?",
                     (*fields.values(),user["id"],now(),campaign_id))
        audit(conn,user["id"],ws["organization_id"],row["workspace_id"],"marketing.campaign_updated",
              {"campaign_id":campaign_id,"fields":sorted(body.model_fields_set)})
        updated=one(conn,"SELECT * FROM marketing_campaigns WHERE id=?",(campaign_id,))
        updated["channels"]=json.loads(updated.pop("channels_json") or "[]")
        return updated

@app.post("/api/marketing/campaigns/{campaign_id}/submit")
def submit_marketing_campaign(campaign_id:str,user=Depends(get_user)):
    with connect() as conn:
        row=one(conn,"SELECT * FROM marketing_campaigns WHERE id=?",(campaign_id,))
        if not row: raise HTTPException(404,"Campaign not found")
        ws=member_workspace(conn,user["id"],row["workspace_id"]); editor_required(ws)
        if row["status"] not in ("draft","changes_requested"):
            raise HTTPException(409,"Only a draft or changes-requested campaign can be submitted")
        stamp=now()
        conn.execute("""UPDATE marketing_campaigns SET status='in_review',submitted_at=?,submitted_by=?,reviewed_by=NULL,
          reviewed_at=NULL,review_notes='',updated_by=?,updated_at=? WHERE id=?""",
          (stamp,user["id"],user["id"],stamp,campaign_id))
        audit(conn,user["id"],ws["organization_id"],row["workspace_id"],"marketing.campaign_submitted",
              {"campaign_id":campaign_id})
        return {"id":campaign_id,"status":"in_review","submitted_at":stamp}

@app.post("/api/marketing/campaigns/{campaign_id}/review")
def review_marketing_campaign(campaign_id:str,body:MarketingCampaignReviewIn,user=Depends(get_user)):
    with connect() as conn:
        row=one(conn,"SELECT * FROM marketing_campaigns WHERE id=?",(campaign_id,))
        if not row: raise HTTPException(404,"Campaign not found")
        ws=member_workspace(conn,user["id"],row["workspace_id"]); owner_required(ws)
        if row["status"]!="in_review": raise HTTPException(409,"Campaign is not awaiting review")
        if row["created_by"]==user["id"] or row["submitted_by"]==user["id"]: raise HTTPException(403,"The campaign creator or requester cannot review their own campaign")
        if body.decision=="request_changes" and not body.notes.strip():
            raise HTTPException(422,"Review notes are required when requesting changes")
        stamp=now(); status="approved" if body.decision=="approve" else "changes_requested"
        conn.execute("""UPDATE marketing_campaigns SET status=?,reviewed_by=?,review_notes=?,reviewed_at=?,
          updated_by=?,updated_at=? WHERE id=?""",
          (status,user["id"],body.notes.strip(),stamp,user["id"],stamp,campaign_id))
        audit(conn,user["id"],ws["organization_id"],row["workspace_id"],"marketing.campaign_reviewed",
              {"campaign_id":campaign_id,"decision":body.decision,"status":status})
        return {"id":campaign_id,"status":status,"reviewed_by":user["id"],"reviewed_at":stamp}

@app.post("/api/marketing/campaigns/{campaign_id}/archive")
def archive_marketing_campaign(campaign_id:str,user=Depends(get_user)):
    with connect() as conn:
        row=one(conn,"SELECT * FROM marketing_campaigns WHERE id=?",(campaign_id,))
        if not row: raise HTTPException(404,"Campaign not found")
        ws=member_workspace(conn,user["id"],row["workspace_id"]); owner_required(ws)
        if row["status"]=="in_review": raise HTTPException(409,"Withdraw the review request before archiving")
        if row["status"]=="archived": return {"id":campaign_id,"status":"archived"}
        stamp=now()
        conn.execute("UPDATE marketing_campaigns SET status='archived',updated_by=?,updated_at=? WHERE id=?",
                     (user["id"],stamp,campaign_id))
        audit(conn,user["id"],ws["organization_id"],row["workspace_id"],"marketing.campaign_archived",
              {"campaign_id":campaign_id,"previous_status":row["status"]})
        return {"id":campaign_id,"status":"archived"}

@app.get("/api/teams")
def list_workspace_teams(workspace_id: str, user=Depends(get_user)):
    with connect() as conn:
        ws=member_workspace(conn,user["id"],workspace_id)
        teams=many(conn,"SELECT id,workspace_id,name,purpose,created_by,created_at,updated_at,archived_at FROM workspace_teams WHERE workspace_id=? ORDER BY archived_at IS NOT NULL,lower(name)",(workspace_id,))
        for team in teams:
            team["members"]=many(conn,"SELECT tm.id,tm.user_id,u.name,u.email,tm.assignment_title,tm.team_role,tm.responsibilities,tm.assigned_by,tm.created_at,tm.updated_at FROM workspace_team_members tm JOIN users u ON u.id=tm.user_id WHERE tm.team_id=? ORDER BY CASE tm.team_role WHEN 'lead' THEN 0 WHEN 'member' THEN 1 ELSE 2 END,lower(u.name)",(team["id"],))
        return teams

@app.post("/api/teams",status_code=201)
def create_workspace_team(body: TeamCreateIn,user=Depends(get_user)):
    name=body.name.strip()
    if len(name)<2: raise HTTPException(422,"Team name must contain at least two characters")
    with connect() as conn:
        ws=member_workspace(conn,user["id"],body.workspace_id)
        editor_required(ws)
        stamp=now(); team_id=uid()
        conn.execute("INSERT INTO workspace_teams(id,workspace_id,name,purpose,created_by,created_at,updated_at) VALUES(?,?,?,?,?,?,?)",(team_id,body.workspace_id,name,body.purpose.strip(),user["id"],stamp,stamp))
        audit(conn,user["id"],ws["organization_id"],body.workspace_id,"people.team_created",{"team_id":team_id})
        return {"id":team_id,"workspace_id":body.workspace_id,"name":name,"purpose":body.purpose.strip(),"created_by":user["id"],"created_at":stamp,"updated_at":stamp,"archived_at":None,"members":[]}

@app.patch("/api/teams/{team_id}")
def update_workspace_team(team_id:str,body:TeamUpdateIn,user=Depends(get_user)):
    fields=body.model_dump(exclude_unset=True)
    if not fields: raise HTTPException(422,"Provide at least one team field to update")
    if any(value is None for value in fields.values()): raise HTTPException(422,"Team fields cannot be null")
    if "name" in fields:
        fields["name"]=fields["name"].strip()
        if len(fields["name"])<2: raise HTTPException(422,"Team name must contain at least two characters")
    if "purpose" in fields: fields["purpose"]=fields["purpose"].strip()
    with connect() as conn:
        row=one(conn,"SELECT t.*,w.organization_id FROM workspace_teams t JOIN workspaces w ON w.id=t.workspace_id WHERE t.id=?",(team_id,))
        if not row: raise HTTPException(404,"Team not found")
        ws=member_workspace(conn,user["id"],row["workspace_id"]); editor_required(ws)
        if row["archived_at"]: raise HTTPException(409,"Archived teams cannot be edited")
        assignments=",".join(f"{key}=?" for key in fields)
        stamp=now()
        conn.execute(f"UPDATE workspace_teams SET {assignments},updated_at=? WHERE id=? AND workspace_id=?",(*fields.values(),stamp,team_id,row["workspace_id"]))
        audit(conn,user["id"],ws["organization_id"],row["workspace_id"],"people.team_updated",{"team_id":team_id,"fields":sorted(fields)})
        return one(conn,"SELECT id,workspace_id,name,purpose,created_by,created_at,updated_at,archived_at FROM workspace_teams WHERE id=?",(team_id,))

@app.post("/api/teams/{team_id}/members",status_code=201)
def assign_workspace_team_member(team_id:str,body:TeamAssignmentIn,user=Depends(get_user)):
    with connect() as conn:
        team=one(conn,"SELECT t.*,w.organization_id FROM workspace_teams t JOIN workspaces w ON w.id=t.workspace_id WHERE t.id=?",(team_id,))
        if not team: raise HTTPException(404,"Team not found")
        ws=member_workspace(conn,user["id"],team["workspace_id"]); editor_required(ws)
        if team["archived_at"]: raise HTTPException(409,"Archived teams cannot receive assignments")
        target=one(conn,"SELECT user_id FROM memberships WHERE organization_id=? AND user_id=?",(ws["organization_id"],body.user_id))
        if not target: raise HTTPException(422,"Team assignments must be existing organization members")
        stamp=now(); assignment_id=uid()
        try:
            conn.execute("INSERT INTO workspace_team_members(id,team_id,user_id,assignment_title,team_role,responsibilities,assigned_by,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?)",(assignment_id,team_id,body.user_id,body.assignment_title.strip(),body.team_role,body.responsibilities.strip(),user["id"],stamp,stamp))
        except Exception as exc:
            if is_unique_violation(exc):
                raise HTTPException(409,"This person is already assigned to the team, or the team already has a lead") from exc
            raise
        audit(conn,user["id"],ws["organization_id"],team["workspace_id"],"people.team_member_assigned",{"team_id":team_id,"assignment_id":assignment_id,"member_id":body.user_id,"team_role":body.team_role})
        return one(conn,"SELECT tm.id,tm.team_id,tm.user_id,u.name,u.email,tm.assignment_title,tm.team_role,tm.responsibilities,tm.assigned_by,tm.created_at,tm.updated_at FROM workspace_team_members tm JOIN users u ON u.id=tm.user_id WHERE tm.id=?",(assignment_id,))

@app.patch("/api/teams/{team_id}/members/{assignment_id}")
def update_workspace_team_assignment(team_id:str,assignment_id:str,body:TeamAssignmentUpdateIn,user=Depends(get_user)):
    fields=body.model_dump(exclude_unset=True)
    if not fields: raise HTTPException(422,"Provide at least one assignment field to update")
    if any(value is None for value in fields.values()): raise HTTPException(422,"Assignment fields cannot be null")
    if "assignment_title" in fields: fields["assignment_title"]=fields["assignment_title"].strip()
    if "responsibilities" in fields: fields["responsibilities"]=fields["responsibilities"].strip()
    with connect() as conn:
        team=one(conn,"SELECT t.*,w.organization_id FROM workspace_teams t JOIN workspaces w ON w.id=t.workspace_id WHERE t.id=?",(team_id,))
        if not team: raise HTTPException(404,"Team not found")
        ws=member_workspace(conn,user["id"],team["workspace_id"]); editor_required(ws)
        if team["archived_at"]: raise HTTPException(409,"Archived teams cannot be edited")
        assignment=one(conn,"SELECT id,user_id FROM workspace_team_members WHERE id=? AND team_id=?",(assignment_id,team_id))
        if not assignment: raise HTTPException(404,"Team assignment not found")
        try:
            assignments=",".join(f"{key}=?" for key in fields); stamp=now()
            conn.execute(f"UPDATE workspace_team_members SET {assignments},updated_at=? WHERE id=? AND team_id=?",(*fields.values(),stamp,assignment_id,team_id))
        except Exception as exc:
            if is_unique_violation(exc): raise HTTPException(409,"The team already has a lead") from exc
            raise
        audit(conn,user["id"],ws["organization_id"],team["workspace_id"],"people.team_assignment_updated",{"team_id":team_id,"assignment_id":assignment_id,"fields":sorted(fields)})
        return one(conn,"SELECT tm.id,tm.team_id,tm.user_id,u.name,u.email,tm.assignment_title,tm.team_role,tm.responsibilities,tm.assigned_by,tm.created_at,tm.updated_at FROM workspace_team_members tm JOIN users u ON u.id=tm.user_id WHERE tm.id=?",(assignment_id,))

@app.delete("/api/teams/{team_id}/members/{assignment_id}")
def remove_workspace_team_assignment(team_id:str,assignment_id:str,user=Depends(get_user)):
    with connect() as conn:
        team=one(conn,"SELECT t.*,w.organization_id FROM workspace_teams t JOIN workspaces w ON w.id=t.workspace_id WHERE t.id=?",(team_id,))
        if not team: raise HTTPException(404,"Team not found")
        ws=member_workspace(conn,user["id"],team["workspace_id"]); editor_required(ws)
        if team["archived_at"]: raise HTTPException(409,"Archived team assignments cannot be changed")
        removed=one(conn,"DELETE FROM workspace_team_members WHERE id=? AND team_id=? RETURNING id,user_id,team_role",(assignment_id,team_id))
        if not removed: raise HTTPException(404,"Team assignment not found")
        audit(conn,user["id"],ws["organization_id"],team["workspace_id"],"people.team_member_removed",{"team_id":team_id,"assignment_id":assignment_id,"member_id":removed["user_id"],"team_role":removed["team_role"]})
        return {"id":assignment_id,"removed":True}

@app.post("/api/teams/{team_id}/archive")
def archive_workspace_team(team_id:str,user=Depends(get_user)):
    with connect() as conn:
        team=one(conn,"SELECT t.*,w.organization_id FROM workspace_teams t JOIN workspaces w ON w.id=t.workspace_id WHERE t.id=?",(team_id,))
        if not team: raise HTTPException(404,"Team not found")
        ws=member_workspace(conn,user["id"],team["workspace_id"]); editor_required(ws)
        if team["archived_at"]: return {"id":team_id,"archived":True,"unchanged":True}
        stamp=now()
        conn.execute("UPDATE workspace_teams SET archived_at=?,updated_at=? WHERE id=? AND workspace_id=? AND archived_at IS NULL",(stamp,stamp,team_id,team["workspace_id"]))
        audit(conn,user["id"],ws["organization_id"],team["workspace_id"],"people.team_archived",{"team_id":team_id})
        return {"id":team_id,"archived":True}

@app.get("/api/contacts")
def list_contacts(workspace_id: str,user=Depends(get_user)):
    with connect() as conn:
        member_workspace(conn,user["id"],workspace_id)
        return many(conn,"SELECT id,workspace_id,name,email,company,role_title,relationship,notes,created_by,created_at,updated_at FROM contacts WHERE workspace_id=? ORDER BY lower(name)",(workspace_id,))

@app.patch("/api/businesses/{business_id}")
def update_business(business_id:str,body:BusinessUpdate,user=Depends(get_user)):
    fields=body.model_dump(exclude_unset=True)
    if not fields: raise HTTPException(422,"At least one business field is required")
    if any(v is None for k,v in fields.items() if k not in {"owner_user_id","target_date"}): raise HTTPException(422,"Required business fields cannot be null")
    if fields.get("target_date"):
        try: datetime.strptime(fields["target_date"],"%Y-%m-%d")
        except ValueError: raise HTTPException(422,"target_date must use YYYY-MM-DD")
    with connect() as conn:
        row=one(conn,"SELECT b.*,w.organization_id FROM businesses b JOIN workspaces w ON w.id=b.workspace_id WHERE b.id=?",(business_id,))
        if not row: raise HTTPException(404,"Business not found")
        ws=member_workspace(conn,user["id"],row["workspace_id"]); owner_required(ws)
        if "stage" in fields and fields["stage"]!=row["stage"] and one(conn,"SELECT id FROM venture_assessments WHERE business_id=? AND workspace_id=?",(business_id,row["workspace_id"])):
            raise HTTPException(409,"This venture uses Venture Studio stage gates; request an independent review to change its stage")
        if fields.get("owner_user_id") and not one(conn,"SELECT user_id FROM memberships WHERE organization_id=? AND user_id=?",(ws["organization_id"],fields["owner_user_id"])):
            raise HTTPException(422,"Business owner must be an organization member")
        assignments=",".join(f"{key}=?" for key in fields)
        conn.execute(f"UPDATE businesses SET {assignments},updated_at=? WHERE id=?",(*fields.values(),now(),business_id))
        audit(conn,user["id"],ws["organization_id"],row["workspace_id"],"business.updated",{"business_id":business_id,"fields":sorted(fields)})
        return one(conn,"SELECT * FROM businesses WHERE id=?",(business_id,))

@app.post("/api/contacts",status_code=201)
def create_contact(body: ContactIn,user=Depends(get_user)):
    email=body.email.strip().lower()
    if email and ("@" not in email or "." not in email.rsplit("@",1)[-1] or len(email)>254): raise HTTPException(422,"Enter a valid email address or leave it blank")
    with connect() as conn:
        ws=member_workspace(conn,user["id"],body.workspace_id); owner_required(ws)
        stamp=now(); cid=uid()
        conn.execute("INSERT INTO contacts(id,workspace_id,name,email,company,role_title,relationship,notes,created_by,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)",(cid,body.workspace_id,body.name.strip(),email,body.company.strip(),body.role_title.strip(),body.relationship,body.notes.strip(),user["id"],stamp,stamp))
        audit(conn,user["id"],ws["organization_id"],body.workspace_id,"contact.created",{"contact_id":cid,"relationship":body.relationship})
        return {"id":cid,"workspace_id":body.workspace_id,"name":body.name.strip(),"email":email,"company":body.company.strip(),"role_title":body.role_title.strip(),"relationship":body.relationship,"notes":body.notes.strip(),"created_by":user["id"],"created_at":stamp,"updated_at":stamp}

@app.patch("/api/contacts/{contact_id}")
def update_contact(contact_id:str,body:ContactUpdate,user=Depends(get_user)):
    fields=body.model_dump(exclude_unset=True)
    if not fields: raise HTTPException(422,"At least one field is required")
    if any(v is None for k,v in fields.items() if k!="email"): raise HTTPException(422,"Use an empty string to clear optional text fields")
    if "email" in fields:
        value=(fields["email"] or "").strip().lower()
        if value and ("@" not in value or "." not in value.rsplit("@",1)[-1] or len(value)>254): raise HTTPException(422,"Enter a valid email address or leave it blank")
        fields["email"]=value
    with connect() as conn:
        row=one(conn,"SELECT c.*,w.organization_id FROM contacts c JOIN workspaces w ON w.id=c.workspace_id WHERE c.id=?",(contact_id,))
        if not row: raise HTTPException(404,"Contact not found")
        ws=member_workspace(conn,user["id"],row["workspace_id"]); owner_required(ws)
        allowed={"name","email","company","role_title","relationship","notes"}
        if not set(fields)<=allowed: raise HTTPException(422,"Unsupported contact fields")
        values={k:(v.strip() if isinstance(v,str) else v) for k,v in fields.items()}
        assignments=",".join(f"{k}=?" for k in values)
        conn.execute(f"UPDATE contacts SET {assignments},updated_at=? WHERE id=?",(*values.values(),now(),contact_id))
        audit(conn,user["id"],ws["organization_id"],row["workspace_id"],"contact.updated",{"contact_id":contact_id,"fields":sorted(values)})
        return one(conn,"SELECT * FROM contacts WHERE id=?",(contact_id,))

@app.delete("/api/contacts/{contact_id}")
def delete_contact(contact_id:str,user=Depends(get_user)):
    with connect() as conn:
        row=one(conn,"SELECT c.workspace_id,w.organization_id FROM contacts c JOIN workspaces w ON w.id=c.workspace_id WHERE c.id=?",(contact_id,))
        if not row: raise HTTPException(404,"Contact not found")
        ws=member_workspace(conn,user["id"],row["workspace_id"]);owner_required(ws)
        linked=one(conn,"SELECT COUNT(*) AS n FROM opportunities WHERE workspace_id=? AND contact_id=?",(row["workspace_id"],contact_id))["n"]
        conn.execute("DELETE FROM contacts WHERE id=? AND workspace_id=?",(contact_id,row["workspace_id"]))
        audit(conn,user["id"],ws["organization_id"],row["workspace_id"],"contact.deleted",{"contact_id":contact_id,"opportunities_unlinked":linked})
        return {"id":contact_id,"deleted":True,"opportunities_unlinked":linked}

@app.get("/api/opportunities")
def list_opportunities(workspace_id: str,user=Depends(get_user)):
    with connect() as conn:
        member_workspace(conn,user["id"],workspace_id)
        rows=many(conn,"SELECT o.*,c.name AS contact_name,u.name AS owner_name FROM opportunities o LEFT JOIN contacts c ON c.id=o.contact_id LEFT JOIN users u ON u.id=o.owner_user_id WHERE o.workspace_id=? ORDER BY o.updated_at DESC",(workspace_id,))
        for row in rows:
            row["activities"]=many(conn,"SELECT id,activity_type,subject,body,occurred_at,created_by,created_at FROM opportunity_activities WHERE opportunity_id=? AND workspace_id=? ORDER BY occurred_at DESC,created_at DESC LIMIT 8",(row["id"],workspace_id))
            row["stage_history"]=many(conn,"SELECT id,from_stage,to_stage,changed_by,changed_at FROM opportunity_stage_events WHERE opportunity_id=? AND workspace_id=? ORDER BY changed_at DESC LIMIT 8",(row["id"],workspace_id))
            row["activity_count"]=one(conn,"SELECT COUNT(*) AS n FROM opportunity_activities WHERE opportunity_id=? AND workspace_id=?",(row["id"],workspace_id))["n"]
        return rows

@app.post("/api/opportunities",status_code=201)
def create_opportunity(body:OpportunityIn,user=Depends(get_user)):
    with connect() as conn:
        ws=member_workspace(conn,user["id"],body.workspace_id); owner_required(ws)
        if body.contact_id and not one(conn,"SELECT id FROM contacts WHERE id=? AND workspace_id=?",(body.contact_id,body.workspace_id)):
            raise HTTPException(422,"Contact must belong to this workspace")
        if body.owner_user_id and not one(conn,"SELECT user_id FROM memberships WHERE organization_id=? AND user_id=?",(ws["organization_id"],body.owner_user_id)):
            raise HTTPException(422,"Opportunity owner must be an organization member")
        for field_name,value in (("expected_close_date",body.expected_close_date),("follow_up_date",body.follow_up_date)):
            if value:
                try:
                    parsed=datetime.strptime(value,"%Y-%m-%d")
                    if parsed.strftime("%Y-%m-%d")!=value: raise ValueError
                except ValueError: raise HTTPException(422,f"{field_name} must use YYYY-MM-DD")
        stamp=now(); oid=uid()
        conn.execute("""INSERT INTO opportunities
          (id,workspace_id,contact_id,name,stage,estimated_value_cents,currency,expected_close_date,notes,created_by,created_at,updated_at,owner_user_id,next_step,follow_up_date)
          VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
          (oid,body.workspace_id,body.contact_id,body.name.strip(),body.stage,body.estimated_value_cents,body.currency,body.expected_close_date,body.notes.strip(),user["id"],stamp,stamp,body.owner_user_id,body.next_step.strip(),body.follow_up_date))
        conn.execute("INSERT INTO opportunity_stage_events(id,workspace_id,opportunity_id,from_stage,to_stage,changed_by,changed_at) VALUES(?,?,?,?,?,?,?)",(uid(),body.workspace_id,oid,None,body.stage,user["id"],stamp))
        audit(conn,user["id"],ws["organization_id"],body.workspace_id,"opportunity.created",{"opportunity_id":oid,"stage":body.stage,"value_provided":body.estimated_value_cents is not None,"owner_user_id":body.owner_user_id})
        return one(conn,"SELECT * FROM opportunities WHERE id=?",(oid,))

@app.patch("/api/opportunities/{opportunity_id}")
def update_opportunity(opportunity_id:str,body:OpportunityUpdate,user=Depends(get_user)):
    fields=body.model_dump(exclude_unset=True)
    if not fields: raise HTTPException(422,"At least one field is required")
    if any(v is None for k,v in fields.items() if k not in {"contact_id","estimated_value_cents","expected_close_date","owner_user_id","follow_up_date"}):
        raise HTTPException(422,"Required opportunity fields cannot be null")
    with connect() as conn:
        row=one(conn,"SELECT o.*,w.organization_id FROM opportunities o JOIN workspaces w ON w.id=o.workspace_id WHERE o.id=?",(opportunity_id,))
        if not row: raise HTTPException(404,"Opportunity not found")
        ws=member_workspace(conn,user["id"],row["workspace_id"]); owner_required(ws)
        if fields.get("contact_id") and not one(conn,"SELECT id FROM contacts WHERE id=? AND workspace_id=?",(fields["contact_id"],row["workspace_id"])):
            raise HTTPException(422,"Contact must belong to this workspace")
        if fields.get("owner_user_id") and not one(conn,"SELECT user_id FROM memberships WHERE organization_id=? AND user_id=?",(ws["organization_id"],fields["owner_user_id"])):
            raise HTTPException(422,"Opportunity owner must be an organization member")
        for field_name in ("expected_close_date","follow_up_date"):
            value=fields.get(field_name)
            if value:
                try:
                    parsed=datetime.strptime(value,"%Y-%m-%d")
                    if parsed.strftime("%Y-%m-%d")!=value: raise ValueError
                except ValueError: raise HTTPException(422,f"{field_name} must use YYYY-MM-DD")
        values={key:(value.strip() if isinstance(value,str) else value) for key,value in fields.items()}
        stamp=now(); assignments=",".join(f"{k}=?" for k in values)
        conn.execute(f"UPDATE opportunities SET {assignments},updated_at=? WHERE id=?",(*values.values(),stamp,opportunity_id))
        if "stage" in fields and fields["stage"]!=row["stage"]:
            conn.execute("INSERT INTO opportunity_stage_events(id,workspace_id,opportunity_id,from_stage,to_stage,changed_by,changed_at) VALUES(?,?,?,?,?,?,?)",(uid(),row["workspace_id"],opportunity_id,row["stage"],fields["stage"],user["id"],stamp))
            audit(conn,user["id"],ws["organization_id"],row["workspace_id"],"opportunity.stage_changed",{"opportunity_id":opportunity_id,"from_stage":row["stage"],"to_stage":fields["stage"]})
        audit(conn,user["id"],ws["organization_id"],row["workspace_id"],"opportunity.updated",{"opportunity_id":opportunity_id,"fields":sorted(fields)})
        return one(conn,"SELECT * FROM opportunities WHERE id=?",(opportunity_id,))

@app.get("/api/opportunities/{opportunity_id}/activities")
def list_opportunity_activities(opportunity_id:str,user=Depends(get_user)):
    with connect() as conn:
        row=one(conn,"SELECT workspace_id FROM opportunities WHERE id=?",(opportunity_id,))
        if not row: raise HTTPException(404,"Opportunity not found")
        member_workspace(conn,user["id"],row["workspace_id"])
        return many(conn,"SELECT id,opportunity_id,activity_type,subject,body,occurred_at,created_by,created_at FROM opportunity_activities WHERE opportunity_id=? AND workspace_id=? ORDER BY occurred_at DESC,created_at DESC LIMIT 100",(opportunity_id,row["workspace_id"]))

@app.post("/api/opportunities/{opportunity_id}/activities",status_code=201)
def create_opportunity_activity(opportunity_id:str,body:OpportunityActivityIn,user=Depends(get_user)):
    with connect() as conn:
        row=one(conn,"SELECT o.workspace_id,w.organization_id FROM opportunities o JOIN workspaces w ON w.id=o.workspace_id WHERE o.id=?",(opportunity_id,))
        if not row: raise HTTPException(404,"Opportunity not found")
        ws=member_workspace(conn,user["id"],row["workspace_id"]); owner_required(ws)
        occurred_at=body.occurred_at or now()
        try:
            parsed=datetime.fromisoformat(occurred_at.replace("Z","+00:00"))
            if parsed.tzinfo is None: raise ValueError
        except ValueError: raise HTTPException(422,"occurred_at must be an ISO-8601 timestamp with timezone")
        activity_id=uid(); stamp=now()
        conn.execute("INSERT INTO opportunity_activities(id,workspace_id,opportunity_id,activity_type,subject,body,occurred_at,created_by,created_at) VALUES(?,?,?,?,?,?,?,?,?)",
          (activity_id,row["workspace_id"],opportunity_id,body.activity_type,body.subject.strip(),body.body.strip(),occurred_at,user["id"],stamp))
        conn.execute("UPDATE opportunities SET updated_at=? WHERE id=?",(stamp,opportunity_id))
        audit(conn,user["id"],ws["organization_id"],row["workspace_id"],"opportunity.activity_created",{"opportunity_id":opportunity_id,"activity_id":activity_id,"activity_type":body.activity_type})
        return one(conn,"SELECT * FROM opportunity_activities WHERE id=?",(activity_id,))

@app.get("/api/opportunities/{opportunity_id}/stage-history")
def list_opportunity_stage_history(opportunity_id:str,user=Depends(get_user)):
    with connect() as conn:
        row=one(conn,"SELECT workspace_id FROM opportunities WHERE id=?",(opportunity_id,))
        if not row: raise HTTPException(404,"Opportunity not found")
        member_workspace(conn,user["id"],row["workspace_id"])
        return many(conn,"SELECT id,from_stage,to_stage,changed_by,changed_at FROM opportunity_stage_events WHERE opportunity_id=? AND workspace_id=? ORDER BY changed_at DESC LIMIT 100",(opportunity_id,row["workspace_id"]))

@app.delete("/api/opportunities/{opportunity_id}")
def delete_opportunity(opportunity_id:str,user=Depends(get_user)):
    with connect() as conn:
        row=one(conn,"SELECT o.workspace_id,w.organization_id FROM opportunities o JOIN workspaces w ON w.id=o.workspace_id WHERE o.id=?",(opportunity_id,))
        if not row: raise HTTPException(404,"Opportunity not found")
        ws=member_workspace(conn,user["id"],row["workspace_id"]);owner_required(ws)
        conn.execute("DELETE FROM opportunities WHERE id=? AND workspace_id=?",(opportunity_id,row["workspace_id"]))
        audit(conn,user["id"],ws["organization_id"],row["workspace_id"],"opportunity.deleted",{"opportunity_id":opportunity_id})
        return {"id":opportunity_id,"deleted":True}

@app.get("/api/projects")
def list_projects(workspace_id:str,user=Depends(get_user)):
    with connect() as conn:
        member_workspace(conn,user["id"],workspace_id)
        return many(conn,"SELECT p.*,u.name AS owner_name FROM projects p LEFT JOIN users u ON u.id=p.owner_user_id WHERE p.workspace_id=? ORDER BY p.updated_at DESC",(workspace_id,))

@app.post("/api/projects",status_code=201)
def create_project(body:ProjectIn,user=Depends(get_user)):
    with connect() as conn:
        ws=member_workspace(conn,user["id"],body.workspace_id); owner_required(ws)
        if body.due_date:
            try: datetime.strptime(body.due_date,"%Y-%m-%d")
            except ValueError: raise HTTPException(422,"due_date must use YYYY-MM-DD")
        if body.owner_user_id and not one(conn,"SELECT user_id FROM memberships WHERE organization_id=? AND user_id=?",(ws["organization_id"],body.owner_user_id)):
            raise HTTPException(422,"Project owner must be an organization member")
        pid=uid();stamp=now()
        conn.execute("INSERT INTO projects(id,workspace_id,name,description,status,owner_user_id,due_date,created_by,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?)",(pid,body.workspace_id,body.name.strip(),body.description.strip(),"planned",body.owner_user_id,body.due_date,user["id"],stamp,stamp))
        audit(conn,user["id"],ws["organization_id"],body.workspace_id,"project.created",{"project_id":pid})
        return {"id":pid,"workspace_id":body.workspace_id,"name":body.name.strip(),"description":body.description.strip(),"status":"planned","owner_user_id":body.owner_user_id,"due_date":body.due_date,"created_by":user["id"],"created_at":stamp,"updated_at":stamp}

@app.patch("/api/projects/{project_id}")
def update_project(project_id:str,body:ProjectUpdate,user=Depends(get_user)):
    fields=body.model_dump(exclude_unset=True)
    if not fields: raise HTTPException(422,"At least one project field is required")
    if any(v is None for k,v in fields.items() if k not in {"owner_user_id","due_date"}): raise HTTPException(422,"Required project fields cannot be null")
    if fields.get("due_date"):
        try: datetime.strptime(fields["due_date"],"%Y-%m-%d")
        except ValueError: raise HTTPException(422,"due_date must use YYYY-MM-DD")
    with connect() as conn:
        row=one(conn,"SELECT p.*,w.organization_id FROM projects p JOIN workspaces w ON w.id=p.workspace_id WHERE p.id=?",(project_id,))
        if not row: raise HTTPException(404,"Project not found")
        ws=member_workspace(conn,user["id"],row["workspace_id"]); owner_required(ws)
        if fields.get("owner_user_id") and not one(conn,"SELECT user_id FROM memberships WHERE organization_id=? AND user_id=?",(ws["organization_id"],fields["owner_user_id"])):
            raise HTTPException(422,"Project owner must be an organization member")
        assignments=",".join(f"{k}=?" for k in fields)
        stamp=now()
        conn.execute(f"UPDATE projects SET {assignments},updated_at=? WHERE id=?",(*fields.values(),stamp,project_id))
        if fields.get("status") and fields["status"]!=row["status"]:
            conn.execute("INSERT INTO project_status_events(id,workspace_id,project_id,from_status,to_status,changed_by,changed_at) VALUES(?,?,?,?,?,?,?)",(uid(),row["workspace_id"],project_id,row["status"],fields["status"],user["id"],stamp))
        audit(conn,user["id"],ws["organization_id"],row["workspace_id"],"project.updated",{"project_id":project_id,"fields":sorted(fields)})
        return one(conn,"SELECT * FROM projects WHERE id=?",(project_id,))

@app.get("/api/projects/{project_id}/history")
def list_project_history(project_id:str,user=Depends(get_user)):
    with connect() as conn:
        row=one(conn,"SELECT id,workspace_id FROM projects WHERE id=?",(project_id,))
        if not row: raise HTTPException(404,"Project not found")
        member_workspace(conn,user["id"],row["workspace_id"])
        return many(conn,"SELECT e.id,e.from_status,e.to_status,e.changed_at,u.name AS changed_by_name FROM project_status_events e JOIN users u ON u.id=e.changed_by WHERE e.project_id=? ORDER BY e.changed_at DESC",(project_id,))

@app.get("/api/sops")
def list_sops(workspace_id:str,user=Depends(get_user)):
    with connect() as conn:
        member_workspace(conn,user["id"],workspace_id)
        return many(conn,"SELECT d.id,d.workspace_id,d.current_version,CASE WHEN EXISTS(SELECT 1 FROM approvals a WHERE a.sop_id=d.id AND a.sop_version=d.current_version AND a.action='sop.publish' AND a.status='pending') THEN 'in_review' ELSE d.status END AS status,(SELECT a.id FROM approvals a WHERE a.sop_id=d.id AND a.sop_version=d.current_version AND a.action='sop.publish' AND a.status='pending' ORDER BY a.created_at DESC LIMIT 1) AS pending_approval_id,d.created_by,d.created_at,d.updated_at,v.title,v.content,v.authored_by,v.created_at AS version_created_at FROM sop_documents d JOIN sop_versions v ON v.sop_id=d.id AND v.version=d.current_version WHERE d.workspace_id=? ORDER BY d.updated_at DESC",(workspace_id,))

@app.post("/api/sops",status_code=201)
def create_sop(body:SOPIn,user=Depends(get_user)):
    with connect() as conn:
        ws=member_workspace(conn,user["id"],body.workspace_id); owner_required(ws)
        sid=uid();stamp=now()
        conn.execute("INSERT INTO sop_documents(id,workspace_id,current_version,status,created_by,created_at,updated_at) VALUES(?,?,1,'draft',?,?,?)",(sid,body.workspace_id,user["id"],stamp,stamp))
        conn.execute("INSERT INTO sop_versions(sop_id,version,title,content,status,authored_by,created_at) VALUES(?,1,?,?,'draft',?,?)",(sid,body.title.strip(),body.content.strip(),user["id"],stamp))
        audit(conn,user["id"],ws["organization_id"],body.workspace_id,"sop.created",{"sop_id":sid,"version":1})
        return {"id":sid,"workspace_id":body.workspace_id,"current_version":1,"status":"draft","title":body.title.strip(),"content":body.content.strip(),"created_at":stamp,"updated_at":stamp}

@app.get("/api/sops/{sop_id}/versions")
def list_sop_versions(sop_id:str,user=Depends(get_user)):
    with connect() as conn:
        row=one(conn,"SELECT workspace_id FROM sop_documents WHERE id=?",(sop_id,))
        if not row: raise HTTPException(404,"SOP not found")
        member_workspace(conn,user["id"],row["workspace_id"])
        return many(conn,"SELECT version,title,content,status,authored_by,created_at FROM sop_versions WHERE sop_id=? ORDER BY version DESC",(sop_id,))

@app.post("/api/sops/{sop_id}/versions",status_code=201)
def create_sop_version(sop_id:str,body:SOPVersionIn,user=Depends(get_user)):
    with connect() as conn:
        row=one(conn,"SELECT d.*,w.organization_id FROM sop_documents d JOIN workspaces w ON w.id=d.workspace_id WHERE d.id=?",(sop_id,))
        if not row: raise HTTPException(404,"SOP not found")
        ws=member_workspace(conn,user["id"],row["workspace_id"]);owner_required(ws)
        if row["status"]=="archived": raise HTTPException(409,"Archived SOP cannot receive new versions")
        if one(conn,"SELECT id FROM approvals WHERE sop_id=? AND action='sop.publish' AND status='pending'",(sop_id,)): raise HTTPException(409,"Procedure is locked while publication review is pending")
        changed=one(conn,"UPDATE sop_documents SET current_version=current_version+1,status='draft',updated_at=? WHERE id=? AND current_version=? RETURNING current_version",(now(),sop_id,row["current_version"]))
        if not changed: raise HTTPException(409,"SOP changed concurrently; reload the version history")
        version=changed["current_version"];stamp=now()
        conn.execute("INSERT INTO sop_versions(sop_id,version,title,content,status,authored_by,created_at) VALUES(?,?,?,?,'draft',?,?)",(sop_id,version,body.title.strip(),body.content.strip(),user["id"],stamp))
        audit(conn,user["id"],ws["organization_id"],row["workspace_id"],"sop.version_created",{"sop_id":sop_id,"version":version})
        return {"id":sop_id,"current_version":version,"status":"draft","title":body.title.strip(),"created_at":stamp}

@app.post("/api/sops/{sop_id}/submit")
def submit_sop_for_review(sop_id:str,user=Depends(get_user)):
    with connect() as conn:
        row=one(conn,"SELECT d.*,w.organization_id,v.title,v.content,v.status AS version_status FROM sop_documents d JOIN workspaces w ON w.id=d.workspace_id JOIN sop_versions v ON v.sop_id=d.id AND v.version=d.current_version WHERE d.id=?",(sop_id,))
        if not row: raise HTTPException(404,"SOP not found")
        ws=member_workspace(conn,user["id"],row["workspace_id"]); owner_required(ws)
        if row["status"]=="archived": raise HTTPException(409,"Archived SOP cannot be submitted")
        if row["version_status"]!="draft": raise HTTPException(409,"Only a draft SOP version can be submitted")
        if one(conn,"SELECT id FROM approvals WHERE sop_id=? AND sop_version=? AND action='sop.publish' AND status='pending'",(sop_id,row["current_version"])):
            raise HTTPException(409,"This SOP version is already awaiting review")
        digest=hashlib.sha256(json.dumps({"sop_id":sop_id,"version":row["current_version"],"title":row["title"],"content":row["content"]},sort_keys=True,separators=(",",":")).encode()).hexdigest()
        approval_id=uid(); stamp=now()
        summary=f"Publish procedure: {row['title']} (version {row['current_version']})"
        conn.execute("INSERT INTO approvals(id,workspace_id,action,summary,status,requested_by,reviewed_by,created_at,reviewed_at,payload_sha256,sop_id,sop_version) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
          (approval_id,row["workspace_id"],"sop.publish",summary,"pending",user["id"],None,stamp,None,digest,sop_id,row["current_version"]))
        audit(conn,user["id"],row["organization_id"],row["workspace_id"],"sop.submitted_for_review",{"sop_id":sop_id,"version":row["current_version"],"approval_id":approval_id,"payload_sha256":digest})
        return {"id":sop_id,"version":row["current_version"],"approval_id":approval_id,"status":"in_review","payload_sha256":digest}

@app.post("/api/sops/{sop_id}/publish")
def publish_sop(sop_id:str,user=Depends(get_user)):
    with connect() as conn:
        row=one(conn,"SELECT d.*,w.organization_id FROM sop_documents d JOIN workspaces w ON w.id=d.workspace_id WHERE d.id=?",(sop_id,))
        if not row: raise HTTPException(404,"SOP not found")
        ws=member_workspace(conn,user["id"],row["workspace_id"]);owner_required(ws)
        if row["status"]=="archived": raise HTTPException(409,"Archived SOP cannot be published")
        raise HTTPException(409,"Direct publication is disabled; submit the current draft for independent review")

@app.post("/api/sops/{sop_id}/archive")
def archive_sop(sop_id:str,user=Depends(get_user)):
    with connect() as conn:
        row=one(conn,"SELECT d.*,w.organization_id FROM sop_documents d JOIN workspaces w ON w.id=d.workspace_id WHERE d.id=?",(sop_id,))
        if not row: raise HTTPException(404,"SOP not found")
        ws=member_workspace(conn,user["id"],row["workspace_id"]);owner_required(ws)
        if one(conn,"SELECT id FROM approvals WHERE sop_id=? AND action='sop.publish' AND status='pending'",(sop_id,)): raise HTTPException(409,"Procedure cannot be archived while publication review is pending")
        conn.execute("UPDATE sop_versions SET status='archived' WHERE sop_id=? AND version=? AND status='draft'",(sop_id,row["current_version"]))
        conn.execute("UPDATE sop_documents SET status='archived',updated_at=? WHERE id=?",(now(),sop_id))
        audit(conn,user["id"],ws["organization_id"],row["workspace_id"],"sop.archived",{"sop_id":sop_id,"version":row["current_version"]})
        return {"id":sop_id,"status":"archived"}

@app.get("/api/tasks")
def list_tasks(workspace_id: str,division_id: Optional[str]=None,status: Optional[str]=None,priority: Optional[str]=None,assigned_to: Optional[str]=None,due_before: Optional[str]=None,user=Depends(get_user)):
    task_select="SELECT t.*,u.name AS assignee_name,(SELECT COUNT(*) FROM task_comments c WHERE c.task_id=t.id) AS comment_count,(SELECT COUNT(*) FROM task_dependencies d WHERE d.task_id=t.id) AS dependency_count FROM tasks t LEFT JOIN users u ON u.id=t.assigned_to"
    clauses=["t.workspace_id=?"]; params=[workspace_id]
    if division_id: clauses.append("t.division_id=?"); params.append(division_id)
    if status:
        if status not in {"todo","doing","blocked","done","cancelled"}: raise HTTPException(422,"Unsupported task status filter")
        clauses.append("t.status=?"); params.append(status)
    if priority:
        if priority not in {"low","normal","high"}: raise HTTPException(422,"Unsupported priority filter")
        clauses.append("t.priority=?"); params.append(priority)
    if assigned_to: clauses.append("t.assigned_to=?"); params.append(assigned_to)
    if due_before:
        try: datetime.strptime(due_before,"%Y-%m-%d")
        except ValueError: raise HTTPException(422,"due_before must use YYYY-MM-DD")
        clauses.append("t.due_date IS NOT NULL AND t.due_date<=?"); params.append(due_before)
    with connect() as conn:
        member_workspace(conn,user["id"],workspace_id)
        return many(conn,task_select+" WHERE "+" AND ".join(clauses)+" ORDER BY t.created_at DESC",tuple(params))
@app.post("/api/tasks")
def create_task(body: TaskIn,user=Depends(get_user)):
    if body.division_id not in {d["id"] for d in DIVISIONS}: raise HTTPException(422,"Unknown division")
    if body.priority not in {"low","normal","high"}: raise HTTPException(422,"Priority must be low, normal, or high")
    with connect() as conn:
        ws=member_workspace(conn,user["id"],body.workspace_id); owner_required(ws)
        if body.due_date:
            try: datetime.strptime(body.due_date,"%Y-%m-%d")
            except ValueError: raise HTTPException(422,"due_date must use YYYY-MM-DD")
        if body.assigned_to and not one(conn,"SELECT user_id FROM memberships WHERE organization_id=? AND user_id=?",(ws["organization_id"],body.assigned_to)):
            raise HTTPException(422,"Assignee must be an organization member")
        tid=uid(); stamp=now(); conn.execute("INSERT INTO tasks(id,workspace_id,title,description,division_id,status,priority,assigned_agent_id,created_at,updated_at,due_date,assigned_to) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",(tid,body.workspace_id,body.title.strip(),body.description.strip(),body.division_id,"todo",body.priority,None,stamp,stamp,body.due_date,body.assigned_to))
        audit(conn,user["id"],ws["organization_id"],body.workspace_id,"task.created",{"task_id":tid,"assigned_to":body.assigned_to,"due_date":body.due_date})
        return {"id":tid,"title":body.title.strip(),"description":body.description,"division_id":body.division_id,"status":"todo","priority":body.priority,"assigned_to":body.assigned_to,"due_date":body.due_date,"created_at":stamp}
@app.patch("/api/tasks/{task_id}")
def update_task(task_id:str,body:TaskUpdate,user=Depends(get_user)):
    with connect() as conn:
        row=one(conn,"SELECT t.*,w.organization_id FROM tasks t JOIN workspaces w ON w.id=t.workspace_id JOIN memberships m ON m.organization_id=w.organization_id WHERE t.id=? AND m.user_id=?",(task_id,user["id"]))
        if not row: raise HTTPException(404,"Task not found")
        editor_required(member_workspace(conn,user["id"],row["workspace_id"]))
        fields=body.model_dump(exclude_unset=True)
        if not fields: raise HTTPException(422,"At least one task field is required")
        if any(v is None for k,v in fields.items() if k not in {"due_date","assigned_to"}): raise HTTPException(422,"Required task fields cannot be null")
        if fields.get("status") is not None and fields["status"] not in {"todo","doing","blocked","done","cancelled"}: raise HTTPException(422,"Unsupported task status")
        if fields.get("priority") is not None and fields["priority"] not in {"low","normal","high"}: raise HTTPException(422,"Unsupported priority")
        if fields.get("due_date"):
            try: datetime.strptime(fields["due_date"],"%Y-%m-%d")
            except ValueError: raise HTTPException(422,"due_date must use YYYY-MM-DD")
        if fields.get("assigned_to") and not one(conn,"SELECT user_id FROM memberships WHERE organization_id=? AND user_id=?",(row["organization_id"],fields["assigned_to"])):
            raise HTTPException(422,"Assignee must be an organization member")
        assignments=",".join(f"{key}=?" for key in fields)
        conn.execute(f"UPDATE tasks SET {assignments},updated_at=? WHERE id=?",(*fields.values(),now(),task_id))
        audit(conn,user["id"],row["organization_id"],row["workspace_id"],"task.updated",{"task_id":task_id,"fields":sorted(fields)})
        return one(conn,"SELECT * FROM tasks WHERE id=?",(task_id,))

@app.get("/api/tasks/{task_id}/comments")
def list_task_comments(task_id:str,user=Depends(get_user)):
    with connect() as conn:
        task=one(conn,"SELECT id,workspace_id FROM tasks WHERE id=?",(task_id,))
        if not task: raise HTTPException(404,"Task not found")
        member_workspace(conn,user["id"],task["workspace_id"])
        return many(conn,"SELECT c.id,c.task_id,c.workspace_id,c.author_id,u.name AS author_name,c.body,c.created_at FROM task_comments c JOIN users u ON u.id=c.author_id WHERE c.task_id=? AND c.workspace_id=? ORDER BY c.created_at DESC LIMIT 100",(task_id,task["workspace_id"]))

@app.post("/api/tasks/{task_id}/comments",status_code=201)
def add_task_comment(task_id:str,body:TaskCommentIn,user=Depends(get_user)):
    text=body.body.strip()
    if not text: raise HTTPException(422,"Task note cannot be blank")
    with connect() as conn:
        task=one(conn,"SELECT t.id,t.workspace_id,w.organization_id FROM tasks t JOIN workspaces w ON w.id=t.workspace_id WHERE t.id=?",(task_id,))
        if not task: raise HTTPException(404,"Task not found")
        ws=member_workspace(conn,user["id"],task["workspace_id"])
        if ws["role"]=="viewer": raise HTTPException(403,"Viewer role cannot add task notes")
        comment_id=uid();stamp=now()
        conn.execute("INSERT INTO task_comments(id,task_id,workspace_id,author_id,body,created_at) VALUES(?,?,?,?,?,?)",(comment_id,task_id,task["workspace_id"],user["id"],text,stamp))
        audit(conn,user["id"],task["organization_id"],task["workspace_id"],"task.comment_added",{"task_id":task_id,"comment_id":comment_id})
        return {"id":comment_id,"task_id":task_id,"workspace_id":task["workspace_id"],"author_id":user["id"],"author_name":user["name"],"body":text,"created_at":stamp}

@app.get("/api/tasks/{task_id}/dependencies")
def list_task_dependencies(task_id:str,user=Depends(get_user)):
    with connect() as conn:
        row=one(conn,"SELECT id,workspace_id FROM tasks WHERE id=?",(task_id,))
        if not row: raise HTTPException(404,"Task not found")
        member_workspace(conn,user["id"],row["workspace_id"])
        blocked_by=many(conn,"SELECT d.depends_on_task_id AS id,t.title,t.status FROM task_dependencies d JOIN tasks t ON t.id=d.depends_on_task_id WHERE d.task_id=? ORDER BY t.title",(task_id,))
        blocks=many(conn,"SELECT d.task_id AS id,t.title,t.status FROM task_dependencies d JOIN tasks t ON t.id=d.task_id WHERE d.depends_on_task_id=? ORDER BY t.title",(task_id,))
        return {"blocked_by":blocked_by,"blocks":blocks}

@app.post("/api/tasks/{task_id}/dependencies",status_code=201)
def add_task_dependency(task_id:str,body:TaskDependencyIn,user=Depends(get_user)):
    depends_on=body.depends_on_task_id.strip()
    if depends_on==task_id: raise HTTPException(422,"A task cannot depend on itself")
    with connect() as conn:
        row=one(conn,"SELECT t.id,t.workspace_id,w.organization_id FROM tasks t JOIN workspaces w ON w.id=t.workspace_id WHERE t.id=?",(task_id,))
        if not row: raise HTTPException(404,"Task not found")
        ws=member_workspace(conn,user["id"],row["workspace_id"])
        if ws["role"]=="viewer": raise HTTPException(403,"Viewer role cannot change task dependencies")
        if not one(conn,"SELECT id FROM tasks WHERE id=? AND workspace_id=?",(depends_on,row["workspace_id"])):
            raise HTTPException(422,"Dependency must be a task in this workspace")
        frontier, seen = [depends_on], set()
        while frontier:
            current=frontier.pop()
            if current==task_id: raise HTTPException(409,"That dependency would create a cycle")
            if current in seen: continue
            if len(seen)>=5000: raise HTTPException(409,"Dependency graph is too large to validate safely")
            seen.add(current)
            frontier.extend(r["depends_on_task_id"] for r in many(conn,"SELECT depends_on_task_id FROM task_dependencies WHERE task_id=?",(current,)))
        if one(conn,"SELECT 1 AS x FROM task_dependencies WHERE task_id=? AND depends_on_task_id=?",(task_id,depends_on)):
            raise HTTPException(409,"That dependency already exists")
        conn.execute("INSERT INTO task_dependencies(task_id,depends_on_task_id,workspace_id,created_by,created_at) VALUES(?,?,?,?,?)",(task_id,depends_on,row["workspace_id"],user["id"],now()))
        audit(conn,user["id"],row["organization_id"],row["workspace_id"],"task.dependency_added",{"task_id":task_id,"depends_on_task_id":depends_on})
        return {"task_id":task_id,"depends_on_task_id":depends_on,"created":True}

@app.delete("/api/tasks/{task_id}/dependencies/{depends_on_task_id}")
def remove_task_dependency(task_id:str,depends_on_task_id:str,user=Depends(get_user)):
    with connect() as conn:
        row=one(conn,"SELECT t.id,t.workspace_id,w.organization_id FROM tasks t JOIN workspaces w ON w.id=t.workspace_id WHERE t.id=?",(task_id,))
        if not row: raise HTTPException(404,"Task not found")
        ws=member_workspace(conn,user["id"],row["workspace_id"])
        if ws["role"]=="viewer": raise HTTPException(403,"Viewer role cannot change task dependencies")
        removed=conn.execute("DELETE FROM task_dependencies WHERE task_id=? AND depends_on_task_id=? AND workspace_id=?",(task_id,depends_on_task_id,row["workspace_id"])).rowcount
        if not removed: raise HTTPException(404,"Dependency not found")
        audit(conn,user["id"],row["organization_id"],row["workspace_id"],"task.dependency_removed",{"task_id":task_id,"depends_on_task_id":depends_on_task_id})
        return {"task_id":task_id,"depends_on_task_id":depends_on_task_id,"deleted":True}

def planning_suggestions(objective: str) -> list[dict]:
    plan=[
      ("Clarify the outcome, target customer, scope, and success measure","founder-hq"),
      ("Gather evidence and record assumptions, sources, and open questions","venture-studio"),
      ("Draft the business or delivery plan with concrete milestones","business-builder"),
      ("Create the first operating tasks and assign human owners","operations-center"),
      ("Review risks, permissions, and any required human approvals","legal-governance")]
    if any(word in objective.lower() for word in ["market", "competitor", "opportunity"]): plan[0]=(plan[0][0],"venture-studio")
    return [{"title":title,"division_id":division,"status":"suggested"} for title,division in plan]

@app.get("/api/planning/capabilities")
def planning_capabilities(user=Depends(get_user)):
    cfg=planning_gateway_settings()
    return {"ai_preview_enabled":cfg["enabled"],"model":cfg["model"],"daily_limit":cfg["daily_limit"],"note":"AI planning is optional and server-configured. When enabled, the user objective alone is sent to the configured provider only after explicit per-request consent; workspace records and tools are not supplied."}

@app.post("/api/command")
def command(body:CommandIn,idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),user=Depends(get_user)):
    """Create a short-lived planning preview; AI is an optional, explicit, server-configured path."""
    cfg=planning_gateway_settings(); use_ai=body.use_ai
    if use_ai and not body.data_consent: raise HTTPException(422,"Explicit consent is required before sending the objective to the configured model provider")
    if use_ai and not cfg["enabled"]: raise HTTPException(503,"AI planning is disabled or not fully configured")
    if use_ai and not idempotency_key: raise HTTPException(422,"Idempotency-Key is required for AI planning requests")
    objective=body.objective.strip(); model_name=None
    with connect() as conn:
        ws=member_workspace(conn,user["id"],body.workspace_id); owner_required(ws)
        stamp=datetime.now(timezone.utc); stamp_text=stamp.isoformat()
        pending=one(conn,"SELECT COUNT(*) AS n FROM planning_previews WHERE workspace_id=? AND requested_by=? AND status='draft' AND expires_at>?",(body.workspace_id,user["id"],stamp_text))["n"]
        if pending>=5: raise HTTPException(429,"Finish or discard an open planning preview before creating another")
        conn.execute("UPDATE planning_previews SET status='expired' WHERE workspace_id=? AND requested_by=? AND status='draft' AND expires_at<=?",(body.workspace_id,user["id"],stamp_text))
        conn.execute("DELETE FROM planning_previews WHERE status='expired' AND expires_at<?",((stamp-timedelta(days=1)).isoformat(),))
        if use_ai:
            utc_day=stamp.date().isoformat()
            reserved=one(conn,"INSERT INTO ai_planning_usage(user_id,workspace_id,utc_day,request_count,updated_at) VALUES(?,?,?,1,?) ON CONFLICT(user_id,workspace_id,utc_day) DO UPDATE SET request_count=ai_planning_usage.request_count+1,updated_at=excluded.updated_at WHERE ai_planning_usage.request_count<? RETURNING request_count",(user["id"],body.workspace_id,utc_day,stamp_text,cfg["daily_limit"]))
            if not reserved: raise HTTPException(429,"Daily AI planning limit reached for this workspace user")
            model_name=cfg["model"]
            audit(conn,user["id"],ws["organization_id"],body.workspace_id,"planning.model_call_requested",{"model":model_name,"objective_characters":len(objective),"workspace_records_sent":0})
    if use_ai:
        try: suggestions,model_name=generate_ai_plan(objective,workspace_id=body.workspace_id,user_id=user["id"],idempotency_key=idempotency_key)
        except GatewayUnavailable as exc:
            with connect() as conn:
                ws=member_workspace(conn,user["id"],body.workspace_id)
                audit(conn,user["id"],ws["organization_id"],body.workspace_id,"planning.model_call_failed",{"model":model_name,"failure":"provider_or_schema_error"})
            raise HTTPException(502,str(exc)) from exc
    else:
        suggestions=planning_suggestions(objective)
    with connect() as conn:
        ws=member_workspace(conn,user["id"],body.workspace_id); owner_required(ws)
        stamp=datetime.now(timezone.utc); stamp_text=stamp.isoformat(); expires=(stamp+timedelta(minutes=15)).isoformat(); preview_id=uid()
        draft={"objective":objective,"tasks":suggestions,"source_records":[],"model_used":use_ai,"model_name":model_name,"execution_enabled":False}
        conn.execute("INSERT INTO planning_previews(id,workspace_id,requested_by,objective,draft_json,status,expires_at,created_at) VALUES(?,?,?,?,?,'draft',?,?)",(preview_id,body.workspace_id,user["id"],objective,json.dumps(draft,sort_keys=True),expires,stamp_text))
        audit(conn,user["id"],ws["organization_id"],body.workspace_id,"planning.preview_created",{"preview_id":preview_id,"task_count":len(suggestions),"expires_at":expires,"model_used":use_ai,"model":model_name})
        msg=("AI-generated draft preview only. No workspace records or tools were supplied; nothing is saved until you confirm." if use_ai else "Rule-based preview only. No tasks were saved, no workspace records were read, and no AI model or external action was used.")
        return {"id":preview_id,"status":"draft","expires_at":expires,**draft,"message":msg}

@app.post("/api/command/{preview_id}/discard")
def discard_planning_preview(preview_id:str,user=Depends(get_user)):
    with connect() as conn:
        preview=one(conn,"SELECT * FROM planning_previews WHERE id=? AND requested_by=?",(preview_id,user["id"]))
        if not preview: raise HTTPException(404,"Planning preview not found")
        ws=member_workspace(conn,user["id"],preview["workspace_id"]); owner_required(ws)
        if preview["status"]=="expired": return {"id":preview_id,"status":"discarded","already_discarded":True,"execution_enabled":False}
        if preview["status"]!="draft": raise HTTPException(409,"Only an uncommitted preview can be discarded")
        stamp=now(); changed=one(conn,"UPDATE planning_previews SET status='expired',expires_at=? WHERE id=? AND status='draft' RETURNING id",(stamp,preview_id))
        if not changed: raise HTTPException(409,"Planning preview changed concurrently")
        audit(conn,user["id"],ws["organization_id"],preview["workspace_id"],"planning.preview_discarded",{"preview_id":preview_id})
        return {"id":preview_id,"status":"discarded","execution_enabled":False}

@app.post("/api/command/{preview_id}/commit")
def commit_planning_preview(preview_id:str,body:PlanningCommitIn,user=Depends(get_user)):
    with connect() as conn:
        preview=one(conn,"SELECT * FROM planning_previews WHERE id=? AND requested_by=?",(preview_id,user["id"]))
        if not preview: raise HTTPException(404,"Planning preview not found")
        ws=member_workspace(conn,user["id"],preview["workspace_id"]); owner_required(ws)
        if preview["status"]=="committed" and preview["result_json"]:
            replay=json.loads(preview["result_json"]); run=one(conn,"SELECT state FROM workflow_runs WHERE source_preview_id=?",(preview_id,))
            if run: replay["workflow"]["state"]=run["state"]
            return {**replay,"idempotent_replay":True}
        if preview["status"]!="draft" or preview["expires_at"]<=now(): raise HTTPException(409,"Planning preview expired or is no longer pending")
        stamp=now(); claimed=one(conn,"UPDATE planning_previews SET status='committed',committed_at=? WHERE id=? AND status='draft' AND expires_at>? RETURNING id",(stamp,preview_id,stamp))
        if not claimed:
            current=one(conn,"SELECT status,result_json FROM planning_previews WHERE id=?",(preview_id,))
            if current and current["status"]=="committed" and current["result_json"]:
                replay=json.loads(current["result_json"]); run=one(conn,"SELECT state FROM workflow_runs WHERE source_preview_id=?",(preview_id,))
                if run: replay["workflow"]["state"]=run["state"]
                return {**replay,"idempotent_replay":True}
            raise HTTPException(409,"Planning preview expired or was committed concurrently")
        draft=json.loads(preview["draft_json"]); objective=draft["objective"]; created=[]
        for suggestion in draft["tasks"]:
            task_id=uid(); conn.execute("INSERT INTO tasks(id,workspace_id,title,description,division_id,status,priority,assigned_agent_id,created_at,updated_at,due_date,assigned_to) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",(task_id,preview["workspace_id"],suggestion["title"],objective,suggestion["division_id"],"todo","normal",None,stamp,stamp,None,None))
            created.append({"id":task_id,"title":suggestion["title"],"division_id":suggestion["division_id"],"status":"todo"})
        payload_hash=hashlib.sha256(json.dumps(draft,sort_keys=True,separators=(",",":")).encode()).hexdigest(); run_id=uid()
        conn.execute("INSERT INTO workflow_runs(id,workspace_id,created_by,source_preview_id,idempotency_key,payload_sha256,state,task_ids_json,created_at,updated_at) VALUES(?,?,?,?,?,?,'planned',?,?,?)",(run_id,preview["workspace_id"],user["id"],preview_id,preview_id,payload_hash,json.dumps([t["id"] for t in created]),stamp,stamp))
        sensitive=any(term in objective.lower() for term in ("send email","publish","spend money","pay ","sign contract","delete data","change access"))
        approval=None
        if sensitive:
            aid=uid(); approval_expiry=(datetime.now(timezone.utc)+timedelta(hours=24)).isoformat()
            conn.execute("INSERT INTO approvals(id,workspace_id,action,summary,status,requested_by,reviewed_by,created_at,reviewed_at,workflow_run_id,payload_sha256,expires_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",(aid,preview["workspace_id"],"review_required","Review this exact planning payload; no external action is authorized: "+objective[:700],"pending",user["id"],None,stamp,None,run_id,payload_hash,approval_expiry)); approval={"id":aid,"status":"pending","payload_sha256":payload_hash,"expires_at":approval_expiry}
        result={"mode":"planning_preview_ai" if draft.get("model_used") else "planning_scaffold_not_ai","message":"Confirmed: suggested tasks were saved. This created a durable plan record only; no agent, integration, or external action ran.","objective":objective,"tasks":created,"approval":approval,"workflow":{"id":run_id,"state":"planned","payload_sha256":payload_hash,"execution_enabled":False},"model_used":bool(draft.get("model_used")),"execution_enabled":False}
        stored_result={k:v for k,v in result.items() if k!="objective"}
        conn.execute("UPDATE planning_previews SET result_json=?,objective='',draft_json=? WHERE id=?",(json.dumps(stored_result,sort_keys=True),json.dumps({"model_used":False,"execution_enabled":False},sort_keys=True),preview_id))
        audit(conn,user["id"],ws["organization_id"],preview["workspace_id"],"planning.preview_committed",{"preview_id":preview_id,"workflow_id":run_id,"task_count":len(created),"approval_created":bool(approval),"payload_sha256":payload_hash})
        return result

@app.get("/api/workflows")
def list_workflow_runs(workspace_id:str,user=Depends(get_user)):
    with connect() as conn:
        member_workspace(conn,user["id"],workspace_id)
        rows=many(conn,"SELECT id,workspace_id,created_by,source_preview_id,idempotency_key,payload_sha256,state,task_ids_json,created_at,updated_at FROM workflow_runs WHERE workspace_id=? ORDER BY created_at DESC",(workspace_id,))
        for row in rows: row["task_ids"]=json.loads(row.pop("task_ids_json")); row["execution_enabled"]=False
        return rows

@app.post("/api/workflows/{run_id}/cancel")
def cancel_workflow_run(run_id:str,user=Depends(get_user)):
    with connect() as conn:
        run=one(conn,"SELECT * FROM workflow_runs WHERE id=?",(run_id,))
        if not run: raise HTTPException(404,"Workflow record not found")
        ws=member_workspace(conn,user["id"],run["workspace_id"]); owner_required(ws)
        if run["state"]=="cancelled": return {"id":run_id,"state":"cancelled","execution_enabled":False,"already_cancelled":True}
        if run["state"]!="planned": raise HTTPException(409,"Only an unstarted plan record can be cancelled")
        stamp=now(); changed=one(conn,"UPDATE workflow_runs SET state='cancelled',updated_at=? WHERE id=? AND state='planned' RETURNING id",(stamp,run_id))
        if not changed: raise HTTPException(409,"Workflow state changed concurrently")
        audit(conn,user["id"],ws["organization_id"],run["workspace_id"],"workflow.plan_cancelled",{"workflow_id":run_id,"payload_sha256":run["payload_sha256"]})
        return {"id":run_id,"state":"cancelled","execution_enabled":False}


def normalized_spec_content(body: AgentSpecDraftIn) -> dict:
    fields = {
        "requested_capabilities": body.requested_capabilities,
        "allowed_data_scopes": body.allowed_data_scopes,
        "proposed_actions": body.proposed_actions,
        "human_approval_actions": body.human_approval_actions,
    }
    for name, values in fields.items():
        if len(values) != len(set(values)):
            raise HTTPException(422, f"{name} must not contain duplicates")
    unknown = sorted(set(body.requested_capabilities) - set(AGENT_CAPABILITY_BY_ID))
    if unknown:
        raise HTTPException(422, "Requested capability is not in the reviewed capability catalog")
    allowed_scopes = {scope for cap in body.requested_capabilities for scope in AGENT_CAPABILITY_BY_ID[cap]["allowed_data_scopes"]}
    allowed_actions = {action for cap in body.requested_capabilities for action in AGENT_CAPABILITY_BY_ID[cap]["allowed_actions"]}
    required_reviews = {action for cap in body.requested_capabilities for action in AGENT_CAPABILITY_BY_ID[cap]["human_review_required_actions"]}
    if set(body.allowed_data_scopes) - allowed_scopes:
        raise HTTPException(422, "A data scope is outside the selected capability catalog entries")
    if set(body.proposed_actions) - allowed_actions:
        raise HTTPException(422, "A proposed action is outside the selected capability catalog entries")
    if set(body.human_approval_actions) - set(body.proposed_actions):
        raise HTTPException(422, "Human-review actions must be among the proposed actions")
    if required_reviews & set(body.proposed_actions) - set(body.human_approval_actions):
        raise HTTPException(422, "The capability catalog requires human review for this proposed action")
    model = body.model_selection.strip() if body.model_selection else None
    if model and (any(ord(ch) < 32 for ch in model) or any(word in model.lower() for word in ("api_key", "api-key", "secret", "password", "token="))):
        raise HTTPException(422, "Model selection is a non-secret label only; credentials are not accepted")
    return {
        "name": body.name.strip(),
        "role_definition": body.role_definition.strip(),
        "mission": body.mission.strip(),
        "instructions": [line.strip() for line in body.instructions if line.strip()],
        "model_selection": model,
        "requested_capabilities": body.requested_capabilities,
        "allowed_data_scopes": body.allowed_data_scopes,
        "proposed_actions": body.proposed_actions,
        "human_approval_actions": body.human_approval_actions,
    }

def spec_version_content(row: dict) -> dict:
    result = dict(row)
    for field, column in (("instructions","instructions_json"),("requested_capabilities","requested_capabilities_json"),("allowed_data_scopes","allowed_data_scopes_json"),("proposed_actions","proposed_actions_json"),("human_approval_actions","human_approval_actions_json")):
        result[field] = json.loads(result.pop(column) or "[]")
    return result

def insert_agent_spec_version(conn, spec_id: str, version: int, content: dict, author_id: str, state: str = "draft") -> str:
    version_id = uid(); stamp = now()
    conn.execute("INSERT INTO agent_spec_versions(id,specification_id,version,state,role_definition,mission,instructions_json,model_selection,requested_capabilities_json,allowed_data_scopes_json,proposed_actions_json,human_approval_actions_json,author_id,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (
        version_id,spec_id,version,state,content["role_definition"],content["mission"],json.dumps(content["instructions"]),content["model_selection"],json.dumps(content["requested_capabilities"]),json.dumps(content["allowed_data_scopes"]),json.dumps(content["proposed_actions"]),json.dumps(content["human_approval_actions"]),author_id,stamp,stamp))
    return version_id

@app.get("/api/agents/capabilities")
def agent_capability_catalog(user=Depends(get_user)):
    return {"items":AGENT_CAPABILITIES,"execution_enabled":False,"note":"Catalog entries describe proposed capability scopes only. They do not grant runtime permissions or enable tools."}

@app.get("/api/workspaces/{workspace_id}/agent-specifications")
def list_agent_specifications(workspace_id: str, user=Depends(get_user)):
    with connect() as conn:
        member_workspace(conn,user["id"],workspace_id)
        rows=many(conn,"SELECT s.id,s.workspace_id,s.owner_id,s.name,s.status,s.current_version,s.published_version,s.created_at,s.updated_at,v.id AS version_id,v.state AS version_state,v.role_definition,v.mission,v.instructions_json,v.model_selection,v.requested_capabilities_json,v.allowed_data_scopes_json,v.proposed_actions_json,v.human_approval_actions_json,v.author_id,v.reviewer_id,v.review_notes,v.published_at FROM agent_specifications s LEFT JOIN agent_spec_versions v ON v.specification_id=s.id AND v.version=s.current_version WHERE s.workspace_id=? ORDER BY s.updated_at DESC",(workspace_id,))
        return [spec_version_content(row) for row in rows]

@app.post("/api/workspaces/{workspace_id}/agent-specifications",status_code=201)
def create_agent_specification(workspace_id: str, body: AgentSpecDraftIn, user=Depends(get_user)):
    content=normalized_spec_content(body)
    with connect() as conn:
        ws=member_workspace(conn,user["id"],workspace_id); owner_required(ws)
        spec_id=uid(); stamp=now()
        conn.execute("INSERT INTO agent_specifications(id,workspace_id,owner_id,name,status,current_version,published_version,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?)",(spec_id,workspace_id,user["id"],content["name"],"draft",1,None,stamp,stamp))
        version_id=insert_agent_spec_version(conn,spec_id,1,content,user["id"])
        audit(conn,user["id"],ws["organization_id"],workspace_id,"agent_spec.created",{"specification_id":spec_id,"version":1})
        return {"id":spec_id,"version_id":version_id,"workspace_id":workspace_id,"name":content["name"],"status":"draft","version":1,"content":content,"execution_enabled":False}

@app.get("/api/workspaces/{workspace_id}/agent-specifications/{spec_id}/versions")
def list_agent_spec_versions(workspace_id: str, spec_id: str, user=Depends(get_user)):
    with connect() as conn:
        member_workspace(conn,user["id"],workspace_id)
        spec=one(conn,"SELECT id FROM agent_specifications WHERE id=? AND workspace_id=?",(spec_id,workspace_id))
        if not spec: raise HTTPException(404,"Agent specification not found")
        return [spec_version_content(row) for row in many(conn,"SELECT * FROM agent_spec_versions WHERE specification_id=? ORDER BY version DESC",(spec_id,))]

@app.post("/api/workspaces/{workspace_id}/agent-specifications/{spec_id}/versions",status_code=201)
def create_agent_spec_version(workspace_id: str, spec_id: str, body: AgentSpecDraftIn, user=Depends(get_user)):
    content=normalized_spec_content(body)
    with connect() as conn:
        ws=member_workspace(conn,user["id"],workspace_id); owner_required(ws)
        spec=one(conn,"SELECT * FROM agent_specifications WHERE id=? AND workspace_id=?",(spec_id,workspace_id))
        if not spec: raise HTTPException(404,"Agent specification not found")
        latest=one(conn,"SELECT state FROM agent_spec_versions WHERE specification_id=? AND version=?",(spec_id,spec["current_version"]))
        if latest and latest["state"] in {"draft","in_review","approved"}:
            raise HTTPException(409,"Finish or update the current draft before creating another version")
        version=spec["current_version"]+1; stamp=now()
        version_id=insert_agent_spec_version(conn,spec_id,version,content,user["id"])
        conn.execute("UPDATE agent_specifications SET name=?,status='draft',current_version=?,updated_at=? WHERE id=?",(content["name"],version,stamp,spec_id))
        audit(conn,user["id"],ws["organization_id"],workspace_id,"agent_spec.version_created",{"specification_id":spec_id,"version":version})
        return {"id":spec_id,"version_id":version_id,"version":version,"status":"draft","content":content,"execution_enabled":False}

@app.patch("/api/workspaces/{workspace_id}/agent-specifications/{spec_id}/versions/{version}")
def edit_agent_spec_version(workspace_id: str, spec_id: str, version: int, body: AgentSpecDraftIn, user=Depends(get_user)):
    content=normalized_spec_content(body)
    with connect() as conn:
        ws=member_workspace(conn,user["id"],workspace_id); owner_required(ws)
        spec=one(conn,"SELECT * FROM agent_specifications WHERE id=? AND workspace_id=?",(spec_id,workspace_id))
        if not spec: raise HTTPException(404,"Agent specification not found")
        row=one(conn,"SELECT * FROM agent_spec_versions WHERE specification_id=? AND version=?",(spec_id,version))
        if not row: raise HTTPException(404,"Agent specification version not found")
        if version!=spec["current_version"] or row["state"] not in {"draft","changes_requested"}:
            raise HTTPException(409,"Only the current draft or changes-requested version can be edited")
        changed=one(conn,"UPDATE agent_spec_versions SET role_definition=?,mission=?,instructions_json=?,model_selection=?,requested_capabilities_json=?,allowed_data_scopes_json=?,proposed_actions_json=?,human_approval_actions_json=?,state='draft',reviewer_id=NULL,review_notes=NULL,updated_at=? WHERE id=? AND state IN ('draft','changes_requested') AND EXISTS (SELECT 1 FROM agent_specifications s WHERE s.id=agent_spec_versions.specification_id AND s.current_version=?) RETURNING id",(content["role_definition"],content["mission"],json.dumps(content["instructions"]),content["model_selection"],json.dumps(content["requested_capabilities"]),json.dumps(content["allowed_data_scopes"]),json.dumps(content["proposed_actions"]),json.dumps(content["human_approval_actions"]),now(),row["id"],version))
        if not changed: raise HTTPException(409,"Draft changed concurrently; reload the current version")
        conn.execute("UPDATE agent_specifications SET name=?,status='draft',updated_at=? WHERE id=? AND current_version=?",(content["name"],now(),spec_id,version))
        audit(conn,user["id"],ws["organization_id"],workspace_id,"agent_spec.draft_updated",{"specification_id":spec_id,"version":version})
        return {"id":spec_id,"version":version,"status":"draft","content":content,"execution_enabled":False}

@app.post("/api/workspaces/{workspace_id}/agent-specifications/{spec_id}/versions/{version}/submit")
def submit_agent_spec_for_review(workspace_id: str, spec_id: str, version: int, user=Depends(get_user)):
    with connect() as conn:
        ws=member_workspace(conn,user["id"],workspace_id); owner_required(ws)
        row=one(conn,"SELECT v.*,s.current_version FROM agent_spec_versions v JOIN agent_specifications s ON s.id=v.specification_id WHERE s.id=? AND s.workspace_id=? AND v.version=?",(spec_id,workspace_id,version))
        if not row: raise HTTPException(404,"Agent specification version not found")
        if version!=row["current_version"] or row["state"] not in {"draft","changes_requested"}:
            raise HTTPException(409,"Only the current draft can be submitted for review")
        stamp=now(); changed=one(conn,"UPDATE agent_spec_versions SET state='in_review',reviewer_id=NULL,review_notes=NULL,updated_at=? WHERE id=? AND state IN ('draft','changes_requested') AND EXISTS (SELECT 1 FROM agent_specifications s WHERE s.id=agent_spec_versions.specification_id AND s.current_version=?) RETURNING id",(stamp,row["id"],version))
        if not changed: raise HTTPException(409,"Version state changed; reload before submitting")
        conn.execute("UPDATE agent_specifications SET status='in_review',updated_at=? WHERE id=? AND current_version=?",(stamp,spec_id,version))
        audit(conn,user["id"],ws["organization_id"],workspace_id,"agent_spec.submitted",{"specification_id":spec_id,"version":version})
        return {"id":spec_id,"version":version,"status":"in_review"}

@app.post("/api/workspaces/{workspace_id}/agent-specifications/{spec_id}/versions/{version}/review")
def review_agent_spec(workspace_id: str, spec_id: str, version: int, body: AgentSpecReviewIn, user=Depends(get_user)):
    with connect() as conn:
        ws=member_workspace(conn,user["id"],workspace_id)
        row=one(conn,"SELECT v.*,s.current_version FROM agent_spec_versions v JOIN agent_specifications s ON s.id=v.specification_id WHERE s.id=? AND s.workspace_id=? AND v.version=?",(spec_id,workspace_id,version))
        if not row: raise HTTPException(404,"Agent specification version not found")
        if row["state"]!="in_review" or version!=row["current_version"]: raise HTTPException(409,"Only the current in-review version can be reviewed")
        if row["author_id"]==user["id"]: raise HTTPException(403,"A different workspace member must review this version")
        state="approved" if body.decision=="approve" else "changes_requested"
        stamp=now(); changed=one(conn,"UPDATE agent_spec_versions SET state=?,reviewer_id=?,review_notes=?,updated_at=? WHERE id=? AND state='in_review' AND EXISTS (SELECT 1 FROM agent_specifications s WHERE s.id=agent_spec_versions.specification_id AND s.current_version=?) RETURNING id",(state,user["id"],body.notes.strip(),stamp,row["id"],version))
        if not changed: raise HTTPException(409,"Review state changed concurrently; reload the version")
        conn.execute("UPDATE agent_specifications SET status=?,updated_at=? WHERE id=? AND current_version=?",(state,stamp,spec_id,version))
        audit(conn,user["id"],ws["organization_id"],workspace_id,"agent_spec.reviewed",{"specification_id":spec_id,"version":version,"decision":body.decision})
        return {"id":spec_id,"version":version,"status":state,"reviewer_id":user["id"]}

@app.post("/api/workspaces/{workspace_id}/agent-specifications/{spec_id}/versions/{version}/publish")
def publish_agent_spec(workspace_id: str, spec_id: str, version: int, user=Depends(get_user)):
    with connect() as conn:
        ws=member_workspace(conn,user["id"],workspace_id); owner_required(ws)
        spec=one(conn,"SELECT * FROM agent_specifications WHERE id=? AND workspace_id=?",(spec_id,workspace_id))
        row=one(conn,"SELECT * FROM agent_spec_versions WHERE specification_id=? AND version=?",(spec_id,version))
        if not spec or not row: raise HTTPException(404,"Agent specification version not found")
        if version!=spec["current_version"] or row["state"]!="approved": raise HTTPException(409,"Only an approved current version can be published")
        old=None
        if spec["published_version"] is not None:
            old=one(conn,"SELECT id FROM agent_spec_versions WHERE specification_id=? AND version=?",(spec_id,spec["published_version"]))
            if old: conn.execute("UPDATE agent_spec_versions SET state='superseded',updated_at=? WHERE id=?",(now(),old["id"]))
        paused=0
        if old:
            paused=conn.execute("UPDATE agents SET status='paused' WHERE custom_spec_version_id=? AND status='active'",(old["id"],)).rowcount
        stamp=now(); changed=one(conn,"UPDATE agent_spec_versions SET state='published',published_at=?,updated_at=? WHERE id=? AND state='approved' AND EXISTS (SELECT 1 FROM agent_specifications s WHERE s.id=agent_spec_versions.specification_id AND s.current_version=?) RETURNING id",(stamp,stamp,row["id"],version))
        if not changed: raise HTTPException(409,"Version state changed; reload before publishing")
        conn.execute("UPDATE agent_specifications SET status='published',published_version=?,updated_at=? WHERE id=? AND current_version=?",(version,stamp,spec_id,version))
        audit(conn,user["id"],ws["organization_id"],workspace_id,"agent_spec.published",{"specification_id":spec_id,"version":version,"prior_version_paused_instances":paused})
        return {"id":spec_id,"version":version,"status":"published","execution_enabled":False,"paused_instances":paused}

@app.post("/api/workspaces/{workspace_id}/agent-specifications/{spec_id}/versions/{version}/deprecate")
def deprecate_agent_spec(workspace_id: str, spec_id: str, version: int, user=Depends(get_user)):
    with connect() as conn:
        ws=member_workspace(conn,user["id"],workspace_id); owner_required(ws)
        spec=one(conn,"SELECT * FROM agent_specifications WHERE id=? AND workspace_id=?",(spec_id,workspace_id))
        row=one(conn,"SELECT * FROM agent_spec_versions WHERE specification_id=? AND version=?",(spec_id,version))
        if not spec or not row: raise HTTPException(404,"Agent specification version not found")
        if spec["published_version"]!=version or row["state"]!="published": raise HTTPException(409,"Only the currently published version can be deprecated")
        stamp=now(); changed=one(conn,"UPDATE agent_spec_versions SET state='deprecated',updated_at=? WHERE id=? AND state='published' AND EXISTS (SELECT 1 FROM agent_specifications s WHERE s.id=agent_spec_versions.specification_id AND s.published_version=?) RETURNING id",(stamp,row["id"],version))
        if not changed: raise HTTPException(409,"Published version changed concurrently; reload before deprecating")
        conn.execute("UPDATE agent_specifications SET status='deprecated',updated_at=? WHERE id=? AND published_version=?",(stamp,spec_id,version))
        paused=conn.execute("UPDATE agents SET status='paused' WHERE custom_spec_version_id=? AND status='active'",(row["id"],)).rowcount
        audit(conn,user["id"],ws["organization_id"],workspace_id,"agent_spec.deprecated",{"specification_id":spec_id,"version":version,"paused_instances":paused})
        return {"id":spec_id,"version":version,"status":"deprecated","paused_instances":paused,"execution_enabled":False}

@app.post("/api/workspaces/{workspace_id}/agent-specifications/{spec_id}/rollback")
def rollback_agent_spec(workspace_id: str, spec_id: str, body: AgentSpecRollbackIn, user=Depends(get_user)):
    with connect() as conn:
        ws=member_workspace(conn,user["id"],workspace_id); owner_required(ws)
        spec=one(conn,"SELECT * FROM agent_specifications WHERE id=? AND workspace_id=?",(spec_id,workspace_id))
        source=one(conn,"SELECT * FROM agent_spec_versions WHERE specification_id=? AND version=?",(spec_id,body.version))
        if not spec or not source: raise HTTPException(404,"Agent specification version not found")
        latest=one(conn,"SELECT state FROM agent_spec_versions WHERE specification_id=? AND version=?",(spec_id,spec["current_version"]))
        if latest and latest["state"] in {"draft","in_review","approved"}: raise HTTPException(409,"Finish or close the current draft before starting a rollback")
        restored=spec_version_content(source)
        content={"name":spec["name"],**{k:restored[k] for k in ("role_definition","mission","instructions","model_selection","requested_capabilities","allowed_data_scopes","proposed_actions","human_approval_actions")}}
        new_version=spec["current_version"]+1; new_id=insert_agent_spec_version(conn,spec_id,new_version,content,user["id"])
        stamp=now(); conn.execute("UPDATE agent_specifications SET status='draft',current_version=?,updated_at=? WHERE id=?",(new_version,stamp,spec_id))
        audit(conn,user["id"],ws["organization_id"],workspace_id,"agent_spec.rollback_drafted",{"specification_id":spec_id,"source_version":body.version,"new_version":new_version})
        return {"id":spec_id,"version_id":new_id,"version":new_version,"status":"draft","restored_from":body.version,"execution_enabled":False}

@app.get("/api/agents/specs")
def agent_specs(user=Depends(get_user)): return AGENT_SPECS
@app.get("/api/agents")
def list_agents(workspace_id:str,user=Depends(get_user)):
    with connect() as conn:
        member_workspace(conn,user["id"],workspace_id)
        return many(conn,"SELECT a.*,s.name AS custom_spec_name FROM agents a LEFT JOIN agent_specifications s ON s.id=a.custom_specification_id WHERE a.workspace_id=? ORDER BY a.created_at DESC",(workspace_id,))
@app.post("/api/agents")
def create_agent(body:AgentIn,user=Depends(get_user)):
    if bool(body.spec_id)==bool(body.spec_version_id): raise HTTPException(422,"Provide exactly one founding spec_id or published spec_version_id")
    static=next((s for s in AGENT_SPECS if s["id"]==body.spec_id),None) if body.spec_id else None
    if body.spec_id and not static: raise HTTPException(404,"Agent specification not found")
    with connect() as conn:
        ws=member_workspace(conn,user["id"],body.workspace_id); owner_required(ws)
        custom=None
        if body.spec_version_id:
            custom=one(conn,"SELECT s.id AS custom_specification_id,s.name,s.published_version,v.id AS custom_spec_version_id,v.version,v.state FROM agent_spec_versions v JOIN agent_specifications s ON s.id=v.specification_id WHERE v.id=? AND s.workspace_id=?",(body.spec_version_id,body.workspace_id))
            if not custom or custom["state"]!="published" or custom["published_version"]!=custom["version"]:
                raise HTTPException(409,"Only the currently published workspace specification can be assigned")
        agent_id=uid(); spec_id=static["id"] if static else "custom"; spec_version=static["version"] if static else str(custom["version"])
        name=(body.name or (static["name"] if static else custom["name"])).strip()
        conn.execute("INSERT INTO agents(id,workspace_id,spec_id,name,status,spec_version,created_at,custom_specification_id,custom_spec_version_id) VALUES(?,?,?,?,?,?,?,?,?)",(agent_id,body.workspace_id,spec_id,name,"active",spec_version,now(),custom["custom_specification_id"] if custom else None,custom["custom_spec_version_id"] if custom else None))
        audit(conn,user["id"],ws["organization_id"],body.workspace_id,"agent.created",{"agent_id":agent_id,"spec_id":spec_id,"spec_version":spec_version,"custom_specification_id":custom["custom_specification_id"] if custom else None})
        return {"id":agent_id,"workspace_id":body.workspace_id,"spec_id":spec_id,"spec_version_id":custom["custom_spec_version_id"] if custom else None,"name":name,"status":"active","spec_version":spec_version,"execution_enabled":False}
@app.patch("/api/agents/{agent_id}")
def update_agent(agent_id:str,body:AgentUpdate,user=Depends(get_user)):
    with connect() as conn:
        row=one(conn,"SELECT a.*,w.organization_id FROM agents a JOIN workspaces w ON w.id=a.workspace_id JOIN memberships m ON m.organization_id=w.organization_id WHERE a.id=? AND m.user_id=?",(agent_id,user["id"]))
        if not row: raise HTTPException(404,"Agent not found")
        ws=member_workspace(conn,user["id"],row["workspace_id"]); owner_required(ws)
        if row["status"]=="retired" and body.status!="retired": raise HTTPException(409,"Retired agent records cannot be reactivated")
        if body.status=="active" and row["custom_spec_version_id"]:
            linked=one(conn,"SELECT state FROM agent_spec_versions WHERE id=?",(row["custom_spec_version_id"],))
            if not linked or linked["state"]!="published": raise HTTPException(409,"Agent cannot resume because its specification version is not currently published")
        if row["status"]==body.status: return {**row,"status":body.status,"unchanged":True,"execution_enabled":False}
        conn.execute("UPDATE agents SET status=? WHERE id=?",(body.status,agent_id))
        audit(conn,user["id"],row["organization_id"],row["workspace_id"],"agent.status_changed",{"agent_id":agent_id,"from":row["status"],"to":body.status})
        return {**row,"status":body.status,"execution_enabled":False}

@app.get("/api/approvals")
def list_approvals(workspace_id:str,user=Depends(get_user)):
    with connect() as conn:
        member_workspace(conn,user["id"],workspace_id)
        return many(conn,"SELECT a.id,a.workspace_id,a.action,a.summary,CASE WHEN a.status='pending' AND w.state='cancelled' THEN 'cancelled' WHEN a.status='pending' AND a.expires_at IS NOT NULL AND a.expires_at<=? THEN 'expired' ELSE a.status END AS status,a.requested_by,a.reviewed_by,a.created_at,a.reviewed_at,a.workflow_run_id,a.payload_sha256,a.expires_at FROM approvals a LEFT JOIN workflow_runs w ON w.id=a.workflow_run_id WHERE a.workspace_id=? ORDER BY a.created_at DESC",(now(),workspace_id))
@app.post("/api/approvals")
def create_approval(body:ApprovalIn,user=Depends(get_user)):
    with connect() as conn:
        ws=member_workspace(conn,user["id"],body.workspace_id); owner_required(ws)
        aid=uid(); stamp=now(); conn.execute("INSERT INTO approvals(id,workspace_id,action,summary,status,requested_by,reviewed_by,created_at,reviewed_at) VALUES(?,?,?,?,?,?,?,?,?)",(aid,body.workspace_id,body.action.strip(),body.summary.strip(),"pending",user["id"],None,stamp,None))
        audit(conn,user["id"],ws["organization_id"],body.workspace_id,"approval.requested",{"approval_id":aid,"action":body.action})
        return {"id":aid,"workspace_id":body.workspace_id,"action":body.action,"summary":body.summary,"status":"pending","created_at":stamp}
@app.patch("/api/approvals/{approval_id}")
def review_approval(approval_id:str,body:ApprovalUpdate,user=Depends(get_user)):
    if body.status not in {"approved","rejected"}: raise HTTPException(422,"Review must be approved or rejected")
    with connect() as conn:
        row=one(conn,"SELECT a.*,w.organization_id FROM approvals a JOIN workspaces w ON w.id=a.workspace_id JOIN memberships m ON m.organization_id=w.organization_id WHERE a.id=? AND m.user_id=?",(approval_id,user["id"]))
        if not row: raise HTTPException(404,"Approval not found")
        ws=member_workspace(conn,user["id"],row["workspace_id"]); owner_required(ws)
        if row["status"]!="pending": raise HTTPException(409,"Approval has already been reviewed")
        if row["requested_by"]==user["id"]: raise HTTPException(403,"The requester cannot approve their own proposal")
        stamp=now()
        if row["expires_at"] and row["expires_at"]<=stamp: raise HTTPException(409,"Approval has expired; create a new proposal")
        if row["workflow_run_id"]:
            run=one(conn,"SELECT state,payload_sha256 FROM workflow_runs WHERE id=? AND workspace_id=?",(row["workflow_run_id"],row["workspace_id"]))
            if not run or run["payload_sha256"]!=row["payload_sha256"] or run["state"]!="planned": raise HTTPException(409,"The approved payload changed or its plan is no longer pending")
        gate_request=None
        gate_business=None
        if row["action"]=="venture.stage_gate":
            gate_request=one(conn,"SELECT * FROM venture_stage_gate_requests WHERE approval_id=? AND workspace_id=?",(approval_id,row["workspace_id"]))
            if not gate_request or gate_request["status"]!="pending": raise HTTPException(409,"Venture stage-gate request is missing or no longer pending")
            gate_business=one(conn,"SELECT b.id,b.stage FROM businesses b JOIN venture_assessments a ON a.business_id=b.id WHERE a.id=? AND a.workspace_id=?",(gate_request["assessment_id"],row["workspace_id"]))
            if not gate_business: raise HTTPException(409,"Venture business no longer exists")
            if gate_business["stage"]!=gate_request["current_business_stage"]: raise HTTPException(409,"Venture stage changed after the gate was requested; submit a fresh review")
        sop_to_publish=None
        if row["action"]=="sop.publish":
            sop_to_publish=one(conn,"SELECT d.id,d.workspace_id,d.current_version,d.status,v.title,v.content,v.status AS version_status FROM sop_documents d JOIN sop_versions v ON v.sop_id=d.id AND v.version=d.current_version WHERE d.id=? AND d.workspace_id=?",(row["sop_id"],row["workspace_id"]))
            if not sop_to_publish or row["sop_version"]!=sop_to_publish["current_version"] or sop_to_publish["status"]=="archived" or sop_to_publish["version_status"]!="draft": raise HTTPException(409,"The submitted procedure version changed or is no longer publishable")
            digest=hashlib.sha256(json.dumps({"sop_id":row["sop_id"],"version":row["sop_version"],"title":sop_to_publish["title"],"content":sop_to_publish["content"]},sort_keys=True,separators=(",",":")).encode()).hexdigest()
            if not row["payload_sha256"] or digest!=row["payload_sha256"]: raise HTTPException(409,"The submitted procedure content changed; create a new review request")
        changed=one(conn,"UPDATE approvals SET status=?,reviewed_by=?,reviewed_at=? WHERE id=? AND status='pending' AND (expires_at IS NULL OR expires_at>?) RETURNING id",(body.status,user["id"],stamp,approval_id,stamp))
        if not changed: raise HTTPException(409,"Approval expired or was reviewed concurrently")
        if sop_to_publish and body.status=="approved":
            conn.execute("UPDATE sop_versions SET status='published' WHERE sop_id=? AND version=? AND status='draft'",(row["sop_id"],row["sop_version"]))
            conn.execute("UPDATE sop_documents SET status='published',updated_at=? WHERE id=?",(stamp,row["sop_id"]))
            audit(conn,user["id"],row["organization_id"],row["workspace_id"],"sop.published",{"sop_id":row["sop_id"],"version":row["sop_version"],"approval_id":approval_id})
        elif sop_to_publish and body.status=="rejected":
            audit(conn,user["id"],row["organization_id"],row["workspace_id"],"sop.publication_rejected",{"sop_id":row["sop_id"],"version":row["sop_version"],"approval_id":approval_id})
        audit(conn,user["id"],row["organization_id"],row["workspace_id"],"approval.reviewed",{"approval_id":approval_id,"status":body.status,"workflow_run_id":row["workflow_run_id"],"payload_sha256":row["payload_sha256"]})
        if gate_request:
            if body.status=="approved":
                advanced=one(conn,"UPDATE businesses SET stage=?,updated_at=? WHERE id=? AND stage=? RETURNING id",(gate_request["proposed_business_stage"],stamp,gate_business["id"],gate_request["current_business_stage"]))
                if not advanced: raise HTTPException(409,"Venture stage changed while the gate was being reviewed")
            conn.execute("UPDATE venture_stage_gate_requests SET status=?,reviewed_by=?,reviewed_at=? WHERE id=? AND status='pending'",(body.status,user["id"],stamp,gate_request["id"]))
            audit(conn,user["id"],row["organization_id"],row["workspace_id"],"venture.stage_gate_reviewed",{"assessment_id":gate_request["assessment_id"],"request_id":gate_request["id"],"approval_id":approval_id,"decision":body.status,"business_stage":gate_request["proposed_business_stage"] if body.status=="approved" else gate_request["current_business_stage"],"evidence_ids":json.loads(gate_request["evidence_ids_json"] or "[]")})
        return {"id":approval_id,"status":body.status,"payload_sha256":row["payload_sha256"],"expires_at":row["expires_at"],"published_sop_id":row["sop_id"] if sop_to_publish and body.status=="approved" else None,"venture_stage":gate_request["proposed_business_stage"] if gate_request and body.status=="approved" else None,"note":"Review decision recorded. SOP publication occurs only after an independent approval; no external action was performed."}

@app.get("/api/audit")
def audit_events(workspace_id:str,user=Depends(get_user)):
    with connect() as conn:
        ws=member_workspace(conn,user["id"],workspace_id)
        if ws["role"] not in ("owner","admin"): raise HTTPException(403,"Owner/admin role required")
        return many(conn,"SELECT id,event_type,details,created_at,actor_id FROM audit_events WHERE workspace_id=? ORDER BY created_at DESC LIMIT 100",(workspace_id,))

# FIN-1 / FIN-2 authenticated financial foundation APIs.
@app.post("/api/finance/accounts")
def finance_create_account(body: dict, user=Depends(get_user)):
    workspace_id=str(body.get("workspace_id",""))
    with connect() as conn:
        ws=member_workspace(conn,user["id"],workspace_id); owner_required(ws)
        code=str(body.get("code","")).strip()
        currency=str(body.get("currency","USD")).upper()
        if one(conn,"SELECT id FROM finance_accounts WHERE workspace_id=? AND code=? AND currency=?",(workspace_id,code,currency)):
            raise HTTPException(409,"An account with this code and currency already exists in this workspace")
        try:
            account_id=create_finance_account(conn,workspace_id=workspace_id,actor_id=user["id"],code=str(body.get("code","")),
                name=str(body.get("name","")),account_type=str(body.get("account_type","")),currency=str(body.get("currency","USD")))
        except LedgerError as exc: raise HTTPException(422,str(exc)) from exc
        return {"id":account_id,"workspace_id":workspace_id,"status":"active"}

@app.post("/api/finance/journal-entries")
def finance_post_journal_entry(body: dict, user=Depends(get_user)):
    workspace_id=str(body.get("workspace_id",""))
    with connect() as conn:
        ws=member_workspace(conn,user["id"],workspace_id); owner_required(ws)
        try:
            entry_id=post_journal_entry(conn,workspace_id=workspace_id,actor_id=user["id"],source_type=str(body.get("source_type","manual")),
                source_id=str(body.get("source_id","")),idempotency_key=str(body.get("idempotency_key","")),
                description=str(body.get("description","")),currency=str(body.get("currency","USD")),lines=body.get("lines",[]),
                effective_at=body.get("effective_at"))
        except LedgerError as exc: raise HTTPException(422,str(exc)) from exc
        audit(conn,user["id"],ws["organization_id"],workspace_id,"finance.journal_api_posted",{"entry_id":entry_id})
        return {"id":entry_id,"status":"posted","workspace_id":workspace_id}

@app.post("/api/finance/journal-entries/{entry_id}/reverse")
def finance_reverse_journal_entry(entry_id: str, body: dict, user=Depends(get_user)):
    workspace_id=str(body.get("workspace_id",""))
    with connect() as conn:
        ws=member_workspace(conn,user["id"],workspace_id); owner_required(ws)
        try:
            reversal_id=reverse_journal_entry(conn,workspace_id=workspace_id,actor_id=user["id"],entry_id=entry_id,
                idempotency_key=str(body.get("idempotency_key","")),reason=str(body.get("reason","")))
        except LedgerError as exc: raise HTTPException(422,str(exc)) from exc
        audit(conn,user["id"],ws["organization_id"],workspace_id,"finance.journal_api_reversed",{"entry_id":entry_id,"reversal_entry_id":reversal_id})
        return {"id":reversal_id,"reverses":entry_id,"status":"posted"}

@app.get("/api/finance/journal-entries")
def finance_list_journal_entries(workspace_id: str, user=Depends(get_user)):
    with connect() as conn:
        ws=member_workspace(conn,user["id"],workspace_id); owner_required(ws)
        return many(conn,"SELECT id,source_type,source_id,description,currency,status,effective_at,posted_at,posted_by,reversal_of FROM finance_journal_entries WHERE workspace_id=? ORDER BY effective_at DESC LIMIT 200",(workspace_id,))

@app.get("/api/finance/accounts")
def finance_list_accounts(workspace_id: str, user=Depends(get_user)):
    """Return workspace-scoped chart of accounts with posted-ledger balances."""
    with connect() as conn:
        ws=member_workspace(conn,user["id"],workspace_id); owner_required(ws)
        return many(conn,"""SELECT a.id,a.code,a.name,a.account_type,a.currency,a.is_system,a.status,a.created_at,
            COALESCE(SUM(CASE WHEN e.id IS NOT NULL THEN l.debit_minor ELSE 0 END),0) AS total_debits_minor,
            COALESCE(SUM(CASE WHEN e.id IS NOT NULL THEN l.credit_minor ELSE 0 END),0) AS total_credits_minor,
            CASE WHEN a.account_type IN ('asset','expense')
                THEN COALESCE(SUM(CASE WHEN e.id IS NOT NULL THEN l.debit_minor-l.credit_minor ELSE 0 END),0)
                ELSE COALESCE(SUM(CASE WHEN e.id IS NOT NULL THEN l.credit_minor-l.debit_minor ELSE 0 END),0)
            END AS balance_minor
            FROM finance_accounts a
            LEFT JOIN finance_journal_lines l ON l.account_id=a.id AND l.workspace_id=a.workspace_id
            LEFT JOIN finance_journal_entries e ON e.id=l.entry_id AND e.workspace_id=a.workspace_id 
            WHERE a.workspace_id=? GROUP BY a.id,a.code,a.name,a.account_type,a.currency,a.is_system,a.status,a.created_at
            ORDER BY a.code,a.currency""",(workspace_id,))

@app.get("/api/finance/ledger")
def finance_list_ledger_lines(workspace_id: str, user=Depends(get_user)):
    """Return posted and reversed journal history with workspace-scoped account labels."""
    with connect() as conn:
        ws=member_workspace(conn,user["id"],workspace_id); owner_required(ws)
        return many(conn,"""SELECT e.id AS entry_id,e.source_type,e.source_id,e.description,e.currency,e.status,
            e.effective_at,e.posted_at,e.posted_by,e.reversal_of,
            l.id AS line_id,l.account_id,a.code AS account_code,a.name AS account_name,a.account_type,
            l.debit_minor,l.credit_minor,l.memo
            FROM finance_journal_lines l
            JOIN finance_journal_entries e ON e.id=l.entry_id AND e.workspace_id=l.workspace_id
            JOIN finance_accounts a ON a.id=l.account_id AND a.workspace_id=l.workspace_id
            WHERE l.workspace_id=? ORDER BY e.effective_at DESC,e.posted_at DESC,e.id,l.id LIMIT 500""",(workspace_id,))

@app.get("/api/finance/journal-entries/{entry_id}")
def finance_get_journal_entry(entry_id: str, workspace_id: str, user=Depends(get_user)):
    with connect() as conn:
        ws=member_workspace(conn,user["id"],workspace_id); owner_required(ws)
        entry=one(conn,"""SELECT id,workspace_id,source_type,source_id,description,currency,status,effective_at,
            posted_at,posted_by,reversal_of FROM finance_journal_entries WHERE id=? AND workspace_id=?""",(entry_id,workspace_id))
        if not entry: raise HTTPException(404,"Journal entry not found")
        lines=many(conn,"""SELECT l.id,l.account_id,a.code AS account_code,a.name AS account_name,a.account_type,
            l.currency,l.debit_minor,l.credit_minor,l.memo FROM finance_journal_lines l
            JOIN finance_accounts a ON a.id=l.account_id AND a.workspace_id=l.workspace_id
            WHERE l.entry_id=? AND l.workspace_id=? ORDER BY l.id""",(entry_id,workspace_id))
        return {**entry,"lines":lines}

@app.get("/api/finance/trial-balance")
def finance_trial_balance(workspace_id: str, user=Depends(get_user)):
    """Compute trial balance from immutable entries including reversals; not bank reconciliation."""
    with connect() as conn:
        ws=member_workspace(conn,user["id"],workspace_id); owner_required(ws)
        rows=many(conn,"""SELECT a.id,a.code,a.name,a.account_type,a.currency,a.status,
            COALESCE(SUM(CASE WHEN e.id IS NOT NULL THEN l.debit_minor ELSE 0 END),0) AS debit_minor,
            COALESCE(SUM(CASE WHEN e.id IS NOT NULL THEN l.credit_minor ELSE 0 END),0) AS credit_minor
            FROM finance_accounts a
            LEFT JOIN finance_journal_lines l ON l.account_id=a.id AND l.workspace_id=a.workspace_id
            LEFT JOIN finance_journal_entries e ON e.id=l.entry_id AND e.workspace_id=a.workspace_id 
            WHERE a.workspace_id=? GROUP BY a.id,a.code,a.name,a.account_type,a.currency,a.status
            ORDER BY a.code,a.currency""",(workspace_id,))
        totals={}
        for row in rows:
            currency=row["currency"]
            item=totals.setdefault(currency,{"currency":currency,"total_debits_minor":0,"total_credits_minor":0})
            item["total_debits_minor"]+=int(row["debit_minor"] or 0)
            item["total_credits_minor"]+=int(row["credit_minor"] or 0)
        currency_totals=[{**item,"balanced":item["total_debits_minor"]==item["total_credits_minor"]}
            for _,item in sorted(totals.items())]
        return {"workspace_id":workspace_id,"rows":rows,"currency_totals":currency_totals,
            "balanced":all(item["balanced"] for item in currency_totals),
            "note":"Each currency is balanced independently. All immutable journal entries, including reversals, are included; this does not verify bank or processor settlement."}

@app.get("/api/finance/audit/verify")
def finance_verify_audit(workspace_id: str, user=Depends(get_user)):
    with connect() as conn:
        ws=member_workspace(conn,user["id"],workspace_id); owner_required(ws)
        return verify_audit_chain(conn,workspace_id)

@app.post("/api/ai/budgets")
def ai_create_workspace_budget(body: dict, user=Depends(get_user)):
    workspace_id=str(body.get("workspace_id",""))
    try:
        limit=int(body.get("limit_micro_usd"))
        period_type=str(body.get("period_type","monthly"))
        period_start=str(body.get("period_start",""))
    except (TypeError,ValueError): raise HTTPException(422,"A positive integer micro-USD limit and valid period are required")
    if limit<0 or period_type not in {"daily","monthly"} or len(period_start)!=10: raise HTTPException(422,"Invalid AI budget configuration")
    with connect() as conn:
        ws=member_workspace(conn,user["id"],workspace_id); owner_required(ws)
        budget_id=uid()
        conn.execute("INSERT INTO ai_cost_budgets(id,scope_type,scope_id,period_type,period_start,limit_micro_usd,updated_at) VALUES(?,'workspace',?,?,?,?,?) ON CONFLICT(scope_type,scope_id,period_type,period_start) DO UPDATE SET limit_micro_usd=excluded.limit_micro_usd,updated_at=excluded.updated_at,status='active'",
            (budget_id,workspace_id,period_type,period_start,limit,now()))
        row=one(conn,"SELECT * FROM ai_cost_budgets WHERE scope_type='workspace' AND scope_id=? AND period_type=? AND period_start=?",(workspace_id,period_type,period_start))
        audit(conn,user["id"],ws["organization_id"],workspace_id,"ai.cost_budget.updated",{"budget_id":row["id"],"limit_micro_usd":limit,"period_type":period_type,"period_start":period_start})
        return row

@app.get("/api/ai/budgets")
def ai_list_workspace_budgets(workspace_id: str, user=Depends(get_user)):
    with connect() as conn:
        ws=member_workspace(conn,user["id"],workspace_id); owner_required(ws)
        return many(conn,"SELECT id,scope_type,period_type,period_start,currency,limit_micro_usd,reserved_micro_usd,spent_micro_usd,status FROM ai_cost_budgets WHERE scope_type='workspace' AND scope_id=? ORDER BY period_start DESC",(workspace_id,))

@app.get("/api/ai/usage")
def ai_workspace_usage(workspace_id: str, user=Depends(get_user)):
    with connect() as conn:
        ws=member_workspace(conn,user["id"],workspace_id)
        if ws["role"] in ("owner","admin"):
            return many(conn,"SELECT r.id,r.user_id,r.venture_id,r.agent_id,r.workflow_id,r.task_class,r.status,r.input_tokens,r.actual_input_tokens,r.actual_output_tokens,r.estimated_micro_usd,r.actual_micro_usd,r.created_at,r.settled_at,m.provider,m.model_name FROM ai_model_requests r JOIN model_catalog m ON m.id=r.model_id WHERE r.workspace_id=? ORDER BY r.created_at DESC LIMIT 200",(workspace_id,))
        return many(conn,"SELECT r.id,r.user_id,r.venture_id,r.agent_id,r.workflow_id,r.task_class,r.status,r.input_tokens,r.actual_input_tokens,r.actual_output_tokens,r.estimated_micro_usd,r.actual_micro_usd,r.created_at,r.settled_at,m.provider,m.model_name FROM ai_model_requests r JOIN model_catalog m ON m.id=r.model_id WHERE r.workspace_id=? AND r.user_id=? ORDER BY r.created_at DESC LIMIT 200",(workspace_id,user["id"]))


def require_finance_operator(x_mifounders_finance_admin: Optional[str] = Header(default=None)):
    expected=os.getenv("MIFOUNDERS_FINANCE_ADMIN_KEY","")
    if len(expected)<32 or not x_mifounders_finance_admin or not hmac.compare_digest(expected,x_mifounders_finance_admin):
        raise HTTPException(403,"Finance operator access is not configured or authorized")
    return os.getenv("MIFOUNDERS_FINANCE_ADMIN_USER_ID","").strip() or None

def finance_operator_audit(conn, operator_id: Optional[str], event_type: str, details: dict):
    """Require a real, attributable finance operator and append an organization audit event."""
    if not operator_id:
        raise HTTPException(503,"A named finance operator identity must be configured before this change can be made.")
    actor=one(conn,"SELECT id FROM users WHERE id=?",(operator_id,))
    membership=one(conn,"SELECT organization_id FROM memberships WHERE user_id=? AND role IN ('owner','admin') ORDER BY CASE role WHEN 'owner' THEN 0 ELSE 1 END,organization_id LIMIT 1",(operator_id,))
    if not actor or not membership:
        raise HTTPException(503,"The configured finance operator must be an existing organization owner or admin.")
    audit(conn,operator_id,membership["organization_id"],None,event_type,details)


@app.post("/api/admin/ai/models")
def admin_register_ai_model(body: dict, _operator=Depends(require_finance_operator)):
    provider=str(body.get("provider","")).strip(); model_name=str(body.get("model_name","")).strip()
    tier=str(body.get("model_tier","economy")).strip()
    try: max_input_tokens=int(body.get("max_input_tokens",1000000))
    except (TypeError,ValueError): raise HTTPException(422,"max_input_tokens must be a positive integer")
    if not provider or not model_name or tier not in {"economy","standard","advanced","self_hosted"} or not 1<=max_input_tokens<=2000000:
        raise HTTPException(422,"Invalid model catalog entry or input-token limit")
    model_id=uid()
    with connect() as conn:
        conn.execute("INSERT INTO model_catalog(id,provider,model_name,model_tier,status,data_policy,max_input_tokens,created_at) VALUES(?,?,?,?, 'disabled',?,?,?)",
            (model_id,provider,model_name,tier,str(body.get("data_policy","standard"))[:80],max_input_tokens,now()))
        finance_operator_audit(conn,_operator,"finance.ai_model_registered",{"model_id":model_id,"provider":provider,"model_name":model_name})
    return {"id":model_id,"provider":provider,"model_name":model_name,"max_input_tokens":max_input_tokens,"status":"disabled","note":"Model is disabled until a current price version is configured and separately enabled."}

@app.post("/api/admin/ai/models/{model_id}/prices")
def admin_add_ai_model_price(model_id: str, body: dict, _operator=Depends(require_finance_operator)):
    try:
        input_rate=int(body.get("input_micro_usd_per_million")); output_rate=int(body.get("output_micro_usd_per_million"))
        cached_rate=int(body.get("cached_input_micro_usd_per_million",input_rate))
    except (TypeError,ValueError): raise HTTPException(422,"Model prices must be non-negative integer micro-USD per million tokens")
    if min(input_rate,output_rate,cached_rate)<0: raise HTTPException(422,"Model prices cannot be negative")
    stamp=now(); price_id=uid()
    with connect() as conn:
        model=one(conn,"SELECT id FROM model_catalog WHERE id=?",(model_id,))
        if not model: raise HTTPException(404,"Model not found")
        conn.execute("UPDATE model_price_versions SET effective_to=? WHERE model_id=? AND effective_to IS NULL",(stamp,model_id))
        conn.execute("INSERT INTO model_price_versions(id,model_id,input_micro_usd_per_million,output_micro_usd_per_million,cached_input_micro_usd_per_million,effective_from,source_url,created_at) VALUES(?,?,?,?,?,?,?,?)",
            (price_id,model_id,input_rate,output_rate,cached_rate,stamp,str(body.get("source_url",""))[:500],stamp))
        finance_operator_audit(conn,_operator,"finance.ai_model_price_created",{"model_id":model_id,"price_version_id":price_id,"source_url_present":bool(str(body.get("source_url","")).strip())})
    return {"id":price_id,"model_id":model_id,"effective_from":stamp,"cached_input_micro_usd_per_million":cached_rate,"status":"configured_disabled"}

@app.post("/api/admin/ai/models/{model_id}/privacy-approvals")
def admin_approve_ai_model_privacy(model_id: str, body: dict, _operator=Depends(require_finance_operator)):
    terms_url=str(body.get("terms_url","")).strip()
    terms_version=str(body.get("terms_version","")).strip()
    retention_policy=str(body.get("retention_policy","")).strip()
    residency_region=str(body.get("residency_region","")).strip()
    training_use=str(body.get("training_use","")).strip()
    attribution_method=str(body.get("attribution_method","")).strip()
    attribution_evidence_ref=str(body.get("attribution_evidence_ref","")).strip()
    subprocessors_reviewed=body.get("subprocessors_reviewed") is True
    if (not terms_url.startswith("https://") or len(terms_url)>1000 or not terms_version or len(terms_version)>120
        or not retention_policy or len(retention_policy)>1000 or not residency_region or len(residency_region)>120
        or training_use not in {"no_training","training_opt_in"} or not subprocessors_reviewed
        or attribution_method!="provider_usage" or not attribution_evidence_ref or len(attribution_evidence_ref)>500):
        raise HTTPException(422,"Complete provider terms, retention, residency, training, subprocessor, and provider-usage attribution evidence is required")
    approval_id=uid(); stamp=now()
    with connect() as conn:
        model=one(conn,"SELECT id,provider,model_name FROM model_catalog WHERE id=?",(model_id,))
        if not model: raise HTTPException(404,"Model not found")
        superseded=conn.execute("UPDATE ai_model_privacy_approvals SET status='revoked',revoked_by=?,revoked_at=? WHERE model_id=? AND status='approved'",(_operator,stamp,model_id)).rowcount
        if superseded:
            finance_operator_audit(conn,_operator,"finance.ai_model_privacy_superseded",{"model_id":model_id,"superseded_approval_count":superseded})
        conn.execute("INSERT INTO ai_model_privacy_approvals(id,model_id,status,terms_url,terms_version,retention_policy,residency_region,training_use,subprocessors_reviewed,attribution_method,attribution_evidence_ref,approved_by,approved_at,created_at) VALUES(?,?,'approved',?,?,?,?,?,1,?,?,?, ?,?)",
            (approval_id,model_id,terms_url,terms_version,retention_policy,residency_region,training_use,attribution_method,attribution_evidence_ref,_operator,stamp,stamp))
        finance_operator_audit(conn,_operator,"finance.ai_model_privacy_approved",{"model_id":model_id,"approval_id":approval_id,"terms_version":terms_version,"residency_region":residency_region,"training_use":training_use,"attribution_method":attribution_method})
    return {"id":approval_id,"model_id":model_id,"status":"approved","approved_at":stamp,"attribution_method":attribution_method}

@app.post("/api/admin/ai/models/{model_id}/privacy-approvals/{approval_id}/revoke")
def admin_revoke_ai_model_privacy(model_id: str, approval_id: str, _operator=Depends(require_finance_operator)):
    stamp=now()
    with connect() as conn:
        approval=one(conn,"SELECT id FROM ai_model_privacy_approvals WHERE id=? AND model_id=? AND status='approved'",(approval_id,model_id))
        if not approval: raise HTTPException(404,"Active privacy approval not found")
        conn.execute("UPDATE ai_model_privacy_approvals SET status='revoked',revoked_by=?,revoked_at=? WHERE id=? AND status='approved'",(_operator,stamp,approval_id))
        conn.execute("UPDATE model_catalog SET status='disabled' WHERE id=? AND status='enabled'",(model_id,))
        finance_operator_audit(conn,_operator,"finance.ai_model_privacy_revoked",{"model_id":model_id,"approval_id":approval_id})
    return {"id":approval_id,"model_id":model_id,"status":"revoked","revoked_at":stamp}

@app.post("/api/admin/ai/models/{model_id}/enable")
def admin_enable_ai_model(model_id: str, _operator=Depends(require_finance_operator)):
    with connect() as conn:
        current=one(conn,"SELECT id FROM model_price_versions WHERE model_id=? AND effective_from<=? AND (effective_to IS NULL OR effective_to>?) ORDER BY effective_from DESC LIMIT 1",(model_id,now(),now()))
        if not current: raise HTTPException(409,"A current approved price version is required")
        privacy=one(conn,"SELECT id,terms_version,residency_region,training_use,attribution_method FROM ai_model_privacy_approvals WHERE model_id=? AND status='approved' ORDER BY approved_at DESC LIMIT 1",(model_id,))
        if not privacy: raise HTTPException(409,"A current model-specific privacy and provider-usage attribution approval is required")
        finance_operator_audit(conn,_operator,"finance.ai_model_enabled",{"model_id":model_id,"price_version_id":current["id"],"privacy_approval_id":privacy["id"]})
        changed=conn.execute("UPDATE model_catalog SET status='enabled' WHERE id=? AND status='disabled'",(model_id,))
        if changed.rowcount!=1: raise HTTPException(404,"Disabled model not found")
    return {"id":model_id,"status":"enabled","price_version_id":current["id"],"privacy_approval_id":privacy["id"]}

@app.post("/api/admin/ai/platform-budgets")
def admin_create_platform_ai_budget(body: dict, _operator=Depends(require_finance_operator)):
    try:
        limit=int(body.get("limit_micro_usd")); period_type=str(body.get("period_type","monthly")); period_start=str(body.get("period_start",""))
    except (TypeError,ValueError): raise HTTPException(422,"Invalid platform budget")
    if limit<0 or period_type not in {"daily","monthly"} or len(period_start)!=10: raise HTTPException(422,"Invalid platform budget")
    budget_id=uid()
    with connect() as conn:
        conn.execute("INSERT INTO ai_cost_budgets(id,scope_type,scope_id,period_type,period_start,limit_micro_usd,updated_at) VALUES(?,'platform','global',?,?,?,?) ON CONFLICT(scope_type,scope_id,period_type,period_start) DO UPDATE SET limit_micro_usd=excluded.limit_micro_usd,updated_at=excluded.updated_at,status='active'",
            (budget_id,period_type,period_start,limit,now()))
        row=one(conn,"SELECT * FROM ai_cost_budgets WHERE scope_type='platform' AND scope_id='global' AND period_type=? AND period_start=?",(period_type,period_start))
        finance_operator_audit(conn,_operator,"finance.ai_platform_budget_updated",{"budget_id":row["id"],"limit_micro_usd":limit,"period_type":period_type,"period_start":period_start})
        return row

# Whop billing — server-created checkout and verified, idempotent event processing.
from decimal import Decimal, InvalidOperation
from .whop_billing import WhopBillingError, create_checkout as create_whop_checkout, verify_webhook as verify_whop_webhook, configured as whop_is_configured

def _whop_product_config(product_key: str):
    mapping={
        "founder_monthly":("subscription","WHOP_VARIANT_FOUNDER_MONTHLY",0,0),
        "professional_monthly":("subscription","WHOP_VARIANT_PROFESSIONAL_MONTHLY",0,0),
        "business_monthly":("subscription","WHOP_VARIANT_BUSINESS_MONTHLY",0,0),
        "ai_credits_small":("ai_credits","WHOP_VARIANT_AI_CREDITS_SMALL",0,int(os.getenv("WHOP_CREDITS_SMALL_UNITS","0") or 0)),
        "ai_credits_medium":("ai_credits","WHOP_VARIANT_AI_CREDITS_MEDIUM",0,int(os.getenv("WHOP_CREDITS_MEDIUM_UNITS","0") or 0)),
        "ai_credits_large":("ai_credits","WHOP_VARIANT_AI_CREDITS_LARGE",0,int(os.getenv("WHOP_CREDITS_LARGE_UNITS","0") or 0)),
        "service_checkout":("service","WHOP_VARIANT_SERVICE",0,0),
    }
    item=mapping.get(product_key)
    if not item: raise HTTPException(422,"Unknown billing product.")
    order_type,env_name,amount,credits=item
    variant=os.getenv(env_name,"").strip()
    if not variant.startswith("plan_"): raise HTTPException(503,"This Whop product is not configured yet.")
    if order_type=="ai_credits" and credits<=0: raise HTTPException(503,"AI credit units are not configured for this package.")
    return order_type,variant,amount,credits

def _minor_units(amount, currency, decimals=2):
    if not isinstance(amount,(str,int)) or isinstance(amount,bool): raise ValueError("invalid amount")
    if currency.lower()!="usd" or decimals!=2: raise ValueError("unsupported billing currency precision")
    value=Decimal(str(amount))
    if not value.is_finite() or value<0: raise ValueError("invalid amount")
    minor=value*100
    if minor!=minor.to_integral_value(): raise ValueError("amount has unsupported fractional precision")
    return int(minor)

def _ledger_account(conn, workspace_id, code, name, kind, actor_id):
    row=one(conn,"SELECT id FROM finance_accounts WHERE workspace_id=? AND code=? AND currency='USD'",(workspace_id,code))
    if row: return row["id"]
    return create_finance_account(conn,workspace_id=workspace_id,actor_id=actor_id,code=code,name=name,account_type=kind,currency="USD",is_system=True)

def _post_billing_receipt(conn, order, payment, amount_minor):
    workspace_id=order["workspace_id"]; actor_id=order["user_id"]
    clearing=_ledger_account(conn,workspace_id,"1010","Whop processor clearing","asset",actor_id)
    if order["order_type"]=="subscription":
        offset=_ledger_account(conn,workspace_id,"2200","Deferred subscription revenue","liability",actor_id)
    elif order["order_type"]=="ai_credits":
        offset=_ledger_account(conn,workspace_id,"2210","Deferred AI credit liability","liability",actor_id)
    else:
        offset=_ledger_account(conn,workspace_id,"2220","Deferred service revenue","liability",actor_id)
    post_journal_entry(conn,workspace_id=workspace_id,actor_id=actor_id,source_type="whop_payment",source_id=payment["id"],
        idempotency_key="whop-payment:"+payment["id"],description="Whop payment receipt "+payment["id"],currency="USD",
        lines=[{"account_id":clearing,"debit_minor":amount_minor,"credit_minor":0,"memo":"Gross customer payment"},
               {"account_id":offset,"debit_minor":0,"credit_minor":amount_minor,"memo":"Deferred until earned or consumed"}])

def _grant_subscription_ai_allowance(conn, order, membership_id, period_start, period_end):
    """Grant one idempotent, plan-configured allowance lot that expires with its billing period."""
    if not isinstance(period_start,str) or not period_start or not isinstance(period_end,str) or not period_end:
        return "period_unavailable"
    env_by_product={
        "founder_monthly":"MIFOUNDERS_AI_ALLOWANCE_FOUNDER_MONTHLY_MICRO_USD",
        "professional_monthly":"MIFOUNDERS_AI_ALLOWANCE_PROFESSIONAL_MONTHLY_MICRO_USD",
        "business_monthly":"MIFOUNDERS_AI_ALLOWANCE_BUSINESS_MONTHLY_MICRO_USD",
    }
    env_name=env_by_product.get(order["product_key"])
    if not env_name:
        return "not_configured"
    try:
        units=int(os.getenv(env_name,"0") or "0")
    except ValueError as exc:
        raise ValueError("Invalid subscription AI allowance configuration for "+order["product_key"]) from exc
    if units<=0:
        return "not_configured"
    grant_credit_lot(
        conn,workspace_id=order["workspace_id"],user_id=order["user_id"],units=units,
        source_type="subscription_allowance",source_id=membership_id,
        idempotency_key="subscription-allowance:"+membership_id+":"+period_start,
        expires_at=period_end,source_order_id=order["id"],source_period_start=period_start,
    )
    return "granted"


def _process_whop_event(conn, event):
    event_type=event["type"]; data=event["data"]; metadata=data.get("metadata") if isinstance(data.get("metadata"),dict) else {}
    if event_type=="payment.succeeded":
        payment_id=data.get("id")
        if not isinstance(payment_id,str): return "ignored"
        existing_payment=one(conn,"SELECT id FROM billing_orders WHERE whop_payment_id=?",(payment_id,))
        if existing_payment: return "already_processed"
        order_id=metadata.get("mifounders_order_id")
        order=one(conn,"SELECT * FROM billing_orders WHERE id=?",(order_id,)) if isinstance(order_id,str) else None
        if not order and data.get("membership_id"):
            sub=one(conn,"SELECT * FROM billing_subscriptions WHERE membership_id=?",(data.get("membership_id"),))
            if sub:
                renewal_id=uid()
                conn.execute("INSERT INTO billing_orders(id,workspace_id,user_id,venture_id,order_type,product_key,amount_minor,currency,credit_units,status,idempotency_key,metadata_json,created_at,updated_at) VALUES(?,?,?,?,'subscription',?,0,'USD',0,'pending',?,'{}',?,?)",
                    (renewal_id,sub["workspace_id"],sub["user_id"],sub["venture_id"],sub["product_key"],"whop-renewal:"+payment_id,now(),now()))
                order=one(conn,"SELECT * FROM billing_orders WHERE id=?",(renewal_id,))
        if not order: return "ignored"
        if order["status"]=="paid":
            if order["order_type"]!="subscription": return "already_processed"
            renewal_id=uid()
            conn.execute("INSERT INTO billing_orders(id,workspace_id,user_id,venture_id,order_type,product_key,amount_minor,currency,credit_units,status,whop_membership_id,idempotency_key,metadata_json,created_at,updated_at) VALUES(?,?,?,?,'subscription',?,0,'USD',0,'pending',?,?,?, ?,?)",
                (renewal_id,order["workspace_id"],order["user_id"],order["venture_id"],order["product_key"],data.get("membership_id") or order.get("whop_membership_id"),"whop-renewal:"+payment_id,json.dumps({"renewal_of":order["id"]}),now(),now()))
            order=one(conn,"SELECT * FROM billing_orders WHERE id=?",(renewal_id,))
        try: amount_minor=_minor_units(data.get("amount"),data.get("currency",""),int(data.get("decimals",2)))
        except (ValueError,InvalidOperation,TypeError):
            conn.execute("UPDATE billing_orders SET status='reconciliation_required',updated_at=? WHERE id=?",(now(),order["id"])); return "reconciliation_required"
        _post_billing_receipt(conn,order,data,amount_minor)
        conn.execute("UPDATE billing_orders SET amount_minor=?,currency='USD',status='paid',whop_payment_id=?,whop_membership_id=?,updated_at=? WHERE id=?",
            (amount_minor,data["id"],data.get("membership_id"),now(),order["id"]))
        if order["order_type"]=="ai_credits":
            expiry_days=int(os.getenv("MIFOUNDERS_AI_PURCHASE_CREDIT_EXPIRY_DAYS","0") or "0")
            if expiry_days<0 or expiry_days>3650:
                raise ValueError("MIFOUNDERS_AI_PURCHASE_CREDIT_EXPIRY_DAYS must be between 0 and 3650")
            expires_at=(datetime.now(timezone.utc)+timedelta(days=expiry_days)).isoformat() if expiry_days else None
            grant_credit_lot(conn,workspace_id=order["workspace_id"],user_id=order["user_id"],
                units=int(order["credit_units"]),source_type="purchase",source_id=order["id"],
                idempotency_key="whop-credit-grant:"+data["id"],expires_at=expires_at)
        return "processed"
    if event_type=="membership.cancel_at_period_end_changed":
        membership_id=data.get("id")
        cancel_at_period_end=data.get("cancel_at_period_end")
        if not isinstance(membership_id,str) or not isinstance(cancel_at_period_end,bool):
            return "ignored"
        subscription=one(conn,"SELECT membership_id FROM billing_subscriptions WHERE membership_id=?",(membership_id,))
        if not subscription:
            return "ignored"
        conn.execute(
            """INSERT INTO billing_subscription_cancellation_state(membership_id,cancel_at_period_end,cancels_at,updated_at)
            VALUES(?,?,?,?) ON CONFLICT(membership_id) DO UPDATE SET
            cancel_at_period_end=excluded.cancel_at_period_end,cancels_at=excluded.cancels_at,updated_at=excluded.updated_at""",
            (membership_id,int(cancel_at_period_end),data.get("cancels_at"),now()),
        )
        return "processed"
    if event_type in {"membership.activated","membership.updated","membership.deactivated"}:
        membership_id=data.get("id")
        membership_metadata=data.get("metadata") if isinstance(data.get("metadata"),dict) else {}
        order_id=membership_metadata.get("mifounders_order_id")
        order=one(conn,"SELECT * FROM billing_orders WHERE whop_membership_id=? AND status='paid' ORDER BY updated_at DESC LIMIT 1",(membership_id,)) if membership_id else None
        if not order and isinstance(order_id,str):
            order=one(conn,"SELECT * FROM billing_orders WHERE id=?",(order_id,))
        if not order or order["order_type"]!="subscription" or not membership_id: return "ignored"
        raw_status=str(data.get("status","active")).lower()
        status="active" if event_type=="membership.activated" else ("cancelled" if event_type=="membership.deactivated" else (raw_status if raw_status in {"active","trialing","past_due","cancelled","expired"} else "unknown"))
        conn.execute("INSERT INTO billing_subscriptions(id,workspace_id,user_id,venture_id,membership_id,product_key,status,current_period_start,current_period_end,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?) ON CONFLICT(membership_id) DO UPDATE SET status=excluded.status,current_period_start=excluded.current_period_start,current_period_end=excluded.current_period_end,updated_at=excluded.updated_at",
            (uid(),order["workspace_id"],order["user_id"],order["venture_id"],membership_id,order["product_key"],status,data.get("renewal_period_start"),data.get("renewal_period_end"),now()))
        entitlement_status="active" if status in {"active","trialing"} else "inactive"
        existing=one(conn,"SELECT id FROM billing_entitlements WHERE workspace_id=? AND user_id=? AND product_key=? AND source_membership_id=?",
            (order["workspace_id"],order["user_id"],order["product_key"],membership_id))
        if existing:
            conn.execute("UPDATE billing_entitlements SET status=?,ends_at=?,updated_at=? WHERE id=?",(entitlement_status,data.get("cancel_at"),now(),existing["id"]))
        else:
            conn.execute("INSERT INTO billing_entitlements(id,workspace_id,user_id,product_key,status,source_membership_id,starts_at,ends_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?)",
                (uid(),order["workspace_id"],order["user_id"],order["product_key"],entitlement_status,membership_id,data.get("created_at") or now(),data.get("cancel_at"),now()))
        if status in {"active","trialing"}:
            period_start=data.get("current_period_start") or data.get("renewal_period_start")
            period_end=data.get("current_period_end") or data.get("renewal_period_end")
            _grant_subscription_ai_allowance(conn,order,membership_id,period_start,period_end)
        cancellation_flag = False if event_type=="membership.deactivated" or status in {"cancelled","expired"} else data.get("cancel_at_period_end")
        if isinstance(cancellation_flag,bool):
            conn.execute(
                """INSERT INTO billing_subscription_cancellation_state(membership_id,cancel_at_period_end,cancels_at,updated_at)
                VALUES(?,?,?,?) ON CONFLICT(membership_id) DO UPDATE SET
                cancel_at_period_end=excluded.cancel_at_period_end,cancels_at=excluded.cancels_at,updated_at=excluded.updated_at""",
                (membership_id,int(cancellation_flag),None if not cancellation_flag else data.get("cancels_at"),now()),
            )
        conn.execute("UPDATE billing_orders SET whop_membership_id=?,updated_at=? WHERE id=?",(membership_id,now(),order["id"]))
        return "processed"
    if event_type in {"refund.created","refund.updated"}:
        refund_id=data.get("id"); payment_id=data.get("payment_id")
        order=one(conn,"SELECT * FROM billing_orders WHERE whop_payment_id=?",(payment_id,)) if payment_id else None
        if not order or not refund_id: return "ignored"
        seen_refund=one(conn,"SELECT id,status FROM billing_refunds WHERE provider_refund_id=?",(refund_id,))
        if seen_refund and seen_refund["status"]=="succeeded": return "already_processed"
        refund_amount=data.get("amount") if isinstance(data.get("amount"),dict) else {"amount":data.get("amount"),"currency":data.get("currency"),"decimals":data.get("decimals",2)}
        refund_status=str(data.get("status","unknown")).lower()
        try: refund_minor=_minor_units(refund_amount.get("amount"),refund_amount.get("currency",""),int(refund_amount.get("decimals",2)))
        except (ValueError,InvalidOperation,TypeError):
            conn.execute("UPDATE billing_orders SET status='reconciliation_required',updated_at=? WHERE id=?",(now(),order["id"])); return "reconciliation_required"
        if refund_status!="succeeded":
            if seen_refund:
                conn.execute("UPDATE billing_refunds SET status=?,amount_minor=? WHERE provider_refund_id=?",(refund_status,refund_minor,refund_id))
            else:
                conn.execute("INSERT INTO billing_refunds(id,provider_refund_id,order_id,amount_minor,currency,status,created_at) VALUES(?,?,?,?,?,?,?)",
                    (uid(),refund_id,order["id"],refund_minor,"USD",refund_status,now()))
            return "ignored"
        prior=one(conn,"SELECT COALESCE(SUM(amount_minor),0) AS amount_minor FROM billing_refunds WHERE order_id=? AND status='succeeded' AND provider_refund_id<>?",
            (order["id"],refund_id))
        prior_refunded=int(prior["amount_minor"] or 0)
        cumulative_refunded=prior_refunded+refund_minor
        if refund_minor<=0 or cumulative_refunded>order["amount_minor"] or order["status"] not in {"paid","disputed"}:
            conn.execute("UPDATE billing_orders SET status='reconciliation_required',updated_at=? WHERE id=?",(now(),order["id"]))
            if seen_refund:
                conn.execute("UPDATE billing_refunds SET amount_minor=?,status='reconciliation_required' WHERE provider_refund_id=?",(refund_minor,refund_id))
            else:
                conn.execute("INSERT INTO billing_refunds(id,provider_refund_id,order_id,amount_minor,currency,status,created_at) VALUES(?,?,?,?,?,?,?)",
                    (uid(),refund_id,order["id"],refund_minor,"USD","reconciliation_required",now()))
            return "reconciliation_required"
        original=one(conn,"SELECT id FROM finance_journal_entries WHERE workspace_id=? AND source_type='whop_payment' AND source_id=?",(order["workspace_id"],payment_id))
        if not original:
            conn.execute("UPDATE billing_orders SET status='reconciliation_required',updated_at=? WHERE id=?",(now(),order["id"]))
            if seen_refund:
                conn.execute("UPDATE billing_refunds SET amount_minor=?,status='reconciliation_required' WHERE provider_refund_id=?",(refund_minor,refund_id))
            else:
                conn.execute("INSERT INTO billing_refunds(id,provider_refund_id,order_id,amount_minor,currency,status,created_at) VALUES(?,?,?,?,?,?,?)",
                    (uid(),refund_id,order["id"],refund_minor,"USD","reconciliation_required",now()))
            return "reconciliation_required"

        if refund_minor==order["amount_minor"] and prior_refunded==0:
            reverse_journal_entry(conn,workspace_id=order["workspace_id"],actor_id=order["user_id"],entry_id=original["id"],
                idempotency_key="whop-refund:"+refund_id,reason="Full Whop refund")
        else:
            if order["order_type"]=="subscription":
                offset=_ledger_account(conn,order["workspace_id"],"2200","Deferred subscription revenue","liability",order["user_id"])
            elif order["order_type"]=="ai_credits":
                offset=_ledger_account(conn,order["workspace_id"],"2210","Deferred AI credit liability","liability",order["user_id"])
            else:
                offset=_ledger_account(conn,order["workspace_id"],"2220","Deferred service revenue","liability",order["user_id"])
            clearing=_ledger_account(conn,order["workspace_id"],"1010","Whop processor clearing","asset",order["user_id"])
            post_journal_entry(conn,workspace_id=order["workspace_id"],actor_id=order["user_id"],source_type="whop_refund",source_id=refund_id,
                idempotency_key="whop-refund:"+refund_id,description="Whop partial refund "+refund_id,currency="USD",
                lines=[{"account_id":offset,"debit_minor":refund_minor,"credit_minor":0,"memo":"Refund reduces deferred customer liability"},
                       {"account_id":clearing,"debit_minor":0,"credit_minor":refund_minor,"memo":"Refund reduces processor clearing"}])

        credit_reconciliation=False
        if order["order_type"]=="ai_credits":
            target_reversed=(cumulative_refunded*order["credit_units"]+order["amount_minor"]//2)//order["amount_minor"]
            previous_events=one(conn,"SELECT COALESCE(SUM(units),0) AS units FROM ai_credit_events WHERE order_id=? AND event_type='refund_reversal'",(order["id"],))
            already_reversed=int(previous_events["units"] or 0)
            units_to_reverse=target_reversed-already_reversed
            if units_to_reverse>0:
                units_deducted=reverse_purchased_credit_lots(
                    conn,workspace_id=order["workspace_id"],user_id=order["user_id"],
                    order_id=order["id"],units=units_to_reverse,
                    idempotency_key="whop-credit-refund:"+refund_id)
                if units_deducted<units_to_reverse:
                    credit_reconciliation=True
        if order["order_type"]=="subscription":
            if cumulative_refunded<order["amount_minor"]:
                # Partial subscription refunds need an explicit proration policy; do not guess.
                credit_reconciliation=True
            elif order["whop_membership_id"]:
                allowance_result=revoke_subscription_allowances(
                    conn,workspace_id=order["workspace_id"],user_id=order["user_id"],
                    membership_id=order["whop_membership_id"],order_id=order["id"])
                if allowance_result["used_or_reserved_units"]>0:
                    credit_reconciliation=True

        conn.execute("INSERT INTO billing_refunds(id,provider_refund_id,order_id,amount_minor,currency,status,created_at) VALUES(?,?,?,?,?,?,?) ON CONFLICT(provider_refund_id) DO UPDATE SET amount_minor=excluded.amount_minor,status=excluded.status",
            (uid(),refund_id,order["id"],refund_minor,"USD","succeeded",now()))
        final_status="reconciliation_required" if credit_reconciliation else ("refunded" if cumulative_refunded==order["amount_minor"] else "paid")
        conn.execute("UPDATE billing_orders SET status=?,updated_at=? WHERE id=?",(final_status,now(),order["id"]))
        if cumulative_refunded==order["amount_minor"] and order["order_type"]=="subscription" and order["whop_membership_id"]:
            conn.execute("UPDATE billing_entitlements SET status='inactive',updated_at=? WHERE source_membership_id=?",(now(),order["whop_membership_id"]))
            conn.execute("UPDATE billing_subscriptions SET status='cancelled',updated_at=? WHERE membership_id=?",(now(),order["whop_membership_id"]))
        return "reconciliation_required" if credit_reconciliation else "processed"
    if event_type in {"dispute.created","dispute.updated","resolution_center_case.created","resolution_center_case.updated","resolution_center_case.decided"}:
        payment_obj=data.get("payment") if isinstance(data.get("payment"),dict) else {}
        payment_id=data.get("payment_id") or payment_obj.get("id")
        if not isinstance(payment_id,str):
            return "ignored"
        order=one(conn,"SELECT * FROM billing_orders WHERE whop_payment_id=?",(payment_id,))
        if not order:
            return "ignored"
        membership_id=data.get("membership_id") or order["whop_membership_id"]
        if event_type.startswith("resolution_center_case."):
            case_id=data.get("id")
            if isinstance(case_id,str):
                outcome=data.get("outcome") if data.get("outcome") in {"customer_won","merchant_won","withdrawn"} else None
                refund=data.get("refund") if data.get("refund") in {"none","merchant","platform"} else None
                case_status=data.get("status") if data.get("status") in {"awaiting_merchant","awaiting_customer","under_review","closed"} else "unknown"
                try:
                    amount_minor=_minor_units(data.get("amount"),data.get("currency",""),int(data.get("decimals",2)))
                except (ValueError,InvalidOperation,TypeError):
                    amount_minor=None
                currency=str(data.get("currency","")).upper()[:3] or None
                conn.execute(
                    """INSERT INTO billing_resolution_cases(
                        id,workspace_id,order_id,payment_id,membership_id,outcome,refund,status,
                        reason,amount_minor,currency,opened_at,closed_at,last_event_id,created_at,updated_at
                    ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                    ON CONFLICT(id) DO UPDATE SET
                        workspace_id=excluded.workspace_id,order_id=excluded.order_id,
                        payment_id=excluded.payment_id,membership_id=excluded.membership_id,
                        outcome=COALESCE(excluded.outcome,billing_resolution_cases.outcome),
                        refund=COALESCE(excluded.refund,billing_resolution_cases.refund),
                        status=excluded.status,reason=excluded.reason,
                        amount_minor=COALESCE(excluded.amount_minor,billing_resolution_cases.amount_minor),
                        currency=COALESCE(excluded.currency,billing_resolution_cases.currency),
                        opened_at=COALESCE(excluded.opened_at,billing_resolution_cases.opened_at),
                        closed_at=COALESCE(excluded.closed_at,billing_resolution_cases.closed_at),
                        last_event_id=excluded.last_event_id,updated_at=excluded.updated_at""",
                    (
                        case_id,order["workspace_id"],order["id"],payment_id,membership_id,
                        outcome,refund,case_status,str(data.get("reason",""))[:120],
                        amount_minor,currency,data.get("created_at"),data.get("closed_at"),
                        str(event.get("id",""))[:255],now(),data.get("updated_at") or now(),
                    ),
                )
        if event_type=="resolution_center_case.decided":
            outcome=data.get("outcome")
            refund=data.get("refund")
            restore_entitlement=outcome in {"merchant_won","withdrawn"} and refund in {"none","platform"}
            if restore_entitlement:
                if order["status"]=="disputed":
                    conn.execute("UPDATE billing_orders SET status='paid',updated_at=? WHERE id=? AND status='disputed'",(now(),order["id"]))
                if membership_id and order["status"] in {"disputed","paid"}:
                    subscription=one(conn,"SELECT status FROM billing_subscriptions WHERE membership_id=?",(membership_id,))
                    entitlement_status="active" if subscription and subscription["status"] in {"active","trialing"} else "inactive"
                    conn.execute(
                        "UPDATE billing_entitlements SET status=?,updated_at=? WHERE source_membership_id=? AND status='suspended'",
                        (entitlement_status,now(),membership_id),
                    )
            else:
                conn.execute("UPDATE billing_orders SET status='disputed',updated_at=? WHERE id=? AND status='paid'",(now(),order["id"]))
                if membership_id:
                    conn.execute(
                        "UPDATE billing_entitlements SET status='suspended',updated_at=? WHERE source_membership_id=? AND status='active'",
                        (now(),membership_id),
                    )
            return "processed"
        conn.execute("UPDATE billing_orders SET status='disputed',updated_at=? WHERE id=? AND status='paid'",(now(),order["id"]))
        if membership_id:
            conn.execute(
                "UPDATE billing_entitlements SET status='suspended',updated_at=? WHERE source_membership_id=? AND status='active'",
                (now(),membership_id),
            )
        return "processed"
    if event_type in {"payment.requires_action","payment.failed","payment.canceled"}:
        order_id=metadata.get("mifounders_order_id")
        if isinstance(order_id,str):
            status="requires_action" if event_type=="payment.requires_action" else "failed"
            failure_code=("payment_canceled" if event_type=="payment.canceled" else str(data.get("decline_code") or data.get("failure_message") or event_type))[:160]
            conn.execute("UPDATE billing_orders SET status=?,failure_code=?,updated_at=? WHERE id=? AND status IN ('pending','checkout_created','requires_action')",
                (status,failure_code,now(),order_id))
            return "processed"
    if event_type in {"payout.created","payout.updated","payout.reversed"}:
        payout_id=data.get("id")
        if not isinstance(payout_id,str): return "ignored"
        raw_amount=data.get("amount")
        amount_currency=str(raw_amount.get("currency",data.get("currency","unknown")) if isinstance(raw_amount,dict) else data.get("currency","unknown")).upper()[:3]
        amount_decimals=int(raw_amount.get("decimals",data.get("decimals",2)) if isinstance(raw_amount,dict) else data.get("decimals",2))
        def payout_minor_field(field):
            value=data.get(field)
            if value is None: return None
            if isinstance(value,dict):
                return _minor_units(value.get("amount"),value.get("currency",amount_currency),int(value.get("decimals",amount_decimals)))
            return _minor_units(value,amount_currency,amount_decimals)
        try:
            if isinstance(raw_amount,dict):
                payout_minor=_minor_units(raw_amount.get("amount"),raw_amount.get("currency",""),int(raw_amount.get("decimals",2)))
            else:
                payout_minor=_minor_units(raw_amount,amount_currency,amount_decimals)
            fee_minor=payout_minor_field("fee_amount")
            markup_fee_minor=payout_minor_field("markup_fee")
            provider_net_minor=payout_minor_field("net_amount")
            fee_type=data.get("fee_type") if data.get("fee_type") in {"inclusive","exclusive"} else None
            fee_paid_by=data.get("fee_paid_by") if data.get("fee_paid_by") in {"self","platform"} else None
            derived_net=None
            if payout_minor is not None and fee_minor is not None and markup_fee_minor is not None:
                fees=fee_minor+markup_fee_minor
                if fee_type=="inclusive" or fee_paid_by=="self":
                    derived_net=payout_minor-fees
                elif fee_type=="exclusive" or fee_paid_by=="platform":
                    derived_net=payout_minor
                elif fees==0:
                    derived_net=payout_minor
            # Prefer Whop's explicit net_amount when supplied, but reject contradictory
            # fee semantics rather than silently reconciling an inconsistent payload.
            net_minor=provider_net_minor if provider_net_minor is not None else derived_net
            if provider_net_minor is not None and derived_net is not None and provider_net_minor!=derived_net:
                raise ValueError("Whop payout net conflicts with fee fields")
            if fee_type=="inclusive" and fee_paid_by=="platform" or fee_type=="exclusive" and fee_paid_by=="self":
                raise ValueError("Whop payout fee fields conflict")
            if net_minor is not None and net_minor<0:
                raise ValueError("negative payout net")
            payout_currency="USD" if amount_currency=="USD" else amount_currency
            completed=str(data.get("status","")).lower() in {"succeeded","paid","completed"}
            recon_status=("awaiting_bank_match" if net_minor is not None else "reconciliation_required") if completed and event_type!="payout.reversed" else ("reconciliation_required" if event_type=="payout.reversed" else "pending")
        except (ValueError,InvalidOperation,TypeError):
            payout_minor=None; fee_minor=None; markup_fee_minor=None; net_minor=None
            fee_paid_by=None; fee_type=None; payout_currency=amount_currency; recon_status="reconciliation_required"
        payout_status="reversed" if event_type=="payout.reversed" else str(data.get("status","pending")).lower()
        conn.execute(
            "INSERT INTO billing_payouts(id,whop_payout_id,amount_minor,currency,status,reconciliation_status,fee_minor,markup_fee_minor,net_amount_minor,fee_paid_by,fee_type,payout_request_id,trace_code,status_detail,created_at,updated_at) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(whop_payout_id) DO UPDATE SET "
            "amount_minor=excluded.amount_minor,currency=excluded.currency,status=excluded.status,fee_minor=excluded.fee_minor,"
            "markup_fee_minor=excluded.markup_fee_minor,net_amount_minor=excluded.net_amount_minor,fee_paid_by=excluded.fee_paid_by,fee_type=excluded.fee_type,"
            "payout_request_id=excluded.payout_request_id,trace_code=excluded.trace_code,status_detail=excluded.status_detail,"
            "reconciliation_status=CASE WHEN excluded.status='reversed' THEN 'reconciliation_required' "
            "WHEN billing_payouts.reconciliation_status='matched' AND billing_payouts.net_amount_minor=excluded.net_amount_minor "
            "AND billing_payouts.fee_minor=excluded.fee_minor AND billing_payouts.markup_fee_minor=excluded.markup_fee_minor AND billing_payouts.fee_type=excluded.fee_type THEN 'matched' "
            "ELSE excluded.reconciliation_status END,updated_at=excluded.updated_at",
            (uid(),payout_id,payout_minor,payout_currency,payout_status,recon_status,fee_minor,markup_fee_minor,net_minor,fee_paid_by,fee_type,
             data.get("payout_request_id"),str(data.get("trace_code") or "")[:120] or None,str(data.get("status_detail") or "")[:120] or None,now(),now()))
        return "processed"
    return "ignored"

@app.get("/api/billing/status")
def billing_status(user=Depends(get_user)):
    return {"configured":whop_is_configured(),"environment":os.getenv("WHOP_ENVIRONMENT","sandbox"),"checkout_enabled":whop_is_configured() and os.getenv("WHOP_ENVIRONMENT","sandbox")=="sandbox",
            "note":"Checkout is sandbox-only until a separate production authorization and environment are configured."}

@app.post("/api/billing/checkout")
def billing_create_checkout(body: dict, request: Request, user=Depends(get_user)):
    workspace_id=str(body.get("workspace_id","")); product_key=str(body.get("product_key",""))
    venture_id=str(body.get("venture_id","")).strip() or None
    if not workspace_id: raise HTTPException(422,"workspace_id is required")
    order_type,variant_id,_amount,credit_units=_whop_product_config(product_key)
    with connect() as conn:
        ws=member_workspace(conn,user["id"],workspace_id)
        if venture_id and not one(conn,"SELECT id FROM businesses WHERE id=? AND workspace_id=?",(venture_id,workspace_id)):
            raise HTTPException(404,"Venture not found in this workspace.")
        if order_type in {"subscription","service"}: owner_required(ws)
        idem=request.headers.get("idempotency-key","").strip()
        if not idem or len(idem)>200: raise HTTPException(400,"Idempotency-Key header is required")
        existing=one(conn,"SELECT * FROM billing_orders WHERE workspace_id=? AND idempotency_key=?",(workspace_id,idem))
        if existing:
            if existing["product_key"]!=product_key or existing["user_id"]!=user["id"] or existing["venture_id"]!=venture_id: raise HTTPException(409,"Idempotency key was reused for a different checkout.")
            if existing["status"]=="checkout_created" and existing["whop_purchase_url"]:
                return {"order_id":existing["id"],"checkout_id":existing["whop_checkout_id"],"purchase_url":existing["whop_purchase_url"],"status":existing["status"]}
            if existing["status"] not in {"pending","checkout_failed"}: raise HTTPException(409,"This checkout is no longer available.")
            order_id=existing["id"]
        else:
            order_id=uid()
            conn.execute("INSERT INTO billing_orders(id,workspace_id,user_id,venture_id,order_type,product_key,amount_minor,currency,credit_units,status,idempotency_key,metadata_json,created_at,updated_at) VALUES(?,?,?,?,?,?,0,'USD',?,'pending',?,'{}',?,?)",
                (order_id,workspace_id,user["id"],venture_id,order_type,product_key,credit_units,idem,now(),now()))
    base=trusted_public_base_url()
    if not base: raise HTTPException(503,"Set an HTTPS MIFOUNDERS_PUBLIC_BASE_URL before creating Whop checkouts.")
    if os.getenv("WHOP_ENVIRONMENT","sandbox").strip().lower()!="sandbox":
        raise HTTPException(403,"Production Whop checkout is locked until sandbox acceptance and separate production authorization.")
    try:
        checkout=create_whop_checkout(variant_id=variant_id,order_id=order_id,user_id=user["id"],redirect_url=base+"/billing/return",idempotency_key="mifounders-checkout:"+order_id)
    except WhopBillingError as exc:
        with connect() as conn: conn.execute("UPDATE billing_orders SET status='checkout_failed',updated_at=? WHERE id=? AND status='pending'",(now(),order_id))
        raise HTTPException(502,str(exc)) from exc
    with connect() as conn:
        conn.execute("UPDATE billing_orders SET status='checkout_created',whop_checkout_id=?,whop_purchase_url=?,updated_at=? WHERE id=? AND status IN ('pending','checkout_failed')",
            (checkout["checkout_id"],checkout["purchase_url"],now(),order_id))
    return {"order_id":order_id,"checkout_id":checkout["checkout_id"],"purchase_url":checkout["purchase_url"],"status":"checkout_created"}

@app.post("/api/webhooks/whop")
async def whop_webhook(request: Request):
    raw=await request.body()
    try: event=verify_whop_webhook(raw,dict(request.headers))
    except WhopBillingError as exc: raise HTTPException(401,str(exc)) from exc
    delivery_id=request.headers.get("webhook-id") or event["id"]
    if not isinstance(delivery_id,str) or not delivery_id: raise HTTPException(400,"Missing Whop delivery ID.")
    safe_data={k:event["data"].get(k) for k in ("id","payment_id","membership_id","amount","currency","decimals","status","renewal_period_start","renewal_period_end","created_at","cancel_at","fee_amount","markup_fee","fee_type","fee_paid_by","net_amount","payout_request_id","trace_code","status_detail") if k in event["data"]}
    event_metadata=event["data"].get("metadata")
    if isinstance(event_metadata,dict):
        safe_data["metadata"]={k:event_metadata[k] for k in ("mifounders_order_id","mifounders_user_id") if k in event_metadata}
    safe_payload=json.dumps({"id":event["id"],"type":event["type"],"data":safe_data},separators=(",",":"))
    with connect() as conn:
        prior=one(conn,"SELECT processing_status FROM billing_provider_events WHERE provider='whop' AND provider_event_id=?",(delivery_id,))
        if prior and prior["processing_status"]=="processed": return {"received":True,"outcome":"duplicate"}
        if not prior:
            conn.execute("INSERT INTO billing_provider_events(id,provider,provider_event_id,event_type,payload_json,processing_status,received_at) VALUES(?,'whop',?,?,?,'received',?)",
                (uid(),delivery_id,event["type"],safe_payload,now()))
        outcome=_process_whop_event(conn,event)
        status="processed" if outcome in {"processed","already_processed","ignored"} else "failed"
        conn.execute("UPDATE billing_provider_events SET processing_status=?,processed_at=?,error_code=? WHERE provider='whop' AND provider_event_id=?",
            (status,now(),None if status=="processed" else outcome,delivery_id))
    return {"received":True,"outcome":outcome}

@app.get("/api/ai/credits/balance")
def ai_credit_balance(workspace_id: str, user=Depends(get_user)):
    with connect() as conn:
        member_workspace(conn,user["id"],workspace_id)
        expire_credit_lots(conn,workspace_id=workspace_id,user_id=user["id"])
        account=one(conn,"SELECT balance_units,updated_at FROM ai_credit_accounts WHERE workspace_id=? AND user_id=?",(workspace_id,user["id"]))
        reservations=many(conn,"SELECT request_id,reserved_micro_usd,captured_micro_usd,released_micro_usd,status,created_at,settled_at FROM ai_credit_reservations WHERE workspace_id=? AND user_id=? ORDER BY created_at DESC LIMIT 50",(workspace_id,user["id"]))
        return {"workspace_id":workspace_id,"available_micro_usd":int(account["balance_units"]) if account else 0,
                "credit_unit":"1 unit = 1 micro-USD","currency":"USD","updated_at":account["updated_at"] if account else None,
                "reservations":reservations,
                "credit_lots":many(conn,"SELECT source_type,granted_units,remaining_units,expires_at,status,created_at FROM ai_credit_lots WHERE workspace_id=? AND user_id=? ORDER BY CASE WHEN expires_at IS NULL THEN 1 ELSE 0 END,expires_at,created_at DESC LIMIT 100",(workspace_id,user["id"])),
                "note":"1 unit equals 1 micro-USD of provider cost. Subscription allowance lots expire at the end of their billing period; purchased lots expire only when a purchase-expiry policy is configured. Uncertain provider outcomes remain held for reconciliation."}


@app.get("/api/billing/entitlements")
def billing_entitlements(workspace_id: str, user=Depends(get_user)):
    with connect() as conn:
        member_workspace(conn,user["id"],workspace_id)
        return many(conn,"""SELECT e.product_key,e.status,e.starts_at,e.ends_at,e.updated_at,
            COALESCE(c.cancel_at_period_end,0) AS cancel_at_period_end,c.cancels_at
            FROM billing_entitlements e
            LEFT JOIN billing_subscription_cancellation_state c ON c.membership_id=e.source_membership_id
            WHERE e.workspace_id=? AND e.user_id=? ORDER BY e.updated_at DESC""",(workspace_id,user["id"]))

@app.post("/api/finance/revenue-events", status_code=201)
def finance_create_revenue_event(body: dict, user=Depends(get_user)):
    workspace_id=str(body.get("workspace_id","")).strip()
    if not workspace_id:
        raise HTTPException(422,"workspace_id is required.")
    with connect() as conn:
        ws=member_workspace(conn,user["id"],workspace_id)
        owner_required(ws)
        try:
            return record_revenue_event(
                conn,workspace_id=workspace_id,actor_id=user["id"],
                source_type=body.get("source_type"),source_id=body.get("source_id"),
                idempotency_key=body.get("idempotency_key"),
                gross_amount_minor=body.get("gross_amount_minor"),
                platform_revenue_minor=body.get("platform_revenue_minor"),
                partner_payable_minor=body.get("partner_payable_minor",0),
                tax_liability_minor=body.get("tax_liability_minor",0),
                settlement_state=body.get("settlement_state","collected"),
                venture_id=body.get("venture_id"),approval_reference=body.get("approval_reference"),
                currency=body.get("currency","USD"))
        except LedgerError as exc:
            raise HTTPException(422,str(exc)) from exc


@app.get("/api/finance/revenue-events")
def finance_list_revenue_events(workspace_id: str, user=Depends(get_user)):
    with connect() as conn:
        ws=member_workspace(conn,user["id"],workspace_id)
        owner_required(ws)
        return many(conn,"SELECT m.id,m.venture_id,m.source_type,m.source_id,m.currency,m.gross_amount_minor,m.platform_revenue_minor,"
                    "m.partner_payable_minor,m.tax_liability_minor,m.settlement_state,m.approval_reference,m.journal_entry_id,e.status AS journal_status,m.created_at "
                    "FROM monetization_revenue_events m JOIN finance_journal_entries e ON e.id=m.journal_entry_id WHERE m.workspace_id=? ORDER BY m.created_at DESC LIMIT 250",(workspace_id,))


@app.get("/api/finance/dashboard")
def finance_dashboard(workspace_id: str, user=Depends(get_user)):
    with connect() as conn:
        ws=member_workspace(conn,user["id"],workspace_id); owner_required(ws)
        revenue=one(conn,"SELECT COALESCE(SUM(amount_minor),0) AS gross_minor,COUNT(*) AS paid_orders FROM billing_orders WHERE workspace_id=? AND status IN ('paid','refunded','disputed')",(workspace_id,))
        refunds=one(conn,"SELECT COALESCE(SUM(r.amount_minor),0) AS refunded_minor FROM billing_refunds r JOIN billing_orders o ON o.id=r.order_id WHERE o.workspace_id=? AND r.status='succeeded'",(workspace_id,))
        ai=one(conn,"SELECT COALESCE(SUM(actual_micro_usd),0) AS ai_cost_micro_usd,COUNT(*) AS settled_requests FROM ai_model_requests WHERE workspace_id=? AND status='succeeded'",(workspace_id,))
        budgets=many(conn,"SELECT id,scope_type,period_type,period_start,limit_micro_usd,reserved_micro_usd,spent_micro_usd,status FROM ai_cost_budgets WHERE scope_type='workspace' AND scope_id=? ORDER BY period_start DESC",(workspace_id,))
        by_agent=many(conn,"SELECT COALESCE(r.agent_id,'unassigned') AS agent_id,COALESCE(SUM(r.actual_micro_usd),0) AS cost_micro_usd,COUNT(*) AS requests FROM ai_model_requests r WHERE r.workspace_id=? AND r.status='succeeded' GROUP BY r.agent_id ORDER BY cost_micro_usd DESC",(workspace_id,))
        by_venture=many(conn,"SELECT COALESCE(r.venture_id,'unassigned') AS venture_id,COALESCE(SUM(r.actual_micro_usd),0) AS cost_micro_usd,COUNT(*) AS requests FROM ai_model_requests r WHERE r.workspace_id=? AND r.status='succeeded' GROUP BY r.venture_id ORDER BY cost_micro_usd DESC",(workspace_id,))
        venture_revenue=many(conn,"SELECT COALESCE(venture_id,'unassigned') AS venture_id,COALESCE(SUM(amount_minor),0) AS gross_minor FROM billing_orders WHERE workspace_id=? AND status IN ('paid','refunded','disputed') GROUP BY venture_id",(workspace_id,))
        venture_refunds=many(conn,"SELECT COALESCE(o.venture_id,'unassigned') AS venture_id,COALESCE(SUM(r.amount_minor),0) AS refunds_minor FROM billing_refunds r JOIN billing_orders o ON o.id=r.order_id WHERE o.workspace_id=? AND r.status='succeeded' GROUP BY o.venture_id",(workspace_id,))
        subs=many(conn,"SELECT product_key,status,COUNT(*) AS count FROM billing_subscriptions WHERE workspace_id=? GROUP BY product_key,status",(workspace_id,))
        credits=one(conn,"SELECT COALESCE(SUM(balance_units),0) AS outstanding_credit_units FROM ai_credit_accounts WHERE workspace_id=?",(workspace_id,))
        payout_fees=one(conn,"SELECT COALESCE(SUM(fee_minor+markup_fee_minor),0) AS total FROM billing_payout_allocations WHERE workspace_id=?",(workspace_id,))
        monetization=one(conn,"SELECT COALESCE(SUM(gross_amount_minor),0) AS gross_minor,"
            "COALESCE(SUM(m.platform_revenue_minor),0) AS platform_revenue_minor,"
            "COALESCE(SUM(m.partner_payable_minor),0) AS partner_payable_minor,"
            "COALESCE(SUM(tax_liability_minor),0) AS tax_liability_minor,COUNT(*) AS events "
            "FROM monetization_revenue_events m JOIN finance_journal_entries e ON e.id=m.journal_entry_id WHERE m.workspace_id=? AND e.status='posted'",(workspace_id,))
        monetization_by_source=many(conn,"SELECT m.source_type,COUNT(*) AS events,COALESCE(SUM(m.gross_amount_minor),0) AS gross_minor,"
            "COALESCE(SUM(m.platform_revenue_minor),0) AS platform_revenue_minor,"
            "COALESCE(SUM(m.partner_payable_minor),0) AS partner_payable_minor,"
            "COALESCE(SUM(m.tax_liability_minor),0) AS tax_liability_minor "
            "FROM monetization_revenue_events m JOIN finance_journal_entries e ON e.id=m.journal_entry_id WHERE m.workspace_id=? AND e.status='posted' GROUP BY m.source_type ORDER BY m.source_type",(workspace_id,))
        payout_fees_by_venture=many(conn,"SELECT COALESCE(o.venture_id,'unassigned') AS venture_id,COALESCE(SUM(a.fee_minor+a.markup_fee_minor),0) AS fees_minor FROM billing_payout_allocations a JOIN billing_orders o ON o.id=a.order_id WHERE a.workspace_id=? GROUP BY o.venture_id",(workspace_id,))
        order_rows=many(conn,"SELECT order_type,status,COUNT(*) AS count,COALESCE(SUM(amount_minor),0) AS amount_minor FROM billing_orders WHERE workspace_id=? GROUP BY order_type,status",(workspace_id,))
        venture_cost_map={row["venture_id"]:row["cost_micro_usd"] for row in by_venture}
        venture_revenue_map={row["venture_id"]:row["gross_minor"] for row in venture_revenue}
        venture_refund_map={row["venture_id"]:row["refunds_minor"] for row in venture_refunds}
        venture_payout_fee_map={row["venture_id"]:row["fees_minor"] for row in payout_fees_by_venture}
        venture_keys=sorted(set(venture_cost_map)|set(venture_revenue_map)|set(venture_refund_map)|set(venture_payout_fee_map))
        venture_profitability=[{"venture_id":key,"gross_cash_receipts_minor":venture_revenue_map.get(key,0),"refunds_minor":venture_refund_map.get(key,0),
            "net_cash_receipts_minor":venture_revenue_map.get(key,0)-venture_refund_map.get(key,0),"payout_fees_minor":venture_payout_fee_map.get(key,0),"ai_cost_micro_usd":venture_cost_map.get(key,0),
            "cash_contribution_before_tax_and_revenue_recognition_usd":round((venture_revenue_map.get(key,0)-venture_refund_map.get(key,0)-venture_payout_fee_map.get(key,0))/100-venture_cost_map.get(key,0)/1000000,6)} for key in venture_keys]
        # Workspace-scoped source records reuse existing billing, ledger and AI meter rows.
        source_orders=many(conn,"SELECT o.id,o.venture_id,o.order_type,o.product_key,o.amount_minor,o.currency,o.status,o.whop_payment_id,o.whop_membership_id,o.created_at,o.updated_at,j.id AS journal_entry_id,j.status AS journal_status FROM billing_orders o LEFT JOIN finance_journal_entries j ON j.workspace_id=o.workspace_id AND j.source_type='whop_payment' AND j.source_id=o.whop_payment_id WHERE o.workspace_id=? ORDER BY o.created_at DESC LIMIT 100",(workspace_id,))
        source_refunds=many(conn,"SELECT r.id,r.provider_refund_id,r.order_id,r.amount_minor,r.currency,r.status,r.created_at,o.product_key,o.whop_payment_id,j.id AS refund_journal_entry_id,j.status AS refund_journal_status,(SELECT p.status FROM finance_journal_entries p WHERE p.workspace_id=o.workspace_id AND p.source_type='whop_payment' AND p.source_id=o.whop_payment_id ORDER BY p.posted_at DESC LIMIT 1) AS payment_journal_status FROM billing_refunds r JOIN billing_orders o ON o.id=r.order_id LEFT JOIN finance_journal_entries j ON j.workspace_id=o.workspace_id AND j.source_type='whop_refund' AND j.source_id=r.provider_refund_id WHERE o.workspace_id=? ORDER BY r.created_at DESC LIMIT 100",(workspace_id,))
        source_ai_usage=many(conn,"SELECT r.id AS request_id,r.agent_id,r.venture_id,r.status,r.actual_input_tokens,r.actual_output_tokens,r.actual_micro_usd,r.created_at,r.settled_at,m.provider,m.model_name,s.provider_receipt_id,s.reconciled AS settlement_reconciled,s.created_at AS settlement_created_at FROM ai_model_requests r JOIN model_catalog m ON m.id=r.model_id LEFT JOIN ai_usage_settlements s ON s.request_id=r.id WHERE r.workspace_id=? ORDER BY r.created_at DESC LIMIT 100",(workspace_id,))
        source_revenue_events=many(conn,"SELECT m.id,m.venture_id,m.source_type,m.source_id,m.gross_amount_minor,m.platform_revenue_minor,m.partner_payable_minor,m.tax_liability_minor,m.settlement_state,m.currency,m.journal_entry_id,e.status AS journal_status,m.created_at FROM monetization_revenue_events m JOIN finance_journal_entries e ON e.id=m.journal_entry_id WHERE m.workspace_id=? ORDER BY m.created_at DESC LIMIT 100",(workspace_id,))
        source_payout_allocations=many(conn,"SELECT a.id,a.whop_payout_id,a.order_id,a.gross_amount_minor,a.fee_minor,a.markup_fee_minor,a.net_amount_minor,a.journal_entry_id,e.status AS journal_status,p.status AS payout_status,p.reconciliation_status,p.bank_reference,p.bank_amount_minor,p.bank_currency,p.net_amount_minor AS expected_payout_net_minor,p.updated_at FROM billing_payout_allocations a JOIN billing_payouts p ON p.whop_payout_id=a.whop_payout_id JOIN finance_journal_entries e ON e.id=a.journal_entry_id WHERE a.workspace_id=? ORDER BY a.created_at DESC LIMIT 100",(workspace_id,))
        monetization_collected=one(conn,"SELECT COALESCE(SUM(m.gross_amount_minor),0) AS gross_minor,COALESCE(SUM(m.platform_revenue_minor),0) AS platform_minor FROM monetization_revenue_events m JOIN finance_journal_entries e ON e.id=m.journal_entry_id WHERE m.workspace_id=? AND e.status='posted' AND m.settlement_state='collected'",(workspace_id,))
        monetization_receivable=one(conn,"SELECT COALESCE(SUM(m.gross_amount_minor),0) AS gross_minor,COALESCE(SUM(m.platform_revenue_minor),0) AS platform_minor FROM monetization_revenue_events m JOIN finance_journal_entries e ON e.id=m.journal_entry_id WHERE m.workspace_id=? AND e.status='posted' AND m.settlement_state='receivable'",(workspace_id,))
        reconciliation_summary={
            "orders":one(conn,"SELECT COUNT(*) AS count FROM billing_orders WHERE workspace_id=? AND status IN ('reconciliation_required','disputed')",(workspace_id,))["count"],
            "refunds":one(conn,"SELECT COUNT(*) AS count FROM billing_refunds r JOIN billing_orders o ON o.id=r.order_id WHERE o.workspace_id=? AND r.status<>'succeeded'",(workspace_id,))["count"],
            "allocated_payouts":one(conn,"SELECT COUNT(DISTINCT p.whop_payout_id) AS count FROM billing_payouts p JOIN billing_payout_allocations a ON a.whop_payout_id=p.whop_payout_id WHERE a.workspace_id=? AND p.reconciliation_status<>'matched'",(workspace_id,))["count"],
            "ai_usage":one(conn,"SELECT COUNT(*) AS count FROM ai_model_requests r LEFT JOIN ai_usage_settlements s ON s.request_id=r.id WHERE r.workspace_id=? AND (r.status='unreconciled' OR (r.status='succeeded' AND (s.id IS NULL OR s.reconciled=0)))",(workspace_id,))["count"]
        }
        return {"workspace_id":workspace_id,"currency":"USD","gross_cash_receipts_minor":revenue["gross_minor"],"refunds_minor":refunds["refunded_minor"],
            "net_cash_receipts_minor":revenue["gross_minor"]-refunds["refunded_minor"],"paid_orders":revenue["paid_orders"],
            "processor_payout_fees_minor":payout_fees["total"],"recognized_monetization_gross_minor":monetization["gross_minor"],"recognized_platform_revenue_minor":monetization["platform_revenue_minor"],"monetization_partner_payables_minor":monetization["partner_payable_minor"],"monetization_tax_liability_minor":monetization["tax_liability_minor"],"monetization_events":monetization["events"],"monetization_by_source":monetization_by_source,"recognized_monetization_collected_gross_minor":monetization_collected["gross_minor"],"recognized_monetization_collected_platform_minor":monetization_collected["platform_minor"],"recognized_monetization_receivable_gross_minor":monetization_receivable["gross_minor"],"recognized_monetization_receivable_platform_minor":monetization_receivable["platform_minor"],"source_orders":source_orders,"source_refunds":source_refunds,"source_ai_usage":source_ai_usage,"source_revenue_events":source_revenue_events,"source_payout_allocations":source_payout_allocations,"reconciliation_summary":reconciliation_summary,"ai_provider_cost_micro_usd":ai["ai_cost_micro_usd"],"ai_provider_cost_usd":round(ai["ai_cost_micro_usd"]/1000000,6),
            "cash_contribution_before_tax_and_revenue_recognition_usd":round((revenue["gross_minor"]-refunds["refunded_minor"]-payout_fees["total"])/100-ai["ai_cost_micro_usd"]/1000000,6),
            "settled_ai_requests":ai["settled_requests"],"ai_cost_by_agent":by_agent,"ai_cost_by_venture":by_venture,"venture_profitability":venture_profitability,
            "budgets":budgets,"subscriptions":subs,"outstanding_ai_credit_units":credits["outstanding_credit_units"],"orders_by_type_and_status":order_rows,
            "accounting_note":"Cash contribution is not GAAP profit. It is after recorded processor payout fees and attributed AI provider costs; it excludes taxes, infrastructure, other operating costs, and deferred revenue recognition."}


@app.get("/api/billing/catalog")
def billing_catalog(user=Depends(get_user)):
    products={
        "founder_monthly":"WHOP_VARIANT_FOUNDER_MONTHLY",
        "professional_monthly":"WHOP_VARIANT_PROFESSIONAL_MONTHLY",
        "business_monthly":"WHOP_VARIANT_BUSINESS_MONTHLY",
        "ai_credits_small":"WHOP_VARIANT_AI_CREDITS_SMALL",
        "ai_credits_medium":"WHOP_VARIANT_AI_CREDITS_MEDIUM",
        "ai_credits_large":"WHOP_VARIANT_AI_CREDITS_LARGE",
        "service_checkout":"WHOP_VARIANT_SERVICE",
    }
    return {"environment":os.getenv("WHOP_ENVIRONMENT","sandbox"),"items":[{"product_key":key,"configured":os.getenv(env,"").startswith("plan_"),
        "credit_units":int(os.getenv({"ai_credits_small":"WHOP_CREDITS_SMALL_UNITS","ai_credits_medium":"WHOP_CREDITS_MEDIUM_UNITS","ai_credits_large":"WHOP_CREDITS_LARGE_UNITS"}.get(key,""),"0") or 0) if key.startswith("ai_credits_") else None} for key,env in products.items()]}

@app.get("/api/billing/orders/{order_id}")
def billing_get_order(order_id: str,user=Depends(get_user)):
    with connect() as conn:
        order=one(conn,"SELECT id,workspace_id,user_id,order_type,product_key,amount_minor,currency,credit_units,status,failure_code,created_at,updated_at FROM billing_orders WHERE id=? AND user_id=?",(order_id,user["id"]))
        if not order:
            raise HTTPException(404,"Billing order not found.")
        return order

@app.get("/api/admin/billing/reconciliation")
def admin_billing_reconciliation(_operator=Depends(require_finance_operator)):
    with connect() as conn:
        orders=many(conn,"SELECT id,workspace_id,user_id,order_type,product_key,amount_minor,currency,status,whop_payment_id,whop_membership_id,updated_at FROM billing_orders WHERE status IN ('reconciliation_required','disputed') ORDER BY updated_at DESC LIMIT 250")
        events=many(conn,"SELECT provider_event_id,event_type,processing_status,received_at,processed_at,error_code FROM billing_provider_events WHERE processing_status IN ('failed','received') ORDER BY received_at DESC LIMIT 250")
        payouts=many(conn,"SELECT whop_payout_id,amount_minor,fee_minor,markup_fee_minor,net_amount_minor,fee_paid_by,fee_type,currency,status,status_detail,payout_request_id,trace_code,reconciliation_status,bank_reference,bank_amount_minor,bank_currency,allocated_gross_minor,allocated_at,updated_at FROM billing_payouts WHERE reconciliation_status<>'matched' OR allocated_at IS NULL ORDER BY updated_at DESC LIMIT 250")
        payout_allocations=many(conn,"SELECT a.whop_payout_id,a.order_id,a.workspace_id,a.gross_amount_minor,a.fee_minor,a.markup_fee_minor,a.net_amount_minor,a.journal_entry_id,a.created_at FROM billing_payout_allocations a ORDER BY a.created_at DESC LIMIT 250")
        refunds=many(conn,"SELECT r.provider_refund_id,r.order_id,r.amount_minor,r.currency,r.status,r.created_at,o.workspace_id,o.user_id,o.product_key FROM billing_refunds r JOIN billing_orders o ON o.id=r.order_id WHERE r.status<>'succeeded' ORDER BY r.created_at DESC LIMIT 250")
        return {"orders":orders,"events":events,"payouts":payouts,"payout_allocations":payout_allocations,"refunds":refunds,"note":"Payout allocations are immutable workspace ledger transfers created only after bank matching and source-payment validation."}


@app.post("/api/admin/billing/payouts/{payout_id}/reconcile")
def admin_reconcile_whop_payout(payout_id: str, body: dict, _operator=Depends(require_finance_operator)):
    bank_reference=str(body.get("bank_reference","")).strip()
    currency=str(body.get("currency","USD")).upper()
    try: bank_amount=int(body.get("bank_amount_minor"))
    except (TypeError,ValueError): raise HTTPException(422,"bank_amount_minor must be a positive integer.")
    if len(bank_reference)<5 or len(bank_reference)>120 or currency!="USD" or bank_amount<0:
        raise HTTPException(422,"A bank reference and non-negative USD amount are required.")
    mismatch=False
    with connect() as conn:
        payout=one(conn,"SELECT * FROM billing_payouts WHERE whop_payout_id=?",(payout_id,))
        if not payout: raise HTTPException(404,"Whop payout not found.")
        if payout["status"] not in {"completed","paid","succeeded"}:
            raise HTTPException(409,"Only completed payouts can be matched to a bank deposit.")
        if payout["net_amount_minor"] is None or payout["currency"]!="USD":
            raise HTTPException(409,"Payout net deposit/currency requires manual review; it cannot be auto-matched.")
        mismatch=payout["net_amount_minor"]!=bank_amount
        finance_operator_audit(conn,_operator,"finance.whop_payout_reconciled",{"payout_id":payout_id,"reconciliation_status":"mismatch" if mismatch else "matched","bank_reference_present":True,"bank_amount_minor":bank_amount})
        conn.execute("UPDATE billing_payouts SET reconciliation_status=?,bank_reference=?,bank_amount_minor=?,bank_currency=?,reconciled_by='finance_operator',reconciled_at=?,updated_at=? WHERE whop_payout_id=?",
            ("mismatch" if mismatch else "matched",bank_reference,bank_amount,currency,now(),now(),payout_id))
    if mismatch: raise HTTPException(409,"Bank amount does not match Whop payout amount; exception recorded.")
    return {"whop_payout_id":payout_id,"reconciliation_status":"matched","bank_reference":bank_reference,
            "gross_amount_minor":payout["amount_minor"],"fee_minor":payout["fee_minor"],
            "markup_fee_minor":payout["markup_fee_minor"],"net_amount_minor":payout["net_amount_minor"],
            "note":"Matched the net payout deposit to operator-supplied bank evidence; workspace allocation and ledger cash transfers remain separate controls."}

@app.post("/api/admin/billing/payouts/{payout_id}/allocate")
def admin_allocate_whop_payout(payout_id: str, body: dict, _operator=Depends(require_finance_operator)):
    """Allocate a bank-matched aggregate withdrawal to its source workspace receipts."""
    if not _operator:
        raise HTTPException(503,"Set MIFOUNDERS_FINANCE_ADMIN_USER_ID to the authenticated finance operator user before posting ledger allocations.")
    allocations=body.get("allocations")
    if not isinstance(allocations,list) or not 1<=len(allocations)<=100:
        raise HTTPException(422,"allocations must contain between 1 and 100 source orders.")
    normalized=[]
    seen=set()
    for item in allocations:
        if not isinstance(item,dict):
            raise HTTPException(422,"Each allocation must be an object.")
        order_id=item.get("order_id")
        gross=item.get("gross_amount_minor")
        fee=item.get("fee_minor",0)
        markup=item.get("markup_fee_minor",0)
        if not isinstance(order_id,str) or not order_id or order_id in seen:
            raise HTTPException(422,"Each source order must be unique and valid.")
        if any(isinstance(v,bool) or not isinstance(v,int) or v<0 for v in (gross,fee,markup)) or gross<=0:
            raise HTTPException(422,"Allocation amounts must be non-negative integer minor units; gross must be positive.")
        seen.add(order_id)
        normalized.append({"order_id":order_id,"gross":gross,"fee":fee,"markup":markup})
    with connect() as conn:
        if getattr(conn,"is_postgres",False):
            conn.execute("SELECT whop_payout_id FROM billing_payouts WHERE whop_payout_id=? FOR UPDATE",(payout_id,)).fetchone()
        operator=one(conn,"SELECT id FROM users WHERE id=?",(_operator,))
        if not operator: raise HTTPException(503,"Configured finance operator user is unavailable.")
        payout=one(conn,"SELECT * FROM billing_payouts WHERE whop_payout_id=?",(payout_id,))
        if not payout: raise HTTPException(404,"Whop payout not found.")
        if payout["reconciliation_status"]!="matched" or payout["bank_amount_minor"] is None:
            raise HTTPException(409,"Match the completed payout to bank evidence before allocating it.")
        if payout["status"] not in {"completed","paid","succeeded"} or payout["currency"]!="USD":
            raise HTTPException(409,"Only completed USD payouts can be allocated.")
        existing=many(conn,"SELECT order_id,gross_amount_minor,fee_minor,markup_fee_minor,net_amount_minor,journal_entry_id FROM billing_payout_allocations WHERE whop_payout_id=? ORDER BY order_id",(payout_id,))
        if existing:
            requested=sorted((x["order_id"],x["gross"],x["fee"],x["markup"]) for x in normalized)
            recorded=sorted((x["order_id"],x["gross_amount_minor"],x["fee_minor"],x["markup_fee_minor"]) for x in existing)
            if requested!=recorded:
                raise HTTPException(409,"This payout already has a different immutable allocation.")
            return {"whop_payout_id":payout_id,"allocated":True,"idempotent_replay":True,
                    "allocations":[{"order_id":x["order_id"],"journal_entry_id":x["journal_entry_id"]} for x in existing]}
        if sum(x["gross"] for x in normalized)!=int(payout["amount_minor"] or 0):
            raise HTTPException(409,"Allocated gross must equal the Whop payout amount exactly.")
        fee_type=payout["fee_type"]
        fee_paid_by=payout["fee_paid_by"]
        if fee_type not in {None,"inclusive","exclusive"} or fee_paid_by not in {None,"self","platform"}:
            raise HTTPException(409,"Unknown Whop fee treatment requires manual review.")
        if fee_type=="inclusive" and fee_paid_by=="platform":
            raise HTTPException(409,"Conflicting Whop fee treatment fields require manual review.")
        workspace_bears_fees=(fee_paid_by=="self" or (fee_paid_by is None and fee_type in {"inclusive","exclusive"}))
        if not workspace_bears_fees and (sum(x["fee"] for x in normalized) or sum(x["markup"] for x in normalized)):
            raise HTTPException(422,"Platform-paid fees must not be allocated to workspace expenses.")
        if workspace_bears_fees:
            if sum(x["fee"] for x in normalized)!=int(payout["fee_minor"] or 0) or sum(x["markup"] for x in normalized)!=int(payout["markup_fee_minor"] or 0):
                raise HTTPException(409,"Workspace fee allocations must equal the Whop fee and markup totals.")
        elif int(payout["fee_minor"] or 0)+int(payout["markup_fee_minor"] or 0)>0 and fee_paid_by!="platform":
            raise HTTPException(409,"Fee payer is unknown; workspace fee allocation is blocked.")
        inclusive=(fee_type=="inclusive" or (fee_type is None and fee_paid_by=="self"))
        if fee_type=="exclusive" and fee_paid_by=="self":
            raise HTTPException(409,"Whop fee_type and fee_paid_by conflict; manual review is required.")
        if fee_type=="exclusive":
            inclusive=False
        expected_net=sum(x["gross"]-(x["fee"]+x["markup"]) if inclusive and workspace_bears_fees else x["gross"] for x in normalized)
        if expected_net!=int(payout["bank_amount_minor"]):
            raise HTTPException(409,"Allocation net does not equal the matched bank deposit.")
        workspace_totals={}
        prepared=[]
        for item in normalized:
            order=one(conn,"SELECT * FROM billing_orders WHERE id=?",(item["order_id"],))
            if not order or order["currency"]!="USD" or order["status"] not in {"paid","refunded"} or not order["whop_payment_id"]:
                raise HTTPException(409,"Every allocation must reference a confirmed USD payment order.")
            refunded=one(conn,"SELECT COALESCE(SUM(amount_minor),0) AS amount FROM billing_refunds WHERE order_id=? AND status='succeeded'",(order["id"],))
            already=one(conn,"SELECT COALESCE(SUM(gross_amount_minor),0) AS amount FROM billing_payout_allocations WHERE order_id=?",(order["id"],))
            available=int(order["amount_minor"])-int(refunded["amount"] or 0)-int(already["amount"] or 0)
            if item["gross"]>available:
                raise HTTPException(409,"An allocation exceeds the unrefunded, unallocated source payment balance.")
            fees=item["fee"]+item["markup"] if workspace_bears_fees else 0
            net=item["gross"]-fees if inclusive else item["gross"]
            clearing_credit=item["gross"] if inclusive or not workspace_bears_fees else item["gross"]+fees
            workspace_totals.setdefault(order["workspace_id"],{"clearing_credit":0})
            workspace_totals[order["workspace_id"]]["clearing_credit"]+=clearing_credit
            prepared.append((item,order,net,clearing_credit,fees))
        for workspace_id,total in workspace_totals.items():
            clearing=_ledger_account(conn,workspace_id,"1010","Whop processor clearing","asset",_operator)
            balance=one(conn,"SELECT COALESCE(SUM(l.debit_minor-l.credit_minor),0) AS amount FROM finance_journal_lines l WHERE l.workspace_id=? AND l.account_id=?",(workspace_id,clearing))
            if int(balance["amount"] or 0)<total["clearing_credit"]:
                raise HTTPException(409,"Workspace processor-clearing balance is insufficient for this allocation.")
        posted=[]
        for item,order,net,clearing_credit,fees in prepared:
            wid=order["workspace_id"]
            clearing=_ledger_account(conn,wid,"1010","Whop processor clearing","asset",_operator)
            bank=_ledger_account(conn,wid,"1000","Bank cash","asset",_operator)
            lines=[{"account_id":bank,"debit_minor":net,"credit_minor":0,"memo":"Matched Whop withdrawal deposit"}]
            if item["fee"] and workspace_bears_fees:
                fee_account=_ledger_account(conn,wid,"5200","Processor withdrawal fee expense","expense",_operator)
                lines.append({"account_id":fee_account,"debit_minor":item["fee"],"credit_minor":0,"memo":"Whop withdrawal fee"})
            if item["markup"] and workspace_bears_fees:
                markup_account=_ledger_account(conn,wid,"5210","Processor withdrawal markup expense","expense",_operator)
                lines.append({"account_id":markup_account,"debit_minor":item["markup"],"credit_minor":0,"memo":"Whop withdrawal markup"})
            lines.append({"account_id":clearing,"debit_minor":0,"credit_minor":clearing_credit,"memo":"Clear allocated Whop payment balance"})
            entry=post_journal_entry(conn,workspace_id=wid,actor_id=_operator,source_type="whop_payout_allocation",
                source_id=payout_id+":"+order["id"],idempotency_key="whop-payout-allocation:"+payout_id+":"+order["id"],
                description="Allocate matched Whop withdrawal "+payout_id,currency="USD",lines=lines)
            allocation_id=uid()
            conn.execute("INSERT INTO billing_payout_allocations(id,whop_payout_id,order_id,workspace_id,gross_amount_minor,fee_minor,markup_fee_minor,net_amount_minor,journal_entry_id,created_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
                (allocation_id,payout_id,order["id"],wid,item["gross"],item["fee"] if workspace_bears_fees else 0,item["markup"] if workspace_bears_fees else 0,net,entry,now()))
            posted.append({"order_id":order["id"],"workspace_id":wid,"gross_amount_minor":item["gross"],"net_amount_minor":net,"journal_entry_id":entry})
        finance_operator_audit(conn,_operator,"finance.whop_payout_allocated",{"payout_id":payout_id,"allocation_count":len(normalized),"gross_amount_minor":sum(x["gross"] for x in normalized)})
        conn.execute("UPDATE billing_payouts SET allocated_at=?,allocated_gross_minor=?,updated_at=? WHERE whop_payout_id=?",
            (now(),sum(x["gross"] for x in normalized),now(),payout_id))
    return {"whop_payout_id":payout_id,"allocated":True,"idempotent_replay":False,"allocations":posted,
            "note":"Workspace bank cash, processor clearing, and workspace-borne withdrawal fees were posted as balanced immutable journal entries."}
