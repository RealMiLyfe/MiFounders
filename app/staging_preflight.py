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
    if os.getenv("MIFOUNDERS_ENV","").lower() not in {"staging","production"}:
        errors.append("MIFOUNDERS_ENV must be staging or production.")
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
