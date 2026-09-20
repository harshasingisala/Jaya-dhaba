from __future__ import annotations

import uuid
import pytest
from decimal import Decimal
from sqlalchemy import func, select

import db
from models import (
    AuditLog,
    CashMovement,
    InventoryItem,
    MenuItem,
    Order,
    OrderItem,
    OrderPayment,
    RestaurantTable,
    Shift,
    StockTransaction,
    User,
)
from services.inventory import deduct_stock_for_order
from services.pos_calculator import (
    UnderTenderError,
    calculate_pos_financials,
    round_half_up,
    validate_tender_and_change,
)
from tests.conftest import auth_headers


@pytest.fixture
def pos_setup(app):
    """Prepares an open shift, menu items with inventory, and tables."""
    with db.get_db() as session:
        # Create cashier user
        cashier = session.execute(select(User).filter_by(email="cashier@example.com")).scalar_one_or_none()
        if not cashier:
            from utils.crypto import hash_password
            cashier = User(
                email="cashier@example.com",
                password_hash=hash_password("CashierPass123!"),
                role="staff"
            )
            session.add(cashier)
            session.flush()

        # Ensure menu item has inventory item
        item = session.execute(select(MenuItem).filter_by(available=True)).scalar_one()
        inv = session.execute(select(InventoryItem).filter_by(menu_item_id=item.id)).scalar_one_or_none()
        if not inv:
            inv = InventoryItem(menu_item_id=item.id, quantity=100.0, reorder_level=10.0)
            session.add(inv)

        table = session.execute(select(RestaurantTable).filter_by(active=True)).scalar_one()
        table.active_order_id = None

        session.commit()

        return {
            "item_id": str(item.id),
            "unit_price": item.price,
            "table_id": str(table.id),
            "table_label": table.label,
        }


# ===========================================================================
# A, C, D: IDEMPOTENCY & CONCURRENCY
# ===========================================================================
def test_idempotency_duplicate_and_double_click(client, pos_setup):
    headers = auth_headers(client)
    client.post("/api/pos/shifts/open", json={"opening_cash": 1000}, headers=headers)

    key = f"idem-key-{uuid.uuid4()}"
    payload = {
        "idempotency_key": key,
        "channel": "takeaway",
        "customer_name": "Adversarial Customer",
        "items": [{"menu_item_id": pos_setup["item_id"], "qty": 2}],
        "payment_method": "cash",
        "paid_cash": 2000,
        "send_to_kitchen": True,
    }

    # 1. First submission
    resp1 = client.post("/api/pos/orders", json=payload, headers=headers)
    assert resp1.status_code == 201
    data1 = resp1.get_json()
    order1 = data1["order"]

    # 2. Duplicate submission with same key (simulating double-click or network retry)
    resp2 = client.post("/api/pos/orders", json=payload, headers=headers)
    assert resp2.status_code in (200, 201)
    data2 = resp2.get_json()
    assert data2.get("idempotent_replay") is True
    order2 = data2["order"]

    # Invariants: Exactly one order created, identical IDs, identical numbers
    assert order1["id"] == order2["id"]
    assert order1["order_number"] == order2["order_number"]

    with db.get_db() as session:
        order_count = session.execute(
            select(func.count(Order.id)).filter_by(idempotency_key=key)
        ).scalar()
        assert order_count == 1

        # Check stock deduction was done exactly once
        tx_count = session.execute(
            select(func.count(StockTransaction.id)).filter_by(order_id=uuid.UUID(order1["id"]))
        ).scalar()
        assert tx_count == 1


# ===========================================================================
# B, E, X: OPTIMISTIC CONCURRENCY ON SETTLEMENT
# ===========================================================================
def test_optimistic_concurrency_settle_collision(client, pos_setup):
    headers = auth_headers(client)
    client.post("/api/pos/shifts/open", json={"opening_cash": 1000}, headers=headers)

    # Create unpaid counter bill
    order_res = client.post("/api/pos/orders", json={
        "channel": "dine_in",
        "table_id": pos_setup["table_id"],
        "items": [{"menu_item_id": pos_setup["item_id"], "qty": 1}],
        "payment_method": "unpaid",
        "send_to_kitchen": True,
    }, headers=headers).get_json()["order"]

    order_id = order_res["id"]
    assert order_res.get("version", 1) == 1

    # Terminal A settles bill with version 1
    resp_a = client.post(f"/api/pos/orders/{order_id}/settle", json={
        "payment_method": "cash",
        "paid_cash": 1000,
        "version": 1,
    }, headers=headers)
    assert resp_a.status_code == 200
    data_a = resp_a.get_json()
    assert data_a["success"] is True
    assert data_a["order"]["version"] == 2

    # Terminal B attempts to settle the same bill using stale version 1
    resp_b = client.post(f"/api/pos/orders/{order_id}/settle", json={
        "payment_method": "upi",
        "paid_online": 500,
        "version": 1,
    }, headers=headers)
    assert resp_b.status_code == 409
    data_b = resp_b.get_json()
    assert data_b["success"] is False
    assert "modified on another terminal" in data_b["message"]


# ===========================================================================
# F: CONCURRENT TABLE ASSIGNMENT
# ===========================================================================
def test_concurrent_table_assignment_conflict(client, pos_setup):
    headers = auth_headers(client)
    client.post("/api/pos/shifts/open", json={"opening_cash": 1000}, headers=headers)

    # Terminal A claims Table T1
    resp_a = client.post("/api/pos/orders", json={
        "channel": "dine_in",
        "table_id": pos_setup["table_id"],
        "items": [{"menu_item_id": pos_setup["item_id"], "qty": 1}],
        "payment_method": "unpaid",
    }, headers=headers)
    assert resp_a.status_code == 201

    # Terminal B attempts to claim the same table while Order A is active
    resp_b = client.post("/api/pos/orders", json={
        "channel": "dine_in",
        "table_id": pos_setup["table_id"],
        "items": [{"menu_item_id": pos_setup["item_id"], "qty": 1}],
        "payment_method": "unpaid",
    }, headers=headers)
    assert resp_b.status_code == 409
    assert "already occupied" in resp_b.get_json()["message"]


# ===========================================================================
# G, H: AUTHORITATIVE EXACTLY-ONCE INVENTORY DEDUCTION
# ===========================================================================
def test_inventory_deduction_exactly_once(app, pos_setup):
    with db.get_db() as session:
        order_id = uuid.uuid4()
        item = session.execute(select(MenuItem).filter_by(id=uuid.UUID(pos_setup["item_id"]))).scalar_one()
        inv = session.execute(select(InventoryItem).filter_by(menu_item_id=item.id)).scalar_one()
        inv.quantity = 50.0

        order = Order(
            id=order_id,
            order_number=9991,
            status="confirmed",
            idempotency_key=f"inv-test-{order_id}",
            subtotal=item.price,
            tax=25,
            total=item.price + 25,
            public_token_hash=uuid.uuid4().hex,
            inventory_deducted=False,
        )
        session.add(order)
        order_item = OrderItem(
            order_id=order_id,
            menu_item_id=item.id,
            qty=3,
            unit_price=item.price,
        )
        session.add(order_item)
        session.commit()

        # 1. First deduction
        deducted_first = deduct_stock_for_order(session, order_id)
        assert deducted_first is True
        assert inv.quantity == 47.0
        assert order.inventory_deducted is True
        session.commit()

        # 2. Duplicate deduction call (e.g. repeated PREPARING event, network retry)
        deducted_second = deduct_stock_for_order(session, order_id)
        assert deducted_second is False
        assert inv.quantity == 47.0  # Quantity MUST NOT decrease again!

        tx_count = session.execute(
            select(func.count(StockTransaction.id)).filter_by(order_id=order_id)
        ).scalar()
        assert tx_count == 1


# ===========================================================================
# T, U: TRANSACTIONAL INVENTORY ROLLBACK ON FAILURE
# ===========================================================================
def test_transactional_rollback_leaves_no_orphans(app, pos_setup):
    with db.get_db() as session:
        item = session.execute(select(MenuItem).filter_by(id=uuid.UUID(pos_setup["item_id"]))).scalar_one()
        inv = session.execute(select(InventoryItem).filter_by(menu_item_id=item.id)).scalar_one()
        initial_qty = inv.quantity

        try:
            # Simulate transactional failure during workflow
            order_id = uuid.uuid4()
            order = Order(
                id=order_id,
                order_number=9992,
                status="preparing",
                idempotency_key=f"fail-{order_id}",
                subtotal=500,
                tax=25,
                total=525,
                public_token_hash="token",
            )
            session.add(order)
            oi = OrderItem(order_id=order_id, menu_item_id=item.id, qty=5, unit_price=100)
            session.add(oi)

            # Deduct stock
            deduct_stock_for_order(session, order_id)

            # Deliberate failure injection before commit
            raise RuntimeError("Injected DB failure before orchestration commit!")
            session.commit()
        except RuntimeError:
            session.rollback()

        # Verify rollback: Zero partial state
        session.refresh(inv)
        assert inv.quantity == initial_qty
        orphan_order = session.execute(select(Order).filter_by(order_number=9992)).scalar_one_or_none()
        assert orphan_order is None


# ===========================================================================
# 4, 5: FINANCIAL ARITHMETIC & GST RULES
# ===========================================================================
def test_financial_arithmetic_half_up_rounding():
    # Test strict Half-Up rounding requirement (0.50->1, 1.50->2, 2.50->3, 10.50->11)
    assert round_half_up(0.50) == 1
    assert round_half_up(1.50) == 2
    assert round_half_up(2.50) == 3
    assert round_half_up(10.50) == 11


def test_discount_gst_pipeline_tax_on_taxable_value():
    items = [
        {"menu_item_id": uuid.uuid4(), "qty": 2, "unit_price": 500, "cgst_rate": 2.5, "sgst_rate": 2.5}
    ]
    # Gross Subtotal: 1000
    # Discount: 200 => Taxable: 800
    # GST at 5% of 800: 40 (CGST 20, SGST 20) - NOT 5% of 1000!
    # Parcel charge: 20
    # Raw total: 800 + 40 + 20 = 860
    fin = calculate_pos_financials(items, discount_amount=200, parcel_charge=20)
    assert fin["gross_subtotal"] == 1000
    assert fin["discount_amount"] == 200
    assert fin["taxable_value"] == 800
    assert fin["tax"] == 40
    assert fin["parcel_charge"] == 20
    assert fin["total"] == 860


# ===========================================================================
# I, J: UNDER-TENDER & OVER-TENDER
# ===========================================================================
def test_under_tender_rejection():
    # Bill = 1000, Paid = 100 => Must raise UnderTenderError
    with pytest.raises(UnderTenderError) as exc_info:
        validate_tender_and_change(bill_total=1000, paid_cash=100, paid_online=0, payment_method="cash")
    assert "Under-tendered" in str(exc_info.value)


def test_over_tender_and_change():
    # Bill = 850, Customer tenders 1000 cash => Captured = 850, Change = 150
    captured_cash, captured_online, change = validate_tender_and_change(
        bill_total=850, paid_cash=1000, paid_online=0, payment_method="cash"
    )
    assert captured_cash == 850
    assert captured_online == 0
    assert change == 150
    assert captured_cash + captured_online == 850  # Captured revenue matches bill


# ===========================================================================
# K, L: DISCOUNT GOVERNANCE & RBAC
# ===========================================================================
def test_excessive_discount_without_manager_pin_rejected(client, pos_setup):
    headers = auth_headers(client, email="cashier@example.com", password="CashierPass123!")  # cashier role
    client.post("/api/pos/shifts/open", json={"opening_cash": 1000}, headers=headers)

    # Subtotal is 500, Cashier requests 200 discount (40% - exceeds 5% / 100 cap) without PIN
    resp = client.post("/api/pos/orders", json={
        "channel": "takeaway",
        "items": [{"menu_item_id": pos_setup["item_id"], "qty": 1}],
        "discount_amount": 200,
        "discount_reason": "Cashier friend",
        "payment_method": "cash",
        "paid_cash": 1000,
    }, headers=headers)
    assert resp.status_code == 403
    assert "Manager PIN required" in resp.get_json()["message"]


def test_excessive_discount_with_manager_pin_accepted(client, pos_setup):
    headers = auth_headers(client)
    client.post("/api/pos/shifts/open", json={"opening_cash": 1000}, headers=headers)

    # With valid manager PIN (default "1234")
    resp = client.post("/api/pos/orders", json={
        "channel": "takeaway",
        "items": [{"menu_item_id": pos_setup["item_id"], "qty": 1}],
        "discount_amount": 200,
        "discount_reason": "Approved VIP Discount",
        "manager_pin": "1234",
        "payment_method": "cash",
        "paid_cash": 1000,
    }, headers=headers)
    assert resp.status_code == 201
    assert resp.get_json()["success"] is True


# ===========================================================================
# 8, 9, N: CASH MOVEMENTS & SHIFT LEDGER
# ===========================================================================
def test_cash_drop_and_payout_requires_authorization(client, pos_setup):
    headers = auth_headers(client)
    client.post("/api/pos/shifts/open", json={"opening_cash": 1000}, headers=headers)

    # Payout without manager PIN or owner role
    resp = client.post("/api/pos/shifts/cash-movement", json={
        "type": "PAYOUT",
        "amount": 300,
        "reason": "Milk purchase",
    }, headers=auth_headers(client, email="cashier@example.com", password="CashierPass123!"))
    assert resp.status_code == 403
    assert "requires manager approval" in resp.get_json()["message"]

    # Payout with manager PIN
    resp_approved = client.post("/api/pos/shifts/cash-movement", json={
        "type": "PAYOUT",
        "amount": 300,
        "reason": "Vendor Milk Purchase",
        "manager_pin": "1234",
    }, headers=auth_headers(client, email="cashier@example.com", password="CashierPass123!"))
    assert resp_approved.status_code == 201
    assert resp_approved.get_json()["success"] is True


def test_shift_cash_ledger_complete_formula(client, pos_setup):
    headers = auth_headers(client)
    # 1. Open shift with 2000
    client.post("/api/pos/shifts/open", json={"opening_cash": 2000}, headers=headers)

    # 2. Add cash sale of 500
    client.post("/api/pos/orders", json={
        "channel": "takeaway",
        "items": [{"menu_item_id": pos_setup["item_id"], "qty": 1}],
        "payment_method": "cash",
        "paid_cash": 600,  # tenders 600, bill 525, change 75, captured cash 525
    }, headers=headers)

    # 3. Add cash movement: Drop 500
    client.post("/api/pos/shifts/cash-movement", json={
        "type": "DROP",
        "amount": 500,
        "reason": "Safe Transfer",
        "manager_pin": "1234",
    }, headers=headers)

    # 4. Check shift expected cash
    curr = client.get("/api/pos/shifts/current", headers=headers).get_json()["shift"]
    # Expected: 2000 (opening) + 525 (cash sale) - 500 (drop) = 2025
    assert curr["expected_cash_now"] == 2000 + 525 - 500
    assert curr["cash_drops"] == 500


# ===========================================================================
# O, P: SHIFT OPEN TWICE / CLOSE TWICE
# ===========================================================================
def test_shift_open_and_close_idempotency(client):
    headers = auth_headers(client)

    # Open once
    res1 = client.post("/api/pos/shifts/open", json={"opening_cash": 1000}, headers=headers)
    assert res1.status_code == 201

    # Open second time while active => Conflict
    res2 = client.post("/api/pos/shifts/open", json={"opening_cash": 1000}, headers=headers)
    assert res2.status_code == 409

    # Close once
    res_c1 = client.post("/api/pos/shifts/close", json={"closing_cash_declared": 1000}, headers=headers)
    assert res_c1.status_code == 200

    # Close second time when no active shift => 404
    res_c2 = client.post("/api/pos/shifts/close", json={"closing_cash_declared": 1000}, headers=headers)
    assert res_c2.status_code == 404
