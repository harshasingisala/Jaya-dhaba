"""
JayaAI Core Intelligence Engines:
1. Demand Forecasting (Sales volume, category, ingredient consumption).
2. Kasavana & Smith BCG 4-Quadrant Menu Engineering.
3. Predictive Customer Churn Intelligence.
4. Market Basket Association Rules (Apriori upsell).
"""
from __future__ import annotations
import uuid
from decimal import Decimal, ROUND_HALF_UP
from typing import List, Dict, Any, Tuple, Optional
from collections import defaultdict, Counter
from datetime import datetime, timezone, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import select, func

from models import (
    Order, OrderItem, MenuItem, Customer,
    AIDemandForecast, AIMenuEngineeringSnapshot, AICustomerChurnRisk, AIMarketBasketRule
)
from request_context import DEFAULT_TENANT_ID, DEFAULT_OUTLET_ID


class AIDemandForecaster:
    """Time-series demand and raw ingredient requirement forecasting."""

    @staticmethod
    def generate_demand_forecast(
        session: Session,
        forecast_days_ahead: int = 7,
        tenant_id: uuid.UUID = DEFAULT_TENANT_ID,
        outlet_id: uuid.UUID = DEFAULT_OUTLET_ID,
    ) -> List[AIDemandForecast]:
        # Analyze last 14 days of order history
        now = datetime.now(timezone.utc)
        start_history = now - timedelta(days=14)

        past_orders = session.execute(
            select(Order).filter(
                Order.tenant_id == tenant_id,
                Order.outlet_id == outlet_id,
                Order.created_at >= start_history,
                Order.status != "cancelled"
            )
        ).scalars().all()

        # Compute average daily volume and day-of-week multiplier
        daily_counts = defaultdict(int)
        dow_counts = defaultdict(list)

        for o in past_orders:
            day_str = o.created_at.strftime("%Y-%m-%d")
            daily_counts[day_str] += 1

        for d_str, cnt in daily_counts.items():
            dt = datetime.strptime(d_str, "%Y-%m-%d")
            dow_counts[dt.weekday()].append(cnt)

        overall_avg_daily = (sum(daily_counts.values()) / max(1, len(daily_counts))) if daily_counts else 35.0

        forecasts = []
        for d in range(1, forecast_days_ahead + 1):
            future_date = now + timedelta(days=d)
            dow = future_date.weekday()
            # Weekend surge multiplier (Friday, Saturday, Sunday)
            dow_hist = dow_counts.get(dow, [])
            dow_avg = (sum(dow_hist) / len(dow_hist)) if dow_hist else (overall_avg_daily * (1.3 if dow in [4, 5, 6] else 0.9))
            
            predicted_volume = Decimal(str(round(dow_avg, 2)))
            conf_lower = (predicted_volume * Decimal("0.85")).quantize(Decimal("0.01"))
            conf_upper = (predicted_volume * Decimal("1.15")).quantize(Decimal("0.01"))

            fc = AIDemandForecast(
                tenant_id=tenant_id,
                outlet_id=outlet_id,
                forecast_date=future_date,
                forecast_type="DAILY_SALES_VOLUME",
                target_id="ALL_ORDERS",
                target_name="Daily Total Order Count",
                predicted_value=predicted_volume,
                confidence_lower=conf_lower,
                confidence_upper=conf_upper,
                model_version="time_series_dow_v1",
            )
            session.add(fc)
            forecasts.append(fc)

        session.flush()
        return forecasts


class AIMenuEngineeringEngine:
    """Kasavana & Smith 4-Quadrant Menu Profitability Matrix."""

    @staticmethod
    def calculate_bcg_matrix(
        session: Session,
        tenant_id: uuid.UUID = DEFAULT_TENANT_ID,
        outlet_id: uuid.UUID = DEFAULT_OUTLET_ID,
    ) -> List[AIMenuEngineeringSnapshot]:
        # Fetch sales volume and revenue per item
        rows = session.execute(
            select(
                OrderItem.menu_item_id,
                MenuItem.name,
                func.sum(OrderItem.qty).label("total_qty"),
                func.sum(OrderItem.qty * OrderItem.unit_price).label("total_rev"),
                func.avg(OrderItem.unit_price).label("avg_price")
            ).join(Order, Order.id == OrderItem.order_id)
            .join(MenuItem, MenuItem.id == OrderItem.menu_item_id)
            .filter(
                Order.tenant_id == tenant_id,
                Order.outlet_id == outlet_id,
                Order.status != "cancelled"
            ).group_by(OrderItem.menu_item_id, MenuItem.name)
        ).all()

        if not rows:
            return []

        # Calculate averages for classification cutoffs
        total_items = len(rows)
        avg_volume = sum(int(r[2]) for r in rows) / float(total_items)

        # Baseline COGS estimation (30-35% typical food cost)
        item_stats = []
        for r in rows:
            m_id, name, qty, rev, price = r[0], r[1], int(r[2]), Decimal(str(r[3])), Decimal(str(r[4]))
            cogs = (rev * Decimal("0.32")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            margin = rev - cogs
            item_stats.append({
                "menu_item_id": m_id or uuid.uuid4(),
                "name": name,
                "qty": qty,
                "rev": rev,
                "cogs": cogs,
                "margin": margin,
            })

        avg_margin = sum(it["margin"] for it in item_stats) / Decimal(str(total_items))

        snapshots = []
        now = datetime.now(timezone.utc)

        for it in item_stats:
            is_high_volume = it["qty"] >= avg_volume
            is_high_margin = it["margin"] >= avg_margin

            if is_high_volume and is_high_margin:
                quadrant = "STAR"
                rec = "STAR: High popularity & high profitability. Retain recipe and maintain prime menu visibility."
            elif is_high_volume and not is_high_margin:
                quadrant = "PLOWHORSE"
                rec = "PLOWHORSE: High volume but lower margins. Consider modest 5-8% price adjustment or recipe portion tuning."
            elif not is_high_volume and is_high_margin:
                quadrant = "PUZZLE"
                rec = "PUZZLE: High profit margin but low order volume. Reposition on menu and feature in smart upsell prompts."
            else:
                quadrant = "DOG"
                rec = "DOG: Low volume & low margin. Consider recipe overhaul, ingredient substitution, or phased menu retirement."

            snap = AIMenuEngineeringSnapshot(
                tenant_id=tenant_id,
                outlet_id=outlet_id,
                snapshot_date=now,
                menu_item_id=it["menu_item_id"],
                item_name=it["name"],
                sales_volume=it["qty"],
                total_revenue=it["rev"],
                total_cogs=it["cogs"],
                gross_profit=it["margin"],
                food_cost_pct=Decimal("32.00"),
                popularity_index=float(it["qty"] / max(1.0, avg_volume)),
                margin_index=float(it["margin"] / max(Decimal("1.00"), avg_margin)),
                quadrant=quadrant,
                recommended_action=rec,
            )
            session.add(snap)
            snapshots.append(snap)

        session.flush()
        return snapshots


class AICustomerIntelligenceEngine:
    """Predictive customer churn modeling based on order interval decay."""

    @staticmethod
    def compute_churn_risks(
        session: Session,
        tenant_id: uuid.UUID = DEFAULT_TENANT_ID,
    ) -> List[AICustomerChurnRisk]:
        customers = session.execute(
            select(Customer).filter(
                Customer.tenant_id == tenant_id,
                Customer.total_orders > 0,
                Customer.last_visit_at.is_not(None)
            )
        ).scalars().all()

        now = datetime.now(timezone.utc)
        results = []

        for cust in customers:
            days_inactive = (now - cust.last_visit_at).days
            # Churn probability curve: sigmoid-like behavior past 21 days
            if days_inactive <= 14:
                prob = min(0.20, days_inactive * 0.01)
                tier = "LOW"
            elif days_inactive <= 30:
                prob = 0.20 + ((days_inactive - 14) * 0.02)
                tier = "MEDIUM"
            elif days_inactive <= 60:
                prob = 0.52 + ((days_inactive - 30) * 0.01)
                tier = "HIGH"
            else:
                prob = min(0.95, 0.82 + ((days_inactive - 60) * 0.003))
                tier = "CRITICAL"

            prob = round(prob, 2)

            risk_record = session.execute(
                select(AICustomerChurnRisk).filter_by(
                    tenant_id=tenant_id, customer_id=cust.id
                )
            ).scalar_one_or_none()

            if not risk_record:
                risk_record = AICustomerChurnRisk(
                    tenant_id=tenant_id,
                    customer_id=cust.id,
                    churn_probability=prob,
                    days_since_last_order=days_inactive,
                    predicted_ltv=Decimal(str(float(cust.total_spend) * 1.5)).quantize(Decimal("0.01")),
                    risk_tier=tier,
                    suggested_voucher_code="COMEBACK20" if tier in ["HIGH", "CRITICAL"] else None,
                )
                session.add(risk_record)
            else:
                risk_record.churn_probability = prob
                risk_record.days_since_last_order = days_inactive
                risk_record.risk_tier = tier
                if tier in ["HIGH", "CRITICAL"]:
                    risk_record.suggested_voucher_code = "COMEBACK20"

            results.append(risk_record)

        session.flush()
        return results


class AIMarketBasketEngine:
    """Item co-occurrence and association rule upsell recommendation engine."""

    @staticmethod
    def build_upsell_rules(
        session: Session,
        tenant_id: uuid.UUID = DEFAULT_TENANT_ID,
        outlet_id: uuid.UUID = DEFAULT_OUTLET_ID,
    ) -> List[AIMarketBasketRule]:
        # Fetch multi-item orders
        orders = session.execute(
            select(Order).filter(
                Order.tenant_id == tenant_id,
                Order.outlet_id == outlet_id,
                Order.status != "cancelled"
            ).order_by(Order.created_at.desc()).limit(200)
        ).scalars().all()

        order_ids = [o.id for o in orders]
        if not order_ids:
            return []

        items = session.execute(
            select(OrderItem.order_id, MenuItem.name)
            .join(MenuItem, MenuItem.id == OrderItem.menu_item_id)
            .filter(OrderItem.order_id.in_(order_ids))
        ).all()

        baskets = defaultdict(set)
        for ord_id, name in items:
            baskets[ord_id].add(name)

        pair_counts = Counter()
        single_counts = Counter()
        total_baskets = len(baskets)

        for basket in baskets.values():
            for item in basket:
                single_counts[item] += 1
            basket_list = sorted(list(basket))
            for i in range(len(basket_list)):
                for j in range(i + 1, len(basket_list)):
                    pair_counts[(basket_list[i], basket_list[j])] += 1

        rules = []
        for (item_a, item_b), count in pair_counts.most_common(15):
            support = round(count / float(total_baskets), 3)
            conf_a_b = round(count / float(single_counts[item_a]), 3)
            conf_b_a = round(count / float(single_counts[item_b]), 3)
            lift = round(conf_a_b / (single_counts[item_b] / float(total_baskets)), 2) if single_counts[item_b] > 0 else 1.0

            rule = AIMarketBasketRule(
                tenant_id=tenant_id,
                outlet_id=outlet_id,
                antecedent_items=[item_a],
                consequent_items=[item_b],
                support=support,
                confidence=conf_a_b,
                lift=lift,
                suggested_upsell_phrase=f"Frequently paired: Enjoy '{item_b}' alongside your '{item_a}'!",
                is_active=True,
            )
            session.add(rule)
            rules.append(rule)

        session.flush()
        return rules
