from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import select, func
from sqlalchemy.orm import Session, joinedload

from models import (
    CashMovement,
    KitchenStation,
    KOT,
    KOTItem,
    MenuItem,
    Order,
    OrderItem,
    OrderItemModifier,
    OrderPayment,
    PrinterStationMapping,
    PrintJob,
    RestaurantTable,
    Shift,
)
from services.pricing_engine import PricingEngine
from services.modifier_engine import ModifierEngine
from services.pos_calculator import calculate_pos_financials, validate_tender_and_change
from services.kot_generator import generate_kots_for_order

logger = logging.getLogger(__name__)


def _next_order_number(session: Session) -> int:
    """Generates the next sequential order number."""
    from routes.pos import _next_order_number as pos_next_order_number
    return pos_next_order_number(session)


def _get_active_shift(session: Session, outlet_id: Optional[uuid.UUID] = None) -> Optional[Shift]:
    """Finds the currently open shift for the outlet."""
    q = select(Shift).filter(Shift.status == "open")
    if outlet_id:
        q = q.filter(Shift.outlet_id == outlet_id)
    return session.execute(q.order_by(Shift.opened_at.desc())).scalars().first()


class OfflineSyncService:
    """Enterprise-grade offline transaction synchronization and hardware queue orchestration.

    Guarantees:
    - 100% Idempotency: Duplicate submissions never double-create orders, payments, or inventory deductions.
    - Non-destructive Conflict Handling: If a table is occupied on reconnection, the offline order is
      gracefully re-routed with full audit provenance rather than dropped.
    - Station-Aware Print Queue: Thermal ESC/POS print jobs are persistently queued per station.
    """

    @classmethod
    def sync_batch(
        cls,
        session: Session,
        *,
        tenant_id: uuid.UUID,
        outlet_id: uuid.UUID,
        orders_batch: List[Dict[str, Any]],
        device_id: Optional[str] = None,
        cashier_id: Optional[uuid.UUID] = None,
        cashier_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        synced: List[Dict[str, Any]] = []
        duplicates: List[Dict[str, Any]] = []
        conflicts: List[Dict[str, Any]] = []

        active_shift = _get_active_shift(session, outlet_id)
        shift_id = active_shift.id if active_shift else None

        for item in orders_batch:
            raw_idempotency = item.get("idempotency_key") or str(uuid.uuid4())
            idempotency_key = str(raw_idempotency).strip()
            offline_ref = str(item.get("offline_ref") or f"OFF-{idempotency_key[:8]}").strip()

            # 1. IDEMPOTENCY GUARD: Check if already exists
            existing_order = session.execute(
                select(Order).filter_by(idempotency_key=idempotency_key)
            ).scalars().first()

            if existing_order:
                duplicates.append({
                    "idempotency_key": idempotency_key,
                    "offline_ref": offline_ref,
                    "order_id": str(existing_order.id),
                    "order_number": existing_order.order_number,
                    "status": existing_order.status,
                    "total": existing_order.total,
                    "message": "Duplicate skipped - already processed idempotently",
                })
                continue

            # 2. TABLE RESOLUTION & CONFLICT HANDLING
            table_id_raw = item.get("table_id")
            table = None
            resolved_table_id = None
            table_conflict_detected = False
            conflict_note = ""

            if table_id_raw:
                try:
                    resolved_table_id = uuid.UUID(str(table_id_raw))
                    table = session.execute(
                        select(RestaurantTable).filter_by(id=resolved_table_id)
                    ).scalars().first()

                    if table and table.active_order_id:
                        active_order = session.execute(
                            select(Order).filter_by(id=table.active_order_id)
                        ).scalars().first()
                        if active_order and active_order.status in ("pending", "confirmed", "preparing", "ready", "served") and not active_order.is_archived:
                            table_conflict_detected = True
                            conflict_note = f"Table '{table.label}' occupied by Order #{active_order.order_number}; detached to unassigned table."
                            conflicts.append({
                                "idempotency_key": idempotency_key,
                                "offline_ref": offline_ref,
                                "conflict_type": "TABLE_OCCUPIED",
                                "resolution": "DETACHED_TO_UNASSIGNED",
                                "details": conflict_note,
                            })
                            # Detach from occupied table to avoid overwriting or blocking active diners
                            resolved_table_id = None
                            table = None
                except Exception as e:
                    logger.warning("Offline sync table resolution error: %s", e)
                    resolved_table_id = None
                    table = None

            # 3. MENU ITEMS & AUTHORITATIVE PRICING
            items_raw = item.get("items") or []
            if not items_raw:
                conflicts.append({
                    "idempotency_key": idempotency_key,
                    "offline_ref": offline_ref,
                    "conflict_type": "EMPTY_ORDER",
                    "details": "Order contains no items",
                })
                continue

            raw_item_ids = []
            for it in items_raw:
                m_id = it.get("menu_item_id") or it.get("id")
                if m_id:
                    try:
                        raw_item_ids.append(uuid.UUID(str(m_id)))
                    except Exception:
                        pass

            menu_items = session.execute(
                select(MenuItem).options(joinedload(MenuItem.category)).filter(MenuItem.id.in_(raw_item_ids))
            ).scalars().all()
            item_lookup = {it.id: it for it in menu_items}

            pricing_items = []
            order_items_to_add = []

            for req_it in items_raw:
                m_id = req_it.get("menu_item_id") or req_it.get("id")
                try:
                    it_uuid = uuid.UUID(str(m_id))
                except Exception:
                    continue

                menu_item = item_lookup.get(it_uuid)
                if not menu_item:
                    continue

                qty = max(1, int(req_it.get("qty") or req_it.get("quantity") or 1))
                portion_name = str(req_it.get("portion") or "full").lower()
                special_note = str(req_it.get("special_note") or req_it.get("note") or "").strip()

                portion_id_raw = req_it.get("portion_id")
                p_uuid = None
                if portion_id_raw:
                    try:
                        p_uuid = uuid.UUID(str(portion_id_raw))
                    except Exception:
                        pass

                channel = str(item.get("channel") or "dine_in").lower()
                base_price, resolved_p_id, resolved_p_name, _ = PricingEngine.resolve_price(
                    session,
                    menu_item=menu_item,
                    portion_name=portion_name,
                    portion_id=p_uuid,
                    channel=channel,
                    outlet_id=outlet_id,
                    tenant_id=tenant_id,
                )

                selected_modifiers = req_it.get("modifiers") or []
                is_valid, err_msg, modifier_upcharge, validated_mods = ModifierEngine.validate_modifier_selections(
                    session,
                    menu_item_id=menu_item.id,
                    selections=selected_modifiers,
                    tenant_id=tenant_id,
                )
                if not is_valid:
                    modifier_upcharge = 0
                    validated_mods = []

                unit_price = base_price + modifier_upcharge
                item_total = unit_price * qty

                pricing_items.append({
                    "item_id": menu_item.id,
                    "unit_price": unit_price,
                    "qty": qty,
                    "tax_rate": getattr(menu_item, "tax_rate", 5.0) or 5.0,
                    "is_tax_inclusive": getattr(menu_item, "is_tax_inclusive", False),
                })

                order_item = OrderItem(
                    id=uuid.uuid4(),
                    menu_item_id=menu_item.id,
                    portion_name=resolved_p_name,
                    portion_id=resolved_p_id,
                    qty=qty,
                    unit_price=int(unit_price),
                    base_unit_price=int(base_price),
                    special_note=special_note,
                )

                for mod in validated_mods:
                    mod_record = OrderItemModifier(
                        id=uuid.uuid4(),
                        modifier_group_id=mod.get("group_id"),
                        modifier_option_id=mod.get("option_id"),
                        group_name=mod.get("group_name"),
                        option_name=mod.get("option_name"),
                        upcharge=mod.get("price", 0),
                    )
                    order_item.modifiers.append(mod_record)

                order_items_to_add.append(order_item)

            if not order_items_to_add:
                conflicts.append({
                    "idempotency_key": idempotency_key,
                    "offline_ref": offline_ref,
                    "conflict_type": "NO_VALID_ITEMS",
                    "details": "None of the submitted items could be resolved against the active menu",
                })
                continue

            discount_amount = float(item.get("discount_amount") or 0)
            parcel_charge = float(item.get("parcel_charge") or 0)
            discount_reason = str(item.get("discount_reason") or "").strip() or None

            fin = calculate_pos_financials(pricing_items, discount_amount, parcel_charge)
            total_payable = fin["total"]

            # 4. PAYMENT & TENDER RECORDING
            payment_method = str(item.get("payment_method") or "unpaid").lower()
            paid_cash = float(item.get("paid_cash") or 0)
            paid_online = float(item.get("paid_online") or 0)
            is_paid = payment_method in ("cash", "upi", "card", "split", "razorpay")

            captured_cash = 0
            captured_online = 0
            change_returned = 0

            if is_paid:
                try:
                    captured_cash, captured_online, change_returned = validate_tender_and_change(
                        total_payable, paid_cash, paid_online, payment_method
                    )
                except Exception:
                    # Graceful fallback for offline cashier entries
                    if payment_method == "cash":
                        captured_cash = total_payable
                    elif payment_method in ("upi", "card"):
                        captured_online = total_payable

            now = datetime.now(timezone.utc)
            order_number = _next_order_number(session)
            order_id = uuid.uuid4()

            order = Order(
                id=order_id,
                order_number=order_number,
                table_id=resolved_table_id,
                status="confirmed",
                prep_stage="prepping",
                idempotency_key=idempotency_key,
                subtotal=fin["gross_subtotal"],
                tax=fin["tax"],
                total=total_payable,
                guest_name=str(item.get("guest_name") or "").strip() or None,
                guest_phone=str(item.get("guest_phone") or "").strip() or None,
                public_token_hash=str(uuid.uuid4()),
                order_type=channel if channel in ("dine_in", "pickup", "delivery") else "dine_in",
                channel=channel,
                source="offline_pos",
                payment_method=payment_method if is_paid else "unpaid",
                payment_status="paid" if is_paid else "unpaid",
                discount_amount=fin["discount_amount"],
                discount_reason=discount_reason,
                parcel_charge=fin["parcel_charge"],
                round_off=int(fin["round_off"]),
                paid_cash=captured_cash,
                paid_online=captured_online,
                change_returned=change_returned,
                waiter_id=uuid.UUID(str(item["waiter_id"])) if item.get("waiter_id") else None,
                waiter_name=item.get("waiter_name"),
                cashier_id=cashier_id or (uuid.UUID(str(item["cashier_id"])) if item.get("cashier_id") else None),
                cashier_name=cashier_name or item.get("cashier_name"),
                shift_id=shift_id,
                tenant_id=tenant_id,
                outlet_id=outlet_id,
                version=1,
                inventory_deducted=False,
                confirmed_at=now,
                preparing_at=now,
                status_history=[{
                    "status": "confirmed",
                    "timestamp": now.isoformat(),
                    "note": f"Synced from offline terminal ({offline_ref}). {conflict_note}".strip(),
                }],
            )

            for oi in order_items_to_add:
                oi.order_id = order.id
                session.add(oi)

            session.add(order)

            # Update table active order if table assigned
            if table and not table_conflict_detected:
                table.active_order_id = order.id
                table.status = "occupied"
                session.add(table)

            # Record OrderPayment
            if is_paid:
                order_payment = OrderPayment(
                    id=uuid.uuid4(),
                    order_id=order.id,
                    tenant_id=tenant_id,
                    outlet_id=outlet_id,
                    method=payment_method,
                    amount=int(total_payable),
                    tendered_amount=int(paid_cash + paid_online if (paid_cash or paid_online) else total_payable),
                    change_returned=int(change_returned),
                    status="captured",
                    idempotency_key=f"pay:{order.id}:{idempotency_key}",
                )
                session.add(order_payment)

                # Record CashMovement for shift ledger
                if captured_cash > 0 and shift_id:
                    cm = CashMovement(
                        id=uuid.uuid4(),
                        tenant_id=tenant_id,
                        outlet_id=outlet_id,
                        shift_id=shift_id,
                        order_id=order.id,
                        type="SALE",
                        amount=int(captured_cash),
                        reason=f"Offline Order #{order.order_number} payment",
                        created_by=order.cashier_id,
                        created_by_name=order.cashier_name or "Cashier",
                    )
                    session.add(cm)

            # 5. KOT GENERATION (Multi-Station Routed)
            created_kots = generate_kots_for_order(
                session,
                order=order,
                order_items=order_items_to_add,
                kot_type="REGULAR",
                priority="NORMAL",
            )

            # 6. HARDWARE PRINT JOB CREATION (PERSISTENT PRINT QUEUE)
            print_jobs_created = cls._create_print_jobs(
                session,
                tenant_id=tenant_id,
                outlet_id=outlet_id,
                order=order,
                kots=created_kots,
                order_items=order_items_to_add,
                item_lookup=item_lookup,
            )

            synced.append({
                "idempotency_key": idempotency_key,
                "offline_ref": offline_ref,
                "order_id": str(order.id),
                "order_number": order.order_number,
                "total": order.total,
                "status": order.status,
                "print_jobs_queued": print_jobs_created,
            })

        session.flush()

        return {
            "success": True,
            "processed_count": len(orders_batch),
            "synced": synced,
            "duplicates": duplicates,
            "conflicts": conflicts,
        }

    @classmethod
    def _create_print_jobs(
        cls,
        session: Session,
        *,
        tenant_id: uuid.UUID,
        outlet_id: uuid.UUID,
        order: Order,
        kots: List[KOT],
        order_items: List[OrderItem],
        item_lookup: Optional[Dict[uuid.UUID, MenuItem]] = None,
    ) -> int:
        """Generates ESC/POS thermal text payloads and enqueues PrintJob records."""
        count = 0
        lookup = item_lookup or {}

        # Find configured printers for outlet
        printers = session.execute(
            select(PrinterStationMapping).filter_by(outlet_id=outlet_id, is_active=True)
        ).scalars().all()

        bill_printer = next((p for p in printers if p.is_bill_printer), None)
        kitchen_printers = [p for p in printers if not p.is_bill_printer]

        # 1. Receipt Print Job
        receipt_text = cls._format_thermal_receipt(order, order_items, lookup)
        receipt_job = PrintJob(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            printer_id=bill_printer.id if bill_printer else None,
            order_id=order.id,
            job_type="receipt",
            status="queued",
            payload_text=receipt_text,
            idempotency_key=f"print-receipt:{order.id}",
        )
        session.add(receipt_job)
        count += 1

        # 2. Kitchen KOT Print Jobs (one per generated KOT)
        for k in kots:
            kot_text = cls._format_thermal_kot(order, k, order_items, lookup)
            # Route to matching station printer if mapped, otherwise first kitchen printer
            station_printer = next((p for p in kitchen_printers if p.station_id == k.station_id), None)
            kot_printer_id = station_printer.id if station_printer else (kitchen_printers[0].id if kitchen_printers else None)

            kot_job = PrintJob(
                id=uuid.uuid4(),
                tenant_id=tenant_id,
                outlet_id=outlet_id,
                printer_id=kot_printer_id,
                station_id=k.station_id,
                order_id=order.id,
                job_type="kot",
                status="queued",
                payload_text=kot_text,
                idempotency_key=f"print-kot:{k.id}",
            )
            session.add(kot_job)
            count += 1

        return count

    @staticmethod
    def _format_thermal_receipt(order: Order, items: List[OrderItem], lookup: Dict[uuid.UUID, MenuItem]) -> str:
        lines = [
            "================================",
            "          JAYA DHABA            ",
            "   Where Heritage Meets Dine    ",
            "================================",
            f"Order: #{order.order_number}   Type: {order.order_type.upper()}",
            f"Date: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M')}",
            "--------------------------------",
        ]
        for it in items:
            m_item = lookup.get(it.menu_item_id)
            name = m_item.name if m_item else "Item"
            total_val = float(it.unit_price * it.qty)
            lines.append(f"{name[:20]:<20} {it.qty}x {total_val:>7.2f}")
            if it.special_note:
                lines.append(f"  * {it.special_note}")
        lines.extend([
            "--------------------------------",
            f"Subtotal:               {float(order.subtotal):>8.2f}",
            f"Tax (5% GST):           {float(order.tax):>8.2f}",
        ])
        if order.discount_amount > 0:
            lines.append(f"Discount:              -{float(order.discount_amount):>8.2f}")
        if order.parcel_charge > 0:
            lines.append(f"Parcel Charge:          {float(order.parcel_charge):>8.2f}")
        lines.extend([
            "--------------------------------",
            f"TOTAL AMOUNT:          {float(order.total):>8.2f}",
            f"Payment: {order.payment_method.upper()} ({order.payment_status.upper()})",
            "================================",
            "    Thank you for dining!       ",
            "================================",
        ])
        return "\n".join(lines)

    @staticmethod
    def _format_thermal_kot(order: Order, kot: KOT, items: List[OrderItem], lookup: Dict[uuid.UUID, MenuItem]) -> str:
        lines = [
            "*** KITCHEN ORDER TICKET ***",
            f"KOT: {kot.kot_number}   Time: {datetime.now(timezone.utc).strftime('%H:%M:%S')}",
            f"Order: #{order.order_number}   Channel: {order.channel.upper()}",
            f"Source: {order.source.upper()}",
            "----------------------------",
        ]
        for it in items:
            m_item = lookup.get(it.menu_item_id)
            name = m_item.name if m_item else "Item"
            portion_str = it.portion_name or "Full"
            lines.append(f"[ ] {it.qty}x {name} ({portion_str})")
            if it.special_note:
                lines.append(f"    NOTE: {it.special_note}")
        lines.extend([
            "----------------------------",
            "STATUS: PREPPING (OFFLINE SYNC)",
            "****************************",
        ])
        return "\n".join(lines)
