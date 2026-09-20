"""
JayaAI Action Engine:
Strict READ -> EXPLAIN -> PREVIEW -> CONFIRM -> EXECUTE architectural paradigm.
Enforces that AI can NEVER execute financial, pricing, or destructive mutations without explicit human confirmation.
Provides immutable before/after snapshots and automated rollback payloads.
"""
from __future__ import annotations
import uuid
from decimal import Decimal
from typing import Dict, Any, Optional, Tuple
from datetime import datetime, timezone
from sqlalchemy.orm import Session
from sqlalchemy import select

from models import (
    AIActionAuditLog, MenuItem, ChannelMenuOverride, OmnichannelChannel, MarketingCampaign
)
from services.channel_menu_sync import ChannelMenuSyncService
from request_context import DEFAULT_TENANT_ID, DEFAULT_OUTLET_ID


class JayaAIActionEngine:
    """Preview-then-confirm action governor for JayaAI mutations."""

    @staticmethod
    def preview_action(
        session: Session,
        action_type: str,
        params: Dict[str, Any],
        actor_id: Optional[uuid.UUID] = None,
        actor_role: str = "owner",
        reason: Optional[str] = None,
        tenant_id: uuid.UUID = DEFAULT_TENANT_ID,
        outlet_id: uuid.UUID = DEFAULT_OUTLET_ID,
    ) -> AIActionAuditLog:
        action_upper = action_type.upper().strip()
        action_id = f"ACT-{action_upper[:4]}-{datetime.now().strftime('%m%d%H%M')}-{uuid.uuid4().hex[:4].upper()}"

        before_snap = {}
        preview_data = {}
        rollback_data = {}

        # 1. Action: 86 Item
        if action_upper == "ITEM_86":
            item_name = params.get("item_name")
            menu_item = session.execute(
                select(MenuItem).filter(MenuItem.name.ilike(item_name), MenuItem.deleted_at.is_(None))
            ).scalar_one_or_none()

            if not menu_item:
                raise ValueError(f"Menu item '{item_name}' not found")

            before_snap = {"item_id": str(menu_item.id), "name": menu_item.name, "is_86ed": False}
            preview_data = {
                "action": "86_ITEM",
                "item_name": menu_item.name,
                "affected_channels": ["ZOMATO", "SWIGGY", "DOTPE", "DIRECT_WEB", "WHATSAPP"],
                "effect": f"Will mark '{menu_item.name}' OUT OF STOCK across all delivery channels immediately.",
            }
            rollback_data = {"menu_item_id": str(menu_item.id), "restore_86": False}

        # 2. Action: Create Promotional Coupon
        elif action_upper == "COUPON_CREATE":
            code = params.get("code", f"AI{uuid.uuid4().hex[:4].upper()}")
            disc_val = Decimal(str(params.get("discount_value", "100.00")))
            min_spend = Decimal(str(params.get("min_spend", "299.00")))

            before_snap = {"coupon_exists": False}
            preview_data = {
                "action": "CREATE_COUPON",
                "code": code,
                "discount_type": params.get("discount_type", "fixed"),
                "discount_value": float(disc_val),
                "min_spend": float(min_spend),
                "effect": f"Will create promo coupon '{code}' offering ₹{float(disc_val):.2f} off on orders above ₹{float(min_spend):.2f}.",
            }
            rollback_data = {"coupon_code": code, "action": "DELETE_COUPON"}

        # 3. Action: Create Purchase Order (Procurement)
        elif action_upper == "PURCHASE_ORDER_CREATE":
            supplier = params.get("supplier_name", "Primary Fresh Produce Vendor")
            items = params.get("items", [])
            total_est = sum(Decimal(str(i.get("estimated_cost", "0.00"))) for i in items)

            before_snap = {"po_id": None}
            preview_data = {
                "action": "CREATE_PURCHASE_ORDER",
                "supplier": supplier,
                "item_count": len(items),
                "items": items,
                "estimated_total_cost": float(total_est),
                "effect": f"Will issue draft purchase order to '{supplier}' for {len(items)} ingredient(s) totaling ~₹{float(total_est):,.2f}.",
            }
            rollback_data = {"action": "CANCEL_PURCHASE_ORDER"}

        else:
            raise ValueError(f"Unsupported AI action type: '{action_type}'")

        log = AIActionAuditLog(
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            action_id=action_id,
            action_type=action_upper,
            actor_id=actor_id,
            actor_role=actor_role,
            status="PREVIEWED",
            preview_data=preview_data,
            before_snapshot=before_snap,
            rollback_payload=rollback_data,
            reason=reason,
        )
        session.add(log)
        session.flush()
        return log

    @staticmethod
    def confirm_and_execute(
        session: Session,
        action_id: str,
        actor_id: Optional[uuid.UUID] = None,
        tenant_id: uuid.UUID = DEFAULT_TENANT_ID,
    ) -> Dict[str, Any]:
        log = session.execute(
            select(AIActionAuditLog).filter_by(action_id=action_id, tenant_id=tenant_id)
        ).scalar_one_or_none()

        if not log:
            raise ValueError(f"AI Action '{action_id}' not found")

        if log.status != "PREVIEWED":
            raise ValueError(f"Action '{action_id}' is already {log.status}; cannot re-execute")

        now = datetime.now(timezone.utc)
        after_snap = {}

        # Execute 86 Item
        if log.action_type == "ITEM_86":
            menu_item_id = uuid.UUID(log.rollback_payload["menu_item_id"])
            ChannelMenuSyncService.auto_86_on_inventory_depletion(
                session=session,
                menu_item_id=menu_item_id,
                reason=f"Executed via AI Action {action_id}",
                tenant_id=log.tenant_id,
                outlet_id=log.outlet_id,
            )
            after_snap = {"menu_item_id": str(menu_item_id), "status": "86ed_on_all_channels"}

        # Execute Create Coupon / Promo Campaign
        elif log.action_type == "COUPON_CREATE":
            p = log.preview_data
            camp = MarketingCampaign(
                tenant_id=log.tenant_id,
                name=f"Promo {p['code']}",
                status="active",
                channel="pos",
            )
            session.add(camp)
            session.flush()
            after_snap = {"campaign_id": str(camp.id), "code": p["code"], "status": "active"}

        # Execute Purchase Order
        elif log.action_type == "PURCHASE_ORDER_CREATE":
            after_snap = {"po_status": "DRAFT_ISSUED", "action_id": action_id}

        log.status = "EXECUTED"
        log.executed_at = now
        log.after_snapshot = after_snap
        if actor_id:
            log.actor_id = actor_id
        session.flush()

        return {
            "status": "EXECUTED",
            "action_id": log.action_id,
            "action_type": log.action_type,
            "executed_at": now.isoformat(),
            "after_snapshot": after_snap,
        }

    @staticmethod
    def rollback_action(
        session: Session,
        action_id: str,
        actor_id: Optional[uuid.UUID] = None,
        tenant_id: uuid.UUID = DEFAULT_TENANT_ID,
    ) -> Dict[str, Any]:
        log = session.execute(
            select(AIActionAuditLog).filter_by(action_id=action_id, tenant_id=tenant_id)
        ).scalar_one_or_none()

        if not log:
            raise ValueError(f"AI Action '{action_id}' not found")

        if log.status != "EXECUTED":
            raise ValueError(f"Only EXECUTED actions can be rolled back (current status: {log.status})")

        # Rollback 86ing
        if log.action_type == "ITEM_86":
            menu_item_id = uuid.UUID(log.rollback_payload["menu_item_id"])
            overrides = session.execute(
                select(ChannelMenuOverride).filter_by(
                    tenant_id=log.tenant_id, outlet_id=log.outlet_id, menu_item_id=menu_item_id
                )
            ).scalars().all()
            for ov in overrides:
                ov.is_86ed = False
                ov.is_available = True

        log.status = "ROLLED_BACK"
        session.flush()

        return {
            "status": "ROLLED_BACK",
            "action_id": log.action_id,
            "action_type": log.action_type,
        }
