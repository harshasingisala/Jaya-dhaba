"""
Authoritative Unit Conversion Engine for Phase 3B Inventory

Enforces:
- Strict Decimal arithmetic (zero float math)
- Standard SI conversions (kg <-> g, L <-> ml)
- Tenant-specific custom conversions (e.g. box <-> pcs, packet <-> g)
- Explicit error handling for missing/incompatible conversion paths
"""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP, getcontext
import logging
from typing import Optional
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from models import UnitConversion
from request_context import DEFAULT_TENANT_ID

logger = logging.getLogger(__name__)

# Standard exact conversion factors between units in the same physical dimension
# Factor represents how many base units are in 1 of the larger unit
STANDARD_SI_CONVERSIONS: dict[tuple[str, str], Decimal] = {
    # Mass
    ("kg", "g"): Decimal("1000.000"),
    ("g", "kg"): Decimal("0.001"),
    # Volume
    ("l", "ml"): Decimal("1000.000"),
    ("ml", "l"): Decimal("0.001"),
    ("ltr", "ml"): Decimal("1000.000"),
    ("ml", "ltr"): Decimal("0.001"),
    ("liter", "ml"): Decimal("1000.000"),
    ("ml", "liter"): Decimal("0.001"),
}


class InvalidUnitConversionError(ValueError):
    """Raised when no valid or configured conversion exists between units."""
    pass


def normalize_unit(unit: str) -> str:
    if not unit:
        return ""
    u = unit.strip().lower()
    if u in ("ltr", "liter", "litres", "liters"):
        return "l"
    if u in ("grams", "gram"):
        return "g"
    if u in ("kilogram", "kilograms", "kgs"):
        return "kg"
    if u in ("milliliter", "milliliters", "millilitre", "millilitres"):
        return "ml"
    if u in ("pieces", "piece", "pc"):
        return "pcs"
    if u in ("boxes",):
        return "box"
    if u in ("packets", "pkts", "pkt"):
        return "packet"
    if u in ("bottles",):
        return "bottle"
    return u


def convert_quantity(
    session: Optional[Session],
    tenant_id: uuid.UUID | str,
    quantity: Decimal,
    from_unit: str,
    to_unit: str,
) -> Decimal:
    """
    Authoritatively converts `quantity` from `from_unit` to `to_unit`.
    Returns an exact Decimal with 3 decimal places (ROUND_HALF_UP).
    """
    if not isinstance(quantity, Decimal):
        quantity = Decimal(str(quantity))

    src = normalize_unit(from_unit)
    dst = normalize_unit(to_unit)

    if src == dst:
        return quantity.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)

    # 1. Check standard SI conversions
    if (src, dst) in STANDARD_SI_CONVERSIONS:
        factor = STANDARD_SI_CONVERSIONS[(src, dst)]
        result = quantity * factor
        return result.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)

    # 2. Check tenant-configured conversions in DB
    if session is not None and tenant_id:
        t_id = uuid.UUID(str(tenant_id)) if not isinstance(tenant_id, uuid.UUID) else tenant_id
        # Forward direct lookup
        stmt = select(UnitConversion).where(
            UnitConversion.tenant_id == t_id,
            UnitConversion.from_unit.ilike(src),
            UnitConversion.to_unit.ilike(dst),
        )
        conv = session.scalars(stmt).first()
        if conv:
            factor = Decimal(str(conv.conversion_factor))
            result = quantity * factor
            return result.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)

        # Inverted lookup
        stmt_inv = select(UnitConversion).where(
            UnitConversion.tenant_id == t_id,
            UnitConversion.from_unit.ilike(dst),
            UnitConversion.to_unit.ilike(src),
        )
        conv_inv = session.scalars(stmt_inv).first()
        if conv_inv:
            inv_factor = Decimal(str(conv_inv.conversion_factor))
            if inv_factor == Decimal("0"):
                raise InvalidUnitConversionError(f"Zero conversion factor between {dst} and {src}")
            result = quantity / inv_factor
            return result.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)

    raise InvalidUnitConversionError(
        f"No valid unit conversion defined between '{from_unit}' and '{to_unit}' for tenant {tenant_id}"
    )
