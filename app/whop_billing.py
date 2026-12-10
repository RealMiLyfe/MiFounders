"""Whop sandbox/production adapter. Secrets are environment-only; never returned to clients."""
from __future__ import annotations
import os
import httpx

class WhopBillingError(RuntimeError):
    pass

def environment() -> str:
    value=os.getenv("WHOP_ENVIRONMENT","sandbox").strip().lower()
    if value not in {"sandbox","production"}:
        raise WhopBillingError("WHOP_ENVIRONMENT must be sandbox or production")
    return value

def configured() -> bool:
    return bool(os.getenv("WHOP_API_KEY","").strip() and os.getenv("WHOP_ACCOUNT_ID","").strip() and os.getenv("WHOP_WEBHOOK_SECRET","").strip())

def api_base() -> str:
    return "https://sandbox-api.whop.com/api/v1" if environment()=="sandbox" else "https://api.whop.com/api/v1"

def create_checkout(*, variant_id: str, order_id: str, user_id: str, redirect_url: str, idempotency_key: str) -> dict:
    if environment()!="sandbox":
        raise WhopBillingError("This integration is sandbox-only; production checkout is locked.")
    if not configured():
        raise WhopBillingError("Whop is not configured; add sandbox credentials to the deployment secret manager.")
    if not variant_id.startswith("plan_"):
        raise WhopBillingError("The configured Whop variant is invalid.")
    payload={
        "account_id":os.environ["WHOP_ACCOUNT_ID"],
        "variant_id":variant_id,
        "mode":"payment",
        "metadata":{"mifounders_order_id":order_id,"mifounders_user_id":user_id},
        "redirect_url":redirect_url,
    }
    headers={
        "Authorization":"Bearer "+os.environ["WHOP_API_KEY"],
        "Content-Type":"application/json",
        "Api-Version-Date":os.getenv("WHOP_API_VERSION_DATE","2026-12-09-1"),
        "Idempotency-Key":idempotency_key[:255],
    }
    try:
        with httpx.Client(timeout=15,follow_redirects=False,trust_env=False) as client:
            response=client.post(api_base()+"/checkout_configurations",headers=headers,json=payload)
            response.raise_for_status()
            result=response.json()
    except (httpx.HTTPError,ValueError) as exc:
        raise WhopBillingError("Whop checkout creation failed; no payment was confirmed.") from exc
    if not isinstance(result,dict) or not isinstance(result.get("purchase_url"),str) or not result["purchase_url"].startswith(("https://whop.com/checkout/","https://sandbox.whop.com/checkout/")):
        raise WhopBillingError("Whop returned an invalid checkout response.")
    return {"checkout_id":result.get("id"),"purchase_url":result["purchase_url"]}

def verify_webhook(raw_body: bytes, headers: dict[str,str]) -> dict:
    secret=os.getenv("WHOP_WEBHOOK_SECRET","").strip()
    if not secret:
        raise WhopBillingError("Whop webhook verification is not configured.")
    try:
        from whop_sdk.lib.verify_webhook import unwrap
        event=unwrap(raw_body,headers=headers,key=secret)
    except Exception as exc:
        raise WhopBillingError("Whop webhook signature verification failed.") from exc
    if not isinstance(event,dict) or not isinstance(event.get("id"),str) or not isinstance(event.get("type"),str) or not isinstance(event.get("data"),dict):
        raise WhopBillingError("Whop webhook payload is invalid.")
    return event
