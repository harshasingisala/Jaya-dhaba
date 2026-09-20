from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Tuple


class UnderTenderError(ValueError):
    """Raised when payment tendered is less than the bill amount."""
    def __init__(self, tendered: int, required: int):
        super().__init__(f"Under-tendered: Paid ₹{tendered} is less than bill amount ₹{required}.")
        self.tendered = tendered
        self.required = required


def round_half_up(amount: Decimal | float | int) -> int:
    """
    Rounds a monetary value to the nearest integer rupee using standard HALF-UP rounding.
    Guarantees:
      0.50 -> 1
      1.50 -> 2
      2.50 -> 3
     10.50 -> 11
    Unlike Python's default banker's rounding (which rounds 2.5 to 2).
    """
    d = Decimal(str(amount))
    return int(d.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def round_half_up_decimal(amount: Decimal | float | int, decimals: int = 2) -> Decimal:
    """Rounds to specified decimal places with HALF_UP."""
    d = Decimal(str(amount))
    exp = Decimal("1") if decimals == 0 else Decimal("0." + "0" * decimals)
    return d.quantize(exp, rounding=ROUND_HALF_UP)


def calculate_pos_financials(
    items: List[Dict[str, Any]],
    discount_amount: int = 0,
    parcel_charge: int = 0,
) -> Dict[str, Any]:
    """
    Computes retail bill financials using Indian GST and POS rules:
      1. Gross Subtotal = Sum of (unit_price * qty) for all lines.
      2. Eligible Discount = min(requested_discount, gross_subtotal).
      3. Taxable Value = Gross Subtotal - Eligible Discount.
      4. GST (CGST + SGST) computed proportionally on Taxable Value.
      5. Parcel / Delivery charges added.
      6. Raw Total = Taxable Value + CGST + SGST + Parcel Charge.
      7. Final Payable = round_half_up(Raw Total).
      8. Round-Off = Final Payable - Raw Total.
    """
    gross_subtotal = Decimal("0")
    line_details = []

    for it in items:
        qty = Decimal(str(it.get("qty", 1)))
        unit_price = Decimal(str(it.get("unit_price", 0)))
        line_sub = qty * unit_price
        gross_subtotal += line_sub

        cgst_rate = Decimal(str(it.get("cgst_rate", 2.5)))
        sgst_rate = Decimal(str(it.get("sgst_rate", 2.5)))

        line_details.append({
            "menu_item_id": it.get("menu_item_id"),
            "qty": int(qty),
            "unit_price": int(unit_price),
            "line_subtotal": line_sub,
            "cgst_rate": cgst_rate,
            "sgst_rate": sgst_rate,
        })

    discount_dec = Decimal(str(max(0, discount_amount)))
    eligible_discount = min(discount_dec, gross_subtotal)
    taxable_value = gross_subtotal - eligible_discount

    # Proportionally distribute taxable base across lines for category-wise GST
    total_cgst = Decimal("0")
    total_sgst = Decimal("0")

    if gross_subtotal > Decimal("0") and taxable_value > Decimal("0"):
        tax_ratio = taxable_value / gross_subtotal
        for ld in line_details:
            item_taxable = ld["line_subtotal"] * tax_ratio
            line_cgst = item_taxable * (ld["cgst_rate"] / Decimal("100"))
            line_sgst = item_taxable * (ld["sgst_rate"] / Decimal("100"))
            total_cgst += line_cgst
            total_sgst += line_sgst
    elif gross_subtotal > Decimal("0") and taxable_value == Decimal("0"):
        # 100% discount => 0 tax
        total_cgst = Decimal("0")
        total_sgst = Decimal("0")
    else:
        total_cgst = Decimal("0")
        total_sgst = Decimal("0")

    total_tax_dec = total_cgst + total_sgst
    parcel_charge_dec = Decimal(str(max(0, parcel_charge)))

    raw_total = taxable_value + total_tax_dec + parcel_charge_dec
    final_payable = round_half_up(raw_total)
    round_off = final_payable - float(raw_total)

    return {
        "gross_subtotal": int(round_half_up(gross_subtotal)),
        "discount_amount": int(round_half_up(eligible_discount)),
        "taxable_value": int(round_half_up(taxable_value)),
        "cgst": float(round_half_up_decimal(total_cgst, 2)),
        "sgst": float(round_half_up_decimal(total_sgst, 2)),
        "tax": int(round_half_up(total_tax_dec)),
        "parcel_charge": int(parcel_charge_dec),
        "raw_total": float(round_half_up_decimal(raw_total, 2)),
        "total": final_payable,
        "round_off": round(round_off, 2),
        "line_details": line_details,
    }


def validate_tender_and_change(
    bill_total: int,
    paid_cash: int,
    paid_online: int,
    payment_method: str = "cash",
) -> Tuple[int, int, int]:
    """
    Validates tendered amount against bill total.
    Returns (captured_cash, captured_online, change_returned).
    Raises UnderTenderError if tendered < bill_total.
    Ensures captured revenue equals bill_total and never inflates revenue with tendered cash.
    """
    if payment_method in ("unpaid", "pending"):
        return 0, 0, 0

    tendered = max(0, paid_cash) + max(0, paid_online)
    if tendered < bill_total:
        raise UnderTenderError(tendered=tendered, required=bill_total)

    change_returned = 0
    if paid_cash > 0:
        # Change can only be returned from cash tender
        over_tender = tendered - bill_total
        if over_tender > 0:
            change_returned = min(paid_cash, over_tender)

    captured_cash = paid_cash - change_returned
    captured_online = paid_online

    # Invariant check: captured revenue MUST equal bill_total
    if captured_cash + captured_online != bill_total:
        # If customer paid all online or combination
        captured_total = captured_cash + captured_online
        if captured_total > bill_total:
            excess = captured_total - bill_total
            if captured_cash >= excess:
                captured_cash -= excess
                change_returned += excess
            else:
                captured_online = bill_total - captured_cash

    return captured_cash, captured_online, change_returned
