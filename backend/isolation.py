from __future__ import annotations

import logging
import uuid
from typing import Any

from sqlalchemy import event
from sqlalchemy.orm import Session, with_loader_criteria

from request_context import (
    DEFAULT_OUTLET_ID,
    DEFAULT_TENANT_ID,
    get_current_context,
)

logger = logging.getLogger(__name__)


class TenantIsolationViolationError(Exception):
    """Raised when an ORM or database operation attempts unauthorized cross-tenant access."""
    status_code = 403

    def __init__(self, message: str = "Forbidden: Cross-tenant operation blocked by isolation policy"):
        super().__init__(message)
        self.message = message


class OwnershipInvariantViolationError(Exception):
    """Raised when relationship consistency across tenant or outlet boundaries is violated."""
    status_code = 400

    def __init__(self, message: str = "Relational ownership invariant violation"):
        super().__init__(message)
        self.message = message


_hooks_registered = False

def register_tenant_isolation_hooks():
    """
    Registers SQLAlchemy event listeners for:
    1. Automatic SELECT loader criteria (defense-in-depth query filtering).
    2. Atomic ownership invariant validation on insert/update before flush.
    """
    global _hooks_registered
    if _hooks_registered:
        return
    _hooks_registered = True

    @event.listens_for(Session, "do_orm_execute")
    def _enforce_tenant_isolation_criteria(execute_state):
        # Only modify SELECT queries
        if not execute_state.is_select:
            return

        if execute_state.execution_options.get("skip_tenant_isolation", False):
            return

        ctx = get_current_context()
        if ctx is None or ctx.is_system or ctx.role in ("superadmin", "platform_admin"):
            return

        try:
            from models import TenantScopedMixin, OutletScopedMixin

            tenant_filter_id = ctx.tenant_id or DEFAULT_TENANT_ID

            # Apply tenant isolation to any model inheriting from TenantScopedMixin
            execute_state.statement = execute_state.statement.options(
                with_loader_criteria(
                    TenantScopedMixin,
                    lambda cls: cls.tenant_id == tenant_filter_id,
                    include_aliases=True,
                )
            )

            # Apply outlet isolation if an outlet_id is actively scoped
            if ctx.outlet_id and ctx.role not in ("owner", "superadmin", "platform_admin"):
                execute_state.statement = execute_state.statement.options(
                    with_loader_criteria(
                        OutletScopedMixin,
                        lambda cls: cls.outlet_id == ctx.outlet_id,
                        include_aliases=True,
                    )
                )
        except Exception as e:
            logger.debug("Failed to apply loader criteria: %s", e)

    @event.listens_for(Session, "before_flush")
    def _validate_ownership_invariants(session, flush_context, instances):
        """
        Enforces relational consistency before flush.
        Prevents foreign cross-tenant and cross-outlet attachments.
        """
        ctx = get_current_context()

        for instance in list(session.new) + list(session.dirty):
            # 1. Automatic tenant_id propagation for newly instantiated records
            if hasattr(instance, "tenant_id") and getattr(instance, "tenant_id", None) is None:
                if ctx and ctx.tenant_id and not ctx.is_system:
                    instance.tenant_id = ctx.tenant_id
                else:
                    instance.tenant_id = DEFAULT_TENANT_ID

            if hasattr(instance, "outlet_id") and getattr(instance, "outlet_id", None) is None:
                if ctx and ctx.outlet_id and not ctx.is_system:
                    instance.outlet_id = ctx.outlet_id
                else:
                    instance.outlet_id = DEFAULT_OUTLET_ID

            # 2. Relationship Invariant: Order vs Table
            if instance.__class__.__name__ == "Order":
                if getattr(instance, "table", None) is not None:
                    tbl = instance.table
                    if tbl.tenant_id and instance.tenant_id and tbl.tenant_id != instance.tenant_id:
                        raise OwnershipInvariantViolationError(
                            f"Order tenant_id ({instance.tenant_id}) does not match Table tenant_id ({tbl.tenant_id})"
                        )
                    if tbl.outlet_id and instance.outlet_id and tbl.outlet_id != instance.outlet_id:
                        raise OwnershipInvariantViolationError(
                            f"Order outlet_id ({instance.outlet_id}) does not match Table outlet_id ({tbl.outlet_id})"
                        )

            # 2b. Relationship Invariant: OrderItem vs Order & MenuItem
            if instance.__class__.__name__ == "OrderItem":
                if getattr(instance, "order", None) is not None:
                    ord_inst = instance.order
                    if ord_inst.tenant_id and instance.tenant_id and ord_inst.tenant_id != instance.tenant_id:
                        raise OwnershipInvariantViolationError(
                            f"OrderItem tenant_id ({instance.tenant_id}) does not match Order tenant_id ({ord_inst.tenant_id})"
                        )
                    if ord_inst.outlet_id and instance.outlet_id and ord_inst.outlet_id != instance.outlet_id:
                        raise OwnershipInvariantViolationError(
                            f"OrderItem outlet_id ({instance.outlet_id}) does not match Order outlet_id ({ord_inst.outlet_id})"
                        )
                if getattr(instance, "menu_item", None) is not None:
                    mi = instance.menu_item
                    if mi.tenant_id and instance.tenant_id and mi.tenant_id != instance.tenant_id:
                        raise OwnershipInvariantViolationError(
                            f"OrderItem tenant_id ({instance.tenant_id}) does not match MenuItem tenant_id ({mi.tenant_id})"
                        )

            # 3. Relationship Invariant: KOT vs Order
            if instance.__class__.__name__ == "KOT":
                if getattr(instance, "order", None) is not None:
                    ord_inst = instance.order
                    if ord_inst.tenant_id and instance.tenant_id and ord_inst.tenant_id != instance.tenant_id:
                        raise OwnershipInvariantViolationError(
                            f"KOT tenant_id ({instance.tenant_id}) does not match Order tenant_id ({ord_inst.tenant_id})"
                        )
                    if ord_inst.outlet_id and instance.outlet_id and ord_inst.outlet_id != instance.outlet_id:
                        raise OwnershipInvariantViolationError(
                            f"KOT outlet_id ({instance.outlet_id}) does not match Order outlet_id ({ord_inst.outlet_id})"
                        )

            # 4. Relationship Invariant: OrderPayment, OrderSplit, OrderRefund vs Order
            if instance.__class__.__name__ in ("OrderPayment", "Payment", "SplitCharge", "OrderSplit", "OrderRefund"):
                ord_inst = getattr(instance, "order", None)
                if ord_inst is None and getattr(instance, "order_id", None):
                    from models import Order
                    ord_inst = session.get(Order, instance.order_id)
                if ord_inst is not None:
                    if ord_inst.tenant_id and instance.tenant_id and ord_inst.tenant_id != instance.tenant_id:
                        raise OwnershipInvariantViolationError(
                            f"{instance.__class__.__name__} tenant_id ({instance.tenant_id}) does not match Order tenant_id ({ord_inst.tenant_id})"
                        )
                    if ord_inst.outlet_id and instance.outlet_id and ord_inst.outlet_id != instance.outlet_id:
                        raise OwnershipInvariantViolationError(
                            f"{instance.__class__.__name__} outlet_id ({instance.outlet_id}) does not match Order outlet_id ({ord_inst.outlet_id})"
                        )

            if instance.__class__.__name__ == "OrderSplitItem":
                sp_inst = getattr(instance, "split", None)
                if sp_inst is None and getattr(instance, "order_split_id", None):
                    from models import OrderSplit
                    sp_inst = session.get(OrderSplit, instance.order_split_id)
                if sp_inst is not None:
                    if sp_inst.tenant_id and instance.tenant_id and sp_inst.tenant_id != instance.tenant_id:
                        raise OwnershipInvariantViolationError(
                            f"OrderSplitItem tenant_id ({instance.tenant_id}) does not match OrderSplit tenant_id ({sp_inst.tenant_id})"
                        )
                    if sp_inst.outlet_id and instance.outlet_id and sp_inst.outlet_id != instance.outlet_id:
                        raise OwnershipInvariantViolationError(
                            f"OrderSplitItem outlet_id ({instance.outlet_id}) does not match OrderSplit outlet_id ({sp_inst.outlet_id})"
                        )

            # 5. Relationship Invariant: CashMovement vs Shift
            if instance.__class__.__name__ == "CashMovement":
                sh = getattr(instance, "shift", None)
                if sh is None and getattr(instance, "shift_id", None):
                    from models import Shift
                    sh = session.get(Shift, instance.shift_id)
                if sh is not None:
                    if sh.tenant_id and instance.tenant_id and sh.tenant_id != instance.tenant_id:
                        raise OwnershipInvariantViolationError(
                            f"CashMovement tenant_id ({instance.tenant_id}) does not match Shift tenant_id ({sh.tenant_id})"
                        )
                    if sh.outlet_id and instance.outlet_id and sh.outlet_id != instance.outlet_id:
                        raise OwnershipInvariantViolationError(
                            f"CashMovement outlet_id ({instance.outlet_id}) does not match Shift outlet_id ({sh.outlet_id})"
                        )

            # 6. Relationship Invariant: StockTransaction vs InventoryItem
            if instance.__class__.__name__ == "StockTransaction":
                ii = getattr(instance, "inventory_item", None)
                if ii is None and getattr(instance, "inventory_item_id", None):
                    from models import InventoryItem
                    ii = session.get(InventoryItem, instance.inventory_item_id)
                if ii is not None:
                    if ii.tenant_id and instance.tenant_id and ii.tenant_id != instance.tenant_id:
                        raise OwnershipInvariantViolationError(
                            f"StockTransaction tenant_id ({instance.tenant_id}) does not match InventoryItem tenant_id ({ii.tenant_id})"
                        )
                    if ii.outlet_id and instance.outlet_id and ii.outlet_id != instance.outlet_id:
                        raise OwnershipInvariantViolationError(
                            f"StockTransaction outlet_id ({instance.outlet_id}) does not match InventoryItem outlet_id ({ii.outlet_id})"
                        )

            # 7. Device Operational Guard
            if instance.__class__.__name__ == "Device":
                if getattr(instance, "status", "") == "revoked" and not getattr(instance, "revoked_at", None):
                    from datetime import datetime, timezone
                    instance.revoked_at = datetime.now(timezone.utc)

            # 8. Relationship Invariant: ItemPortion vs MenuItem
            if instance.__class__.__name__ == "ItemPortion":
                mi = getattr(instance, "menu_item", None)
                if mi is None and getattr(instance, "menu_item_id", None):
                    from models import MenuItem
                    mi = session.get(MenuItem, instance.menu_item_id)
                if mi is not None and mi.tenant_id and instance.tenant_id and mi.tenant_id != instance.tenant_id:
                    raise OwnershipInvariantViolationError(
                        f"ItemPortion tenant_id ({instance.tenant_id}) does not match MenuItem tenant_id ({mi.tenant_id})"
                    )

            # 9. Relationship Invariant: ModifierOption vs ModifierGroup
            if instance.__class__.__name__ == "ModifierOption":
                grp = getattr(instance, "group", None)
                if grp is None and getattr(instance, "group_id", None):
                    from models import ModifierGroup
                    grp = session.get(ModifierGroup, instance.group_id)
                if grp is not None and grp.tenant_id and instance.tenant_id and grp.tenant_id != instance.tenant_id:
                    raise OwnershipInvariantViolationError(
                        f"ModifierOption tenant_id ({instance.tenant_id}) does not match ModifierGroup tenant_id ({grp.tenant_id})"
                    )

            # 10. Relationship Invariant: MenuItemModifierGroup vs MenuItem & ModifierGroup
            if instance.__class__.__name__ == "MenuItemModifierGroup":
                mi = getattr(instance, "menu_item", None)
                if mi is None and getattr(instance, "menu_item_id", None):
                    from models import MenuItem
                    mi = session.get(MenuItem, instance.menu_item_id)
                grp = getattr(instance, "group", None)
                if grp is None and getattr(instance, "group_id", None):
                    from models import ModifierGroup
                    grp = session.get(ModifierGroup, instance.group_id)
                if mi is not None and mi.tenant_id and instance.tenant_id and mi.tenant_id != instance.tenant_id:
                    raise OwnershipInvariantViolationError(
                        f"MenuItemModifierGroup tenant_id ({instance.tenant_id}) does not match MenuItem tenant_id ({mi.tenant_id})"
                    )
                if grp is not None and grp.tenant_id and instance.tenant_id and grp.tenant_id != instance.tenant_id:
                    raise OwnershipInvariantViolationError(
                        f"MenuItemModifierGroup tenant_id ({instance.tenant_id}) does not match ModifierGroup tenant_id ({grp.tenant_id})"
                    )

            # 11. Relationship Invariant: ChannelPricing vs MenuItem
            if instance.__class__.__name__ == "ChannelPricing":
                mi = getattr(instance, "menu_item", None)
                if mi is None and getattr(instance, "menu_item_id", None):
                    from models import MenuItem
                    mi = session.get(MenuItem, instance.menu_item_id)
                if mi is not None and mi.tenant_id and instance.tenant_id and mi.tenant_id != instance.tenant_id:
                    raise OwnershipInvariantViolationError(
                        f"ChannelPricing tenant_id ({instance.tenant_id}) does not match MenuItem tenant_id ({mi.tenant_id})"
                    )

            # 12. Relationship Invariant: OutletPricingOverride vs MenuItem
            if instance.__class__.__name__ == "OutletPricingOverride":
                mi = getattr(instance, "menu_item", None)
                if mi is None and getattr(instance, "menu_item_id", None):
                    from models import MenuItem
                    mi = session.get(MenuItem, instance.menu_item_id)
                if mi is not None and mi.tenant_id and instance.tenant_id and mi.tenant_id != instance.tenant_id:
                    raise OwnershipInvariantViolationError(
                        f"OutletPricingOverride tenant_id ({instance.tenant_id}) does not match MenuItem tenant_id ({mi.tenant_id})"
                    )

            # 13. Relationship Invariant: OrderItemModifier vs OrderItem & ModifierOption
            if instance.__class__.__name__ == "OrderItemModifier":
                oi = getattr(instance, "order_item", None)
                if oi is None and getattr(instance, "order_item_id", None):
                    from models import OrderItem
                    oi = session.get(OrderItem, instance.order_item_id)
                opt = getattr(instance, "modifier_option", None)
                if opt is None and getattr(instance, "modifier_option_id", None):
                    from models import ModifierOption
                    opt = session.get(ModifierOption, instance.modifier_option_id)
                if oi is not None:
                    if oi.tenant_id and instance.tenant_id and oi.tenant_id != instance.tenant_id:
                        raise OwnershipInvariantViolationError(
                            f"OrderItemModifier tenant_id ({instance.tenant_id}) does not match OrderItem tenant_id ({oi.tenant_id})"
                        )
                    if oi.outlet_id and instance.outlet_id and oi.outlet_id != instance.outlet_id:
                        raise OwnershipInvariantViolationError(
                            f"OrderItemModifier outlet_id ({instance.outlet_id}) does not match OrderItem outlet_id ({oi.outlet_id})"
                        )
                if opt is not None and opt.tenant_id and instance.tenant_id and opt.tenant_id != instance.tenant_id:
                    raise OwnershipInvariantViolationError(
                        f"OrderItemModifier tenant_id ({instance.tenant_id}) does not match ModifierOption tenant_id ({opt.tenant_id})"
                    )

            # 14. Phase 3B: StockBatch vs RawMaterial
            if instance.__class__.__name__ == "StockBatch":
                rm = getattr(instance, "raw_material", None)
                if rm is None and getattr(instance, "raw_material_id", None):
                    from models import RawMaterial
                    rm = session.get(RawMaterial, instance.raw_material_id)
                if rm is not None:
                    if rm.tenant_id and instance.tenant_id and rm.tenant_id != instance.tenant_id:
                        raise OwnershipInvariantViolationError(
                            f"StockBatch tenant_id ({instance.tenant_id}) does not match RawMaterial tenant_id ({rm.tenant_id})"
                        )
                    if rm.outlet_id and instance.outlet_id and rm.outlet_id != instance.outlet_id:
                        raise OwnershipInvariantViolationError(
                            f"StockBatch outlet_id ({instance.outlet_id}) does not match RawMaterial outlet_id ({rm.outlet_id})"
                        )

            # 15. Phase 3B: StockLedgerEntry vs RawMaterial & StockBatch
            if instance.__class__.__name__ == "StockLedgerEntry":
                rm = getattr(instance, "raw_material", None)
                if rm is None and getattr(instance, "raw_material_id", None):
                    from models import RawMaterial
                    rm = session.get(RawMaterial, instance.raw_material_id)
                if rm is not None:
                    if rm.tenant_id and instance.tenant_id and rm.tenant_id != instance.tenant_id:
                        raise OwnershipInvariantViolationError(
                            f"StockLedgerEntry tenant_id ({instance.tenant_id}) does not match RawMaterial tenant_id ({rm.tenant_id})"
                        )
                    if rm.outlet_id and instance.outlet_id and rm.outlet_id != instance.outlet_id:
                        raise OwnershipInvariantViolationError(
                            f"StockLedgerEntry outlet_id ({instance.outlet_id}) does not match RawMaterial outlet_id ({rm.outlet_id})"
                        )

            # 16. Phase 3B: Recipe vs MenuItem
            if instance.__class__.__name__ == "Recipe":
                mi = getattr(instance, "menu_item", None)
                if mi is None and getattr(instance, "menu_item_id", None):
                    from models import MenuItem
                    mi = session.get(MenuItem, instance.menu_item_id)
                if mi is not None and mi.tenant_id and instance.tenant_id and mi.tenant_id != instance.tenant_id:
                    raise OwnershipInvariantViolationError(
                        f"Recipe tenant_id ({instance.tenant_id}) does not match MenuItem tenant_id ({mi.tenant_id})"
                    )

            # 17. Phase 3B: RecipeItem vs Recipe & RawMaterial
            if instance.__class__.__name__ == "RecipeItem":
                rcp = getattr(instance, "recipe", None)
                if rcp is None and getattr(instance, "recipe_id", None):
                    from models import Recipe
                    rcp = session.get(Recipe, instance.recipe_id)
                if rcp is not None:
                    if rcp.tenant_id and instance.tenant_id and rcp.tenant_id != instance.tenant_id:
                        raise OwnershipInvariantViolationError(
                            f"RecipeItem tenant_id ({instance.tenant_id}) does not match Recipe tenant_id ({rcp.tenant_id})"
                        )
                    if rcp.outlet_id and instance.outlet_id and rcp.outlet_id != instance.outlet_id:
                        raise OwnershipInvariantViolationError(
                            f"RecipeItem outlet_id ({instance.outlet_id}) does not match Recipe outlet_id ({rcp.outlet_id})"
                        )
                rm = getattr(instance, "raw_material", None)
                if rm is None and getattr(instance, "raw_material_id", None):
                    from models import RawMaterial
                    rm = session.get(RawMaterial, instance.raw_material_id)
                if rm is not None and rm.tenant_id and instance.tenant_id and rm.tenant_id != instance.tenant_id:
                    raise OwnershipInvariantViolationError(
                        f"RecipeItem tenant_id ({instance.tenant_id}) does not match RawMaterial tenant_id ({rm.tenant_id})"
                    )

            # 18. Phase 3B: PurchaseOrderItem vs PurchaseOrder & RawMaterial
            if instance.__class__.__name__ == "PurchaseOrderItem":
                po = getattr(instance, "purchase_order", None)
                if po is None and getattr(instance, "purchase_order_id", None):
                    from models import PurchaseOrder
                    po = session.get(PurchaseOrder, instance.purchase_order_id)
                rm = getattr(instance, "raw_material", None)
                if rm is None and getattr(instance, "raw_material_id", None):
                    from models import RawMaterial
                    rm = session.get(RawMaterial, instance.raw_material_id)
                if po is not None and rm is not None and rm.tenant_id and po.tenant_id and rm.tenant_id != po.tenant_id:
                    raise OwnershipInvariantViolationError(
                        f"PurchaseOrderItem RawMaterial tenant_id ({rm.tenant_id}) does not match PurchaseOrder tenant_id ({po.tenant_id})"
                    )

            # 19. Phase 3B: GoodsReceipt vs PurchaseOrder
            if instance.__class__.__name__ == "GoodsReceipt":
                po = getattr(instance, "purchase_order", None)
                if po is None and getattr(instance, "purchase_order_id", None):
                    from models import PurchaseOrder
                    po = session.get(PurchaseOrder, instance.purchase_order_id)
                if po is not None:
                    if po.tenant_id and instance.tenant_id and po.tenant_id != instance.tenant_id:
                        raise OwnershipInvariantViolationError(
                            f"GoodsReceipt tenant_id ({instance.tenant_id}) does not match PurchaseOrder tenant_id ({po.tenant_id})"
                        )
                    if po.outlet_id and instance.outlet_id and po.outlet_id != instance.outlet_id:
                        raise OwnershipInvariantViolationError(
                            f"GoodsReceipt outlet_id ({instance.outlet_id}) does not match PurchaseOrder outlet_id ({po.outlet_id})"
                        )

            # 20. Phase 3B: GoodsReceiptItem vs GoodsReceipt & RawMaterial
            if instance.__class__.__name__ == "GoodsReceiptItem":
                grn = getattr(instance, "goods_receipt", None)
                if grn is None and getattr(instance, "goods_receipt_id", None):
                    from models import GoodsReceipt
                    grn = session.get(GoodsReceipt, instance.goods_receipt_id)
                rm = getattr(instance, "raw_material", None)
                if rm is None and getattr(instance, "raw_material_id", None):
                    from models import RawMaterial
                    rm = session.get(RawMaterial, instance.raw_material_id)
                if grn is not None and rm is not None and rm.tenant_id and grn.tenant_id and rm.tenant_id != grn.tenant_id:
                    raise OwnershipInvariantViolationError(
                        f"GoodsReceiptItem RawMaterial tenant_id ({rm.tenant_id}) does not match GoodsReceipt tenant_id ({grn.tenant_id})"
                    )

            # 21. Phase 3B: StockCountItem vs StockCountSession & RawMaterial
            if instance.__class__.__name__ == "StockCountItem":
                scs = getattr(instance, "session", None)
                if scs is None and getattr(instance, "session_id", None):
                    from models import StockCountSession
                    scs = session.get(StockCountSession, instance.session_id)
                rm = getattr(instance, "raw_material", None)
                if rm is None and getattr(instance, "raw_material_id", None):
                    from models import RawMaterial
                    rm = session.get(RawMaterial, instance.raw_material_id)
                if scs is not None and rm is not None and rm.tenant_id and scs.tenant_id and rm.tenant_id != scs.tenant_id:
                    raise OwnershipInvariantViolationError(
                        f"StockCountItem RawMaterial tenant_id ({rm.tenant_id}) does not match StockCountSession tenant_id ({scs.tenant_id})"
                    )

            # 22. Phase 3B: WastageRecord vs RawMaterial
            if instance.__class__.__name__ == "WastageRecord":
                rm = getattr(instance, "raw_material", None)
                if rm is None and getattr(instance, "raw_material_id", None):
                    from models import RawMaterial
                    rm = session.get(RawMaterial, instance.raw_material_id)
                if rm is not None and rm.tenant_id and instance.tenant_id and rm.tenant_id != instance.tenant_id:
                    raise OwnershipInvariantViolationError(
                        f"WastageRecord tenant_id ({instance.tenant_id}) does not match RawMaterial tenant_id ({rm.tenant_id})"
                    )

            # 23. Phase 3B: OrderCogsSnapshot vs Order
            if instance.__class__.__name__ == "OrderCogsSnapshot":
                ord_inst = getattr(instance, "order", None)
                if ord_inst is None and getattr(instance, "order_id", None):
                    from models import Order
                    ord_inst = session.get(Order, instance.order_id)
                if ord_inst is not None:
                    if ord_inst.tenant_id and instance.tenant_id and ord_inst.tenant_id != instance.tenant_id:
                        raise OwnershipInvariantViolationError(
                            f"OrderCogsSnapshot tenant_id ({instance.tenant_id}) does not match Order tenant_id ({ord_inst.tenant_id})"
                        )
                    if ord_inst.outlet_id and instance.outlet_id and ord_inst.outlet_id != instance.outlet_id:
                        raise OwnershipInvariantViolationError(
                            f"OrderCogsSnapshot outlet_id ({instance.outlet_id}) does not match Order outlet_id ({ord_inst.outlet_id})"
                        )

            # 24. Phase 3B: OrderCogsItemSnapshot vs OrderCogsSnapshot & RawMaterial
            if instance.__class__.__name__ == "OrderCogsItemSnapshot":
                cogs = getattr(instance, "snapshot", None)
                if cogs is None and getattr(instance, "snapshot_id", None):
                    from models import OrderCogsSnapshot
                    cogs = session.get(OrderCogsSnapshot, instance.snapshot_id)
                rm = getattr(instance, "raw_material", None)
                if rm is None and getattr(instance, "raw_material_id", None):
                    from models import RawMaterial
                    rm = session.get(RawMaterial, instance.raw_material_id)
                if cogs is not None and rm is not None and rm.tenant_id and cogs.tenant_id and rm.tenant_id != cogs.tenant_id:
                    raise OwnershipInvariantViolationError(
                        f"OrderCogsItemSnapshot RawMaterial tenant_id ({rm.tenant_id}) does not match OrderCogsSnapshot tenant_id ({cogs.tenant_id})"
                    )
