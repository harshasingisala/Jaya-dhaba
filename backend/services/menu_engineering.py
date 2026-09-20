"""
Menu Engineering & Smart Upselling Engine — Phase 4

Uses market-basket analysis (association rules / co-occurrence matrix)
to find items that are frequently ordered together, and exposes
personalized upsell recommendations per session cart.

Algorithm:
  - Count co-occurrence of item pairs across all historical orders
  - Compute confidence: P(B | A) = count(A ∩ B) / count(A)
  - Expose top N highest-confidence cross-sells for a given cart

Batch job: run nightly via APScheduler to refresh the co-occurrence matrix.
"""

from __future__ import annotations

import logging
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from models import MenuItem, OrderItem

logger = logging.getLogger(__name__)


# In-memory co-occurrence matrix — refreshed nightly
# { item_id: { item_id: count } }
_co_occurrence: dict[str, dict[str, int]] = {}
_item_order_count: dict[str, int] = {}
_last_computed: Optional[datetime] = None


class MenuEngineeringEngine:

    @staticmethod
    def compute_co_occurrence(session: Session, days: int = 90) -> None:
        """
        Scans all orders in the past `days` days and rebuilds the
        co-occurrence matrix. Should be called nightly.
        """
        global _co_occurrence, _item_order_count, _last_computed

        cutoff = datetime.now(timezone.utc) - timedelta(days=days)

        # Fetch all order_items grouped by order
        rows = session.execute(
            text("""
                SELECT oi.order_id, oi.menu_item_id
                FROM order_items oi
                JOIN orders o ON o.id = oi.order_id
                WHERE o.created_at >= :cutoff
                  AND o.status NOT IN ('cancelled')
                ORDER BY oi.order_id
            """),
            {"cutoff": cutoff},
        ).fetchall()

        # Group by order
        order_baskets: dict[str, list[str]] = defaultdict(list)
        for row in rows:
            order_baskets[str(row[0])].append(str(row[1]))

        co = defaultdict(lambda: defaultdict(int))
        item_count = defaultdict(int)

        for items in order_baskets.values():
            unique_items = list(set(items))
            for item in unique_items:
                item_count[item] += 1
            # Count all pairs
            for i in range(len(unique_items)):
                for j in range(i + 1, len(unique_items)):
                    a, b = unique_items[i], unique_items[j]
                    co[a][b] += 1
                    co[b][a] += 1

        _co_occurrence = {k: dict(v) for k, v in co.items()}
        _item_order_count = dict(item_count)
        _last_computed = datetime.now(timezone.utc)

        logger.info(
            "Menu Engineering: computed co-occurrence over %d orders, %d item pairs",
            len(order_baskets),
            sum(len(v) for v in _co_occurrence.values()) // 2,
        )

    @staticmethod
    def get_recommendations(
        cart_item_ids: list[str],
        top_n: int = 5,
        exclude_ids: Optional[list[str]] = None,
        session: Optional[Session] = None,
    ) -> list[dict]:
        """
        Given a list of item IDs currently in the cart, return the top N
        recommended upsells by co-occurrence confidence score.
        """
        if not _co_occurrence:
            return []

        exclude = set(exclude_ids or []) | set(cart_item_ids)

        # Sum co-occurrence scores for all cart items
        candidate_scores: dict[str, float] = defaultdict(float)
        for cart_item in cart_item_ids:
            co_items = _co_occurrence.get(cart_item, {})
            item_freq = _item_order_count.get(cart_item, 1)
            for candidate, co_count in co_items.items():
                if candidate in exclude:
                    continue
                confidence = co_count / item_freq  # P(candidate | cart_item)
                candidate_scores[candidate] += confidence

        if not candidate_scores:
            return []

        ranked = sorted(candidate_scores.items(), key=lambda x: -x[1])[:top_n]

        if session:
            # Enrich with menu item metadata
            item_ids = [r[0] for r in ranked]
            menu_items = (
                session.execute(select(MenuItem).where(MenuItem.id.in_(item_ids), MenuItem.available == True))
                .scalars()
                .all()
            )
            item_map = {str(mi.id): mi for mi in menu_items}
            result = []
            for item_id, score in ranked:
                mi = item_map.get(item_id)
                if mi:
                    result.append({
                        "id": str(mi.id),
                        "name": mi.name,
                        "price": mi.price,
                        "image_url": mi.image_url,
                        "confidence_score": round(score, 3),
                        "reason": "Frequently ordered together",
                    })
            return result

        return [{"id": item_id, "confidence_score": round(score, 3)} for item_id, score in ranked]

    @staticmethod
    def get_menu_performance(session: Session, days: int = 30) -> list[dict]:
        """
        BCG-style menu performance matrix:
        Returns items classified as Star, Plow Horse, Puzzle, or Dog
        based on popularity (order frequency) and profitability (margin).
        """
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        rows = session.execute(
            text("""
                SELECT
                    oi.menu_item_id,
                    mi.name,
                    mi.price,
                    COUNT(*) AS order_count,
                    SUM(oi.quantity) AS total_qty,
                    SUM(oi.total_price) AS total_revenue
                FROM order_items oi
                JOIN menu_items mi ON mi.id = oi.menu_item_id
                JOIN orders o ON o.id = oi.order_id
                WHERE o.created_at >= :cutoff
                  AND o.status NOT IN ('cancelled')
                  AND mi.deleted_at IS NULL
                GROUP BY oi.menu_item_id, mi.name, mi.price
                ORDER BY order_count DESC
            """),
            {"cutoff": cutoff},
        ).fetchall()

        if not rows:
            return []

        order_counts = [r[3] for r in rows]
        revenues = [r[5] for r in rows]
        median_count = sorted(order_counts)[len(order_counts) // 2]
        median_revenue = sorted(revenues)[len(revenues) // 2]

        result = []
        for row in rows:
            item_id, name, price, order_count, total_qty, total_revenue = row
            high_pop = order_count >= median_count
            high_rev = (total_revenue or 0) >= median_revenue

            if high_pop and high_rev:
                classification = "Star"
            elif high_pop and not high_rev:
                classification = "Plow Horse"
            elif not high_pop and high_rev:
                classification = "Puzzle"
            else:
                classification = "Dog"

            result.append({
                "id": str(item_id),
                "name": name,
                "price": price,
                "order_count": order_count,
                "total_qty": total_qty,
                "total_revenue": total_revenue,
                "classification": classification,
            })
        return result
