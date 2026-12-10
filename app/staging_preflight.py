"""Fail-closed configuration checks for the staging/container runtime."""
from __future__ import annotations
import argparse, os
from urllib.parse import urlsplit

def validate(*,worker=False):
    errors=[]
    dsn=os.getenv("MIFOUNDERS_DATABASE_URL","").strip()
    if not dsn.startswith(("postgresql://","postgres://")):
        errors.append("MIFOUNDERS_DATABASE_URL must point to managed or container PostgreSQL.")
    secret=os.getenv("MIFOUNDERS_SECRET_KEY","")
    if len(secret)<48 or secret=="local-only-change-me":
        errors.append("MIFOUNDERS_SECRET_KEY must be a unique secret of at least 48 characters.")
    base=os.getenv("MIFOUNDERS_PUBLIC_BASE_URL","").strip()
    parsed=urlsplit(base)
    if parsed.scheme!="https" or not parsed.netloc or parsed.path not in ("","/") or parsed.query or parsed.fragment:
        errors.append("MIFOUNDERS_PUBLIC_BASE_URL must be the exact HTTPS origin (no path, query, or fragment).")
    if os.getenv("MIFOUNDERS_COOKIE_SECURE","").lower()!="true":
        errors.append("MIFOUNDERS_COOKIE_SECURE must be true outside local development.")
    environment=os.getenv("MIFOUNDERS_ENV","").lower()
    if environment not in {"staging","production"}:
        errors.append("MIFOUNDERS_ENV must be staging or production.")
    if environment=="staging" and os.getenv("MIFOUNDERS_BETA_INVITE_ONLY","").lower()!="true":
        errors.append("Staging must keep MIFOUNDERS_BETA_INVITE_ONLY=true until controlled-beta admission is explicitly approved.")
    if environment=="staging":
        if os.getenv("MIFOUNDERS_REQUIRE_VERIFIED_EMAIL","").lower()!="true":
            errors.append("Staging must require verified email before account access.")
        if not os.getenv("MIFOUNDERS_SMTP_HOST","").strip() or not os.getenv("MIFOUNDERS_SMTP_FROM","").strip():
            errors.append("Staging requires configured transactional email host and sender.")
        try:
            smtp_port=int(os.getenv("MIFOUNDERS_SMTP_PORT","587"))
            if not 1<=smtp_port<=65535: raise ValueError()
        except ValueError:
            errors.append("MIFOUNDERS_SMTP_PORT must be a valid TCP port.")
        if bool(os.getenv("MIFOUNDERS_SMTP_USERNAME")) != bool(os.getenv("MIFOUNDERS_SMTP_PASSWORD")):
            errors.append("SMTP username and password must be configured together.")
        if os.getenv("MIFOUNDERS_SMTP_STARTTLS","true").lower()!="true":
            errors.append("Staging SMTP must use STARTTLS.")
    if environment=="staging" and os.getenv("MIFOUNDERS_AI_ENABLED","false").lower()=="true" and os.getenv("MIFOUNDERS_AI_STAGING_APPROVED","").lower()!="true":
        errors.append("Staging AI dispatch requires explicit MIFOUNDERS_AI_STAGING_APPROVED=true after model, key, price and budget verification.")
    whop_values=[os.getenv(k,"").strip() for k in ("WHOP_API_KEY","WHOP_WEBHOOK_SECRET","WHOP_ACCOUNT_ID")]
    if any(whop_values) and not all(whop_values):
        errors.append("Whop requires WHOP_API_KEY, WHOP_WEBHOOK_SECRET, and WHOP_ACCOUNT_ID together.")
    if any(whop_values) and os.getenv("WHOP_ENVIRONMENT","sandbox").lower()!="sandbox":
        errors.append("Staging preflight only permits WHOP_ENVIRONMENT=sandbox.")
    if worker and os.getenv("MIFOUNDERS_WORKER_ENABLED","").lower()!="true":
        errors.append("Worker service requires MIFOUNDERS_WORKER_ENABLED=true.")
    if worker and not os.getenv("MIFOUNDERS_WORKER_ID","").strip():
        errors.append("MIFOUNDERS_WORKER_ID is required.")
    if errors:
        raise SystemExit("Staging preflight failed:\n- "+"\n- ".join(errors))
    return {"database":"postgresql","https":True,"worker":worker}

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--worker",action="store_true")
    args=parser.parse_args()
    validate(worker=args.worker)
    print("MiFounders staging configuration checks passed.")
