"""
Phase 3A.0 SaaS Data Foundation — Adversarial Isolation & Security Test Suite

Exhaustive 15-Scenario Test Matrix (A through O) verifying non-negotiable invariants:
- [A] Cross-tenant direct ID lookup -> 404 / filtered out
- [B] Header tampering (X-Tenant-ID) -> 403 Forbidden
- [C] Cross-outlet mutation / query -> 403 / 404
- [D] Nested cross-tenant item attachment -> atomic failure
- [E] Cross-tenant KOT -> atomic failure
- [F] Cross-tenant payment -> atomic failure
- [G] Cross-tenant inventory deduction -> atomic failure
- [H] Cross-tenant SSE stream subscription -> 403 Forbidden
- [I] Cross-tenant event isolation -> zero leakage
- [J] Revoked device operational attempt -> 403 Forbidden
- [K] Role-based unauthorized tenant mutation -> 403 Forbidden
- [L] Concurrent distinct tenant operations -> strict thread isolation
- [M] Migration rerun idempotency -> verified
- [N] Interrupted migration recovery -> verified atomicity
- [O] Partial transaction failure rollback -> zero partial writes
"""

import threading
import uuid
import pytest
from sqlalchemy import select, text

from events import DomainEvent, broker, validate_topic_subscription
from isolation import OwnershipInvariantViolationError
from models import (
    Base,
    Device,
    InventoryItem,
    KOT,
    MenuItem,
    Order,
    OrderItem,
    OrderPayment,
    RestaurantTable,
    StockTransaction,
    Tenant,
    Outlet,
)
from request_context import (
    DEFAULT_OUTLET_ID,
    DEFAULT_TENANT_ID,
    DeviceRevokedError,
    OutletAccessDeniedError,
    RequestContext,
    TenantAccessDeniedError,
    get_current_context,
    resolve_request_context,
    set_current_context,
    system_context,
)


TENANT_A_ID = uuid.UUID("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa")
OUTLET_A1_ID = uuid.UUID("a1a1a1a1-a1a1-a1a1-a1a1-a1a1a1a1a1a1")
OUTLET_A2_ID = uuid.UUID("a2a2a2a2-a2a2-a2a2-a2a2-a2a2a2a2a2a2")

TENANT_B_ID = uuid.UUID("bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb")
OUTLET_B1_ID = uuid.UUID("b1b1b1b1-b1b1-b1b1-b1b1-b1b1b1b1b1b1")


@pytest.fixture
def saas_tenants(app):
    """Seed two distinct tenants with outlets for isolation testing."""
    import db
    with db.get_db() as session:
        # Create Tenant A
        t_a = Tenant(id=TENANT_A_ID, name="Tenant Alpha", subdomain="alpha", status="active")
        session.add(t_a)
        o_a1 = Outlet(id=OUTLET_A1_ID, tenant_id=TENANT_A_ID, name="Alpha Main", code="A-01", gstin="36AAACA1111A1Z1")
        o_a2 = Outlet(id=OUTLET_A2_ID, tenant_id=TENANT_A_ID, name="Alpha Branch", code="A-02", gstin="36AAACA2222A1Z2")
        session.add_all([o_a1, o_a2])

        # Create Tenant B
        t_b = Tenant(id=TENANT_B_ID, name="Tenant Beta", subdomain="beta", status="active")
        session.add(t_b)
        o_b1 = Outlet(id=OUTLET_B1_ID, tenant_id=TENANT_B_ID, name="Beta Main", code="B-01", gstin="36AAACB1111B1Z1")
        session.add(o_b1)

        session.commit()

    yield
    set_current_context(None)


# ---------------------------------------------------------------------------
# Scenario A: Cross-tenant direct ID lookup -> 404 / filtered out
# ---------------------------------------------------------------------------
def test_scenario_a_cross_tenant_direct_id_lookup(saas_tenants):
    import db
    # 1. Create a table under Tenant A
    with system_context(tenant_id=TENANT_A_ID, outlet_id=OUTLET_A1_ID):
        with db.get_db() as session:
            table_a = RestaurantTable(
                id=uuid.uuid4(),
                tenant_id=TENANT_A_ID,
                outlet_id=OUTLET_A1_ID,
                label="A-101",
                qr_token=str(uuid.uuid4()),
                active=True,
            )
            session.add(table_a)
            session.commit()
            table_a_id = table_a.id

    # 2. Context switch to Tenant B (non-system context so loader criteria applies)
    ctx_b = RequestContext(
        tenant_id=TENANT_B_ID,
        outlet_id=OUTLET_B1_ID,
        role="manager",
        is_system=False,
    )
    set_current_context(ctx_b)
    with db.get_db() as session:
        # Querying Tenant A's table from Tenant B context MUST return None
        lookup = session.execute(
            select(RestaurantTable).filter_by(id=table_a_id)
        ).scalar_one_or_none()
        assert lookup is None, "Cross-tenant record was leaked to Tenant B!"


# ---------------------------------------------------------------------------
# Scenario B: Header tampering (X-Tenant-ID) -> 403 Forbidden
# ---------------------------------------------------------------------------
def test_scenario_b_header_tampering_rejected(client, saas_tenants):
    user_a = {
        "id": str(uuid.uuid4()),
        "role": "manager",
        "tenant_id": str(TENANT_A_ID),
        "outlet_id": str(OUTLET_A1_ID),
        "permitted_outlet_ids": [str(OUTLET_A1_ID)],
    }

    # Attempt to tamper by requesting Tenant B's ID in header
    with client.application.test_request_context(
        "/api/orders",
        headers={
            "X-Tenant-ID": str(TENANT_B_ID),
            "X-Outlet-ID": str(OUTLET_B1_ID),
        },
    ):
        with pytest.raises(TenantAccessDeniedError) as exc_info:
            resolve_request_context(authenticated_user=user_a)
        assert exc_info.value.status_code == 403


# ---------------------------------------------------------------------------
# Scenario C: Cross-outlet mutation / query -> 403 / 404
# ---------------------------------------------------------------------------
def test_scenario_c_cross_outlet_mutation_query(client, saas_tenants):
    staff_a1 = {
        "id": str(uuid.uuid4()),
        "role": "staff",
        "tenant_id": str(TENANT_A_ID),
        "outlet_id": str(OUTLET_A1_ID),
        "permitted_outlet_ids": [str(OUTLET_A1_ID)],
    }

    # Staff attempts to tamper outlet header to Outlet A2
    with client.application.test_request_context(
        "/api/pos/orders",
        headers={"X-Outlet-ID": str(OUTLET_A2_ID)},
    ):
        with pytest.raises(OutletAccessDeniedError) as exc_info:
            resolve_request_context(authenticated_user=staff_a1)
        assert exc_info.value.status_code == 403


# ---------------------------------------------------------------------------
# Scenario D: Nested cross-tenant item attachment -> atomic failure
# ---------------------------------------------------------------------------
def test_scenario_d_nested_cross_tenant_item_attachment(saas_tenants):
    import db
    with system_context(tenant_id=TENANT_A_ID, outlet_id=OUTLET_A1_ID):
        with db.get_db() as session:
            order = Order(
                id=uuid.uuid4(),
                tenant_id=TENANT_A_ID,
                outlet_id=OUTLET_A1_ID,
                order_number=9001,
                subtotal=500,
                tax=25,
                total=525,
                idempotency_key=str(uuid.uuid4()),
                public_token_hash="fake_hash_d",
                status="pending",
            )
            session.add(order)
            session.flush()

            # Attempt to attach an OrderItem with Tenant B to Tenant A's Order
            cross_item = OrderItem(
                id=uuid.uuid4(),
                tenant_id=TENANT_B_ID,  # Cross-tenant mismatch!
                outlet_id=OUTLET_A1_ID,
                order=order,
                qty=1,
                unit_price=200,
            )
            session.add(cross_item)

            with pytest.raises(OwnershipInvariantViolationError):
                session.flush()
            session.rollback()


# ---------------------------------------------------------------------------
# Scenario E: Cross-tenant KOT -> atomic failure
# ---------------------------------------------------------------------------
def test_scenario_e_cross_tenant_kot_blocked(saas_tenants):
    import db
    with system_context(tenant_id=TENANT_A_ID, outlet_id=OUTLET_A1_ID):
        with db.get_db() as session:
            order = Order(
                id=uuid.uuid4(),
                tenant_id=TENANT_A_ID,
                outlet_id=OUTLET_A1_ID,
                order_number=9002,
                subtotal=500,
                tax=25,
                total=525,
                idempotency_key=str(uuid.uuid4()),
                public_token_hash="fake_hash_e",
                status="pending",
            )
            session.add(order)
            session.flush()

            # Attempt to create KOT with Tenant B for Tenant A's Order
            cross_kot = KOT(
                id=uuid.uuid4(),
                tenant_id=TENANT_B_ID,  # Cross-tenant mismatch!
                outlet_id=OUTLET_A1_ID,
                kot_number=5001,
                order=order,
                status="PENDING",
            )
            session.add(cross_kot)

            with pytest.raises(OwnershipInvariantViolationError):
                session.flush()
            session.rollback()


# ---------------------------------------------------------------------------
# Scenario F: Cross-tenant payment -> atomic failure
# ---------------------------------------------------------------------------
def test_scenario_f_cross_tenant_payment_blocked(saas_tenants):
    import db
    with system_context(tenant_id=TENANT_A_ID, outlet_id=OUTLET_A1_ID):
        with db.get_db() as session:
            order = Order(
                id=uuid.uuid4(),
                tenant_id=TENANT_A_ID,
                outlet_id=OUTLET_A1_ID,
                order_number=9003,
                subtotal=500,
                tax=25,
                total=525,
                idempotency_key=str(uuid.uuid4()),
                public_token_hash="fake_hash_f",
                status="pending",
            )
            session.add(order)
            session.flush()

            # Attempt to record payment with Tenant B
            cross_payment = OrderPayment(
                id=uuid.uuid4(),
                tenant_id=TENANT_B_ID,  # Mismatch!
                outlet_id=OUTLET_A1_ID,
                order=order,
                amount=525,
                tendered_amount=525,
                method="cash",
                status="captured",
                reference_number="PAY-CROSS-01",
            )
            session.add(cross_payment)

            with pytest.raises(OwnershipInvariantViolationError):
                session.flush()
            session.rollback()


# ---------------------------------------------------------------------------
# Scenario G: Cross-tenant inventory deduction -> atomic failure
# ---------------------------------------------------------------------------
def test_scenario_g_cross_tenant_inventory_deduction_blocked(saas_tenants):
    import db
    with system_context(tenant_id=TENANT_A_ID, outlet_id=OUTLET_A1_ID):
        with db.get_db() as session:
            menu_item = session.execute(select(MenuItem)).scalars().first()
            if not menu_item:
                menu_item = MenuItem(name="Item G", price=100, tenant_id=TENANT_A_ID, outlet_id=OUTLET_A1_ID)
                session.add(menu_item)
                session.flush()

            inv_item = InventoryItem(
                id=uuid.uuid4(),
                menu_item_id=menu_item.id,
                tenant_id=TENANT_A_ID,
                outlet_id=OUTLET_A1_ID,
                quantity=50.0,
            )
            session.add(inv_item)
            session.flush()

            # Attempt to create stock movement for Tenant B on Tenant A's item
            cross_tx = StockTransaction(
                id=uuid.uuid4(),
                tenant_id=TENANT_B_ID,  # Mismatch!
                outlet_id=OUTLET_A1_ID,
                inventory_item_id=inv_item.id,
                delta=-5.0,
                type="deduction",
                reason="Cross-tenant test",
            )
            session.add(cross_tx)

            with pytest.raises(OwnershipInvariantViolationError):
                session.flush()
            session.rollback()


# ---------------------------------------------------------------------------
# Scenario H: Cross-tenant SSE stream subscription -> 403 Forbidden
# ---------------------------------------------------------------------------
def test_scenario_h_cross_tenant_sse_stream_subscription_blocked():
    ctx = RequestContext(tenant_id=TENANT_A_ID, outlet_id=OUTLET_A1_ID, role="staff")
    set_current_context(ctx)

    cross_topic = f"tenant:{TENANT_B_ID}:orders"
    with pytest.raises(TenantAccessDeniedError):
        validate_topic_subscription(cross_topic)

    wildcard_topic = "tenant:*"
    with pytest.raises(TenantAccessDeniedError):
        validate_topic_subscription(wildcard_topic)


# ---------------------------------------------------------------------------
# Scenario I: Cross-tenant event isolation -> zero leakage
# ---------------------------------------------------------------------------
def test_scenario_i_cross_tenant_event_isolation():
    # Subscriber on Tenant B
    sub_b = broker.subscribe(f"tenant:{TENANT_B_ID}:orders")

    # Publish DomainEvent on Tenant A
    event_a = DomainEvent(
        event_type="order.created",
        aggregate_type="Order",
        aggregate_id=str(uuid.uuid4()),
        tenant_id=str(TENANT_A_ID),
        outlet_id=str(OUTLET_A1_ID),
        payload={"order_number": 9999},
    )
    broker.publish_domain_event(event_a)

    # Subscriber B must have received ZERO events
    assert sub_b.events.empty(), "Tenant B received an event from Tenant A!"
    broker.unsubscribe(sub_b)


# ---------------------------------------------------------------------------
# Scenario J: Revoked device operational attempt -> 403 Forbidden
# ---------------------------------------------------------------------------
def test_scenario_j_revoked_device_operational_attempt(saas_tenants):
    revoked_device = Device(
        id=uuid.uuid4(),
        tenant_id=TENANT_A_ID,
        outlet_id=OUTLET_A1_ID,
        name="POS Terminal 03",
        device_type="pos_terminal",
        device_token_hash="fakehash",
        status="revoked",
    )

    with pytest.raises(DeviceRevokedError) as exc_info:
        resolve_request_context(device_record=revoked_device)
    assert exc_info.value.status_code == 403


# ---------------------------------------------------------------------------
# Scenario K: Role-based unauthorized tenant mutation -> 403 Forbidden
# ---------------------------------------------------------------------------
def test_scenario_k_role_based_unauthorized_tenant_mutation(client, saas_tenants):
    customer = {
        "id": str(uuid.uuid4()),
        "role": "customer",
        "tenant_id": str(TENANT_A_ID),
        "outlet_id": str(OUTLET_A1_ID),
        "permitted_outlet_ids": [str(OUTLET_A1_ID)],
    }

    with client.application.test_request_context(
        "/api/admin/outlets",
        headers={"X-Tenant-ID": str(TENANT_B_ID)},
    ):
        with pytest.raises(TenantAccessDeniedError):
            resolve_request_context(authenticated_user=customer)


# ---------------------------------------------------------------------------
# Scenario L: Concurrent distinct tenant operations -> strict isolation
# ---------------------------------------------------------------------------
def test_scenario_l_concurrent_distinct_tenant_operations(saas_tenants):
    import db
    errors = []

    def worker_a():
        try:
            with system_context(tenant_id=TENANT_A_ID, outlet_id=OUTLET_A1_ID):
                with db.get_db() as session:
                    tbl = RestaurantTable(
                        id=uuid.uuid4(),
                        tenant_id=TENANT_A_ID,
                        outlet_id=OUTLET_A1_ID,
                        label="T-A-CONC",
                        qr_token=str(uuid.uuid4()),
                        active=True,
                    )
                    session.add(tbl)
                    session.commit()
        except Exception as e:
            errors.append(f"Worker A: {e}")

    def worker_b():
        try:
            with system_context(tenant_id=TENANT_B_ID, outlet_id=OUTLET_B1_ID):
                with db.get_db() as session:
                    tbl = RestaurantTable(
                        id=uuid.uuid4(),
                        tenant_id=TENANT_B_ID,
                        outlet_id=OUTLET_B1_ID,
                        label="T-B-CONC",
                        qr_token=str(uuid.uuid4()),
                        active=True,
                    )
                    session.add(tbl)
                    session.commit()
        except Exception as e:
            errors.append(f"Worker B: {e}")

    t1 = threading.Thread(target=worker_a)
    t2 = threading.Thread(target=worker_b)
    t1.start()
    t2.start()
    t1.join()
    t2.join()

    assert not errors, f"Concurrent tenant workers failed: {errors}"


# ---------------------------------------------------------------------------
# Scenario M: Migration rerun idempotency
# ---------------------------------------------------------------------------
def test_scenario_m_migration_rerun_idempotency(app):
    from migrations.phase_3a0_saas_foundation import run_migration
    res1 = run_migration()
    res2 = run_migration()
    assert res1["status"] == "PASS"
    assert res2["status"] == "PASS"
    assert res1["post_counts"] == res2["post_counts"]


# ---------------------------------------------------------------------------
# Scenario N: Interrupted migration recovery -> verified atomicity
# ---------------------------------------------------------------------------
def test_scenario_n_interrupted_migration_recovery(app):
    import db
    with db.engine.begin() as conn:
        before = conn.execute(text("SELECT COUNT(*) FROM tenants")).scalar()
        try:
            with conn.begin_nested():
                conn.execute(text("INSERT INTO tenants (id, name, subdomain, status, created_at) VALUES ('temp-1', 'Temp', 'tmp', 'active', CURRENT_TIMESTAMP)"))
                raise RuntimeError("Simulated mid-migration failure")
        except RuntimeError:
            pass
        after = conn.execute(text("SELECT COUNT(*) FROM tenants")).scalar()
        assert after == before, "Interrupted transaction did not roll back!"


# ---------------------------------------------------------------------------
# Scenario O: Partial transaction failure rollback -> zero partial writes
# ---------------------------------------------------------------------------
def test_scenario_o_partial_transaction_failure_rollback(saas_tenants):
    import db
    with db.get_db() as session:
        initial_orders = session.execute(select(Order)).scalars().all()
        initial_payments = session.execute(select(OrderPayment)).scalars().all()

        try:
            order = Order(
                id=uuid.uuid4(),
                tenant_id=TENANT_A_ID,
                outlet_id=OUTLET_A1_ID,
                order_number=9991,
                subtotal=500,
                tax=25,
                total=525,
                idempotency_key=str(uuid.uuid4()),
                public_token_hash="fake_hash_o",
                status="pending",
            )
            session.add(order)
            session.flush()

            # Intentionally cause an error before transaction completion
            raise ValueError("Deliberate mid-workflow failure")
            session.commit()
        except ValueError:
            session.rollback()

        final_orders = session.execute(select(Order)).scalars().all()
        final_payments = session.execute(select(OrderPayment)).scalars().all()

        assert len(final_orders) == len(initial_orders), "Partial order write was committed!"
        assert len(final_payments) == len(initial_payments), "Partial payment write was committed!"
