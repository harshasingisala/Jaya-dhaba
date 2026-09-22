"""
jaya_prompt.py — top-level re-export for Jaya Dhaba's Gemini-powered chatbot, "Jaya."
"""

from __future__ import annotations
import sys
from pathlib import Path

# Add backend and backend/services to sys.path if not present
backend_dir = Path(__file__).resolve().parent / "backend"
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from backend.services.jaya_prompt import (
    JAYA_SYSTEM_PROMPT_TEMPLATE,
    STAFF_ALERT_MARKER,
    build_jaya_prompt,
    strip_alert_marker,
)

__all__ = [
    "JAYA_SYSTEM_PROMPT_TEMPLATE",
    "STAFF_ALERT_MARKER",
    "build_jaya_prompt",
    "strip_alert_marker",
]
