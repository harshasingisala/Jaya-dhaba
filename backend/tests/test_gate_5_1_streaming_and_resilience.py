"""
test_gate_5_1_streaming_and_resilience.py — Phase 5.1 Verification Suite.

Validates:
1. Streaming SSE chat endpoint (/api/chat)
2. JSON chat endpoint (/api/jaya-concierge)
3. First-chunk [[STAFF_ALERT]] detection and stripping in SSE pipeline
4. Staff notification dispatch during streaming
5. Escalation retrieval and resolution endpoints
6. AI concierge readiness status probe
"""

import json
import pytest
from database import get_db
from models import CustomerEscalation


def test_01_chat_status_probe(client):
    res = client.get("/api/chat/status")
    assert res.status_code == 200
    data = res.get_json()
    assert data["status"] == "ready"
    assert data["service"] == "Jaya Concierge"
    assert data["streaming_supported"] is True
    assert data["escalation_active"] is True


def test_02_json_chat_compat(client):
    res = client.post("/api/jaya-concierge", json={
        "message": "Do you have veg options?",
        "sessionId": "test-json-session",
        "cart": [{"name": "Paneer Butter Masala", "qty": 1, "price": 220}]
    })
    assert res.status_code == 200
    data = res.get_json()
    assert data["success"] is True
    assert isinstance(data["reply"], str)
    assert len(data["reply"]) > 0
    assert data["should_alert"] is False


def test_03_streaming_sse_pipeline(client):
    res = client.post("/api/chat", json={
        "message": "Tell me about your specials",
        "session_id": "test-sse-session",
        "stream": True,
    })
    assert res.status_code == 200
    assert "text/event-stream" in res.content_type

    sse_data = res.get_data(as_text=True)
    events = [line.strip() for line in sse_data.split("\n\n") if line.strip().startswith("data:")]
    assert len(events) >= 2

    tokens = []
    has_done = False
    for event in events:
        payload = json.loads(event.replace("data:", "").strip())
        if "token" in payload:
            tokens.append(payload["token"])
        if payload.get("done") is True:
            has_done = True

    assert has_done is True
    full_text = "".join(tokens)
    assert len(full_text) > 0
    assert "[[STAFF_ALERT]]" not in full_text


def test_04_streaming_escalation_first_chunk_peek(client):
    escalation_message = "There is a cockroach in my soup! Call the manager immediately!"
    res = client.post("/api/chat", json={
        "message": escalation_message,
        "session_id": "test-escalation-stream",
        "table_no": "Table 9",
        "stream": True,
    })
    assert res.status_code == 200
    assert "text/event-stream" in res.content_type

    sse_data = res.get_data(as_text=True)
    events = [line.strip() for line in sse_data.split("\n\n") if line.strip().startswith("data:")]

    staff_alert_emitted = False
    tokens = []
    for event in events:
        payload = json.loads(event.replace("data:", "").strip())
        if payload.get("staff_alert") is True:
            staff_alert_emitted = True
        if "token" in payload:
            tokens.append(payload["token"])

    # Verify staff alert emitted without exposing [[STAFF_ALERT]] marker to customer
    assert staff_alert_emitted is True
    customer_facing_text = "".join(tokens)
    assert "[[STAFF_ALERT]]" not in customer_facing_text
    assert ("+91 73861 85823" in customer_facing_text or "counter" in customer_facing_text.lower())

    # Verify escalation was recorded in DB
    with get_db() as session:
        esc = session.query(CustomerEscalation).filter_by(session_id="test-escalation-stream").first()
        assert esc is not None
        assert esc.status == "pending"
        assert esc.table_no == "Table 9"
        esc_id = esc.id

    # Test staff escalations retrieval API
    esc_list_res = client.get("/api/chat/escalations?status=pending")
    assert esc_list_res.status_code == 200
    esc_list = esc_list_res.get_json()["escalations"]
    assert any(e["id"] == esc_id for e in esc_list)

    # Test staff resolution API
    resolve_res = client.post(f"/api/chat/escalations/{esc_id}/resolve", json={
        "notes": "Manager visited Table 9 and replaced soup with apologies.",
        "status": "resolved"
    })
    assert resolve_res.status_code == 200
    assert resolve_res.get_json()["success"] is True
    assert resolve_res.get_json()["escalation"]["status"] == "resolved"


def test_05_chat_input_validation(client):
    # Empty message
    res = client.post("/api/chat", json={"message": "   "})
    assert res.status_code == 400
    assert res.get_json()["success"] is False

    # Missing message field
    res = client.post("/api/chat", json={})
    assert res.status_code == 400
