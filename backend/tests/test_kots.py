import uuid
import pytest
from datetime import datetime, timezone
from sqlalchemy import select

import db
from models import KitchenStation, MenuItem, MenuCategory, Order, OrderItem, RestaurantTable, KOT, KOTItem
from tests.conftest import auth_headers


def test_kot_creation_and_multistation_routing(client):
    headers = auth_headers(client)

    with db.get_db() as session:
        # Create stations
        st_main = KitchenStation(name=f"Main-{uuid.uuid4().hex[:4]}", code=f"M{uuid.uuid4().hex[:3]}", display_order=10)
        st_tandoor = KitchenStation(name=f"Tandoor-{uuid.uuid4().hex[:4]}", code=f"T{uuid.uuid4().hex[:3]}", display_order=20)
        session.add_all([st_main, st_tandoor])
        session.flush()

        cat = MenuCategory(name=f"Cat-{uuid.uuid4().hex[:4]}", station_id=st_main.id)
        session.add(cat)
        session.flush()

        # Item 1 inherits category station (st_main)
        item_biryani = MenuItem(category_id=cat.id, name=f"Biryani-{uuid.uuid4().hex[:4]}", price=250, available=True)
        # Item 2 overrides with st_tandoor
        item_naan = MenuItem(category_id=cat.id, station_id=st_tandoor.id, name=f"Naan-{uuid.uuid4().hex[:4]}", price=50, available=True)
        session.add_all([item_biryani, item_naan])
        session.flush()

        table = RestaurantTable(label=f"T-{uuid.uuid4().hex[:4]}", qr_token=f"qr-{uuid.uuid4().hex[:6]}", active=True, status="AVAILABLE")
        session.add(table)
        session.flush()

        # Create Order
        order = Order(
            order_number=9950,
            table_id=table.id,
            status="pending",
            subtotal=300,
            tax=15,
            total=315,
            idempotency_key=f"idem-kot-{uuid.uuid4().hex[:8]}",
            public_token_hash="hash-kot",
            order_type="dine_in",
        )
        session.add(order)
        session.flush()

        oi1 = OrderItem(order_id=order.id, menu_item_id=item_biryani.id, qty=2, unit_price=250)
        oi2 = OrderItem(order_id=order.id, menu_item_id=item_naan.id, qty=3, unit_price=50)
        session.add_all([oi1, oi2])
        session.commit()

        order_id_str = str(order.id)
        st_main_id = str(st_main.id)
        st_tandoor_id = str(st_tandoor.id)

    # Dispatch KOT
    res = client.post("/api/kots", json={"order_id": order_id_str, "waiter_name": "Ramu"}, headers=headers)
    assert res.status_code == 201
    data = res.get_json()
    assert data["success"] is True
    kots = data["kots"]
    assert len(kots) == 2  # Separated into two station tickets!

    station_ids = {k["station_id"] for k in kots}
    assert st_main_id in station_ids
    assert st_tandoor_id in station_ids

    # Sequential numbering verification
    numbers = [k["kot_number"] for k in kots]
    assert numbers[0] != numbers[1]
    assert abs(numbers[0] - numbers[1]) == 1


def test_addon_kot_generation(client):
    headers = auth_headers(client)

    with db.get_db() as session:
        cat = MenuCategory(name=f"AddonCat-{uuid.uuid4().hex[:4]}")
        session.add(cat)
        session.flush()

        item1 = MenuItem(category_id=cat.id, name=f"Item1-{uuid.uuid4().hex[:4]}", price=100, available=True)
        item2 = MenuItem(category_id=cat.id, name=f"LimeSoda-{uuid.uuid4().hex[:4]}", price=60, available=True)
        session.add_all([item1, item2])
        session.flush()

        table = RestaurantTable(label=f"T-Addon", qr_token=f"qr-{uuid.uuid4().hex[:6]}", active=True, status="OCCUPIED")
        session.add(table)
        session.flush()

        order = Order(
            order_number=9960,
            table_id=table.id,
            status="confirmed",
            subtotal=100,
            tax=5,
            total=105,
            idempotency_key=f"idem-addon-{uuid.uuid4().hex[:8]}",
            public_token_hash="hash-addon",
            order_type="dine_in",
        )
        session.add(order)
        session.flush()

        oi1 = OrderItem(order_id=order.id, menu_item_id=item1.id, qty=1, unit_price=100)
        session.add(oi1)
        session.commit()

        order_id_str = str(order.id)
        item2_id_str = str(item2.id)

    # Initial KOT
    res1 = client.post("/api/kots", json={"order_id": order_id_str}, headers=headers)
    assert res1.status_code == 201

    # Add-on KOT
    res2 = client.post(
        "/api/kots/add-on",
        json={"order_id": order_id_str, "items": [{"menu_item_id": item2_id_str, "qty": 2, "special_note": "Extra sweet"}]},
        headers=headers,
    )
    assert res2.status_code == 201
    addon_data = res2.get_json()
    assert addon_data["success"] is True
    addon_kots = addon_data["kots"]
    assert len(addon_kots) == 1
    assert addon_kots[0]["kot_type"] == "ADDON"
    assert addon_kots[0]["items"][0]["quantity"] == 2
    assert addon_kots[0]["items"][0]["notes"] == "Extra sweet"


def test_kds_ticket_lifecycle_and_recall(client):
    headers = auth_headers(client)

    with db.get_db() as session:
        st = KitchenStation(name=f"KDS-St-{uuid.uuid4().hex[:4]}", code=f"K{uuid.uuid4().hex[:3]}", display_order=10)
        cat = MenuCategory(name=f"KDSCat-{uuid.uuid4().hex[:4]}", station_id=st.id)
        session.add_all([st, cat])
        session.flush()

        item = MenuItem(category_id=cat.id, name=f"KDSItem-{uuid.uuid4().hex[:4]}", price=150, available=True)
        session.add(item)
        session.flush()

        order = Order(
            order_number=9970,
            status="pending",
            subtotal=150,
            tax=8,
            total=158,
            idempotency_key=f"idem-kds-{uuid.uuid4().hex[:8]}",
            public_token_hash="hash-kds",
            order_type="dine_in",
        )
        session.add(order)
        session.flush()

        oi = OrderItem(order_id=order.id, menu_item_id=item.id, qty=1, unit_price=150)
        session.add(oi)
        session.commit()

        order_id_str = str(order.id)

    # Generate KOT
    res = client.post("/api/kots", json={"order_id": order_id_str}, headers=headers)
    assert res.status_code == 201
    kot_id = res.get_json()["kots"][0]["id"]

    # 1. Bump from PENDING -> PREPARING
    bump1 = client.post(f"/api/kds/tickets/{kot_id}/bump", headers=headers)
    assert bump1.status_code == 200
    assert bump1.get_json()["new_status"] == "PREPARING"

    # 2. Bump from PREPARING -> READY
    bump2 = client.post(f"/api/kds/tickets/{kot_id}/bump", headers=headers)
    assert bump2.status_code == 200
    assert bump2.get_json()["new_status"] == "READY"

    # 3. Recall from READY -> PREPARING
    recall = client.post(f"/api/kds/tickets/{kot_id}/recall", headers=headers)
    assert recall.status_code == 200
    assert recall.get_json()["kot"]["status"] == "PREPARING"


def test_item_86_toggle(client):
    headers = auth_headers(client)

    with db.get_db() as session:
        cat = MenuCategory(name=f"Cat86-{uuid.uuid4().hex[:4]}")
        session.add(cat)
        session.flush()

        item = MenuItem(category_id=cat.id, name="Chicken 65 Special", price=180, available=True)
        session.add(item)
        session.commit()
        item_id = str(item.id)

    # Toggle to unavailable (86)
    res = client.post(f"/api/kds/items/{item_id}/toggle-86", json={"available": False}, headers=headers)
    assert res.status_code == 200
    assert res.get_json()["available"] is False

    with db.get_db() as session:
        m = session.get(MenuItem, uuid.UUID(item_id))
        assert m.available is False

    # Toggle back to available
    res2 = client.post(f"/api/kds/items/{item_id}/toggle-86", json={"available": True}, headers=headers)
    assert res2.status_code == 200
    assert res2.get_json()["available"] is True
