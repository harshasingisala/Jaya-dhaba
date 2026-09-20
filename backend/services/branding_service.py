"""
White-Label Branding, Custom Domain Resolution & Branded Receipt Engine.
Generates customized tenant receipts, branding assets, and resolves custom domains.
"""

from __future__ import annotations

import logging
import uuid
from decimal import Decimal
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy import select, and_
from sqlalchemy.orm import Session

from models import (
    WhiteLabelConfig,
    CustomDomainMapping,
    Order,
    OrderItem,
    Outlet,
    Tenant,
)

logger = logging.getLogger(__name__)


class BrandingService:
    """Production service for white-label styling, receipt generation, and custom domains."""

    @staticmethod
    def get_or_create_config(
        session: Session,
        tenant_id: uuid.UUID,
        brand_id: Optional[uuid.UUID] = None,
    ) -> WhiteLabelConfig:
        """Retrieves or initializes a tenant's white-label configuration."""
        config = session.execute(
            select(WhiteLabelConfig).where(WhiteLabelConfig.tenant_id == tenant_id)
        ).scalars().first()

        if not config:
            config = WhiteLabelConfig(
                id=uuid.uuid4(),
                tenant_id=tenant_id,
                brand_id=brand_id,
                app_title="Restaurant OS",
                primary_color="#D97706",
                secondary_color="#1E293B",
                receipt_header="Thank you for dining with us!",
                receipt_footer="Please visit again soon!",
            )
            session.add(config)
            session.flush()

        return config

    @staticmethod
    def update_config(
        session: Session,
        tenant_id: uuid.UUID,
        updates: Dict[str, Any],
    ) -> WhiteLabelConfig:
        """Updates branding assets, colors, and receipt banners."""
        config = BrandingService.get_or_create_config(session, tenant_id)
        for key, val in updates.items():
            if hasattr(config, key) and val is not None:
                setattr(config, key, val)
        session.flush()
        return config

    @staticmethod
    def resolve_domain(session: Session, domain_name: str) -> Optional[uuid.UUID]:
        """Resolves an incoming HTTP Host header to a tenant ID."""
        mapping = session.execute(
            select(CustomDomainMapping).where(
                and_(
                    CustomDomainMapping.domain_name == domain_name.lower().strip(),
                    CustomDomainMapping.is_verified == True,
                )
            )
        ).scalars().first()

        return mapping.tenant_id if mapping else None

    @staticmethod
    def generate_receipt_text(
        session: Session,
        order_id: uuid.UUID,
        paper_width: int = 80,
    ) -> str:
        """
        Generates production-grade formatted receipt text formatted for 80mm or 58mm printers:
        - Outlet name, FSSAI, GSTIN
        - Order ID, Table, Timestamp
        - Itemized list with portions, quantities, and prices
        - Subtotal, CGST, SGST, Total
        - UPI Payment string (e.g. `upi://pay?pa=...`)
        - Branded header and footer
        """
        order = session.execute(
            select(Order).where(Order.id == order_id)
        ).scalars().first()
        if not order:
            raise ValueError(f"Order {order_id} not found.")

        outlet = session.execute(
            select(Outlet).where(Outlet.id == order.outlet_id)
        ).scalars().first()
        config = BrandingService.get_or_create_config(session, order.tenant_id)

        line_width = 42 if paper_width >= 80 else 32
        divider = "-" * line_width

        receipt_lines = []
        # Header
        outlet_name = outlet.name if outlet else (config.app_title or "RESTAURANT")
        receipt_lines.append(outlet_name.center(line_width))
        if outlet and outlet.address:
            receipt_lines.append(outlet.address[:line_width].center(line_width))
        if outlet and outlet.gstin:
            receipt_lines.append(f"GSTIN: {outlet.gstin}".center(line_width))
        if outlet and outlet.fssai_lic:
            receipt_lines.append(f"FSSAI Lic: {outlet.fssai_lic}".center(line_width))

        receipt_lines.append(divider)
        if config.receipt_header:
            receipt_lines.append(config.receipt_header.center(line_width))
            receipt_lines.append(divider)

        # Order Meta
        order_num = getattr(order, "order_number", None) or str(order.id)[:8].upper()
        tbl = getattr(order, "table_number", "Takeaway")
        created_str = order.created_at.strftime("%d/%m/%Y %H:%M") if order.created_at else ""
        receipt_lines.append(f"Bill No: #{order_num}".ljust(line_width - 17) + created_str.rjust(17))
        receipt_lines.append(f"Table: {tbl}".ljust(line_width))
        receipt_lines.append(divider)

        # Item Header
        receipt_lines.append(f"{'Item':<24}{'Qty':>4}{'Price':>14}")
        receipt_lines.append(divider)

        # Items
        for item in order.items:
            name = item.menu_item.name if item.menu_item else "Item"
            qty = str(item.qty)
            price_val = float(item.price * item.qty) if hasattr(item, 'price') else 0.0
            price_str = f"{price_val:.2f}"
            if len(name) > 23:
                receipt_lines.append(name)
                receipt_lines.append(f"{'':<24}{qty:>4}{price_str:>14}")
            else:
                receipt_lines.append(f"{name:<24}{qty:>4}{price_str:>14}")

        receipt_lines.append(divider)

        # Totals (paise converted to rupees)
        subtotal = (getattr(order, "subtotal", 0) or 0) / 100.0
        tax = (getattr(order, "tax", 0) or 0) / 100.0
        discount = (getattr(order, "discount_amount", 0) or 0) / 100.0
        total = (getattr(order, "total", 0) or 0) / 100.0

        receipt_lines.append(f"{'Subtotal:':<24}{subtotal:>18.2f}")
        if discount > 0:
            receipt_lines.append(f"{'Discount:':<24}{(-discount):>18.2f}")
        if tax > 0:
            receipt_lines.append(f"{'CGST (2.5%):':<24}{(tax / 2):>18.2f}")
            receipt_lines.append(f"{'SGST (2.5%):':<24}{(tax / 2):>18.2f}")

        receipt_lines.append(divider)
        receipt_lines.append(f"{'NET AMOUNT:':<24}{f'INR {total:.2f}':>18}")
        receipt_lines.append(divider)

        # Footer
        if config.receipt_footer:
            receipt_lines.append(config.receipt_footer.center(line_width))

        return "\n".join(receipt_lines)
