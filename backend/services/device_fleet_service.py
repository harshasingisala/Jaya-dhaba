"""
Hardware Fleet Management & Device Pairing Protocol Service.
Manages POS/KDS terminals, short-lived 6-digit pairing PINs, heartbeats, and station printer routing.
"""

from __future__ import annotations

import hashlib
import logging
import secrets
import uuid
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional
from sqlalchemy import select, and_
from sqlalchemy.orm import Session

from models import (
    Device,
    DevicePairingCode,
    PrinterStationMapping,
    KitchenStation,
    Outlet,
)

logger = logging.getLogger(__name__)


class DeviceFleetService:
    """Production service for hardware terminal pairing, telemetry, and ESC/POS printer routing."""

    @staticmethod
    def generate_pairing_code(
        session: Session,
        tenant_id: uuid.UUID,
        outlet_id: uuid.UUID,
        device_type: str = "pos_terminal",
        device_name: str = "POS Station 1",
        validity_minutes: int = 15,
    ) -> DevicePairingCode:
        """Generates a secure 6-digit PIN for pairing a physical terminal to an outlet."""
        # 6-digit random code
        pin = f"{secrets.randbelow(900000) + 100000}"
        now = datetime.now(timezone.utc)
        expires_at = now + timedelta(minutes=validity_minutes)

        code_record = DevicePairingCode(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            pairing_pin=pin,
            device_type=device_type,
            device_name=device_name,
            expires_at=expires_at,
            is_used=False,
            created_at=now,
        )
        session.add(code_record)
        session.flush()
        return code_record

    @staticmethod
    def claim_pairing_code(
        session: Session,
        pairing_pin: str,
    ) -> Dict[str, Any]:
        """
        Terminal claims 6-digit PIN. Validates expiry, registers Device,
        and returns a permanent device token.
        """
        now = datetime.now(timezone.utc)
        code_record = session.execute(
            select(DevicePairingCode).where(
                and_(
                    DevicePairingCode.pairing_pin == pairing_pin.strip(),
                    DevicePairingCode.is_used == False,
                    DevicePairingCode.expires_at > now,
                )
            )
        ).scalars().first()

        if not code_record:
            raise ValueError("Invalid or expired device pairing code.")

        code_record.is_used = True

        raw_device_token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(raw_device_token.encode("utf-8")).hexdigest()

        device = Device(
            id=uuid.uuid4(),
            tenant_id=code_record.tenant_id,
            outlet_id=code_record.outlet_id,
            name=code_record.device_name,
            device_type=code_record.device_type,
            device_token_hash=token_hash,
            status="active",
            software_version="2.0.0",
            capabilities={"offline_orders": True, "bump_bar": True, "thermal_print": True},
            registered_at=now,
            last_seen_at=now,
        )
        session.add(device)
        session.flush()

        return {
            "device_id": str(device.id),
            "tenant_id": str(device.tenant_id),
            "outlet_id": str(device.outlet_id),
            "device_name": device.name,
            "device_token": raw_device_token,
            "status": "paired",
        }

    @staticmethod
    def record_heartbeat(
        session: Session,
        device_id: uuid.UUID,
        software_version: Optional[str] = None,
    ) -> Device:
        """Updates device telemetry and active status."""
        device = session.execute(
            select(Device).where(Device.id == device_id)
        ).scalars().first()
        if not device:
            raise ValueError(f"Device {device_id} not found.")

        device.last_seen_at = datetime.now(timezone.utc)
        if software_version:
            device.software_version = software_version
        session.flush()
        return device

    @staticmethod
    def map_printer(
        session: Session,
        tenant_id: uuid.UUID,
        outlet_id: uuid.UUID,
        printer_name: str,
        network_address: str,
        station_id: Optional[uuid.UUID] = None,
        paper_width_mm: int = 80,
        is_bill_printer: bool = False,
    ) -> PrinterStationMapping:
        """Configures a hardware receipt or KOT printer route."""
        mapping = session.execute(
            select(PrinterStationMapping).where(
                and_(
                    PrinterStationMapping.outlet_id == outlet_id,
                    PrinterStationMapping.station_id == station_id,
                    PrinterStationMapping.is_bill_printer == is_bill_printer,
                )
            )
        ).scalars().first()

        if not mapping:
            mapping = PrinterStationMapping(
                id=uuid.uuid4(),
                tenant_id=tenant_id,
                outlet_id=outlet_id,
                station_id=station_id,
                printer_name=printer_name,
                network_address=network_address,
                paper_width_mm=paper_width_mm,
                is_bill_printer=is_bill_printer,
                is_active=True,
            )
            session.add(mapping)
        else:
            mapping.printer_name = printer_name
            mapping.network_address = network_address
            mapping.paper_width_mm = paper_width_mm
            mapping.is_active = True

        session.flush()
        return mapping
