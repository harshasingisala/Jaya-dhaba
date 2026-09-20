import uuid
import pytest
from datetime import datetime, timezone
from models import (
    Tenant,
    Outlet,
    MenuCategory,
    MenuItem,
    Order,
    OrderItem,
    OrderPayment,
    PrinterStationMapping,
    PrintJob,
    RestaurantTable,
    Shift,
    CashMovement,
)
from db import get_db
from request_context import system_context


@pytest.fixture
def offline_setup(app):
    """Sets up tenant, outlet, menu items, table, shift, and printer for offline sync testing."""
    with app.app_context():
        with get_db() as session:
            t_uid = uuid.uuid4().hex[:6]
            tenant = Tenant(name=f"Offline Tenant {t_uid}", subdomain=f"off_{t_uid}")
            session.add(tenant)
            session.flush()

            outlet = Outlet(tenant_id=tenant.id, name="Offline Terminal Outlet", code=f"O{t_uid[:4].upper()}", gstin="36AABCU9603R1ZM")
            session.add(outlet)
            session.flush()

            with system_context(tenant_id=tenant.id, outlet_id=outlet.id):
                # Active Shift
                shift = Shift(
                    id=uuid.uuid4(),
                    tenant_id=tenant.id,
                    outlet_id=outlet.id,
                    status="open",
                    opening_cash=5000,
                    opened_at=datetime.now(timezone.utc),
                )
                session.add(shift)

                # Table
                table = RestaurantTable(
                    id=uuid.uuid4(),
                    tenant_id=tenant.id,
                    outlet_id=outlet.id,
                    label=f"T-{t_uid}",
                    capacity=4,
                    status="available",
                )
                session.add(table)

                # Menu Category & Item
                cat = MenuCategory(
                    id=uuid.uuid4(),
                    tenant_id=tenant.id,
                    outlet_id=outlet.id,
                    name="Main Course",
                    display_order=1,
                )
                session.add(cat)
                session.flush()

                item1 = MenuItem(
                    id=uuid.uuid4(),
                    tenant_id=tenant.id,
                    outlet_id=outlet.id,
                    category_id=cat.id,
                    name="Paneer Butter Masala",
                    price=320,
                    available=True,
                )
                item2 = MenuItem(
                    id=uuid.uuid4(),
                    tenant_id=tenant.id,
                    outlet_id=outlet.id,
                    category_id=cat.id,
                    name="Butter Naan",
                    price=50,
                    available=True,
                )
                session.add_all([item1, item2])

                # Thermal Receipt & KOT Printers
                printer_bill = PrinterStationMapping(
                    id=uuid.uuid4(),
                    tenant_id=tenant.id,
                    outlet_id=outlet.id,
                    printer_name="POS Counter 1",
                    connection_type="network_ip",
                    network_address="192.168.1.201:9100",
                    is_bill_printer=True,
                    is_active=True,
                )
                printer_kitchen = PrinterStationMapping(
                    id=uuid.uuid4(),
                    tenant_id=tenant.id,
                    outlet_id=outlet.id,
                    printer_name="Kitchen Hot Section",
                    connection_type="network_ip",
                    network_address="192.168.1.202:9100",
                    is_bill_printer=False,
                    is_active=True,
                )
                session.add_all([printer_bill, printer_kitchen])
                session.commit()

                return {
                    "tenant_id": tenant.id,
                    "outlet_id": outlet.id,
                    "shift_id": shift.id,
                    "table_id": table.id,
                    "item1_id": item1.id,
                    "item2_id": item2.id,
                    "printer_bill_id": printer_bill.id,
                    "printer_kitchen_id": printer_kitchen.id,
                }


def test_offline_batch_sync_success(client, offline_setup, app):
    """Tests successful processing of offline orders batch with print queue creation."""
    tenant_id = offline_setup["tenant_id"]
    outlet_id = offline_setup["outlet_id"]
    item1_id = offline_setup["item1_id"]
    item2_id = offline_setup["item2_id"]
    table_id = offline_setup["table_id"]

    idem_key_1 = f"off-batch-1-{uuid.uuid4().hex[:8]}"
    idem_key_2 = f"off-batch-2-{uuid.uuid4().hex[:8]}"

    payload = {
        "orders": [
            {
                "idempotency_key": idem_key_1,
                "offline_ref": "OFF-101",
                "table_id": str(table_id),
                "channel": "dine_in",
                "payment_method": "cash",
                "paid_cash": 450,
                "paid_online": 0,
                "items": [
                    {"menu_item_id": str(item1_id), "qty": 1, "portion": "full"},
                    {"menu_item_id": str(item2_id), "qty": 2, "portion": "full"},
                ],
            },
            {
                "idempotency_key": idem_key_2,
                "offline_ref": "OFF-102",
                "table_id": None,
                "channel": "pickup",
                "payment_method": "upi",
                "paid_cash": 0,
                "paid_online": 336,
                "items": [
                    {"menu_item_id": str(item1_id), "qty": 1, "portion": "full"},
                ],
            }
        ]
    }

    headers = {
        "X-Tenant-Id": str(tenant_id),
        "X-Outlet-Id": str(outlet_id),
    }

    res = client.post("/api/pos/sync/batch", json=payload, headers=headers)
    assert res.status_code == 200
    data = res.get_json()

    assert data["success"] is True
    assert data["processed_count"] == 2
    assert len(data["synced"]) == 2
    assert len(data["duplicates"]) == 0
    assert len(data["conflicts"]) == 0

    with app.app_context():
        with system_context(tenant_id=tenant_id, outlet_id=outlet_id):
            with get_db() as session:
                # Verify orders in DB
                o1 = session.query(Order).filter_by(idempotency_key=idem_key_1).first()
                assert o1 is not None
                assert o1.payment_status == "paid"
                assert o1.paid_cash > 0

                # Verify cash movement was recorded for cash order
                cm = session.query(CashMovement).filter_by(order_id=o1.id).first()
                assert cm is not None
                assert cm.amount == o1.paid_cash

                # Verify print jobs queued
                print_jobs = session.query(PrintJob).filter_by(order_id=o1.id).all()
                assert len(print_jobs) >= 2  # Receipt and KOT
                types = {j.job_type for j in print_jobs}
                assert "receipt" in types
                assert "kot" in types


def test_offline_sync_idempotency_duplicate_protection(client, offline_setup, app):
    """Verifies that re-submitting an already synced offline order is idempotent and never creates duplicate records."""
    tenant_id = offline_setup["tenant_id"]
    outlet_id = offline_setup["outlet_id"]
    item1_id = offline_setup["item1_id"]
    idem_key = f"off-idem-{uuid.uuid4().hex[:8]}"

    payload = {
        "orders": [
            {
                "idempotency_key": idem_key,
                "offline_ref": "OFF-DUP-1",
                "table_id": None,
                "channel": "pickup",
                "payment_method": "cash",
                "paid_cash": 336,
                "items": [
                    {"menu_item_id": str(item1_id), "qty": 1},
                ],
            }
        ]
    }
    headers = {"X-Tenant-Id": str(tenant_id), "X-Outlet-Id": str(outlet_id)}

    # First sync
    res1 = client.post("/api/pos/sync/batch", json=payload, headers=headers)
    assert res1.status_code == 200
    data1 = res1.get_json()
    assert len(data1["synced"]) == 1
    assert len(data1["duplicates"]) == 0

    # Second sync with same idempotency_key
    res2 = client.post("/api/pos/sync/batch", json=payload, headers=headers)
    assert res2.status_code == 200
    data2 = res2.get_json()
    assert len(data2["synced"]) == 0
    assert len(data2["duplicates"]) == 1
    assert data2["duplicates"][0]["idempotency_key"] == idem_key

    with app.app_context():
        with system_context(tenant_id=tenant_id, outlet_id=outlet_id):
            with get_db() as session:
                # DB verify: exactly 1 order exists
                orders = session.query(Order).filter_by(idempotency_key=idem_key).all()
                assert len(orders) == 1

                # Payments verify: exactly 1 payment exists
                payments = session.query(OrderPayment).filter_by(order_id=orders[0].id).all()
                assert len(payments) == 1


def test_offline_sync_table_occupied_conflict_resolution(client, offline_setup, app):
    """Verifies non-destructive conflict handling when a table was occupied while terminal was offline."""
    tenant_id = offline_setup["tenant_id"]
    outlet_id = offline_setup["outlet_id"]
    item1_id = offline_setup["item1_id"]
    table_id = offline_setup["table_id"]

    live_order_id = uuid.uuid4()
    with app.app_context():
        with system_context(tenant_id=tenant_id, outlet_id=outlet_id):
            with get_db() as session:
                table = session.get(RestaurantTable, table_id)
                assert table is not None
                # Simulate an active order already occupying this table
                live_order = Order(
                    id=live_order_id,
                    order_number=999,
                    tenant_id=tenant_id,
                    outlet_id=outlet_id,
                    table_id=table.id,
                    status="preparing",
                    total=500,
                )
                session.add(live_order)
                table.active_order_id = live_order.id
                table.status = "occupied"
                session.commit()

    idem_key = f"off-conflict-{uuid.uuid4().hex[:8]}"
    payload = {
        "orders": [
            {
                "idempotency_key": idem_key,
                "offline_ref": "OFF-CONF-1",
                "table_id": str(table_id),
                "channel": "dine_in",
                "payment_method": "cash",
                "paid_cash": 336,
                "items": [{"menu_item_id": str(item1_id), "qty": 1}],
            }
        ]
    }
    headers = {"X-Tenant-Id": str(tenant_id), "X-Outlet-Id": str(outlet_id)}

    res = client.post("/api/pos/sync/batch", json=payload, headers=headers)
    assert res.status_code == 200
    data = res.get_json()

    # Confirmed conflict flagged and resolved
    assert len(data["conflicts"]) == 1
    assert data["conflicts"][0]["conflict_type"] == "TABLE_OCCUPIED"
    assert data["conflicts"][0]["resolution"] == "DETACHED_TO_UNASSIGNED"

    with app.app_context():
        with system_context(tenant_id=tenant_id, outlet_id=outlet_id):
            with get_db() as session:
                # Order still created and not lost
                synced_order = session.query(Order).filter_by(idempotency_key=idem_key).first()
                assert synced_order is not None
                assert synced_order.table_id is None  # Detached from occupied table

                # Live order on table unaffected
                table = session.get(RestaurantTable, table_id)
                assert table.active_order_id == live_order_id


def test_print_job_lifecycle_and_status_update(client, offline_setup, app):
    """Tests fetching print jobs and updating status through hardware bridge."""
    tenant_id = offline_setup["tenant_id"]
    outlet_id = offline_setup["outlet_id"]

    job_id = uuid.uuid4()
    with app.app_context():
        with system_context(tenant_id=tenant_id, outlet_id=outlet_id):
            with get_db() as session:
                job = PrintJob(
                    id=job_id,
                    tenant_id=tenant_id,
                    outlet_id=outlet_id,
                    job_type="test_slip",
                    status="queued",
                    payload_text="TEST PRINT 123",
                    idempotency_key=f"test-print-{uuid.uuid4().hex[:6]}",
                )
                session.add(job)
                session.commit()

    headers = {"X-Tenant-Id": str(tenant_id), "X-Outlet-Id": str(outlet_id)}

    # Fetch queued print jobs
    res = client.get("/api/pos/sync/print-jobs?status=queued", headers=headers)
    assert res.status_code == 200
    data = res.get_json()
    assert data["success"] is True
    job_ids = [j["id"] for j in data["print_jobs"]]
    assert str(job_id) in job_ids

    # Update status to completed
    update_res = client.post(
        f"/api/pos/sync/print-jobs/{job_id}/status",
        json={"status": "completed"},
        headers=headers,
    )
    assert update_res.status_code == 200
    updated_data = update_res.get_json()
    assert updated_data["print_job"]["status"] == "completed"
    assert updated_data["print_job"]["attempts"] == 1


def test_sync_health_probe(client, offline_setup):
    """Tests the sync health endpoint for terminal heartbeat."""
    tenant_id = offline_setup["tenant_id"]
    outlet_id = offline_setup["outlet_id"]
    headers = {"X-Tenant-Id": str(tenant_id), "X-Outlet-Id": str(outlet_id)}
    res = client.get("/api/pos/sync/health", headers=headers)
    assert res.status_code == 200
    data = res.get_json()
    assert data["success"] is True
    assert data["ready"] is True
    assert "pending_print_jobs" in data
    assert data["active_printers"] >= 2
