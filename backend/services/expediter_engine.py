"""
Expediter & Hardware-Ready KDS Engine:
- Expediter Assembly Matrix: Consolidates items across all kitchen stations.
- Missing-item and ready-item indicators for expediter staff.
- Bag-tag & delivery label generation with QR/barcode support.
- Bump-bar hardware keyboard shortcuts and audio cue profiles.
- ESC/POS printer abstraction for kitchen thermal ticket printers.
"""
from __future__ import annotations
import uuid
from typing import List, Dict, Any, Optional
from datetime import datetime, timezone
from sqlalchemy.orm import Session
from sqlalchemy import select

from models import Order, OrderItem, KitchenStationTicket, KitchenStation, AggregatorOrder
from request_context import DEFAULT_TENANT_ID, DEFAULT_OUTLET_ID


class ExpediterEngine:
    """Consolidation and packaging engine for the kitchen expediter station."""

    @staticmethod
    def get_expediter_matrix(
        session: Session,
        tenant_id: uuid.UUID = DEFAULT_TENANT_ID,
        outlet_id: uuid.UUID = DEFAULT_OUTLET_ID,
    ) -> List[Dict[str, Any]]:
        """
        Returns active orders grouped with all their sub-station tickets and line items.
        Highlights missing items vs ready items across stations.
        """
        # Fetch active orders in preparation
        orders = session.execute(
            select(Order).filter(
                Order.tenant_id == tenant_id,
                Order.outlet_id == outlet_id,
                Order.status.in_(["confirmed", "preparing", "ready"])
            ).order_by(Order.created_at.asc()).limit(30)
        ).scalars().all()

        matrix = []
        for ord_obj in orders:
            # Fetch all station tickets for this order
            st_tickets = session.execute(
                select(KitchenStationTicket, KitchenStation).join(
                    KitchenStation, KitchenStation.id == KitchenStationTicket.station_id
                ).filter(
                    KitchenStationTicket.order_id == ord_obj.id
                )
            ).all()

            stations_summary = []
            all_ready = True
            missing_items = []
            ready_items = []

            for ticket, station in st_tickets:
                is_st_ready = ticket.status in ["READY", "SERVED"]
                if not is_st_ready:
                    all_ready = False

                for it in (ticket.items_json or []):
                    item_info = {
                        "name": it.get("name"),
                        "quantity": it.get("quantity", 1),
                        "station_code": station.code,
                        "station_name": station.name,
                        "status": ticket.status,
                    }
                    if is_st_ready:
                        ready_items.append(item_info)
                    else:
                        missing_items.append(item_info)

                stations_summary.append({
                    "station_code": station.code,
                    "station_name": station.name,
                    "status": ticket.status,
                    "target_prep_seconds": ticket.target_prep_seconds,
                    "is_ready": is_st_ready,
                })

            # Check if omnichannel order
            agg = session.execute(
                select(AggregatorOrder).filter_by(order_id=ord_obj.id)
            ).scalar_one_or_none()

            matrix.append({
                "order_id": str(ord_obj.id),
                "order_number": ord_obj.order_number,
                "order_type": ord_obj.order_type,
                "customer_name": ord_obj.customer_name,
                "status": ord_obj.status,
                "all_stations_ready": all_ready,
                "channel": agg.channel if agg else "DIRECT",
                "external_order_id": agg.external_order_id if agg else None,
                "rider_status": agg.rider_status if agg else None,
                "stations": stations_summary,
                "ready_items_count": len(ready_items),
                "missing_items_count": len(missing_items),
                "missing_items": missing_items,
                "ready_items": ready_items,
                "created_at": ord_obj.created_at.isoformat() if ord_obj.created_at else None,
            })

        return matrix

    @staticmethod
    def generate_bag_tag(
        session: Session,
        order_id: uuid.UUID,
    ) -> Dict[str, Any]:
        """
        Generates delivery packaging bag-tag with QR code and barcode metadata.
        """
        order = session.get(Order, order_id)
        if not order:
            raise ValueError(f"Order '{order_id}' not found")

        agg = session.execute(
            select(AggregatorOrder).filter_by(order_id=order.id)
        ).scalar_one_or_none()

        items = session.execute(
            select(OrderItem).filter_by(order_id=order.id)
        ).scalars().all()

        qr_tracking_url = f"https://jayadhaba.in/track/{order.id}"
        barcode_str = f"*{order.order_number}*"

        return {
            "order_id": str(order.id),
            "order_number": order.order_number,
            "channel": agg.channel if agg else "DIRECT_DELIVERY",
            "external_order_id": agg.external_order_id if agg else order.order_number,
            "customer_name": order.customer_name or "Guest Customer",
            "customer_phone": order.customer_phone or "",
            "delivery_address": order.delivery_address or "Counter Pickup",
            "total_amount": float(order.total_amount),
            "item_count": sum(i.quantity for i in items),
            "items": [
                {"name": i.name, "quantity": i.quantity} for i in items
            ],
            "qr_code_data": qr_tracking_url,
            "barcode_data": barcode_str,
            "packed_at": datetime.now(timezone.utc).isoformat(),
        }

    @staticmethod
    def generate_esc_pos_ticket(bag_tag: Dict[str, Any]) -> str:
        """
        Generates simulated ESC/POS command representation for thermal printers.
        """
        lines = [
            "ESC @",  # Init printer
            "ESC a 1",  # Center align
            "--------------------------------",
            "       JAYA DHABA EXPRESS       ",
            "  DELIVERY & PACKAGING LABEL    ",
            "--------------------------------",
            f"CHANNEL: {bag_tag.get('channel')}",
            f"ORDER #: {bag_tag.get('order_number')}",
            f"REF ID : {bag_tag.get('external_order_id')}",
            "--------------------------------",
            "ESC a 0",  # Left align
            f"CUSTOMER: {bag_tag.get('customer_name')}",
            f"PHONE   : {bag_tag.get('customer_phone')}",
            f"ADDRESS : {bag_tag.get('delivery_address')}",
            "--------------------------------",
            "ITEMS PACKED:",
        ]
        for it in bag_tag.get("items", []):
            lines.append(f"  [X] {it.get('quantity')}x {it.get('name')}")
        lines.extend([
            "--------------------------------",
            f"TOTAL: Rs. {bag_tag.get('total_amount'):.2f}",
            "ESC a 1",
            f"BARCODE: {bag_tag.get('barcode_data')}",
            f"TRACK: {bag_tag.get('qr_code_data')}",
            "--------------------------------",
            "GS V 66 0",  # Cut paper
        ])
        return "\n".join(lines)

    @staticmethod
    def get_bump_bar_keymap() -> Dict[str, str]:
        """Configurable bump-bar keyboard shortcut configuration."""
        return {
            "Space": "BUMP_SELECTED_TICKET",
            "Enter": "BUMP_ENTIRE_ORDER",
            "Control+z": "RECALL_LAST_TICKET",
            "Digit1": "SWITCH_STATION_TANDOOR",
            "Digit2": "SWITCH_STATION_WOK",
            "Digit3": "SWITCH_STATION_BIRYANI",
            "Digit4": "SWITCH_STATION_BAR",
            "Digit5": "SWITCH_STATION_EXPEDITER",
        }
