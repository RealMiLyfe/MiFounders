import sys
import types
import pytest

from app import whop_billing


def test_whop_checkout_uses_sandbox_and_server_metadata(monkeypatch):
    monkeypatch.delenv("WHOP_API_VERSION_DATE",raising=False)
    monkeypatch.setenv("WHOP_ENVIRONMENT","sandbox")
    monkeypatch.setenv("WHOP_API_KEY","sandbox-secret")
    monkeypatch.setenv("WHOP_ACCOUNT_ID","biz_test_account")
    monkeypatch.setenv("WHOP_WEBHOOK_SECRET","ws_test_secret")
    captured={}
    class Response:
        def raise_for_status(self): pass
        def json(self): return {"id":"ch_test","purchase_url":"https://sandbox.whop.com/checkout/ch_test/"}
    class Client:
        def __init__(self,**kwargs): captured["client_options"]=kwargs
        def __enter__(self): return self
        def __exit__(self,*args): pass
        def post(self,url,headers,json):
            captured.update(url=url,headers=headers,payload=json)
            return Response()
    monkeypatch.setattr(whop_billing.httpx,"Client",Client)
    result=whop_billing.create_checkout(variant_id="plan_test",order_id="order-123",user_id="user-456",
        redirect_url="https://staging.example/billing/return",idempotency_key="checkout-key")
    assert result=={"checkout_id":"ch_test","purchase_url":"https://sandbox.whop.com/checkout/ch_test/"}
    assert captured["url"]=="https://sandbox-api.whop.com/api/v1/checkout_configurations"
    assert captured["headers"]["Idempotency-Key"]=="checkout-key"
    assert captured["headers"]["Api-Version-Date"]=="2026-12-23"
    assert captured["payload"]["metadata"]=={"mifounders_order_id":"order-123","mifounders_user_id":"user-456"}


def test_whop_checkout_fails_closed_without_credentials(monkeypatch):
    monkeypatch.delenv("WHOP_API_KEY",raising=False)
    monkeypatch.delenv("WHOP_ACCOUNT_ID",raising=False)
    with pytest.raises(whop_billing.WhopBillingError):
        whop_billing.create_checkout(variant_id="plan_test",order_id="o",user_id="u",
            redirect_url="https://staging.example/return",idempotency_key="k")


def test_whop_webhook_uses_official_sdk_verifier_with_raw_body(monkeypatch):
    calls={}
    def unwrap(raw,headers,key):
        calls.update(raw=raw,headers=headers,key=key)
        return {"id":"msg_1","type":"payment.succeeded","data":{"id":"pay_1"}}
    root=types.ModuleType("whop_sdk"); root.__path__=[]
    lib=types.ModuleType("whop_sdk.lib"); lib.__path__=[]
    verifier=types.ModuleType("whop_sdk.lib.verify_webhook"); verifier.unwrap=unwrap
    monkeypatch.setitem(sys.modules,"whop_sdk",root)
    monkeypatch.setitem(sys.modules,"whop_sdk.lib",lib)
    monkeypatch.setitem(sys.modules,"whop_sdk.lib.verify_webhook",verifier)
    monkeypatch.setenv("WHOP_WEBHOOK_SECRET","ws_test_secret")
    raw=b'{"exact":"raw bytes"}'; headers={"webhook-id":"msg_1","webhook-timestamp":"1","webhook-signature":"v1,signature"}
    event=whop_billing.verify_webhook(raw,headers)
    assert event["id"]=="msg_1"
    assert calls=={"raw":raw,"headers":headers,"key":"ws_test_secret"}


def test_whop_webhook_rejects_missing_secret(monkeypatch):
    monkeypatch.delenv("WHOP_WEBHOOK_SECRET",raising=False)
    with pytest.raises(whop_billing.WhopBillingError,match="not configured"):
        whop_billing.verify_webhook(b"{}",{})


def test_whop_adapter_refuses_production_even_with_credentials(monkeypatch):
    monkeypatch.setenv("WHOP_ENVIRONMENT","production")
    monkeypatch.setenv("WHOP_API_KEY","production-key")
    monkeypatch.setenv("WHOP_ACCOUNT_ID","biz_production")
    monkeypatch.setenv("WHOP_WEBHOOK_SECRET","ws_production")
    with pytest.raises(whop_billing.WhopBillingError,match="sandbox-only"):
        whop_billing.create_checkout(variant_id="plan_production",order_id="o",user_id="u",
            redirect_url="https://app.example/return",idempotency_key="k")
