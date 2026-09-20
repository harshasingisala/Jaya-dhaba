"""
JayaAI Forecasting & Churn Prediction Engine — Phase 4

Provides:
  1. Daily sales / footfall forecasting using exponential smoothing (ETS)
  2. Customer churn risk scoring using recency/frequency deviation analysis
  3. NL-to-SQL intent translation using a pattern-matching engine
     (upgradeable to an LLM call without interface changes)

No heavy ML framework required — pure Python + SQLAlchemy.
"""

from __future__ import annotations

import logging
import math
import re
from datetime import date, datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from models import Customer, Order

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# 1. Sales Forecasting (Double Exponential Smoothing / Holt's Method)
# ---------------------------------------------------------------------------

class SalesForecaster:
    """
    Holt's double exponential smoothing for sales time series.
    Suitable for data with trend but without strong seasonality.
    Falls back to moving average when insufficient history is available.
    """

    ALPHA = 0.3  # smoothing factor for level
    BETA = 0.2   # smoothing factor for trend
    MIN_HISTORY_DAYS = 7

    @staticmethod
    def _fetch_daily_sales(session: Session, outlet_id, days: int) -> list[tuple[date, int]]:
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        rows = session.execute(
            text("""
                SELECT DATE(created_at) AS day, COALESCE(SUM(total), 0) AS revenue
                FROM orders
                WHERE outlet_id = :outlet_id
                  AND status NOT IN ('cancelled')
                  AND created_at >= :cutoff
                GROUP BY DATE(created_at)
                ORDER BY day
            """),
            {"outlet_id": str(outlet_id), "cutoff": cutoff},
        ).fetchall()
        return [(row[0], int(row[1])) for row in rows]

    @classmethod
    def forecast(
        cls,
        session: Session,
        outlet_id,
        horizon_days: int = 7,
        history_days: int = 90,
    ) -> list[dict]:
        """
        Returns a list of {date, predicted_sales, lower_bound, upper_bound}
        for the next `horizon_days` days.
        """
        history = cls._fetch_daily_sales(session, outlet_id, history_days)

        if len(history) < cls.MIN_HISTORY_DAYS:
            # Not enough data — return flat forecast based on available average
            avg = sum(r[1] for r in history) / max(len(history), 1)
            today = date.today()
            return [
                {
                    "date": (today + timedelta(days=i)).isoformat(),
                    "predicted_sales": int(avg),
                    "lower_bound": int(avg * 0.8),
                    "upper_bound": int(avg * 1.2),
                    "confidence": "low",
                }
                for i in range(1, horizon_days + 1)
            ]

        values = [r[1] for r in history]

        # Initialize Holt's method
        level = values[0]
        trend = values[1] - values[0] if len(values) > 1 else 0

        for v in values[1:]:
            prev_level = level
            level = cls.ALPHA * v + (1 - cls.ALPHA) * (prev_level + trend)
            trend = cls.BETA * (level - prev_level) + (1 - cls.BETA) * trend

        # Standard deviation for confidence interval
        errors = [abs(values[i] - (values[i - 1] + trend)) for i in range(1, len(values))]
        std = math.sqrt(sum(e ** 2 for e in errors) / max(len(errors), 1))

        today = date.today()
        forecasts = []
        for i in range(1, horizon_days + 1):
            predicted = max(0, int(level + i * trend))
            margin = int(1.96 * std)  # 95% CI
            forecasts.append({
                "date": (today + timedelta(days=i)).isoformat(),
                "predicted_sales": predicted,
                "lower_bound": max(0, predicted - margin),
                "upper_bound": predicted + margin,
                "confidence": "high" if len(history) >= 30 else "medium",
            })

        logger.info("Sales forecast: %d days ahead for outlet %s", horizon_days, outlet_id)
        return forecasts


# ---------------------------------------------------------------------------
# 2. Churn Risk Scoring (RFM-based deviation analysis)
# ---------------------------------------------------------------------------

class ChurnPredictor:
    """
    Scores each customer's churn risk on a 0.0–1.0 scale.
    Customers who have gone significantly longer than their usual ordering
    frequency are flagged as high-risk.
    """

    @staticmethod
    def compute_churn_scores(session: Session) -> int:
        """
        Recomputes churn_risk_score for all customers.
        Returns the number of customers updated.
        """
        rows = session.execute(
            text("""
                SELECT
                    c.id,
                    COUNT(o.id) AS total_orders,
                    MAX(o.created_at) AS last_order,
                    MIN(o.created_at) AS first_order
                FROM customers c
                LEFT JOIN orders o ON o.customer_id = c.id
                  AND o.status NOT IN ('cancelled')
                GROUP BY c.id
                HAVING COUNT(o.id) >= 2
            """)
        ).fetchall()

        now = datetime.now(timezone.utc)
        updated = 0

        for row in rows:
            cust_id, total_orders, last_order, first_order = row
            if not last_order:
                continue

            # Parse datetimes
            if isinstance(last_order, str):
                last_order = datetime.fromisoformat(last_order.replace("Z", "+00:00"))
            if isinstance(first_order, str):
                first_order = datetime.fromisoformat(first_order.replace("Z", "+00:00"))

            if last_order.tzinfo is None:
                last_order = last_order.replace(tzinfo=timezone.utc)
            if first_order.tzinfo is None:
                first_order = first_order.replace(tzinfo=timezone.utc)

            lifespan_days = max((last_order - first_order).days, 1)
            avg_frequency_days = lifespan_days / max(total_orders - 1, 1)
            days_since_last = (now - last_order).days

            # Risk = how many "expected intervals" have been missed
            missed_intervals = max(0, days_since_last - avg_frequency_days)
            risk_raw = missed_intervals / max(avg_frequency_days, 1)
            risk_score = min(1.0, round(risk_raw / 3, 4))  # cap at 1.0; 3 missed = definite churn

            customer = session.get(Customer, cust_id)
            if customer and hasattr(customer, "churn_risk_score"):
                customer.churn_risk_score = risk_score
                updated += 1

        session.flush()
        logger.info("Churn predictor: scored %d customers", updated)
        return updated

    @staticmethod
    def get_at_risk_customers(
        session: Session,
        threshold: float = 0.6,
        limit: int = 50,
    ) -> list[dict]:
        """Returns customers with churn_risk_score >= threshold, sorted by risk desc."""
        rows = session.execute(
            text("""
                SELECT id, name, phone, email, churn_risk_score,
                       total_orders, total_spent
                FROM customers
                WHERE churn_risk_score >= :threshold
                ORDER BY churn_risk_score DESC
                LIMIT :limit
            """),
            {"threshold": threshold, "limit": limit},
        ).fetchall()

        return [
            {
                "id": str(r[0]),
                "name": r[1],
                "phone": r[2],
                "email": r[3],
                "churn_risk_score": float(r[4] or 0),
                "total_orders": r[5],
                "total_spent": r[6],
            }
            for r in rows
        ]


# ---------------------------------------------------------------------------
# 3. NL-to-SQL Restaurant Intelligence
# ---------------------------------------------------------------------------

# Pattern registry: (regex, SQL template, description)
_NL_PATTERNS = [
    (
        r"top\s*(\d+)\s*(?:selling|sold|popular)?\s*items?\s*(?:last\s*(\d+)\s*(?:days?|week))?",
        """
        SELECT mi.name, SUM(oi.quantity) AS units_sold, SUM(oi.total_price) AS revenue
        FROM order_items oi
        JOIN menu_items mi ON mi.id = oi.menu_item_id
        JOIN orders o ON o.id = oi.order_id
        WHERE o.status NOT IN ('cancelled')
          AND o.created_at >= datetime('now', '-{days} days')
        GROUP BY mi.name
        ORDER BY units_sold DESC
        LIMIT {limit}
        """,
        "Top {limit} selling items in the last {days} days",
    ),
    (
        r"(?:total|daily)?\s*revenue\s*(?:for|this|last)?\s*(?:today|yesterday|week|month)?",
        """
        SELECT DATE(created_at) AS day, SUM(total) AS revenue, COUNT(*) AS orders
        FROM orders
        WHERE status NOT IN ('cancelled')
          AND created_at >= datetime('now', '-30 days')
        GROUP BY DATE(created_at)
        ORDER BY day DESC
        LIMIT 30
        """,
        "Daily revenue for the last 30 days",
    ),
    (
        r"(?:best|top)\s*(?:customers?|guests?|buyers?)",
        """
        SELECT c.name, c.phone, c.total_orders, c.total_spent
        FROM customers c
        ORDER BY c.total_spent DESC
        LIMIT 10
        """,
        "Top 10 customers by total spend",
    ),
    (
        r"(?:slow|worst|least popular)\s*items?",
        """
        SELECT mi.name, COALESCE(SUM(oi.quantity), 0) AS units_sold
        FROM menu_items mi
        LEFT JOIN order_items oi ON oi.menu_item_id = mi.id
        LEFT JOIN orders o ON o.id = oi.order_id AND o.status NOT IN ('cancelled')
          AND o.created_at >= datetime('now', '-30 days')
        WHERE mi.deleted_at IS NULL AND mi.available = 1
        GROUP BY mi.name
        ORDER BY units_sold ASC
        LIMIT 10
        """,
        "Least popular menu items in last 30 days",
    ),
    (
        r"(?:peak|busy)\s*hours?",
        """
        SELECT strftime('%H', created_at) AS hour, COUNT(*) AS orders
        FROM orders
        WHERE status NOT IN ('cancelled')
          AND created_at >= datetime('now', '-30 days')
        GROUP BY hour
        ORDER BY orders DESC
        LIMIT 24
        """,
        "Peak ordering hours in last 30 days",
    ),
    (
        r"table\s*(?:turnover|turns|utilization)",
        """
        SELECT t.label, COUNT(o.id) AS orders_served, AVG(o.total) AS avg_order_value
        FROM tables t
        LEFT JOIN orders o ON o.table_id = t.id
          AND o.status NOT IN ('cancelled')
          AND o.created_at >= datetime('now', '-30 days')
        GROUP BY t.label
        ORDER BY orders_served DESC
        """,
        "Table turnover analysis for last 30 days",
    ),
]


class NLRestaurantIntelligence:
    """
    Natural Language to SQL translator for restaurant analytics queries.
    Pattern-matching based; each pattern maps to a read-only analytics query.
    """

    @staticmethod
    def parse_query(nl_query: str) -> Optional[tuple[str, str]]:
        """
        Attempts to match nl_query against known patterns.
        Returns (sql, description) or None if no match.
        """
        query_lower = nl_query.lower().strip()

        for pattern, sql_template, description_template in _NL_PATTERNS:
            match = re.search(pattern, query_lower)
            if match:
                groups = match.groups()
                limit = int(groups[0]) if groups and groups[0] else 5
                days = int(groups[1]) if len(groups) > 1 and groups[1] else 30
                sql = sql_template.format(limit=limit, days=days)
                description = description_template.format(limit=limit, days=days)
                return sql.strip(), description

        return None

    @staticmethod
    def execute_nl_query(session: Session, nl_query: str) -> dict:
        """
        Parses and executes an NL query, returning structured results.
        """
        parsed = NLRestaurantIntelligence.parse_query(nl_query)
        if not parsed:
            return {
                "success": False,
                "message": f"I couldn't understand: '{nl_query}'. Try asking about top items, revenue, customers, or peak hours.",
                "suggestions": [
                    "Top 5 selling items last 7 days",
                    "Total revenue this month",
                    "Best customers",
                    "Slow items",
                    "Peak hours",
                    "Table turnover",
                ],
            }

        sql, description = parsed
        try:
            rows = session.execute(text(sql)).fetchall()
            columns = session.execute(text(sql)).keys() if rows else []
            # Re-execute to get both columns and rows cleanly
            result = session.execute(text(sql))
            col_names = list(result.keys())
            data = [dict(zip(col_names, row)) for row in result.fetchall()]

            return {
                "success": True,
                "description": description,
                "query": nl_query,
                "columns": col_names,
                "rows": data,
                "row_count": len(data),
            }
        except Exception as e:
            logger.error("NL query execution failed: %s — %s", description, e)
            return {
                "success": False,
                "message": f"Query failed: {str(e)}",
            }
