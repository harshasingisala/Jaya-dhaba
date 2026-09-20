"""
Advanced Multi-Station Kitchen Matrix Orchestrator:
- Multi-station routing: Tandoor, Wok, Biryani, Curry, Bar, Expediter.
- Parallel station sub-ticket generation and lifecycle tracking.
- Dynamic kitchen pacing: holds short-prep items so all dishes finish simultaneously.
- Kitchen load factor congestion calculation.
- SLA enforcement: an order CANNOT become READY until all station work is complete.
"""
from __future__ import annotations
import uuid
import logging
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any, Tuple, Optional
from collections import defaultdict
from sqlalchemy.orm import Session
from sqlalchemy import select, func

from models import (
    Order, OrderItem, KOT, KOTItem, KitchenStation, KitchenStationTicket, ItemPrepSLA, MenuItem, MenuCategory
)
from events import DomainEvent, broker
from request_context import DEFAULT_TENANT_ID, DEFAULT_OUTLET_ID

logger = logging.getLogger("KitchenMatrixOrchestrator")


class KitchenMatrixOrchestrator:
    """Production multi-station kitchen routing and pacing engine."""

    @classmethod
    def route_order_to_stations(
        cls,
        session: Session,
        order: Order,
        kot: KOT,
        order_items: List[OrderItem],
    ) -> List[KitchenStationTicket]:
        """
        Splits an order KOT into station-specific sub-tickets with dynamic pacing delays.
        """
        tenant_id = order.tenant_id or DEFAULT_TENANT_ID
        outlet_id = order.outlet_id or DEFAULT_OUTLET_ID

        # 1. Fetch available stations
        stations = session.execute(
            select(KitchenStation).filter_by(
                tenant_id=tenant_id, outlet_id=outlet_id, active=True
            )
        ).scalars().all()

        station_by_id = {s.id: s for s in stations}
        station_by_code = {s.code.upper(): s for s in stations}
        default_station = station_by_code.get("CURRY") or (stations[0] if stations else None)

        # 2. Map items to stations and determine item prep SLAs
        # Group items by station
        items_by_station: Dict[uuid.UUID, List[Dict[str, Any]]] = defaultdict(list)
        station_max_prep: Dict[uuid.UUID, int] = defaultdict(int)

        for oi in order_items:
            mi = session.get(MenuItem, oi.menu_item_id) if oi.menu_item_id else None
            # Check SLA table
            sla = None
            if mi:
                sla = session.execute(
                    select(ItemPrepSLA).filter_by(
                        tenant_id=tenant_id, outlet_id=outlet_id, menu_item_id=mi.id
                    )
                ).scalar_one_or_none()

            # Resolve station
            assigned_st = None
            target_prep_sec = 600  # default 10m

            if sla and sla.station_id and sla.station_id in station_by_id:
                assigned_st = station_by_id[sla.station_id]
                target_prep_sec = sla.target_prep_time_seconds
            elif mi:
                # Resolve via category mapping
                cat = session.get(MenuCategory, mi.category_id) if mi.category_id else None
                cat_name = cat.name.lower() if cat else ""
                for s in stations:
                    assigned_cats = [c.lower() for c in (s.assigned_categories or [])]
                    if any(c in cat_name or cat_name in c for c in assigned_cats):
                        assigned_st = s
                        break

            if not assigned_st:
                assigned_st = default_station

            if not assigned_st:
                continue

            station_id = assigned_st.id
            if target_prep_sec > station_max_prep[station_id]:
                station_max_prep[station_id] = target_prep_sec

            items_by_station[station_id].append({
                "order_item_id": str(oi.id),
                "name": oi.name,
                "quantity": oi.quantity,
                "notes": oi.notes,
                "target_prep_seconds": target_prep_sec,
            })

        # 3. Dynamic Kitchen Pacing Calculation
        # The longest station prep time dictates order target completion
        overall_max_prep_sec = max(station_max_prep.values()) if station_max_prep else 600

        # Calculate station congestion load factor
        active_tickets_per_station = cls._get_active_station_ticket_counts(session, tenant_id, outlet_id)

        created_station_tickets: List[KitchenStationTicket] = []
        now = datetime.now(timezone.utc)

        for st_id, s_items in items_by_station.items():
            station = station_by_id[st_id]
            st_prep_sec = station_max_prep[st_id]

            # Dynamic pacing: delay fast items so they finish when slowest items finish
            delay_sec = max(0, overall_max_prep_sec - st_prep_sec)

            # Congestion factor: 5% additional prep time per active queued ticket
            queue_depth = active_tickets_per_station.get(st_id, 0)
            congestion_multiplier = 1.0 + (0.05 * queue_depth)
            effective_target_sec = int(st_prep_sec * congestion_multiplier)

            dispatch_time = now + timedelta(seconds=delay_sec) if delay_sec > 0 else now

            ticket_num = f"{station.code[:3]}-{kot.kot_number}"
            st_ticket = KitchenStationTicket(
                tenant_id=tenant_id,
                outlet_id=outlet_id,
                kot_id=kot.id,
                order_id=order.id,
                station_id=st_id,
                ticket_number=ticket_num,
                status="PENDING",
                items_json=s_items,
                target_prep_seconds=effective_target_sec,
                delay_dispatch_seconds=delay_sec,
                dispatched_at=dispatch_time,
            )
            session.add(st_ticket)
            created_station_tickets.append(st_ticket)

        session.flush()

        # Emit station tickets created event
        broker.publish_domain_event(
            DomainEvent(
                event_type="kitchen.matrix_tickets_created",
                aggregate_type="KOT",
                aggregate_id=str(kot.id),
                tenant_id=str(tenant_id),
                outlet_id=str(outlet_id),
                payload={
                    "kot_id": str(kot.id),
                    "order_id": str(order.id),
                    "station_ticket_count": len(created_station_tickets),
                    "stations": [t.ticket_number for t in created_station_tickets],
                }
            )
        )

        return created_station_tickets

    @staticmethod
    def _get_active_station_ticket_counts(
        session: Session, tenant_id: uuid.UUID, outlet_id: uuid.UUID
    ) -> Dict[uuid.UUID, int]:
        rows = session.execute(
            select(
                KitchenStationTicket.station_id,
                func.count(KitchenStationTicket.id)
            ).filter(
                KitchenStationTicket.tenant_id == tenant_id,
                KitchenStationTicket.outlet_id == outlet_id,
                KitchenStationTicket.status.in_(["PENDING", "PREPARING"])
            ).group_by(KitchenStationTicket.station_id)
        ).all()
        return {r[0]: r[1] for r in rows}

    @classmethod
    def bump_station_ticket(
        cls,
        session: Session,
        ticket_id: uuid.UUID,
        new_status: str,
        actor_id: Optional[uuid.UUID] = None,
    ) -> Tuple[KitchenStationTicket, bool]:
        """
        Bumps an individual station sub-ticket.
        Returns (ticket, all_stations_ready_flag).
        Enforces invariant: master order only becomes ready when all station tickets are READY.
        """
        ticket = session.get(KitchenStationTicket, ticket_id)
        if not ticket:
            raise ValueError(f"Station ticket '{ticket_id}' not found")

        status_norm = new_status.upper().strip()
        ticket.status = status_norm
        now = datetime.now(timezone.utc)

        if status_norm == "PREPARING" and not ticket.started_at:
            ticket.started_at = now
        elif status_norm in ["READY", "SERVED"] and not ticket.ready_at:
            ticket.ready_at = now
            if actor_id:
                ticket.bumped_by = actor_id

        session.flush()

        # Check sister station tickets for the same order
        sister_tickets = session.execute(
            select(KitchenStationTicket).filter_by(order_id=ticket.order_id)
        ).scalars().all()

        all_ready = all(t.status in ["READY", "SERVED", "CANCELLED"] for t in sister_tickets)

        if all_ready:
            # Transition master order status
            order = session.get(Order, ticket.order_id)
            if order and order.status in ["confirmed", "preparing"]:
                order.status = "ready"
                session.flush()

            # Transition parent KOT
            kot = session.get(KOT, ticket.kot_id)
            if kot and kot.status != "READY":
                kot.status = "READY"
                kot.ready_at = now
                session.flush()

            broker.publish_domain_event(
                DomainEvent(
                    event_type="kitchen.order_all_stations_ready",
                    aggregate_type="Order",
                    aggregate_id=str(ticket.order_id),
                    tenant_id=str(ticket.tenant_id),
                    outlet_id=str(ticket.outlet_id),
                    payload={
                        "order_id": str(ticket.order_id),
                        "completed_stations": len(sister_tickets),
                    }
                )
            )

        return ticket, all_ready

    @classmethod
    def get_station_queue(
        cls,
        session: Session,
        station_code: Optional[str] = None,
        tenant_id: uuid.UUID = DEFAULT_TENANT_ID,
        outlet_id: uuid.UUID = DEFAULT_OUTLET_ID,
    ) -> List[Dict[str, Any]]:
        """
        Returns active ticket queue for a specific station with SLA delay calculations.
        """
        stmt = select(KitchenStationTicket, KitchenStation, Order).join(
            KitchenStation, KitchenStation.id == KitchenStationTicket.station_id
        ).join(
            Order, Order.id == KitchenStationTicket.order_id
        ).filter(
            KitchenStationTicket.tenant_id == tenant_id,
            KitchenStationTicket.outlet_id == outlet_id,
            KitchenStationTicket.status.in_(["PENDING", "PREPARING"])
        )

        if station_code:
            stmt = stmt.filter(KitchenStation.code == station_code.upper().strip())

        stmt = stmt.order_by(KitchenStationTicket.created_at.asc())
        results = session.execute(stmt).all()

        now = datetime.now(timezone.utc)
        queue = []
        for ticket, station, order in results:
            elapsed_sec = int((now - ticket.created_at).total_seconds())
            target_sec = ticket.target_prep_seconds
            is_overdue = elapsed_sec > target_sec
            delay_sec = max(0, elapsed_sec - target_sec)

            queue.append({
                "ticket_id": str(ticket.id),
                "ticket_number": ticket.ticket_number,
                "order_id": str(order.id),
                "order_number": order.order_number,
                "order_type": order.order_type,
                "station_name": station.name,
                "station_code": station.code,
                "status": ticket.status,
                "items": ticket.items_json,
                "elapsed_seconds": elapsed_sec,
                "target_prep_seconds": target_sec,
                "is_overdue": is_overdue,
                "overdue_delay_seconds": delay_sec,
                "created_at": ticket.created_at.isoformat(),
            })

        return queue
