"""
Voice POS API Route — Phase 4

POST /api/pos/voice-parse
  Body: { "transcript": "add 2 butter chicken and 1 garlic naan" }
  Returns: resolved cart operations with matched menu items and prices
"""

from __future__ import annotations

from flask import Blueprint, jsonify, request
from sqlalchemy import select

from db import get_db
from models import MenuItem
from services.voice_parser import parse_voice_transcript, fuzzy_match_menu_item

voice_bp = Blueprint("voice", __name__, url_prefix="/api/pos")


@voice_bp.post("/voice-parse")
def voice_parse():
    """
    Parses a voice transcript into structured cart operations.
    Resolves each item name against the active menu catalog.
    """
    body = request.get_json(silent=True) or {}
    transcript = body.get("transcript", "").strip()
    if not transcript:
        return jsonify({"error": "transcript is required"}), 400

    # Parse the transcript
    operations = parse_voice_transcript(transcript)

    if not operations:
        return jsonify({
            "operations": [],
            "transcript": transcript,
            "message": "No actionable items detected. Please try again.",
        }), 200

    # Resolve item names against menu catalog
    with get_db() as db:
        menu_items = db.execute(
            select(MenuItem).where(MenuItem.available == True, MenuItem.deleted_at == None)
        ).scalars().all()

        menu_list = [
            {"id": str(mi.id), "name": mi.name, "price": mi.price, "image_url": mi.image_url}
            for mi in menu_items
        ]

    resolved_operations = []
    unresolved = []

    for op in operations:
        if op.action in ("clear", "discount"):
            resolved_operations.append({
                "action": op.action,
                "discount_value": op.discount_value,
                "discount_type": op.discount_type,
            })
            continue

        matched = fuzzy_match_menu_item(op.item_name, menu_list)
        if matched:
            resolved_operations.append({
                "action": op.action,
                "item_id": matched["id"],
                "item_name": matched["name"],
                "quantity": op.quantity,
                "unit_price": matched["price"],
                "notes": op.notes,
                "confidence": "matched",
            })
        else:
            unresolved.append({
                "action": op.action,
                "spoken_name": op.item_name,
                "quantity": op.quantity,
                "notes": op.notes,
                "confidence": "unresolved",
            })

    return jsonify({
        "transcript": transcript,
        "operations": resolved_operations,
        "unresolved": unresolved,
    }), 200
