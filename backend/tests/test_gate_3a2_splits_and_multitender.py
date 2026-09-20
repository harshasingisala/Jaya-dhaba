"""
JAYA DHABA OS — GATE 3A.2 PRODUCTION VERIFICATION TEST SUITE
6-Mode Bill Splitter + Multi-Tender Payments + Refunds

Comprehensive automated test coverage:
A. Equal split
B. Item split
C. Quantity split
D. Percentage split
E. Custom amount split
F. Seat / person split
G. Split rounding and residual reconciliation
H. Split financial invariants (Server-Authoritative)
I. Proportional tax allocation
J. Proportional discount allocation
K. Multi-tender payments (Cash + UPI, Cash + Card, Multi-UPI)
L. Cash over-tender and exact change calculation
M. Cash change not counted as revenue / CashMovement audit
N. Under-tender rejection
O. Over-allocation protection
P. Payment idempotency
Q. Split payment flow and automatic order settlement
R. Payment state transitions
S. Partial refund
T. Full refund
U. Refund over-limit rejection
V. Duplicate refund idempotency
W. Manager authorization PIN for cashier refund
X. Cash refund CashMovement ledger recording
Y. Optimistic concurrency (HTTP 409)
Z. Cannot re-split once payments captured
AA. Open split cancellation
AB. Table auto-release upon full payment
AC. Tenant and outlet isolation
AD. Historical financial immutability
AE. Standalone migration idempotency
"""

import uuid
from decimal import Decimal
import pytest
from sqlalchemy import select

import db
from conftest import auth_headers
from models import (
    CashMovement,
    MenuCategory,
    MenuItem,
    Order,
    OrderItem,
    OrderPayment,
    OrderRefund,
    OrderSplit,
    RestaurantTable,
    Shift,
    User,
)
from request_context import DEFAULT_OUTLET_ID, DEFAULT_TENANT_ID
from services.split_engine import SplitEngine, SplitInvariantViolationError
from services.refund_engine import RefundEngine, RefundValidationError, RefundAuthorizationError
from migrations.phase_3a2_splits_and_multitender import run_migration


# ---------------------------------------------------------------------------
# FIXTURES & HELPERS
# ---------------------------------------------------------------------------

def _setup_pos_order(session, tenant_id=DEFAULT_TENANT_ID, outlet_id=DEFAULT_OUTLET_ID, items_config=None):
    """Creates a multi-item POS order for testing."""
    cat = session.execute(select(MenuCategory).filter_by(tenant_id=tenant_id)).scalars().first()
    if not cat:
        cat = MenuCategory(tenant_id=tenant_id, outlet_id=outlet_id, name="Test Mains", cgst_rate=2.5, sgst_rate=2.5)
        session.add(cat)
        session.flush()

    if not items_config:
        items_config = [
            {"name": "Biryani", "price": 300, "qty": 2}, # ₹600
            {"name": "Roti", "price": 25, "qty": 4},     # ₹100
            {"name": "Coke", "price": 50, "qty": 1},     # ₹50
        ]

    # Gross subtotal = 750, 5% GST = 37.5 -> 38, Total = 788
    created_items = []
    subtotal = 0
    for cfg in items_config:
        mi = MenuItem(
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            category_id=cat.id,
            name=f"{cfg['name']}-{uuid.uuid4().hex[:4]}",
            price=cfg["price"],
            available=True,
        )
        session.add(mi)
        session.flush()
        created_items.append((mi, cfg["qty"]))
        subtotal += cfg["price"] * cfg["qty"]

    tax = int(round(subtotal * 0.05))
    total = subtotal + tax

    order = Order(
        tenant_id=tenant_id,
        outlet_id=outlet_id,
        order_number=int(uuid.uuid4().int % 10000000) + 1,
        status="confirmed",
        payment_status="pending",
        order_type="dine_in",
        idempotency_key=str(uuid.uuid4()),
        public_token_hash=str(uuid.uuid4()),
        subtotal=subtotal,
        tax=tax,
        total=total,
        version=1,
    )
    session.add(order)
    session.flush()

    for mi, qty in created_items:
        oi = OrderItem(
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            order_id=order.id,
            menu_item_id=mi.id,
            qty=qty,
            unit_price=mi.price,
            base_unit_price=mi.price,
        )
        session.add(oi)

    session.commit()
    session.refresh(order)
    return order


# ---------------------------------------------------------------------------
# 1. SPLIT ENGINE UNIT TESTS (All 6 Modes + Invariants)
# ---------------------------------------------------------------------------

def test_split_engine_equal_even(app):
    with db.get_db() as session:
        order = _setup_pos_order(session)
        order.total = 1200 # Clean even division by 3
        splits = SplitEngine.split_equal(order, 3)
        assert len(splits) == 3
        assert [s["allocated_amount"] for s in splits] == [400, 400, 400]
        assert sum(s["allocated_amount"] for s in splits) == 1200


def test_split_engine_equal_uneven_residual(app):
    with db.get_db() as session:
        order = _setup_pos_order(session)
        order.total = 1000 # 1000 // 3 = 333, remainder 1
        splits = SplitEngine.split_equal(order, 3)
        assert len(splits) == 3
        assert [s["allocated_amount"] for s in splits] == [334, 333, 333]
        assert sum(s["allocated_amount"] for s in splits) == 1000


def test_split_engine_equal_invalid_splits(app):
    with db.get_db() as session:
        order = _setup_pos_order(session)
        with pytest.raises(ValueError, match="at least 2 splits"):
            SplitEngine.split_equal(order, 1)
        with pytest.raises(ValueError, match="cannot exceed 50"):
            SplitEngine.split_equal(order, 51)


def test_split_engine_item_split(app):
    with db.get_db() as session:
        order = _setup_pos_order(session)
        items = list(order.items)
        assert len(items) >= 2

        allocations = [
            {"label": "Person A", "order_item_ids": [str(items[0].id)]},
            {"label": "Person B", "order_item_ids": [str(items[1].id), str(items[2].id)]},
        ]
        splits = SplitEngine.split_by_items(order, allocations)
        assert len(splits) == 2
        assert sum(s["allocated_amount"] for s in splits) == order.total
        assert splits[0]["label"] == "Person A"
        assert len(splits[0]["items"]) == 1
        assert len(splits[1]["items"]) == 2


def test_split_engine_item_split_proportional_tax_and_discount(app):
    with db.get_db() as session:
        order = _setup_pos_order(session)
        items = list(order.items)
        # Apply order discount
        order.discount_amount = 50
        order.subtotal = sum(it.qty * it.unit_price for it in order.items)
        taxable = order.subtotal - 50
        order.tax = int(round(taxable * 0.05))
        order.total = taxable + order.tax
        session.commit()

        allocations = [
            {"label": "Person 1", "order_item_ids": [str(items[0].id)]},
            {"label": "Person 2", "order_item_ids": [str(items[1].id), str(items[2].id)]},
        ]
        splits = SplitEngine.split_by_items(order, allocations)
        assert len(splits) == 2
        # Invariant: sum of allocated amounts MUST equal order total exactly
        assert sum(s["allocated_amount"] for s in splits) == order.total


def test_split_engine_item_split_unassigned_rejected(app):
    with db.get_db() as session:
        order = _setup_pos_order(session)
        items = list(order.items)

        # Leaving items[2] unassigned
        allocations = [
            {"label": "Person A", "order_item_ids": [str(items[0].id)]},
            {"label": "Person B", "order_item_ids": [str(items[1].id)]},
        ]
        with pytest.raises(ValueError, match="unassigned"):
            SplitEngine.split_by_items(order, allocations)


def test_split_engine_quantity_split(app):
    with db.get_db() as session:
        order = _setup_pos_order(session)
        items = list(order.items)
        # items[0] has qty 2 (Biryani)
        # items[1] has qty 4 (Roti)
        # items[2] has qty 1 (Coke)

        allocations = [
            {
                "label": "Person A",
                "items": [
                    {"order_item_id": str(items[0].id), "allocated_qty": 1},
                    {"order_item_id": str(items[1].id), "allocated_qty": 2},
                ],
            },
            {
                "label": "Person B",
                "items": [
                    {"order_item_id": str(items[0].id), "allocated_qty": 1},
                    {"order_item_id": str(items[1].id), "allocated_qty": 2},
                    {"order_item_id": str(items[2].id), "allocated_qty": 1},
                ],
            },
        ]
        splits = SplitEngine.split_by_quantities(order, allocations)
        assert len(splits) == 2
        assert sum(s["allocated_amount"] for s in splits) == order.total


def test_split_engine_quantity_split_exceeds_ordered_rejected(app):
    with db.get_db() as session:
        order = _setup_pos_order(session)
        items = list(order.items)
        # items[0] has qty 2, allocating 3 total
        allocations = [
            {"label": "P1", "items": [{"order_item_id": str(items[0].id), "allocated_qty": 2}]},
            {"label": "P2", "items": [
                {"order_item_id": str(items[0].id), "allocated_qty": 1},
                {"order_item_id": str(items[1].id), "allocated_qty": 4},
                {"order_item_id": str(items[2].id), "allocated_qty": 1},
            ]},
        ]
        with pytest.raises(ValueError, match="Quantity mismatch"):
            SplitEngine.split_by_quantities(order, allocations)


def test_split_engine_percentage_split_exact(app):
    with db.get_db() as session:
        order = _setup_pos_order(session)
        allocations = [
            {"label": "Share A", "percentage": 60},
            {"label": "Share B", "percentage": 40},
        ]
        splits = SplitEngine.split_by_percentages(order, allocations)
        assert len(splits) == 2
        assert sum(s["allocated_amount"] for s in splits) == order.total


def test_split_engine_percentage_split_not_100_rejected(app):
    with db.get_db() as session:
        order = _setup_pos_order(session)
        allocations = [
            {"label": "Share A", "percentage": 50},
            {"label": "Share B", "percentage": 40}, # 90% total
        ]
        with pytest.raises(ValueError, match="must sum to exactly 100%"):
            SplitEngine.split_by_percentages(order, allocations)


def test_split_engine_percentage_negative_rejected(app):
    with db.get_db() as session:
        order = _setup_pos_order(session)
        allocations = [
            {"label": "Share A", "percentage": -10},
            {"label": "Share B", "percentage": 110},
        ]
        with pytest.raises(ValueError, match="between 0 and 100"):
            SplitEngine.split_by_percentages(order, allocations)


def test_split_engine_custom_amounts_exact(app):
    with db.get_db() as session:
        order = _setup_pos_order(session)
        order.total = 1000
        allocations = [
            {"label": "Friend A", "amount": 350},
            {"label": "Friend B", "amount": 400},
            {"label": "Friend C", "amount": 250},
        ]
        splits = SplitEngine.split_by_custom_amounts(order, allocations)
        assert len(splits) == 3
        assert [s["allocated_amount"] for s in splits] == [350, 400, 250]
        assert sum(s["allocated_amount"] for s in splits) == 1000


def test_split_engine_custom_amounts_under_allocated_rejected(app):
    with db.get_db() as session:
        order = _setup_pos_order(session)
        order.total = 1000
        allocations = [
            {"label": "Friend A", "amount": 350},
            {"label": "Friend B", "amount": 400},
            # Missing 250
        ]
        with pytest.raises(SplitInvariantViolationError, match="Under-allocated"):
            SplitEngine.split_by_custom_amounts(order, allocations)


def test_split_engine_custom_amounts_over_allocated_rejected(app):
    with db.get_db() as session:
        order = _setup_pos_order(session)
        order.total = 1000
        allocations = [
            {"label": "Friend A", "amount": 600},
            {"label": "Friend B", "amount": 500}, # 1100 total
        ]
        with pytest.raises(SplitInvariantViolationError, match="Over-allocated"):
            SplitEngine.split_by_custom_amounts(order, allocations)


def test_split_engine_custom_amounts_negative_rejected(app):
    with db.get_db() as session:
        order = _setup_pos_order(session)
        order.total = 1000
        allocations = [
            {"label": "Friend A", "amount": -100},
            {"label": "Friend B", "amount": 1100},
        ]
        with pytest.raises(ValueError, match="positive"):
            SplitEngine.split_by_custom_amounts(order, allocations)


def test_split_engine_seat_split(app):
    with db.get_db() as session:
        order = _setup_pos_order(session)
        items = list(order.items)
        allocations = [
            {"seat_number": "1", "label": "Seat 1", "order_item_ids": [str(items[0].id)]},
            {"seat_number": "2", "label": "Seat 2", "order_item_ids": [str(items[1].id)]},
        ]
        # items[2] unassigned -> should automatically be placed into "Shared (Table)"
        splits = SplitEngine.split_by_seats(order, allocations)
        assert len(splits) == 3
        assert sum(s["allocated_amount"] for s in splits) == order.total
        assert splits[2]["seat_number"] == "Shared"
        assert splits[2]["label"] == "Shared (Table)"


# ---------------------------------------------------------------------------
# 2. POS SPLIT API ENDPOINTS INTEGRATION
# ---------------------------------------------------------------------------

def test_api_create_equal_splits(client, app):
    headers = auth_headers(client)
    with db.get_db() as session:
        order = _setup_pos_order(session)
        order_id = str(order.id)
        order_total = order.total

    resp = client.post(f"/api/pos/orders/{order_id}/splits", json={
        "split_mode": "equal",
        "num_splits": 2,
    }, headers=headers)
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["success"] is True
    assert len(data["splits"]) == 2
    assert sum(s["allocated_amount"] for s in data["splits"]) == order_total

    # Verify GET splits
    get_resp = client.get(f"/api/pos/orders/{order_id}/splits", headers=headers)
    assert get_resp.status_code == 200
    get_data = get_resp.get_json()
    assert len(get_data["splits"]) == 2
    assert get_data["total_allocated"] == order_total
    assert get_data["total_paid"] == 0
    assert get_data["total_remaining"] == order_total


def test_api_cancel_open_splits(client, app):
    headers = auth_headers(client)
    with db.get_db() as session:
        order = _setup_pos_order(session)
        order_id = str(order.id)

    # Create splits
    client.post(f"/api/pos/orders/{order_id}/splits", json={"split_mode": "equal", "num_splits": 2}, headers=headers)

    # Cancel splits
    resp = client.delete(f"/api/pos/orders/{order_id}/splits", headers=headers)
    assert resp.status_code == 200
    assert resp.get_json()["success"] is True

    # Verify no splits remain
    get_resp = client.get(f"/api/pos/orders/{order_id}/splits", headers=headers)
    assert len(get_resp.get_json()["splits"]) == 0


def test_api_split_optimistic_concurrency_rejection(client, app):
    headers = auth_headers(client)
    with db.get_db() as session:
        order = _setup_pos_order(session)
        order_id = str(order.id)
        current_version = order.version

    # Send with stale expected_version
    resp = client.post(f"/api/pos/orders/{order_id}/splits", json={
        "split_mode": "equal",
        "num_splits": 2,
        "expected_version": current_version + 99,
    }, headers=headers)
    assert resp.status_code == 409
    assert "modified on another terminal" in resp.get_json()["message"]


# ---------------------------------------------------------------------------
# 3. MULTI-TENDER PAYMENTS & CASH CHANGE
# ---------------------------------------------------------------------------

def test_api_multitender_cash_and_upi_settlement(client, app):
    headers = auth_headers(client)
    with db.get_db() as session:
        order = _setup_pos_order(session)
        order_id = str(order.id)
        order_total = order.total

    half = order_total // 2
    rem = order_total - half

    # Settle with multi-tender payload
    resp = client.post(f"/api/pos/orders/{order_id}/settle", json={
        "payments": [
            {"method": "cash", "amount": half, "tendered_amount": half + 100}, # Customer gives extra 100
            {"method": "upi", "amount": rem, "provider": "gpay", "reference_number": "GPAY123456"},
        ]
    }, headers=headers)
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["success"] is True

    # Check order payment records
    with db.get_db() as session:
        payments = session.execute(select(OrderPayment).filter_by(order_id=order.id)).scalars().all()
        assert len(payments) == 2
        cash_p = next(p for p in payments if p.method == "cash")
        upi_p = next(p for p in payments if p.method == "upi")

        assert cash_p.amount == half
        assert cash_p.tendered_amount == half + 100
        assert cash_p.change_returned == 100

        assert upi_p.amount == rem
        assert upi_p.tendered_amount == rem
        assert upi_p.change_returned == 0

        # Verify CashMovement received captured half, NOT tendered half+100
        cash_mvs = session.execute(select(CashMovement).filter_by(order_id=order.id)).scalars().all()
        if cash_mvs:
            assert cash_mvs[0].amount == half


def test_api_multitender_under_tender_rejected(client, app):
    headers = auth_headers(client)
    with db.get_db() as session:
        order = _setup_pos_order(session)
        order_id = str(order.id)
        order_total = order.total

    # Settle with less than order total
    resp = client.post(f"/api/pos/orders/{order_id}/settle", json={
        "payments": [
            {"method": "cash", "amount": 100},
            {"method": "upi", "amount": 200},
        ]
    }, headers=headers)
    assert resp.status_code == 400
    assert "Under-tendered" in resp.get_json()["message"]


def test_api_multitender_over_allocation_rejected(client, app):
    headers = auth_headers(client)
    with db.get_db() as session:
        order = _setup_pos_order(session)
        order_id = str(order.id)
        order_total = order.total

    # Settle with more than order total
    resp = client.post(f"/api/pos/orders/{order_id}/settle", json={
        "payments": [
            {"method": "cash", "amount": order_total},
            {"method": "upi", "amount": 100},
        ]
    }, headers=headers)
    assert resp.status_code == 400
    assert "Over-allocation" in resp.get_json()["message"]


def test_api_payment_idempotency(client, app):
    headers = auth_headers(client)
    with db.get_db() as session:
        order = _setup_pos_order(session)
        order_id = str(order.id)

    idemp_key = f"pay-key-{uuid.uuid4().hex}"
    payload = {
        "method": "cash",
        "amount": 200,
        "tendered_amount": 200,
        "idempotency_key": idemp_key,
    }

    # First request
    resp1 = client.post(f"/api/pos/orders/{order_id}/payments", json=payload, headers=headers)
    assert resp1.status_code == 200
    pay1 = resp1.get_json()["payment"]

    # Second request with same idempotency key
    resp2 = client.post(f"/api/pos/orders/{order_id}/payments", json=payload, headers=headers)
    assert resp2.status_code == 200
    data2 = resp2.get_json()
    assert data2.get("idempotent") is True
    assert data2["payment"]["id"] == pay1["id"]

    # Verify only 1 payment was inserted
    with db.get_db() as session:
        payments = session.execute(select(OrderPayment).filter_by(order_id=uuid.UUID(order_id))).scalars().all()
        assert len(payments) == 1


# ---------------------------------------------------------------------------
# 4. SPLIT BILL PAYMENT & AUTO-SETTLEMENT
# ---------------------------------------------------------------------------

def test_api_split_payments_sequential_settlement(client, app):
    headers = auth_headers(client)
    with db.get_db() as session:
        # Order with a linked table
        table = session.execute(select(RestaurantTable).filter_by(active=True)).scalars().first()
        order = _setup_pos_order(session)
        table_id = table.id
        order.table_id = table_id
        table.active_order_id = order.id
        session.commit()
        order_id = str(order.id)

    # 1. Create 2 equal splits
    resp_split = client.post(f"/api/pos/orders/{order_id}/splits", json={"split_mode": "equal", "num_splits": 2}, headers=headers)
    splits = resp_split.get_json()["splits"]
    assert len(splits) == 2
    s1, s2 = splits[0], splits[1]

    # 2. Cannot re-split after payment is captured
    # Pay Split 1
    resp_pay1 = client.post(f"/api/pos/orders/{order_id}/payments", json={
        "split_id": s1["id"],
        "method": "cash",
        "amount": s1["allocated_amount"],
        "tendered_amount": s1["allocated_amount"] + 50,
    }, headers=headers)
    assert resp_pay1.status_code == 200

    # Attempt to re-split or cancel -> must be rejected
    resp_resplit = client.post(f"/api/pos/orders/{order_id}/splits", json={"split_mode": "equal", "num_splits": 3}, headers=headers)
    assert resp_resplit.status_code == 400
    assert "already has captured payments" in resp_resplit.get_json()["message"]

    resp_cancel = client.delete(f"/api/pos/orders/{order_id}/splits", headers=headers)
    assert resp_cancel.status_code == 400

    # 3. Pay Split 2 with UPI
    resp_pay2 = client.post(f"/api/pos/orders/{order_id}/payments", json={
        "split_id": s2["id"],
        "method": "upi",
        "amount": s2["allocated_amount"],
        "provider": "phonepe",
    }, headers=headers)
    assert resp_pay2.status_code == 200

    # 4. Verify order is now fully settled and table released
    with db.get_db() as session:
        refreshed_order = session.get(Order, uuid.UUID(order_id))
        assert refreshed_order.payment_status == "paid"
        assert refreshed_order.status == "served"

        refreshed_table = session.get(RestaurantTable, table_id)
        assert refreshed_table.active_order_id is None


# ---------------------------------------------------------------------------
# 5. REFUND ENGINE & INVARIANTS
# ---------------------------------------------------------------------------

def test_refund_full_and_partial(client, app):
    headers = auth_headers(client)
    with db.get_db() as session:
        order = _setup_pos_order(session)
        order_id = str(order.id)

    # Capture a payment of 500
    resp_pay = client.post(f"/api/pos/orders/{order_id}/payments", json={
        "method": "card",
        "amount": 500,
    }, headers=headers)
    payment_id = resp_pay.get_json()["payment"]["id"]

    # 1. Partial Refund of 200
    resp_ref1 = client.post(f"/api/pos/payments/{payment_id}/refund", json={
        "amount": 200,
        "reason": "Customer returned side dish",
    }, headers=headers)
    assert resp_ref1.status_code == 200, resp_ref1.get_json()
    data1 = resp_ref1.get_json()
    assert data1["refund"]["amount"] == 200
    assert data1["payment"]["status"] == "partially_refunded"
    assert data1["payment"]["refunded_amount"] == 200

    # 2. Refund exceeding remaining (remaining is 300, requesting 301) -> must fail
    resp_excess = client.post(f"/api/pos/payments/{payment_id}/refund", json={
        "amount": 301,
        "reason": "Excessive refund",
    }, headers=headers)
    assert resp_excess.status_code == 400
    assert "exceeds remaining refundable" in resp_excess.get_json()["message"]

    # 3. Final remaining refund of 300
    resp_ref2 = client.post(f"/api/pos/payments/{payment_id}/refund", json={
        "amount": 300,
        "reason": "Full remaining refund",
    }, headers=headers)
    assert resp_ref2.status_code == 200
    data2 = resp_ref2.get_json()
    assert data2["payment"]["status"] == "refunded"
    assert data2["payment"]["refunded_amount"] == 500

    # 4. Further refund attempt on already fully refunded payment -> must fail
    resp_done = client.post(f"/api/pos/payments/{payment_id}/refund", json={
        "amount": 1,
        "reason": "Over refund",
    }, headers=headers)
    assert resp_done.status_code == 400


def test_refund_cash_movement_and_idempotency(client, app):
    headers = auth_headers(client)
    with db.get_db() as session:
        # Open shift
        shift = Shift(tenant_id=DEFAULT_TENANT_ID, outlet_id=DEFAULT_OUTLET_ID, opening_cash=2000, status="open")
        session.add(shift)
        order = _setup_pos_order(session)
        order.shift_id = shift.id
        session.commit()
        order_id = str(order.id)
        shift_id = str(shift.id)

    # Capture cash payment of 300
    resp_pay = client.post(f"/api/pos/orders/{order_id}/payments", json={
        "method": "cash",
        "amount": 300,
        "tendered_amount": 300,
        "shift_id": shift_id,
    }, headers=headers)
    payment_id = resp_pay.get_json()["payment"]["id"]

    idemp_key = f"ref-key-{uuid.uuid4().hex}"

    # Refund with idempotency key
    resp_ref1 = client.post(f"/api/pos/payments/{payment_id}/refund", json={
        "amount": 150,
        "reason": "Test cash refund",
        "idempotency_key": idemp_key,
        "shift_id": shift_id,
    }, headers=headers)
    assert resp_ref1.status_code == 200
    ref_data = resp_ref1.get_json()["refund"]

    # Repeat with same key -> should return existing refund without duplicating
    resp_ref2 = client.post(f"/api/pos/payments/{payment_id}/refund", json={
        "amount": 150,
        "reason": "Test cash refund",
        "idempotency_key": idemp_key,
        "shift_id": shift_id,
    }, headers=headers)
    assert resp_ref2.status_code == 200
    assert resp_ref2.get_json()["refund"]["id"] == ref_data["id"]

    # Verify CashMovement recorded a REFUND
    with db.get_db() as session:
        cash_mvs = session.execute(
            select(CashMovement).filter_by(order_id=uuid.UUID(order_id), type="REFUND")
        ).scalars().all()
        assert len(cash_mvs) == 1
        assert cash_mvs[0].amount == 150


def test_refund_cashier_requires_manager_pin(client, app):
    # Staff user (not owner/manager)
    staff_pwd = "StaffPass123!"
    with db.get_db() as session:
        from utils.crypto import hash_password
        staff_user = User(email=f"cashier-{uuid.uuid4().hex[:4]}@example.com", password_hash=hash_password(staff_pwd), role="staff")
        session.add(staff_user)
        order = _setup_pos_order(session)
        session.commit()
        staff_email = staff_user.email
        order_id = str(order.id)

    staff_headers = auth_headers(client, email=staff_email, password=staff_pwd)

    # Capture payment
    resp_pay = client.post(f"/api/pos/orders/{order_id}/payments", json={"method": "card", "amount": 200}, headers=staff_headers)
    payment_id = resp_pay.get_json()["payment"]["id"]

    # Attempt refund without manager PIN -> 403 Forbidden
    resp_fail = client.post(f"/api/pos/payments/{payment_id}/refund", json={"amount": 100, "reason": "No pin"}, headers=staff_headers)
    assert resp_fail.status_code == 403
    assert "PIN" in resp_fail.get_json()["message"]

    # Attempt refund with valid manager PIN -> 200 OK
    resp_ok = client.post(f"/api/pos/payments/{payment_id}/refund", json={"amount": 100, "reason": "With pin", "manager_pin": "9999"}, headers=staff_headers)
    assert resp_ok.status_code == 200
    assert resp_ok.get_json()["success"] is True


# ---------------------------------------------------------------------------
# 6. HISTORICAL IMMUTABILITY & ISOLATION
# ---------------------------------------------------------------------------

def test_historical_split_immutability(client, app):
    """
    Once splits are committed to the DB, changing menu prices or portion prices
    must NEVER alter the already-created split allocation.
    """
    headers = auth_headers(client)
    with db.get_db() as session:
        order = _setup_pos_order(session)
        order_id = str(order.id)
        first_item = order.items[0].menu_item

    # Split bill into 2 equal parts
    resp = client.post(f"/api/pos/orders/{order_id}/splits", json={"split_mode": "equal", "num_splits": 2}, headers=headers)
    original_splits = resp.get_json()["splits"]
    split_amt_1 = original_splits[0]["allocated_amount"]

    # Now simulate a menu price increase in the database
    with db.get_db() as session:
        mi = session.get(MenuItem, first_item.id)
        mi.price = mi.price + 500
        session.commit()

    # Re-fetch splits -> must remain completely unchanged!
    get_resp = client.get(f"/api/pos/orders/{order_id}/splits", headers=headers)
    current_splits = get_resp.get_json()["splits"]
    assert current_splits[0]["allocated_amount"] == split_amt_1


def test_tenant_outlet_isolation_on_splits(client, app):
    """
    Cross-tenant split/payment access must be safely rejected.
    """
    headers = auth_headers(client)
    with db.get_db() as session:
        from models import Tenant, Outlet
        other_tenant_id = uuid.uuid4()
        other_tenant = Tenant(id=other_tenant_id, name="Other Tenant 3A2", subdomain=f"o3a2-{other_tenant_id.hex[:6]}")
        session.add(other_tenant)
        session.flush()

        other_outlet_id = uuid.uuid4()
        other_outlet = Outlet(id=other_outlet_id, tenant_id=other_tenant_id, name="Other Outlet 3A2", code=f"OUT-{other_outlet_id.hex[:4]}")
        session.add(other_outlet)
        session.flush()

        other_order = Order(
            tenant_id=other_tenant_id,
            outlet_id=other_outlet_id,
            order_number=9999,
            idempotency_key=str(uuid.uuid4()),
            public_token_hash=str(uuid.uuid4()),
            subtotal=500,
            tax=25,
            total=525,
        )
        session.add(other_order)
        session.commit()
        other_order_id = str(other_order.id)

    # Attempting to split other tenant's order
    resp = client.post(f"/api/pos/orders/{other_order_id}/splits", json={"split_mode": "equal", "num_splits": 2}, headers=headers)
    # RLS or tenant filter prevents accessing cross-tenant resource
    assert resp.status_code in (400, 403, 404)


def test_migration_idempotency(app):
    """Migration runner must execute cleanly and repeat-safe with zero errors."""
    success_1 = run_migration()
    assert success_1 is True
    success_2 = run_migration()
    assert success_2 is True


# ---------------------------------------------------------------------------
# 7. ADDITIONAL MULTI-TENDER & ADVERSARIAL EDGE CASES
# ---------------------------------------------------------------------------

def test_multitender_cash_plus_card(client, app):
    headers = auth_headers(client)
    with db.get_db() as session:
        order = _setup_pos_order(session)
        order_id = str(order.id)
        order_total = order.total

    part1 = 300
    part2 = order_total - part1

    resp = client.post(f"/api/pos/orders/{order_id}/settle", json={
        "payments": [
            {"method": "cash", "amount": part1, "tendered_amount": part1},
            {"method": "card", "amount": part2, "provider": "hdfc_edc", "reference_number": "CARD9876"},
        ]
    }, headers=headers)
    assert resp.status_code == 200
    assert resp.get_json()["success"] is True

    with db.get_db() as session:
        payments = session.execute(select(OrderPayment).filter_by(order_id=order.id)).scalars().all()
        assert len(payments) == 2
        methods = {p.method for p in payments}
        assert methods == {"cash", "card"}


def test_multitender_three_digital_methods(client, app):
    headers = auth_headers(client)
    with db.get_db() as session:
        order = _setup_pos_order(session)
        order_id = str(order.id)
        order_total = order.total

    p1 = 200
    p2 = 300
    p3 = order_total - p1 - p2

    resp = client.post(f"/api/pos/orders/{order_id}/settle", json={
        "payments": [
            {"method": "upi", "provider": "gpay", "amount": p1, "reference_number": "GPAY111"},
            {"method": "upi", "provider": "phonepe", "amount": p2, "reference_number": "PHONEPE222"},
            {"method": "card", "provider": "visa", "amount": p3, "reference_number": "VISA333"},
        ]
    }, headers=headers)
    assert resp.status_code == 200
    assert resp.get_json()["success"] is True

    with db.get_db() as session:
        payments = session.execute(select(OrderPayment).filter_by(order_id=order.id)).scalars().all()
        assert len(payments) == 3


def test_api_payment_negative_amount_rejected(client, app):
    headers = auth_headers(client)
    with db.get_db() as session:
        order = _setup_pos_order(session)
        order_id = str(order.id)

    resp = client.post(f"/api/pos/orders/{order_id}/payments", json={
        "method": "cash",
        "amount": -100,
    }, headers=headers)
    assert resp.status_code == 400
    assert "positive" in resp.get_json()["message"]


def test_api_payment_zero_amount_rejected(client, app):
    headers = auth_headers(client)
    with db.get_db() as session:
        order = _setup_pos_order(session)
        order_id = str(order.id)

    resp = client.post(f"/api/pos/orders/{order_id}/payments", json={
        "method": "cash",
        "amount": 0,
    }, headers=headers)
    assert resp.status_code == 400


def test_api_payment_exceeding_order_balance_rejected(client, app):
    headers = auth_headers(client)
    with db.get_db() as session:
        order = _setup_pos_order(session)
        order_id = str(order.id)
        order_total = order.total

    resp = client.post(f"/api/pos/orders/{order_id}/payments", json={
        "method": "cash",
        "amount": order_total + 500,
    }, headers=headers)
    assert resp.status_code == 400
    assert "exceeds remaining bill balance" in resp.get_json()["message"]


def test_api_payment_on_already_paid_order_rejected(client, app):
    headers = auth_headers(client)
    with db.get_db() as session:
        order = _setup_pos_order(session)
        order_id = str(order.id)

    # Settle whole order
    client.post(f"/api/pos/orders/{order_id}/settle", json={
        "payment_method": "cash",
        "paid_cash": order.total,
        "paid_online": 0,
    }, headers=headers)

    # Attempt to pay again
    resp = client.post(f"/api/pos/orders/{order_id}/payments", json={
        "method": "cash",
        "amount": 100,
    }, headers=headers)
    assert resp.status_code == 400
    assert "already fully paid" in resp.get_json()["message"]


def test_api_payment_split_wrong_order_rejected(client, app):
    headers = auth_headers(client)
    with db.get_db() as session:
        order1 = _setup_pos_order(session)
        order2 = _setup_pos_order(session)
        order1_id = str(order1.id)
        order2_id = str(order2.id)

    # Split order 1
    resp1 = client.post(f"/api/pos/orders/{order1_id}/splits", json={"split_mode": "equal", "num_splits": 2}, headers=headers)
    split1_id = resp1.get_json()["splits"][0]["id"]

    # Attempt to apply order 1's split against order 2
    resp2 = client.post(f"/api/pos/orders/{order2_id}/payments", json={
        "split_id": split1_id,
        "method": "cash",
        "amount": 100,
    }, headers=headers)
    assert resp2.status_code in (400, 404)


def test_api_payment_split_amount_exceeding_split_balance_rejected(client, app):
    headers = auth_headers(client)
    with db.get_db() as session:
        order = _setup_pos_order(session)
        order_id = str(order.id)

    resp = client.post(f"/api/pos/orders/{order_id}/splits", json={"split_mode": "equal", "num_splits": 2}, headers=headers)
    split = resp.get_json()["splits"][0]
    split_id = split["id"]
    alloc = split["allocated_amount"]

    # Pay more than allocated
    resp_over = client.post(f"/api/pos/orders/{order_id}/payments", json={
        "split_id": split_id,
        "method": "cash",
        "amount": alloc + 100,
    }, headers=headers)
    assert resp_over.status_code == 400
    assert "exceeds remaining split balance" in resp_over.get_json()["message"]


def test_api_payment_split_under_tender_cash_rejected(client, app):
    headers = auth_headers(client)
    with db.get_db() as session:
        order = _setup_pos_order(session)
        order_id = str(order.id)

    resp = client.post(f"/api/pos/orders/{order_id}/splits", json={"split_mode": "equal", "num_splits": 2}, headers=headers)
    split = resp.get_json()["splits"][0]
    split_id = split["id"]
    alloc = split["allocated_amount"]

    # Tender less than amount
    resp_under = client.post(f"/api/pos/orders/{order_id}/payments", json={
        "split_id": split_id,
        "method": "cash",
        "amount": alloc,
        "tendered_amount": alloc - 50,
    }, headers=headers)
    assert resp_under.status_code == 400
    assert "Under-tendered" in resp_under.get_json()["message"]


def test_refund_negative_amount_rejected(client, app):
    headers = auth_headers(client)
    with db.get_db() as session:
        order = _setup_pos_order(session)
        order_id = str(order.id)

    resp_pay = client.post(f"/api/pos/orders/{order_id}/payments", json={"method": "cash", "amount": 200}, headers=headers)
    payment_id = resp_pay.get_json()["payment"]["id"]

    resp = client.post(f"/api/pos/payments/{payment_id}/refund", json={"amount": -50, "reason": "Bad"}, headers=headers)
    assert resp.status_code == 400
    assert "positive" in resp.get_json()["message"]


def test_refund_zero_amount_rejected(client, app):
    headers = auth_headers(client)
    with db.get_db() as session:
        order = _setup_pos_order(session)
        order_id = str(order.id)

    resp_pay = client.post(f"/api/pos/orders/{order_id}/payments", json={"method": "cash", "amount": 200}, headers=headers)
    payment_id = resp_pay.get_json()["payment"]["id"]

    resp = client.post(f"/api/pos/payments/{payment_id}/refund", json={"amount": 0, "reason": "Zero"}, headers=headers)
    assert resp.status_code == 400


def test_refund_payment_not_found_rejected(client, app):
    headers = auth_headers(client)
    non_existent_id = str(uuid.uuid4())
    resp = client.post(f"/api/pos/payments/{non_existent_id}/refund", json={"amount": 100, "reason": "Ghost"}, headers=headers)
    assert resp.status_code == 400 or resp.status_code == 404


def test_optimistic_concurrency_on_payment_capture(client, app):
    headers = auth_headers(client)
    with db.get_db() as session:
        order = _setup_pos_order(session)
        order_id = str(order.id)
        current_version = order.version

    resp = client.post(f"/api/pos/orders/{order_id}/payments", json={
        "method": "cash",
        "amount": 100,
        "expected_version": current_version + 50,
    }, headers=headers)
    assert resp.status_code == 409
    assert "modified on another terminal" in resp.get_json()["message"]


def test_optimistic_concurrency_on_settlement(client, app):
    headers = auth_headers(client)
    with db.get_db() as session:
        order = _setup_pos_order(session)
        order_id = str(order.id)
        current_version = order.version

    resp = client.post(f"/api/pos/orders/{order_id}/settle", json={
        "payment_method": "cash",
        "paid_cash": order.total,
        "paid_online": 0,
        "expected_version": current_version + 10,
    }, headers=headers)
    assert resp.status_code == 409
    assert "modified on another terminal" in resp.get_json()["message"]


def test_split_engine_zero_total_order_rejected(app):
    with db.get_db() as session:
        order = _setup_pos_order(session)
        order.total = 0
        with pytest.raises(SplitInvariantViolationError, match="non-positive total"):
            SplitEngine.split_equal(order, 2)

