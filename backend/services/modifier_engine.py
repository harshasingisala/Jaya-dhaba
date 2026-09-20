from __future__ import annotations

import uuid
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from isolation import TenantIsolationViolationError
from models import MenuItem, MenuItemModifierGroup, ModifierGroup, ModifierOption
from request_context import DEFAULT_TENANT_ID


class ModifierValidationError(ValueError):
    """Raised when modifier selection violates group bounds or requirements."""
    def __init__(self, message: str, group_id: Optional[uuid.UUID] = None):
        super().__init__(message)
        self.message = message
        self.group_id = group_id


class ModifierEngine:
    """
    Authoritative server-side modifier validation and pricing engine.
    Ensures zero client price trust and strictly enforces:
    - Required groups
    - Min selection bounds
    - Max selection bounds
    - Tenant ownership of options
    - Active group attachment to the specific MenuItem
    """

    @staticmethod
    def get_modifier_groups_for_item(
        session, menu_item_id: uuid.UUID, tenant_id: Optional[uuid.UUID] = None
    ) -> List[Dict[str, Any]]:
        """Returns all active modifier groups and active options for a given MenuItem."""
        t_id = tenant_id or DEFAULT_TENANT_ID

        links = session.execute(
            select(MenuItemModifierGroup)
            .options(
                joinedload(MenuItemModifierGroup.group).joinedload(ModifierGroup.options)
            )
            .filter_by(menu_item_id=menu_item_id, tenant_id=t_id)
            .order_by(MenuItemModifierGroup.display_order)
        ).unique().scalars().all()

        results = []
        for link in links:
            grp = link.group
            if not grp or not grp.active:
                continue
            options = [
                {
                    "id": str(opt.id),
                    "name": opt.name,
                    "price": opt.price,
                    "is_default": opt.is_default,
                    "display_order": opt.display_order,
                }
                for opt in grp.options
                if opt.active
            ]
            options.sort(key=lambda o: o["display_order"])
            results.append({
                "id": str(grp.id),
                "name": grp.name,
                "min_selection": grp.min_selection,
                "max_selection": grp.max_selection,
                "is_required": grp.is_required,
                "display_order": grp.display_order,
                "version": grp.version,
                "options": options,
            })
        return results

    @classmethod
    def validate_modifier_selections(
        cls,
        session,
        menu_item_id: uuid.UUID,
        selections: List[Any],
        tenant_id: Optional[uuid.UUID] = None,
    ) -> Tuple[bool, Optional[str], int, List[Dict[str, Any]]]:
        """
        Validates client-submitted modifier selections against authoritative database rules.
        
        Args:
            session: SQLAlchemy session
            menu_item_id: ID of the MenuItem being ordered
            selections: List of dicts [{"option_id": "...", "qty": 1}] or list of option UUIDs / strings
            tenant_id: Active tenant ID for isolation check

        Returns:
            (is_valid, error_message, total_upcharge, validated_option_records)
        """
        t_id = tenant_id or DEFAULT_TENANT_ID

        # Normalize selections into dict of option_id -> qty
        selection_map: Dict[uuid.UUID, int] = {}
        for sel in (selections or []):
            if isinstance(sel, dict):
                raw_id = sel.get("modifier_option_id") or sel.get("option_id") or sel.get("id")
                qty = max(1, int(sel.get("qty") or 1))
            else:
                raw_id = sel
                qty = 1
            if not raw_id:
                continue
            try:
                opt_uuid = uuid.UUID(str(raw_id))
            except (ValueError, TypeError):
                return False, f"Invalid modifier option ID '{raw_id}'", 0, []
            selection_map[opt_uuid] = selection_map.get(opt_uuid, 0) + qty

        # Fetch attached modifier groups for this item
        links = session.execute(
            select(MenuItemModifierGroup)
            .options(
                joinedload(MenuItemModifierGroup.group).joinedload(ModifierGroup.options)
            )
            .filter_by(menu_item_id=menu_item_id)
        ).unique().scalars().all()
        
        print(f"[DEBUG ENGINE] menu_item_id={menu_item_id} links={links}")

        attached_groups = [link.group for link in links if link.group and link.group.active]

        valid_options_by_id: Dict[uuid.UUID, Tuple[ModifierOption, ModifierGroup]] = {}
        group_selections_count: Dict[uuid.UUID, int] = {grp.id: 0 for grp in attached_groups}

        for grp in attached_groups:
            # Tenant isolation check on the group
            if grp.tenant_id and grp.tenant_id != t_id:
                raise TenantIsolationViolationError(
                    f"ModifierGroup {grp.id} belongs to another tenant"
                )
            for opt in grp.options:
                if not opt.active:
                    continue
                if opt.tenant_id and opt.tenant_id != t_id:
                    raise TenantIsolationViolationError(
                        f"ModifierOption {opt.id} belongs to another tenant"
                    )
                valid_options_by_id[opt.id] = (opt, grp)

        # Check for unattached or unknown options
        for opt_id, qty in selection_map.items():
            if opt_id not in valid_options_by_id:
                return False, f"Modifier option '{opt_id}' is not valid for this menu item", 0, []
            opt, grp = valid_options_by_id[opt_id]
            group_selections_count[grp.id] = group_selections_count.get(grp.id, 0) + qty

        # Check group constraints
        for grp in attached_groups:
            count = group_selections_count.get(grp.id, 0)
            if grp.is_required and count == 0:
                return False, f"Modifier group '{grp.name}' is required (minimum {grp.min_selection} selection)", 0, []
            if count < grp.min_selection:
                return False, f"Modifier group '{grp.name}' requires at least {grp.min_selection} selection(s), got {count}", 0, []
            if grp.max_selection > 0 and count > grp.max_selection:
                return False, f"Modifier group '{grp.name}' allows at most {grp.max_selection} selection(s), got {count}", 0, []

        # Build authoritative validated records and calculate upcharge
        total_upcharge = 0
        validated_records = []

        for opt_id, qty in selection_map.items():
            opt, grp = valid_options_by_id[opt_id]
            authoritative_price = int(opt.price or 0)
            total_upcharge += authoritative_price * qty
            validated_records.append({
                "option_id": opt.id,
                "name": opt.name,
                "unit_price": authoritative_price,
                "qty": qty,
                "group_id": grp.id,
                "group_name": grp.name,
            })

        return True, None, total_upcharge, validated_records
