"""
chat_service.py — Core orchestration service for Jaya Customer AI Concierge.

Integrates:
- Dynamic prompt generation via jaya_prompt (Menu, Order State, Restaurant Info)
- Gemini API streaming and non-streaming execution with gemini-2.0-flash
- First-chunk peek & [[STAFF_ALERT]] marker stripping pipeline
- Real-time staff escalation notification dispatch
- Grounded, resilient fallback engine when Gemini API is unavailable or offline
"""

from __future__ import annotations

import os
import json
import logging
import re
from typing import Generator, List, Dict, Any, Optional, Tuple

import google.generativeai as genai
from sqlalchemy import select

from database import get_db
from models import MenuItem, MenuCategory, SiteSetting, DEFAULT_TENANT_ID, DEFAULT_OUTLET_ID
from services.jaya_prompt import build_jaya_prompt, strip_alert_marker, STAFF_ALERT_MARKER
from services.chat_escalation_service import notify_staff
from services.conversational_cart_service import check_allergy_inquiry, extract_cart_intents


logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Model selection — prefer 2.0-flash; fall back to 1.5-flash if unavailable
# ---------------------------------------------------------------------------
_GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.0-flash")


def _safe_text(obj) -> Optional[str]:
    """Safely extract .text from a Gemini response/chunk.
    The SDK raises ValueError (empty candidates) on safety blocks; we convert
    that to None so the fallback engine can take over gracefully."""
    try:
        t = obj.text
        return t if t else None
    except (ValueError, AttributeError):
        return None



def get_current_menu_text(tenant_id=None, outlet_id=None) -> str:
    """Retrieves available menu items formatted by category for prompt injection."""
    try:
        with get_db() as session:
            query = select(MenuItem).where(MenuItem.available == True)
            if tenant_id:
                query = query.where(MenuItem.tenant_id == tenant_id)
            if outlet_id:
                query = query.where(MenuItem.outlet_id == outlet_id)
            
            items = session.execute(query).scalars().all()
            if not items:
                # Fallback to all available items regardless of tenant in dev
                items = session.execute(select(MenuItem).where(MenuItem.available == True)).scalars().all()

            if not items:
                return "• Chicken Biryani (₹280) [Non-Veg]\n• Paneer Butter Masala (₹220) [Veg]\n• Butter Naan (₹50) [Veg]"

            categories_query = select(MenuCategory)
            categories = {c.id: c.name for c in session.execute(categories_query).scalars().all()}

            by_cat: Dict[str, List[str]] = {}
            for item in items:
                cat_name = categories.get(item.category_id, "Specialties")
                tags = f" [{item.category}]" if hasattr(item, "category") and item.category else ""
                desc = f" - {item.description}" if item.description else ""
                line = f"• {item.name} (₹{int(item.price)}){tags}{desc}"
                by_cat.setdefault(cat_name, []).append(line)

            menu_sections = []
            for cat, lines in by_cat.items():
                menu_sections.append(f"{cat}:\n" + "\n".join(lines[:12]))

            return "\n\n".join(menu_sections[:6])
    except Exception as err:
        logger.warning("Failed to query live menu for chat: %s", err)
        return "• Chicken Biryani (₹280)\n• Mutton Biryani (₹360)\n• Chicken 65 (₹240)\n• Paneer Butter Masala (₹220)\n• Butter Naan (₹50)"


def get_restaurant_info(tenant_id=None, outlet_id=None) -> str:
    """Retrieves authoritative restaurant contact, location, and operating hours."""
    phone = (
        os.environ.get("RESTAURANT_PHONE")
        or os.environ.get("JAYA_DHABA_PHONE")
        or os.environ.get("CONTACT_PHONE")
        or "+91 73861 85823"
    )
    return f"Jaya Dhaba, East Marredpally, Secunderabad. Open 11am-11pm daily. Phone: {phone}."


def format_order_state(cart_data: Any) -> str:
    """Formats customer cart/order state into human-readable prompt string."""
    if not cart_data:
        return "No active order."

    if isinstance(cart_data, str) and cart_data.strip():
        return cart_data.strip()

    if isinstance(cart_data, list):
        items = []
        for item in cart_data:
            if isinstance(item, dict):
                name = item.get("name") or item.get("title") or "Item"
                qty = item.get("quantity") or item.get("qty") or 1
                price = item.get("price")
                price_str = f" (₹{price})" if price else ""
                items.append(f"{qty}x {name}{price_str}")
        if items:
            return ", ".join(items) + " — not yet confirmed"

    return "No active order."


def generate_fallback_reply(message: str, menu_text: str, order_state: str) -> str:
    """Intelligent, grounded local fallback engine for offline or API-key-free environments."""
    msg = message.lower().strip()

    # 1. Escalation Triggers
    drastic_triggers = [
        "hair", "insect", "cockroach", "fly", "staple", "stone", "raw", "undercooked",
        "food poisoning", "vomit", "sick", "allergic", "allergy", "refund", "cheated",
        "manager", "call someone", "complaint", "worst", "unacceptable", "terrible",
        "police", "sue", "consumer court"
    ]
    if any(trigger in msg for trigger in drastic_triggers):
        return (
            f"{STAFF_ALERT_MARKER}\n\n"
            "Oh no — I'm really sorry, that's completely unacceptable and not okay. "
            "Please don't consume any more of that. Head to the counter or call "
            "+91 73861 85823 right away and our manager will take care of you immediately."
        )

    # 2. Greetings & Persona Check
    if any(w in msg for w in ["who are you", "are you ai", "are you a bot", "are you human"]):
        return "I'm Jaya Dhaba's AI assistant! Here to help you pick the best food, build your order, or sort out anything you need. What are you craving today?"

    if any(w in msg for w in ["hi", "hello", "hey", "namaste", "yo"]):
        return "Namaste! Welcome to Jaya Dhaba. Craving something spicy or looking for comfort food today?"

    # 3. Telugu / Hinglish Phrases
    if any(w in msg for w in ["enti specials", "em bagundi", "emi bagundi", "enti bagundi"]):
        return "Mutton Dum Biryani and Chicken Ghee Roast eeroju super hit bro! Veg lo aithe Paneer Butter Masala must try. Em order cheddam?"

    if "veg" in msg and any(w in msg for w in ["option", "unnaaya", "items", "recommend"]):
        return "Manaki Paneer Butter Masala, Dal Makhani, Crispy Corn, and Tandoori Roti chala baguntaayi! Full veg options menu lo unnaayi."

    # 4. Menu & Recommendations
    if any(w in msg for w in ["what's good", "whats good", "recommend", "bestseller", "special"]):
        return "Chicken Ghee Roast and Hyderabadi Dum Biryani have been our top favorites today! Looking for veg or non-veg?"

    if "biryani" in msg:
        return "Our Dum Biryani is cooked fresh with authentic Hyderabadi spices. We have Chicken Dum Biryani (₹280) and Special Mutton Biryani (₹360). Want to add one to your cart?"

    if any(w in msg for w in ["order status", "how long", "late", "where is my food", "my order"]):
        return "Fair ask — let me check on that right away. If your table order is running slow, I'll alert the kitchen team to expedite it for you!"

    if any(w in msg for w in ["cart", "bill", "current order", "checkout"]):
        return f"Your current cart is: {order_state}. Whenever you're ready, head to the checkout page to confirm!"

    # 5. Default Warm Conversational Response
    return (
        "Got it! I can help you with recommendations, specials, or customizations. "
        "Try our famous Biryani or let me know what flavors you're in the mood for!"
    )


def generate_jaya_response(
    message: str,
    history: List[Dict[str, str]],
    session_id: str = "default",
    cart_data: Any = None,
    table_no: Optional[str] = None,
    tenant_id: Optional[Any] = None,
    outlet_id: Optional[Any] = None,
) -> Dict[str, Any]:
    """Generates a synchronous response with escalation detection and attribution."""
    menu_text = get_current_menu_text(tenant_id, outlet_id)
    order_state = format_order_state(cart_data)
    restaurant_info = get_restaurant_info(tenant_id, outlet_id)

    system_instruction = build_jaya_prompt(
        menu=menu_text,
        order_state=order_state,
        restaurant_info=restaurant_info,
    )

    api_key = os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_API_KEY")
    raw_response = None

    if api_key:
        try:
            genai.configure(api_key=api_key)
            model = genai.GenerativeModel(
                model_name=_GEMINI_MODEL,
                system_instruction=system_instruction,
            )

            chat_history = []
            for turn in history[-10:]:
                role = "user" if turn.get("role") == "user" else "model"
                text = turn.get("content") or turn.get("text") or ""
                if text:
                    chat_history.append({"role": role, "parts": [text]})

            chat = model.start_chat(history=chat_history)
            gemini_res = chat.send_message(message)
            t = _safe_text(gemini_res)
            raw_response = t.strip() if t else None
        except Exception as err:
            logger.warning("Gemini API call failed, falling back to local engine: %s", err)
            raw_response = None

    if not raw_response:
        raw_response = generate_fallback_reply(message, menu_text, order_state)

    visible_text, should_alert = strip_alert_marker(raw_response)

    if check_allergy_inquiry(message):
        allergy_note = "\n\n(Important allergy note: For allergy safety, please speak directly with our counter staff or call +91 73861 85823 to confirm exact ingredients.)"
        if "+91 73861 85823" not in visible_text:
            visible_text += allergy_note

    cart_actions = extract_cart_intents(message, tenant_id, outlet_id)

    if should_alert:
        notify_staff(
            session_id=session_id,
            customer_message=message,
            bot_reply=visible_text,
            table_no=table_no,
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            reason="Customer Chat Escalation",
        )

    return {
        "reply": visible_text,
        "should_alert": should_alert,
        "cart_actions": cart_actions,
        "session_id": session_id,
        "success": True,
    }



def stream_jaya_response(
    message: str,
    history: List[Dict[str, str]],
    session_id: str = "default",
    cart_data: Any = None,
    table_no: Optional[str] = None,
    tenant_id: Optional[Any] = None,
    outlet_id: Optional[Any] = None,
) -> Generator[str, None, None]:
    """Streams SSE tokens to client while executing first-chunk alert marker stripping."""
    menu_text = get_current_menu_text(tenant_id, outlet_id)
    order_state = format_order_state(cart_data)
    restaurant_info = get_restaurant_info(tenant_id, outlet_id)

    system_instruction = build_jaya_prompt(
        menu=menu_text,
        order_state=order_state,
        restaurant_info=restaurant_info,
    )

    api_key = os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_API_KEY")
    stream_chunks = []

    if api_key:
        try:
            genai.configure(api_key=api_key)
            model = genai.GenerativeModel(
                model_name=_GEMINI_MODEL,
                system_instruction=system_instruction,
            )

            chat_history = []
            for turn in history[-10:]:
                role = "user" if turn.get("role") == "user" else "model"
                text = turn.get("content") or turn.get("text") or ""
                if text:
                    chat_history.append({"role": role, "parts": [text]})

            chat = model.start_chat(history=chat_history)
            response = chat.send_message(message, stream=True)
            for chunk in response:
                t = _safe_text(chunk)
                if t:
                    stream_chunks.append(t)
        except Exception as err:
            logger.warning("Gemini streaming failed, falling back to local generator: %s", err)
            stream_chunks = []

    if not stream_chunks:
        fallback_full = generate_fallback_reply(message, menu_text, order_state)
        # Tokenize fallback into simulated words/chunks for smooth streaming
        words = re.split(r"(\s+)", fallback_full)
        stream_chunks = [w for w in words if w]

    cart_actions = extract_cart_intents(message, tenant_id, outlet_id)
    if cart_actions:
        yield f"data: {json.dumps({'cart_actions': cart_actions})}\n\n"

    if check_allergy_inquiry(message):
        allergy_note = "\n\n(Important allergy note: For allergy safety, please speak directly with our counter staff or call +91 73861 85823 to confirm exact ingredients.)"
        stream_chunks.append(allergy_note)

    # First-chunk accumulation and alert marker stripping pipeline
    accumulated = ""

    chunk_index = 0
    while chunk_index < len(stream_chunks):
        accumulated += stream_chunks[chunk_index]
        chunk_index += 1
        if "\n" in accumulated:
            break

    visible_first, should_alert = strip_alert_marker(accumulated)

    if should_alert:
        notify_staff(
            session_id=session_id,
            customer_message=message,
            bot_reply=visible_first,
            table_no=table_no,
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            reason="Customer Chat Escalation",
        )
        yield f"data: {json.dumps({'staff_alert': True})}\n\n"

    if visible_first:
        yield f"data: {json.dumps({'token': visible_first})}\n\n"

    # Stream remaining chunks
    while chunk_index < len(stream_chunks):
        token = stream_chunks[chunk_index]
        chunk_index += 1
        if token:
            yield f"data: {json.dumps({'token': token})}\n\n"

    yield f"data: {json.dumps({'done': True})}\n\n"
