"""
test_gate_5_0_prompt_and_escalation.py — Phase 5.0 Verification Suite.

Validates:
1. Jaya system prompt formatting and context grounding
2. [[STAFF_ALERT]] marker detection and stripping logic
3. Staff notification lifecycle, database persistence, and operational alerts integration
4. Escalation resolution and management
"""

import pytest
from services.jaya_prompt import (
    build_jaya_prompt,
    strip_alert_marker,
    STAFF_ALERT_MARKER,
    JAYA_SYSTEM_PROMPT_TEMPLATE,
)
from services.chat_escalation_service import (
    notify_staff,
    list_escalations,
    resolve_escalation,
)
from database import get_db
from models import CustomerEscalation, DEFAULT_TENANT_ID, DEFAULT_OUTLET_ID


def test_01_build_jaya_prompt_formatting():
    sample_menu = "• Chicken Biryani (₹280) - Hyderabadi dum biryani\n• Paneer Butter Masala (₹220)"
    sample_order = "2x Chicken Biryani, 1x Thums Up — not yet confirmed"
    sample_info = "Jaya Dhaba, East Marredpally, Secunderabad. Open 11am-11pm. Phone: +91 73861 85823."

    prompt = build_jaya_prompt(
        menu=sample_menu,
        order_state=sample_order,
        restaurant_info=sample_info,
    )

    assert sample_menu in prompt
    assert sample_order in prompt
    assert sample_info in prompt
    assert "You are Jaya" in prompt
    assert "East Marredpally, Secunderabad" in prompt
    assert "[[STAFF_ALERT]]" in prompt
    assert "+91 73861 85823" in prompt


def test_02_strip_alert_marker_logic():
    # Test case 1: Standard escalation
    raw_escalation = f"{STAFF_ALERT_MARKER}\n\nOh no — I'm really sorry, that's not okay, please don't eat another bite. Head to the counter or call +91 73861 85823."
    visible_text, should_alert = strip_alert_marker(raw_escalation)
    assert should_alert is True
    assert STAFF_ALERT_MARKER not in visible_text
    assert "Head to the counter" in visible_text

    # Test case 2: Leading whitespace before marker
    raw_whitespace = f"   \n{STAFF_ALERT_MARKER}\nManager requested."
    visible_ws, alert_ws = strip_alert_marker(raw_whitespace)
    assert alert_ws is True
    assert STAFF_ALERT_MARKER not in visible_ws
    assert visible_ws == "Manager requested."

    # Test case 3: Normal reply without escalation
    normal_reply = "Chicken Ghee Roast has been the move today, ngl. Veg or non-veg?"
    clean_normal, alert_normal = strip_alert_marker(normal_reply)
    assert alert_normal is False
    assert clean_normal == normal_reply


def test_03_notify_staff_persistence_and_alerts(client):
    session_id = "test-gate-5-0-sess"
    customer_msg = "My food has a staple pin inside it! Urgent help needed!"
    bot_reply = "Please head to the counter immediately, staff has been notified."

    escalation = notify_staff(
        session_id=session_id,
        customer_message=customer_msg,
        bot_reply=bot_reply,
        table_no="Table 7",
        customer_phone="+919876543210",
        customer_name="Ravi Kumar",
        reason="Food Safety Incident",
        tenant_id=DEFAULT_TENANT_ID,
        outlet_id=DEFAULT_OUTLET_ID,
    )

    assert escalation["id"] is not None
    assert escalation["session_id"] == session_id
    assert escalation["status"] == "pending"
    assert escalation["table_no"] == "Table 7"

    # Verify presence in operational alerts
    resp = client.get("/api/v1/enterprise/alerts")
    assert resp.status_code == 200
    data = resp.get_json()
    assert any(
        a.get("type") == "CHAT_ESCALATION" and a.get("entity_id") == str(escalation["id"])
        for a in data.get("alerts", [])
    )

    # Clean up test escalation
    with get_db() as session:
        esc = session.get(CustomerEscalation, escalation["id"])
        if esc:
            session.delete(esc)
        session.commit()


def test_04_escalation_lifecycle_resolve(client):
    session_id = "test-gate-5-0-resolve"
    escalation = notify_staff(
        session_id=session_id,
        customer_message="Can I get a refund?",
        table_no="Table 3",
        reason="Billing / Refund Dispute",
        tenant_id=DEFAULT_TENANT_ID,
        outlet_id=DEFAULT_OUTLET_ID,
    )
    esc_id = escalation["id"]
    assert esc_id is not None

    # List pending
    pending = list_escalations(tenant_id=DEFAULT_TENANT_ID, status_filter="pending")
    assert any(e["id"] == esc_id for e in pending)

    # Resolve
    resolved = resolve_escalation(esc_id, notes="Manager compensated with dessert voucher")
    assert resolved["status"] == "resolved"
    assert resolved["resolution_notes"] == "Manager compensated with dessert voucher"
    assert resolved["resolved_at"] is not None

    # Clean up
    with get_db() as session:
        esc = session.get(CustomerEscalation, esc_id)
        if esc:
            session.delete(esc)
        session.commit()
