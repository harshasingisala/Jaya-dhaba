"""
Voice POS Parser — Phase 4

Parses natural-language speech transcripts from the Web Speech API
into structured cart operations.

Example inputs:
  "Add 2 butter chicken and 1 garlic naan"
  "Remove dal makhani"
  "3 chicken biryani with extra raita"
  "Clear the order"
  "Apply 10% discount"

Returns structured JSON:
  {
    "operations": [
      {"action": "add", "item_name": "butter chicken", "quantity": 2, "notes": ""},
      {"action": "add", "item_name": "garlic naan", "quantity": 1, "notes": ""},
    ]
  }
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Optional

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Number word map
# ---------------------------------------------------------------------------
_WORD_TO_NUM = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "a": 1, "an": 1, "half": 1,
}


@dataclass
class CartOperation:
    action: str  # "add", "remove", "clear", "discount", "note"
    item_name: str = ""
    quantity: int = 1
    notes: str = ""
    discount_value: float = 0.0
    discount_type: str = ""  # "percent" | "flat"


def _normalize_text(text: str) -> str:
    text = text.lower().strip()
    # Normalize number words
    for word, num in _WORD_TO_NUM.items():
        text = re.sub(rf"\b{word}\b", str(num), text)
    return text


def _parse_quantity(token: str) -> int:
    try:
        return max(1, int(token))
    except (ValueError, TypeError):
        return 1


def parse_voice_transcript(transcript: str) -> list[CartOperation]:
    """
    Main entry point. Parses a voice transcript into a list of CartOperations.
    """
    text = _normalize_text(transcript)
    operations: list[CartOperation] = []

    # --- Clear order ---
    if re.search(r"\b(clear|reset|new order|start over|cancel order)\b", text):
        operations.append(CartOperation(action="clear"))
        return operations

    # --- Discount ---
    discount_match = re.search(
        r"(apply|add|give)?\s*(\d+(?:\.\d+)?)\s*(percent|%|rs|rupees?|flat)\s*(?:discount|off)?",
        text,
    )
    if discount_match:
        value = float(discount_match.group(2))
        dtype = "percent" if discount_match.group(3) in ("percent", "%") else "flat"
        operations.append(CartOperation(action="discount", discount_value=value, discount_type=dtype))
        # Continue parsing for items too

    # --- Remove items ---
    remove_matches = re.finditer(
        r"(?:remove|cancel|delete|take off|drop)\s+(?:(\d+)\s+)?([\w\s]+?)(?=\band\b|\bremove\b|\bcancel\b|\badd\b|$)",
        text,
    )
    for m in remove_matches:
        qty = _parse_quantity(m.group(1))
        item_name = m.group(2).strip().rstrip(",.")
        if item_name:
            operations.append(CartOperation(action="remove", item_name=item_name, quantity=qty))

    # --- Add items ---
    # Pattern: [qty] <item> [with/without <modifier>]
    add_pattern = re.finditer(
        r"(?:add\s+)?(?:(\d+)\s+)?([\w\s]{3,40?}?)(?:\s+with\s+([\w\s]+?))?(?=\band\b|\badd\b|\bremove\b|$|,)",
        text,
    )

    # Simpler fallback: split on "and" and parse each clause
    # Remove leading action words
    cleaned = re.sub(r"^\s*(please\s+)?(add|order|i want|give me|bring)\s+", "", text)
    # Also strip discount clauses already matched
    if discount_match:
        cleaned = cleaned[:discount_match.start()] + cleaned[discount_match.end():]

    clauses = re.split(r"\band\b", cleaned)
    for clause in clauses:
        clause = clause.strip().strip(",.")
        if not clause or len(clause) < 3:
            continue

        # Skip if this matches a remove pattern
        if re.search(r"\b(remove|cancel|delete|take off|drop)\b", clause):
            continue

        # Extract optional quantity prefix
        qty_match = re.match(r"^(\d+)\s+(.+)$", clause)
        if qty_match:
            qty = int(qty_match.group(1))
            item_part = qty_match.group(2).strip()
        else:
            qty = 1
            item_part = clause

        # Extract notes (with/without/extra)
        notes = ""
        notes_match = re.search(r"\b(with|without|extra|no|less)\s+([\w\s]+)", item_part)
        if notes_match:
            notes = notes_match.group(0).strip()
            item_part = item_part[:notes_match.start()].strip()

        item_name = item_part.strip().rstrip(",.")

        # Skip known action/filler words
        skip_words = {"please", "order", "me", "i", "want", "the", "some", "get", ""}
        if item_name.lower() in skip_words or len(item_name) < 2:
            continue

        operations.append(CartOperation(
            action="add",
            item_name=item_name,
            quantity=qty,
            notes=notes,
        ))

    # Deduplicate remove/add conflicts
    removed_names = {op.item_name for op in operations if op.action == "remove"}
    operations = [
        op for op in operations
        if not (op.action == "add" and op.item_name in removed_names)
    ]

    if not operations:
        logger.warning("Voice parser: no operations extracted from: '%s'", transcript)

    return operations


def fuzzy_match_menu_item(item_name: str, menu_items: list[dict]) -> Optional[dict]:
    """
    Find the best menu item match for a spoken item name.
    Uses case-insensitive substring matching with length-normalized scoring.
    """
    item_lower = item_name.lower().strip()
    best_match = None
    best_score = 0.0

    for mi in menu_items:
        name = mi.get("name", "").lower()
        if item_lower == name:
            return mi  # exact match

        # Count matching characters
        if item_lower in name or name in item_lower:
            overlap = len(item_lower) if item_lower in name else len(name)
            score = overlap / max(len(item_lower), len(name))
            if score > best_score:
                best_score = score
                best_match = mi

    return best_match if best_score > 0.5 else None
