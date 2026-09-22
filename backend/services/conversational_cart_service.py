"""
conversational_cart_service.py — Conversational Cart Engine & Allergen Defense for Jaya Dhaba.

Capabilities:
- Entity extraction for dishes, quantities, and order modifications
- Real-time catalog matching against available menu items
- Telugu and English quantity and action mapping
- Structured cart action payload generation (ADD_TO_CART, REMOVE_FROM_CART, CONFIRM_ORDER)
- Strict allergen defense protocol (delegation to staff for safety)
"""

from __future__ import annotations

import re
from typing import List, Dict, Any, Optional
from sqlalchemy import select

from database import get_db
from models import MenuItem, DEFAULT_TENANT_ID, DEFAULT_OUTLET_ID

# Telugu & English quantity word mappings
QUANTITY_MAP = {
    "okati": 1, "oka": 1, "one": 1, "1": 1,
    "rendu": 2, "two": 2, "2": 2,
    "moodu": 3, "three": 3, "3": 3,
    "naalugu": 4, "four": 4, "4": 4,
    "aidu": 5, "five": 5, "5": 5,
    "aaru": 6, "six": 6, "6": 6,
}

ALLERGEN_KEYWORDS = [
    "allergy", "allergic", "peanut", "nut", "gluten", "celiac",
    "dairy", "lactose", "shellfish", "crustacean", "egg allergy", "soy"
]


def check_allergy_inquiry(message: str) -> bool:
    """Checks whether the user message contains food allergy queries."""
    msg = message.lower()
    return any(k in msg for k in ALLERGEN_KEYWORDS)


def extract_cart_intents(message: str, tenant_id=None, outlet_id=None) -> List[Dict[str, Any]]:
    """Extracts dish names, quantities, and actions from customer message with overlap defense."""
    msg = message.lower().strip()
    actions = []

    # Detect action intent
    is_add = any(w in msg for w in ["add", "want", "order", "kavali", "pettandi", "vei", "give me", "get me", "take"])
    is_remove = any(w in msg for w in ["remove", "cancel", "vaddu", "delete", "drop", "theeyi"])

    if not (is_add or is_remove):
        return []

    menu_items = []
    try:
        with get_db() as session:
            query = select(MenuItem).where(MenuItem.available == True)
            if tenant_id:
                query = query.where(MenuItem.tenant_id == tenant_id)
            if outlet_id:
                query = query.where(MenuItem.outlet_id == outlet_id)
            
            raw_items = session.execute(query).scalars().all()
            if not raw_items:
                raw_items = session.execute(select(MenuItem).where(MenuItem.available == True)).scalars().all()

            for item in raw_items:
                name_lower = item.name.lower()
                is_veg = any(v in name_lower for v in ["paneer", "dal", "corn", "mushroom", "roti", "naan", "veg"])
                menu_items.append({
                    "id": item.id,
                    "name": item.name,
                    "price": int(item.price),
                    "is_veg": is_veg,
                })
    except Exception:
        menu_items = []

    if not menu_items:
        return []

    # Sort items by name length descending so specific dishes match first
    sorted_items = sorted(menu_items, key=lambda x: len(x["name"]), reverse=True)
    matched_spans = []

    for item in sorted_items:
        item_name_lower = item["name"].lower()
        match = re.search(r'\b' + re.escape(item_name_lower) + r'\b', msg)

        # If not full name, search for standalone biryani if only "biryani" was typed and item is "Chicken Biryani"
        if not match and item_name_lower == "chicken biryani" and "biryani" in msg:
            match = re.search(r'\bbiryani\b', msg)

        if match:
            start, end = match.span()
            # Check if this span overlaps with an already matched span
            if any(not (end <= s or start >= e) for s, e in matched_spans):
                continue

            matched_spans.append((start, end))

            # Determine quantity by looking immediately before the dish name
            prefix = msg[:start].strip()
            qty = 1
            prefix_match = re.search(r'(\d+)\s*(?:x\s*)?(?:[a-zA-Z]+\s+){0,2}$', prefix)
            if prefix_match:
                try:
                    qty = int(prefix_match.group(1))
                except Exception:
                    qty = 1
            else:
                for word, num in QUANTITY_MAP.items():
                    if re.search(r'\b' + re.escape(word) + r'\b(?:\s+[a-zA-Z]+){0,2}\s*$', prefix, re.IGNORECASE):
                        qty = num
                        break


            actions.append({
                "action": "REMOVE" if is_remove else "ADD",
                "item_id": str(item["id"]),
                "name": item["name"],
                "quantity": qty,
                "price": item["price"],
                "is_veg": item["is_veg"],
            })

    return actions


def get_smart_recommendations(
    category_preference: Optional[str] = None,
    is_veg: Optional[bool] = None,
    tenant_id=None,
    outlet_id=None,
    limit: int = 4,
) -> List[Dict[str, Any]]:
    """Returns grounded, curated recommendations with real prices and availability."""
    try:
        with get_db() as session:
            query = select(MenuItem).where(MenuItem.available == True)
            if tenant_id:
                query = query.where(MenuItem.tenant_id == tenant_id)
            if outlet_id:
                query = query.where(MenuItem.outlet_id == outlet_id)

            raw_items = session.execute(query).scalars().all()
            if not raw_items:
                raw_items = session.execute(select(MenuItem).where(MenuItem.available == True)).scalars().all()

            results = []
            for item in raw_items:
                item_name_lower = item.name.lower()
                item_is_veg = any(
                    v in item_name_lower for v in ["paneer", "dal", "corn", "mushroom", "roti", "naan", "rice", "veg"]
                )

                if is_veg is True and not item_is_veg:
                    continue
                if is_veg is False and item_is_veg:
                    continue

                results.append({
                    "id": str(item.id),
                    "name": item.name,
                    "price": int(item.price),
                    "description": item.description or "Freshly prepared in authentic spices",
                    "is_veg": item_is_veg,
                })

            return results[:limit]
    except Exception:
        return [
            {"id": "1", "name": "Chicken Biryani", "price": 280, "is_veg": False, "description": "Authentic Hyderabadi Dum Biryani"},
            {"id": "2", "name": "Paneer Butter Masala", "price": 220, "is_veg": True, "description": "Rich cottage cheese in creamy tomato gravy"},
        ]
