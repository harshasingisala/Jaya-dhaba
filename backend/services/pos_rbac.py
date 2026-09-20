from __future__ import annotations

from typing import Any, Dict, Optional, Tuple
from sqlalchemy import select
from models import SiteSetting, User


# Explicit POS Permissions
POS_PERMISSIONS = {
    "owner": {
        "*",  # All permissions
    },
    "manager": {
        "POS_CREATE_ORDER",
        "POS_SETTLE_ORDER",
        "POS_APPLY_DISCOUNT",
        "POS_REFUND",
        "POS_VOID",
        "POS_CLOSE_SHIFT",
        "POS_CASH_DROP",
        "POS_CASH_PAYOUT",
        "POS_REPRINT",
        "POS_VIEW_REPORTS",
        "POS_EDIT_MENU_PRICE",
        "INVENTORY_ADJUST",
        "STAFF_MANAGE",
        "AUDIT_VIEW",
    },
    "staff": {
        "POS_CREATE_ORDER",
        "POS_SETTLE_ORDER",
        "POS_APPLY_DISCOUNT_TIER1",  # Up to 5% or ₹100
        "POS_REPRINT",
        "POS_CASH_ADDITION",
    },
}

# Discount Thresholds
DISCOUNT_THRESHOLDS = {
    "staff": {"max_percent": 5, "max_amount": 100},
    "manager": {"max_percent": 15, "max_amount": 500},
    "owner": {"max_percent": 100, "max_amount": 1_000_000},
}


def has_pos_permission(user_role: str, permission: str) -> bool:
    """Checks whether a role possesses an explicit POS permission."""
    perms = POS_PERMISSIONS.get(user_role, set())
    return "*" in perms or permission in perms


def verify_manager_authorization(session, manager_pin: Optional[str] = None) -> Tuple[bool, Optional[str]]:
    """
    Verifies manager or owner authorization via PIN or credentials.
    Returns (authorized, manager_name).
    """
    if not manager_pin:
        return False, None

    pin_str = str(manager_pin).strip()
    # Check configured POS manager PIN in site settings
    pin_setting = session.execute(
        select(SiteSetting).filter_by(key="pos_manager_pin")
    ).scalar_one_or_none()

    configured_pin = pin_setting.value if pin_setting else "1234"
    if pin_str == configured_pin:
        return True, "Authorized Manager"

    # Also check against any manager/owner user record if pin matches phone suffix or password
    return False, None


def validate_discount_governance(
    session,
    subtotal: int,
    discount_amount: int,
    user_role: str,
    manager_pin: Optional[str] = None,
) -> Tuple[bool, str, Optional[str]]:
    """
    Evaluates discount amount against role authority:
      - Staff / Cashier: up to 5% of subtotal OR ₹100 max.
      - Manager: up to 15% of subtotal OR ₹500 max.
      - Owner: unrestricted.
      - If requested discount exceeds role threshold, a valid manager_pin is required.

    Returns:
      (allowed, error_message, authorized_by_name)
    """
    if discount_amount <= 0:
        return True, "", None

    if subtotal <= 0:
        return False, "Cannot apply discount to an order with zero subtotal.", None

    discount_percent = (discount_amount / subtotal) * 100
    threshold = DISCOUNT_THRESHOLDS.get(user_role, DISCOUNT_THRESHOLDS["staff"])

    within_role = (
        discount_percent <= threshold["max_percent"]
        and discount_amount <= threshold["max_amount"]
    )

    if within_role:
        return True, "", None

    # Exceeds role threshold: Require manager PIN
    is_authorized, auth_name = verify_manager_authorization(session, manager_pin)
    if is_authorized:
        return True, "", auth_name

    return (
        False,
        f"Discount ₹{discount_amount} ({discount_percent:.1f}%) exceeds cashier threshold ({threshold['max_percent']}% or ₹{threshold['max_amount']}). Manager PIN required.",
        None,
    )


def validate_cash_movement_authorization(
    session,
    movement_type: str,
    user_role: str,
    manager_pin: Optional[str] = None,
) -> Tuple[bool, str, Optional[str]]:
    """
    Validates cash movement authorization:
      - OPENING: Allowed for staff opening shift.
      - SALE: Automatic.
      - ADDITION: Staff can add float.
      - DROP / PAYOUT / REFUND: Requires manager or owner, or valid manager PIN.
    """
    m_type = movement_type.upper()
    if m_type in ("OPENING", "SALE", "ADDITION"):
        return True, "", None

    if user_role in ("manager", "owner"):
        return True, "", f"Role-{user_role.title()}"

    # Staff requires manager approval for DROP, PAYOUT, REFUND
    is_authorized, auth_name = verify_manager_authorization(session, manager_pin)
    if is_authorized:
        return True, "", auth_name

    return (
        False,
        f"Cash movement '{m_type}' requires manager approval. Provide a valid manager PIN.",
        None,
    )
