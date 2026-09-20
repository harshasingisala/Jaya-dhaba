import pytest
import uuid
from decimal import Decimal
from datetime import datetime, timezone
from models import (
    Tenant,
    Outlet,
    User,
    Order,
    OrderPayment,
    Shift,
    CashMovement,
    DailyClosure,
    AuditLog,
    OrderCogsSnapshot,
    AggregatorOrderReconciliation,
)
from db import get_db
from utils.crypto import hash_password
from tests.conftest import csrf_headers


@pytest.fixture
def setup_finance_data(app):
    with app.app_context():
        with get_db() as session:
            tenant = Tenant(name="Financial Ops Tenant", subdomain="fin_ops_sub")
            session.add(tenant)
            session.flush()

            outlet = Outlet(tenant_id=tenant.id, name="Downtown Flagship", code="DTN")
            session.add(outlet)
            session.flush()

            user = User(
                tenant_id=tenant.id,
                outlet_id=outlet.id,
                email="fin_mgr@dtn.com",
                password_hash=hash_password("password"),
                role="manager"
            )
            session.add(user)
            session.flush()

            now = datetime.now(timezone.utc)

            # 1. Settled Order (₹1000 total = ₹600 Cash + ₹400 UPI)
            order_settled = Order(
                tenant_id=tenant.id,
                outlet_id=outlet.id,
                user_id=user.id,
                order_number="ORD-1001",
                order_type="dine_in",
                status="settled",
                subtotal=90000,
                tax=10000,
                discount_amount=0,
                total=100000,  # 1000.00 rupees
                created_at=now,
            )
            session.add(order_settled)
            session.flush()

            pay_cash = OrderPayment(
                tenant_id=tenant.id,
                outlet_id=outlet.id,
                order_id=order_settled.id,
                amount=60000,  # 600 rupees
                tendered_amount=60000,
                method="CASH",
                status="captured",
            )
            pay_upi = OrderPayment(
                tenant_id=tenant.id,
                outlet_id=outlet.id,
                order_id=order_settled.id,
                amount=40000,  # 400 rupees
                tendered_amount=40000,
                method="UPI",
                status="captured",
            )
            session.add_all([pay_cash, pay_upi])

            # 2. Open Order (unsettled blocker)
            order_open = Order(
                tenant_id=tenant.id,
                outlet_id=outlet.id,
                user_id=user.id,
                order_number="ORD-1002",
                order_type="dine_in",
                status="in_prep",
                subtotal=30000,
                total=30000,
                created_at=now,
            )
            session.add(order_open)

            # 3. Active Shift (with ₹200 opening float)
            shift = Shift(
                tenant_id=tenant.id,
                outlet_id=outlet.id,
                user_id=user.id,
                opened_by_name="Ramesh Cashier",
                opened_at=now,
                opening_cash=200,  # 200 rupees
                total_sales_cash=600,
                total_sales_online=400,
                total_orders_count=1,
                status="open",
            )
            session.add(shift)
            session.flush()

            # 4. Cash movement (drop ₹100 to safe)
            drop = CashMovement(
                tenant_id=tenant.id,
                outlet_id=outlet.id,
                shift_id=shift.id,
                amount=100,  # 100 rupees
                type="DROP",
                reason="Safe drop mid-day",
                created_at=now,
            )
            session.add(drop)

            session.commit()

            return {
                "tenant_id": str(tenant.id),
                "outlet_id": str(outlet.id),
                "user_id": str(user.id),
                "settled_order_id": str(order_settled.id),
                "open_order_id": str(order_open.id),
                "shift_id": str(shift.id),
            }


def test_eod_summary_validation_and_blockers(client, setup_finance_data):
    headers = {
        "X-Tenant-Id": setup_finance_data["tenant_id"],
        "X-Outlet-Id": setup_finance_data["outlet_id"],
    }
    headers.update(csrf_headers(client))

    res = client.get("/api/v1/finance/eod/summary", headers=headers)
    assert res.status_code == 200
    data = res.get_json()

    assert data["can_close"] is False
    assert len(data["blockers"]) >= 2
    assert any("open order" in b.lower() for b in data["blockers"])
    assert any("active cashier shift" in b.lower() for b in data["blockers"])

    # Verify tender totals
    assert data["financial_summary"]["net_sales_rupees"] == 1000.0
    assert data["tender_breakdown"]["cash_rupees"] == 600.0
    assert data["tender_breakdown"]["upi_rupees"] == 400.0

    # Verify drawer math: Opening (200) + Cash Sales (600) - Drop (100) = 700
    assert data["cash_drawer"]["expected_cash_rupees"] == 700.0


def test_eod_close_rejection_and_force_close_with_z_report(client, setup_finance_data):
    headers = {
        "X-Tenant-Id": setup_finance_data["tenant_id"],
        "X-Outlet-Id": setup_finance_data["outlet_id"],
    }
    headers.update(csrf_headers(client))

    # 1. Attempt close with active blockers and no force flag -> MUST FAIL 400
    fail_res = client.post(
        "/api/v1/finance/eod/close",
        json={"closing_cash_declared_rupees": 700.0, "force": False},
        headers=headers,
    )
    assert fail_res.status_code == 400
    assert "active blockers" in fail_res.get_json()["error"]

    # 2. Execute with force=True and declared cash = ₹700 (perfect balance)
    close_res = client.post(
        "/api/v1/finance/eod/close",
        json={
            "closing_cash_declared_rupees": 700.0,
            "notes": "Manager verified remaining table 1002 voided.",
            "force": True,
        },
        headers=headers,
    )
    assert close_res.status_code == 201
    data = close_res.get_json()
    assert data["status"] == "closed"
    z_report = data["z_report"]
    assert z_report["z_report_number"].startswith("ZR-")
    assert z_report["cash_drawer_reconciliation"]["variance_rupees"] == 0.0
    assert z_report["cash_drawer_reconciliation"]["is_balanced"] is True

    # 3. Verify audit log was created
    audit_res = client.get("/api/v1/developer/audit-logs?action=EOD_CLOSED", headers=headers)
    assert audit_res.status_code == 200
    assert len(audit_res.get_json()["audit_logs"]) >= 1

    # 4. Attempt duplicate close on same date -> MUST FAIL 400
    dup_res = client.post(
        "/api/v1/finance/eod/close",
        json={"closing_cash_declared_rupees": 700.0, "force": True},
        headers=headers,
    )
    assert dup_res.status_code == 400
    assert "already closed" in dup_res.get_json()["error"]


def test_cash_and_payment_reconciliations(client, setup_finance_data):
    headers = {
        "X-Tenant-Id": setup_finance_data["tenant_id"],
        "X-Outlet-Id": setup_finance_data["outlet_id"],
    }
    headers.update(csrf_headers(client))

    # 1. Cash reconciliation
    cash_res = client.get("/api/v1/finance/reconciliation/cash", headers=headers)
    assert cash_res.status_code == 200
    cash_data = cash_res.get_json()
    assert cash_data["summary"]["total_shifts"] >= 1
    assert cash_data["summary"]["total_opening_rupees"] == 200
    assert cash_data["summary"]["total_safe_drops_rupees"] == 100
    assert len(cash_data["movements"]) >= 1

    # 2. Payment tender reconciliation
    pay_res = client.get("/api/v1/finance/reconciliation/payments", headers=headers)
    assert pay_res.status_code == 200
    pay_data = pay_res.get_json()
    assert pay_data["summary"]["total_pos_recorded_rupees"] == 1000.0
    assert pay_data["tenders"]["CASH"]["pos_total_rupees"] == 600.0
    assert pay_data["tenders"]["UPI"]["pos_total_rupees"] == 400.0


def test_pnl_provenance_estimated_vs_exact(client, app, setup_finance_data):
    headers = {
        "X-Tenant-Id": setup_finance_data["tenant_id"],
        "X-Outlet-Id": setup_finance_data["outlet_id"],
    }
    headers.update(csrf_headers(client))

    current_month = datetime.now(timezone.utc).strftime("%Y-%m")

    # TEST A: Without recipe snapshots -> Provenance MUST be ESTIMATED (32% benchmark)
    res_est = client.get(f"/api/v1/finance/pnl?month={current_month}", headers=headers)
    assert res_est.status_code == 200
    pnl_est = res_est.get_json()["financial_summary"]
    prov_est = pnl_est["provenance"]

    assert prov_est["is_cogs_estimated"] is True
    assert prov_est["cogs_method"] == "ESTIMATED_BENCHMARK_32_PCT"
    assert prov_est["cogs_confidence"] == "ESTIMATED"
    # Net sales is 1000.00; 32% of 1000 = 320.00
    assert pnl_est["cost_of_goods_sold"] == 320.0
    assert pnl_est["gross_profit"] == 680.0

    # TEST B: Seed exact OrderCogsSnapshot -> Provenance MUST be EXACT_RECIPE_AUDITED
    with app.app_context():
        with get_db() as session:
            snapshot = OrderCogsSnapshot(
                tenant_id=uuid.UUID(setup_finance_data["tenant_id"]),
                outlet_id=uuid.UUID(setup_finance_data["outlet_id"]),
                order_id=uuid.UUID(setup_finance_data["settled_order_id"]),
                total_cogs=Decimal("275.50"),  # Audited ingredient recipe cost
                selling_price_total=Decimal("1000.00"),
                food_cost_pct=Decimal("27.55"),
            )
            session.add(snapshot)
            session.commit()

    res_audited = client.get(f"/api/v1/finance/pnl?month={current_month}", headers=headers)
    assert res_audited.status_code == 200
    pnl_audited = res_audited.get_json()["financial_summary"]
    prov_audited = pnl_audited["provenance"]

    assert prov_audited["is_cogs_estimated"] is False
    assert prov_audited["cogs_method"] == "EXACT_RECIPE_AUDITED"
    assert prov_audited["cogs_confidence"] == "100%"
    assert pnl_audited["cost_of_goods_sold"] == 275.50
    assert pnl_audited["gross_profit"] == 724.50
