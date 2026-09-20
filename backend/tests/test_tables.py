import uuid
import pytest
from datetime import datetime, timezone
from sqlalchemy import select

import db
from models import RestaurantTable, Order, OrderItem, Floor, Section
from tests.conftest import auth_headers, csrf_headers


def test_tables_layout_endpoint(client):
    headers = auth_headers(client)
    res = client.get("/api/tables/layout", headers=headers)
    assert res.status_code == 200
    data = res.get_json()
    assert data["success"] is True
    assert "floors" in data
    assert "sections" in data
    assert "tables" in data
    assert "metrics" in data
    assert data["metrics"]["total"] >= 1


def test_table_status_transition(client):
    headers = auth_headers(client)
    # Get a table
    layout_res = client.get("/api/tables/layout", headers=headers)
    tables = layout_res.get_json()["tables"]
    assert len(tables) > 0
    tbl = tables[0]
    tbl_id = tbl["id"]

    # Change to CLEANING
    res = client.patch(f"/api/tables/{tbl_id}/status", json={"status": "CLEANING"}, headers=headers)
    assert res.status_code == 200
    assert res.get_json()["table"]["status"] == "CLEANING"

    # Change to AVAILABLE
    res = client.patch(f"/api/tables/{tbl_id}/status", json={"status": "AVAILABLE"}, headers=headers)
    assert res.status_code == 200
    assert res.get_json()["table"]["status"] == "AVAILABLE"

    # Invalid status returns 400
    res = client.patch(f"/api/tables/{tbl_id}/status", json={"status": "INVALID_STATE"}, headers=headers)
    assert res.status_code == 400


def test_table_transfer_success_and_conflict(client):
    headers = auth_headers(client)
    with db.get_db() as session:
        # Create Table A and Table B
        tbl_a = RestaurantTable(label="T-A", qr_token=f"qr-a-{uuid.uuid4().hex[:6]}", active=True, status="AVAILABLE")
        tbl_b = RestaurantTable(label="T-B", qr_token=f"qr-b-{uuid.uuid4().hex[:6]}", active=True, status="AVAILABLE")
        session.add_all([tbl_a, tbl_b])
        session.flush()

        # Create active order on Table A
        order = Order(
            order_number=9901,
            table_id=tbl_a.id,
            status="pending",
            subtotal=400,
            tax=20,
            total=420,
            idempotency_key=f"idem-transfer-{uuid.uuid4().hex[:8]}",
            public_token_hash="hash-transfer",
            order_type="dine_in",
        )
        session.add(order)
        session.flush()

        tbl_a.active_order_id = order.id
        tbl_a.status = "OCCUPIED"
        session.commit()

        tbl_a_id = str(tbl_a.id)
        tbl_b_id = str(tbl_b.id)
        order_id = str(order.id)

    # 1. Successful transfer A -> B
    transfer_res = client.post(
        f"/api/tables/{tbl_a_id}/transfer",
        json={"target_table_id": tbl_b_id, "reason": "VIP seating"},
        headers=headers,
    )
    assert transfer_res.status_code == 200
    data = transfer_res.get_json()
    assert data["success"] is True

    # Verify in DB
    with db.get_db() as session:
        a = session.get(RestaurantTable, uuid.UUID(tbl_a_id))
        b = session.get(RestaurantTable, uuid.UUID(tbl_b_id))
        o = session.get(Order, uuid.UUID(order_id))

        assert a.active_order_id is None
        assert a.status == "CLEANING"
        assert b.active_order_id == o.id
        assert b.status == "OCCUPIED"
        assert o.table_id == b.id

    # 2. Conflict (409): Try to transfer to Table B while B is occupied
    with db.get_db() as session:
        tbl_c = RestaurantTable(label="T-C", qr_token=f"qr-c-{uuid.uuid4().hex[:6]}", active=True, status="AVAILABLE")
        session.add(tbl_c)
        session.flush()

        order_c = Order(
            order_number=9902,
            table_id=tbl_c.id,
            status="pending",
            subtotal=200,
            tax=10,
            total=210,
            idempotency_key=f"idem-transfer-c-{uuid.uuid4().hex[:8]}",
            public_token_hash="hash-transfer-c",
            order_type="dine_in",
        )
        session.add(order_c)
        session.flush()
        tbl_c.active_order_id = order_c.id
        tbl_c.status = "OCCUPIED"
        session.commit()
        tbl_c_id = str(tbl_c.id)

    conflict_res = client.post(
        f"/api/tables/{tbl_c_id}/transfer",
        json={"target_table_id": tbl_b_id},
        headers=headers,
    )
    assert conflict_res.status_code == 409
    assert "currently occupied" in conflict_res.get_json()["message"]


def test_table_merge_and_unmerge(client):
    headers = auth_headers(client)
    with db.get_db() as session:
        t_pri = RestaurantTable(label="T-Pri", qr_token=f"qr-p-{uuid.uuid4().hex[:6]}", active=True, status="AVAILABLE")
        t_sec1 = RestaurantTable(label="T-Sec1", qr_token=f"qr-s1-{uuid.uuid4().hex[:6]}", active=True, status="AVAILABLE")
        t_sec2 = RestaurantTable(label="T-Sec2", qr_token=f"qr-s2-{uuid.uuid4().hex[:6]}", active=True, status="AVAILABLE")
        session.add_all([t_pri, t_sec1, t_sec2])
        session.commit()

        pri_id = str(t_pri.id)
        s1_id = str(t_sec1.id)
        s2_id = str(t_sec2.id)

    # Merge sec1 and sec2 into primary
    merge_res = client.post(
        "/api/tables/merge",
        json={"primary_table_id": pri_id, "secondary_table_ids": [s1_id, s2_id], "reason": "Birthday banquet"},
        headers=headers,
    )
    assert merge_res.status_code == 200
    assert merge_res.get_json()["success"] is True

    # Check secondary tables in DB
    with db.get_db() as session:
        s1 = session.get(RestaurantTable, uuid.UUID(s1_id))
        s2 = session.get(RestaurantTable, uuid.UUID(s2_id))
        assert str(s1.merged_into_table_id) == pri_id
        assert str(s2.merged_into_table_id) == pri_id
        assert s1.status == "OCCUPIED"

    # Unmerge sec1
    unmerge_res = client.post(f"/api/tables/{s1_id}/unmerge", headers=headers)
    assert unmerge_res.status_code == 200
    assert unmerge_res.get_json()["success"] is True

    with db.get_db() as session:
        s1 = session.get(RestaurantTable, uuid.UUID(s1_id))
        assert s1.merged_into_table_id is None
        assert s1.status == "AVAILABLE"
