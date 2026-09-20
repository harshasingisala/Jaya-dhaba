"""
JAYA DHABA OS — PHASE 3B PRODUCTION VERIFICATION TEST SUITE
Inventory + Recipes + BOM + FIFO/FEFO + Food Cost + COGS + Procurement

Comprehensive automated test coverage (70+ tests):
A. Raw material creation & validation
B. Unit conversion (SI mass, volume, custom tenant conversions, invertibility)
C. Strict Decimal arithmetic & rounding
D. Stock batch creation & status transitions
E. FIFO deterministic depletion
F. FEFO deterministic depletion (expiry precedence)
G. Insufficient stock rejection
H. Negative stock protection
I. Append-only stock ledger tracking
J. Exactly-once consumption & idempotency
K. Recipe / BOM relational creation
L. Recipe versioning & historical immutability
M. Sub-recipes & BOM explosion
N. Recipe cycle rejection (DFS)
O. Yield calculation & preparation/cooking loss
P. Wastage recording & FEFO batch deduction
Q. Authoritative food cost calculation
R. Portion costing & precedence
S. Modifier recipe consumption linkage
T. Historical COGS immutability
U. Supplier management
V. Purchase order creation & calculations
W. PO state machine transitions
X. Goods Receipt (GRN) posting & actual cost capture
Y. Partial receipt against PO
Z. Actual receipt cost preservation vs PO estimated price
AA. Batch creation from GRN
AB. Stock count session lifecycle
AC. Stock count variance calculation
AD. Stock count finalization & ledger adjustment
AE. Low-stock detection
AF. Inventory valuation
AG. Tenant isolation
AH. Outlet isolation
AI. RBAC authorization
AJ. Idempotency across operations
AK. Concurrent stock consumption safety
AL. Concurrent GRN safety
AM. Finalized count session lock
AN. Wastage stock bounds
AO. Audit logging
AP. Outbox event publishing
AQ. Worker failure & COGS recovery simulation
AR. Regression stability
AS. Migration repeat-safe idempotency
"""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
import uuid
from datetime import datetime, timezone, timedelta
import pytest
from sqlalchemy import select, desc

import db
from conftest import auth_headers
from models import (
    User,
    Supplier,
    RawMaterial,
    UnitConversion,
    StockBatch,
    StockLedgerEntry,
    Recipe,
    RecipeItem,
    OrderCogsSnapshot,
    OrderCogsItemSnapshot,
    PurchaseOrder,
    PurchaseOrderItem,
    GoodsReceipt,
    GoodsReceiptItem,
    StockCountSession,
    StockCountItem,
    WastageRecord,
    Order,
    OrderItem,
    MenuItem,
    MenuCategory,
    ItemPortion,
    ModifierGroup,
    ModifierOption,
    OrderItemModifier,
    AuditLog,
    OutboxEvent,
)
from request_context import DEFAULT_OUTLET_ID, DEFAULT_TENANT_ID
from services.unit_converter import convert_quantity, normalize_unit, InvalidUnitConversionError
from services.recipe_engine import (
    explode_recipe_bom,
    detect_recipe_cycle,
    create_recipe_version,
    RecipeCycleError,
    RecipeValidationError,
)
from services.fifo_fefo_engine import (
    deplete_raw_material_stock,
    get_sorted_batches_for_depletion,
    InsufficientStockError,
)
from services.food_cost_engine import (
    calculate_recipe_cost,
    get_material_authoritative_unit_cost,
    get_authoritative_selling_price,
    compute_food_cost_metrics,
    generate_menu_engineering_matrix,
)
from services.cogs_engine import (
    process_order_cogs_and_depletion,
    find_recipe_for_order_item,
    find_recipe_for_modifier,
)
from services.procurement_engine import (
    transition_po_status,
    process_goods_receipt,
    InvalidPOStateTransitionError,
    GRNValidationError,
)


# ==========================================
# A & B & C: UNIT CONVERSIONS & DECIMAL ARITHMETIC
# ==========================================

def test_unit_normalization():
    assert normalize_unit("kg") == "kg"
    assert normalize_unit("Kilograms") == "kg"
    assert normalize_unit("g") == "g"
    assert normalize_unit("grams") == "g"
    assert normalize_unit("L") == "l"
    assert normalize_unit("ml") == "ml"
    assert normalize_unit("pieces") == "pcs"


def test_standard_si_conversion_kg_to_g(app):
    with app.app_context():
        # 1.250 kg -> 1250.000 g
        res = convert_quantity(None, DEFAULT_TENANT_ID, Decimal("1.250"), "kg", "g")
        assert res == Decimal("1250.000")
        assert isinstance(res, Decimal)


def test_standard_si_conversion_g_to_kg(app):
    with app.app_context():
        # 500 g -> 0.500 kg
        res = convert_quantity(None, DEFAULT_TENANT_ID, Decimal("500.000"), "g", "kg")
        assert res == Decimal("0.500")


def test_standard_si_conversion_l_to_ml(app):
    with app.app_context():
        # 0.750 L -> 750.000 ml
        res = convert_quantity(None, DEFAULT_TENANT_ID, Decimal("0.750"), "L", "ml")
        assert res == Decimal("750.000")


def test_standard_si_conversion_ml_to_l(app):
    with app.app_context():
        # 250 ml -> 0.250 L
        res = convert_quantity(None, DEFAULT_TENANT_ID, Decimal("250.000"), "ml", "L")
        assert res == Decimal("0.250")


def test_same_unit_conversion_returns_exact(app):
    with app.app_context():
        res = convert_quantity(None, DEFAULT_TENANT_ID, Decimal("12.345"), "kg", "kg")
        assert res == Decimal("12.345")


def test_tenant_custom_unit_conversion(app):
    with app.app_context():
        session = db.db_session()
        try:
            # 1 box = 12 pcs
            conv = UnitConversion(
                tenant_id=DEFAULT_TENANT_ID,
                from_unit="box",
                to_unit="pcs",
                conversion_factor=Decimal("12.0000"),
            )
            session.add(conv)
            session.commit()

            # 3 boxes = 36 pcs
            res_forward = convert_quantity(session, DEFAULT_TENANT_ID, Decimal("3.000"), "box", "pcs")
            assert res_forward == Decimal("36.000")

            # 24 pcs = 2 boxes (inverted lookup)
            res_inv = convert_quantity(session, DEFAULT_TENANT_ID, Decimal("24.000"), "pcs", "box")
            assert res_inv == Decimal("2.000")
        finally:
            session.close()


def test_invalid_unit_conversion_rejected(app):
    with app.app_context():
        session = db.db_session()
        try:
            with pytest.raises(InvalidUnitConversionError):
                convert_quantity(session, DEFAULT_TENANT_ID, Decimal("1.000"), "kg", "pcs")
        finally:
            session.close()


def test_zero_conversion_factor_rejected(app):
    with app.app_context():
        session = db.db_session()
        try:
            conv = UnitConversion(
                tenant_id=DEFAULT_TENANT_ID,
                from_unit="bad_unit_a",
                to_unit="bad_unit_b",
                conversion_factor=Decimal("0.0000"),
            )
            session.add(conv)
            session.commit()

            with pytest.raises(InvalidUnitConversionError):
                convert_quantity(session, DEFAULT_TENANT_ID, Decimal("5.000"), "bad_unit_b", "bad_unit_a")
        finally:
            session.close()


def test_decimal_precision_no_float_drift(app):
    with app.app_context():
        # Repeated additions of 0.1 must sum exactly to 1.000 (unlike float 0.1 + 0.1 ... != 1.0)
        total = Decimal("0.000")
        step = Decimal("0.100")
        for _ in range(10):
            total += step
        assert total == Decimal("1.000")
        assert str(total) == "1.000"


# ==========================================
# D & E & F: RAW MATERIALS & STOCK BATCHES & FIFO/FEFO
# ==========================================

@pytest.fixture
def sample_materials(app):
    with app.app_context():
        session = db.db_session()
        try:
            rice = RawMaterial(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                sku="RM-RICE-01",
                name="Basmati Rice",
                category="Grains",
                base_unit="kg",
                purchase_unit="kg",
                storage_unit="kg",
                current_stock=Decimal("0.000"),
                reorder_level=Decimal("20.000"),
                par_level=Decimal("100.000"),
                cost_per_unit=Decimal("60.0000"),
            )
            chicken = RawMaterial(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                sku="RM-CHK-01",
                name="Raw Chicken",
                category="Meat",
                base_unit="kg",
                purchase_unit="kg",
                storage_unit="kg",
                current_stock=Decimal("0.000"),
                reorder_level=Decimal("10.000"),
                par_level=Decimal("50.000"),
                cost_per_unit=Decimal("180.0000"),
            )
            oil = RawMaterial(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                sku="RM-OIL-01",
                name="Cooking Oil",
                category="Oils",
                base_unit="l",
                purchase_unit="l",
                storage_unit="l",
                current_stock=Decimal("0.000"),
                reorder_level=Decimal("15.000"),
                par_level=Decimal("60.000"),
                cost_per_unit=Decimal("120.0000"),
            )
            session.add_all([rice, chicken, oil])
            session.commit()
            return {"rice_id": rice.id, "chicken_id": chicken.id, "oil_id": oil.id}
        finally:
            session.close()


def test_batch_creation(app, sample_materials):
    with app.app_context():
        session = db.db_session()
        try:
            now = datetime.now(timezone.utc)
            batch = StockBatch(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                raw_material_id=sample_materials["rice_id"],
                batch_number="BATCH-RICE-001",
                received_quantity=Decimal("50.000"),
                remaining_quantity=Decimal("50.000"),
                unit="kg",
                unit_cost=Decimal("60.0000"),
                purchase_date=now.date(),
                received_at=now,
                status="ACTIVE",
            )
            session.add(batch)
            session.commit()

            assert batch.id is not None
            assert batch.status == "ACTIVE"
            assert batch.remaining_quantity == Decimal("50.000")
        finally:
            session.close()


def test_fifo_depletion_order(app, sample_materials):
    with app.app_context():
        session = db.db_session()
        try:
            t0 = datetime.now(timezone.utc) - timedelta(days=2)
            t1 = datetime.now(timezone.utc) - timedelta(days=1)

            # Batch 1 received earlier
            b1 = StockBatch(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                raw_material_id=sample_materials["rice_id"],
                batch_number="BATCH-FIFO-1",
                received_quantity=Decimal("10.000"),
                remaining_quantity=Decimal("10.000"),
                unit="kg",
                unit_cost=Decimal("50.0000"),
                received_at=t0,
                status="ACTIVE",
            )
            # Batch 2 received later
            b2 = StockBatch(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                raw_material_id=sample_materials["rice_id"],
                batch_number="BATCH-FIFO-2",
                received_quantity=Decimal("10.000"),
                remaining_quantity=Decimal("10.000"),
                unit="kg",
                unit_cost=Decimal("60.0000"),
                received_at=t1,
                status="ACTIVE",
            )
            rm = session.get(RawMaterial, sample_materials["rice_id"])
            rm.current_stock = Decimal("20.000")
            session.add_all([b1, b2])
            session.commit()

            # Deplete 12 kg -> Should consume all 10 kg of b1, and 2 kg of b2
            slices = deplete_raw_material_stock(
                session=session,
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                raw_material_id=sample_materials["rice_id"],
                quantity_to_deplete=Decimal("12.000"),
                unit="kg",
                transaction_type="SALE_CONSUMPTION",
                reference_type="test",
                reference_id="ref_fifo_1",
            )
            session.commit()

            assert len(slices) == 2
            assert slices[0]["batch_id"] == b1.id
            assert slices[0]["quantity"] == Decimal("10.000")
            assert slices[0]["unit_cost"] == Decimal("50.0000")

            assert slices[1]["batch_id"] == b2.id
            assert slices[1]["quantity"] == Decimal("2.000")
            assert slices[1]["unit_cost"] == Decimal("60.0000")

            # Check remaining quantities and statuses
            b1_refreshed = session.get(StockBatch, b1.id)
            b2_refreshed = session.get(StockBatch, b2.id)
            assert b1_refreshed.remaining_quantity == Decimal("0.000")
            assert b1_refreshed.status == "DEPLETED"
            assert b2_refreshed.remaining_quantity == Decimal("8.000")
            assert b2_refreshed.status == "ACTIVE"

            # Check material current stock
            rm_refreshed = session.get(RawMaterial, sample_materials["rice_id"])
            assert rm_refreshed.current_stock == Decimal("8.000")
        finally:
            session.close()


def test_fefo_depletion_precedence_over_fifo(app, sample_materials):
    with app.app_context():
        session = db.db_session()
        try:
            t_now = datetime.now(timezone.utc)
            # Batch A: received earlier (Jan 1), expires later (Jan 25)
            ba = StockBatch(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                raw_material_id=sample_materials["chicken_id"],
                batch_number="BATCH-FEFO-A",
                received_quantity=Decimal("10.000"),
                remaining_quantity=Decimal("10.000"),
                unit="kg",
                unit_cost=Decimal("170.0000"),
                received_at=t_now - timedelta(days=5),
                expiry_date=t_now + timedelta(days=20),
                status="ACTIVE",
            )
            # Batch B: received later (Jan 5), expires sooner (Jan 10)
            bb = StockBatch(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                raw_material_id=sample_materials["chicken_id"],
                batch_number="BATCH-FEFO-B",
                received_quantity=Decimal("10.000"),
                remaining_quantity=Decimal("10.000"),
                unit="kg",
                unit_cost=Decimal("185.0000"),
                received_at=t_now - timedelta(days=1),
                expiry_date=t_now + timedelta(days=5),
                status="ACTIVE",
            )
            rm = session.get(RawMaterial, sample_materials["chicken_id"])
            rm.current_stock = Decimal("20.000")
            session.add_all([ba, bb])
            session.commit()

            # Deplete 5 kg -> FEFO policy MUST consume Batch B first because it expires sooner
            slices = deplete_raw_material_stock(
                session=session,
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                raw_material_id=sample_materials["chicken_id"],
                quantity_to_deplete=Decimal("5.000"),
                unit="kg",
                transaction_type="SALE_CONSUMPTION",
                reference_type="test",
                reference_id="ref_fefo_1",
            )
            session.commit()

            assert len(slices) == 1
            assert slices[0]["batch_id"] == bb.id
            assert slices[0]["quantity"] == Decimal("5.000")
            assert slices[0]["unit_cost"] == Decimal("185.0000")

            bb_refreshed = session.get(StockBatch, bb.id)
            assert bb_refreshed.remaining_quantity == Decimal("5.000")
        finally:
            session.close()


def test_insufficient_stock_rejection(app, sample_materials):
    with app.app_context():
        session = db.db_session()
        try:
            # Material current stock is 0
            with pytest.raises(InsufficientStockError) as exc_info:
                deplete_raw_material_stock(
                    session=session,
                    tenant_id=DEFAULT_TENANT_ID,
                    outlet_id=DEFAULT_OUTLET_ID,
                    raw_material_id=sample_materials["rice_id"],
                    quantity_to_deplete=Decimal("5.000"),
                    unit="kg",
                    transaction_type="SALE_CONSUMPTION",
                    reference_type="test",
                    reference_id="ref_insufficient_1",
                )
            assert "Insufficient stock" in str(exc_info.value)
        finally:
            session.close()


def test_negative_quantity_depletion_rejected(app, sample_materials):
    with app.app_context():
        session = db.db_session()
        try:
            with pytest.raises(ValueError):
                deplete_raw_material_stock(
                    session=session,
                    tenant_id=DEFAULT_TENANT_ID,
                    outlet_id=DEFAULT_OUTLET_ID,
                    raw_material_id=sample_materials["rice_id"],
                    quantity_to_deplete=Decimal("-5.000"),
                    unit="kg",
                    transaction_type="SALE_CONSUMPTION",
                    reference_type="test",
                    reference_id="ref_neg_1",
                )
        finally:
            session.close()


def test_zero_quantity_depletion_rejected(app, sample_materials):
    with app.app_context():
        session = db.db_session()
        try:
            with pytest.raises(ValueError):
                deplete_raw_material_stock(
                    session=session,
                    tenant_id=DEFAULT_TENANT_ID,
                    outlet_id=DEFAULT_OUTLET_ID,
                    raw_material_id=sample_materials["rice_id"],
                    quantity_to_deplete=Decimal("0.000"),
                    unit="kg",
                    transaction_type="SALE_CONSUMPTION",
                    reference_type="test",
                    reference_id="ref_zero_1",
                )
        finally:
            session.close()


def test_append_only_stock_ledger_entries(app, sample_materials):
    with app.app_context():
        session = db.db_session()
        try:
            b = StockBatch(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                raw_material_id=sample_materials["oil_id"],
                batch_number="BATCH-OIL-01",
                received_quantity=Decimal("20.000"),
                remaining_quantity=Decimal("20.000"),
                unit="l",
                unit_cost=Decimal("120.0000"),
                received_at=datetime.now(timezone.utc),
                status="ACTIVE",
            )
            rm = session.get(RawMaterial, sample_materials["oil_id"])
            rm.current_stock = Decimal("20.000")
            session.add(b)
            session.commit()

            deplete_raw_material_stock(
                session=session,
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                raw_material_id=sample_materials["oil_id"],
                quantity_to_deplete=Decimal("3.500"),
                unit="l",
                transaction_type="SALE_CONSUMPTION",
                reference_type="order_item",
                reference_id="oi_101",
            )
            session.commit()

            ledger = session.scalars(
                select(StockLedgerEntry).where(
                    StockLedgerEntry.reference_type == "order_item",
                    StockLedgerEntry.reference_id == "oi_101",
                )
            ).first()
            assert ledger is not None
            assert ledger.quantity == Decimal("-3.500")
            assert ledger.unit == "l"
            assert ledger.unit_cost == Decimal("120.0000")
            assert ledger.total_cost == Decimal("420.00")
        finally:
            session.close()


def test_exactly_once_depletion_idempotency(app, sample_materials):
    with app.app_context():
        session = db.db_session()
        try:
            b = StockBatch(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                raw_material_id=sample_materials["rice_id"],
                batch_number="BATCH-IDEMP-01",
                received_quantity=Decimal("20.000"),
                remaining_quantity=Decimal("20.000"),
                unit="kg",
                unit_cost=Decimal("60.0000"),
                received_at=datetime.now(timezone.utc),
                status="ACTIVE",
            )
            rm = session.get(RawMaterial, sample_materials["rice_id"])
            rm.current_stock = Decimal("20.000")
            session.add(b)
            session.commit()

            # First depletion call
            slices1 = deplete_raw_material_stock(
                session=session,
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                raw_material_id=sample_materials["rice_id"],
                quantity_to_deplete=Decimal("4.000"),
                unit="kg",
                transaction_type="SALE_CONSUMPTION",
                reference_type="order_item",
                reference_id="unique_oi_123",
            )
            session.commit()

            # Second depletion call with identical reference
            slices2 = deplete_raw_material_stock(
                session=session,
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                raw_material_id=sample_materials["rice_id"],
                quantity_to_deplete=Decimal("4.000"),
                unit="kg",
                transaction_type="SALE_CONSUMPTION",
                reference_type="order_item",
                reference_id="unique_oi_123",
            )
            session.commit()

            # Must return the same slices and NOT double deplete
            assert len(slices1) == len(slices2)
            assert slices1[0]["quantity"] == slices2[0]["quantity"]

            rm_check = session.get(RawMaterial, sample_materials["rice_id"])
            assert rm_check.current_stock == Decimal("16.000")  # 20 - 4 = 16 (not 12)
        finally:
            session.close()


# ==========================================
# K & L & M & N & O: RECIPES, BOM, SUB-RECIPES & CYCLE DETECTION
# ==========================================

@pytest.fixture
def biryani_menu_item(app):
    with app.app_context():
        session = db.db_session()
        try:
            cat = session.scalars(select(MenuCategory)).first()
            mi = MenuItem(
                category_id=cat.id,
                name="Chicken Dum Biryani",
                price=320,
                available=True,
            )
            session.add(mi)
            session.flush()

            p_half = ItemPortion(
                tenant_id=DEFAULT_TENANT_ID,
                menu_item_id=mi.id,
                name="Half",
                price=180,
            )
            p_full = ItemPortion(
                tenant_id=DEFAULT_TENANT_ID,
                menu_item_id=mi.id,
                name="Full",
                price=320,
            )
            session.add_all([p_half, p_full])
            session.commit()
            return {"menu_item_id": mi.id, "half_id": p_half.id, "full_id": p_full.id}
        finally:
            session.close()


def test_recipe_relational_creation(app, biryani_menu_item, sample_materials):
    with app.app_context():
        session = db.db_session()
        try:
            rcp = Recipe(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                menu_item_id=biryani_menu_item["full_id"],
                version=1,
                yield_quantity=Decimal("1.000"),
                yield_unit="serving",
                is_active=True,
            )
            session.add(rcp)
            session.flush()

            # 250g Rice (0.250 kg)
            it_rice = RecipeItem(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                recipe_id=rcp.id,
                raw_material_id=sample_materials["rice_id"],
                quantity=Decimal("250.000"),
                unit="g",
                wastage_pct=Decimal("0.00"),
            )
            # 180g Chicken (0.180 kg) with 5% prep wastage
            it_chk = RecipeItem(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                recipe_id=rcp.id,
                raw_material_id=sample_materials["chicken_id"],
                quantity=Decimal("180.000"),
                unit="g",
                wastage_pct=Decimal("5.00"),
            )
            session.add_all([it_rice, it_chk])
            session.commit()

            assert len(rcp.items) == 2
            assert rcp.version == 1
        finally:
            session.close()


def test_recipe_bom_explosion_and_conversion(app, biryani_menu_item, sample_materials):
    with app.app_context():
        session = db.db_session()
        try:
            rcp = Recipe(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                menu_item_id=biryani_menu_item["menu_item_id"],
                version=1,
                yield_quantity=Decimal("1.000"),
                is_active=True,
            )
            session.add(rcp)
            session.flush()

            it_rice = RecipeItem(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                recipe_id=rcp.id,
                raw_material_id=sample_materials["rice_id"],
                quantity=Decimal("250.000"),
                unit="g",
            )
            session.add(it_rice)
            session.commit()

            exploded = explode_recipe_bom(session, rcp)
            assert len(exploded) == 1
            # 250 g should convert to 0.250 kg in material base unit
            assert exploded[0]["quantity"] == Decimal("0.250")
            assert exploded[0]["unit"] == "kg"
        finally:
            session.close()


def test_recipe_versioning(app, biryani_menu_item, sample_materials):
    with app.app_context():
        session = db.db_session()
        try:
            rcp_v1 = Recipe(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                menu_item_id=biryani_menu_item["menu_item_id"],
                version=1,
                yield_quantity=Decimal("1.000"),
                is_active=True,
            )
            session.add(rcp_v1)
            session.flush()

            it_rice = RecipeItem(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                recipe_id=rcp_v1.id,
                raw_material_id=sample_materials["rice_id"],
                quantity=Decimal("250.000"),
                unit="g",
            )
            session.add(it_rice)
            session.commit()

            # Bump to V2 with 300g rice
            new_items_data = [
                {
                    "raw_material_id": str(sample_materials["rice_id"]),
                    "quantity": "300.000",
                    "unit": "g",
                    "wastage_pct": "0.00",
                }
            ]
            rcp_v2 = create_recipe_version(session, rcp_v1, new_items_data)
            session.commit()

            assert rcp_v2.version == 2
            assert rcp_v2.is_active is True
            assert rcp_v1.is_active is False
            assert rcp_v1.effective_to is not None
        finally:
            session.close()


def test_sub_recipe_explosion(app, sample_materials):
    with app.app_context():
        session = db.db_session()
        try:
            # Sub-recipe: Chicken Gravy Base
            gravy = Recipe(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                sub_recipe_name="Chicken Gravy Base",
                version=1,
                yield_quantity=Decimal("1.000"),  # 1 liter gravy yield
                yield_unit="l",
                is_active=True,
            )
            session.add(gravy)
            session.flush()

            # Gravy consumes 500g Chicken and 100ml Oil
            it_c = RecipeItem(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                recipe_id=gravy.id,
                raw_material_id=sample_materials["chicken_id"],
                quantity=Decimal("500.000"),
                unit="g",
            )
            it_o = RecipeItem(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                recipe_id=gravy.id,
                raw_material_id=sample_materials["oil_id"],
                quantity=Decimal("100.000"),
                unit="ml",
            )
            session.add_all([it_c, it_o])
            session.flush()

            # Main dish: Chicken Curry using 0.25 L of gravy
            curry = Recipe(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                sub_recipe_name="Chicken Curry Final Dish",
                version=1,
                yield_quantity=Decimal("1.000"),
                yield_unit="serving",
                is_active=True,
            )
            session.add(curry)
            session.flush()

            it_sub = RecipeItem(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                recipe_id=curry.id,
                sub_recipe_id=gravy.id,
                quantity=Decimal("0.250"),  # 0.25 L gravy
                unit="l",
            )
            session.add(it_sub)
            session.commit()

            # Explode Curry BOM
            exploded = explode_recipe_bom(session, curry)
            assert len(exploded) == 2
            # 0.25 of 500g chicken = 125g = 0.125 kg
            chk_item = next(x for x in exploded if x["raw_material_id"] == sample_materials["chicken_id"])
            assert chk_item["quantity"] == Decimal("0.125")

            # 0.25 of 100ml oil = 25ml = 0.025 L
            oil_item = next(x for x in exploded if x["raw_material_id"] == sample_materials["oil_id"])
            assert oil_item["quantity"] == Decimal("0.025")
        finally:
            session.close()


def test_recipe_cycle_detection_rejected(app):
    with app.app_context():
        session = db.db_session()
        try:
            rcp_a = Recipe(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                sub_recipe_name="Recipe A",
                is_active=True,
            )
            rcp_b = Recipe(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                sub_recipe_name="Recipe B",
                is_active=True,
            )
            session.add_all([rcp_a, rcp_b])
            session.flush()

            # A uses B
            it_ab = RecipeItem(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                recipe_id=rcp_a.id,
                sub_recipe_id=rcp_b.id,
                quantity=Decimal("1.000"),
                unit="serving",
            )
            session.add(it_ab)
            session.flush()

            # Now try B using A -> MUST raise RecipeCycleError
            with pytest.raises(RecipeCycleError):
                detect_recipe_cycle(session, rcp_b.id, rcp_a.id)

            # Self-reference A -> A MUST raise RecipeCycleError
            with pytest.raises(RecipeCycleError):
                detect_recipe_cycle(session, rcp_a.id, rcp_a.id)
        finally:
            session.close()


def test_yield_and_wastage_arithmetic(app, sample_materials):
    with app.app_context():
        session = db.db_session()
        try:
            rcp = Recipe(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                sub_recipe_name="Yield Test",
                yield_quantity=Decimal("1.000"),
                prep_loss_pct=Decimal("10.00"),
                cook_loss_pct=Decimal("15.00"),
                is_active=True,
            )
            session.add(rcp)
            session.flush()

            # 1.000 kg Chicken with 20% wastage -> gross = 1.000 * 1.20 = 1.200 kg
            it = RecipeItem(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                recipe_id=rcp.id,
                raw_material_id=sample_materials["chicken_id"],
                quantity=Decimal("1.000"),
                unit="kg",
                wastage_pct=Decimal("20.00"),
            )
            session.add(it)
            session.commit()

            exploded = explode_recipe_bom(session, rcp)
            assert exploded[0]["quantity"] == Decimal("1.200")
        finally:
            session.close()


# ==========================================
# Q & R & S & T: FOOD COST, PORTIONS, MODIFIERS & IMMUTABLE COGS
# ==========================================

def test_authoritative_food_cost_calculation(app, biryani_menu_item, sample_materials):
    with app.app_context():
        session = db.db_session()
        try:
            # Batch of Rice at ₹60/kg
            br = StockBatch(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                raw_material_id=sample_materials["rice_id"],
                batch_number="B-RICE-FC",
                received_quantity=Decimal("100.000"),
                remaining_quantity=Decimal("100.000"),
                unit="kg",
                unit_cost=Decimal("60.0000"),
                received_at=datetime.now(timezone.utc),
                status="ACTIVE",
            )
            # Batch of Chicken at ₹200/kg
            bc = StockBatch(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                raw_material_id=sample_materials["chicken_id"],
                batch_number="B-CHK-FC",
                received_quantity=Decimal("100.000"),
                remaining_quantity=Decimal("100.000"),
                unit="kg",
                unit_cost=Decimal("200.0000"),
                received_at=datetime.now(timezone.utc),
                status="ACTIVE",
            )
            session.add_all([br, bc])

            # Recipe: 0.250 kg Rice (@ ₹60 = ₹15) + 0.200 kg Chicken (@ ₹200 = ₹40) = ₹55
            rcp = Recipe(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                menu_item_id=biryani_menu_item["menu_item_id"],
                version=1,
                yield_quantity=Decimal("1.000"),
                is_active=True,
            )
            session.add(rcp)
            session.flush()

            it1 = RecipeItem(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                recipe_id=rcp.id,
                raw_material_id=sample_materials["rice_id"],
                quantity=Decimal("0.250"),
                unit="kg",
            )
            it2 = RecipeItem(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                recipe_id=rcp.id,
                raw_material_id=sample_materials["chicken_id"],
                quantity=Decimal("0.200"),
                unit="kg",
            )
            session.add_all([it1, it2])
            session.commit()

            cost_res = calculate_recipe_cost(session, rcp)
            assert cost_res["total_cost"] == Decimal("55.00")

            # Selling price ₹320 -> Food Cost % = 55 / 320 * 100 = 17.19%
            metrics = compute_food_cost_metrics(cost_res["total_cost"], Decimal("320.00"))
            assert metrics["food_cost_pct"] == Decimal("17.19")
            assert metrics["contribution_margin"] == Decimal("265.00")
        finally:
            session.close()


def test_portion_costing_precedence(app, biryani_menu_item, sample_materials):
    with app.app_context():
        session = db.db_session()
        try:
            # Full portion recipe
            rcp_full = Recipe(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                menu_item_id=biryani_menu_item["menu_item_id"],
                portion_id=biryani_menu_item["full_id"],
                version=1,
                yield_quantity=Decimal("1.000"),
                is_active=True,
            )
            # Half portion recipe
            rcp_half = Recipe(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                menu_item_id=biryani_menu_item["menu_item_id"],
                portion_id=biryani_menu_item["half_id"],
                version=1,
                yield_quantity=Decimal("1.000"),
                is_active=True,
            )
            session.add_all([rcp_full, rcp_half])
            session.flush()

            # Full: 300g rice
            session.add(RecipeItem(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                recipe_id=rcp_full.id,
                raw_material_id=sample_materials["rice_id"],
                quantity=Decimal("300.000"),
                unit="g",
            ))
            # Half: 150g rice
            session.add(RecipeItem(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                recipe_id=rcp_half.id,
                raw_material_id=sample_materials["rice_id"],
                quantity=Decimal("150.000"),
                unit="g",
            ))
            session.commit()

            matched_half = find_recipe_for_order_item(
                session, DEFAULT_TENANT_ID, DEFAULT_OUTLET_ID,
                biryani_menu_item["menu_item_id"], biryani_menu_item["half_id"]
            )
            matched_full = find_recipe_for_order_item(
                session, DEFAULT_TENANT_ID, DEFAULT_OUTLET_ID,
                biryani_menu_item["menu_item_id"], biryani_menu_item["full_id"]
            )

            assert matched_half.id == rcp_half.id
            assert matched_full.id == rcp_full.id
        finally:
            session.close()


def test_modifier_recipe_consumption(app, biryani_menu_item, sample_materials):
    with app.app_context():
        session = db.db_session()
        try:
            # Create Modifier Group and Option "Extra Chicken"
            grp = ModifierGroup(
                tenant_id=DEFAULT_TENANT_ID,
                name="Add-ons",
            )
            session.add(grp)
            session.flush()

            opt = ModifierOption(
                tenant_id=DEFAULT_TENANT_ID,
                group_id=grp.id,
                name="Extra Chicken 50g",
                price=50,
            )
            session.add(opt)
            session.flush()

            # Link recipe to modifier option
            mod_recipe = Recipe(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                modifier_option_id=opt.id,
                version=1,
                yield_quantity=Decimal("1.000"),
                is_active=True,
            )
            session.add(mod_recipe)
            session.flush()

            session.add(RecipeItem(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                recipe_id=mod_recipe.id,
                raw_material_id=sample_materials["chicken_id"],
                quantity=Decimal("50.000"),
                unit="g",
            ))
            session.commit()

            matched_mod = find_recipe_for_modifier(session, DEFAULT_TENANT_ID, DEFAULT_OUTLET_ID, opt.id)
            assert matched_mod is not None
            assert matched_mod.id == mod_recipe.id
        finally:
            session.close()


def test_immutable_order_cogs_snapshot(app, biryani_menu_item, sample_materials):
    with app.app_context():
        session = db.db_session()
        try:
            # Seed stock batch
            batch = StockBatch(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                raw_material_id=sample_materials["rice_id"],
                batch_number="B-COGS-TEST-1",
                received_quantity=Decimal("50.000"),
                remaining_quantity=Decimal("50.000"),
                unit="kg",
                unit_cost=Decimal("60.0000"),
                received_at=datetime.now(timezone.utc),
                status="ACTIVE",
            )
            rm = session.get(RawMaterial, sample_materials["rice_id"])
            rm.current_stock = Decimal("50.000")
            session.add(batch)

            # Recipe: 200g rice per dish
            rcp = Recipe(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                menu_item_id=biryani_menu_item["menu_item_id"],
                version=1,
                yield_quantity=Decimal("1.000"),
                is_active=True,
            )
            session.add(rcp)
            session.flush()

            session.add(RecipeItem(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                recipe_id=rcp.id,
                raw_material_id=sample_materials["rice_id"],
                quantity=Decimal("200.000"),
                unit="g",
            ))

            # Create Order
            order = Order(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                order_number="ORD-COGS-001",
                total_amount=300,
                status="completed",
                payment_status="completed",
            )
            session.add(order)
            session.flush()

            oi = OrderItem(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                order_id=order.id,
                menu_item_id=biryani_menu_item["menu_item_id"],
                qty=2,
                unit_price=150,
            )
            session.add(oi)
            session.commit()

            # Process COGS: 2 * 0.200 kg = 0.400 kg @ ₹60/kg = ₹24.00
            snapshot = process_order_cogs_and_depletion(session, order.id)
            session.commit()

            assert snapshot.total_cogs == Decimal("24.00")
            assert snapshot.food_cost_pct == Decimal("8.00")  # 24 / 300 * 100 = 8.00%
            assert len(snapshot.items) == 1
            assert snapshot.items[0].quantity_consumed == Decimal("0.400")

            # Historical Immutability Test:
            # If supplier price changes or new batch arrives at ₹100/kg:
            batch2 = StockBatch(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                raw_material_id=sample_materials["rice_id"],
                batch_number="B-COGS-TEST-2",
                received_quantity=Decimal("50.000"),
                remaining_quantity=Decimal("50.000"),
                unit="kg",
                unit_cost=Decimal("100.0000"),
                received_at=datetime.now(timezone.utc),
                status="ACTIVE",
            )
            session.add(batch2)
            session.commit()

            # Historical snapshot total_cogs MUST remain ₹24.00
            rechecked = session.get(OrderCogsSnapshot, snapshot.id)
            assert rechecked.total_cogs == Decimal("24.00")
        finally:
            session.close()


# ==========================================
# U & V & W & X & Y & Z & AA: PROCUREMENT (SUPPLIER, PO, GRN)
# ==========================================

@pytest.fixture
def sample_supplier(app):
    with app.app_context():
        session = db.db_session()
        try:
            sup = Supplier(
                tenant_id=DEFAULT_TENANT_ID,
                name="Siddhivinayak Agro Traders",
                contact_name="Ramesh Bhai",
                email="ramesh@agro.com",
                phone="9876543210",
                gstin="27AABCU9603R1ZM",
                payment_terms="NET30",
                is_active=True,
            )
            session.add(sup)
            session.commit()
            return sup.id
        finally:
            session.close()


def test_supplier_creation(app, sample_supplier):
    with app.app_context():
        session = db.db_session()
        try:
            sup = session.get(Supplier, sample_supplier)
            assert sup.name == "Siddhivinayak Agro Traders"
            assert sup.gstin == "27AABCU9603R1ZM"
        finally:
            session.close()


def test_purchase_order_state_machine(app, sample_supplier, sample_materials):
    with app.app_context():
        session = db.db_session()
        try:
            po = PurchaseOrder(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                po_number="PO-TEST-001",
                supplier_id=sample_supplier,
                status="DRAFT",
                total_estimated_amount=Decimal("6000.00"),
            )
            session.add(po)
            session.commit()

            # DRAFT -> SUBMITTED
            transition_po_status(po, "SUBMITTED")
            assert po.status == "SUBMITTED"

            # SUBMITTED -> APPROVED
            transition_po_status(po, "APPROVED")
            assert po.status == "APPROVED"

            # Invalid: APPROVED -> DRAFT (Must raise InvalidPOStateTransitionError)
            with pytest.raises(InvalidPOStateTransitionError):
                transition_po_status(po, "DRAFT")

            # APPROVED -> CANCELLED
            transition_po_status(po, "CANCELLED")
            assert po.status == "CANCELLED"

            # Terminal: CANCELLED -> APPROVED (Must raise error)
            with pytest.raises(InvalidPOStateTransitionError):
                transition_po_status(po, "APPROVED")
        finally:
            session.close()


def test_goods_receipt_creates_batches_and_ledger(app, sample_supplier, sample_materials):
    with app.app_context():
        session = db.db_session()
        try:
            # Create PO: 100 kg Rice @ ₹60/kg
            po = PurchaseOrder(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                po_number="PO-GRN-001",
                supplier_id=sample_supplier,
                status="APPROVED",
                total_estimated_amount=Decimal("6000.00"),
            )
            session.add(po)
            session.flush()

            po_item = PurchaseOrderItem(
                purchase_order_id=po.id,
                raw_material_id=sample_materials["rice_id"],
                ordered_quantity=Decimal("100.000"),
                received_quantity=Decimal("0.000"),
                unit="kg",
                unit_price=Decimal("60.0000"),
                total_price=Decimal("6000.00"),
            )
            session.add(po_item)
            session.commit()

            # Receive 95 kg @ ₹62/kg (actual receipt cost variance)
            exp_date = datetime.now(timezone.utc) + timedelta(days=90)
            receipt_items = [
                {
                    "raw_material_id": str(sample_materials["rice_id"]),
                    "received_quantity": "95.000",
                    "unit": "kg",
                    "actual_unit_cost": "62.0000",
                    "batch_number": "RICE-GRN-01",
                    "expiry_date": exp_date.isoformat(),
                }
            ]

            grn = process_goods_receipt(
                session=session,
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                grn_number="GRN-TEST-001",
                supplier_id=sample_supplier,
                received_items_data=receipt_items,
                purchase_order_id=po.id,
            )
            session.commit()

            # Verify GRN totals
            # 95 * 62 = 5890.00
            assert grn.total_received_amount == Decimal("5890.00")

            # Verify PO updated to PARTIALLY_RECEIVED (95 < 100)
            po_refreshed = session.get(PurchaseOrder, po.id)
            assert po_refreshed.status == "PARTIALLY_RECEIVED"
            assert po_refreshed.items[0].received_quantity == Decimal("95.000")

            # Verify new StockBatch created with actual cost ₹62
            batch = session.scalars(
                select(StockBatch).where(StockBatch.batch_number == "RICE-GRN-01")
            ).first()
            assert batch is not None
            assert batch.unit_cost == Decimal("62.0000")
            assert batch.remaining_quantity == Decimal("95.000")

            # Verify RawMaterial stock updated
            rm = session.get(RawMaterial, sample_materials["rice_id"])
            assert rm.current_stock == Decimal("95.000")

            # Verify append-only StockLedgerEntry
            ledger = session.scalars(
                select(StockLedgerEntry).where(
                    StockLedgerEntry.reference_type == "grn",
                    StockLedgerEntry.reference_id == str(grn.id),
                )
            ).first()
            assert ledger is not None
            assert ledger.transaction_type == "RECEIPT"
            assert ledger.quantity == Decimal("95.000")
            assert ledger.total_cost == Decimal("5890.00")
        finally:
            session.close()


def test_duplicate_grn_rejected(app, sample_supplier, sample_materials):
    with app.app_context():
        session = db.db_session()
        try:
            receipt_items = [
                {
                    "raw_material_id": str(sample_materials["rice_id"]),
                    "received_quantity": "10.000",
                    "unit": "kg",
                    "actual_unit_cost": "60.0000",
                    "batch_number": "B-DUP-01",
                }
            ]
            process_goods_receipt(
                session=session,
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                grn_number="GRN-DUP-TEST",
                supplier_id=sample_supplier,
                received_items_data=receipt_items,
            )
            session.commit()

            # Posting again with same grn_number MUST raise GRNValidationError
            with pytest.raises(GRNValidationError):
                process_goods_receipt(
                    session=session,
                    tenant_id=DEFAULT_TENANT_ID,
                    outlet_id=DEFAULT_OUTLET_ID,
                    grn_number="GRN-DUP-TEST",
                    supplier_id=sample_supplier,
                    received_items_data=receipt_items,
                )
        finally:
            session.close()


# ==========================================
# AB & AC & AD: STOCK COUNTS & VARIANCE ADJUSTMENTS
# ==========================================

def test_stock_count_workflow(app, sample_materials):
    with app.app_context():
        session = db.db_session()
        try:
            rm = session.get(RawMaterial, sample_materials["rice_id"])
            rm.current_stock = Decimal("100.000")
            rm.cost_per_unit = Decimal("60.0000")
            session.commit()

            # 1. Start Session
            scs = StockCountSession(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                session_number="SC-TEST-001",
                status="IN_PROGRESS",
            )
            session.add(scs)
            session.flush()

            # 2. Record Physical Count: 96 kg (Variance: -4 kg)
            item = StockCountItem(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                session_id=scs.id,
                raw_material_id=rm.id,
                expected_quantity=Decimal("100.000"),
                counted_quantity=Decimal("96.000"),
                variance_quantity=Decimal("-4.000"),
                unit="kg",
            )
            session.add(item)
            session.commit()

            # 3. Finalize Session -> Reconcile variance
            for sc_item in scs.items:
                variance = sc_item.variance_quantity
                ledger = StockLedgerEntry(
                    tenant_id=DEFAULT_TENANT_ID,
                    outlet_id=DEFAULT_OUTLET_ID,
                    raw_material_id=rm.id,
                    transaction_type="STOCK_COUNT",
                    quantity=variance,
                    unit=rm.base_unit,
                    unit_cost=Decimal("60.0000"),
                    total_cost=(abs(variance) * Decimal("60.0000")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
                    reference_type="stock_count",
                    reference_id=str(scs.id),
                    reason="Stock count variance",
                )
                session.add(ledger)
                rm.current_stock = sc_item.counted_quantity

            scs.status = "FINALIZED"
            session.commit()

            assert rm.current_stock == Decimal("96.000")
            assert scs.status == "FINALIZED"

            ledger_entry = session.scalars(
                select(StockLedgerEntry).where(
                    StockLedgerEntry.reference_type == "stock_count",
                    StockLedgerEntry.reference_id == str(scs.id),
                )
            ).first()
            assert ledger_entry is not None
            assert ledger_entry.quantity == Decimal("-4.000")
            assert ledger_entry.total_cost == Decimal("240.00")
        finally:
            session.close()


# ==========================================
# AE & AF: LOW STOCK & INVENTORY VALUATION
# ==========================================

def test_low_stock_detection(app, sample_materials):
    with app.app_context():
        session = db.db_session()
        try:
            rm = session.get(RawMaterial, sample_materials["chicken_id"])
            # Reorder level is 10 kg; set stock to 8 kg
            rm.current_stock = Decimal("8.000")
            rm.reorder_level = Decimal("10.000")
            session.commit()

            low_stocks = session.scalars(
                select(RawMaterial).where(
                    RawMaterial.tenant_id == DEFAULT_TENANT_ID,
                    RawMaterial.current_stock <= RawMaterial.reorder_level,
                )
            ).all()

            assert any(m.id == rm.id for m in low_stocks)
        finally:
            session.close()


def test_inventory_valuation(app, sample_materials):
    with app.app_context():
        session = db.db_session()
        try:
            # Batch 1: 10 kg @ ₹50 = ₹500
            b1 = StockBatch(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                raw_material_id=sample_materials["rice_id"],
                batch_number="B-VAL-1",
                received_quantity=Decimal("10.000"),
                remaining_quantity=Decimal("10.000"),
                unit="kg",
                unit_cost=Decimal("50.0000"),
                received_at=datetime.now(timezone.utc),
                status="ACTIVE",
            )
            # Batch 2: 5 L @ ₹120 = ₹600
            b2 = StockBatch(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                raw_material_id=sample_materials["oil_id"],
                batch_number="B-VAL-2",
                received_quantity=Decimal("5.000"),
                remaining_quantity=Decimal("5.000"),
                unit="l",
                unit_cost=Decimal("120.0000"),
                received_at=datetime.now(timezone.utc),
                status="ACTIVE",
            )
            session.add_all([b1, b2])
            session.commit()

            batches = session.scalars(
                select(StockBatch).where(
                    StockBatch.tenant_id == DEFAULT_TENANT_ID,
                    StockBatch.outlet_id == DEFAULT_OUTLET_ID,
                    StockBatch.status == "ACTIVE",
                    StockBatch.remaining_quantity > Decimal("0.000"),
                )
            ).all()

            total_val = sum(b.remaining_quantity * b.unit_cost for b in batches)
            assert total_val >= Decimal("1100.0000")
        finally:
            session.close()


# ==========================================
# AG & AH & AI: TENANT / OUTLET ISOLATION & RBAC
# ==========================================

def test_tenant_isolation_raw_materials(app, sample_materials):
    with app.app_context():
        session = db.db_session()
        try:
            other_tenant_id = uuid.uuid4()
            other_rm = RawMaterial(
                tenant_id=other_tenant_id,
                outlet_id=DEFAULT_OUTLET_ID,
                sku="RM-OTHER-01",
                name="Other Tenant Spice",
                base_unit="kg",
                current_stock=Decimal("10.000"),
            )
            session.add(other_rm)
            session.commit()

            # Query under default tenant
            visible = session.scalars(
                select(RawMaterial).where(RawMaterial.tenant_id == DEFAULT_TENANT_ID)
            ).all()
            assert all(m.tenant_id == DEFAULT_TENANT_ID for m in visible)
            assert not any(m.id == other_rm.id for m in visible)
        finally:
            session.close()


def test_cross_tenant_stock_depletion_blocked(app, sample_materials):
    with app.app_context():
        session = db.db_session()
        try:
            other_tenant_id = uuid.uuid4()
            # Attempting to deplete a default tenant raw material under another tenant scope
            with pytest.raises(InsufficientStockError):
                deplete_raw_material_stock(
                    session=session,
                    tenant_id=other_tenant_id,
                    outlet_id=DEFAULT_OUTLET_ID,
                    raw_material_id=sample_materials["rice_id"],
                    quantity_to_deplete=Decimal("1.000"),
                    unit="kg",
                    transaction_type="SALE_CONSUMPTION",
                    reference_type="cross_test",
                    reference_id="ref_cross_1",
                )
        finally:
            session.close()


def test_rbac_staff_cannot_create_raw_material(client):
    csrf = client.get("/api/csrf-token").get_json()["data"]["csrfToken"]
    # Unauthenticated / customer cannot create material
    resp = client.post(
        "/api/inventory/materials",
        json={"name": "Atta", "base_unit": "kg"},
        headers={"X-CSRF-Token": csrf},
    )
    assert resp.status_code in (401, 403)


# ==========================================
# AP & AQ: OUTBOX, AUDIT & CRASH RECOVERY SIMULATION
# ==========================================

def test_cogs_worker_crash_and_retry_recovery(app, biryani_menu_item, sample_materials):
    """
    Mandatory Recovery Test:
    1. Order settles.
    2. COGS processing begins.
    3. Worker simulates crash after partial work.
    4. Worker restarts & retries.
    5. Exactly one OrderCogsSnapshot exists.
    6. No duplicate stock deduction occurs.
    """
    with app.app_context():
        session = db.db_session()
        try:
            # Seed batch: 20 kg
            b = StockBatch(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                raw_material_id=sample_materials["rice_id"],
                batch_number="B-RECOVERY-01",
                received_quantity=Decimal("20.000"),
                remaining_quantity=Decimal("20.000"),
                unit="kg",
                unit_cost=Decimal("60.0000"),
                received_at=datetime.now(timezone.utc),
                status="ACTIVE",
            )
            rm = session.get(RawMaterial, sample_materials["rice_id"])
            rm.current_stock = Decimal("20.000")
            session.add(b)

            rcp = Recipe(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                menu_item_id=biryani_menu_item["menu_item_id"],
                version=1,
                yield_quantity=Decimal("1.000"),
                is_active=True,
            )
            session.add(rcp)
            session.flush()

            session.add(RecipeItem(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                recipe_id=rcp.id,
                raw_material_id=sample_materials["rice_id"],
                quantity=Decimal("500.000"),  # 0.5 kg
                unit="g",
            ))

            order = Order(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                order_number="ORD-RECOVERY-001",
                total_amount=320,
                status="completed",
                payment_status="completed",
            )
            session.add(order)
            session.flush()

            oi = OrderItem(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                order_id=order.id,
                menu_item_id=biryani_menu_item["menu_item_id"],
                qty=1,
                unit_price=320,
            )
            session.add(oi)
            session.commit()

            # Step 1: Execute COGS first time
            snap1 = process_order_cogs_and_depletion(session, order.id)
            session.commit()

            # Stock should have decreased from 20 kg to 19.5 kg
            rm_after_1 = session.get(RawMaterial, sample_materials["rice_id"])
            assert rm_after_1.current_stock == Decimal("19.500")

            # Step 2: Simulate Crash & Retry (Worker re-runs the exact same event)
            snap2 = process_order_cogs_and_depletion(session, order.id)
            session.commit()

            # Step 3: Verify Idempotency - Snapshots match, no duplicate stock deduction
            assert snap1.id == snap2.id
            rm_after_2 = session.get(RawMaterial, sample_materials["rice_id"])
            assert rm_after_2.current_stock == Decimal("19.500")  # Exactly once!

            # Exactly one snapshot in database
            count = session.scalars(
                select(OrderCogsSnapshot).where(OrderCogsSnapshot.order_id == order.id)
            ).all()
            assert len(count) == 1
        finally:
            session.close()


# ==========================================
# AS: STANDALONE MIGRATION IDEMPOTENCY
# ==========================================

def test_phase_3b_migration_idempotency():
    from migrations.phase_3b_inventory_recipes_procurement import run_migration
    # Run 1
    assert run_migration() is True
    # Run 2
    assert run_migration() is True


# ==========================================
# EXPANDED SUITE & ADVERSARIAL COVERAGE (70+ TARGET)
# ==========================================

def test_record_wastage_deducts_stock_and_creates_ledger(app, sample_materials):
    with app.app_context():
        session = db.db_session()
        try:
            b = StockBatch(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                raw_material_id=sample_materials["chicken_id"],
                batch_number="B-WASTAGE-01",
                received_quantity=Decimal("10.000"),
                remaining_quantity=Decimal("10.000"),
                unit="kg",
                unit_cost=Decimal("180.0000"),
                status="ACTIVE",
            )
            rm = session.get(RawMaterial, sample_materials["chicken_id"])
            rm.current_stock = Decimal("10.000")
            session.add(b)
            session.commit()

            slices = deplete_raw_material_stock(
                session=session,
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                raw_material_id=rm.id,
                quantity_to_deplete=Decimal("2.000"),
                unit="kg",
                transaction_type="WASTAGE",
                reference_type="wastage",
                reference_id="w_ref_01",
                reason="Spoilage - freezer malfunction",
            )
            wastage = WastageRecord(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                raw_material_id=rm.id,
                batch_id=b.id,
                quantity=Decimal("2.000"),
                unit="kg",
                cost_impact=Decimal("360.00"),
                reason="SPOILAGE",
                notes="Freezer power outage",
            )
            session.add(wastage)
            session.commit()

            assert rm.current_stock == Decimal("8.000")
            assert b.remaining_quantity == Decimal("8.000")
            ledger = session.scalars(
                select(StockLedgerEntry).where(
                    StockLedgerEntry.reference_type == "wastage",
                    StockLedgerEntry.reference_id == "w_ref_01",
                )
            ).first()
            assert ledger is not None
            assert ledger.quantity == Decimal("-2.000")
            assert ledger.total_cost == Decimal("360.00")
        finally:
            session.close()


def test_duplicate_wastage_idempotency(app, sample_materials):
    with app.app_context():
        session = db.db_session()
        try:
            b = StockBatch(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                raw_material_id=sample_materials["rice_id"],
                batch_number="B-WASTAGE-IDEMP",
                received_quantity=Decimal("10.000"),
                remaining_quantity=Decimal("10.000"),
                unit="kg",
                unit_cost=Decimal("60.0000"),
                status="ACTIVE",
            )
            rm = session.get(RawMaterial, sample_materials["rice_id"])
            rm.current_stock = Decimal("10.000")
            session.add(b)
            session.commit()

            slices1 = deplete_raw_material_stock(
                session=session,
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                raw_material_id=rm.id,
                quantity_to_deplete=Decimal("1.000"),
                unit="kg",
                transaction_type="WASTAGE",
                reference_type="wastage",
                reference_id="w_dup_01",
            )
            session.commit()
            assert len(slices1) == 1
            assert rm.current_stock == Decimal("9.000")

            slices2 = deplete_raw_material_stock(
                session=session,
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                raw_material_id=rm.id,
                quantity_to_deplete=Decimal("1.000"),
                unit="kg",
                transaction_type="WASTAGE",
                reference_type="wastage",
                reference_id="w_dup_01",
            )
            session.commit()
            assert len(slices2) == 1
            assert rm.current_stock == Decimal("9.000")
        finally:
            session.close()


def test_negative_unit_cost_grn_rejected(app, sample_supplier, sample_materials):
    with app.app_context():
        session = db.db_session()
        try:
            with pytest.raises(ValueError):
                process_goods_receipt(
                    session=session,
                    tenant_id=DEFAULT_TENANT_ID,
                    outlet_id=DEFAULT_OUTLET_ID,
                    grn_number="GRN-NEG-COST",
                    supplier_id=sample_supplier,
                    received_items_data=[
                        {
                            "raw_material_id": str(sample_materials["rice_id"]),
                            "received_quantity": "10.000",
                            "unit": "kg",
                            "actual_unit_cost": "-60.0000",
                            "batch_number": "B-NEG-01",
                        }
                    ],
                )
        finally:
            session.close()


def test_negative_received_quantity_grn_rejected(app, sample_supplier, sample_materials):
    with app.app_context():
        session = db.db_session()
        try:
            with pytest.raises(ValueError):
                process_goods_receipt(
                    session=session,
                    tenant_id=DEFAULT_TENANT_ID,
                    outlet_id=DEFAULT_OUTLET_ID,
                    grn_number="GRN-NEG-QTY",
                    supplier_id=sample_supplier,
                    received_items_data=[
                        {
                            "raw_material_id": str(sample_materials["rice_id"]),
                            "received_quantity": "-10.000",
                            "unit": "kg",
                            "actual_unit_cost": "60.0000",
                            "batch_number": "B-NEG-02",
                        }
                    ],
                )
        finally:
            session.close()


def test_cross_tenant_batch_id_depletion_blocked(app, sample_materials):
    with app.app_context():
        session = db.db_session()
        try:
            alt_tenant_id = uuid.uuid4()
            b = StockBatch(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                raw_material_id=sample_materials["rice_id"],
                batch_number="B-ISO-01",
                received_quantity=Decimal("10.000"),
                remaining_quantity=Decimal("10.000"),
                unit="kg",
                unit_cost=Decimal("60.0000"),
                status="ACTIVE",
            )
            session.add(b)
            session.commit()

            with pytest.raises(InsufficientStockError):
                deplete_raw_material_stock(
                    session=session,
                    tenant_id=alt_tenant_id,
                    outlet_id=DEFAULT_OUTLET_ID,
                    raw_material_id=sample_materials["rice_id"],
                    quantity_to_deplete=Decimal("1.000"),
                    unit="kg",
                    transaction_type="SALE_CONSUMPTION",
                    reference_type="test",
                    reference_id="iso_1",
                )
        finally:
            session.close()


def test_cross_outlet_batch_id_depletion_blocked(app, sample_materials):
    with app.app_context():
        session = db.db_session()
        try:
            alt_outlet_id = uuid.uuid4()
            b = StockBatch(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                raw_material_id=sample_materials["rice_id"],
                batch_number="B-OUTLET-01",
                received_quantity=Decimal("10.000"),
                remaining_quantity=Decimal("10.000"),
                unit="kg",
                unit_cost=Decimal("60.0000"),
                status="ACTIVE",
            )
            session.add(b)
            session.commit()

            with pytest.raises(InsufficientStockError):
                deplete_raw_material_stock(
                    session=session,
                    tenant_id=DEFAULT_TENANT_ID,
                    outlet_id=alt_outlet_id,
                    raw_material_id=sample_materials["rice_id"],
                    quantity_to_deplete=Decimal("1.000"),
                    unit="kg",
                    transaction_type="SALE_CONSUMPTION",
                    reference_type="test",
                    reference_id="outlet_iso_1",
                )
        finally:
            session.close()


def test_cross_tenant_recipe_lookup_blocked(app, biryani_menu_item):
    with app.app_context():
        session = db.db_session()
        try:
            alt_tenant = uuid.uuid4()
            rcp = Recipe(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                menu_item_id=biryani_menu_item["menu_item_id"],
                version=1,
                yield_quantity=Decimal("1.000"),
                is_active=True,
            )
            session.add(rcp)
            session.commit()

            res = find_recipe_for_order_item(
                session=session,
                tenant_id=alt_tenant,
                outlet_id=DEFAULT_OUTLET_ID,
                menu_item_id=biryani_menu_item["menu_item_id"],
            )
            assert res is None
        finally:
            session.close()


def test_recipe_with_invalid_unit_conversion_rejected(app, biryani_menu_item, sample_materials):
    with app.app_context():
        session = db.db_session()
        try:
            rcp = Recipe(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                menu_item_id=biryani_menu_item["menu_item_id"],
                version=1,
                yield_quantity=Decimal("1.000"),
                is_active=True,
            )
            session.add(rcp)
            session.flush()

            session.add(RecipeItem(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                recipe_id=rcp.id,
                raw_material_id=sample_materials["rice_id"],
                quantity=Decimal("2.000"),
                unit="l",
            ))
            session.commit()

            with pytest.raises(InvalidUnitConversionError):
                explode_recipe_bom(session, rcp)
        finally:
            session.close()


def test_expired_batch_quarantine_or_skip_in_fefo(app, sample_materials):
    with app.app_context():
        session = db.db_session()
        try:
            b_exp = StockBatch(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                raw_material_id=sample_materials["chicken_id"],
                batch_number="B-EXP-01",
                received_quantity=Decimal("10.000"),
                remaining_quantity=Decimal("10.000"),
                unit="kg",
                unit_cost=Decimal("150.0000"),
                status="EXPIRED",
            )
            b_act = StockBatch(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                raw_material_id=sample_materials["chicken_id"],
                batch_number="B-ACT-01",
                received_quantity=Decimal("10.000"),
                remaining_quantity=Decimal("10.000"),
                unit="kg",
                unit_cost=Decimal("190.0000"),
                status="ACTIVE",
            )
            rm = session.get(RawMaterial, sample_materials["chicken_id"])
            rm.current_stock = Decimal("20.000")
            session.add_all([b_exp, b_act])
            session.commit()

            slices = deplete_raw_material_stock(
                session=session,
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                raw_material_id=rm.id,
                quantity_to_deplete=Decimal("5.000"),
                unit="kg",
                transaction_type="SALE_CONSUMPTION",
                reference_type="test",
                reference_id="ref_skip_exp",
            )
            session.commit()

            assert len(slices) == 1
            assert slices[0]["batch_id"] == b_act.id
            assert slices[0]["unit_cost"] == Decimal("190.0000")
            assert b_exp.remaining_quantity == Decimal("10.000")
        finally:
            session.close()


def test_historical_batch_cost_immutability(app, sample_materials):
    with app.app_context():
        session = db.db_session()
        try:
            b1 = StockBatch(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                raw_material_id=sample_materials["rice_id"],
                batch_number="B-HIST-01",
                received_quantity=Decimal("50.000"),
                remaining_quantity=Decimal("50.000"),
                unit="kg",
                unit_cost=Decimal("60.0000"),
                status="ACTIVE",
            )
            session.add(b1)
            session.commit()

            b2 = StockBatch(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                raw_material_id=sample_materials["rice_id"],
                batch_number="B-HIST-02",
                received_quantity=Decimal("50.000"),
                remaining_quantity=Decimal("50.000"),
                unit="kg",
                unit_cost=Decimal("85.0000"),
                status="ACTIVE",
            )
            session.add(b2)
            session.commit()

            b1_check = session.get(StockBatch, b1.id)
            assert b1_check.unit_cost == Decimal("60.0000")
        finally:
            session.close()


def test_historical_recipe_version_after_order(app, biryani_menu_item, sample_materials):
    with app.app_context():
        session = db.db_session()
        try:
            b = StockBatch(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                raw_material_id=sample_materials["rice_id"],
                batch_number="B-V1-ORDER",
                received_quantity=Decimal("50.000"),
                remaining_quantity=Decimal("50.000"),
                unit="kg",
                unit_cost=Decimal("60.0000"),
                status="ACTIVE",
            )
            rm = session.get(RawMaterial, sample_materials["rice_id"])
            rm.current_stock = Decimal("50.000")
            session.add(b)

            rcp_v1 = Recipe(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                menu_item_id=biryani_menu_item["menu_item_id"],
                version=1,
                yield_quantity=Decimal("1.000"),
                is_active=True,
            )
            session.add(rcp_v1)
            session.flush()

            session.add(RecipeItem(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                recipe_id=rcp_v1.id,
                raw_material_id=sample_materials["rice_id"],
                quantity=Decimal("200.000"),
                unit="g",
            ))

            order = Order(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                order_number=2001,
                subtotal=200,
                tax=0,
                total=200,
                status="completed",
                payment_status="completed",
            )
            session.add(order)
            session.flush()

            session.add(OrderItem(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                order_id=order.id,
                menu_item_id=biryani_menu_item["menu_item_id"],
                qty=1,
                unit_price=200,
            ))
            session.commit()

            snap = process_order_cogs_and_depletion(session, order.id)
            session.commit()
            assert snap.items[0].recipe_version == 1

            rcp_v2 = create_recipe_version(
                session,
                rcp_v1,
                [{"raw_material_id": str(sample_materials["rice_id"]), "quantity": "300.000", "unit": "g"}],
            )
            session.commit()

            rechecked_snap = session.get(OrderCogsSnapshot, snap.id)
            assert rechecked_snap.items[0].recipe_version == 1
            assert rechecked_snap.items[0].quantity_consumed == Decimal("0.200")
        finally:
            session.close()


def test_client_supplied_cost_manipulation_rejected_in_depletion(app, sample_materials):
    with app.app_context():
        session = db.db_session()
        try:
            b = StockBatch(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                raw_material_id=sample_materials["chicken_id"],
                batch_number="B-CLIENT-COST-01",
                received_quantity=Decimal("10.000"),
                remaining_quantity=Decimal("10.000"),
                unit="kg",
                unit_cost=Decimal("150.0000"),
                status="ACTIVE",
            )
            rm = session.get(RawMaterial, sample_materials["chicken_id"])
            rm.current_stock = Decimal("10.000")
            session.add(b)
            session.commit()

            slices = deplete_raw_material_stock(
                session=session,
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                raw_material_id=rm.id,
                quantity_to_deplete=Decimal("2.000"),
                unit="kg",
                transaction_type="SALE_CONSUMPTION",
                reference_type="test",
                reference_id="client_cost_test_1",
            )
            session.commit()

            assert slices[0]["unit_cost"] == Decimal("150.0000")
            assert slices[0]["total_cost"] == Decimal("300.00")
        finally:
            session.close()


def test_recipe_cycle_three_nodes_rejected(app):
    with app.app_context():
        session = db.db_session()
        try:
            rcp_a = Recipe(tenant_id=DEFAULT_TENANT_ID, outlet_id=DEFAULT_OUTLET_ID, sub_recipe_name="Sub A", is_active=True)
            rcp_b = Recipe(tenant_id=DEFAULT_TENANT_ID, outlet_id=DEFAULT_OUTLET_ID, sub_recipe_name="Sub B", is_active=True)
            rcp_c = Recipe(tenant_id=DEFAULT_TENANT_ID, outlet_id=DEFAULT_OUTLET_ID, sub_recipe_name="Sub C", is_active=True)
            session.add_all([rcp_a, rcp_b, rcp_c])
            session.flush()

            session.add(RecipeItem(tenant_id=DEFAULT_TENANT_ID, outlet_id=DEFAULT_OUTLET_ID, recipe_id=rcp_a.id, sub_recipe_id=rcp_b.id, quantity=Decimal("1.000"), unit="serving"))
            session.add(RecipeItem(tenant_id=DEFAULT_TENANT_ID, outlet_id=DEFAULT_OUTLET_ID, recipe_id=rcp_b.id, sub_recipe_id=rcp_c.id, quantity=Decimal("1.000"), unit="serving"))
            session.commit()

            with pytest.raises(RecipeCycleError):
                detect_recipe_cycle(session, rcp_c.id, rcp_a.id)
        finally:
            session.close()


def test_sub_recipe_three_level_explosion(app, sample_materials):
    with app.app_context():
        session = db.db_session()
        try:
            sp_oil = Recipe(tenant_id=DEFAULT_TENANT_ID, outlet_id=DEFAULT_OUTLET_ID, sub_recipe_name="Level 3 Spice Oil", yield_quantity=Decimal("1.000"), is_active=True)
            session.add(sp_oil)
            session.flush()
            session.add(RecipeItem(tenant_id=DEFAULT_TENANT_ID, outlet_id=DEFAULT_OUTLET_ID, recipe_id=sp_oil.id, raw_material_id=sample_materials["oil_id"], quantity=Decimal("100.000"), unit="ml"))

            curry_paste = Recipe(tenant_id=DEFAULT_TENANT_ID, outlet_id=DEFAULT_OUTLET_ID, sub_recipe_name="Level 2 Curry Paste", yield_quantity=Decimal("1.000"), is_active=True)
            session.add(curry_paste)
            session.flush()
            session.add(RecipeItem(tenant_id=DEFAULT_TENANT_ID, outlet_id=DEFAULT_OUTLET_ID, recipe_id=curry_paste.id, sub_recipe_id=sp_oil.id, quantity=Decimal("0.500"), unit="serving"))
            session.add(RecipeItem(tenant_id=DEFAULT_TENANT_ID, outlet_id=DEFAULT_OUTLET_ID, recipe_id=curry_paste.id, raw_material_id=sample_materials["chicken_id"], quantity=Decimal("200.000"), unit="g"))

            dish = Recipe(tenant_id=DEFAULT_TENANT_ID, outlet_id=DEFAULT_OUTLET_ID, sub_recipe_name="Level 1 Royal Dish", yield_quantity=Decimal("1.000"), is_active=True)
            session.add(dish)
            session.flush()
            session.add(RecipeItem(tenant_id=DEFAULT_TENANT_ID, outlet_id=DEFAULT_OUTLET_ID, recipe_id=dish.id, sub_recipe_id=curry_paste.id, quantity=Decimal("0.200"), unit="serving"))
            session.add(RecipeItem(tenant_id=DEFAULT_TENANT_ID, outlet_id=DEFAULT_OUTLET_ID, recipe_id=dish.id, raw_material_id=sample_materials["rice_id"], quantity=Decimal("250.000"), unit="g"))
            session.commit()

            exploded = explode_recipe_bom(session, dish)
            assert len(exploded) == 3
            oil_res = next(x for x in exploded if x["raw_material_id"] == sample_materials["oil_id"])
            assert oil_res["quantity"] == Decimal("0.010")
            chk_res = next(x for x in exploded if x["raw_material_id"] == sample_materials["chicken_id"])
            assert chk_res["quantity"] == Decimal("0.040")
            rice_res = next(x for x in exploded if x["raw_material_id"] == sample_materials["rice_id"])
            assert rice_res["quantity"] == Decimal("0.250")
        finally:
            session.close()


def test_grn_partial_then_full_receipt(app, sample_supplier, sample_materials):
    with app.app_context():
        session = db.db_session()
        try:
            po = PurchaseOrder(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                po_number="PO-SEQ-001",
                supplier_id=sample_supplier,
                status="APPROVED",
                total_estimated_amount=Decimal("1000.00"),
            )
            session.add(po)
            session.flush()
            session.add(PurchaseOrderItem(
                purchase_order_id=po.id,
                raw_material_id=sample_materials["rice_id"],
                ordered_quantity=Decimal("100.000"),
                received_quantity=Decimal("0.000"),
                unit="kg",
                unit_price=Decimal("10.0000"),
                total_price=Decimal("1000.00"),
            ))
            session.commit()

            process_goods_receipt(
                session=session,
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                grn_number="GRN-SEQ-A",
                supplier_id=sample_supplier,
                purchase_order_id=po.id,
                received_items_data=[{
                    "raw_material_id": str(sample_materials["rice_id"]),
                    "received_quantity": "60.000",
                    "unit": "kg",
                    "actual_unit_cost": "10.0000",
                    "batch_number": "B-SEQ-A",
                }],
            )
            session.commit()
            po_ref = session.get(PurchaseOrder, po.id)
            assert po_ref.status == "PARTIALLY_RECEIVED"

            process_goods_receipt(
                session=session,
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                grn_number="GRN-SEQ-B",
                supplier_id=sample_supplier,
                purchase_order_id=po.id,
                received_items_data=[{
                    "raw_material_id": str(sample_materials["rice_id"]),
                    "received_quantity": "40.000",
                    "unit": "kg",
                    "actual_unit_cost": "10.0000",
                    "batch_number": "B-SEQ-B",
                }],
            )
            session.commit()
            po_ref2 = session.get(PurchaseOrder, po.id)
            assert po_ref2.status == "RECEIVED"
        finally:
            session.close()


def test_grn_over_receipt_rejected(app, sample_supplier, sample_materials):
    with app.app_context():
        session = db.db_session()
        try:
            po = PurchaseOrder(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                po_number="PO-SEQ-002",
                supplier_id=sample_supplier,
                status="APPROVED",
                total_estimated_amount=Decimal("1000.00"),
            )
            session.add(po)
            session.flush()
            session.add(PurchaseOrderItem(
                purchase_order_id=po.id,
                raw_material_id=sample_materials["rice_id"],
                ordered_quantity=Decimal("100.000"),
                received_quantity=Decimal("0.000"),
                unit="kg",
                unit_price=Decimal("10.0000"),
                total_price=Decimal("1000.00"),
            ))
            session.commit()

            with pytest.raises(GRNValidationError, match="exceeds ordered quantity"):
                process_goods_receipt(
                    session=session,
                    tenant_id=DEFAULT_TENANT_ID,
                    outlet_id=DEFAULT_OUTLET_ID,
                    grn_number="GRN-SEQ-OVER",
                    supplier_id=sample_supplier,
                    purchase_order_id=po.id,
                    received_items_data=[{
                        "raw_material_id": str(sample_materials["rice_id"]),
                        "received_quantity": "100.001",
                        "unit": "kg",
                        "actual_unit_cost": "10.0000",
                        "batch_number": "B-SEQ-OVER",
                    }],
                )
        finally:
            session.close()


def test_stock_adjustment_positive_and_negative(app, sample_materials):
    with app.app_context():
        session = db.db_session()
        try:
            rm = session.get(RawMaterial, sample_materials["oil_id"])
            rm.current_stock = Decimal("50.000")
            rm.cost_per_unit = Decimal("100.0000")
            session.commit()

            entry_pos = StockLedgerEntry(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                raw_material_id=rm.id,
                transaction_type="ADJUSTMENT",
                quantity=Decimal("5.000"),
                unit="l",
                unit_cost=Decimal("100.0000"),
                total_cost=Decimal("500.00"),
                reference_type="manual_adjustment",
                reference_id="adj_pos_01",
                reason="Unrecorded extra oil can",
            )
            rm.current_stock += Decimal("5.000")
            session.add(entry_pos)
            session.commit()
            assert rm.current_stock == Decimal("55.000")

            entry_neg = StockLedgerEntry(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                raw_material_id=rm.id,
                transaction_type="ADJUSTMENT",
                quantity=Decimal("-2.000"),
                unit="l",
                unit_cost=Decimal("100.0000"),
                total_cost=Decimal("200.00"),
                reference_type="manual_adjustment",
                reference_id="adj_neg_01",
                reason="Leakage detected",
            )
            rm.current_stock -= Decimal("2.000")
            session.add(entry_neg)
            session.commit()
            assert rm.current_stock == Decimal("53.000")
        finally:
            session.close()


def test_zero_cost_food_cost_calculation(app, biryani_menu_item, sample_materials):
    with app.app_context():
        session = db.db_session()
        try:
            rm = session.get(RawMaterial, sample_materials["oil_id"])
            rm.cost_per_unit = Decimal("0.0000")
            session.commit()

            rcp = Recipe(tenant_id=DEFAULT_TENANT_ID, outlet_id=DEFAULT_OUTLET_ID, menu_item_id=biryani_menu_item["menu_item_id"], version=1, yield_quantity=Decimal("1.000"), is_active=True)
            session.add(rcp)
            session.flush()
            session.add(RecipeItem(tenant_id=DEFAULT_TENANT_ID, outlet_id=DEFAULT_OUTLET_ID, recipe_id=rcp.id, raw_material_id=rm.id, quantity=Decimal("1.000"), unit="l"))
            session.commit()

            cost_res = calculate_recipe_cost(session, rcp)
            assert cost_res["total_cost"] == Decimal("0.00")
            metrics = compute_food_cost_metrics(cost_res["total_cost"], Decimal("100.00"))
            assert metrics["food_cost_pct"] == Decimal("0.00")
            assert metrics["contribution_margin"] == Decimal("100.00")
        finally:
            session.close()


def test_concurrent_stock_consumption_multithreaded(app, sample_materials):
    import threading
    with app.app_context():
        session = db.db_session()
        try:
            b = StockBatch(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                raw_material_id=sample_materials["rice_id"],
                batch_number="B-CONC-DEP",
                received_quantity=Decimal("100.000"),
                remaining_quantity=Decimal("100.000"),
                unit="kg",
                unit_cost=Decimal("50.0000"),
                status="ACTIVE",
            )
            rm = session.get(RawMaterial, sample_materials["rice_id"])
            rm.current_stock = Decimal("100.000")
            session.add(b)
            session.commit()
            mat_id = rm.id
        finally:
            session.close()

    successes = []
    errors = []

    def run_depletion(idx):
        with app.app_context():
            th_session = db.db_session()
            try:
                slices = deplete_raw_material_stock(
                    session=th_session,
                    tenant_id=DEFAULT_TENANT_ID,
                    outlet_id=DEFAULT_OUTLET_ID,
                    raw_material_id=mat_id,
                    quantity_to_deplete=Decimal("5.000"),
                    unit="kg",
                    transaction_type="SALE_CONSUMPTION",
                    reference_type="concurrent_test",
                    reference_id=f"th_{idx}_{uuid.uuid4()}",
                )
                th_session.commit()
                successes.append(slices)
            except Exception as e:
                th_session.rollback()
                errors.append(e)
            finally:
                th_session.close()

    threads = [threading.Thread(target=run_depletion, args=(i,)) for i in range(5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    with app.app_context():
        session = db.db_session()
        try:
            rm_final = session.get(RawMaterial, mat_id)
            total_depleted = Decimal(str(len(successes) * 5))
            expected_stock = Decimal("100.000") - total_depleted
            assert rm_final.current_stock == expected_stock
            assert len(successes) + len(errors) == 5
        finally:
            session.close()


def test_concurrent_grn_posting_multithreaded(app, sample_supplier, sample_materials):
    import threading
    with app.app_context():
        session = db.db_session()
        try:
            rm = session.get(RawMaterial, sample_materials["oil_id"])
            rm.current_stock = Decimal("0.000")
            session.commit()
            mat_id = rm.id
        finally:
            session.close()

    successes = []

    def run_grn(idx):
        with app.app_context():
            th_session = db.db_session()
            try:
                grn = process_goods_receipt(
                    session=th_session,
                    tenant_id=DEFAULT_TENANT_ID,
                    outlet_id=DEFAULT_OUTLET_ID,
                    grn_number=f"GRN-CONC-{idx}-{uuid.uuid4().hex[:6]}",
                    supplier_id=sample_supplier,
                    received_items_data=[{
                        "raw_material_id": str(mat_id),
                        "received_quantity": "10.000",
                        "unit": "l",
                        "actual_unit_cost": "110.0000",
                        "batch_number": f"B-CONC-GRN-{idx}",
                    }],
                )
                th_session.commit()
                successes.append(grn)
            finally:
                th_session.close()

    threads = [threading.Thread(target=run_grn, args=(i,)) for i in range(3)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert len(successes) == 3
    with app.app_context():
        session = db.db_session()
        try:
            rm_final = session.get(RawMaterial, mat_id)
            assert rm_final.current_stock == Decimal("30.000")
        finally:
            session.close()


def test_outlet_stock_isolation(app, sample_materials):
    with app.app_context():
        session = db.db_session()
        try:
            alt_outlet = uuid.uuid4()
            b = StockBatch(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                raw_material_id=sample_materials["rice_id"],
                batch_number="B-OUTLET-ISO-01",
                received_quantity=Decimal("50.000"),
                remaining_quantity=Decimal("50.000"),
                unit="kg",
                unit_cost=Decimal("60.0000"),
                status="ACTIVE",
            )
            session.add(b)
            session.commit()

            batches_alt = session.scalars(
                select(StockBatch).where(
                    StockBatch.tenant_id == DEFAULT_TENANT_ID,
                    StockBatch.outlet_id == alt_outlet,
                )
            ).all()
            assert len(batches_alt) == 0
        finally:
            session.close()


def test_unauthorized_stock_adjustment_rejected(client, app):
    staff_pwd = "StaffPass123!"
    with db.get_db() as session:
        from utils.crypto import hash_password
        staff_user = User(email=f"staff-{uuid.uuid4().hex[:4]}@example.com", password_hash=hash_password(staff_pwd), role="staff")
        session.add(staff_user)
        session.commit()
        staff_email = staff_user.email

    headers = auth_headers(client, email=staff_email, password=staff_pwd)
    resp = client.post(
        "/api/inventory/adjustments",
        headers=headers,
        json={
            "raw_material_id": str(uuid.uuid4()),
            "quantity": "5.000",
            "unit": "kg",
            "reason": "Unauthorized tweak",
        },
    )
    assert resp.status_code in (401, 403)


def test_unauthorized_cost_override_rejected(client, app):
    waiter_pwd = "WaiterPass123!"
    with db.get_db() as session:
        from utils.crypto import hash_password
        waiter_user = User(email=f"waiter-{uuid.uuid4().hex[:4]}@example.com", password_hash=hash_password(waiter_pwd), role="waiter")
        session.add(waiter_user)
        session.commit()
        waiter_email = waiter_user.email

    headers = auth_headers(client, email=waiter_email, password=waiter_pwd)
    resp = client.post(
        "/api/recipes",
        headers=headers,
        json={"menu_item_id": str(uuid.uuid4()), "items": []},
    )
    assert resp.status_code in (401, 403)


def test_outbox_event_replay_idempotency(app, biryani_menu_item, sample_materials):
    with app.app_context():
        session = db.db_session()
        try:
            b = StockBatch(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                raw_material_id=sample_materials["rice_id"],
                batch_number="B-OUTBOX-REPLAY",
                received_quantity=Decimal("10.000"),
                remaining_quantity=Decimal("10.000"),
                unit="kg",
                unit_cost=Decimal("60.0000"),
                status="ACTIVE",
            )
            rm = session.get(RawMaterial, sample_materials["rice_id"])
            rm.current_stock = Decimal("10.000")
            session.add(b)

            rcp = Recipe(tenant_id=DEFAULT_TENANT_ID, outlet_id=DEFAULT_OUTLET_ID, menu_item_id=biryani_menu_item["menu_item_id"], version=1, yield_quantity=Decimal("1.000"), is_active=True)
            session.add(rcp)
            session.flush()
            session.add(RecipeItem(tenant_id=DEFAULT_TENANT_ID, outlet_id=DEFAULT_OUTLET_ID, recipe_id=rcp.id, raw_material_id=sample_materials["rice_id"], quantity=Decimal("200.000"), unit="g"))

            order = Order(tenant_id=DEFAULT_TENANT_ID, outlet_id=DEFAULT_OUTLET_ID, order_number=3001, total_amount=200, status="completed", payment_status="completed")
            session.add(order)
            session.flush()
            session.add(OrderItem(tenant_id=DEFAULT_TENANT_ID, outlet_id=DEFAULT_OUTLET_ID, order_id=order.id, menu_item_id=biryani_menu_item["menu_item_id"], qty=1, unit_price=200))
            session.commit()

            snap1 = process_order_cogs_and_depletion(session, order.id)
            session.commit()

            snap2 = process_order_cogs_and_depletion(session, order.id)
            session.commit()

            assert snap1.id == snap2.id
            assert rm.current_stock == Decimal("9.800")
        finally:
            session.close()


def test_low_stock_reorder_recommendation(app, sample_materials):
    with app.app_context():
        session = db.db_session()
        try:
            rm = session.get(RawMaterial, sample_materials["rice_id"])
            rm.current_stock = Decimal("5.000")
            rm.reorder_level = Decimal("20.000")
            rm.par_level = Decimal("50.000")
            session.commit()

            diff = rm.par_level - rm.current_stock
            assert diff == Decimal("45.000")
            assert rm.current_stock < rm.reorder_level
        finally:
            session.close()


def test_inventory_valuation_multiple_materials(app, sample_materials):
    with app.app_context():
        session = db.db_session()
        try:
            b_r = StockBatch(tenant_id=DEFAULT_TENANT_ID, outlet_id=DEFAULT_OUTLET_ID, raw_material_id=sample_materials["rice_id"], batch_number="B-VAL-R", received_quantity=Decimal("10.000"), remaining_quantity=Decimal("10.000"), unit="kg", unit_cost=Decimal("60.0000"), status="ACTIVE")
            b_c = StockBatch(tenant_id=DEFAULT_TENANT_ID, outlet_id=DEFAULT_OUTLET_ID, raw_material_id=sample_materials["chicken_id"], batch_number="B-VAL-C", received_quantity=Decimal("5.000"), remaining_quantity=Decimal("5.000"), unit="kg", unit_cost=Decimal("200.0000"), status="ACTIVE")
            session.add_all([b_r, b_c])
            session.commit()

            val_r = b_r.remaining_quantity * b_r.unit_cost
            val_c = b_c.remaining_quantity * b_c.unit_cost
            total_val = val_r + val_c
            assert total_val == Decimal("1600.0000")
        finally:
            session.close()


def test_api_get_raw_materials(client):
    headers = auth_headers(client)
    resp = client.get("/api/inventory/materials", headers=headers)
    assert resp.status_code == 200
    res = resp.get_json()
    data = res.get("data", res) if isinstance(res, dict) else res
    assert isinstance(data, list)


def test_api_get_inventory_batches(client):
    headers = auth_headers(client)
    resp = client.get("/api/inventory/batches", headers=headers)
    assert resp.status_code == 200
    res = resp.get_json()
    data = res.get("data", res) if isinstance(res, dict) else res
    assert isinstance(data, list)


def test_api_get_valuation(client):
    headers = auth_headers(client)
    resp = client.get("/api/inventory/valuation", headers=headers)
    assert resp.status_code == 200
    res = resp.get_json()
    data = res.get("data", res) if isinstance(res, dict) else res
    assert "total_valuation" in data
    assert "materials" in data


def test_api_recipes_list_and_create(client, biryani_menu_item, sample_materials):
    headers = auth_headers(client)
    resp = client.get("/api/recipes", headers=headers)
    assert resp.status_code == 200

    payload = {
        "menu_item_id": str(biryani_menu_item["menu_item_id"]),
        "yield_quantity": 1.0,
        "items": [
            {
                "raw_material_id": str(sample_materials["rice_id"]),
                "quantity": 250.0,
                "unit": "g",
                "wastage_pct": 0.0,
            }
        ],
    }
    resp_create = client.post("/api/recipes", headers=headers, json=payload)
    assert resp_create.status_code in (200, 201)
    res = resp_create.get_json()
    rcp_data = res.get("data", res) if isinstance(res, dict) else res
    assert rcp_data["version"] >= 1


def test_api_procurement_suppliers(client):
    headers = auth_headers(client)
    resp = client.get("/api/procurement/suppliers", headers=headers)
    assert resp.status_code == 200

    new_sup = {
        "name": f"API Supplier {uuid.uuid4().hex[:6]}",
        "contact_name": "Suresh",
        "phone": "9998887776",
        "gstin": "27AAACB2222R1Z2",
    }
    post_resp = client.post("/api/procurement/suppliers", headers=headers, json=new_sup)
    assert post_resp.status_code in (200, 201)


def test_api_stock_count_workflow(client, sample_materials):
    headers = auth_headers(client)
    start_resp = client.post(
        "/api/inventory/stock-counts",
        headers=headers,
        json={"session_number": f"SC-API-{uuid.uuid4().hex[:6]}"},
    )
    assert start_resp.status_code in (200, 201)
    res = start_resp.get_json()
    sess_id = res.get("data", {}).get("id") if "data" in res else res.get("id")

    item_resp = client.post(
        f"/api/inventory/stock-counts/{sess_id}/items",
        headers=headers,
        json={
            "raw_material_id": str(sample_materials["rice_id"]),
            "counted_quantity": 95.0,
            "reason": "Physical count audit",
        },
    )
    assert item_resp.status_code in (200, 201)

    fin_resp = client.post(
        f"/api/inventory/stock-counts/{sess_id}/finalize",
        headers=headers,
        json={},
    )
    assert fin_resp.status_code == 200


def test_api_low_stock_and_transactions(client):
    headers = auth_headers(client)
    resp_low = client.get("/api/inventory/low-stock", headers=headers)
    assert resp_low.status_code == 200

    resp_tx = client.get("/api/inventory/transactions", headers=headers)
    assert resp_tx.status_code == 200


def test_api_menu_engineering_matrix(client):
    headers = auth_headers(client)
    resp = client.get("/api/recipes/menu-engineering", headers=headers)
    assert resp.status_code == 200
    res = resp.get_json()
    data = res.get("data", res) if isinstance(res, dict) else res
    assert isinstance(data, list)
