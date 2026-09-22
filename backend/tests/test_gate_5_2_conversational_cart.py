"""
test_gate_5_2_conversational_cart.py — Phase 5.2 Verification Suite.

Validates:
1. Entity extraction for dish orders in English & Telugu
2. Cart modifications (ADD and REMOVE actions)
3. Allergen inquiry detection and safety note attachment
4. Cart action delivery in JSON and streaming endpoints
5. Smart recommendations endpoint with dietary filters
"""

import json
import pytest
from database import get_db
from models import MenuItem, MenuCategory
from services.conversational_cart_service import (
    extract_cart_intents,
    check_allergy_inquiry,
    get_smart_recommendations,
)


@pytest.fixture(autouse=True)
def setup_menu(client):
    with get_db() as session:
        cat = session.query(MenuCategory).first()
        if not cat:
            cat = MenuCategory(name="Mains", cgst_rate=2.5, sgst_rate=2.5)
            session.add(cat)
            session.flush()

        existing_names = {item.name for item in session.query(MenuItem).all()}
        if "Chicken Biryani" not in existing_names:
            session.add(MenuItem(name="Chicken Biryani", price=280, available=True, category_id=cat.id))
        if "Butter Naan" not in existing_names:
            session.add(MenuItem(name="Butter Naan", price=50, available=True, category_id=cat.id))
        if "Paneer Butter Masala" not in existing_names:
            session.add(MenuItem(name="Paneer Butter Masala", price=220, available=True, category_id=cat.id))
        session.commit()


def test_01_extract_cart_intents_english(client):

    msg = "I want to add 2 Chicken Biryani and 1 Butter Naan please"
    intents = extract_cart_intents(msg)
    assert len(intents) >= 1
    biryani = next((i for i in intents if "Biryani" in i["name"]), None)
    assert biryani is not None
    assert biryani["action"] == "ADD"
    assert biryani["quantity"] == 2
    assert biryani["price"] > 0


def test_02_extract_cart_intents_telugu(client):
    msg = "Rendu Chicken Biryani kavali"
    intents = extract_cart_intents(msg)
    assert len(intents) >= 1
    assert intents[0]["action"] == "ADD"
    assert intents[0]["quantity"] == 2
    assert "Biryani" in intents[0]["name"]


def test_03_extract_cart_removal_intent(client):
    msg = "Please remove 1 Butter Naan from my cart"
    intents = extract_cart_intents(msg)
    assert len(intents) >= 1
    naan = next((i for i in intents if "Naan" in i["name"]), None)
    assert naan is not None
    assert naan["action"] == "REMOVE"
    assert naan["quantity"] == 1


def test_04_allergen_defense_protocol(client):
    # Allergen message should trigger safety guidance
    allergy_msg = "Does the chicken curry have any peanuts or gluten? I have severe allergies."
    assert check_allergy_inquiry(allergy_msg) is True

    # Test via chat API
    res = client.post("/api/jaya-concierge", json={
        "message": allergy_msg,
        "sessionId": "test-allergy-session",
    })
    assert res.status_code == 200
    reply = res.get_json()["reply"]
    # Verify strict safety protocol: points to staff rather than asserting safety
    assert "+91 73861 85823" in reply or "counter" in reply.lower() or "staff" in reply.lower()


def test_05_cart_actions_in_chat_endpoints(client):
    # Test JSON endpoint
    res_json = client.post("/api/jaya-concierge", json={
        "message": "Add 2 Chicken Biryani",
        "sessionId": "test-cart-endpoint",
    })
    assert res_json.status_code == 200
    data = res_json.get_json()
    assert "cart_actions" in data
    assert len(data["cart_actions"]) >= 1
    assert data["cart_actions"][0]["quantity"] == 2

    # Test SSE stream endpoint
    res_sse = client.post("/api/chat", json={
        "message": "Add 2 Chicken Biryani",
        "session_id": "test-cart-sse",
        "stream": True,
    })
    assert res_sse.status_code == 200
    sse_text = res_sse.get_data(as_text=True)
    assert "cart_actions" in sse_text


def test_06_recommendations_endpoint_dietary_filters(client):
    # Veg recommendations
    res_veg = client.get("/api/chat/recommendations?is_veg=true&limit=3")
    assert res_veg.status_code == 200
    data_veg = res_veg.get_json()
    assert data_veg["success"] is True
    for item in data_veg["recommendations"]:
        assert item["is_veg"] is True
        assert item["price"] > 0

    # Non-veg recommendations
    res_nonveg = client.get("/api/chat/recommendations?is_veg=false&limit=3")
    assert res_nonveg.status_code == 200
    data_nonveg = res_nonveg.get_json()
    assert data_nonveg["success"] is True
    for item in data_nonveg["recommendations"]:
        assert item["is_veg"] is False
