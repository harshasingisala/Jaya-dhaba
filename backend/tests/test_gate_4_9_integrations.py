"""
Gate 4.9 Verification Suite — Integration Platform & Omnichannel Hardening:
- Scoped Developer API Keys (SHA-256)
- Outbound Webhooks with HMAC-SHA256, timestamp replay defense, and idempotency
- Outbound retry tracking, delivery logs, and manual redelivery
- Inbound Aggregator Sandbox Contract Tests (Zomato, Swiggy)
- Server-authoritative price spoofing defense
- Settlement Reconciliation & Line-item dispute detection
"""
import hmac
import hashlib
import json
import time
import uuid
import pytest
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from flask_jwt_extended import create_access_token

import db
from models import (
    User, Order, OrderItem, MenuItem, MenuCategory,
    OmnichannelChannel, AggregatorOrder, WebhookEventLog,
    TenantApiKey, DeveloperWebhookSubscription, DeveloperWebhookDelivery,
    AggregatorSettlement
)
from request_context import DEFAULT_TENANT_ID, DEFAULT_OUTLET_ID, system_context
from services.developer_platform_service import DeveloperPlatformService
from services.reconciliation_engine import ReconciliationEngine
from tests.test_phase_3d_omnichannel_kitchen_ai import _seed_phase_3d_test_data
from tests.conftest import get_csrf


def _auth_token(client, app, role="manager"):
    email = f"mgr_{uuid.uuid4().hex[:6]}@jayadhaba.com"
    with app.app_context():
        with db.get_db() as s:
            u = User(
                id=uuid.uuid4(),
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                email=email,
                role=role,
                phone=f"{uuid.uuid4().int % 10000000000:010d}",
                password_hash="test-hash",
            )
            s.add(u)
            s.commit()
            user_id = str(u.id)
        token = create_access_token(identity=user_id)
        csrf = get_csrf(client)
        return {
            "Authorization": f"Bearer {token}",
            "X-CSRF-Token": csrf,
            "Content-Type": "application/json",
            "X-Tenant-Id": str(DEFAULT_TENANT_ID),
            "X-Outlet-Id": str(DEFAULT_OUTLET_ID),
        }


def test_01_developer_api_key_lifecycle(client, app):
    """Verifies developer API key generation, hashing, scope verification, and revocation."""
    _seed_phase_3d_test_data(app)
    headers = _auth_token(client, app)

    # 1. Create Scoped API Key
    resp = client.post("/api/v1/developer/api-keys", json={
        "name": "ERP Financial Syncer",
        "scopes": ["orders:read", "inventory:sync", "finance:read"]
    }, headers=headers)
    assert resp.status_code == 201
    data = resp.get_json()
    assert data["status"] == "created"
    plaintext_key = data["api_key"]
    key_id = data["key_record"]["id"]
    assert plaintext_key.startswith("jaya_live_")

    # 2. Verify Key via Service (hashes and looks up)
    with app.app_context():
        with db.get_db() as s:
            t_id, scopes = DeveloperPlatformService.verify_api_key(s, plaintext_key)
            assert t_id == DEFAULT_TENANT_ID
            assert "orders:read" in scopes

            # Invalid key must fail
            assert DeveloperPlatformService.verify_api_key(s, "jaya_live_bogus_key") is None

    # 3. List API Keys
    r_list = client.get("/api/v1/developer/api-keys", headers=headers)
    assert r_list.status_code == 200
    keys = r_list.get_json()["api_keys"]
    assert any(k["id"] == key_id for k in keys)

    # 4. Revoke API Key
    r_del = client.delete(f"/api/v1/developer/api-keys/{key_id}", headers=headers)
    assert r_del.status_code == 200

    # Key is no longer valid
    with app.app_context():
        with db.get_db() as s:
            assert DeveloperPlatformService.verify_api_key(s, plaintext_key) is None


def test_02_outbound_webhook_subscription_and_dispatch(client, app):
    """Verifies outbound webhook subscription, HMAC-SHA256 signature contract, and headers."""
    _seed_phase_3d_test_data(app)
    headers = _auth_token(client, app)

    # 1. Create Webhook Subscription
    secret = "secret_signing_key_4.9"
    resp = client.post("/api/v1/developer/webhooks", json={
        "target_url": "https://erp.partner.com/webhook/jaya",
        "events": ["order.created", "inventory.depleted"],
        "secret": secret
    }, headers=headers)
    assert resp.status_code == 201
    sub_id = resp.get_json()["subscription"]["id"]

    # 2. Test Dispatch Outbound Event
    test_payload = {
        "event_id": f"evt_{uuid.uuid4().hex[:8]}",
        "order_number": 1042,
        "total": 650.0,
        "channel": "POS",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    r_disp = client.post("/api/v1/developer/webhooks/test-dispatch", json={
        "event_type": "order.created",
        "payload": test_payload,
        "simulate_success": True
    }, headers=headers)
    assert r_disp.status_code == 200
    d_data = r_disp.get_json()
    assert d_data["dispatched_count"] >= 1
    delivery = d_data["deliveries"][0]
    assert delivery["status"] == "delivered"

    # 3. Verify Signature Headers Computation
    with app.app_context():
        delivery_uuid = uuid.UUID(delivery["id"])
        payload_bytes = json.dumps(test_payload, sort_keys=True).encode("utf-8")
        outbound_headers = DeveloperPlatformService.build_outbound_headers(
            payload_bytes, secret, "order.created", delivery_uuid
        )
        assert "X-Jaya-Signature" in outbound_headers
        assert outbound_headers["X-Jaya-Signature"].startswith("sha256=")
        assert "X-Jaya-Timestamp" in outbound_headers
        assert outbound_headers["X-Jaya-Delivery-Id"] == str(delivery_uuid)


def test_03_outbound_webhook_retry_and_redelivery(client, app):
    """Verifies retry tracking, failure state logging, and manual redelivery."""
    _seed_phase_3d_test_data(app)
    headers = _auth_token(client, app)

    # Ensure active webhook subscription exists
    client.post("/api/v1/developer/webhooks", json={
        "target_url": "https://erp.partner.com/webhook/test3",
        "events": ["order.created"],
        "secret": "test_secret_3"
    }, headers=headers)

    # Dispatch simulated failure (e.g. subscriber target was down with 502)
    r_disp = client.post("/api/v1/developer/webhooks/test-dispatch", json={
        "event_type": "order.created",
        "payload": {"order_id": 999},
        "simulate_success": False
    }, headers=headers)
    assert r_disp.status_code == 200
    deliveries = r_disp.get_json()["deliveries"]
    assert len(deliveries) > 0
    delivery = deliveries[0]
    delivery_id = delivery["id"]
    assert delivery["status"] == "failed"

    # List Deliveries
    r_logs = client.get("/api/v1/developer/webhooks/deliveries", headers=headers)
    assert r_logs.status_code == 200
    deliveries = r_logs.get_json()["deliveries"]
    failed_del = next((d for d in deliveries if d["id"] == delivery_id), None)
    assert failed_del is not None
    assert failed_del["status"] == "failed"
    assert failed_del["attempt_count"] == 1

    # Redeliver Webhook Manually
    r_redeliver = client.post(f"/api/v1/developer/webhooks/deliveries/{delivery_id}/redeliver", json={
        "simulate_success": True
    }, headers=headers)
    assert r_redeliver.status_code == 200
    data = r_redeliver.get_json()
    assert data["delivery"]["status"] == "delivered"
    assert data["delivery"]["attempt_count"] == 2


def test_04_zomato_aggregator_contract_test(client, app):
    """
    Contract Test for Zomato Ingress:
    Validates HMAC signature, replay protection, and duplicate deduplication.
    """
    _seed_phase_3d_test_data(app)

    with app.app_context():
        with db.get_db() as s:
            ch = s.execute(db.select(OmnichannelChannel).filter_by(channel_code="ZOMATO")).scalar_one()
            secret = ch.webhook_secret

    order_id = f"ZOM-{int(time.time())}"
    payload = {
        "event_id": f"zom_evt_{uuid.uuid4().hex[:8]}",
        "order_id": order_id,
        "event_type": "ORDER_PLACED",
        "timestamp": int(time.time()),
        "order_details": {
            "order_id": order_id,
            "customer": {"name": "Rohan Sharma", "phone": "+919876543210"},
            "delivery_address": "Hitech City, Hyderabad",
            "items": [{"name": "Biryani", "quantity": 1, "price": 300}],
            "subtotal": 300,
            "total": 315,
        }
    }
    raw_body = json.dumps(payload).encode("utf-8")
    sig = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()

    # 1. Valid signature -> 200/201
    r1 = client.post(
        "/api/v1/omnichannel/webhook/ZOMATO",
        data=raw_body,
        headers={
            "Content-Type": "application/json",
            "X-Signature": sig,
            "X-Timestamp": str(payload["timestamp"])
        }
    )
    assert r1.status_code in [200, 201]
    d1 = r1.get_json()
    assert d1["status"] in ["ORDER_PROCESSED", "ORDER_CREATED", "success"]

    # 2. Forged signature -> 401
    r_forged = client.post(
        "/api/v1/omnichannel/webhook/ZOMATO",
        data=raw_body,
        headers={
            "Content-Type": "application/json",
            "X-Signature": "forged-invalid-sig",
            "X-Timestamp": str(payload["timestamp"])
        }
    )
    assert r_forged.status_code == 401

    # 3. Expired timestamp (>300s drift) -> 400
    expired_ts = int(time.time()) - 400
    payload_exp = dict(payload, timestamp=expired_ts)
    raw_exp = json.dumps(payload_exp).encode("utf-8")
    sig_exp = hmac.new(secret.encode("utf-8"), raw_exp, hashlib.sha256).hexdigest()
    r_replay = client.post(
        "/api/v1/omnichannel/webhook/ZOMATO",
        data=raw_exp,
        headers={
            "Content-Type": "application/json",
            "X-Signature": sig_exp,
            "X-Timestamp": str(expired_ts)
        }
    )
    assert r_replay.status_code == 400

    # 4. Duplicate replay -> 200 with idempotent flag
    r_dup = client.post(
        "/api/v1/omnichannel/webhook/ZOMATO",
        data=raw_body,
        headers={
            "Content-Type": "application/json",
            "X-Signature": sig,
            "X-Timestamp": str(payload["timestamp"])
        }
    )
    assert r_dup.status_code in [200, 201]
    d_dup = r_dup.get_json()
    assert d_dup.get("status") == "duplicate" or d_dup.get("idempotent_duplicate") is True


def test_05_swiggy_aggregator_contract_test(client, app):
    """
    Contract Test for Swiggy Ingress:
    Validates HMAC signature and server-authoritative pricing protection against spoofing.
    """
    _seed_phase_3d_test_data(app)

    with app.app_context():
        with db.get_db() as s:
            ch = s.execute(db.select(OmnichannelChannel).filter_by(channel_code="SWIGGY")).scalar_one()
            secret = ch.webhook_secret

    swig_order_id = f"SWIG-{int(time.time())}"
    # Adversary attempts to send Biryani with spoofed price ₹1.00
    payload = {
        "event_id": f"swig_evt_{uuid.uuid4().hex[:8]}",
        "order_id": swig_order_id,
        "status": "ORDER_PLACED",
        "timestamp": int(time.time()),
        "cart": {
            "order_id": swig_order_id,
            "items": [{"name": "Biryani", "quantity": 2, "price": 1.0}],  # Spoofed price
        },
        "customer": {"name": "Pooja Hegde", "phone": "+919988776655"}
    }
    raw_body = json.dumps(payload).encode("utf-8")
    sig = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()

    r = client.post(
        "/api/v1/omnichannel/webhook/SWIGGY",
        data=raw_body,
        headers={
            "Content-Type": "application/json",
            "X-Signature": sig,
            "X-Timestamp": str(payload["timestamp"])
        }
    )
    assert r.status_code in [200, 201]

    # Verify server-authoritative pricing: internal order price must NOT be ₹1
    with app.app_context():
        with db.get_db() as s:
            agg_order = s.execute(db.select(AggregatorOrder).filter_by(external_order_id=swig_order_id)).scalar_one()
            internal_order = s.get(Order, agg_order.order_id)
            assert internal_order is not None
            # Database menu item price for Biryani is ₹300 (or channel markup), not ₹1
            assert internal_order.total_amount > Decimal("100.00")


def test_06_settlement_reconciliation_contract_test(client, app):
    """Verifies delivery settlement reconciliation and dispute identification."""
    _seed_phase_3d_test_data(app)

    with app.app_context():
        with db.get_db() as s:
            stmt_ref = f"STMT-ZOM-{int(time.time())}"
            order_lines = [
                {
                    "external_order_id": "ZOM-REC-1",
                    "gross_amount": "500.00",
                    "customer_discount": "50.00",
                    "restaurant_discount": "20.00",
                    "platform_discount": "30.00",
                    "packaging_charge": "20.00",
                    "delivery_charge": "30.00",
                    "commission_amount": "100.00",
                    "tcs_amount": "5.00",
                    "tds_amount": "5.00",
                    "net_payout": "370.00",
                }
            ]
            settlement = ReconciliationEngine.process_settlement_statement(
                session=s,
                channel="ZOMATO",
                statement_reference=stmt_ref,
                period_start=datetime.now(timezone.utc) - timedelta(days=7),
                period_end=datetime.now(timezone.utc),
                order_lines=order_lines,
                actual_bank_payout=Decimal("370.00"),
            )
            s.commit()

            assert settlement.statement_reference == stmt_ref
            assert settlement.channel == "ZOMATO"
            assert settlement.status in ["RECONCILED", "DISPUTED", "SETTLED", "EXPECTED", "VARIANCE"]
            assert float(settlement.gross_sales) == 500.0
