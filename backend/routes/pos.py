from __future__ import annotations

import re
import uuid
from datetime import datetime, time, timedelta, timezone
from flask import Blueprint, current_app, g, jsonify, request
from sqlalchemy import func, select, desc
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload

import db
from auth import log_audit as audit, require_role
from events import broker, order_topic_id
from models import (
    CashMovement,
    ChannelPricing,
    ItemPortion,
    MenuCategory,
    MenuItem,
    ModifierGroup,
    ModifierOption,
    Order,
    OrderItem,
    OrderItemModifier,
    OrderNumberCounter,
    OrderPayment,
    OrderRefund,
    OrderSplit,
    OrderSplitItem,
    OutletPricingOverride,
    OutboxEvent,
    RestaurantTable,
    Shift,
    User,
)
from realtime import broadcast
from routes.orders import serialize_order, _invalidate_admin_order_caches
from services.inventory import deduct_stock_for_order
from services.modifier_engine import ModifierEngine
from services.portion_pricing import resolve_unit_price
from services.pricing_engine import PricingEngine
from services.split_engine import SplitEngine, SplitInvariantViolationError
from services.refund_engine import RefundEngine, RefundValidationError, RefundAuthorizationError
from services.pos_calculator import (
    UnderTenderError,
    calculate_pos_financials,
    round_half_up,
    validate_tender_and_change,
)
from services.pos_rbac import (
    has_pos_permission,
    validate_cash_movement_authorization,
    validate_discount_governance,
)

pos_bp = Blueprint("pos", __name__, url_prefix="/api/pos")
IST = timezone(timedelta(hours=5, minutes=30))


def _next_order_number(session) -> int:
    counter = session.execute(
        select(OrderNumberCounter).filter_by(name="orders").with_for_update()
    ).scalar_one_or_none()
    if not counter:
        max_num = session.execute(select(func.coalesce(func.max(Order.order_number), 0))).scalar() or 0
        counter = OrderNumberCounter(name="orders", next_value=int(max_num) + 1)
        session.add(counter)
        session.flush()
    allocated = counter.next_value
    counter.next_value += 1
    return allocated


def _get_active_shift(session) -> Shift | None:
    return session.execute(
        select(Shift).filter_by(status="open").order_by(desc(Shift.opened_at))
    ).scalars().first()


def _calculate_shift_cash_ledger(session, shift_id: uuid.UUID, opening_cash: int) -> dict:
    """
    Computes cash position from the cash movements ledger and sales:
    Expected Cash = Opening Cash + Cash Sales + Additions - Drops - Payouts - Cash Refunds.
    """
    movements = session.execute(
        select(CashMovement).filter_by(shift_id=shift_id)
    ).scalars().all()

    additions = sum(m.amount for m in movements if m.type == "ADDITION")
    drops = sum(m.amount for m in movements if m.type == "DROP")
    payouts = sum(m.amount for m in movements if m.type == "PAYOUT")
    refunds = sum(m.amount for m in movements if m.type == "REFUND")

    # Cash sales from orders
    cash_sales = session.execute(
        select(func.coalesce(func.sum(Order.paid_cash), 0))
        .filter(Order.shift_id == shift_id, Order.payment_status == "paid")
    ).scalar() or 0

    expected_cash = int(opening_cash) + int(cash_sales) + int(additions) - int(drops) - int(payouts) - int(refunds)

    return {
        "cash_sales": int(cash_sales),
        "additions": int(additions),
        "drops": int(drops),
        "payouts": int(payouts),
        "refunds": int(refunds),
        "expected_cash": int(expected_cash),
        "movements": [m.to_dict() for m in movements],
    }


# ---------------------------------------------------------------------------
# SHIFT MANAGEMENT
# ---------------------------------------------------------------------------
@pos_bp.get("/shifts/current")
@require_role("staff")
def get_current_shift():
    with db.get_db() as session:
        shift = _get_active_shift(session)
        if not shift:
            return jsonify({"success": True, "shift": None})

        ledger = _calculate_shift_cash_ledger(session, shift.id, shift.opening_cash)

        online_sales = session.execute(
            select(func.coalesce(func.sum(Order.paid_online), 0))
            .filter(Order.shift_id == shift.id, Order.payment_status == "paid")
        ).scalar() or 0

        order_count = session.execute(
            select(func.count(Order.id))
            .filter(Order.shift_id == shift.id)
        ).scalar() or 0

        shift_dict = shift.to_dict()
        shift_dict["total_sales_cash"] = ledger["cash_sales"]
        shift_dict["total_sales_online"] = int(online_sales)
        shift_dict["total_orders_count"] = int(order_count)
        shift_dict["cash_additions"] = ledger["additions"]
        shift_dict["cash_drops"] = ledger["drops"]
        shift_dict["cash_payouts"] = ledger["payouts"]
        shift_dict["cash_refunds"] = ledger["refunds"]
        shift_dict["expected_cash_now"] = ledger["expected_cash"]
        shift_dict["cash_movements"] = ledger["movements"]

        return jsonify({"success": True, "shift": shift_dict})


from utils.crypto import verify_password

@pos_bp.post("/auth/pin")
def authenticate_pin():
    data = request.get_json(silent=True) or {}
    employee_code = str(data.get("employee_code") or "").strip()
    pin = str(data.get("pin") or "").strip()

    if not employee_code or not pin:
        return jsonify({"success": False, "message": "Employee code and PIN are required"}), 400

    from request_context import get_current_context
    from models import EmployeeProfile
    
    ctx = get_current_context()
    tenant_id = ctx.tenant_id
    outlet_id = ctx.outlet_id
    
    if not tenant_id:
        return jsonify({"success": False, "message": "Tenant context missing"}), 400

    with db.get_db() as session:
        employee = session.execute(
            select(EmployeeProfile).filter_by(tenant_id=tenant_id, employee_code=employee_code)
        ).scalar_one_or_none()

        if not employee or not employee.pos_access_pin_hash or employee.status != "active":
            audit(session, "pos.pin_auth_failed", "employee_profile", None, {"employee_code": employee_code, "reason": "invalid_employee"})
            # Generic error to prevent existence probing
            return jsonify({"success": False, "message": "Invalid PIN or inactive employee"}), 401

        if not verify_password(pin, employee.pos_access_pin_hash):
            audit(session, "pos.pin_auth_failed", "employee_profile", employee.id, {"employee_code": employee_code, "reason": "invalid_pin"})
            return jsonify({"success": False, "message": "Invalid PIN or inactive employee"}), 401

        if not employee.user_id:
            audit(session, "pos.pin_auth_failed", "employee_profile", employee.id, {"employee_code": employee_code, "reason": "no_user_mapping"})
            return jsonify({"success": False, "message": "Employee is not mapped to a system user"}), 401

        from models import User, UserOutletAccess, Role, RolePermission
        from sqlalchemy.orm import joinedload
        
        user = session.execute(
            select(User)
            .options(
                joinedload(User.outlet_access).joinedload(UserOutletAccess.role).joinedload(Role.permissions).joinedload(RolePermission.permission)
            )
            .filter_by(id=employee.user_id)
        ).unique().scalar_one_or_none()

        if user and getattr(user, "role_id", None):
            role = session.execute(
                select(Role).options(
                    joinedload(Role.permissions).joinedload(RolePermission.permission)
                ).filter_by(id=user.role_id)
            ).unique().scalar_one_or_none()
            user.role_rel = role
        elif user:
            user.role_rel = None

        from auth import resolve_user_authorization
        
        if not user or (hasattr(user, "status") and user.status != "active"):
            audit(session, "pos.pin_auth_failed", "employee_profile", employee.id, {"employee_code": employee_code, "reason": "user_not_found_or_inactive"})
            return jsonify({"success": False, "message": "User inactive"}), 401
            
        effective_role, permissions, permitted_outlet_ids = resolve_user_authorization(user, str(outlet_id) if outlet_id else None)
        
        if outlet_id and str(outlet_id) not in permitted_outlet_ids:
            audit(session, "pos.pin_auth_failed", "employee_profile", employee.id, {"employee_code": employee_code, "reason": "outlet_forbidden"})
            return jsonify({"success": False, "message": "Employee is not authorized for this outlet"}), 403
            
        import jwt
        token_payload = {
            "sub": str(user.id),
            "employee_profile_id": str(employee.id),
            "name": employee.full_name,
            "role": effective_role,
            "permissions": permissions,
            "exp": datetime.now(timezone.utc) + timedelta(hours=12),
            "iat": datetime.now(timezone.utc),
            "tenant_id": str(tenant_id),
            "outlet_id": str(outlet_id) if outlet_id else None
        }
        
        staff_token = jwt.encode(token_payload, current_app.config["JWT_SECRET_KEY"], algorithm="HS256")
        audit(session, "pos.pin_auth_success", "employee_profile", employee.id, {"employee_code": employee_code})
        
        return jsonify({
            "success": True,
            "staff_token": staff_token,
            "staff": {
                "id": str(user.id),
                "name": employee.full_name,
                "role": effective_role,
                "permissions": permissions
            }
        })

@pos_bp.post("/shifts/open")
@require_role("staff")
def open_shift():
    data = request.get_json(silent=True) or {}
    opening_cash = int(data.get("opening_cash") or 0)
    notes = str(data.get("notes") or "").strip()
    opened_by_name = str(data.get("opened_by_name") or g.current_user.get("email") or "Cashier").strip()

    with db.get_db() as session:
        existing = _get_active_shift(session)
        if existing:
            return jsonify({
                "success": False,
                "message": "A shift is already open. Please close it first.",
                "shift": existing.to_dict()
            }), 409

        user_id = None
        current_staff = getattr(g, "current_staff", None)
        if current_staff:
            opened_by_name = current_staff.get("name") or opened_by_name
            try:
                user_id = uuid.UUID(current_staff["id"])
            except Exception:
                pass
        else:
            try:
                user_id = uuid.UUID(g.current_user["id"])
            except Exception:
                pass

        shift = Shift(
            user_id=user_id,
            opened_by_name=opened_by_name,
            opening_cash=opening_cash,
            notes=notes,
            status="open",
        )
        session.add(shift)
        session.flush()

        # Record opening cash movement in ledger
        movement = CashMovement(
            shift_id=shift.id,
            amount=opening_cash,
            type="OPENING",
            reason="Shift Opening Float",
            created_by=user_id,
            created_by_name=opened_by_name,
        )
        session.add(movement)
        session.commit()
        session.refresh(shift)

        audit(session, "pos.shift_open", "shift", shift.id, {"opening_cash": opening_cash})
        return jsonify({
            "success": True,
            "message": "Shift opened successfully",
            "shift": shift.to_dict()
        }), 201


@pos_bp.post("/shifts/close")
@require_role("staff")
def close_shift():
    data = request.get_json(silent=True) or {}
    declared_cash = int(data.get("closing_cash_declared") or 0)
    notes = str(data.get("notes") or "").strip()

    with db.get_db() as session:
        shift = _get_active_shift(session)
        if not shift:
            return jsonify({"success": False, "message": "No active open shift found"}), 404

        ledger = _calculate_shift_cash_ledger(session, shift.id, shift.opening_cash)
        expected_cash = ledger["expected_cash"]
        cash_sales = ledger["cash_sales"]

        online_sales = session.execute(
            select(func.coalesce(func.sum(Order.paid_online), 0))
            .filter(Order.shift_id == shift.id, Order.payment_status == "paid")
        ).scalar() or 0

        order_count = session.execute(
            select(func.count(Order.id))
            .filter(Order.shift_id == shift.id)
        ).scalar() or 0

        variance = declared_cash - expected_cash
        now = datetime.now(timezone.utc)

        shift.closed_at = now
        shift.closing_cash_declared = declared_cash
        shift.closing_cash_expected = expected_cash
        shift.total_sales_cash = int(cash_sales)
        shift.total_sales_online = int(online_sales)
        shift.total_orders_count = int(order_count)
        shift.variance = variance
        if notes:
            shift.notes = f"{shift.notes} | Close notes: {notes}".strip(" |")
        shift.status = "closed"

        session.commit()
        session.refresh(shift)

        current_staff = getattr(g, "current_staff", None)
        closed_by_name = current_staff.get("name") if current_staff else (g.current_user.get("email") or "Cashier")
        audit_payload = {
            "declared": declared_cash,
            "expected": expected_cash,
            "variance": variance,
            "closed_by": closed_by_name,
        }
        if current_staff:
            audit_payload["staff_id"] = current_staff["id"]
        audit(session, "pos.shift_close", "shift", shift.id, audit_payload)

        return jsonify({
            "success": True,
            "message": "Shift closed successfully",
            "shift": shift.to_dict(),
            "summary": {
                "opening_cash": shift.opening_cash,
                "cash_sales": int(cash_sales),
                "online_sales": int(online_sales),
                "total_sales": int(cash_sales) + int(online_sales),
                "total_orders": int(order_count),
                "cash_additions": ledger["additions"],
                "cash_drops": ledger["drops"],
                "cash_payouts": ledger["payouts"],
                "cash_refunds": ledger["refunds"],
                "declared_cash": declared_cash,
                "expected_cash": expected_cash,
                "variance": variance,
            }
        })


@pos_bp.post("/shifts/cash-movement")
@require_role("staff")
def record_cash_movement():
    """
    Records an authorized cash movement (DROP, PAYOUT, ADDITION, REFUND).
    Drops and Payouts require Manager or Owner role, or a valid manager PIN.
    """
    data = request.get_json(silent=True) or {}
    movement_type = str(data.get("type") or "").strip().upper()
    amount = int(data.get("amount") or 0)
    reason = str(data.get("reason") or "").strip()
    manager_pin = data.get("manager_pin")

    if movement_type not in ("ADDITION", "DROP", "PAYOUT", "REFUND"):
        return jsonify({"success": False, "message": "Invalid movement type. Must be ADDITION, DROP, PAYOUT, or REFUND."}), 400

    if amount <= 0:
        return jsonify({"success": False, "message": "Movement amount must be greater than zero."}), 400

    if not reason:
        return jsonify({"success": False, "message": "A detailed reason is mandatory for all cash drawer movements."}), 400

    with db.get_db() as session:
        shift = _get_active_shift(session)
        if not shift:
            return jsonify({"success": False, "message": "No active shift open. Open a shift first."}), 400

        user_role = str(g.current_user.get("role", "staff")).lower()
        allowed, err_msg, auth_name = validate_cash_movement_authorization(
            session, movement_type, user_role, manager_pin
        )

        if not allowed:
            return jsonify({"success": False, "message": err_msg}), 403

        user_id = None
        current_staff = getattr(g, "current_staff", None)
        if current_staff:
            created_by_name = current_staff.get("name")
            try:
                user_id = uuid.UUID(current_staff["id"])
            except Exception:
                pass
        else:
            created_by_name = g.current_user.get("email") or "Staff"
            try:
                user_id = uuid.UUID(g.current_user["id"])
            except Exception:
                pass

        movement = CashMovement(
            shift_id=shift.id,
            amount=amount,
            type=movement_type,
            reason=reason,
            created_by=user_id,
            created_by_name=created_by_name,
            authorized_by_name=auth_name or user_role.title(),
        )
        session.add(movement)
        session.commit()
        session.refresh(movement)

        audit(session, f"pos.cash_{movement_type.lower()}", "shift", shift.id, {
            "amount": amount,
            "reason": reason,
            "authorized_by": auth_name or user_role
        })

        return jsonify({
            "success": True,
            "message": f"Cash {movement_type} of ₹{amount} recorded successfully",
            "movement": movement.to_dict()
        }), 201


# ---------------------------------------------------------------------------
# FAST CATALOG & TABLES FOR POS
# ---------------------------------------------------------------------------
@pos_bp.get("/menu")
@require_role("staff")
def get_pos_menu():
    with db.get_db() as session:
        categories = session.execute(
            select(MenuCategory).order_by(MenuCategory.display_order, MenuCategory.name)
        ).scalars().all()

        items = session.execute(
            select(MenuItem)
            .options(
                joinedload(MenuItem.category),
                joinedload(MenuItem.portions),
            )
            .filter(MenuItem.deleted_at.is_(None))
            .order_by(MenuItem.name)
        ).unique().scalars().all()

        cats_payload = [
            {
                "id": str(c.id),
                "name": c.name,
                "cgst_rate": float(c.cgst_rate or 2.5),
                "sgst_rate": float(c.sgst_rate or 2.5),
            }
            for c in categories
            if c.active
        ]

        items_payload = []
        for it in items:
            cat_name = it.category.name if it.category else "General"
            cgst = float(it.category.cgst_rate or 2.5) if it.category else 2.5
            sgst = float(it.category.sgst_rate or 2.5) if it.category else 2.5

            # Relational portions
            raw_portions = getattr(it, "portions", None) or []
            portions_payload = [
                {
                    "id": str(p.id),
                    "name": p.name,
                    "price": p.price,
                    "is_default": bool(p.is_default),
                    "display_order": p.display_order,
                }
                for p in sorted(raw_portions, key=lambda x: x.display_order)
                if p.active
            ]

            # Backward compatibility prices
            price_full = None
            price_half = None
            for p in portions_payload:
                if p["name"] in ("full", "regular"):
                    price_full = p["price"]
                elif p["name"] in ("half", "single"):
                    price_half = p["price"]

            if price_full is None:
                price_full = resolve_unit_price(it, "full")
            if price_half is None:
                price_half = resolve_unit_price(it, "half")

            has_half = price_half is not None and price_full is not None and price_half != price_full and price_half > 0

            # Modifier groups attached to item
            modifier_groups_payload = ModifierEngine.get_modifier_groups_for_item(
                session, it.id, it.tenant_id
            )

            tags = it.dietary_tags if isinstance(it.dietary_tags, list) else []
            is_veg = any(str(t).lower() in ("veg", "vegetarian") for t in tags)

            items_payload.append({
                "id": str(it.id),
                "category_id": str(it.category_id),
                "category_name": cat_name,
                "name": it.name,
                "price": it.price,
                "price_full": price_full,
                "price_half": price_half if has_half else None,
                "has_half": has_half,
                "available": bool(it.available),
                "spice_level": int(it.spice_level or 0),
                "is_veg": is_veg,
                "cgst_rate": cgst,
                "sgst_rate": sgst,
                "image_url": it.image_url or "",
                "portions": portions_payload,
                "modifier_groups": modifier_groups_payload,
                "has_modifiers": bool(modifier_groups_payload),
            })

        return jsonify({
            "success": True,
            "categories": cats_payload,
            "items": items_payload,
        })


@pos_bp.get("/tables")
@require_role("staff")
def get_pos_tables():
    with db.get_db() as session:
        tables = session.execute(
            select(RestaurantTable).order_by(RestaurantTable.label)
        ).scalars().all()

        # Check active orders
        active_orders = session.execute(
            select(Order)
            .filter(
                Order.is_archived.is_(False),
                Order.status.in_(["pending", "confirmed", "preparing", "ready", "served"]),
                Order.table_id.isnot(None),
            )
            .order_by(desc(Order.created_at))
        ).scalars().all()

        table_order_map = {}
        for o in active_orders:
            if o.table_id and str(o.table_id) not in table_order_map:
                table_order_map[str(o.table_id)] = {
                    "order_id": str(o.id),
                    "order_number": o.order_number,
                    "status": o.status,
                    "total": int(o.total or 0),
                    "items_count": len(o.items) if o.items else 0,
                    "guest_name": o.guest_name or "Guest",
                    "payment_status": getattr(o, "payment_status", "unpaid") or "unpaid",
                    "created_at": o.created_at.isoformat() if o.created_at else None,
                }

        payload = []
        occupied_count = 0
        for t in tables:
            active_info = table_order_map.get(str(t.id))
            is_occupied = active_info is not None or (t.active_order_id is not None)
            if is_occupied:
                occupied_count += 1
            payload.append({
                "id": str(t.id),
                "label": t.label,
                "capacity": t.capacity,
                "active": t.active,
                "is_occupied": is_occupied,
                "active_order": active_info,
            })

        return jsonify({
            "success": True,
            "tables": payload,
            "summary": {
                "total": len(payload),
                "occupied": occupied_count,
                "free": len(payload) - occupied_count,
            }
        })


# ---------------------------------------------------------------------------
# HIGH-SPEED COUNTER BILLING (IDEMPOTENT, TRANSACTIONAL, RBAC-ENFORCED)
# ---------------------------------------------------------------------------
@pos_bp.post("/orders")
@require_role("staff")
def create_pos_order():
    data = request.get_json(silent=True) or {}
    items_raw = data.get("items") or []
    if not isinstance(items_raw, list) or not items_raw:
        return jsonify({"success": False, "message": "Order must contain at least one item"}), 400

    idempotency_key = str(data.get("idempotency_key") or "").strip()
    channel = str(data.get("channel") or data.get("order_type") or "dine_in").strip().lower()
    table_id_raw = data.get("table_id")
    table_label = str(data.get("table_label") or "").strip()
    guest_name = str(data.get("customer_name") or data.get("guest_name") or "Counter Guest").strip()
    guest_phone = str(data.get("customer_phone") or data.get("guest_phone") or "").strip()
    current_staff = getattr(g, "current_staff", None)
    
    if current_staff:
        waiter_id = uuid.UUID(current_staff["id"])
        cashier_id = uuid.UUID(current_staff["id"])
        waiter_name = current_staff["name"]
        cashier_name = current_staff["name"]
    else:
        waiter_id = None
        try:
            cashier_id = uuid.UUID(g.current_user["id"]) if getattr(g, "current_user", None) else None
        except BaseException:
            cashier_id = None
        waiter_name = str(data.get("waiter_name") or "").strip()
        cashier_name = str(data.get("cashier_name") or g.current_user.get("email") if getattr(g, "current_user", None) else "Cashier").strip()

    # Financial inputs
    discount_amount = max(0, int(data.get("discount_amount") or 0))
    discount_reason = str(data.get("discount_reason") or "").strip()
    manager_pin = data.get("manager_pin")
    parcel_charge = max(0, int(data.get("parcel_charge") or 0))

    payment_method = str(data.get("payment_method") or "unpaid").strip().lower()
    paid_cash = max(0, int(data.get("paid_cash") or 0))
    paid_online = max(0, int(data.get("paid_online") or 0))
    send_to_kitchen = bool(data.get("send_to_kitchen", True))

    now = datetime.now(timezone.utc)

    with db.get_db() as session:
        # 1. IDEMPOTENCY CHECK: Return existing order if key was already submitted
        if idempotency_key:
            existing_order = session.execute(
                select(Order)
                .options(joinedload(Order.items).joinedload(OrderItem.menu_item), joinedload(Order.table))
                .filter_by(idempotency_key=idempotency_key)
            ).unique().scalar_one_or_none()

            if existing_order:
                serialized = serialize_order(existing_order)
                return jsonify({
                    "success": True,
                    "idempotent_replay": True,
                    "message": f"Order #{existing_order.order_number} already processed (idempotent replay)",
                    "order": serialized,
                }), 200

        active_shift = _get_active_shift(session)
        shift_id = active_shift.id if active_shift else None

        # 2. TABLE ASSIGNMENT & CONCURRENCY GUARD
        table = None
        table_id = None
        if table_id_raw:
            try:
                table_id = uuid.UUID(str(table_id_raw))
                table = session.execute(
                    select(RestaurantTable).filter_by(id=table_id).with_for_update()
                ).scalar_one_or_none()

                if not table:
                    return jsonify({"success": False, "message": "Selected table not found"}), 404

                # Check if table is occupied
                if table.active_order_id:
                    active_table_order = session.execute(
                        select(Order).filter_by(id=table.active_order_id)
                    ).scalar_one_or_none()
                    if active_table_order and active_table_order.status in ("pending", "confirmed", "preparing", "ready", "served") and not active_table_order.is_archived:
                        return jsonify({
                            "success": False,
                            "message": f"Table '{table.label}' is already occupied by Order #{active_table_order.order_number}."
                        }), 409
            except Exception as e:
                current_app.logger.warning("Table resolution error: %s", e)

        # 3. MENU ITEMS & PRICING RESOLUTION
        raw_ids = [it.get("menu_item_id") or it.get("id") for it in items_raw if it.get("menu_item_id") or it.get("id")]
        valid_uuids = []
        for r_id in raw_ids:
            try:
                valid_uuids.append(uuid.UUID(str(r_id)))
            except Exception:
                pass

        menu_items = session.execute(
            select(MenuItem)
            .options(joinedload(MenuItem.category))
            .filter(MenuItem.id.in_(valid_uuids))
        ).scalars().all()
        item_lookup = {it.id: it for it in menu_items}

        pricing_items = []
        order_items_to_add = []

        for req_it in items_raw:
            it_id_raw = req_it.get("menu_item_id") or req_it.get("id")
            try:
                it_id = uuid.UUID(str(it_id_raw))
            except Exception:
                continue

            menu_item = item_lookup.get(it_id)
            if not menu_item:
                continue

            qty = max(1, int(req_it.get("qty") or req_it.get("quantity") or 1))
            portion = str(req_it.get("portion") or "full").lower()
            special_note = str(req_it.get("special_note") or req_it.get("note") or "").strip()

            # 1. Authoritative base price resolution via PricingEngine
            portion_id_raw = req_it.get("portion_id")
            p_uuid = None
            if portion_id_raw:
                try:
                    p_uuid = uuid.UUID(str(portion_id_raw))
                except Exception:
                    pass

            base_price, resolved_p_id, resolved_p_name, _ = PricingEngine.resolve_price(
                session,
                menu_item=menu_item,
                portion_name=portion,
                portion_id=p_uuid,
                channel=channel,
                outlet_id=table.outlet_id if table else None,
                tenant_id=menu_item.tenant_id,
            )

            # 2. Authoritative modifier validation via ModifierEngine
            selected_modifiers = req_it.get("modifiers") or []
            is_valid, err_msg, modifier_upcharge, validated_mods = ModifierEngine.validate_modifier_selections(
                session,
                menu_item_id=menu_item.id,
                selections=selected_modifiers,
                tenant_id=menu_item.tenant_id,
            )
            if not is_valid:
                return jsonify({"success": False, "message": err_msg}), 400

            unit_price = base_price + modifier_upcharge

            cgst_rate = float(menu_item.category.cgst_rate or 2.5) if menu_item.category else 2.5
            sgst_rate = float(menu_item.category.sgst_rate or 2.5) if menu_item.category else 2.5

            pricing_items.append({
                "menu_item_id": menu_item.id,
                "qty": qty,
                "unit_price": unit_price,
                "cgst_rate": cgst_rate,
                "sgst_rate": sgst_rate,
            })

            # 3. Assemble structured special note for kitchen / receipt
            mod_names = ", ".join(m["name"] for m in validated_mods)
            note_parts = []
            if resolved_p_name and resolved_p_name != "full":
                note_parts.append(f"[{resolved_p_name.upper()}]")
            if mod_names:
                note_parts.append(f"({mod_names})")
            if special_note:
                note_parts.append(special_note)
            full_note = " ".join(note_parts).strip()

            order_item = OrderItem(
                menu_item_id=menu_item.id,
                qty=qty,
                unit_price=unit_price,
                base_unit_price=base_price,
                portion_id=resolved_p_id,
                portion_name=resolved_p_name,
                special_note=full_note,
                status="pending",
            )

            for mod in validated_mods:
                order_item.modifiers.append(OrderItemModifier(
                    modifier_option_id=mod["option_id"],
                    modifier_name=mod["name"],
                    unit_price=mod["unit_price"],
                    qty=mod["qty"],
                ))

            order_items_to_add.append(order_item)

        if not order_items_to_add:
            return jsonify({"success": False, "message": "No valid menu items found"}), 400

        # 4. DISCOUNT GOVERNANCE & RBAC VALIDATION
        estimated_subtotal = sum(p["qty"] * p["unit_price"] for p in pricing_items)
        user_role = str(g.current_user.get("role", "staff")).lower()

        if discount_amount > 0:
            allowed, err_msg, auth_by = validate_discount_governance(
                session, estimated_subtotal, discount_amount, user_role, manager_pin
            )
            if not allowed:
                return jsonify({"success": False, "message": err_msg}), 403

        # 5. COMMERCIAL FINANCIAL CALCULATOR (Decimal Half-Up, GST on Taxable Value)
        fin = calculate_pos_financials(pricing_items, discount_amount, parcel_charge)
        total_payable = fin["total"]

        # 6. UNDER-TENDER & OVER-TENDER VALIDATION
        captured_cash = 0
        captured_online = 0
        change_returned = 0
        is_paid = payment_method in ("cash", "upi", "card", "split", "razorpay")

        if is_paid:
            try:
                captured_cash, captured_online, change_returned = validate_tender_and_change(
                    total_payable, paid_cash, paid_online, payment_method
                )
            except UnderTenderError as ute:
                return jsonify({"success": False, "message": str(ute)}), 400

        # 7. ASSEMBLE ATOMIC ORDER RECORD
        order_number = _next_order_number(session)
        order_id = uuid.uuid4()
        final_idempotency_key = idempotency_key if idempotency_key else f"pos-{order_id}"
        public_token_hash = str(uuid.uuid4())
        initial_status = "preparing" if send_to_kitchen else "confirmed"

        order = Order(
            id=order_id,
            order_number=order_number,
            table_id=table_id,
            status=initial_status,
            prep_stage="prepping" if send_to_kitchen else "placed",
            idempotency_key=final_idempotency_key,
            subtotal=fin["gross_subtotal"],
            tax=fin["tax"],
            total=total_payable,
            guest_name=guest_name,
            guest_phone=guest_phone,
            public_token_hash=public_token_hash,
            order_type=channel if channel in ("dine_in", "pickup", "delivery") else "dine_in",
            channel=channel,
            source="manual",
            payment_method=payment_method if is_paid else "unpaid",
            payment_status="paid" if is_paid else "unpaid",
            discount_amount=fin["discount_amount"],
            discount_reason=discount_reason,
            parcel_charge=fin["parcel_charge"],
            round_off=int(fin["round_off"]),
            paid_cash=captured_cash,
            paid_online=captured_online,
            change_returned=change_returned,
            waiter_id=waiter_id,
            waiter_name=waiter_name,
            cashier_id=cashier_id,
            cashier_name=cashier_name,
            shift_id=shift_id,
            tenant_id=table.tenant_id if table else None,
            version=1,
            inventory_deducted=False,
            confirmed_at=now,
            preparing_at=now if send_to_kitchen else None,
            status_history=[{
                "status": initial_status,
                "ts": now.isoformat(),
                "actor": cashier_name,
                "channel": channel,
            }],
        )

        for oi in order_items_to_add:
            oi.order_id = order.id
            session.add(oi)

        session.add(order)

        # Link table claim
        if table:
            table.active_order_id = order.id
            table.status = "OCCUPIED"
            if not table.occupied_at:
                table.occupied_at = now

        # 8. PAYMENT & CASH LEDGER RECORDS
        if is_paid:
            user_guid = None
            try:
                user_guid = uuid.UUID(g.current_user["id"])
            except Exception:
                pass

            if captured_cash > 0:
                payment_cash = OrderPayment(
                    order_id=order.id,
                    shift_id=shift_id,
                    method="cash",
                    provider=None,
                    amount=captured_cash,
                    tendered_amount=paid_cash,
                    change_returned=change_returned,
                    status="captured",
                )
                session.add(payment_cash)

                if shift_id:
                    cash_sale_mv = CashMovement(
                        shift_id=shift_id,
                        order_id=order.id,
                        amount=captured_cash,
                        type="SALE",
                        reason=f"Order #{order.order_number} Cash Sale",
                        created_by=user_guid,
                        created_by_name=cashier_name,
                    )
                    session.add(cash_sale_mv)

            if captured_online > 0:
                payment_online = OrderPayment(
                    order_id=order.id,
                    shift_id=shift_id,
                    method=payment_method if payment_method != "split" else "online",
                    provider=None,
                    amount=captured_online,
                    tendered_amount=captured_online,
                    change_returned=0,
                    status="captured",
                )
                session.add(payment_online)

        # 9. TRANSACTIONAL INVENTORY DEDUCTION & KOT GENERATION
        if send_to_kitchen:
            session.flush()
            deduct_stock_for_order(session, order.id, actor_id=None)
            try:
                from services.kot_generator import generate_kots_for_order
                kots = generate_kots_for_order(session, order)
                for k in kots:
                    session.add(k)
            except Exception as kot_err:
                current_app.logger.warning("POS KOT generation note: %s", kot_err)

        # 10. ATOMIC COMMIT (handles concurrent duplicate idempotency keys safely)
        try:
            session.commit()
        except IntegrityError as ie:
            session.rollback()
            # If a duplicate idempotency key was committed concurrently, return it cleanly
            if idempotency_key:
                existing = session.execute(
                    select(Order)
                    .options(joinedload(Order.items).joinedload(OrderItem.menu_item), joinedload(Order.table))
                    .filter_by(idempotency_key=idempotency_key)
                ).unique().scalar_one_or_none()
                if existing:
                    return jsonify({
                        "success": True,
                        "idempotent_replay": True,
                        "message": f"Order #{existing.order_number} already processed (idempotent replay)",
                        "order": serialize_order(existing),
                    }), 200
            current_app.logger.error("POS order commit integrity error: %s", ie)
            return jsonify({"success": False, "message": "Database conflict processing order. Please retry."}), 409

        session.refresh(order)
        serialized = serialize_order(order)

        # 11. REAL-TIME BROADCASTS & AUDIT LOG
        broker.publish("kitchen", "order.created", serialized)
        broker.publish(f"order:{order_topic_id(order.id)}", "order.created", serialized)
        broadcast("order_created", {"order": serialized})
        broadcast("orders_update", {
            "action": "new_order",
            "order_ids": [str(order.id)],
            "status": initial_status,
            "order": serialized,
        })
        _invalidate_admin_order_caches()

        audit(session, "pos.create_order", "order", order.id, {
            "total": total_payable,
            "channel": channel,
            "method": payment_method,
            "discount": fin["discount_amount"]
        })

        return jsonify({
            "success": True,
            "message": f"Order #{order.order_number} created successfully",
            "order": serialized,
        }), 201


# ---------------------------------------------------------------------------
# ORDER SETTLEMENT (OPTIMISTIC CONCURRENCY, MULTI-TENDER, UNDER-TENDER SAFE)
# ---------------------------------------------------------------------------
@pos_bp.post("/orders/<uuid:order_id>/settle")
@require_role("staff")
def settle_pos_order(order_id: uuid.UUID):
    data = request.get_json(silent=True) or {}
    payment_method = str(data.get("payment_method") or "cash").strip().lower()
    paid_cash = max(0, int(data.get("paid_cash") or 0))
    paid_online = max(0, int(data.get("paid_online") or 0))
    discount_amount = int(data.get("discount_amount") or 0)
    discount_reason = str(data.get("discount_reason") or "").strip()
    manager_pin = data.get("manager_pin")
    expected_version = data.get("version") or data.get("expected_version")

    now = datetime.now(timezone.utc)

    with db.get_db() as session:
        order = session.execute(
            select(Order)
            .options(joinedload(Order.items).joinedload(OrderItem.menu_item), joinedload(Order.table))
            .filter(Order.id == order_id)
            .with_for_update()
        ).unique().scalar_one_or_none()

        if not order:
            return jsonify({"success": False, "message": "Order not found"}), 404

        # 1. OPTIMISTIC CONCURRENCY CHECK
        if expected_version is not None and int(expected_version) != int(order.version or 1):
            return jsonify({
                "success": False,
                "message": "Bill was modified on another terminal. Refresh before continuing.",
                "current_version": order.version,
            }), 409

        if order.payment_status == "paid":
            return jsonify({
                "success": False,
                "message": f"Order #{order.order_number} has already been settled and paid.",
                "order": serialize_order(order),
            }), 400

        active_shift = _get_active_shift(session)
        if not order.shift_id and active_shift:
            order.shift_id = active_shift.id
        shift_id = order.shift_id

        # 2. DISCOUNT GOVERNANCE ON SETTLEMENT
        user_role = str(g.current_user.get("role", "staff")).lower()
        if discount_amount > 0 and discount_amount != order.discount_amount:
            allowed, err_msg, auth_by = validate_discount_governance(
                session, order.subtotal, discount_amount, user_role, manager_pin
            )
            if not allowed:
                return jsonify({"success": False, "message": err_msg}), 403

            order.discount_amount = discount_amount
            order.discount_reason = discount_reason

            # Recalculate with pos_calculator
            items_for_calc = [
                {"qty": it.qty, "unit_price": it.unit_price, "cgst_rate": 2.5, "sgst_rate": 2.5}
                for it in order.items
            ]
            fin = calculate_pos_financials(items_for_calc, discount_amount, order.parcel_charge or 0)
            order.subtotal = fin["gross_subtotal"]
            order.tax = fin["tax"]
            order.total = fin["total"]
            order.round_off = int(fin["round_off"])

        # 3. PAYMENT SETTLEMENT (Supports pre-captured payments, multi-tender array, or legacy single/dual tender)
        payments_list = data.get("payments")
        existing_payments = session.execute(
            select(OrderPayment).filter_by(order_id=order.id, status="captured")
        ).scalars().all()
        existing_paid = sum(p.amount for p in existing_payments)

        current_staff = getattr(g, "current_staff", None)
        user_guid = None
        if current_staff:
            user_guid = uuid.UUID(current_staff["id"])
            cashier_name = current_staff["name"]
        else:
            try:
                user_guid = uuid.UUID(g.current_user["id"]) if getattr(g, "current_user", None) else None
            except BaseException:
                pass
            cashier_name = g.current_user.get("email") if getattr(g, "current_user", None) else "Cashier"
        
        # We need to set cashier_id on order if not set, or update it
        if not order.cashier_id:
            order.cashier_id = user_guid
            order.cashier_name = cashier_name

        if existing_paid == order.total and order.total > 0:
            # Already fully paid via /payments endpoint
            order.payment_status = "paid"
            order.version = int(order.version or 1) + 1
            captured_cash = sum(p.amount for p in existing_payments if p.method == "cash")
            captured_online = sum(p.amount for p in existing_payments if p.method != "cash")
            change_returned = sum(p.change_returned or 0 for p in existing_payments)
            order.paid_cash = captured_cash
            order.paid_online = captured_online
            order.change_returned = change_returned
        elif payments_list and isinstance(payments_list, list):
            # Direct multi-tender payload
            total_tender_sum = 0
            for p_item in payments_list:
                amt = int(p_item.get("amount", 0))
                if amt <= 0:
                    return jsonify({"success": False, "message": f"Payment tender amount must be positive, got ₹{amt}"}), 400
                total_tender_sum += amt

            if total_tender_sum < order.total:
                return jsonify({
                    "success": False,
                    "message": f"Under-tendered: Paid ₹{total_tender_sum} is less than bill amount ₹{order.total}."
                }), 400
            if total_tender_sum > order.total:
                return jsonify({
                    "success": False,
                    "message": f"Over-allocation: Payment sum ₹{total_tender_sum} exceeds bill total ₹{order.total}."
                }), 400

            tot_cash = 0
            tot_online = 0
            tot_change = 0

            for p_item in payments_list:
                m = str(p_item.get("method", "cash")).lower().strip()
                amt = int(p_item["amount"])
                tend_raw = p_item.get("tendered_amount")
                tend = int(tend_raw) if tend_raw is not None else amt
                chg = 0
                if m == "cash":
                    if tend < amt:
                        return jsonify({
                            "success": False,
                            "message": f"Under-tendered: Tendered ₹{tend} is less than required ₹{amt}."
                        }), 400
                    chg = tend - amt
                    tot_cash += amt
                    tot_change += chg

                    if shift_id:
                        cash_mv = CashMovement(
                            tenant_id=order.tenant_id,
                            outlet_id=order.outlet_id,
                            shift_id=shift_id,
                            order_id=order.id,
                            amount=amt,
                            type="SALE",
                            reason=f"Order #{order.order_number} Multi-Tender Cash",
                            created_by=user_guid,
                            created_by_name=cashier_name,
                            created_at=now,
                        )
                        session.add(cash_mv)
                else:
                    tend = amt
                    chg = 0
                    tot_online += amt

                op = OrderPayment(
                    tenant_id=order.tenant_id,
                    outlet_id=order.outlet_id,
                    order_id=order.id,
                    shift_id=shift_id,
                    method=m,
                    provider=p_item.get("provider"),
                    amount=amt,
                    tendered_amount=tend,
                    change_returned=chg,
                    status="captured",
                    reference_number=p_item.get("reference_number"),
                    idempotency_key=p_item.get("idempotency_key"),
                    created_at=now,
                )
                session.add(op)

            order.payment_method = "multi_tender"
            order.payment_status = "paid"
            order.paid_cash = tot_cash
            order.paid_online = tot_online
            order.change_returned = tot_change
            order.version = int(order.version or 1) + 1
        else:
            # Legacy single/dual tender validation
            try:
                captured_cash, captured_online, change_returned = validate_tender_and_change(
                    order.total, paid_cash, paid_online, payment_method
                )
            except UnderTenderError as ute:
                return jsonify({"success": False, "message": str(ute)}), 400

            order.payment_method = payment_method
            order.payment_status = "paid"
            order.paid_cash = captured_cash
            order.paid_online = captured_online
            order.change_returned = change_returned
            order.version = int(order.version or 1) + 1

            if captured_cash > 0:
                payment_cash = OrderPayment(
                    tenant_id=order.tenant_id,
                    outlet_id=order.outlet_id,
                    order_id=order.id,
                    shift_id=shift_id,
                    method="cash",
                    amount=captured_cash,
                    tendered_amount=paid_cash,
                    change_returned=change_returned,
                    status="captured",
                )
                session.add(payment_cash)

                if shift_id:
                    cash_mv = CashMovement(
                        tenant_id=order.tenant_id,
                        outlet_id=order.outlet_id,
                        shift_id=shift_id,
                        order_id=order.id,
                        amount=captured_cash,
                        type="SALE",
                        reason=f"Order #{order.order_number} Settle Cash",
                        created_by=user_guid,
                        created_by_name=cashier_name,
                    )
                    session.add(cash_mv)

            if captured_online > 0:
                payment_online = OrderPayment(
                    tenant_id=order.tenant_id,
                    outlet_id=order.outlet_id,
                    order_id=order.id,
                    shift_id=shift_id,
                    method=payment_method if payment_method != "split" else "online",
                    amount=captured_online,
                    tendered_amount=captured_online,
                    change_returned=0,
                    status="captured",
                )
                session.add(payment_online)

        if order.status in ("pending", "confirmed"):
            order.status = "served"
            order.served_at = now

        # Free table upon settlement
        if order.table_id:
            table = session.execute(
                select(RestaurantTable).filter_by(id=order.table_id).with_for_update()
            ).scalar_one_or_none()
            if table and table.active_order_id == order.id:
                table.active_order_id = None

        history = list(order.status_history or [])
        history.append({
            "status": "settled",
            "ts": now.isoformat(),
            "payment_method": payment_method,
            "total": order.total,
            "version": order.version,
        })
        order.status_history = history

        session.commit()
        session.refresh(order)

        serialized = serialize_order(order)
        broadcast("order_updated", {"order": serialized})
        broadcast("orders_update", {
            "action": "status_changed",
            "order_ids": [str(order.id)],
            "status": order.status,
            "order": serialized,
        })
        _invalidate_admin_order_caches()

        audit(session, "pos.settle_order", "order", order.id, {
            "payment_method": payment_method,
            "total": order.total,
            "version": order.version
        })

        return jsonify({
            "success": True,
            "message": f"Order #{order.order_number} settled successfully",
            "order": serialized,
        })


# ---------------------------------------------------------------------------
# RECENT ORDERS & REPRINT AUDIT
# ---------------------------------------------------------------------------
@pos_bp.get("/recent")
@require_role("staff")
def get_recent_pos_orders():
    limit = min(50, max(5, int(request.args.get("limit", 20))))
    with db.get_db() as session:
        orders = session.execute(
            select(Order)
            .options(joinedload(Order.items).joinedload(OrderItem.menu_item), joinedload(Order.table))
            .filter(Order.is_archived.is_(False))
            .order_by(desc(Order.created_at))
            .limit(limit)
        ).unique().scalars().all()

        return jsonify({
            "success": True,
            "orders": [serialize_order(o) for o in orders],
        })


@pos_bp.post("/orders/<uuid:order_id>/reprint")
@require_role("staff")
def reprint_pos_order(order_id: uuid.UUID):
    """Audits reprint of thermal bill or KOT."""
    data = request.get_json(silent=True) or {}
    print_type = str(data.get("print_type") or "receipt").lower()

    with db.get_db() as session:
        order = session.execute(
            select(Order).filter_by(id=order_id)
        ).scalar_one_or_none()

        if not order:
            return jsonify({"success": False, "message": "Order not found"}), 404

        action_name = "pos.kot_reprint" if print_type == "kot" else "pos.bill_reprint"
        audit(session, action_name, "order", order.id, {
            "print_type": print_type,
            "reprinted_by": g.current_user.get("email") or "Staff",
        })
        session.commit()

        return jsonify({
            "success": True,
            "message": f"{print_type.upper()} reprint recorded",
        })


# ---------------------------------------------------------------------------
# 6-MODE BILL SPLITTER ENDPOINTS
# ---------------------------------------------------------------------------

@pos_bp.post("/orders/<uuid:order_id>/splits")
@require_role("staff")
def create_order_splits(order_id: uuid.UUID):
    """
    Creates or replaces an authoritative 6-mode split for an order.
    Enforces optimistic concurrency and core financial conservation invariants.
    """
    data = request.get_json(silent=True) or {}
    split_mode = str(data.get("split_mode", "")).lower().strip()
    expected_version = data.get("expected_version")
    idempotency_key = data.get("idempotency_key")

    with db.get_db() as session:
        order = session.execute(
            select(Order)
            .options(joinedload(Order.items).joinedload(OrderItem.menu_item), joinedload(Order.splits))
            .filter_by(id=order_id)
            .with_for_update()
        ).unique().scalar_one_or_none()

        if not order:
            return jsonify({"success": False, "message": "Order not found"}), 404

        if order.is_archived:
            return jsonify({"success": False, "message": "Cannot split an archived order"}), 400

        # Optimistic concurrency check
        if expected_version is not None and int(expected_version) != int(order.version or 1):
            return jsonify({
                "success": False,
                "message": "Order was modified on another terminal. Refresh before continuing.",
                "current_version": order.version,
            }), 409

        # Reject if order already settled
        if order.payment_status == "paid":
            return jsonify({"success": False, "message": "Cannot split an already settled and paid order"}), 400

        # Check if any existing split has captured payments
        existing_splits = session.execute(
            select(OrderSplit).filter_by(order_id=order.id)
        ).scalars().all()
        for s in existing_splits:
            if s.paid_amount > 0 or s.status == "paid":
                return jsonify({
                    "success": False,
                    "message": f"Split '{s.label}' already has captured payments (₹{s.paid_amount}). Cannot re-split without refund/cancellation."
                }), 400

        # Calculate splits based on mode
        try:
            if split_mode == "equal":
                num_splits = int(data.get("num_splits", 2))
                splits_data = SplitEngine.split_equal(order, num_splits)
            elif split_mode == "item":
                splits_data = SplitEngine.split_by_items(order, data.get("allocations", []))
            elif split_mode == "quantity":
                splits_data = SplitEngine.split_by_quantities(order, data.get("allocations", []))
            elif split_mode == "percentage":
                splits_data = SplitEngine.split_by_percentages(order, data.get("allocations", []))
            elif split_mode == "custom":
                splits_data = SplitEngine.split_by_custom_amounts(order, data.get("allocations", []))
            elif split_mode == "seat":
                splits_data = SplitEngine.split_by_seats(order, data.get("allocations", []))
            else:
                return jsonify({
                    "success": False,
                    "message": f"Invalid split mode '{split_mode}'. Must be one of: equal, item, quantity, percentage, custom, seat"
                }), 400
        except (ValueError, SplitInvariantViolationError) as val_err:
            return jsonify({"success": False, "message": str(val_err)}), 400

        # Transactionally remove existing open splits
        session.query(OrderSplit).filter_by(order_id=order.id).delete(synchronize_session="fetch")
        session.flush()

        # Insert new splits and split items
        created_splits = []
        now = datetime.now(timezone.utc)

        for s_info in splits_data:
            sp = OrderSplit(
                tenant_id=order.tenant_id,
                outlet_id=order.outlet_id,
                order_id=order.id,
                split_number=s_info["split_number"],
                split_mode=split_mode,
                label=s_info["label"],
                allocated_amount=s_info["allocated_amount"],
                paid_amount=0,
                remaining_amount=s_info["allocated_amount"],
                status="open",
                seat_number=s_info.get("seat_number"),
                version=1,
                created_at=now,
                updated_at=now,
            )
            session.add(sp)
            session.flush()

            for it_meta in s_info.get("items", []):
                sp_item = OrderSplitItem(
                    tenant_id=order.tenant_id,
                    outlet_id=order.outlet_id,
                    order_split_id=sp.id,
                    order_item_id=uuid.UUID(str(it_meta["order_item_id"])),
                    allocated_qty=int(it_meta["allocated_qty"]),
                    allocated_amount=int(it_meta["allocated_amount"]),
                    created_at=now,
                )
                session.add(sp_item)

            created_splits.append(sp)

        order.version = int(order.version or 1) + 1
        session.commit()

        audit(session, "pos.split_created", "order", order.id, {
            "split_mode": split_mode,
            "splits_count": len(created_splits),
            "order_total": order.total,
            "version": order.version,
        })

        return jsonify({
            "success": True,
            "message": f"Created {len(created_splits)} {split_mode} splits for Order #{order.order_number}",
            "splits": [s.to_dict() for s in created_splits],
            "order_version": order.version,
        })


@pos_bp.get("/orders/<uuid:order_id>/splits")
@require_role("staff")
def get_order_splits(order_id: uuid.UUID):
    """Fetches all active splits for an order with allocation and payment status."""
    with db.get_db() as session:
        order = session.get(Order, order_id)
        if not order:
            return jsonify({"success": False, "message": "Order not found"}), 404

        splits = session.execute(
            select(OrderSplit)
            .options(joinedload(OrderSplit.items).joinedload(OrderSplitItem.order_item).joinedload(OrderItem.menu_item), joinedload(OrderSplit.payments))
            .filter_by(order_id=order.id)
            .order_by(OrderSplit.split_number)
        ).unique().scalars().all()

        total_allocated = sum(s.allocated_amount for s in splits)
        total_paid = sum(s.paid_amount for s in splits)
        total_remaining = sum(s.remaining_amount for s in splits)

        return jsonify({
            "success": True,
            "order_id": str(order.id),
            "order_total": order.total,
            "total_allocated": total_allocated,
            "total_paid": total_paid,
            "total_remaining": total_remaining,
            "splits": [s.to_dict() for s in splits],
        })


@pos_bp.delete("/orders/<uuid:order_id>/splits")
@require_role("staff")
def cancel_order_splits(order_id: uuid.UUID):
    """Cancels and deletes open splits on an order if no payments have been captured."""
    with db.get_db() as session:
        order = session.execute(
            select(Order).filter_by(id=order_id).with_for_update()
        ).scalar_one_or_none()

        if not order:
            return jsonify({"success": False, "message": "Order not found"}), 404

        splits = session.execute(
            select(OrderSplit).filter_by(order_id=order.id)
        ).scalars().all()

        for s in splits:
            if s.paid_amount > 0 or s.status == "paid":
                return jsonify({
                    "success": False,
                    "message": f"Cannot cancel splits: Split '{s.label}' has captured payments (₹{s.paid_amount})."
                }), 400

        session.query(OrderSplit).filter_by(order_id=order.id).delete(synchronize_session="fetch")
        order.version = int(order.version or 1) + 1
        session.commit()

        audit(session, "pos.splits_cancelled", "order", order.id, {"version": order.version})

        return jsonify({
            "success": True,
            "message": f"Cancelled all splits for Order #{order.order_number}",
            "order_version": order.version,
        })


# ---------------------------------------------------------------------------
# MULTI-TENDER PAYMENTS & ALLOCATION
# ---------------------------------------------------------------------------

@pos_bp.post("/orders/<uuid:order_id>/payments")
@require_role("staff")
def capture_order_payment(order_id: uuid.UUID):
    """
    Captures a payment tender against an order or specific split.
    Enforces under-tender rejection, exact cash change calculation, and payment idempotency.
    """
    data = request.get_json(silent=True) or {}
    split_id_str = data.get("split_id")
    method = str(data.get("method", "cash")).lower().strip()
    provider = data.get("provider")
    reference_number = data.get("reference_number")
    idempotency_key = data.get("idempotency_key")
    expected_version = data.get("expected_version")

    try:
        amount = int(data.get("amount", 0))
    except (TypeError, ValueError):
        return jsonify({"success": False, "message": "Amount must be a valid integer"}), 400

    if amount <= 0:
        return jsonify({"success": False, "message": f"Payment amount must be positive, got ₹{amount}"}), 400

    tendered_amount_raw = data.get("tendered_amount")
    tendered_amount = int(tendered_amount_raw) if tendered_amount_raw is not None else amount

    with db.get_db() as session:
        # 1. Idempotency Check: if idempotency_key already processed, return existing payment
        if idempotency_key:
            existing_payment = session.execute(
                select(OrderPayment).filter_by(idempotency_key=str(idempotency_key))
            ).scalar_one_or_none()
            if existing_payment:
                return jsonify({
                    "success": True,
                    "idempotent": True,
                    "message": "Payment already captured (idempotent replay)",
                    "payment": existing_payment.to_dict(),
                })

        order = session.execute(
            select(Order).filter_by(id=order_id).with_for_update()
        ).scalar_one_or_none()

        if not order:
            return jsonify({"success": False, "message": "Order not found"}), 404

        if order.is_archived:
            return jsonify({"success": False, "message": "Cannot pay an archived order"}), 400

        # Optimistic concurrency check
        if expected_version is not None and int(expected_version) != int(order.version or 1):
            return jsonify({
                "success": False,
                "message": "Order was modified on another terminal. Refresh before continuing.",
                "current_version": order.version,
            }), 409

        active_shift = _get_active_shift(session)
        shift_id = uuid.UUID(str(data.get("shift_id"))) if data.get("shift_id") else (order.shift_id or (active_shift.id if active_shift else None))
        now = datetime.now(timezone.utc)

        user_guid = None
        try:
            user_guid = uuid.UUID(g.current_user["id"])
        except Exception:
            pass
        cashier_name = g.current_user.get("email") or "Cashier"

        change_returned = 0
        captured_amount = amount

        # 2. Split Payment Flow
        if split_id_str:
            split_uuid = uuid.UUID(str(split_id_str))
            split = session.execute(
                select(OrderSplit).filter_by(id=split_uuid, order_id=order.id).with_for_update()
            ).scalar_one_or_none()

            if not split:
                return jsonify({"success": False, "message": "Split not found or does not belong to this order"}), 404

            if split.status == "paid" or split.remaining_amount <= 0:
                return jsonify({"success": False, "message": f"Split '{split.label}' has already been fully paid"}), 400

            if amount > split.remaining_amount:
                return jsonify({
                    "success": False,
                    "message": f"Payment amount ₹{amount} exceeds remaining split balance ₹{split.remaining_amount}"
                }), 400

            if method == "cash":
                if tendered_amount < amount:
                    return jsonify({
                        "success": False,
                        "message": f"Under-tendered: Tendered ₹{tendered_amount} is less than required ₹{amount}."
                    }), 400
                change_returned = tendered_amount - amount
            else:
                if tendered_amount != amount:
                    tendered_amount = amount
                change_returned = 0

            split.paid_amount = int(split.paid_amount or 0) + captured_amount
            split.remaining_amount = int(split.allocated_amount) - split.paid_amount
            if split.remaining_amount == 0:
                split.status = "paid"
            else:
                split.status = "partially_paid"
            split.version = int(split.version or 1) + 1

            # Check if all splits for order are paid
            all_splits = session.execute(select(OrderSplit).filter_by(order_id=order.id)).scalars().all()
            all_paid = all(s.status == "paid" for s in all_splits)
            if all_paid:
                order.payment_status = "paid"
                if order.status in ("pending", "confirmed"):
                    order.status = "served"
                    order.served_at = now
                if order.table_id:
                    table = session.execute(select(RestaurantTable).filter_by(id=order.table_id).with_for_update()).scalar_one_or_none()
                    if table and table.active_order_id == order.id:
                        table.active_order_id = None

        # 3. Whole-Order Multi-Tender Flow
        else:
            existing_payments = session.execute(
                select(OrderPayment).filter_by(order_id=order.id, status="captured")
            ).scalars().all()
            already_paid = sum(p.amount for p in existing_payments)
            remaining_balance = int(order.total) - already_paid

            if remaining_balance <= 0:
                return jsonify({"success": False, "message": "Order is already fully paid"}), 400

            if amount > remaining_balance:
                return jsonify({
                    "success": False,
                    "message": f"Payment amount ₹{amount} exceeds remaining bill balance ₹{remaining_balance}"
                }), 400

            if method == "cash":
                if tendered_amount < amount:
                    return jsonify({
                        "success": False,
                        "message": f"Under-tendered: Tendered ₹{tendered_amount} is less than required ₹{amount}."
                    }), 400
                change_returned = tendered_amount - amount
            else:
                if tendered_amount != amount:
                    tendered_amount = amount
                change_returned = 0

            # If this payment clears the remaining balance
            if already_paid + captured_amount == order.total:
                order.payment_status = "paid"
                if order.status in ("pending", "confirmed"):
                    order.status = "served"
                    order.served_at = now
                if order.table_id:
                    table = session.execute(select(RestaurantTable).filter_by(id=order.table_id).with_for_update()).scalar_one_or_none()
                    if table and table.active_order_id == order.id:
                        table.active_order_id = None

        # 4. Cash Movement (SALE)
        if method == "cash" and shift_id:
            cash_mv = CashMovement(
                tenant_id=order.tenant_id,
                outlet_id=order.outlet_id,
                shift_id=shift_id,
                order_id=order.id,
                amount=captured_amount,
                type="SALE",
                reason=f"Order #{order.order_number} Payment ({method})",
                created_by=user_guid,
                created_by_name=cashier_name,
                created_at=now,
            )
            session.add(cash_mv)

        # 5. Create OrderPayment Record
        payment = OrderPayment(
            tenant_id=order.tenant_id,
            outlet_id=order.outlet_id,
            order_id=order.id,
            split_id=uuid.UUID(str(split_id_str)) if split_id_str else None,
            shift_id=shift_id,
            method=method,
            provider=provider,
            amount=captured_amount,
            tendered_amount=tendered_amount,
            change_returned=change_returned,
            refunded_amount=0,
            status="captured",
            reference_number=reference_number,
            idempotency_key=str(idempotency_key) if idempotency_key else None,
            created_at=now,
        )
        session.add(payment)

        order.version = int(order.version or 1) + 1
        session.commit()

        audit(session, "pos.payment_captured", "order_payment", payment.id, {
            "order_id": str(order.id),
            "split_id": split_id_str,
            "method": method,
            "amount": captured_amount,
            "change_returned": change_returned,
        })

        return jsonify({
            "success": True,
            "message": f"Captured ₹{captured_amount} via {method.upper()}",
            "payment": payment.to_dict(),
            "order_version": order.version,
            "order_payment_status": order.payment_status,
        })


@pos_bp.get("/orders/<uuid:order_id>/payments")
@require_role("staff")
def get_order_payments(order_id: uuid.UUID):
    """Lists all captured payments and refunds for an order."""
    with db.get_db() as session:
        order = session.get(Order, order_id)
        if not order:
            return jsonify({"success": False, "message": "Order not found"}), 404

        payments = session.execute(
            select(OrderPayment).filter_by(order_id=order.id).order_by(OrderPayment.created_at)
        ).scalars().all()

        refunds = session.execute(
            select(OrderRefund).filter_by(order_id=order.id).order_by(OrderRefund.created_at)
        ).scalars().all()

        total_paid = sum(p.amount for p in payments if p.status in ("captured", "partially_refunded", "refunded"))
        total_refunded = sum(r.amount for r in refunds if r.status == "completed")
        remaining_unpaid = max(0, int(order.total) - sum(p.amount for p in payments if p.status == "captured"))

        return jsonify({
            "success": True,
            "order_id": str(order.id),
            "order_total": order.total,
            "total_paid": total_paid,
            "total_refunded": total_refunded,
            "remaining_unpaid": remaining_unpaid,
            "payments": [p.to_dict() for p in payments],
            "refunds": [r.to_dict() for r in refunds],
        })


# ---------------------------------------------------------------------------
# REFUND ENDPOINT
# ---------------------------------------------------------------------------

@pos_bp.post("/payments/<uuid:payment_id>/refund")
@require_role("staff")
def refund_pos_payment(payment_id: uuid.UUID):
    """
    Executes a partial or full refund on a payment.
    Requires manager authorization / PIN if initiated by staff/cashier.
    """
    data = request.get_json(silent=True) or {}
    try:
        amount = int(data.get("amount", 0))
    except (TypeError, ValueError):
        return jsonify({"success": False, "message": "Amount must be a valid integer"}), 400

    reason = str(data.get("reason", "Customer refund")).strip()
    manager_pin = data.get("manager_pin")
    idempotency_key = data.get("idempotency_key")
    shift_id = data.get("shift_id")

    user_guid = None
    try:
        user_guid = uuid.UUID(g.current_user["id"])
    except Exception:
        pass

    actor_name = g.current_user.get("email") or "Staff"
    actor_role = str(g.current_user.get("role", "staff")).lower()

    with db.get_db() as session:
        try:
            refund, payment, order = RefundEngine.process_refund(
                session=session,
                payment_id=payment_id,
                amount=amount,
                reason=reason,
                actor_id=user_guid,
                actor_name=actor_name,
                actor_role=actor_role,
                manager_pin=manager_pin,
                idempotency_key=idempotency_key,
                shift_id=shift_id,
            )
            session.commit()
        except RefundAuthorizationError as auth_err:
            return jsonify({"success": False, "message": str(auth_err)}), 403
        except RefundValidationError as val_err:
            return jsonify({"success": False, "message": str(val_err)}), 400
        except Exception as e:
            session.rollback()
            return jsonify({"success": False, "message": f"Refund failed: {str(e)}"}), 500

        return jsonify({
            "success": True,
            "message": f"Refund of ₹{refund.amount} processed successfully",
            "refund": refund.to_dict(),
            "payment": payment.to_dict(),
            "order_payment_status": order.payment_status,
        })
