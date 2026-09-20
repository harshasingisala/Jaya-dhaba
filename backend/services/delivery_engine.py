"""
Delivery Operations Engine:
- Geofenced delivery zones and distance calculations via Haversine formula.
- Tiered delivery fee calculations with free-delivery thresholds and minimum order value validation.
- Rider assignment lifecycle (ASSIGNED -> ARRIVED -> PICKED_UP -> IN_TRANSIT -> DELIVERED).
- Estimated delivery time (ETA) calculations combining kitchen prep time + transit time.
"""
from __future__ import annotations
import math
import uuid
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, Any, Optional, Tuple, List
from datetime import datetime, timezone, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import select

from models import DeliveryZone, CustomerAddress, RiderAssignment, Order
from request_context import DEFAULT_TENANT_ID, DEFAULT_OUTLET_ID

# Jaya Dhaba Reference Coordinates (HITEC City / Madhapur, Hyderabad)
DEFAULT_STORE_LAT = 17.4435
DEFAULT_STORE_LNG = 78.3772


def haversine_distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Computes great-circle distance between two GPS coordinates in kilometers."""
    r = 6371.0  # Earth radius in kilometers
    d_lat = math.radians(lat2 - lat1)
    d_lon = math.radians(lon2 - lon1)
    a = (
        math.sin(d_lat / 2) ** 2
        + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(d_lon / 2) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return round(r * c, 2)


class DeliveryEngine:
    """Production delivery calculation and fleet tracking engine."""

    @staticmethod
    def calculate_delivery_quote(
        session: Session,
        customer_lat: float,
        customer_lng: float,
        order_subtotal: Decimal,
        tenant_id: uuid.UUID = DEFAULT_TENANT_ID,
        outlet_id: uuid.UUID = DEFAULT_OUTLET_ID,
        store_lat: float = DEFAULT_STORE_LAT,
        store_lng: float = DEFAULT_STORE_LNG,
    ) -> Dict[str, Any]:
        """
        Calculates distance, delivery fee, eligibility, and ETA for a delivery location.
        """
        dist_km = haversine_distance_km(store_lat, store_lng, customer_lat, customer_lng)

        # Lookup matching delivery zone
        zone = session.execute(
            select(DeliveryZone).filter(
                DeliveryZone.tenant_id == tenant_id,
                DeliveryZone.outlet_id == outlet_id,
                DeliveryZone.is_active == True,
                DeliveryZone.max_radius_km >= Decimal(str(dist_km))
            ).order_by(DeliveryZone.max_radius_km.asc())
        ).scalars().first()

        if not zone:
            return {
                "is_deliverable": False,
                "distance_km": dist_km,
                "reason": f"Distance of {dist_km} km exceeds maximum delivery radius",
            }

        # Min order check
        if order_subtotal < zone.min_order_amount:
            return {
                "is_deliverable": False,
                "distance_km": dist_km,
                "min_order_amount": float(zone.min_order_amount),
                "reason": f"Order value ₹{order_subtotal} is below minimum delivery threshold of ₹{zone.min_order_amount}",
            }

        # Free delivery check
        if zone.free_delivery_threshold and order_subtotal >= zone.free_delivery_threshold:
            calculated_fee = Decimal("0.00")
        else:
            base_fee = zone.base_delivery_fee
            dist_excess = max(0.0, dist_km - 2.0)  # first 2km covered by base fee
            per_km = zone.per_km_fee * Decimal(str(dist_excess))
            calculated_fee = (base_fee + per_km).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        # ETA: 25 mins base prep + 4 mins per km transit
        transit_mins = int(math.ceil(dist_km * 4))
        total_eta_mins = 25 + transit_mins

        return {
            "is_deliverable": True,
            "zone_name": zone.name,
            "distance_km": dist_km,
            "delivery_fee": float(calculated_fee),
            "estimated_delivery_minutes": total_eta_mins,
            "free_delivery_applied": (calculated_fee == Decimal("0.00")),
        }

    @staticmethod
    def assign_rider(
        session: Session,
        order_id: uuid.UUID,
        rider_name: str,
        rider_phone: str,
        provider: str = "IN_HOUSE",
        external_rider_id: Optional[str] = None,
        notes: Optional[str] = None,
        tenant_id: uuid.UUID = DEFAULT_TENANT_ID,
        outlet_id: uuid.UUID = DEFAULT_OUTLET_ID,
    ) -> RiderAssignment:
        assignment = RiderAssignment(
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            order_id=order_id,
            rider_name=rider_name,
            rider_phone=rider_phone,
            provider=provider.upper(),
            external_rider_id=external_rider_id,
            status="ASSIGNED",
            notes=notes,
        )
        session.add(assignment)
        session.flush()
        return assignment

    @staticmethod
    def update_rider_status(
        session: Session,
        assignment_id: uuid.UUID,
        new_status: str,
    ) -> RiderAssignment:
        assignment = session.get(RiderAssignment, assignment_id)
        if not assignment:
            raise ValueError(f"Rider assignment '{assignment_id}' not found")

        valid_statuses = ["ASSIGNED", "ARRIVED_AT_STORE", "PICKED_UP", "IN_TRANSIT", "DELIVERED", "FAILED", "CANCELLED"]
        norm = new_status.upper().strip()
        if norm not in valid_statuses:
            raise ValueError(f"Invalid rider status '{new_status}'")

        assignment.status = norm
        now = datetime.now(timezone.utc)
        if norm == "PICKED_UP":
            assignment.picked_up_at = now
        elif norm == "DELIVERED":
            assignment.delivered_at = now
            # Update order status
            order = session.get(Order, assignment.order_id)
            if order and order.status != "completed":
                order.status = "completed"

        session.flush()
        return assignment
