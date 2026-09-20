import uuid
import pytest
from sqlalchemy import select
from models import MenuItem, RestaurantTable, Order, Shift
from conftest import auth_headers


def test_pos_shift_lifecycle(client, app):
    headers = auth_headers(client)

    # 1. Current shift should be null initially
    resp = client.get("/api/pos/shifts/current", headers=headers)
    assert resp.status_code == 200
    assert resp.get_json()["shift"] is None

    # 2. Open a shift
    resp = client.post("/api/pos/shifts/open", json={
        "opening_cash": 2500,
        "notes": "Morning lunch counter shift",
        "opened_by_name": "Rakesh (Manager)"
    }, headers=headers)
    assert resp.status_code == 201
    shift_data = resp.get_json()["shift"]
    assert shift_data["opening_cash"] == 2500
    assert shift_data["status"] == "open"
    shift_id = shift_data["id"]

    # 3. Prevent duplicate shift
    resp_dup = client.post("/api/pos/shifts/open", json={"opening_cash": 1000}, headers=headers)
    assert resp_dup.status_code == 409

    # 4. Check current shift returns the open shift
    resp = client.get("/api/pos/shifts/current", headers=headers)
    assert resp.status_code == 200
    assert resp.get_json()["shift"]["id"] == shift_id
    assert resp.get_json()["shift"]["expected_cash_now"] == 2500

    # 5. Close shift with declared cash
    resp = client.post("/api/pos/shifts/close", json={
        "closing_cash_declared": 2500,
        "notes": "Shift closed clean"
    }, headers=headers)
    assert resp.status_code == 200
    close_data = resp.get_json()
    assert close_data["summary"]["expected_cash"] == 2500
    assert close_data["summary"]["declared_cash"] == 2500
    assert close_data["summary"]["variance"] == 0


def test_pos_menu_and_tables(client, app):
    headers = auth_headers(client)

    # Menu
    resp = client.get("/api/pos/menu", headers=headers)
    assert resp.status_code == 200
    data = resp.get_json()
    assert "categories" in data
    assert "items" in data
    assert len(data["items"]) > 0

    # Tables
    resp = client.get("/api/pos/tables", headers=headers)
    assert resp.status_code == 200
    tables_data = resp.get_json()
    assert "tables" in tables_data
    assert "summary" in tables_data
    assert tables_data["summary"]["total"] >= 1


def test_pos_order_creation_and_settlement(client, app):
    headers = auth_headers(client)

    # Open a shift first
    client.post("/api/pos/shifts/open", json={"opening_cash": 1000}, headers=headers)

    with app.app_context():
        import db
        with db.get_db() as session:
            item = session.execute(select(MenuItem)).scalar()
            table = session.execute(select(RestaurantTable)).scalar()
            item_id = str(item.id)
            table_id = str(table.id)
            unit_price = item.price

    # Create POS Counter Order
    order_payload = {
        "channel": "dine_in",
        "table_id": table_id,
        "customer_name": "Rohan Sharma",
        "customer_phone": "9876543210",
        "waiter_name": "Suresh",
        "cashier_name": "Rakesh",
        "items": [
            {"menu_item_id": item_id, "qty": 2, "portion": "full", "special_note": "Extra spicy"}
        ],
        "discount_amount": 50,
        "discount_reason": "Owner Friends & Family",
        "parcel_charge": 0,
        "payment_method": "cash",
        "paid_cash": 1000,
        "paid_online": 0,
        "change_returned": 1000 - (int(unit_price * 2 - 50 + ((unit_price * 2 * 0.05)))),
        "send_to_kitchen": True
    }

    resp = client.post("/api/pos/orders", json=order_payload, headers=headers)
    assert resp.status_code == 201
    res_data = resp.get_json()
    assert res_data["success"] is True
    order = res_data["order"]
    assert order["channel"] == "dine_in"
    assert order["customer_name"] == "Rohan Sharma"
    assert order["paid_cash"] == order["total"]
    assert order["paid_cash"] + order["change_returned"] == 1000
    assert order["status"] in ("preparing", "confirmed")

    order_id = order["id"]

    # Verify recent POS orders list
    resp = client.get("/api/pos/recent", headers=headers)
    assert resp.status_code == 200
    recent = resp.get_json()["orders"]
    assert any(o["id"] == order_id for o in recent)
