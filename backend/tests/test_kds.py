import uuid
import pytest
from datetime import datetime, timezone, timedelta
from sqlalchemy import select

import db
from models import KitchenStation, MenuItem, MenuCategory, Order, OrderItem, RestaurantTable, KOT, KOTItem
from tests.conftest import auth_headers


def test_kds_stations_and_ticket_queue(client):
    headers = auth_headers(client)

    with db.get_db() as session:
        st1 = KitchenStation(name=f"Curry-{uuid.uuid4().hex[:4]}", code=f"C{uuid.uuid4().hex[:3]}", display_order=10)
        st2 = KitchenStation(name=f"Tandoor-{uuid.uuid4().hex[:4]}", code=f"T{uuid.uuid4().hex[:3]}", display_order=20)
        session.add_all([st1, st2])
        session.flush()

        cat1 = MenuCategory(name=f"CurryCat-{uuid.uuid4().hex[:4]}", station_id=st1.id)
        cat2 = MenuCategory(name=f"TandoorCat-{uuid.uuid4().hex[:4]}", station_id=st2.id)
        session.add_all([cat1, cat2])
        session.flush()

        item1 = MenuItem(category_id=cat1.id, name=f"Paneer Butter-{uuid.uuid4().hex[:4]}", price=200, available=True)
        item2 = MenuItem(category_id=cat2.id, name=f"Butter Naan-{uuid.uuid4().hex[:4]}", price=50, available=True)
        session.add_all([item1, item2])
        session.flush()

        order = Order(
            order_number=9980,
            status="pending",
            subtotal=250,
            tax=12,
            total=262,
            idempotency_key=f"idem-kds-q-{uuid.uuid4().hex[:8]}",
            public_token_hash="hash-kds-q",
            order_type="dine_in",
        )
        session.add(order)
        session.flush()

        oi1 = OrderItem(order_id=order.id, menu_item_id=item1.id, qty=1, unit_price=200)
        oi2 = OrderItem(order_id=order.id, menu_item_id=item2.id, qty=2, unit_price=50)
        session.add_all([oi1, oi2])
        session.commit()

        order_id_str = str(order.id)
        st1_id = str(st1.id)
        st2_id = str(st2.id)

    # Generate KOTs
    res = client.post("/api/kots", json={"order_id": order_id_str}, headers=headers)
    assert res.status_code == 201

    # 1. Fetch stations summary
    st_res = client.get("/api/kds/stations", headers=headers)
    assert st_res.status_code == 200
    stations = st_res.get_json()["stations"]
    assert len(stations) >= 2

    # 2. Fetch all tickets
    tickets_res = client.get("/api/kds/tickets", headers=headers)
    assert tickets_res.status_code == 200
    all_tickets = tickets_res.get_json()["tickets"]
    assert len(all_tickets) >= 2

    # Verify urgency calculation field is present
    for t in all_tickets:
        assert "urgency" in t
        assert t["urgency"] in {"NORMAL", "ATTENTION", "DELAYED"}
        assert "elapsed_seconds" in t

    # 3. Filter by specific station
    st1_tickets_res = client.get(f"/api/kds/tickets?station_id={st1_id}", headers=headers)
    assert st1_tickets_res.status_code == 200
    st1_tickets = st1_tickets_res.get_json()["tickets"]
    assert all(t["station_id"] == st1_id for t in st1_tickets)
