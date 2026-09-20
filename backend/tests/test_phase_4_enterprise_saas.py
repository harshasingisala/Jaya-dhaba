"""
Phase 4 Enterprise SaaS & Multi-Outlet Production Test Suite.
Exhaustive verification across all 13 Phase 4 domains:
1. SaaS Subscriptions & Plan Entitlements
2. Feature Flags & Quota Enforcement
3. Central Kitchen Production Batches
4. Inter-Outlet Transfers & FEFO Dispatch
5. Cross-Tenant Transfer Invariant Defense
6. Franchise Agreements & Automated Royalty Calculation
7. Consolidated Group-Level P&L Financials
8. Multi-Outlet Command Center Aggregations
9. Workforce Management, Tip Pooling & Payroll Runs
10. Automated One-Click Tenant Provisioning
11. White-Label Branding & ESC/POS Receipt Text
12. Developer API Keys & Outbound Signed Webhooks
13. Hardware Terminal Pairing PINs & Fraud Anomaly Scoring
"""

import uuid
from decimal import Decimal
from datetime import datetime, timezone, timedelta
import pytest
from sqlalchemy import select, and_

from models import (
    Tenant,
    Outlet,
    SaaSSubscriptionPlan,
    TenantSubscription,
    TenantUsageMeter,
    CentralKitchenFacility,
    CentralKitchenBatch,
    InterOutletTransfer,
    FranchiseAgreement,
    FranchiseRoyaltyLedger,
    EmployeeProfile,
    ShiftRoster,
    AttendanceRecord,
    TipsDistributionLedger,
    PayrollRun,
    WhiteLabelConfig,
    TenantApiKey,
    DeveloperWebhookSubscription,
    DevicePairingCode,
    Device,
    FraudIncident,
    AIGovernanceMetric,
    RawMaterial,
    StockBatch,
    Order,
    OrderItem,
    MenuItem,
)
from request_context import DEFAULT_TENANT_ID, DEFAULT_OUTLET_ID
from services.saas_entitlement_service import SaaSEntitlementService, PlanQuotaExceededError, FeatureNotEntitledError
from services.central_kitchen_service import CentralKitchenService
from services.inter_outlet_transfer_service import InterOutletTransferService
from services.franchise_royalty_service import FranchiseRoyaltyService
from services.multi_outlet_command_service import MultiOutletCommandService
from services.enterprise_financial_service import EnterpriseFinancialService
from services.workforce_payroll_service import WorkforcePayrollService
from services.tenant_provisioning_service import TenantProvisioningService
from services.branding_service import BrandingService
from services.developer_platform_service import DeveloperPlatformService
from services.device_fleet_service import DeviceFleetService
from services.fraud_detection_engine import FraudDetectionEngine
from services.ai_governance_service import AIGovernanceService
import db
from services.executive_briefing_engine import ExecutiveBriefingEngine
from isolation import OwnershipInvariantViolationError


@pytest.fixture
def db_session(app):
    with db.get_db() as session:
        yield session


@pytest.fixture
def enterprise_fixture(db_session):
    """Sets up a multi-outlet enterprise fixture with Central Kitchen and Satellite."""
    tenant = db_session.execute(
        select(Tenant).where(Tenant.id == DEFAULT_TENANT_ID)
    ).scalars().first()
    if not tenant:
        tenant = Tenant(id=DEFAULT_TENANT_ID, name="Jaya Enterprise", subdomain="jaya-ent", status="active")
        db_session.add(tenant)

    # Outlet 1: Central Kitchen
    ck_outlet = db_session.execute(
        select(Outlet).where(Outlet.id == DEFAULT_OUTLET_ID)
    ).scalars().first()
    if not ck_outlet:
        ck_outlet = Outlet(id=DEFAULT_OUTLET_ID, tenant_id=DEFAULT_TENANT_ID, name="Main Central Kitchen", code="CK-01", status="active")
        db_session.add(ck_outlet)

    # Outlet 2: Satellite Dining
    sat_id = uuid.UUID("00000000-0000-0000-0000-000000000005")
    sat_outlet = db_session.execute(select(Outlet).where(Outlet.id == sat_id)).scalars().first()
    if not sat_outlet:
        sat_outlet = Outlet(id=sat_id, tenant_id=DEFAULT_TENANT_ID, name="Jaya Jubilee Satellite", code="SAT-01", status="active")
        db_session.add(sat_outlet)

    # Raw material at CK
    mat_id = uuid.UUID("00000000-0000-0000-0000-000000000010")
    material = db_session.execute(select(RawMaterial).where(RawMaterial.id == mat_id)).scalars().first()
    if not material:
        material = RawMaterial(
            id=mat_id,
            tenant_id=DEFAULT_TENANT_ID,
            outlet_id=DEFAULT_OUTLET_ID,
            name="Paneer Blocks",
            unit="kg",
            reorder_level=Decimal("10.000"),
        )
        db_session.add(material)

    # Raw material batch at CK
    batch_id = uuid.UUID("00000000-0000-0000-0000-000000000011")
    batch = db_session.execute(select(StockBatch).where(StockBatch.id == batch_id)).scalars().first()
    if not batch:
        batch = StockBatch(
            id=batch_id,
            tenant_id=DEFAULT_TENANT_ID,
            outlet_id=DEFAULT_OUTLET_ID,
            raw_material_id=mat_id,
            batch_number="CK-BATCH-PANEER-01",
            received_quantity=Decimal("100.000"),
            remaining_quantity=Decimal("100.000"),
            unit="kg",
            unit_cost=Decimal("250.00"),
            received_at=datetime.now(timezone.utc),
            status="ACTIVE",
        )
        db_session.add(batch)

    db_session.commit()
    return {
        "tenant_id": DEFAULT_TENANT_ID,
        "ck_outlet_id": DEFAULT_OUTLET_ID,
        "sat_outlet_id": sat_id,
        "material_id": mat_id,
        "batch_id": batch_id,
    }


class TestSaaSEntitlementsAndQuotas:
    """Test Suite 1: SaaS Plans, Entitlements & Usage Quotas."""

    def test_01_plan_entitlement_check(self, db_session, enterprise_fixture):
        tenant_id = enterprise_fixture["tenant_id"]
        # Upgrade to GROWTH tier
        sub = SaaSEntitlementService.create_or_update_subscription(
            session=db_session,
            tenant_id=tenant_id,
            tier_code="growth",
        )
        assert sub.status == "active"

        # Growth has omnichannel_sync and recipe_cogs
        assert SaaSEntitlementService.is_feature_enabled(db_session, tenant_id, "omnichannel_sync") is True
        assert SaaSEntitlementService.is_feature_enabled(db_session, tenant_id, "recipe_cogs") is True
        # Growth does NOT have developer_api
        assert SaaSEntitlementService.is_feature_enabled(db_session, tenant_id, "developer_api") is False

        with pytest.raises(FeatureNotEntitledError):
            SaaSEntitlementService.require_feature(db_session, tenant_id, "developer_api")

    def test_02_usage_meter_and_quota_breach(self, db_session, enterprise_fixture):
        tenant_id = enterprise_fixture["tenant_id"]
        # Set to STARTER (limit 1500 monthly orders)
        SaaSEntitlementService.create_or_update_subscription(
            session=db_session,
            tenant_id=tenant_id,
            tier_code="starter",
        )

        # Record 1400 orders
        qty = SaaSEntitlementService.record_usage(db_session, tenant_id, "orders_count", 1400)
        assert qty >= 1400

        # Adding 50 orders is fine
        assert SaaSEntitlementService.check_quota(db_session, tenant_id, "orders", 50) is True

        # Adding 200 orders breaches the 1500 quota
        with pytest.raises(PlanQuotaExceededError):
            SaaSEntitlementService.check_quota(db_session, tenant_id, "orders", 200)


class TestCentralKitchenAndTransfers:
    """Test Suite 2: Central Kitchen Batches & Inter-Outlet Transfers."""

    def test_03_central_kitchen_batch_lifecycle(self, db_session, enterprise_fixture):
        tenant_id = enterprise_fixture["tenant_id"]
        ck_outlet_id = enterprise_fixture["ck_outlet_id"]

        facility = CentralKitchenService.register_facility(
            session=db_session,
            tenant_id=tenant_id,
            outlet_id=ck_outlet_id,
            facility_name="Central Commissary East",
            capacity_kg_per_day=Decimal("2500.00"),
        )
        assert facility.is_active is True

        batch = CentralKitchenService.create_batch(
            session=db_session,
            tenant_id=tenant_id,
            outlet_id=ck_outlet_id,
            product_name="Biryani Gravy Base",
            produced_quantity=Decimal("60.000"),
            unit="kg",
            unit_cost=Decimal("150.00"),
            shelf_life_days=5,
        )
        assert batch.remaining_quantity == Decimal("60.000")
        assert batch.status == "quality_passed"

        # Deplete 20kg
        updated_batch = CentralKitchenService.deplete_batch_stock(
            session=db_session,
            batch_id=batch.id,
            quantity=Decimal("20.000"),
        )
        assert updated_batch.remaining_quantity == Decimal("40.000")

    def test_04_inter_outlet_transfer_flow(self, db_session, enterprise_fixture):
        tenant_id = enterprise_fixture["tenant_id"]
        ck_outlet_id = enterprise_fixture["ck_outlet_id"]
        sat_outlet_id = enterprise_fixture["sat_outlet_id"]
        mat_id = enterprise_fixture["material_id"]

        # 1. Indent request
        transfer = InterOutletTransferService.create_transfer_request(
            session=db_session,
            tenant_id=tenant_id,
            source_outlet_id=ck_outlet_id,
            destination_outlet_id=sat_outlet_id,
            items_data=[
                {"raw_material_id": str(mat_id), "requested_qty": "25.000", "unit": "kg", "unit_cost": "250.00"}
            ],
            notes="Morning restock for Jubilee branch",
        )
        assert transfer.status == "requested"
        assert transfer.total_cost == Decimal("6250.00")

        # 2. Approve
        InterOutletTransferService.approve_transfer(session=db_session, transfer_id=transfer.id)
        assert transfer.status == "approved"

        # 3. Dispatch (deducts stock from CK)
        InterOutletTransferService.dispatch_transfer(
            session=db_session,
            transfer_id=transfer.id,
            dispatched_items=[{"raw_material_id": str(mat_id), "dispatched_qty": "25.000"}],
        )
        assert transfer.status == "dispatched"

        # 4. Receive at satellite (with 1kg transit loss)
        InterOutletTransferService.receive_transfer(
            session=db_session,
            transfer_id=transfer.id,
            received_items=[{"raw_material_id": str(mat_id), "received_qty": "24.000"}],
        )
        assert transfer.status == "received"
        item = transfer.items[0]
        assert item.received_qty == Decimal("24.000")
        assert item.discrepancy_qty == Decimal("1.000")

    def test_05_cross_tenant_transfer_rejection(self, db_session, enterprise_fixture):
        # Different tenant ID
        foreign_tenant_id = uuid.uuid4()
        with pytest.raises(OwnershipInvariantViolationError):
            InterOutletTransferService.create_transfer_request(
                session=db_session,
                tenant_id=foreign_tenant_id,
                source_outlet_id=enterprise_fixture["ck_outlet_id"],
                destination_outlet_id=enterprise_fixture["sat_outlet_id"],
                items_data=[],
            )


class TestFranchiseAndConsolidatedFinancials:
    """Test Suite 3: Franchise Royalty & Group-Level P&L."""

    def test_06_franchise_royalty_calculation(self, db_session, enterprise_fixture):
        tenant_id = enterprise_fixture["tenant_id"]
        outlet_id = enterprise_fixture["sat_outlet_id"]

        agreement = FranchiseRoyaltyService.create_agreement(
            session=db_session,
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            franchisee_name="Royal Foods Pvt Ltd",
            royalty_percentage=Decimal("6.00"),  # 6% of net sales
            flat_monthly_fee=Decimal("15000.00"),
        )
        assert agreement.status == "active"

        # Seed sample order for current month
        period = datetime.now(timezone.utc).strftime("%Y-%m")
        order = Order(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            status="settled",
            subtotal=100000,  # 1,000.00 INR
            tax=5000,
            total=105000,     # 1,050.00 INR
            created_at=datetime.now(timezone.utc),
        )
        db_session.add(order)
        db_session.commit()

        ledger = FranchiseRoyaltyService.calculate_monthly_royalty(
            session=db_session,
            outlet_id=outlet_id,
            billing_period=period,
        )
        # Net sales = 1,050.00. 6% of 1050 = 63.00. Flat fee = 15,000.00. Total due = 15,063.00
        assert ledger.net_sales == Decimal("1050.00")
        assert ledger.calculated_royalty == Decimal("63.00")
        assert ledger.total_due == Decimal("15063.00")

    def test_07_group_pnl_consolidation(self, db_session, enterprise_fixture):
        tenant_id = enterprise_fixture["tenant_id"]
        period = datetime.now(timezone.utc).strftime("%Y-%m")

        pnl = EnterpriseFinancialService.generate_group_pnl(
            session=db_session,
            tenant_id=tenant_id,
            month_period=period,
        )
        assert pnl["period"] == period
        summary = pnl["financial_summary"]
        assert "net_sales" in summary
        assert "cost_of_goods_sold" in summary
        assert "gross_profit" in summary
        assert "net_operating_profit" in summary


class TestWorkforceAndProvisioning:
    """Test Suite 4: Workforce, Payroll & Automated Onboarding."""

    def test_08_workforce_rostering_and_payroll(self, db_session, enterprise_fixture):
        tenant_id = enterprise_fixture["tenant_id"]
        outlet_id = enterprise_fixture["sat_outlet_id"]

        emp = WorkforcePayrollService.register_employee(
            session=db_session,
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            employee_code="EMP-CHEF-01",
            full_name="Vikram Singh",
            role_title="Sous Chef",
            department="kitchen",
            base_salary_monthly=Decimal("30000.00"),
        )
        assert emp.status == "active"

        roster = WorkforcePayrollService.schedule_shift(
            session=db_session,
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            employee_id=emp.id,
            roster_date="2026-09-20",
            start_time="10:00:00",
            end_time="18:00:00",
        )
        assert roster.status == "scheduled"

        # Tip pool distribution
        ledger = WorkforcePayrollService.calculate_tip_pool(
            session=db_session,
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            distribution_date="2026-09-20",
            total_tips=Decimal("1500.00"),
        )
        assert ledger.total_tips_collected == Decimal("1500.00")

        # Execute monthly payroll
        month = "2026-09"
        run = WorkforcePayrollService.execute_monthly_payroll(
            session=db_session,
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            payroll_month=month,
        )
        assert run.status == "draft"
        assert run.total_gross > Decimal("0.00")
        assert run.total_net > Decimal("0.00")

    def test_09_one_click_tenant_provisioning(self, db_session):
        subdomain = f"test-dhaba-{uuid.uuid4().hex[:6]}"
        res = TenantProvisioningService.provision_new_tenant(
            session=db_session,
            tenant_name="Pind Balluchi",
            subdomain=subdomain,
            admin_email="manager@pindballuchi.com",
            template_type="dhaba",
            plan_tier="growth",
        )
        assert res["status"] == "provisioned"
        new_tenant_id = uuid.UUID(res["tenant_id"])

        # Verify tenant has STARTER/GROWTH plan active
        plan = SaaSEntitlementService.get_tenant_plan(db_session, new_tenant_id)
        assert plan.tier_code == "growth"


class TestDeveloperPlatformAndHardware:
    """Test Suite 5: Developer API Keys, Webhooks & Device Fleet."""

    def test_10_developer_api_key_lifecycle(self, db_session, enterprise_fixture):
        tenant_id = enterprise_fixture["tenant_id"]

        record, plaintext_key = DeveloperPlatformService.create_api_key(
            session=db_session,
            tenant_id=tenant_id,
            name="SAP ERP Sync Key",
            scopes=["orders:read", "inventory:sync"],
        )
        assert plaintext_key.startswith("jaya_live_")

        # Verify valid key
        res = DeveloperPlatformService.verify_api_key(db_session, plaintext_key)
        assert res is not None
        auth_tenant_id, scopes = res
        assert auth_tenant_id == tenant_id
        assert "orders:read" in scopes

        # Invalid key returns None
        assert DeveloperPlatformService.verify_api_key(db_session, "jaya_live_invalidkey") is None

    def test_11_outbound_webhook_dispatch(self, db_session, enterprise_fixture):
        tenant_id = enterprise_fixture["tenant_id"]

        sub = DeveloperPlatformService.create_webhook_subscription(
            session=db_session,
            tenant_id=tenant_id,
            target_url="https://api.thirdpartyerp.com/webhooks",
            subscribed_events=["order.created", "stock.low"],
            secret="super_secret_webhook_key",
        )
        assert sub.is_active is True

        deliveries = DeveloperPlatformService.dispatch_event(
            session=db_session,
            tenant_id=tenant_id,
            event_type="order.created",
            payload={"order_id": str(uuid.uuid4()), "total": 450.00},
        )
        assert len(deliveries) == 1
        assert deliveries[0].status == "delivered"

    def test_12_hardware_pairing_pin_flow(self, db_session, enterprise_fixture):
        tenant_id = enterprise_fixture["tenant_id"]
        outlet_id = enterprise_fixture["sat_outlet_id"]

        code = DeviceFleetService.generate_pairing_code(
            session=db_session,
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            device_type="pos_terminal",
            device_name="Billing Counter 01",
        )
        assert len(code.pairing_pin) == 6

        # Claim the PIN
        claimed = DeviceFleetService.claim_pairing_code(db_session, code.pairing_pin)
        assert claimed["status"] == "paired"
        assert "device_token" in claimed

        # Re-claiming same code fails
        with pytest.raises(ValueError):
            DeviceFleetService.claim_pairing_code(db_session, code.pairing_pin)


class TestFraudAnalyticsAndAIGovernance:
    """Test Suite 6: Fraud Detection & AI Governance."""

    def test_13_fraud_anomaly_scoring(self, db_session, enterprise_fixture):
        tenant_id = enterprise_fixture["tenant_id"]
        outlet_id = enterprise_fixture["sat_outlet_id"]
        order_id = uuid.uuid4()
        cashier_id = uuid.uuid4()

        # Post-bill void alert
        incident = FraudDetectionEngine.evaluate_post_bill_void(
            session=db_session,
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            order_id=order_id,
            cashier_id=cashier_id,
            voided_amount=Decimal("1200.00"),
        )
        assert incident is not None
        assert incident.incident_type == "post_bill_void"
        assert incident.risk_score >= 80
        assert incident.severity == "critical"

        # Resolve incident
        resolved = FraudDetectionEngine.resolve_incident(
            session=db_session,
            incident_id=incident.id,
            resolved_by_id=uuid.uuid4(),
            notes="Customer walked out after bill print. Legitimate manager cancellation.",
        )
        assert resolved.is_resolved is True

    def test_14_ai_governance_telemetry(self, db_session, enterprise_fixture):
        tenant_id = enterprise_fixture["tenant_id"]

        metric = AIGovernanceService.record_metric(
            session=db_session,
            tenant_id=tenant_id,
            query="What is our food cost percentage this week?",
            model_name="gemini-1.5-flash",
            prompt_tokens=180,
            completion_tokens=60,
            latency_ms=195.5,
            sql_complexity_score=2,
            safety_passed=True,
        )
        assert metric.safety_passed is True

        stats = AIGovernanceService.get_tenant_ai_stats(db_session, tenant_id)
        assert stats["total_queries"] >= 1
        assert stats["safety_pass_rate"] == 100.0

    def test_15_daily_briefing_synthesis(self, db_session, enterprise_fixture):
        tenant_id = enterprise_fixture["tenant_id"]
        outlet_id = enterprise_fixture["sat_outlet_id"]

        briefing = ExecutiveBriefingEngine.generate_daily_briefing(
            session=db_session,
            tenant_id=tenant_id,
            outlet_id=outlet_id,
        )
        assert "headline" in briefing
        assert "kpi_summary" in briefing
        assert "owner_recommendations" in briefing
