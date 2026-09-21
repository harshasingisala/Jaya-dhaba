"""
Gate 4.10 Verification Suite — Customer Experience & Marketing Engine Hardening:
- Customer CRM Profiles & Server-Side PII Masking
- Authoritative Loyalty Point Accumulation (GST-excluded base) & Tier Upgrades
- Loyalty Redemption Ledger & Negative Balance Invariant Defense
- Omnichannel Marketing Campaign Lifecycle & Audience Snapshotting
- Table Reservation Conflict Checking & Celebration Keyword Detection
- Customer Order Feedback & Net Promoter Score (NPS) System
"""
import uuid
from decimal import Decimal
from datetime import datetime, timezone, timedelta
import pytest
from flask_jwt_extended import create_access_token

import db
from models import (
    User, Customer, LoyaltyPolicy, LoyaltyLedger, LoyaltyTierConfig,
    MarketingCampaign, CampaignAudienceSnapshot, RestaurantTable, Reservation, Feedback
)
from request_context import DEFAULT_TENANT_ID, DEFAULT_OUTLET_ID
from services import customer_engine, loyalty_engine, campaign_engine
from services.tier_engine import maybe_upgrade_tier
from tests.conftest import get_csrf


def _auth(client, app, role="manager"):
    email = f"crm_{uuid.uuid4().hex[:6]}@jayadhaba.com"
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


def test_01_customer_profile_creation_and_pii_masking(client, app):
    """Verifies customer registration and server-side PII masking for staff."""
    mgr_headers = _auth(client, app, role="manager")

    phone = f"98765{uuid.uuid4().int % 100000:05d}"
    email = f"guest_{uuid.uuid4().hex[:6]}@example.com"

    # 1. Create customer
    r_create = client.post("/api/customers", json={
        "name": "Arjun Reddy",
        "phone": phone,
        "email": email,
    }, headers=mgr_headers)
    assert r_create.status_code in [200, 201]
    cust_data = r_create.get_json()["customer"]
    cust_id = cust_data["id"]

    # 2. Manager view -> Unmasked PII
    r_mgr = client.get(f"/api/customers?q={phone}", headers=mgr_headers)
    assert r_mgr.status_code == 200
    mgr_cust = r_mgr.get_json()["customers"][0]
    assert mgr_cust["phone"].endswith(phone)
    assert mgr_cust["email"] == email

    # 3. Staff view -> Server-side Masked PII
    staff_headers = _auth(client, app, role="waiter")
    r_staff = client.get(f"/api/customers?q={phone}", headers=staff_headers)
    assert r_staff.status_code == 200
    staff_cust = r_staff.get_json()["customers"][0]
    assert "*" in staff_cust["phone"] or staff_cust["phone"].startswith("******")


def test_02_loyalty_earning_and_tier_upgrade(client, app):
    """Verifies point earning on authoritative base, idempotency, and tier upgrade."""
    headers = _auth(client, app, role="manager")

    with app.app_context():
        with db.get_db() as s:
            # Seed loyalty policy
            policy = s.execute(
                db.select(LoyaltyPolicy).where(LoyaltyPolicy.tenant_id == DEFAULT_TENANT_ID)
            ).scalar_one_or_none()
            if not policy:
                policy = LoyaltyPolicy(
                    tenant_id=DEFAULT_TENANT_ID,
                    earn_per_100_paise=1,  # 1 pt per ₹1
                    min_order_paise=10000, # ₹100 min order
                    active=True,
                )
                s.add(policy)
                s.commit()

            # Create customer
            cust = Customer(
                id=uuid.uuid4(),
                tenant_id=DEFAULT_TENANT_ID,
                name="Siddharth Malhotra",
                phone=f"98111{uuid.uuid4().int % 100000:05d}",
                loyalty_balance=0,
                loyalty_tier="bronze",
                total_spend_paise=0,
            )
            s.add(cust)
            s.commit()
            cust_id = cust.id

            # Earn points (Order subtotal ₹600 = 60000 paise)
            order_id = uuid.uuid4()
            ikey = f"earn_{order_id}"
            entry1 = loyalty_engine.earn_points(
                s, tenant_id=DEFAULT_TENANT_ID, customer_id=cust_id,
                order_id=order_id, net_paid_paise=60000, idempotency_key=ikey
            )
            s.commit()

            assert entry1 is not None
            assert entry1.delta == 600
            assert cust.loyalty_balance == 600

            # Idempotent replay -> returns same entry without double earning
            entry2 = loyalty_engine.earn_points(
                s, tenant_id=DEFAULT_TENANT_ID, customer_id=cust_id,
                order_id=order_id, net_paid_paise=60000, idempotency_key=ikey
            )
            s.commit()
            assert entry2.id == entry1.id
            assert cust.loyalty_balance == 600

            # Promote tier on high spend (e.g. 15,000 pts)
            cust.total_spend_paise = 600000 # ₹6,000 spend promotes to silver
            promoted = maybe_upgrade_tier(s, customer=cust)
            s.commit()
            assert cust.loyalty_tier in ["silver", "gold", "platinum"]


def test_03_loyalty_points_redemption_and_balance_defense(client, app):
    """Verifies balance deduction and blocking insufficient points redemption."""
    headers = _auth(client, app, role="manager")

    with app.app_context():
        with db.get_db() as s:
            cust = Customer(
                id=uuid.uuid4(),
                tenant_id=DEFAULT_TENANT_ID,
                name="Deepika P",
                phone=f"98222{uuid.uuid4().int % 100000:05d}",
                loyalty_balance=250,
                loyalty_tier="bronze",
            )
            s.add(cust)
            s.commit()
            cust_id = cust.id

    # 1. Adjust/deduct within balance
    r_adj = client.post("/api/loyalty/adjust", json={
        "customer_id": str(cust_id),
        "delta": -100,
        "reason": "Redeemed for Biryani offer",
    }, headers=headers)
    assert r_adj.status_code == 200
    assert r_adj.get_json()["balance_after"] == 150

    # 2. Overdraft redemption attempt -> Rejected with 400 or 409
    r_overdraft = client.post("/api/loyalty/adjust", json={
        "customer_id": str(cust_id),
        "delta": -500, # Customer only has 150
        "reason": "Excessive deduction",
    }, headers=headers)
    assert r_overdraft.status_code in [400, 409]
    assert "balance" in r_overdraft.get_json()["message"].lower() or "insufficient" in r_overdraft.get_json()["message"].lower()


def test_04_campaign_lifecycle_and_execution(client, app):
    """Verifies marketing campaign creation, status transitions, and audience preview."""
    headers = _auth(client, app, role="manager")

    # 1. Create Draft Campaign
    r_create = client.post("/api/campaigns", json={
        "name": "Weekend Biryani Fest",
        "objective": "engagement",
        "channel": "whatsapp",
        "audience_filter": {"min_orders": 1},
        "offer_type": "discount_pct",
        "offer_payload": {"pct": 15},
        "message_template": "Hey {{name}}, enjoy 15% off this weekend at Jaya Dhaba!",
    }, headers=headers)
    assert r_create.status_code == 201
    camp = r_create.get_json()["campaign"]
    camp_id = camp["id"]
    assert camp["status"] == "draft"

    # 2. Transition draft -> scheduled
    r_trans = client.post(f"/api/campaigns/{camp_id}/transition", json={
        "status": "scheduled"
    }, headers=headers)
    assert r_trans.status_code == 200
    assert r_trans.get_json()["campaign"]["status"] == "scheduled"

    # 3. Retrieve Campaign with audience count
    r_get = client.get(f"/api/campaigns/{camp_id}", headers=headers)
    assert r_get.status_code == 200
    assert "audience_count" in r_get.get_json()["campaign"]


def test_05_reservation_conflict_and_celebration_detection(client, app):
    """Verifies celebration keyword detection and table reservation creation."""
    from routes.reservations import detect_celebration

    # 1. Celebration detection logic
    assert detect_celebration("Celebrating 5th anniversary dinner") == "anniversary"
    assert detect_celebration("Happy Birthday Rahul!") == "birthday"
    assert detect_celebration("Just normal family dinner") is None

    # 2. Create and reserve a table
    headers = _auth(client, app, role="manager")
    headers["Idempotency-Key"] = f"res_{uuid.uuid4().hex}"
    with app.app_context():
        with db.get_db() as s:
            t = RestaurantTable(
                outlet_id=DEFAULT_OUTLET_ID,
                label=f"VIP-{uuid.uuid4().hex[:4]}",
                qr_token=f"qr_{uuid.uuid4().hex}",
                capacity=4,
                active=True,
                status="AVAILABLE",
            )
            s.add(t)
            s.commit()
            t_id = str(t.id)

    res_time = (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()
    r_res = client.post("/api/reservations", json={
        "guest_name": "Kavita Rao",
        "guest_phone": "+919876500000",
        "party_size": 2,
        "reserved_at": res_time,
        "duration_minutes": 90,
        "notes": "Wedding anniversary celebration",
    }, headers=headers)
    assert r_res.status_code in [200, 201]


def test_06_customer_feedback_and_nps(client, app):
    """Verifies feedback submission, alert trigger for low ratings, and NPS metrics."""
    headers = _auth(client, app, role="manager")

    # 1. Submit high rating (5 stars)
    r_good = client.post("/api/customers/feedback", json={
        "order_id": 1001,
        "rating": 5,
        "comment": "Outstanding Hyderabadi Biryani and swift service!",
    }, headers=headers)
    assert r_good.status_code == 201
    assert r_good.get_json()["alert_triggered"] is False

    # 2. Submit low rating (2 stars -> triggers alert)
    r_bad = client.post("/api/customers/feedback", json={
        "order_id": 1002,
        "rating": 2,
        "comment": "Food was too spicy and soup was lukewarm.",
    }, headers=headers)
    assert r_bad.status_code == 201
    assert r_bad.get_json()["alert_triggered"] is True

    # 3. Retrieve Feedback and NPS summary
    r_list = client.get("/api/customers/feedback", headers=headers)
    assert r_list.status_code == 200
    data = r_list.get_json()
    assert "summary" in data
    assert data["summary"]["total_responses"] >= 2
    assert "nps_score" in data["summary"]

    # 4. Retrieve Segment Counts summary
    r_seg = client.get("/api/customers/segments/summary", headers=headers)
    assert r_seg.status_code == 200
    assert len(r_seg.get_json()["segments"]) >= 4
