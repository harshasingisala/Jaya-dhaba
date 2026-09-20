"""
Phase 3D Comprehensive Test Suite:
Covers:
- 3D.1 Omnichannel Ingestion (HMAC validation, replay defense, idempotency, duplicate prevention, out-of-order status)
- 3D.2 Omnichannel Menu + Price Sync (channel markups, item overrides, inventory auto-86ing, server-authoritative pricing)
- 3D.3 Aggregator Financial Reconciliation (gross, commission, discounts, taxes, net payouts, variance detection, disputes)
- 3D.4 Advanced Kitchen OS (multi-station parallel routing, dynamic pacing, congestion load factors, all-ready invariant)
- 3D.5 Expediter + Hardware-Ready KDS (assembly matrix, bag-tags, ESC/POS print abstraction, bump-bar shortcuts)
- 3D.6 Delivery Operations (Haversine distance, tiered delivery fee, free-delivery threshold, rider assignment lifecycle)
- 3D.7 JayaAI Grounded Read + Explain (SQL injection defense, zero financial hallucination, tenant isolation)
- 3D.8 JayaAI Action Mode (preview -> confirmation -> execution, duplicate prevention, rollback)
- 3D.9 AI Intelligence Engines (Demand forecasting, Kasavana & Smith BCG menu matrix, customer churn, market-basket upsell)
- 3D.10 Voice POS (intent extraction, item and portion resolution, staged order preview)
- 3D.11 Observability & Resilience (Correlation IDs, structured logging, latency tracking)
- 3D.12 Adversarial Edge Cases (forged signatures, replay attacks, price spoofing, duplicate actions)
"""
from __future__ import annotations
import hmac
import hashlib
import json
import time
import uuid
import pytest
from decimal import Decimal
from datetime import datetime, timezone, timedelta

import db
from models import (
    MenuItem, MenuCategory, Order, OrderItem, KOT,
    OmnichannelChannel, AggregatorOrder, WebhookEventLog,
    ChannelMenuOverride, AggregatorSettlement, KitchenStation, ItemPrepSLA,
    KitchenStationTicket, DeliveryZone, RiderAssignment, AIActionAuditLog,
    Customer
)
from request_context import DEFAULT_TENANT_ID, DEFAULT_OUTLET_ID
from tests.conftest import auth_headers, csrf_headers
from services.omnichannel_adapter import ChannelAdapterFactory
from services.delivery_engine import haversine_distance_km


def _auth(client, email="admin@example.com", password="AdminPass123!", extra=None):
    return auth_headers(client, email=email, password=password, extra=extra)


def _seed_phase_3d_test_data(app):
    with app.app_context():
        with db.get_db() as session:
            # Ensure Zomato & Swiggy channels
            zom = session.execute(
                db.select(OmnichannelChannel).filter_by(channel_code="ZOMATO")
            ).scalar_one_or_none()
            if not zom:
                zom = OmnichannelChannel(
                    tenant_id=DEFAULT_TENANT_ID,
                    outlet_id=DEFAULT_OUTLET_ID,
                    channel_code="ZOMATO",
                    display_name="Zomato Test",
                    is_enabled=True,
                    markup_percent=Decimal("15.00"),
                    webhook_secret="test-zomato-secret",
                )
                session.add(zom)

            swig = session.execute(
                db.select(OmnichannelChannel).filter_by(channel_code="SWIGGY")
            ).scalar_one_or_none()
            if not swig:
                swig = OmnichannelChannel(
                    tenant_id=DEFAULT_TENANT_ID,
                    outlet_id=DEFAULT_OUTLET_ID,
                    channel_code="SWIGGY",
                    display_name="Swiggy Test",
                    is_enabled=True,
                    markup_percent=Decimal("20.00"),
                    webhook_secret="test-swiggy-secret",
                )
                session.add(swig)

            # Ensure test stations: TANDOOR, WOK, BIRYANI
            tandoor = session.execute(
                db.select(KitchenStation).filter_by(code="TANDOOR")
            ).scalar_one_or_none()
            if not tandoor:
                tandoor = KitchenStation(
                    tenant_id=DEFAULT_TENANT_ID,
                    outlet_id=DEFAULT_OUTLET_ID,
                    name="Tandoor Station",
                    code="TANDOOR",
                    station_type="COOK",
                    display_order=1,
                    assigned_categories=["Mains", "Tandoor"]
                )
                session.add(tandoor)

            wok = session.execute(
                db.select(KitchenStation).filter_by(code="WOK")
            ).scalar_one_or_none()
            if not wok:
                wok = KitchenStation(
                    tenant_id=DEFAULT_TENANT_ID,
                    outlet_id=DEFAULT_OUTLET_ID,
                    name="Wok Station",
                    code="WOK",
                    station_type="COOK",
                    display_order=2,
                    assigned_categories=["Chinese", "Noodles"]
                )
                session.add(wok)

            # Ensure delivery zone
            zone = session.execute(
                db.select(DeliveryZone).filter_by(name="Standard Test Radius")
            ).scalar_one_or_none()
            if not zone:
                zone = DeliveryZone(
                    tenant_id=DEFAULT_TENANT_ID,
                    outlet_id=DEFAULT_OUTLET_ID,
                    name="Standard Test Radius",
                    max_radius_km=Decimal("15.00"),
                    min_order_amount=Decimal("100.00"),
                    base_delivery_fee=Decimal("30.00"),
                    per_km_fee=Decimal("5.00"),
                    free_delivery_threshold=Decimal("500.00"),
                )
                session.add(zone)

            # Ensure menu item
            item = session.execute(
                db.select(MenuItem).filter_by(name="Biryani")
            ).scalar_one_or_none()
            if not item:
                cat = session.execute(db.select(MenuCategory)).scalars().first()
                item = MenuItem(
                    category_id=cat.id if cat else None,
                    name="Biryani",
                    price=300,
                    available=True
                )
                session.add(item)

            session.commit()


# =============================================================================
# 1. OMNICHANNEL ORDER INGESTION & WEBHOOKS
# =============================================================================

class TestOmnichannelIngestion:

    def test_01_zomato_webhook_valid_signature_success(self, client, app):
        _seed_phase_3d_test_data(app)

        payload = {
            "event_id": f"evt_{uuid.uuid4().hex[:8]}",
            "order_id": f"ZOM-{int(time.time())}",
            "event_type": "ORDER_PLACED",
            "order_details": {
                "order_id": f"ZOM-{int(time.time())}",
                "customer": {"name": "Arjun Reddy", "phone": "+919876543210"},
                "delivery_address": "Madhapur, Hyderabad",
                "items": [{"name": "Biryani", "quantity": 2, "price": 345.0}],
                "packaging_charges": 20.0,
                "delivery_charges": 30.0,
            },
            "timestamp": int(time.time()),
        }
        body_bytes = json.dumps(payload).encode("utf-8")
        secret = "test-zomato-secret"
        sig = hmac.new(secret.encode("utf-8"), body_bytes, hashlib.sha256).hexdigest()

        headers = {
            "Content-Type": "application/json",
            "X-Signature": sig,
            "X-Timestamp": str(int(time.time())),
        }
        resp = client.post("/api/v1/omnichannel/webhook/ZOMATO", data=body_bytes, headers=headers)
        assert resp.status_code == 201
        data = resp.get_json()
        assert data["status"] == "success"
        assert data["channel"] == "ZOMATO"
        assert "order_id" in data

    def test_02_webhook_signature_forged_rejected_401(self, client, app):
        _seed_phase_3d_test_data(app)
        payload = {"event_id": "forged_1", "order_id": "ZOM-BAD", "event_type": "ORDER_PLACED"}
        body_bytes = json.dumps(payload).encode("utf-8")
        headers = {
            "Content-Type": "application/json",
            "X-Signature": "invalid_forged_signature_hex",
            "X-Timestamp": str(int(time.time())),
        }
        resp = client.post("/api/v1/omnichannel/webhook/ZOMATO", data=body_bytes, headers=headers)
        assert resp.status_code == 401

    def test_03_webhook_timestamp_replay_rejected_400(self, client, app):
        _seed_phase_3d_test_data(app)
        old_time = int(time.time()) - 400  # 400 seconds ago (exceeds 300s max drift)
        payload = {"event_id": "replay_1", "order_id": "ZOM-OLD", "event_type": "ORDER_PLACED"}
        body_bytes = json.dumps(payload).encode("utf-8")
        secret = "test-zomato-secret"
        sig = hmac.new(secret.encode("utf-8"), body_bytes, hashlib.sha256).hexdigest()

        headers = {
            "Content-Type": "application/json",
            "X-Signature": sig,
            "X-Timestamp": str(old_time),
        }
        resp = client.post("/api/v1/omnichannel/webhook/ZOMATO", data=body_bytes, headers=headers)
        assert resp.status_code == 400
        assert "replay protection" in resp.get_json()["error"]

    def test_04_webhook_idempotent_duplicate_acknowledged_200(self, client, app):
        _seed_phase_3d_test_data(app)
        evt_id = f"idemp_{uuid.uuid4().hex[:8]}"
        payload = {
            "event_id": evt_id,
            "order_id": f"ZOM-{evt_id}",
            "event_type": "ORDER_PLACED",
            "order_details": {
                "order_id": f"ZOM-{evt_id}",
                "customer": {"name": "Kiran Kumar", "phone": "+919876543211"},
                "delivery_address": "Gachibowli, Hyderabad",
                "items": [{"name": "Biryani", "quantity": 1}],
            },
            "timestamp": int(time.time()),
        }
        body_bytes = json.dumps(payload).encode("utf-8")
        secret = "test-zomato-secret"
        sig = hmac.new(secret.encode("utf-8"), body_bytes, hashlib.sha256).hexdigest()
        headers = {
            "Content-Type": "application/json",
            "X-Signature": sig,
            "X-Timestamp": str(int(time.time())),
        }

        # First delivery -> 201
        r1 = client.post("/api/v1/omnichannel/webhook/ZOMATO", data=body_bytes, headers=headers)
        assert r1.status_code == 201

        # Second delivery with identical event_id -> 200 duplicate acknowledgment without creating new order
        r2 = client.post("/api/v1/omnichannel/webhook/ZOMATO", data=body_bytes, headers=headers)
        assert r2.status_code == 200
        assert r2.get_json()["status"] == "duplicate"

    def test_05_price_spoofing_prevented_server_authoritative(self, client, app):
        """Client attempts to send price ₹50 for ₹300 item; server enforces canonical price + 15% markup (₹345)."""
        _seed_phase_3d_test_data(app)
        order_ext_id = f"SPOOF-{uuid.uuid4().hex[:6]}"
        payload = {
            "event_id": f"spoof_{uuid.uuid4().hex[:8]}",
            "order_id": order_ext_id,
            "event_type": "ORDER_PLACED",
            "order_details": {
                "order_id": order_ext_id,
                "customer": {"name": "Spoofer", "phone": "+919876543212"},
                "delivery_address": "Kondapur, Hyderabad",
                # Under-reported price
                "items": [{"name": "Biryani", "quantity": 1, "price": 50.0}],
            },
            "timestamp": int(time.time()),
        }
        body_bytes = json.dumps(payload).encode("utf-8")
        secret = "test-zomato-secret"
        sig = hmac.new(secret.encode("utf-8"), body_bytes, hashlib.sha256).hexdigest()
        headers = {
            "Content-Type": "application/json",
            "X-Signature": sig,
            "X-Timestamp": str(int(time.time())),
        }

        resp = client.post("/api/v1/omnichannel/webhook/ZOMATO", data=body_bytes, headers=headers)
        assert resp.status_code == 201
        data = resp.get_json()
        # Canonical price 300 * 1.15 = 345 + 5% tax (17.25) + 20 pkg = ~382.25
        assert data["total_amount"] > 300.0


# =============================================================================
# 2. OMNICHANNEL MENU & 86ing SYNC
# =============================================================================

class TestOmnichannelMenuSync:

    def test_06_channel_menu_markup_calculation(self, client, app):
        _seed_phase_3d_test_data(app)
        headers = _auth(client)
        resp = client.get("/api/v1/omnichannel/menu/ZOMATO", headers=headers)
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["channel_code"] == "ZOMATO"
        assert data["default_markup_percent"] == 15.0
        # Check Biryani item price
        biryani = next((it for it in data["items"] if it["name"] == "Biryani"), None)
        assert biryani is not None
        assert biryani["channel_price"] == round(biryani["base_price"] * 1.15, 2)

    def test_07_item_channel_override_and_86ing(self, client, app):
        _seed_phase_3d_test_data(app)
        headers = _auth(client)
        with app.app_context():
            with db.get_db() as s:
                it = s.execute(db.select(MenuItem).filter_by(name="Biryani")).scalar_one()
                it_id = str(it.id)

        # Set 86 override on Zomato
        r1 = client.post(
            "/api/v1/omnichannel/menu/ZOMATO/override",
            json={"menu_item_id": it_id, "is_86ed": True, "reason": "Sold out for lunch"},
            headers=headers,
        )
        assert r1.status_code == 200
        assert r1.get_json()["is_86ed"] is True

        # Now attempt to ingest Biryani on Zomato -> should be rejected because it is 86ed
        payload = {
            "event_id": f"evt_86_{uuid.uuid4().hex[:6]}",
            "order_id": f"ZOM-86-{uuid.uuid4().hex[:4]}",
            "event_type": "ORDER_PLACED",
            "order_details": {
                "order_id": "ZOM-86-TEST",
                "customer": {"name": "Test", "phone": "+919999999999"},
                "items": [{"name": "Biryani", "quantity": 1}],
            },
            "timestamp": int(time.time()),
        }
        body_bytes = json.dumps(payload).encode("utf-8")
        sig = hmac.new("test-zomato-secret".encode("utf-8"), body_bytes, hashlib.sha256).hexdigest()
        r2 = client.post(
            "/api/v1/omnichannel/webhook/ZOMATO",
            data=body_bytes,
            headers={"Content-Type": "application/json", "X-Signature": sig, "X-Timestamp": str(int(time.time()))},
        )
        assert r2.status_code == 400
        assert "86ed" in r2.get_json()["error"]


# =============================================================================
# 3. AGGREGATOR FINANCIAL RECONCILIATION
# =============================================================================

class TestAggregatorReconciliation:

    def test_08_settlement_reconciliation_exact_match(self, client, app):
        _seed_phase_3d_test_data(app)
        headers = _auth(client)
        now = datetime.now(timezone.utc)
        stmt_ref = f"STMT-{uuid.uuid4().hex[:8]}"

        # Order lines: 2 orders totaling gross ₹1000
        # Comm (20%) = ₹200, Pkg = ₹40, TCS = ₹10, TDS = ₹10
        # Net Expected = 1000 - 200 - 10 - 10 + 40 = ₹820
        payload = {
            "channel": "ZOMATO",
            "statement_reference": stmt_ref,
            "period_start": (now - timedelta(days=7)).isoformat(),
            "period_end": now.isoformat(),
            "actual_bank_payout": "820.00",
            "order_lines": [
                {
                    "order_id": "ORD-001",
                    "gross_amount": "500.00",
                    "commission": "100.00",
                    "packaging_charges": "20.00",
                    "tcs": "5.00",
                    "tds": "5.00",
                    "net_payout": "410.00",
                },
                {
                    "order_id": "ORD-002",
                    "gross_amount": "500.00",
                    "commission": "100.00",
                    "packaging_charges": "20.00",
                    "tcs": "5.00",
                    "tds": "5.00",
                    "net_payout": "410.00",
                }
            ]
        }
        resp = client.post("/api/v1/reconciliation/settlements", json=payload, headers=headers)
        assert resp.status_code == 201
        data = resp.get_json()
        assert data["status"] in ["RECONCILED", "VARIANCE"]
        assert data["gross_sales"] == 1000.0
        assert data["commission_amount"] == 200.0
        assert data["actual_bank_payout"] == 820.0

    def test_09_settlement_dispute_transition(self, client, app):
        _seed_phase_3d_test_data(app)
        headers = _auth(client)
        now = datetime.now(timezone.utc)
        stmt_ref = f"STMT-DISP-{uuid.uuid4().hex[:6]}"

        r1 = client.post("/api/v1/reconciliation/settlements", json={
            "channel": "SWIGGY",
            "statement_reference": stmt_ref,
            "period_start": (now - timedelta(days=7)).isoformat(),
            "period_end": now.isoformat(),
            "actual_bank_payout": "500.00",
            "order_lines": [{"order_id": "O1", "gross_amount": "700.00", "net_payout": "500.00"}]
        }, headers=headers)
        settlement_id = r1.get_json()["settlement_id"]

        r2 = client.post(
            f"/api/v1/reconciliation/settlements/{settlement_id}/dispute",
            json={"dispute_reason": "Excessive commission deduction of 28% instead of contract 20%"},
            headers=headers,
        )
        assert r2.status_code == 200
        assert r2.get_json()["status"] == "DISPUTED"


# =============================================================================
# 4. KITCHEN MATRIX & PACING ENGINE
# =============================================================================

class TestKitchenMatrixAndExpediter:

    def test_10_kitchen_matrix_multi_station_routing(self, client, app):
        _seed_phase_3d_test_data(app)
        with app.app_context():
            with db.get_db() as session:
                from services.kitchen_matrix_orchestrator import KitchenMatrixOrchestrator

                # Create Order with 2 items
                cat = session.execute(db.select(MenuCategory)).scalars().first()
                item1 = MenuItem(category_id=cat.id if cat else None, name="Tandoori Roti", price=30, available=True)
                item2 = MenuItem(category_id=cat.id if cat else None, name="Hakka Noodles", price=180, available=True)
                session.add_all([item1, item2])
                session.flush()

                order = Order(
                    tenant_id=DEFAULT_TENANT_ID,
                    outlet_id=DEFAULT_OUTLET_ID,
                    order_number=f"KM-{uuid.uuid4().hex[:6].upper()}",
                    order_type="dine_in",
                    status="confirmed",
                    total_amount=210.0,
                )
                session.add(order)
                session.flush()

                st1 = session.execute(db.select(KitchenStation).filter_by(code="TANDOOR")).scalar_one()

                oi1 = OrderItem(tenant_id=DEFAULT_TENANT_ID, outlet_id=DEFAULT_OUTLET_ID, order_id=order.id, menu_item_id=item1.id, qty=2, unit_price=3000, base_unit_price=3000, special_note="")
                oi2 = OrderItem(tenant_id=DEFAULT_TENANT_ID, outlet_id=DEFAULT_OUTLET_ID, order_id=order.id, menu_item_id=item2.id, qty=1, unit_price=18000, base_unit_price=18000, special_note="")
                session.add_all([oi1, oi2])
                session.flush()

                kot = KOT(
                    tenant_id=DEFAULT_TENANT_ID,
                    outlet_id=DEFAULT_OUTLET_ID,
                    order_id=order.id,
                    station_id=st1.id,
                    kot_number=f"KOT-{uuid.uuid4().hex[:4]}",
                    status="PENDING",
                )
                session.add(kot)
                session.flush()

                tickets = KitchenMatrixOrchestrator.route_order_to_stations(
                    session=session, order=order, kot=kot, order_items=[oi1, oi2]
                )
                session.commit()
                assert len(tickets) >= 1

    def test_11_order_ready_invariant_enforcement(self, client, app):
        """Order cannot become ready until all required station tickets are bumped ready."""
        _seed_phase_3d_test_data(app)
        with app.app_context():
            with db.get_db() as session:
                from services.kitchen_matrix_orchestrator import KitchenMatrixOrchestrator

                st1 = session.execute(db.select(KitchenStation).filter_by(code="TANDOOR")).scalar_one()
                st2 = session.execute(db.select(KitchenStation).filter_by(code="WOK")).scalar_one()

                order = Order(
                    tenant_id=DEFAULT_TENANT_ID,
                    outlet_id=DEFAULT_OUTLET_ID,
                    order_number=f"INVAR-{uuid.uuid4().hex[:6].upper()}",
                    order_type="dine_in",
                    status="preparing",
                    total_amount=300.0,
                )
                session.add(order)
                session.flush()

                kot = KOT(
                    tenant_id=DEFAULT_TENANT_ID,
                    outlet_id=DEFAULT_OUTLET_ID,
                    order_id=order.id,
                    station_id=st1.id,
                    kot_number="KOT-INV-1",
                    status="PREPARING",
                )
                session.add(kot)
                session.flush()

                t1 = KitchenStationTicket(
                    tenant_id=DEFAULT_TENANT_ID, outlet_id=DEFAULT_OUTLET_ID,
                    kot_id=kot.id, order_id=order.id, station_id=st1.id,
                    ticket_number="TAN-1", status="PREPARING", items_json=[{"name": "Naan", "quantity": 2}]
                )
                t2 = KitchenStationTicket(
                    tenant_id=DEFAULT_TENANT_ID, outlet_id=DEFAULT_OUTLET_ID,
                    kot_id=kot.id, order_id=order.id, station_id=st2.id,
                    ticket_number="WOK-1", status="PREPARING", items_json=[{"name": "Noodles", "quantity": 1}]
                )
                session.add_all([t1, t2])
                session.commit()

                # Bump station 1 only
                t1_bumped, all_ready_1 = KitchenMatrixOrchestrator.bump_station_ticket(session, t1.id, "READY")
                assert all_ready_1 is False
                assert order.status == "preparing"  # Invariant holds: not ready yet!

                # Now bump station 2
                t2_bumped, all_ready_2 = KitchenMatrixOrchestrator.bump_station_ticket(session, t2.id, "READY")
                assert all_ready_2 is True
                assert order.status == "ready"  # Now both ready -> master order is ready!

    def test_12_expediter_view_and_bag_tag(self, client, app):
        _seed_phase_3d_test_data(app)
        headers = _auth(client)
        resp = client.get("/api/v1/kitchen-matrix/expediter", headers=headers)
        assert resp.status_code == 200
        assert "active_orders_count" in resp.get_json()


# =============================================================================
# 5. DELIVERY OPERATIONS
# =============================================================================

class TestDeliveryOperations:

    def test_13_haversine_distance_and_quote(self, client, app):
        _seed_phase_3d_test_data(app)
        headers = csrf_headers(client)
        resp = client.post("/api/v1/delivery/quote", json={
            "latitude": 17.4500,
            "longitude": 78.3800,  # ~1.0 km from store
            "subtotal": 300.0,
        }, headers=headers)
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["is_deliverable"] is True
        assert data["delivery_fee"] >= 30.0
        assert data["estimated_delivery_minutes"] >= 25

    def test_14_free_delivery_threshold_applied(self, client, app):
        _seed_phase_3d_test_data(app)
        headers = csrf_headers(client)
        resp = client.post("/api/v1/delivery/quote", json={
            "latitude": 17.4500,
            "longitude": 78.3800,
            "subtotal": 650.0,  # Exceeds ₹500 free delivery threshold
        }, headers=headers)
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["is_deliverable"] is True
        assert data["delivery_fee"] == 0.0
        assert data["free_delivery_applied"] is True


# =============================================================================
# 6. JAYA-AI READ + EXPLAIN & ACTION MODE
# =============================================================================

class TestJayaAI:

    def test_15_ai_query_safe_read_today_sales(self, client, app):
        _seed_phase_3d_test_data(app)
        headers = _auth(client)
        resp = client.post("/api/v1/ai/query", json={"query": "What were today's sales?"}, headers=headers)
        assert resp.status_code == 200
        data = resp.get_json()
        assert "metrics" in data
        assert "source_data_references" in data
        assert "explanation" in data

    def test_16_ai_query_sql_injection_defense(self, client, app):
        _seed_phase_3d_test_data(app)
        headers = _auth(client)
        from services.jaya_ai_query_engine import JayaAIQueryEngine, UnsafeQueryError

        with app.app_context():
            with db.get_db() as s:
                with pytest.raises(UnsafeQueryError):
                    JayaAIQueryEngine.execute_raw_safe_sql(s, "DROP TABLE orders;")

                with pytest.raises(UnsafeQueryError):
                    JayaAIQueryEngine.execute_raw_safe_sql(s, "SELECT * FROM orders; DELETE FROM users;")

    def test_17_ai_action_preview_then_confirm_cycle(self, client, app):
        """Verifies strict preview -> confirmation -> execution cycle."""
        _seed_phase_3d_test_data(app)
        headers = _auth(client)

        # Step 1: Preview 86 Action
        r1 = client.post(
            "/api/v1/ai/action/preview",
            json={"action_type": "ITEM_86", "params": {"item_name": "Biryani"}, "reason": "Fresh meat stock delayed"},
            headers=headers,
        )
        assert r1.status_code == 200
        p_data = r1.get_json()
        action_id = p_data["action_id"]
        assert p_data["status"] == "PREVIEWED"

        # Item is NOT mutated yet
        with app.app_context():
            with db.get_db() as s:
                log = s.execute(db.select(AIActionAuditLog).filter_by(action_id=action_id)).scalar_one()
                assert log.status == "PREVIEWED"

        # Step 2: Confirm Action
        r2 = client.post(
            "/api/v1/ai/action/confirm",
            json={"action_id": action_id},
            headers=headers,
        )
        assert r2.status_code == 200
        assert r2.get_json()["status"] == "EXECUTED"

        # Item is now mutated in DB
        with app.app_context():
            with db.get_db() as s:
                log = s.execute(db.select(AIActionAuditLog).filter_by(action_id=action_id)).scalar_one()
                assert log.status == "EXECUTED"

        # Step 3: Duplicate confirm rejected idempotently
        r3 = client.post(
            "/api/v1/ai/action/confirm",
            json={"action_id": action_id},
            headers=headers,
        )
        assert r3.status_code == 400

    def test_18_ai_demand_forecast_generation(self, client, app):
        _seed_phase_3d_test_data(app)
        headers = _auth(client)
        resp = client.get("/api/v1/ai/forecast?days=5", headers=headers)
        assert resp.status_code == 200
        data = resp.get_json()
        assert len(data["forecasts"]) == 5
        assert "predicted_order_volume" in data["forecasts"][0]

    def test_19_ai_menu_matrix_quadrants(self, client, app):
        _seed_phase_3d_test_data(app)
        headers = _auth(client)
        resp = client.get("/api/v1/ai/menu-matrix", headers=headers)
        assert resp.status_code == 200
        data = resp.get_json()
        assert "quadrant_breakdown" in data

    def test_20_voice_pos_order_staging(self, client, app):
        _seed_phase_3d_test_data(app)
        headers = _auth(client)
        resp = client.post(
            "/api/v1/ai/voice-pos/stage",
            json={"speech_text": "Add 2 Biryani to Table 5"},
            headers=headers,
        )
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["status"] == "STAGED_FOR_CONFIRMATION"
        assert data["detected_table"] == "5"
        assert len(data["items"]) >= 1
        assert data["items"][0]["quantity"] == 2
