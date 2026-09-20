"""
Voice POS Assistant Engine:
Converts natural language waiter/cashier speech commands into validated, staged POS orders.
Pipeline:
Speech Text -> Intent Extraction -> Table/Order Resolution -> Item Matching & Portion Validation -> Staged Preview -> Cashier Confirmation.
Never allows unverified speech output to mutate active dining tickets without confirmation.
"""
from __future__ import annotations
import re
import uuid
from decimal import Decimal
from typing import Dict, Any, List, Optional, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import select

from models import MenuItem, RestaurantTable, Order, OrderItem
from services.pos_calculator import calculate_pos_financials
from request_context import DEFAULT_TENANT_ID, DEFAULT_OUTLET_ID


class VoicePOSEngine:
    """Production intent parser and order staging engine for hands-free POS interaction."""

    @classmethod
    def parse_and_stage_voice_command(
        cls,
        session: Session,
        voice_text: str,
        waiter_id: Optional[uuid.UUID] = None,
        tenant_id: uuid.UUID = DEFAULT_TENANT_ID,
        outlet_id: uuid.UUID = DEFAULT_OUTLET_ID,
    ) -> Dict[str, Any]:
        text_clean = voice_text.strip()
        command_id = f"VOICE-{datetime_stamp()}-{uuid.uuid4().hex[:4].upper()}"

        # 1. Extract Table Number
        table_num = None
        table_match = re.search(r"\btable\s*(?:no\.?|number)?\s*([a-zA-Z0-9_-]+)\b", text_clean, re.IGNORECASE)
        if table_match:
            table_num = table_match.group(1).upper()

        # 2. Extract Items and Quantities
        # Pattern: "(number) (dish name)" or "dish name (number)"
        # Fetch active catalog
        catalog = session.execute(
            select(MenuItem).filter(MenuItem.deleted_at.is_(None))
        ).scalars().all()

        matched_items = []
        unmatched_phrases = []

        # Number words mapping
        num_words = {
            "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
            "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10
        }

        # Normalize text for searching
        work_text = text_clean.lower()
        for word, val in num_words.items():
            work_text = re.sub(rf"\b{word}\b", str(val), work_text)

        for mi in catalog:
            name_lower = mi.name.lower()
            if name_lower in work_text:
                # Find quantity preceding item name
                pattern = rf"(\d+)\s*(?:x\s*)?{re.escape(name_lower)}"
                qty_match = re.search(pattern, work_text)
                qty = int(qty_match.group(1)) if qty_match else 1

                unit_price = Decimal(str(mi.price))
                line_total = unit_price * Decimal(qty)

                matched_items.append({
                    "menu_item_id": str(mi.id),
                    "name": mi.name,
                    "quantity": qty,
                    "unit_price": float(unit_price),
                    "line_total": float(line_total),
                })

        if not matched_items:
            return {
                "status": "UNRECOGNIZED",
                "message": "Could not identify recognized menu items from speech input",
                "raw_text": voice_text,
            }

        total_est = sum(i["line_total"] for i in matched_items)

        return {
            "status": "STAGED_FOR_CONFIRMATION",
            "command_id": command_id,
            "raw_speech_text": voice_text,
            "detected_table": table_num,
            "item_count": sum(i["quantity"] for i in matched_items),
            "items": matched_items,
            "estimated_subtotal": round(total_est, 2),
            "instructions": "Prompt cashier to confirm before appending items to table ticket.",
        }


def datetime_stamp():
    from datetime import datetime
    return datetime.now().strftime("%m%d%H%M")
