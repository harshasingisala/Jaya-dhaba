from __future__ import annotations
import uuid
from datetime import datetime, timezone
from sqlalchemy import select
from models import Voucher, VoucherRedemption


class VoucherError(Exception):
    pass


def check_voucher(session, *, tenant_id, code):
    code = code.strip().upper()
    voucher = session.execute(
        select(Voucher).where(Voucher.tenant_id == tenant_id, Voucher.code == code)
    ).scalar_one_or_none()
    if not voucher:
        raise VoucherError("Voucher not found or not recognized.")
    if voucher.status in ("redeemed", "cancelled", "expired"):
        raise VoucherError(f"Voucher is {voucher.status}.")
    expiry = voucher.expires_at
    if expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)
    if datetime.now(timezone.utc) > expiry:
        voucher.status = "expired"
        raise VoucherError("Voucher has expired.")
    if (voucher.current_value or 0) <= 0:
        raise VoucherError("Voucher has no remaining balance.")
    return voucher


def redeem_voucher(session, *, tenant_id, code, amount_paise, idempotency_key,
                   order_id=None, customer_id=None):
    existing = session.execute(
        select(VoucherRedemption).where(VoucherRedemption.idempotency_key == idempotency_key)
    ).scalar_one_or_none()
    if existing:
        return existing, existing.amount_paise
    code = code.strip().upper()
    voucher = session.execute(
        select(Voucher).where(Voucher.tenant_id == tenant_id, Voucher.code == code).with_for_update()
    ).scalar_one_or_none()
    if not voucher:
        raise VoucherError("Voucher not found or not recognized.")
    if voucher.status in ("redeemed", "cancelled", "expired"):
        raise VoucherError(f"Voucher is {voucher.status}.")
    expiry = voucher.expires_at
    if expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)
    if datetime.now(timezone.utc) > expiry:
        voucher.status = "expired"
        raise VoucherError("Voucher has expired.")
    current = voucher.current_value or 0
    if current <= 0:
        raise VoucherError("No remaining balance.")
    actual = min(amount_paise, current)
    voucher.current_value = current - actual
    if voucher.current_value == 0:
        voucher.status = "redeemed"
    log = VoucherRedemption(
        tenant_id=tenant_id, voucher_id=voucher.id, customer_id=customer_id,
        order_id=order_id, amount_paise=actual, idempotency_key=idempotency_key,
    )
    session.add(log)
    session.flush()
    return log, actual


def cancel_voucher(session, *, tenant_id, voucher_id):
    voucher = session.execute(
        select(Voucher).where(Voucher.id == voucher_id, Voucher.tenant_id == tenant_id)
    ).scalar_one_or_none()
    if not voucher:
        raise VoucherError("Voucher not found.")
    if voucher.status in ("redeemed", "cancelled"):
        raise VoucherError(f"Cannot cancel a {voucher.status} voucher.")
    voucher.status = "cancelled"
    voucher.current_value = 0
    return voucher
