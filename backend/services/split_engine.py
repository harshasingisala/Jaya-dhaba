"""
Authoritative 6-Mode Bill Split Engine for Jaya Dhaba OS.

Enforces server-authoritative financial invariants:
1. Total Bill == Sum(All Split Amounts).
2. Exactly 6 Split Modes:
   - Equal Split
   - Item Split
   - Quantity Split
   - Percentage Split
   - Custom Amount Split
   - Seat / Person Split
3. Zero floating-point arithmetic: Python Decimal with ROUND_HALF_UP.
4. Deterministic residual unit distribution (no rounding drift).
5. Immutable historical record upon commit.
"""

from __future__ import annotations

import uuid
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Optional, Tuple

from services.pos_calculator import round_half_up, round_half_up_decimal


class SplitInvariantViolationError(ValueError):
    """Raised when split allocations violate financial conservation invariants."""
    pass


class SplitEngine:
    """
    Authoritative calculation engine for multi-mode restaurant bill splitting.
    """

    @staticmethod
    def _validate_order_total(order: Any) -> int:
        total = int(order.total or 0)
        if total <= 0:
            raise SplitInvariantViolationError(f"Cannot split order with non-positive total (₹{total})")
        return total

    @classmethod
    def split_equal(cls, order: Any, num_splits: int) -> List[Dict[str, Any]]:
        """
        Mode A: EQUAL SPLIT
        Divides bill total exactly across `num_splits` parties.
        Any remainder (R < N) is distributed 1-rupee each across the first R splits.
        Sum of splits is guaranteed to equal order.total exactly.
        """
        if num_splits < 2:
            raise ValueError("Equal split requires at least 2 splits")
        if num_splits > 50:
            raise ValueError("Equal split cannot exceed 50 splits")

        total = cls._validate_order_total(order)
        base_amount = total // num_splits
        remainder = total % num_splits

        splits = []
        for i in range(num_splits):
            # First `remainder` splits get base + 1, rest get base
            allocated = base_amount + (1 if i < remainder else 0)
            splits.append({
                "split_number": i + 1,
                "split_mode": "equal",
                "label": f"Person {i + 1}",
                "allocated_amount": allocated,
                "paid_amount": 0,
                "remaining_amount": allocated,
                "items": [],
            })

        cls._verify_total_invariant(splits, total)
        return splits

    @classmethod
    def split_by_items(
        cls,
        order: Any,
        allocations: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        Mode B: ITEM SPLIT
        Each split receives specific order line items.
        Proportionally distributes order discounts, taxes, and parcel charges.
        Reconciles rounding differences on the largest slice.
        """
        total = cls._validate_order_total(order)
        if not allocations or len(allocations) < 2:
            raise ValueError("Item split requires at least 2 split definitions")

        order_items_by_id = {str(it.id): it for it in order.items}
        assigned_item_ids = set()

        # Validate allocations
        for idx, alloc in enumerate(allocations):
            item_ids = alloc.get("order_item_ids", [])
            if not item_ids:
                raise ValueError(f"Split #{idx + 1} ({alloc.get('label', 'Split')}) has no items assigned")
            for item_id in item_ids:
                s_id = str(item_id)
                if s_id not in order_items_by_id:
                    raise ValueError(f"Invalid order item ID '{s_id}' does not belong to this order")
                if s_id in assigned_item_ids:
                    raise ValueError(f"Order item '{order_items_by_id[s_id].menu_item.name if order_items_by_id[s_id].menu_item else s_id}' assigned to multiple splits")
                assigned_item_ids.add(s_id)

        # Enforce all order items are assigned
        if len(assigned_item_ids) != len(order_items_by_id):
            missing = set(order_items_by_id.keys()) - assigned_item_ids
            raise ValueError(f"{len(missing)} order item(s) are unassigned in item split")

        order_subtotal = Decimal(str(order.subtotal or sum(it.qty * it.unit_price for it in order.items)))
        order_total_dec = Decimal(str(total))

        splits = []
        tentative_sum = 0
        largest_idx = 0
        largest_amount = -1

        for idx, alloc in enumerate(allocations):
            split_items = [order_items_by_id[str(item_id)] for item_id in alloc.get("order_item_ids", [])]
            split_subtotal = Decimal(str(sum(it.qty * it.unit_price for it in split_items)))

            if order_subtotal > Decimal("0"):
                ratio = split_subtotal / order_subtotal
                allocated_dec = order_total_dec * ratio
                allocated = round_half_up(allocated_dec)
            else:
                allocated = total // len(allocations)

            tentative_sum += allocated
            if allocated > largest_amount:
                largest_amount = allocated
                largest_idx = idx

            split_items_meta = [
                {
                    "order_item_id": str(it.id),
                    "allocated_qty": it.qty,
                    "allocated_amount": it.qty * it.unit_price,
                    "item_name": it.menu_item.name if it.menu_item else "",
                }
                for it in split_items
            ]

            splits.append({
                "split_number": idx + 1,
                "split_mode": "item",
                "label": alloc.get("label") or f"Split {idx + 1}",
                "allocated_amount": allocated,
                "paid_amount": 0,
                "remaining_amount": allocated,
                "items": split_items_meta,
            })

        # Reconcile rounding discrepancy
        diff = total - tentative_sum
        if diff != 0:
            splits[largest_idx]["allocated_amount"] += diff
            splits[largest_idx]["remaining_amount"] += diff

        cls._verify_total_invariant(splits, total)
        return splits

    @classmethod
    def split_by_quantities(
        cls,
        order: Any,
        allocations: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        Mode C: QUANTITY SPLIT
        Splits items by fractional or individual quantity counts across parties.
        Enforces: Sum(allocated_qty across splits) == item.qty for each item.
        """
        total = cls._validate_order_total(order)
        if not allocations or len(allocations) < 2:
            raise ValueError("Quantity split requires at least 2 split definitions")

        order_items_by_id = {str(it.id): it for it in order.items}
        qty_tracker: Dict[str, int] = {str(it.id): 0 for it in order.items}

        for idx, alloc in enumerate(allocations):
            items_cfg = alloc.get("items", [])
            if not items_cfg:
                raise ValueError(f"Split #{idx + 1} has no item quantities specified")
            for it_entry in items_cfg:
                item_id = str(it_entry.get("order_item_id", ""))
                if item_id not in order_items_by_id:
                    raise ValueError(f"Invalid order item ID '{item_id}'")
                qty = int(it_entry.get("allocated_qty", 0))
                if qty <= 0:
                    raise ValueError(f"Allocated quantity must be positive, got {qty}")
                qty_tracker[item_id] += qty

        # Validate that sum of quantities equals ordered quantity exactly
        for it_id, total_allocated_qty in qty_tracker.items():
            ordered_qty = order_items_by_id[it_id].qty
            if total_allocated_qty != ordered_qty:
                item_name = order_items_by_id[it_id].menu_item.name if order_items_by_id[it_id].menu_item else it_id
                raise ValueError(
                    f"Quantity mismatch for '{item_name}': allocated {total_allocated_qty} of {ordered_qty}"
                )

        order_subtotal = Decimal(str(order.subtotal or sum(it.qty * it.unit_price for it in order.items)))
        order_total_dec = Decimal(str(total))

        splits = []
        tentative_sum = 0
        largest_idx = 0
        largest_amount = -1

        for idx, alloc in enumerate(allocations):
            items_cfg = alloc.get("items", [])
            split_subtotal = Decimal("0")
            split_items_meta = []

            for it_entry in items_cfg:
                it_id = str(it_entry["order_item_id"])
                it = order_items_by_id[it_id]
                qty = int(it_entry["allocated_qty"])
                line_amount = qty * it.unit_price
                split_subtotal += Decimal(str(line_amount))
                split_items_meta.append({
                    "order_item_id": it_id,
                    "allocated_qty": qty,
                    "allocated_amount": line_amount,
                    "item_name": it.menu_item.name if it.menu_item else "",
                })

            if order_subtotal > Decimal("0"):
                ratio = split_subtotal / order_subtotal
                allocated = round_half_up(order_total_dec * ratio)
            else:
                allocated = total // len(allocations)

            tentative_sum += allocated
            if allocated > largest_amount:
                largest_amount = allocated
                largest_idx = idx

            splits.append({
                "split_number": idx + 1,
                "split_mode": "quantity",
                "label": alloc.get("label") or f"Split {idx + 1}",
                "allocated_amount": allocated,
                "paid_amount": 0,
                "remaining_amount": allocated,
                "items": split_items_meta,
            })

        diff = total - tentative_sum
        if diff != 0:
            splits[largest_idx]["allocated_amount"] += diff
            splits[largest_idx]["remaining_amount"] += diff

        cls._verify_total_invariant(splits, total)
        return splits

    @classmethod
    def split_by_percentages(
        cls,
        order: Any,
        allocations: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        Mode D: PERCENTAGE SPLIT
        Splits bill based on exact percentages.
        Percentages must sum to exactly 100.0%.
        Rounding is reconciled on the largest percentage slice.
        """
        total = cls._validate_order_total(order)
        if not allocations or len(allocations) < 2:
            raise ValueError("Percentage split requires at least 2 split definitions")

        total_pct = Decimal("0")
        for idx, alloc in enumerate(allocations):
            pct_val = alloc.get("percentage")
            if pct_val is None:
                raise ValueError(f"Split #{idx + 1} is missing 'percentage'")
            try:
                pct = Decimal(str(pct_val))
            except Exception:
                raise ValueError(f"Invalid percentage value '{pct_val}'")
            if pct <= Decimal("0") or pct > Decimal("100"):
                raise ValueError(f"Percentage must be between 0 and 100, got {pct}")
            total_pct += pct

        if total_pct != Decimal("100") and total_pct != Decimal("100.0") and total_pct != Decimal("100.00"):
            raise ValueError(f"Percentages must sum to exactly 100%, got {total_pct}%")

        order_total_dec = Decimal(str(total))
        splits = []
        tentative_sum = 0
        largest_idx = 0
        largest_amount = -1

        for idx, alloc in enumerate(allocations):
            pct = Decimal(str(alloc["percentage"]))
            allocated = round_half_up(order_total_dec * (pct / Decimal("100")))
            tentative_sum += allocated
            if allocated > largest_amount:
                largest_amount = allocated
                largest_idx = idx

            splits.append({
                "split_number": idx + 1,
                "split_mode": "percentage",
                "label": alloc.get("label") or f"{pct}%",
                "allocated_amount": allocated,
                "paid_amount": 0,
                "remaining_amount": allocated,
                "items": [],
            })

        diff = total - tentative_sum
        if diff != 0:
            splits[largest_idx]["allocated_amount"] += diff
            splits[largest_idx]["remaining_amount"] += diff

        cls._verify_total_invariant(splits, total)
        return splits

    @classmethod
    def split_by_custom_amounts(
        cls,
        order: Any,
        allocations: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        Mode E: CUSTOM AMOUNT SPLIT
        Caller specifies exact rupee amounts per split.
        Sum of amounts must equal order.total exactly.
        """
        total = cls._validate_order_total(order)
        if not allocations or len(allocations) < 2:
            raise ValueError("Custom split requires at least 2 split definitions")

        allocated_sum = 0
        splits = []

        for idx, alloc in enumerate(allocations):
            amt_val = alloc.get("amount")
            if amt_val is None:
                raise ValueError(f"Split #{idx + 1} is missing 'amount'")
            try:
                amt = int(amt_val)
            except Exception:
                raise ValueError(f"Invalid custom amount '{amt_val}'")
            if amt <= 0:
                raise ValueError(f"Custom split amount must be positive, got ₹{amt}")
            if amt > total:
                raise ValueError(f"Split amount ₹{amt} exceeds bill total ₹{total}")

            allocated_sum += amt
            splits.append({
                "split_number": idx + 1,
                "split_mode": "custom",
                "label": alloc.get("label") or f"Split {idx + 1}",
                "allocated_amount": amt,
                "paid_amount": 0,
                "remaining_amount": amt,
                "items": [],
            })

        if allocated_sum != total:
            diff = total - allocated_sum
            if diff > 0:
                raise SplitInvariantViolationError(f"Under-allocated: ₹{diff} unallocated from bill total ₹{total}")
            else:
                raise SplitInvariantViolationError(f"Over-allocated: split sum ₹{allocated_sum} exceeds bill total ₹{total}")

        cls._verify_total_invariant(splits, total)
        return splits

    @classmethod
    def split_by_seats(
        cls,
        order: Any,
        allocations: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        Mode F: SEAT / PERSON SPLIT
        Associates items with specific restaurant seats/persons.
        Unassigned items are placed into a 'Shared Table' split slice deterministically.
        """
        total = cls._validate_order_total(order)
        if not allocations:
            raise ValueError("Seat split requires at least 1 seat definition")

        order_items_by_id = {str(it.id): it for it in order.items}
        assigned_item_ids = set()

        # Check assigned items
        for idx, alloc in enumerate(allocations):
            seat_num = alloc.get("seat_number")
            if not seat_num:
                raise ValueError(f"Split #{idx + 1} is missing 'seat_number'")
            for item_id in alloc.get("order_item_ids", []):
                s_id = str(item_id)
                if s_id not in order_items_by_id:
                    raise ValueError(f"Item ID '{s_id}' does not belong to order")
                if s_id in assigned_item_ids:
                    raise ValueError(f"Item '{s_id}' assigned to multiple seats")
                assigned_item_ids.add(s_id)

        # Check for unassigned items -> Assign to "Shared Table"
        unassigned_ids = [s_id for s_id in order_items_by_id if s_id not in assigned_item_ids]
        allocations_to_process = list(allocations)
        if unassigned_ids:
            allocations_to_process.append({
                "seat_number": "Shared",
                "label": "Shared (Table)",
                "order_item_ids": unassigned_ids,
            })

        order_subtotal = Decimal(str(order.subtotal or sum(it.qty * it.unit_price for it in order.items)))
        order_total_dec = Decimal(str(total))

        splits = []
        tentative_sum = 0
        largest_idx = 0
        largest_amount = -1

        for idx, alloc in enumerate(allocations_to_process):
            seat_num = str(alloc.get("seat_number"))
            split_items = [order_items_by_id[str(item_id)] for item_id in alloc.get("order_item_ids", [])]
            split_subtotal = Decimal(str(sum(it.qty * it.unit_price for it in split_items)))

            if order_subtotal > Decimal("0"):
                ratio = split_subtotal / order_subtotal
                allocated = round_half_up(order_total_dec * ratio)
            else:
                allocated = total // len(allocations_to_process)

            tentative_sum += allocated
            if allocated > largest_amount:
                largest_amount = allocated
                largest_idx = idx

            split_items_meta = [
                {
                    "order_item_id": str(it.id),
                    "allocated_qty": it.qty,
                    "allocated_amount": it.qty * it.unit_price,
                    "item_name": it.menu_item.name if it.menu_item else "",
                }
                for it in split_items
            ]

            splits.append({
                "split_number": idx + 1,
                "split_mode": "seat",
                "seat_number": seat_num,
                "label": alloc.get("label") or f"Seat {seat_num}",
                "allocated_amount": allocated,
                "paid_amount": 0,
                "remaining_amount": allocated,
                "items": split_items_meta,
            })

        diff = total - tentative_sum
        if diff != 0:
            splits[largest_idx]["allocated_amount"] += diff
            splits[largest_idx]["remaining_amount"] += diff

        cls._verify_total_invariant(splits, total)
        return splits

    @staticmethod
    def _verify_total_invariant(splits: List[Dict[str, Any]], expected_total: int) -> None:
        """
        Enforces the Core Financial Invariant:
        Sum(allocated_amount across all splits) == expected_total.
        """
        actual_sum = sum(int(s["allocated_amount"]) for s in splits)
        if actual_sum != expected_total:
            raise SplitInvariantViolationError(
                f"Financial Invariant Violation: Sum of splits (₹{actual_sum}) != Bill total (₹{expected_total})"
            )
        for s in splits:
            if s["allocated_amount"] <= 0:
                raise SplitInvariantViolationError(
                    f"Financial Invariant Violation: Split '{s.get('label')}' allocated amount <= 0 (₹{s['allocated_amount']})"
                )
