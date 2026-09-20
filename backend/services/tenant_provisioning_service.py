"""
Tenant Provisioning & Automated Onboarding Service.
Instantly bootstraps multi-brand tenants, outlets, stations, starter menus, and sandbox demo environments.
"""

from __future__ import annotations

import logging
import uuid
from decimal import Decimal
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy import select, and_
from sqlalchemy.orm import Session

from models import (
    Tenant,
    RestaurantGroup,
    Brand,
    Outlet,
    KitchenStation,
    MenuCategory,
    MenuItem,
    RestaurantTable,
    Floor,
    Section,
)
from services.saas_entitlement_service import SaaSEntitlementService

logger = logging.getLogger(__name__)

STARTER_PRESETS = {
    "dhaba": {
        "stations": [
            {"name": "Tandoor", "type": "COOK"},
            {"name": "Curry & Gravy", "type": "COOK"},
            {"name": "Biryani & Rice", "type": "COOK"},
            {"name": "Pantry & Beverages", "type": "BEV"},
            {"name": "Expediter / Dispatch", "type": "EXPEDITE"},
        ],
        "categories": ["Starters & Kebabs", "Tandoori Breads", "Main Course Curries", "Biryanis & Rice", "Beverages & Desserts"],
        "sample_dishes": [
            {"name": "Butter Chicken", "price": 420.00, "category": "Main Course Curries"},
            {"name": "Dal Makhani", "price": 280.00, "category": "Main Course Curries"},
            {"name": "Butter Naan", "price": 60.00, "category": "Tandoori Breads"},
            {"name": "Tandoori Chicken Full", "price": 480.00, "category": "Starters & Kebabs"},
            {"name": "Dum Biryani", "price": 350.00, "category": "Biryanis & Rice"},
        ],
    },
    "qsr": {
        "stations": [
            {"name": "Fryer", "type": "COOK"},
            {"name": "Grill / Burger", "type": "COOK"},
            {"name": "Drinks & Desserts", "type": "BEV"},
            {"name": "Assembly & Bagging", "type": "EXPEDITE"},
        ],
        "categories": ["Burgers & Wraps", "Sides & Fries", "Beverages", "Combos"],
        "sample_dishes": [
            {"name": "Crispy Chicken Burger", "price": 180.00, "category": "Burgers & Wraps"},
            {"name": "Peri Peri Fries", "price": 110.00, "category": "Sides & Fries"},
            {"name": "Cold Coffee", "price": 90.00, "category": "Beverages"},
        ],
    },
}


class TenantProvisioningService:
    """Production service for one-click tenant creation, onboarding, and sandbox seeding."""

    @staticmethod
    def provision_new_tenant(
        session: Session,
        tenant_name: str,
        subdomain: str,
        admin_email: str,
        template_type: str = "dhaba",
        plan_tier: str = "starter",
    ) -> Dict[str, Any]:
        """
        One-click atomic tenant provisioning:
        1. Tenant, RestaurantGroup, Brand, Outlet
        2. Kitchen Stations
        3. Floor, Section, Default Tables
        4. Preset Menu Categories & Sample Items
        5. SaaS Subscription tier setup
        """
        # 1. Create Tenant
        tenant_id = uuid.uuid4()
        tenant = Tenant(
            id=tenant_id,
            name=tenant_name,
            subdomain=subdomain.lower().strip(),
            status="active",
        )
        session.add(tenant)

        # 2. Create Restaurant Group & Brand
        group = RestaurantGroup(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            name=f"{tenant_name} Group",
        )
        session.add(group)

        brand = Brand(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            group_id=group.id,
            name=tenant_name,
        )
        session.add(brand)

        # 3. Create Primary Outlet
        outlet_id = uuid.uuid4()
        outlet = Outlet(
            id=outlet_id,
            tenant_id=tenant_id,
            group_id=group.id,
            brand_id=brand.id,
            name=f"{tenant_name} - Main Branch",
            code=f"{subdomain.upper()[:4]}-01",
            status="active",
        )
        session.add(outlet)

        # 4. Create Floor, Section, and Tables
        floor = Floor(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            name="Ground Floor",
            floor_number=1,
            is_active=True,
        )
        session.add(floor)

        section = Section(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            floor_id=floor.id,
            name="Main Dining Area",
            is_active=True,
        )
        session.add(section)

        for table_num in range(1, 11):
            tbl = RestaurantTable(
                id=uuid.uuid4(),
                tenant_id=tenant_id,
                outlet_id=outlet_id,
                section_id=section.id,
                label=f"T-{table_num}",
                qr_token=f"qr_{subdomain}_t{table_num}_{uuid.uuid4().hex[:8]}",
                capacity=4,
                status="available",
            )
            session.add(tbl)

        # 5. Create Preset Kitchen Stations
        preset = STARTER_PRESETS.get(template_type, STARTER_PRESETS["dhaba"])
        station_map = {}
        for idx, st in enumerate(preset["stations"]):
            station = KitchenStation(
                id=uuid.uuid4(),
                tenant_id=tenant_id,
                outlet_id=outlet_id,
                name=st["name"],
                display_order=idx + 1,
                is_active=True,
            )
            session.add(station)
            station_map[st["name"]] = station.id

        # 6. Create Preset Categories and Dishes
        cat_map = {}
        for idx, cat_name in enumerate(preset["categories"]):
            cat = MenuCategory(
                id=uuid.uuid4(),
                tenant_id=tenant_id,
                name=cat_name,
                display_order=idx + 1,
                is_active=True,
            )
            session.add(cat)
            cat_map[cat_name] = cat.id

        for dish in preset["sample_dishes"]:
            cat_id = cat_map.get(dish["category"])
            item = MenuItem(
                id=uuid.uuid4(),
                tenant_id=tenant_id,
                category_id=cat_id,
                name=dish["name"],
                price=dish["price"],
                is_available=True,
            )
            session.add(item)

        # 7. Setup Subscription
        SaaSEntitlementService.create_or_update_subscription(
            session=session,
            tenant_id=tenant_id,
            tier_code=plan_tier,
            trial_days=14,  # 14-day free trial
        )

        session.flush()

        return {
            "tenant_id": str(tenant_id),
            "tenant_name": tenant_name,
            "subdomain": subdomain,
            "outlet_id": str(outlet_id),
            "template_type": template_type,
            "plan_tier": plan_tier,
            "status": "provisioned",
        }
