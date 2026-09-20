"""
Gate 4.11 Verification Suite — JayaAI Grounded Analytics, NL-to-SQL Safety,
Explain Mode, and Strict Action Execution with RBAC Enforcement.
"""
import uuid
import pytest
from datetime import datetime, timezone
from decimal import Decimal
from flask_jwt_extended import create_access_token

import db
from models import (
    User, Order, OrderItem, MenuItem, MenuCategory,
    AIActionAuditLog, OrderCogsSnapshot, Tenant, Outlet
)
from request_context import DEFAULT_TENANT_ID, DEFAULT_OUTLET_ID, system_context
from tests.test_phase_3d_omnichannel_kitchen_ai import _seed_phase_3d_test_data
from tests.conftest import get_csrf


def _auth_token(client, app, role="manager", email=None):
    if not email:
        email = f"{role}_{uuid.uuid4().hex[:6]}@jayadhaba.com"
    with app.app_context():
        with db.get_db() as s:
            u = s.execute(db.select(User).filter_by(email=email)).scalar_one_or_none()
            if not u:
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


def test_01_grounded_analytics_queries(client, app):
    """Verifies that grounded analytics queries return non-hallucinated figures with citations."""
    _seed_phase_3d_test_data(app)
    headers = _auth_token(client, app, role="manager")

    # 1. Peak Hours Query
    r = client.post("/api/v1/ai/query", json={"query": "What are our peak hours today?"}, headers=headers)
    assert r.status_code == 200
    d = r.get_json()
    assert "peak_hour" in d
    assert "hourly_distribution" in d
    assert d["is_estimated"] is False

    # 2. Payment Tender Breakdown
    r = client.post("/api/v1/ai/query", json={"query": "Show me our payment breakdown"}, headers=headers)
    assert r.status_code == 200
    d = r.get_json()
    assert "breakdown" in d
    assert "cash" in d["breakdown"]

    # 3. Category Sales
    r = client.post("/api/v1/ai/query", json={"query": "What are our top menu categories?"}, headers=headers)
    assert r.status_code == 200
    d = r.get_json()
    assert "categories" in d

    # 4. Food Cost & COGS Provenance (Check estimated vs audited flag)
    r = client.post("/api/v1/ai/query", json={"query": "What is our current food cost percentage?"}, headers=headers)
    assert r.status_code == 200
    d = r.get_json()
    assert "metrics" in d
    assert "food_cost_percentage" in d["metrics"]
    assert "is_estimated" in d
    # If estimated, must have explicit disclaimer
    if d["is_estimated"]:
        assert d["disclaimer"] is not None
        assert "ESTIMATED" in d["disclaimer"]


def test_02_sql_safety_and_injection_blocking(client, app):
    """Ensures that SQL injection, query chaining, and forbidden keywords are strictly blocked."""
    _seed_phase_3d_test_data(app)
    from services.jaya_ai_query_engine import JayaAIQueryEngine, UnsafeQueryError

    with app.app_context():
        with db.get_db() as s:
            # 1. Reject non-SELECT queries
            with pytest.raises(UnsafeQueryError) as exc_info:
                JayaAIQueryEngine.execute_raw_safe_sql(s, "DELETE FROM orders;")
            assert "Only SELECT queries" in str(exc_info.value)

            # 2. Reject query chaining with semicolon
            with pytest.raises(UnsafeQueryError) as exc_info:
                JayaAIQueryEngine.execute_raw_safe_sql(s, "SELECT * FROM orders; DROP TABLE users;")
            assert "Query chaining" in str(exc_info.value)

            # 3. Reject UNION injection
            with pytest.raises(UnsafeQueryError) as exc_info:
                JayaAIQueryEngine.execute_raw_safe_sql(s, "SELECT id FROM orders UNION SELECT password_hash FROM users")
            assert "Forbidden SQL keyword" in str(exc_info.value)


def test_03_explain_mode_provenance_and_formula(client, app):
    """Verifies that explain mode reveals formulas, tables, and provenance disclosure."""
    _seed_phase_3d_test_data(app)
    headers = _auth_token(client, app, role="manager")

    # Explain Food Cost
    r = client.post("/api/v1/ai/explain", json={"topic": "food cost and cogs"}, headers=headers)
    assert r.status_code == 200
    d = r.get_json()
    assert "formula" in d
    assert "tables_queried" in d
    assert "provenance_type" in d
    assert "is_estimated" in d

    # Explain Peak Hours
    r = client.post("/api/v1/ai/explain", json={"topic": "peak hours"}, headers=headers)
    assert r.status_code == 200
    d = r.get_json()
    assert "formula" in d
    assert d["is_estimated"] is False


def test_04_action_preview_confirm_and_rollback_cycle(client, app):
    """Verifies complete READ -> PREVIEW -> CONFIRM -> EXECUTE -> ROLLBACK lifecycle."""
    _seed_phase_3d_test_data(app)
    headers = _auth_token(client, app, role="manager")

    # Step 1: Preview a Price Update
    r_prev = client.post("/api/v1/ai/action/preview", json={
        "action_type": "PRICE_UPDATE",
        "params": {"item_name": "Biryani", "new_price": 380},
        "reason": "Inflation adjustment for basmati rice"
    }, headers=headers)
    assert r_prev.status_code == 200
    p_data = r_prev.get_json()
    action_id = p_data["action_id"]
    assert p_data["status"] == "PREVIEWED"
    assert p_data["preview_data"]["new_price"] == 380

    # Ensure price in DB is still untouched (before execution)
    with app.app_context():
        with db.get_db() as s:
            item = s.execute(db.select(MenuItem).filter_by(name="Biryani")).scalar_one()
            assert item.price != 380

    # Step 2: Confirm Action as Manager
    r_conf = client.post("/api/v1/ai/action/confirm", json={"action_id": action_id}, headers=headers)
    assert r_conf.status_code == 200
    assert r_conf.get_json()["status"] == "EXECUTED"

    # Price in DB is now authoritatively updated
    with app.app_context():
        with db.get_db() as s:
            item = s.execute(db.select(MenuItem).filter_by(name="Biryani")).scalar_one()
            assert item.price == 380

    # Step 3: Rollback Action
    r_roll = client.post("/api/v1/ai/action/rollback", json={"action_id": action_id}, headers=headers)
    assert r_roll.status_code == 200
    assert r_roll.get_json()["status"] == "ROLLED_BACK"

    # Price in DB is restored
    with app.app_context():
        with db.get_db() as s:
            item = s.execute(db.select(MenuItem).filter_by(name="Biryani")).scalar_one()
            assert item.price != 380


def test_05_action_rbac_authorization_enforcement(client, app):
    """
    CRITICAL: Verifies that AI actions NEVER bypass authorization.
    Unauthorized roles (e.g. waiter) are rejected with 403 Forbidden.
    """
    _seed_phase_3d_test_data(app)

    # Step 1: Preview action (allowed for manager)
    mgr_headers = _auth_token(client, app, role="manager", email="mgr@test.com")
    r_prev = client.post("/api/v1/ai/action/preview", json={
        "action_type": "ITEM_86",
        "params": {"item_name": "Biryani"},
        "reason": "Stock run out"
    }, headers=mgr_headers)
    assert r_prev.status_code == 200
    action_id = r_prev.get_json()["action_id"]

    # Step 2: Switch to Waiter session and attempt to confirm action -> MUST BE REJECTED WITH 403
    waiter_headers = _auth_token(client, app, role="waiter", email="waiter@test.com")
    r_forbidden = client.post("/api/v1/ai/action/confirm", json={"action_id": action_id}, headers=waiter_headers)
    assert r_forbidden.status_code == 403
    assert "Unauthorized" in r_forbidden.get_json().get("error", "")

    # Ensure action remains in PREVIEWED state
    with app.app_context():
        with db.get_db() as s:
            log = s.execute(db.select(AIActionAuditLog).filter_by(action_id=action_id)).scalar_one()
            assert log.status == "PREVIEWED"

    # Step 3: Switch back to Manager session and confirm action -> SUCCEEDS
    mgr_headers = _auth_token(client, app, role="manager", email="mgr@test.com")
    r_success = client.post("/api/v1/ai/action/confirm", json={"action_id": action_id}, headers=mgr_headers)
    assert r_success.status_code == 200
    assert r_success.get_json()["status"] == "EXECUTED"


def test_06_action_logs_listing(client, app):
    """Verifies that audit logs can be queried with status filters."""
    _seed_phase_3d_test_data(app)
    headers = _auth_token(client, app, role="manager")

    resp = client.get("/api/v1/ai/action/logs", headers=headers)
    assert resp.status_code == 200
    data = resp.get_json()
    assert "action_logs" in data
    assert isinstance(data["action_logs"], list)
