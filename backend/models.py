import uuid
from decimal import Decimal
from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Table as SqlTable,
    Text,
    Uuid,
    UniqueConstraint,
    PrimaryKeyConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, synonym

DEFAULT_TENANT_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")
DEFAULT_GROUP_ID = uuid.UUID("00000000-0000-0000-0000-000000000002")
DEFAULT_BRAND_ID = uuid.UUID("00000000-0000-0000-0000-000000000003")
DEFAULT_OUTLET_ID = uuid.UUID("00000000-0000-0000-0000-000000000004")


class Base(DeclarativeBase):
    pass


class TenantScopedMixin:
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("tenants.id", ondelete="CASCADE"),
        default=DEFAULT_TENANT_ID,
        nullable=True,
        index=True,
    )


class OutletScopedMixin(TenantScopedMixin):
    outlet_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("outlets.id", ondelete="CASCADE"),
        default=DEFAULT_OUTLET_ID,
        nullable=True,
        index=True,
    )


class Tenant(Base):
    __tablename__ = "tenants"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    subdomain: Mapped[str] = mapped_column(String(60), unique=True, index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    groups = relationship("RestaurantGroup", back_populates="tenant", cascade="all, delete-orphan")
    outlets = relationship("Outlet", back_populates="tenant", cascade="all, delete-orphan")
    brands = relationship("Brand", back_populates="tenant", cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "id": str(self.id),
            "name": self.name,
            "subdomain": self.subdomain,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class RestaurantGroup(Base):
    __tablename__ = "restaurant_groups"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    tenant = relationship("Tenant", back_populates="groups")
    outlets = relationship("Outlet", back_populates="group")
    brands = relationship("Brand", back_populates="group")

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "name": self.name,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Brand(Base):
    __tablename__ = "brands"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id", ondelete="CASCADE"), index=True)
    group_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("restaurant_groups.id", ondelete="SET NULL"), nullable=True, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    code: Mapped[Optional[str]] = mapped_column(String(30), nullable=True, default="", server_default="")
    cuisine_type: Mapped[Optional[str]] = mapped_column(String(80), nullable=True, default="", server_default="")
    packaging_guidelines: Mapped[Optional[str]] = mapped_column(Text, nullable=True, default="", server_default="")
    status: Mapped[Optional[str]] = mapped_column(String(20), nullable=True, default="active", server_default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    tenant = relationship("Tenant", back_populates="brands")
    group = relationship("RestaurantGroup", back_populates="brands")
    outlets = relationship("Outlet", back_populates="brand")

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "group_id": str(self.group_id) if self.group_id else None,
            "name": self.name,
            "code": self.code or (self.name[:3].upper() if self.name else ""),
            "cuisine_type": self.cuisine_type or "",
            "packaging_guidelines": self.packaging_guidelines or "",
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Outlet(Base):
    __tablename__ = "outlets"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id", ondelete="CASCADE"), index=True)
    group_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("restaurant_groups.id", ondelete="SET NULL"), nullable=True, index=True)
    brand_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("brands.id", ondelete="SET NULL"), nullable=True, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    code: Mapped[str] = mapped_column(String(30), nullable=False)
    address: Mapped[str] = mapped_column(Text, default="")
    gstin: Mapped[str] = mapped_column(String(30), default="")
    fssai_lic: Mapped[str] = mapped_column(String(40), default="")
    phone: Mapped[str] = mapped_column(String(20), default="")
    status: Mapped[str] = mapped_column(String(20), default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    tenant = relationship("Tenant", back_populates="outlets")
    group = relationship("RestaurantGroup", back_populates="outlets")
    brand = relationship("Brand", back_populates="outlets")

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "group_id": str(self.group_id) if self.group_id else None,
            "brand_id": str(self.brand_id) if self.brand_id else None,
            "name": self.name,
            "code": self.code,
            "address": self.address,
            "gstin": self.gstin,
            "fssai_lic": self.fssai_lic,
            "phone": self.phone,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Device(Base, OutletScopedMixin):
    __tablename__ = "devices"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    device_type: Mapped[str] = mapped_column(String(50), nullable=False)  # pos_terminal, kds, receipt_printer, kitchen_printer, kiosk, scanner
    device_token_hash: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    status: Mapped[str] = mapped_column(String(20), default="active")  # active, revoked, pending_approval
    software_version: Mapped[str] = mapped_column(String(50), default="1.0.0")
    capabilities: Mapped[dict] = mapped_column(JSON, default=dict)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    registered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    revoked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)

    tenant = relationship("Tenant")
    outlet = relationship("Outlet")

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "outlet_id": str(self.outlet_id),
            "name": self.name,
            "device_type": self.device_type,
            "status": self.status,
            "software_version": self.software_version,
            "capabilities": self.capabilities,
            "last_seen_at": self.last_seen_at.isoformat() if self.last_seen_at else None,
            "registered_at": self.registered_at.isoformat() if self.registered_at else None,
            "revoked_at": self.revoked_at.isoformat() if self.revoked_at else None,
        }


class Permission(Base):
    __tablename__ = "permissions"
    
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(100), unique=True, index=True) # e.g. POS.VOID
    description: Mapped[str] = mapped_column(String(255), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    
    def to_dict(self):
        return {
            "id": str(self.id),
            "code": self.code,
            "description": self.description,
        }

class Role(Base, TenantScopedMixin):
    __tablename__ = "roles"
    
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100)) # e.g. "Store Manager"
    description: Mapped[str] = mapped_column(String(255), default="")
    is_system: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    
    permissions = relationship("RolePermission", back_populates="role", cascade="all, delete-orphan")
    
    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "name": self.name,
            "description": self.description,
            "is_system": self.is_system,
            "permissions": [p.permission.code for p in self.permissions if p.permission]
        }

class RolePermission(Base):
    __tablename__ = "role_permissions"
    __table_args__ = (
        UniqueConstraint("role_id", "permission_id", name="uq_role_permission"),
    )
    
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    role_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("roles.id", ondelete="CASCADE"), index=True)
    permission_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("permissions.id", ondelete="CASCADE"), index=True)
    
    role = relationship("Role", back_populates="permissions")
    permission = relationship("Permission")

class UserOutletAccess(Base, TenantScopedMixin):
    __tablename__ = "user_outlet_access"
    __table_args__ = (
        UniqueConstraint("user_id", "outlet_id", name="uq_user_outlet_access"),
    )
    
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    outlet_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("outlets.id", ondelete="CASCADE"), index=True)
    role_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("roles.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    
    user = relationship("User", back_populates="outlet_access")
    outlet = relationship("Outlet")
    role = relationship("Role")


class User(Base, OutletScopedMixin):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    phone: Mapped[str] = mapped_column(String(20), unique=True, index=True, nullable=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default="customer")  # owner, manager, staff, customer
    role_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("roles.id", ondelete="SET NULL"), nullable=True)
    loyalty_points: Mapped[int] = mapped_column(Integer, default=0)
    
    # Auth Hardening
    mfa_secret: Mapped[str] = mapped_column(String(32), nullable=True)
    mfa_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    login_attempts: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    deleted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)

    sessions = relationship("Session", back_populates="user", cascade="all, delete-orphan")
    orders = relationship("Order", back_populates="user", foreign_keys="[Order.user_id]")
    outlet_access = relationship("UserOutletAccess", back_populates="user", cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "id": str(self.id),
            "email": self.email,
            "phone": self.phone,
            "role": self.role,
            "role_id": str(self.role_id) if self.role_id else None,
            "loyalty_points": self.loyalty_points,
            "tenant_id": str(self.tenant_id) if getattr(self, "tenant_id", None) else str(DEFAULT_TENANT_ID),
            "outlet_id": str(self.outlet_id) if getattr(self, "outlet_id", None) else str(DEFAULT_OUTLET_ID),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Session(Base, OutletScopedMixin):
    __tablename__ = "sessions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    device_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("devices.id", ondelete="SET NULL"), nullable=True, index=True)
    refresh_token_hash: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked: Mapped[bool] = mapped_column(Boolean, default=False)
    
    # Metadata for Layer 5
    ip_address: Mapped[str] = mapped_column(String(45))
    user_agent: Mapped[str] = mapped_column(Text)
    device_fingerprint: Mapped[str] = mapped_column(String(255))
    
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    user = relationship("User", back_populates="sessions")


class KitchenStation(Base, OutletScopedMixin):
    __tablename__ = "kitchen_stations"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    code: Mapped[str] = mapped_column(String(30), unique=True)
    station_type: Mapped[str] = mapped_column(String(30), default="COOK")  # PREP, COOK, BAR, ASSEMBLY, EXPEDITER
    display_order: Mapped[int] = mapped_column(Integer, default=0)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    printer_ip: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    assigned_categories: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    def __init__(self, **kwargs):
        if "is_active" in kwargs and "active" not in kwargs:
            kwargs["active"] = kwargs.pop("is_active")
        if "code" not in kwargs and "name" in kwargs:
            kwargs["code"] = (kwargs["name"][:4].upper() + "-" + uuid.uuid4().hex[:4].upper())
        super().__init__(**kwargs)

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "outlet_id": str(self.outlet_id),
            "name": self.name,
            "code": self.code,
            "station_type": self.station_type,
            "display_order": self.display_order,
            "active": self.active,
            "printer_ip": self.printer_ip,
            "assigned_categories": self.assigned_categories or [],
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Floor(Base, OutletScopedMixin):
    __tablename__ = "floors"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    display_order: Mapped[int] = mapped_column(Integer, default=0)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    sections: Mapped[List["Section"]] = relationship(back_populates="floor", cascade="all, delete-orphan")

    def __init__(self, **kwargs):
        if "floor_number" in kwargs and "display_order" not in kwargs:
            kwargs["display_order"] = kwargs.pop("floor_number")
        if "is_active" in kwargs and "active" not in kwargs:
            kwargs["active"] = kwargs.pop("is_active")
        super().__init__(**kwargs)

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "outlet_id": str(self.outlet_id),
            "name": self.name,
            "display_order": self.display_order,
            "active": self.active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "sections": [s.to_dict() for s in self.sections] if self.sections else [],
        }


class Section(Base, OutletScopedMixin):
    __tablename__ = "sections"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    floor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("floors.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    display_order: Mapped[int] = mapped_column(Integer, default=0)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    floor: Mapped["Floor"] = relationship(back_populates="sections")
    tables: Mapped[List["RestaurantTable"]] = relationship(back_populates="section")

    def __init__(self, **kwargs):
        if "is_active" in kwargs and "active" not in kwargs:
            kwargs["active"] = kwargs.pop("is_active")
        super().__init__(**kwargs)

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "outlet_id": str(self.outlet_id),
            "floor_id": str(self.floor_id),
            "name": self.name,
            "display_order": self.display_order,
            "active": self.active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class MenuCategory(Base, TenantScopedMixin):
    __tablename__ = "menu_categories"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    outlet_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("outlets.id", ondelete="SET NULL"), nullable=True, index=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    display_order: Mapped[int] = mapped_column(Integer, default=0)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    station_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("kitchen_stations.id", ondelete="SET NULL"), nullable=True)
    
    # GST Logic
    cgst_rate: Mapped[float] = mapped_column(Float, default=2.5)  # Percentage
    sgst_rate: Mapped[float] = mapped_column(Float, default=2.5)  # Percentage

    items = relationship("MenuItem", back_populates="category")
    station = relationship("KitchenStation")

    def __init__(self, **kwargs):
        if "is_active" in kwargs and "active" not in kwargs:
            kwargs["active"] = kwargs.pop("is_active")
        super().__init__(**kwargs)

    is_active = synonym("active")

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "outlet_id": str(self.outlet_id) if self.outlet_id else None,
            "name": self.name,
            "display_order": self.display_order,
            "active": self.active,
            "station_id": str(self.station_id) if self.station_id else None,
            "cgst_rate": self.cgst_rate,
            "sgst_rate": self.sgst_rate,
        }


class MenuItem(Base, TenantScopedMixin):
    __tablename__ = "menu_items"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    outlet_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("outlets.id", ondelete="SET NULL"), nullable=True, index=True)
    category_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("menu_categories.id"))
    station_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("kitchen_stations.id", ondelete="SET NULL"), nullable=True)
    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[str] = mapped_column(Text, default="")
    price: Mapped[int] = mapped_column(Integer)  # In rupees
    image_url: Mapped[str] = mapped_column(String(500), default="")
    dietary_tags: Mapped[list] = mapped_column(JSON, default=list)
    available: Mapped[bool] = mapped_column(Boolean, default=True)
    
    # Detailed Info
    ingredients: Mapped[list] = mapped_column(JSON, default=list)
    chef_note: Mapped[str] = mapped_column(Text, default="")
    spice_level: Mapped[int] = mapped_column(Integer, default=0)
    calories: Mapped[int] = mapped_column(Integer, default=0)
    protein_g: Mapped[float] = mapped_column(Float, default=0.0)
    carbs_g: Mapped[float] = mapped_column(Float, default=0.0)
    fat_g: Mapped[float] = mapped_column(Float, default=0.0)
    
    # SLA & Operations
    prep_time_seconds: Mapped[int] = mapped_column(Integer, default=600)
    model_url: Mapped[str] = mapped_column(String(500), default="")
    video_url: Mapped[str] = mapped_column(String(500), default="")
    pairing_ids: Mapped[list] = mapped_column(JSON, default=list)
    
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    deleted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)

    category = relationship("MenuCategory", back_populates="items")
    inventory = relationship("InventoryItem", back_populates="menu_item")
    station = relationship("KitchenStation")
    portions = relationship("ItemPortion", back_populates="menu_item", cascade="all, delete-orphan", order_by="ItemPortion.display_order")
    modifier_group_links = relationship("MenuItemModifierGroup", back_populates="menu_item", cascade="all, delete-orphan", order_by="MenuItemModifierGroup.display_order")
    channel_pricings = relationship("ChannelPricing", back_populates="menu_item", cascade="all, delete-orphan")

    def __init__(self, **kwargs):
        if "is_available" in kwargs and "available" not in kwargs:
            kwargs["available"] = kwargs.pop("is_available")
        if "is_active" in kwargs and "available" not in kwargs:
            kwargs["available"] = kwargs.pop("is_active")
        if "active" in kwargs and "available" not in kwargs:
            kwargs["available"] = kwargs.pop("active")
        super().__init__(**kwargs)

    is_available = synonym("available")
    is_active = synonym("available")
    active = synonym("available")


class RestaurantTable(Base, OutletScopedMixin):
    __tablename__ = "tables"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    qr_token: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    label: Mapped[str] = mapped_column(String(50))
    capacity: Mapped[int] = mapped_column(Integer, default=4)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    qr_rotated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    active_order_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("orders.id", ondelete="SET NULL"), nullable=True)
    floor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("floors.id", ondelete="SET NULL"), nullable=True)
    section_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("sections.id", ondelete="SET NULL"), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="AVAILABLE")  # AVAILABLE, OCCUPIED, RESERVED, BILLED, CLEANING, BLOCKED
    shape: Mapped[str] = mapped_column(String(20), default="square")  # square, round, rectangle
    x: Mapped[int] = mapped_column(Integer, default=0)
    y: Mapped[int] = mapped_column(Integer, default=0)
    width: Mapped[int] = mapped_column(Integer, default=100)
    height: Mapped[int] = mapped_column(Integer, default=100)
    rotation: Mapped[int] = mapped_column(Integer, default=0)
    occupied_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    reserved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    merged_into_table_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tables.id", ondelete="SET NULL"), nullable=True)

    floor: Mapped["Floor"] = relationship("Floor")
    section: Mapped["Section"] = relationship("Section", back_populates="tables")
    merged_into_table = relationship("RestaurantTable", remote_side=[id])
    active_order = relationship("Order", foreign_keys=[active_order_id])

    def __init__(self, **kwargs):
        if "table_number" in kwargs and "label" not in kwargs:
            kwargs["label"] = kwargs.pop("table_number")
        if "qr_token" not in kwargs or not kwargs["qr_token"]:
            import secrets
            kwargs["qr_token"] = f"qr_{secrets.token_urlsafe(16)}"
        super().__init__(**kwargs)

    @property
    def table_number(self) -> str:
        return self.label

    @table_number.setter
    def table_number(self, value: str) -> None:
        self.label = value

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "outlet_id": str(self.outlet_id),
            "label": self.label,
            "table_number": self.label,
            "display_name": self.label,
            "capacity": self.capacity,
            "active": self.active,
            "status": self.status or "AVAILABLE",
            "shape": self.shape or "square",
            "x": self.x or 0,
            "y": self.y or 0,
            "width": self.width or 100,
            "height": self.height or 100,
            "rotation": self.rotation or 0,
            "floor_id": str(self.floor_id) if self.floor_id else None,
            "section_id": str(self.section_id) if self.section_id else None,
            "active_order_id": str(self.active_order_id) if self.active_order_id else None,
            "merged_into_table_id": str(self.merged_into_table_id) if self.merged_into_table_id else None,
            "occupied_at": self.occupied_at.isoformat() if self.occupied_at else None,
            "reserved_at": self.reserved_at.isoformat() if self.reserved_at else None,
            "qr_token": self.qr_token,
        }


class Shift(Base, OutletScopedMixin):
    __tablename__ = "shifts"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    opened_by_name: Mapped[str] = mapped_column(String(100), default="Cashier")
    opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    closed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    opening_cash: Mapped[int] = mapped_column(Integer, default=0)
    closing_cash_declared: Mapped[int] = mapped_column(Integer, nullable=True)
    closing_cash_expected: Mapped[int] = mapped_column(Integer, nullable=True)
    total_sales_cash: Mapped[int] = mapped_column(Integer, default=0)
    total_sales_online: Mapped[int] = mapped_column(Integer, default=0)
    total_orders_count: Mapped[int] = mapped_column(Integer, default=0)
    variance: Mapped[int] = mapped_column(Integer, default=0)
    notes: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default="open")  # open, closed

    cash_movements: Mapped[List["CashMovement"]] = relationship(back_populates="shift", cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "outlet_id": str(self.outlet_id),
            "user_id": str(self.user_id) if self.user_id else None,
            "opened_by_name": self.opened_by_name,
            "opened_at": self.opened_at.isoformat() if self.opened_at else None,
            "closed_at": self.closed_at.isoformat() if self.closed_at else None,
            "opening_cash": self.opening_cash,
            "closing_cash_declared": self.closing_cash_declared,
            "closing_cash_expected": self.closing_cash_expected,
            "total_sales_cash": self.total_sales_cash,
            "total_sales_online": self.total_sales_online,
            "total_orders_count": self.total_orders_count,
            "variance": self.variance,
            "notes": self.notes,
            "status": self.status,
        }


class CashMovement(Base, OutletScopedMixin):
    __tablename__ = "cash_movements"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    shift_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("shifts.id", ondelete="CASCADE"), index=True)
    order_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("orders.id", ondelete="SET NULL"), nullable=True)
    amount: Mapped[int] = mapped_column(Integer)
    type: Mapped[str] = mapped_column(String(20))  # OPENING, SALE, REFUND, ADDITION, DROP, PAYOUT
    reason: Mapped[str] = mapped_column(Text)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_by_name: Mapped[str] = mapped_column(String(100), default="Staff")
    authorized_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    authorized_by_name: Mapped[str] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    shift: Mapped["Shift"] = relationship(back_populates="cash_movements")

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "outlet_id": str(self.outlet_id),
            "shift_id": str(self.shift_id),
            "order_id": str(self.order_id) if self.order_id else None,
            "amount": self.amount,
            "type": self.type,
            "reason": self.reason,
            "created_by": str(self.created_by) if self.created_by else None,
            "created_by_name": self.created_by_name,
            "authorized_by": str(self.authorized_by) if self.authorized_by else None,
            "authorized_by_name": self.authorized_by_name,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Order(Base, OutletScopedMixin):
    __tablename__ = "orders"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    order_number: Mapped[int] = mapped_column(Integer, unique=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=True)
    table_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tables.id"), nullable=True)  # Optional for online/delivery orders
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending, confirmed, preparing, ready, served, cancelled
    prep_stage: Mapped[str] = mapped_column(String(20), default="placed") # placed, prepping, plating, served
    occasion: Mapped[str] = mapped_column(String(50), default="") # birthday, anniversary, etc.
    
    idempotency_key: Mapped[str] = mapped_column(String(100), unique=True)
    version: Mapped[int] = mapped_column(Integer, default=1)  # Optimistic Locking
    inventory_deducted: Mapped[bool] = mapped_column(Boolean, default=False)
    
    # Financials (in rupees)
    subtotal: Mapped[int] = mapped_column(Integer)
    tax: Mapped[int] = mapped_column(Integer)
    total: Mapped[int] = mapped_column(Integer)
    loyalty_discount: Mapped[int] = mapped_column(Integer, default=0)
    customer_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("customers.id", ondelete="SET NULL"), nullable=True, index=True)
    refunded_amount: Mapped[int] = mapped_column(Integer, default=0)
    
    # Guest Info (if not logged in)
    guest_name: Mapped[str] = mapped_column(String(100), default="")
    guest_phone: Mapped[str] = mapped_column(String(20), default="")
    
    public_token_hash: Mapped[str] = mapped_column(String(255))
    order_type: Mapped[str] = mapped_column(String(20), default="dine_in")  # dine_in, pickup, delivery
    source: Mapped[str] = mapped_column(String(20), default="customer")
    channel: Mapped[str] = mapped_column(String(50), default="direct") # direct, zomato, swiggy, whatsapp
    channel_order_id: Mapped[str] = mapped_column(String(100), nullable=True, index=True)
    payment_method: Mapped[str] = mapped_column(String(20), default="")
    payment_status: Mapped[str] = mapped_column(String(20), default="unpaid")
    pickup_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    
    # POS Fast Counter Fields
    channel: Mapped[str] = mapped_column(String(30), default="dine_in")
    discount_amount: Mapped[int] = mapped_column(Integer, default=0)
    discount_reason: Mapped[str] = mapped_column(String(100), default="")
    parcel_charge: Mapped[int] = mapped_column(Integer, default=0)
    round_off: Mapped[int] = mapped_column(Integer, default=0)
    paid_cash: Mapped[int] = mapped_column(Integer, default=0)
    paid_online: Mapped[int] = mapped_column(Integer, default=0)
    change_returned: Mapped[int] = mapped_column(Integer, default=0)
    waiter_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    cashier_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    cashier_name: Mapped[str] = mapped_column(String(100), default="")
    waiter_name: Mapped[str] = mapped_column(String(100), default="")
    shift_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("shifts.id"), nullable=True)
    brand_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("brands.id", ondelete="SET NULL"), nullable=True, index=True)
    brand_name: Mapped[str] = mapped_column(String(100), default="")
    
    status_history: Mapped[list] = mapped_column(JSON, default=list)
    confirmed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    preparing_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    served_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False)
    archived_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    user: Mapped["User"] = relationship(back_populates="orders", foreign_keys=[user_id])
    table = relationship("RestaurantTable", foreign_keys=[table_id])
    items: Mapped[List["OrderItem"]] = relationship(back_populates="order", cascade="all, delete-orphan")
    payment = relationship("Payment", back_populates="order")
    payments: Mapped[List["OrderPayment"]] = relationship(back_populates="order", cascade="all, delete-orphan")
    split_charges: Mapped[List["SplitCharge"]] = relationship(back_populates="order", cascade="all, delete-orphan")
    splits: Mapped[List["OrderSplit"]] = relationship(back_populates="order", cascade="all, delete-orphan")
    refunds: Mapped[List["OrderRefund"]] = relationship(back_populates="order", cascade="all, delete-orphan")
    kots: Mapped[List["KOT"]] = relationship(back_populates="order", cascade="all, delete-orphan")

    def __init__(self, **kwargs):
        if "total_amount" in kwargs and "total" not in kwargs:
            kwargs["total"] = kwargs.pop("total_amount")
        if "order_number" in kwargs and isinstance(kwargs["order_number"], str):
            import hashlib
            h = int(hashlib.md5(kwargs["order_number"].encode()).hexdigest()[:7], 16)
            kwargs["order_number"] = h
        elif "order_number" not in kwargs:
            import random
            kwargs["order_number"] = random.randint(100000, 999999)
        if "subtotal" not in kwargs and "total" in kwargs:
            kwargs["subtotal"] = kwargs["total"]
        if "tax" not in kwargs:
            kwargs["tax"] = 0
        if "idempotency_key" not in kwargs:
            kwargs["idempotency_key"] = str(uuid.uuid4())
        if "public_token_hash" not in kwargs:
            kwargs["public_token_hash"] = str(uuid.uuid4())
        super().__init__(**kwargs)

    @property
    def total_amount(self) -> int:
        return self.total

    @total_amount.setter
    def total_amount(self, value: int):
        self.total = value

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "outlet_id": str(self.outlet_id),
            "order_number": self.order_number,
            "status": self.status,
            "is_archived": bool(self.is_archived),
            "subtotal": int(self.subtotal or 0),
            "tax": int(self.tax or 0),
            "total": int(self.total or 0),
            "items": [
                {
                    "id": str(item.id),
                    "menu_item_id": str(item.menu_item_id),
                    "name": item.menu_item.name if item.menu_item else "",
                    "qty": item.qty,
                    "unit_price": item.unit_price,
                    "base_unit_price": getattr(item, "base_unit_price", 0) or item.unit_price,
                    "portion_name": getattr(item, "portion_name", "") or "",
                    "special_note": item.special_note,
                    "modifiers": [m.to_dict() for m in item.modifiers] if getattr(item, "modifiers", None) else [],
                }
                for item in self.items
            ],
            "customer_name": self.guest_name,
            "customer_phone": self.guest_phone,
            "guest_name": self.guest_name,
            "guest_phone": self.guest_phone,
            "order_type": self.order_type,
            "channel": getattr(self, "channel", "dine_in") or "dine_in",
            "source": self.source,
            "payment_method": self.payment_method,
            "payment_status": self.payment_status,
            "discount_amount": int(getattr(self, "discount_amount", 0) or 0),
            "discount_reason": getattr(self, "discount_reason", "") or "",
            "parcel_charge": int(getattr(self, "parcel_charge", 0) or 0),
            "round_off": int(getattr(self, "round_off", 0) or 0),
            "paid_cash": int(getattr(self, "paid_cash", 0) or 0),
            "paid_online": int(getattr(self, "paid_online", 0) or 0),
            "change_returned": int(getattr(self, "change_returned", 0) or 0),
            "waiter_name": getattr(self, "waiter_name", "") or "",
            "cashier_name": getattr(self, "cashier_name", "") or "",
            "shift_id": str(self.shift_id) if getattr(self, "shift_id", None) else None,
            "table_id": str(self.table_id) if self.table_id else None,
            "table_label": self.table.label if self.table else None,
            "table": self.table.label if self.table else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "preparing_at": self.preparing_at.isoformat() if self.preparing_at else None,
            "served_at": self.served_at.isoformat() if self.served_at else None,
            "brand_id": str(self.brand_id) if getattr(self, "brand_id", None) else None,
            "brand_name": getattr(self, "brand_name", "") or "",
            "archived_at": self.archived_at.isoformat() if self.archived_at else None,
        }


class OrderNumberCounter(Base, OutletScopedMixin):
    __tablename__ = "order_number_counter"
    __table_args__ = (PrimaryKeyConstraint("tenant_id", "outlet_id", "name"),)

    name: Mapped[str] = mapped_column(String(40))
    next_value: Mapped[int] = mapped_column(Integer, nullable=False)


class OrderItem(Base, OutletScopedMixin):
    __tablename__ = "order_items"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    order_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"))
    menu_item_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("menu_items.id"))
    qty: Mapped[int] = mapped_column(Integer)
    unit_price: Mapped[int] = mapped_column(Integer)
    base_unit_price: Mapped[int] = mapped_column(Integer, default=0)
    portion_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("item_portions.id", ondelete="SET NULL"), nullable=True)
    portion_name: Mapped[str] = mapped_column(String(50), default="")
    special_note: Mapped[str] = mapped_column(Text, default="")
    is_addon: Mapped[bool] = mapped_column(Boolean, default=False)
    addon_added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    ready_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)

    order = relationship("Order", back_populates="items")
    menu_item = relationship("MenuItem")
    modifiers = relationship("OrderItemModifier", back_populates="order_item", cascade="all, delete-orphan")
    portion = relationship("ItemPortion")

    def __init__(self, **kwargs):
        if "quantity" in kwargs and "qty" not in kwargs:
            kwargs["qty"] = kwargs.pop("quantity")
        if "notes" in kwargs and "special_note" not in kwargs:
            kwargs["special_note"] = kwargs.pop("notes")
        kwargs.pop("name", None)
        kwargs.pop("total_price", None)
        super().__init__(**kwargs)

    @property
    def quantity(self) -> int:
        return self.qty

    @quantity.setter
    def quantity(self, val: int):
        self.qty = val

    @property
    def name(self) -> str:
        return self.menu_item.name if self.menu_item else ""

    @property
    def notes(self) -> str:
        return self.special_note

    @notes.setter
    def notes(self, val: str):
        self.special_note = val

    @property
    def total_price(self) -> float:
        return float((self.unit_price or 0) * (self.qty or 0))



class KOT(Base, OutletScopedMixin):
    __tablename__ = "kots"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    kot_number: Mapped[int] = mapped_column(Integer, unique=True, index=True)
    order_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), index=True)
    station_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("kitchen_stations.id", ondelete="RESTRICT"), index=True)
    table_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tables.id", ondelete="SET NULL"), nullable=True)
    waiter_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    waiter_name: Mapped[str] = mapped_column(String(100), default="")
    kot_type: Mapped[str] = mapped_column(String(20), default="REGULAR")  # REGULAR, ADDON, REFIRE
    status: Mapped[str] = mapped_column(String(20), default="PENDING")    # PENDING, PREPARING, READY, SERVED, CANCELLED
    priority: Mapped[str] = mapped_column(String(20), default="NORMAL")  # NORMAL, HIGH, VIP, REFIRE
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    ready_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    served_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    cancel_reason: Mapped[str] = mapped_column(Text, default="")

    order: Mapped["Order"] = relationship("Order", back_populates="kots")
    station: Mapped["KitchenStation"] = relationship("KitchenStation")
    table: Mapped["RestaurantTable"] = relationship("RestaurantTable")
    items: Mapped[List["KOTItem"]] = relationship("KOTItem", back_populates="kot", cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "outlet_id": str(self.outlet_id),
            "kot_number": self.kot_number,
            "order_id": str(self.order_id),
            "order_number": self.order.order_number if self.order else None,
            "station_id": str(self.station_id),
            "station_name": self.station.name if self.station else None,
            "station_code": self.station.code if self.station else None,
            "table_id": str(self.table_id) if self.table_id else None,
            "table_label": self.table.label if self.table else (self.order.table.label if (self.order and self.order.table) else None),
            "waiter_id": str(self.waiter_id) if self.waiter_id else None,
            "waiter_name": self.waiter_name or (self.order.waiter_name if self.order else ""),
            "kot_type": self.kot_type,
            "status": self.status,
            "priority": self.priority,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "ready_at": self.ready_at.isoformat() if self.ready_at else None,
            "served_at": self.served_at.isoformat() if self.served_at else None,
            "cancelled_at": self.cancelled_at.isoformat() if self.cancelled_at else None,
            "cancel_reason": self.cancel_reason,
            "items": [item.to_dict() for item in self.items] if self.items else [],
        }


class KOTItem(Base, OutletScopedMixin):
    __tablename__ = "kot_items"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    kot_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("kots.id", ondelete="CASCADE"), index=True)
    order_item_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("order_items.id", ondelete="CASCADE"))
    menu_item_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("menu_items.id", ondelete="RESTRICT"))
    quantity: Mapped[int] = mapped_column(Integer)
    notes: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default="PENDING")  # PENDING, PREPARING, READY, SERVED, CANCELLED
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    ready_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)

    kot: Mapped["KOT"] = relationship("KOT", back_populates="items")
    order_item: Mapped["OrderItem"] = relationship("OrderItem")
    menu_item: Mapped["MenuItem"] = relationship("MenuItem")

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "outlet_id": str(self.outlet_id),
            "kot_id": str(self.kot_id),
            "order_item_id": str(self.order_item_id),
            "menu_item_id": str(self.menu_item_id),
            "item_name": self.menu_item.name if self.menu_item else "",
            "quantity": self.quantity,
            "notes": self.notes,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "ready_at": self.ready_at.isoformat() if self.ready_at else None,
        }


class Payment(Base, OutletScopedMixin):
    __tablename__ = "payments"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    order_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("orders.id"), unique=True)
    
    # Gateway specific
    razorpay_payment_id: Mapped[str] = mapped_column(String(100), unique=True, nullable=True)
    razorpay_order_id: Mapped[str] = mapped_column(String(100), unique=True, nullable=True)
    stripe_payment_intent_id: Mapped[str] = mapped_column(String(100), unique=True, nullable=True)
    stripe_event_id: Mapped[str] = mapped_column(String(100), nullable=True)
    
    amount: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending, completed, failed, refunded
    failure_reason: Mapped[str] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    order: Mapped["Order"] = relationship(back_populates="payment")


class OrderSplit(Base, OutletScopedMixin):
    __tablename__ = "order_splits"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    order_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), index=True)
    split_number: Mapped[int] = mapped_column(Integer, nullable=False)
    split_mode: Mapped[str] = mapped_column(String(30), nullable=False)  # equal, item, quantity, percentage, custom, seat
    label: Mapped[str] = mapped_column(String(100), nullable=False)
    allocated_amount: Mapped[int] = mapped_column(Integer, nullable=False)
    paid_amount: Mapped[int] = mapped_column(Integer, default=0)
    remaining_amount: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="open")  # open, partially_paid, paid, cancelled
    seat_number: Mapped[str] = mapped_column(String(30), nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    order: Mapped["Order"] = relationship(back_populates="splits")
    items: Mapped[List["OrderSplitItem"]] = relationship(back_populates="split", cascade="all, delete-orphan")
    payments: Mapped[List["OrderPayment"]] = relationship(back_populates="split")

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "outlet_id": str(self.outlet_id),
            "order_id": str(self.order_id),
            "split_number": self.split_number,
            "split_mode": self.split_mode,
            "label": self.label,
            "allocated_amount": self.allocated_amount,
            "paid_amount": self.paid_amount,
            "remaining_amount": self.remaining_amount,
            "status": self.status,
            "seat_number": self.seat_number,
            "version": self.version,
            "items": [it.to_dict() for it in self.items] if getattr(self, "items", None) else [],
            "payments": [p.to_dict() for p in self.payments] if getattr(self, "payments", None) else [],
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class OrderSplitItem(Base, OutletScopedMixin):
    __tablename__ = "order_split_items"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    order_split_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("order_splits.id", ondelete="CASCADE"), index=True)
    order_item_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("order_items.id", ondelete="CASCADE"), index=True)
    allocated_qty: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    allocated_amount: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    split: Mapped["OrderSplit"] = relationship(back_populates="items")
    order_item: Mapped["OrderItem"] = relationship()

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "outlet_id": str(self.outlet_id),
            "order_split_id": str(self.order_split_id),
            "order_item_id": str(self.order_item_id),
            "allocated_qty": self.allocated_qty,
            "allocated_amount": self.allocated_amount,
            "item_name": self.order_item.menu_item.name if (getattr(self, "order_item", None) and getattr(self.order_item, "menu_item", None)) else "",
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class OrderPayment(Base, OutletScopedMixin):
    __tablename__ = "order_payments"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    order_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), index=True)
    split_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("order_splits.id", ondelete="SET NULL"), nullable=True, index=True)
    shift_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("shifts.id", ondelete="SET NULL"), nullable=True)
    method: Mapped[str] = mapped_column(String(30))  # cash, upi, card, razorpay, split
    provider: Mapped[str] = mapped_column(String(50), nullable=True)  # gpay, phonepe, paytm, edc_hdfc, razorpay
    amount: Mapped[int] = mapped_column(Integer)  # captured revenue
    tendered_amount: Mapped[int] = mapped_column(Integer)
    change_returned: Mapped[int] = mapped_column(Integer, default=0)
    refunded_amount: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(20), default="captured")  # captured, refunded, voided, pending, partially_refunded
    reference_number: Mapped[str] = mapped_column(String(100), nullable=True)
    idempotency_key: Mapped[str] = mapped_column(String(100), unique=True, nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    order: Mapped["Order"] = relationship(back_populates="payments")
    split: Mapped["OrderSplit"] = relationship(back_populates="payments")
    refunds: Mapped[List["OrderRefund"]] = relationship(back_populates="payment", cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "outlet_id": str(self.outlet_id),
            "order_id": str(self.order_id),
            "split_id": str(self.split_id) if self.split_id else None,
            "shift_id": str(self.shift_id) if self.shift_id else None,
            "method": self.method,
            "provider": self.provider,
            "amount": self.amount,
            "tendered_amount": self.tendered_amount,
            "change_returned": self.change_returned,
            "refunded_amount": getattr(self, "refunded_amount", 0) or 0,
            "status": self.status,
            "reference_number": self.reference_number,
            "idempotency_key": getattr(self, "idempotency_key", None),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class OrderRefund(Base, OutletScopedMixin):
    __tablename__ = "order_refunds"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    order_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), index=True)
    order_payment_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("order_payments.id", ondelete="CASCADE"), index=True)
    order_split_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("order_splits.id", ondelete="SET NULL"), nullable=True, index=True)
    amount: Mapped[int] = mapped_column(Integer, nullable=False)
    reason: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="completed")  # completed, failed
    created_by: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=True)
    created_by_name: Mapped[str] = mapped_column(String(100), nullable=True)
    authorized_by: Mapped[str] = mapped_column(String(100), nullable=True)
    provider_reference: Mapped[str] = mapped_column(String(100), nullable=True)
    idempotency_key: Mapped[str] = mapped_column(String(100), unique=True, nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    order: Mapped["Order"] = relationship(back_populates="refunds")
    payment: Mapped["OrderPayment"] = relationship(back_populates="refunds")
    split: Mapped["OrderSplit"] = relationship()

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "outlet_id": str(self.outlet_id),
            "order_id": str(self.order_id),
            "order_payment_id": str(self.order_payment_id),
            "order_split_id": str(self.order_split_id) if self.order_split_id else None,
            "amount": self.amount,
            "reason": self.reason,
            "status": self.status,
            "created_by": str(self.created_by) if self.created_by else None,
            "created_by_name": self.created_by_name,
            "authorized_by": self.authorized_by,
            "provider_reference": self.provider_reference,
            "idempotency_key": self.idempotency_key,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class SplitCharge(Base, OutletScopedMixin):
    __tablename__ = "split_charges"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    order_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    phone: Mapped[str] = mapped_column(String(20), nullable=True)
    amount: Mapped[int] = mapped_column(Integer)
    razorpay_link_id: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    short_url: Mapped[str] = mapped_column(String(500))
    status: Mapped[str] = mapped_column(String(20), default="pending")
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    order: Mapped["Order"] = relationship(back_populates="split_charges")


class LoyaltyLedger(Base, TenantScopedMixin):
    __tablename__ = "loyalty_ledger"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    outlet_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("outlets.id", ondelete="SET NULL"), nullable=True, index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=True)
    order_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("orders.id"), nullable=True)
    delta: Mapped[int] = mapped_column(Integer)
    balance_after: Mapped[int] = mapped_column(Integer, default=0)
    reason: Mapped[str] = mapped_column(String(100), default="earn")  # earn, redeem, adjust
    # Phase 3C extensions
    event_type: Mapped[str] = mapped_column(String(30), default="EARN", index=True)
    # EARN | REDEEM | ADJUSTMENT | EXPIRY | REFUND_REVERSAL | BONUS | CORRECTION
    idempotency_key: Mapped[Optional[str]] = mapped_column(String(120), unique=True, nullable=True, index=True)
    actor_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    customer_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, nullable=True, index=True)  # FK to customers after migration
    metadata_: Mapped[dict] = mapped_column("metadata", JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True)

    @property
    def actor(self) -> Optional[str]:
        if self.metadata_ and "actor" in self.metadata_:
            return self.metadata_["actor"]
        return str(self.actor_id) if self.actor_id else None

    @actor.setter
    def actor(self, val: str):
        if self.metadata_ is None:
            self.metadata_ = {}
        self.metadata_["actor"] = val


class InventoryItem(Base, OutletScopedMixin):
    __tablename__ = "inventory_items"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    menu_item_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("menu_items.id"), unique=True)
    quantity: Mapped[float] = mapped_column(Float, default=0.0)
    reorder_level: Mapped[float] = mapped_column(Float, default=10.0)
    unit: Mapped[str] = mapped_column(String(20), default="units") # units, kg, ltr
    
    menu_item = relationship("MenuItem", back_populates="inventory")


class StockTransaction(Base, OutletScopedMixin):
    __tablename__ = "stock_transactions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    inventory_item_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("inventory_items.id"))
    order_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("orders.id", ondelete="SET NULL"), nullable=True)
    reference_key: Mapped[str] = mapped_column(String(120), unique=True, nullable=True, index=True)
    delta: Mapped[float] = mapped_column(Float)
    type: Mapped[str] = mapped_column(String(20))  # addition, deduction, correction
    reason: Mapped[str] = mapped_column(Text)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class AuditLog(Base, OutletScopedMixin):
    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    action: Mapped[str] = mapped_column(String(100))
    entity_type: Mapped[str] = mapped_column(String(50))
    entity_id: Mapped[str] = mapped_column(String(100))
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    ip_address: Mapped[str] = mapped_column(String(45), default="127.0.0.1")
    user_agent: Mapped[str] = mapped_column(Text, default="")

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    def __init__(self, **kwargs):
        if "actor_id" in kwargs and "user_id" not in kwargs:
            kwargs["user_id"] = kwargs.pop("actor_id")
        elif "actor_id" in kwargs:
            kwargs.pop("actor_id")

        if "event_type" in kwargs and "action" not in kwargs:
            kwargs["action"] = kwargs.pop("event_type")
        elif "event_type" in kwargs:
            kwargs.pop("event_type")

        if "entity_name" in kwargs and "entity_type" not in kwargs:
            kwargs["entity_type"] = kwargs.pop("entity_name")
        elif "entity_name" in kwargs:
            kwargs.pop("entity_name")

        if "details" in kwargs and "payload" not in kwargs:
            kwargs["payload"] = kwargs.pop("details")
        elif "details" in kwargs:
            kwargs.pop("details")

        super().__init__(**kwargs)

    def to_dict(self):
        return {
            "id": self.id,
            "tenant_id": str(self.tenant_id) if getattr(self, "tenant_id", None) else None,
            "outlet_id": str(self.outlet_id) if getattr(self, "outlet_id", None) else None,
            "user_id": str(self.user_id) if self.user_id else None,
            "action": self.action,
            "entity_type": self.entity_type,
            "entity_id": self.entity_id,
            "payload": self.payload or {},
            "ip_address": self.ip_address,
            "user_agent": self.user_agent,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Campaign(Base, TenantScopedMixin):
    """Promo code / coupon table (NOTE: despite the name, this is a coupon table, not a campaign engine).
    Marketing campaigns live in MarketingCampaign."""
    __tablename__ = "campaigns"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    outlet_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("outlets.id", ondelete="SET NULL"), nullable=True, index=True)
    code: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(255))
    type: Mapped[str] = mapped_column(String(20))  # percentage, fixed
    value: Mapped[int] = mapped_column(Integer)
    min_order_value: Mapped[int] = mapped_column(Integer, default=0)
    start_date: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    end_date: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    usage_limit: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, default=1000)
    usage_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    # Phase 3C extensions
    per_customer_usage_limit: Mapped[int] = mapped_column(Integer, default=1)
    applicable_channels: Mapped[list] = mapped_column(JSON, default=list)  # [] = all channels
    applicable_outlet_ids: Mapped[list] = mapped_column(JSON, default=list)  # [] = all outlets
    stacking_group: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)  # same group = mutually exclusive


class Reservation(Base, OutletScopedMixin):
    __tablename__ = "reservations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=True)
    table_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tables.id"))
    party_size: Mapped[int] = mapped_column(Integer)
    reserved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    duration_minutes: Mapped[int] = mapped_column(Integer, default=120)
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending, confirmed, cancelled
    guest_name: Mapped[str] = mapped_column(String(120))
    guest_phone: Mapped[str] = mapped_column(String(40))
    celebration_type: Mapped[str] = mapped_column(String(50))
    idempotency_key: Mapped[str] = mapped_column(String(100), unique=True)
    request_hash: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class DishRating(Base, OutletScopedMixin):
    __tablename__ = "dish_ratings"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    order_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("orders.id"))
    menu_item_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("menu_items.id"))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    rating: Mapped[int] = mapped_column(Integer)  # 1-5
    comment: Mapped[str] = mapped_column(Text)
    photo_url: Mapped[str] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class Voucher(Base, TenantScopedMixin):
    __tablename__ = "vouchers"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    outlet_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("outlets.id", ondelete="SET NULL"), nullable=True, index=True)
    code: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    initial_value: Mapped[int] = mapped_column(Integer)
    current_value: Mapped[int] = mapped_column(Integer)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    # Phase 3C extensions
    status: Mapped[str] = mapped_column(String(20), default="active", index=True)
    # issued, active, redeemed, expired, cancelled
    customer_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, nullable=True, index=True)  # FK to customers
    per_customer_limit: Mapped[int] = mapped_column(Integer, default=1)
    applicable_channels: Mapped[list] = mapped_column(JSON, default=list)


class Referral(Base, TenantScopedMixin):
    __tablename__ = "referrals"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    referrer_user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id"))
    referral_code: Mapped[str] = mapped_column(String(20), unique=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    # Reward tracking (legacy physical card system, preserved)
    reward_card_id: Mapped[Optional[str]] = mapped_column(String(100), unique=True, nullable=True)
    reward_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    reward_claimed: Mapped[bool] = mapped_column(Boolean, default=False)
    reward_redeemed: Mapped[bool] = mapped_column(Boolean, default=False)
    redeemed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    redeemed_by_admin: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("users.id"), nullable=True)
    # Phase 3C extensions
    referred_customer_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, nullable=True, index=True)  # FK to customers
    qualification_event: Mapped[str] = mapped_column(String(50), default="first_settled_order")
    qualified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    reward_issued_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    idempotency_key: Mapped[Optional[str]] = mapped_column(String(120), unique=True, nullable=True, index=True)


class SiteSetting(Base):
    __tablename__ = "site_settings"

    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[str] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))


class PricingRule(Base, TenantScopedMixin):
    __tablename__ = "pricing_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    outlet_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("outlets.id", ondelete="SET NULL"), nullable=True, index=True)
    name: Mapped[str] = mapped_column(String(255))
    days_of_week: Mapped[list] = mapped_column(JSON, default=list) # [0,1,2,3,4,5,6]
    start_time: Mapped[str] = mapped_column(String(10)) # "HH:MM"
    end_time: Mapped[str] = mapped_column(String(10)) # "HH:MM"
    discount_type: Mapped[str] = mapped_column(String(20)) # percentage, fixed
    discount_value: Mapped[int] = mapped_column(Integer)
    applies_to: Mapped[str] = mapped_column(String(20)) # all, category, item
    applies_to_ids: Mapped[list] = mapped_column(JSON, default=list)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class PairingRule(Base, TenantScopedMixin):
    __tablename__ = "pairing_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    outlet_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("outlets.id", ondelete="SET NULL"), nullable=True, index=True)
    trigger_item_id: Mapped[int] = mapped_column(Integer)
    trigger_category: Mapped[str] = mapped_column(String(100))
    suggested_item_ids: Mapped[list] = mapped_column(JSON, default=list)
    priority: Mapped[int] = mapped_column(Integer, default=0)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class Feedback(Base, OutletScopedMixin):
    __tablename__ = "feedback"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(Integer, index=True)
    rating: Mapped[int] = mapped_column(Integer)
    comment: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class ChatLog(Base, TenantScopedMixin):
    __tablename__ = "chat_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=True)
    session_id: Mapped[str] = mapped_column(String(120), index=True)
    role: Mapped[str] = mapped_column(String(20)) # user, assistant
    message: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class CustomerEscalation(Base, OutletScopedMixin):
    __tablename__ = "customer_escalations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(String(120), index=True)
    table_no: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    customer_phone: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    customer_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    reason: Mapped[str] = mapped_column(String(255), default="Staff assistance requested via Jaya Chatbot")
    customer_message: Mapped[str] = mapped_column(Text)
    bot_reply: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="pending")  # pending, acknowledged, resolved
    resolution_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    resolved_by: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    def to_dict(self):
        return {
            "id": self.id,
            "session_id": self.session_id,
            "table_no": self.table_no,
            "customer_phone": self.customer_phone,
            "customer_name": self.customer_name,
            "reason": self.reason,
            "customer_message": self.customer_message,
            "bot_reply": self.bot_reply,
            "status": self.status,
            "resolution_notes": self.resolution_notes,
            "resolved_by": str(self.resolved_by) if self.resolved_by else None,
            "resolved_at": self.resolved_at.isoformat() if self.resolved_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "outlet_id": str(self.outlet_id) if self.outlet_id else None,
            "tenant_id": str(self.tenant_id) if self.tenant_id else None,
        }



class DailyClosure(Base, OutletScopedMixin):
    __tablename__ = "daily_closures"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    closed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    revenue: Mapped[int] = mapped_column(Integer, default=0)
    orders: Mapped[int] = mapped_column(Integer, default=0)
    closing_cash_declared: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    closing_cash_expected: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    variance: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, default=0, server_default="0")
    z_report_number: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    details: Mapped[dict] = mapped_column(JSON, nullable=True, default=dict)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True, default=lambda: datetime.now(timezone.utc))
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    def to_dict(self):
        return {
            "id": self.id,
            "tenant_id": str(self.tenant_id) if getattr(self, "tenant_id", None) else None,
            "outlet_id": str(self.outlet_id) if getattr(self, "outlet_id", None) else None,
            "closed_at": self.closed_at.isoformat() if self.closed_at else None,
            "revenue": self.revenue,
            "orders": self.orders,
            "closing_cash_declared": self.closing_cash_declared,
            "closing_cash_expected": self.closing_cash_expected,
            "variance": self.variance,
            "z_report_number": self.z_report_number,
            "details": self.details or {},
            "notes": self.notes or "",
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "created_by": str(self.created_by) if self.created_by else None,
        }


# ===========================================================================
# PHASE 3A.1: RELATIONAL PORTIONS, MODIFIERS, & CHANNEL PRICING
# ===========================================================================

class ItemPortion(Base, TenantScopedMixin):
    __tablename__ = "item_portions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    menu_item_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("menu_items.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(50), nullable=False)  # single, half, full, family, jumbo
    price: Mapped[int] = mapped_column(Integer, nullable=False)  # In rupees
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
    display_order: Mapped[int] = mapped_column(Integer, default=0)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    menu_item = relationship("MenuItem", back_populates="portions")

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id) if self.tenant_id else str(DEFAULT_TENANT_ID),
            "menu_item_id": str(self.menu_item_id),
            "name": self.name,
            "price": self.price,
            "is_default": self.is_default,
            "display_order": self.display_order,
            "active": self.active,
        }


class ModifierGroup(Base, TenantScopedMixin):
    __tablename__ = "modifier_groups"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    min_selection: Mapped[int] = mapped_column(Integer, default=0)
    max_selection: Mapped[int] = mapped_column(Integer, default=1)
    is_required: Mapped[bool] = mapped_column(Boolean, default=False)
    display_order: Mapped[int] = mapped_column(Integer, default=0)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    version: Mapped[int] = mapped_column(Integer, default=1)  # Optimistic concurrency
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    options = relationship("ModifierOption", back_populates="group", cascade="all, delete-orphan", order_by="ModifierOption.display_order")
    menu_item_links = relationship("MenuItemModifierGroup", back_populates="group", cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id) if self.tenant_id else str(DEFAULT_TENANT_ID),
            "name": self.name,
            "min_selection": self.min_selection,
            "max_selection": self.max_selection,
            "is_required": self.is_required,
            "display_order": self.display_order,
            "active": self.active,
            "version": self.version,
            "options": [opt.to_dict() for opt in self.options if opt.active] if self.options else [],
        }


class ModifierOption(Base, TenantScopedMixin):
    __tablename__ = "modifier_options"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    group_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("modifier_groups.id", ondelete="CASCADE"), index=True)
    station_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("kitchen_stations.id", ondelete="SET NULL"), nullable=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    price: Mapped[int] = mapped_column(Integer, default=0)  # In rupees
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
    display_order: Mapped[int] = mapped_column(Integer, default=0)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    group = relationship("ModifierGroup", back_populates="options")
    station = relationship("KitchenStation")

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id) if self.tenant_id else str(DEFAULT_TENANT_ID),
            "group_id": str(self.group_id),
            "station_id": str(self.station_id) if self.station_id else None,
            "name": self.name,
            "price": self.price,
            "is_default": self.is_default,
            "display_order": self.display_order,
            "active": self.active,
        }


class MenuItemModifierGroup(Base, TenantScopedMixin):
    __tablename__ = "menu_item_modifier_groups"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    menu_item_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("menu_items.id", ondelete="CASCADE"), index=True)
    group_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("modifier_groups.id", ondelete="CASCADE"), index=True)
    display_order: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    menu_item = relationship("MenuItem", back_populates="modifier_group_links")
    group = relationship("ModifierGroup", back_populates="menu_item_links")

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id) if self.tenant_id else str(DEFAULT_TENANT_ID),
            "menu_item_id": str(self.menu_item_id),
            "group_id": str(self.group_id),
            "display_order": self.display_order,
            "group": self.group.to_dict() if self.group else None,
        }


class ChannelPricing(Base, TenantScopedMixin):
    __tablename__ = "channel_pricing"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    menu_item_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("menu_items.id", ondelete="CASCADE"), index=True)
    portion_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("item_portions.id", ondelete="CASCADE"), nullable=True, index=True)
    channel_code: Mapped[str] = mapped_column(String(30), nullable=False)  # dine_in, takeaway, zomato, swiggy, delivery
    price: Mapped[int] = mapped_column(Integer, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    menu_item = relationship("MenuItem", back_populates="channel_pricings")
    portion = relationship("ItemPortion")

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id) if self.tenant_id else str(DEFAULT_TENANT_ID),
            "menu_item_id": str(self.menu_item_id),
            "portion_id": str(self.portion_id) if self.portion_id else None,
            "channel_code": self.channel_code,
            "price": self.price,
            "active": self.active,
        }


class OutletPricingOverride(Base, OutletScopedMixin):
    __tablename__ = "outlet_pricing_overrides"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    menu_item_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("menu_items.id", ondelete="CASCADE"), index=True)
    portion_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("item_portions.id", ondelete="CASCADE"), nullable=True, index=True)
    channel_code: Mapped[str] = mapped_column(String(30), nullable=True)
    price: Mapped[int] = mapped_column(Integer, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    menu_item = relationship("MenuItem")
    portion = relationship("ItemPortion")

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id) if self.tenant_id else str(DEFAULT_TENANT_ID),
            "outlet_id": str(self.outlet_id) if self.outlet_id else str(DEFAULT_OUTLET_ID),
            "menu_item_id": str(self.menu_item_id),
            "portion_id": str(self.portion_id) if self.portion_id else None,
            "channel_code": self.channel_code,
            "price": self.price,
            "active": self.active,
        }


class OrderItemModifier(Base, OutletScopedMixin):
    __tablename__ = "order_item_modifiers"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    order_item_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("order_items.id", ondelete="CASCADE"), index=True)
    modifier_option_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("modifier_options.id", ondelete="RESTRICT"), index=True)
    modifier_name: Mapped[str] = mapped_column(String(100), nullable=False)  # Immutable snapshot
    unit_price: Mapped[int] = mapped_column(Integer, default=0)  # Immutable snapshot price
    qty: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    order_item = relationship("OrderItem", back_populates="modifiers")
    modifier_option = relationship("ModifierOption")

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id) if self.tenant_id else str(DEFAULT_TENANT_ID),
            "outlet_id": str(self.outlet_id) if self.outlet_id else str(DEFAULT_OUTLET_ID),
            "order_item_id": str(self.order_item_id),
            "modifier_option_id": str(self.modifier_option_id),
            "modifier_name": self.modifier_name,
            "name": self.modifier_name,
            "unit_price": self.unit_price,
            "qty": self.qty,
            "total_price": self.unit_price * self.qty,
        }


class OutboxEvent(Base, OutletScopedMixin):
    __tablename__ = "outbox_events"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    event_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)  # pending, published, failed
    retry_count: Mapped[int] = mapped_column(Integer, default=0)
    error_log: Mapped[str] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    processed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)

    def __init__(self, **kwargs):
        payload = kwargs.get("payload")
        if payload is None:
            payload = {}
            kwargs["payload"] = payload
        if "aggregate_type" in kwargs:
            payload["aggregate_type"] = kwargs.pop("aggregate_type")
        if "aggregate_id" in kwargs:
            payload["aggregate_id"] = kwargs.pop("aggregate_id")
        super().__init__(**kwargs)

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id) if self.tenant_id else str(DEFAULT_TENANT_ID),
            "outlet_id": str(self.outlet_id) if self.outlet_id else str(DEFAULT_OUTLET_ID),
            "event_type": self.event_type,
            "payload": self.payload,
            "status": self.status,
            "retry_count": self.retry_count,
            "error_log": self.error_log,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "processed_at": self.processed_at.isoformat() if self.processed_at else None,
        }


# =============================================================================
# PHASE 3B — INVENTORY, RECIPES, BOM, FIFO/FEFO, COGS & PROCUREMENT MODELS
# =============================================================================

class Supplier(Base, OutletScopedMixin):
    __tablename__ = "suppliers"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    contact_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    gstin: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    payment_terms: Mapped[str] = mapped_column(String(100), default="Net 30")
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    is_active = synonym("active")

    def __init__(self, **kwargs):
        if "is_active" in kwargs and "active" not in kwargs:
            kwargs["active"] = kwargs.pop("is_active")
        super().__init__(**kwargs)

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "outlet_id": str(self.outlet_id),
            "name": self.name,
            "contact_name": self.contact_name,
            "phone": self.phone,
            "email": self.email,
            "gstin": self.gstin,
            "payment_terms": self.payment_terms,
            "active": self.active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class RawMaterial(Base, OutletScopedMixin):
    __tablename__ = "raw_materials"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    sku: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(80), nullable=False, default="General")  # Grains, Dairy, Meat, Produce, Spices, Oils, Packaging
    base_unit: Mapped[str] = mapped_column(String(20), nullable=False)  # g, ml, pcs
    purchase_unit: Mapped[str] = mapped_column(String(20), nullable=False)  # kg, L, box, packet
    storage_unit: Mapped[str] = mapped_column(String(20), nullable=False)  # kg, L, pcs
    reorder_level: Mapped[Decimal] = mapped_column(Numeric(14, 3, asdecimal=True), default=Decimal("0.000"))
    par_level: Mapped[Decimal] = mapped_column(Numeric(14, 3, asdecimal=True), default=Decimal("0.000"))
    current_stock: Mapped[Decimal] = mapped_column(Numeric(14, 3, asdecimal=True), default=Decimal("0.000"))
    cost_per_unit: Mapped[Decimal] = mapped_column(Numeric(14, 4, asdecimal=True), default=Decimal("0.0000"))
    preferred_supplier_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("suppliers.id", ondelete="SET NULL"), nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    preferred_supplier = relationship("Supplier", foreign_keys=[preferred_supplier_id])

    def __init__(self, **kwargs):
        if "is_active" in kwargs and "active" not in kwargs:
            kwargs["active"] = kwargs.pop("is_active")
        if "unit" in kwargs and "base_unit" not in kwargs:
            kwargs["base_unit"] = kwargs.pop("unit")
        if "sku" not in kwargs:
            kwargs["sku"] = f"SKU-{uuid.uuid4().hex[:6].upper()}"
        if "category" not in kwargs:
            kwargs["category"] = "General"
        if "base_unit" in kwargs:
            if "purchase_unit" not in kwargs or kwargs["purchase_unit"] is None:
                kwargs["purchase_unit"] = kwargs["base_unit"]
            if "storage_unit" not in kwargs or kwargs["storage_unit"] is None:
                kwargs["storage_unit"] = kwargs["base_unit"]
        super().__init__(**kwargs)

    is_active = synonym("active")

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "outlet_id": str(self.outlet_id),
            "sku": self.sku,
            "name": self.name,
            "category": self.category,
            "base_unit": self.base_unit,
            "purchase_unit": self.purchase_unit,
            "storage_unit": self.storage_unit,
            "current_stock": float(self.current_stock or 0),
            "reorder_level": float(self.reorder_level or 0),
            "par_level": float(self.par_level or 0),
            "cost_per_unit": float(self.cost_per_unit or 0),
            "preferred_supplier_id": str(self.preferred_supplier_id) if self.preferred_supplier_id else None,
            "active": self.active,
            "is_active": self.active,
            "version": self.version,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class UnitConversion(Base, TenantScopedMixin):
    __tablename__ = "unit_conversions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    raw_material_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("raw_materials.id", ondelete="CASCADE"), nullable=True, index=True)
    from_unit: Mapped[str] = mapped_column(String(20), nullable=False)
    to_unit: Mapped[str] = mapped_column(String(20), nullable=False)
    factor: Mapped[Decimal] = mapped_column(Numeric(14, 6, asdecimal=True), nullable=False)  # 1 from_unit = factor * to_unit
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    def __init__(self, **kwargs):
        if "conversion_factor" in kwargs and "factor" not in kwargs:
            kwargs["factor"] = kwargs.pop("conversion_factor")
        super().__init__(**kwargs)

    @property
    def conversion_factor(self) -> Decimal:
        return self.factor

    @conversion_factor.setter
    def conversion_factor(self, val: Decimal):
        self.factor = val

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "raw_material_id": str(self.raw_material_id) if self.raw_material_id else None,
            "from_unit": self.from_unit,
            "to_unit": self.to_unit,
            "factor": float(self.factor),
            "conversion_factor": float(self.factor),
            "active": self.active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class StockBatch(Base, OutletScopedMixin):
    __tablename__ = "stock_batches"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    raw_material_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("raw_materials.id", ondelete="CASCADE"), nullable=False, index=True)
    batch_number: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    received_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3, asdecimal=True), nullable=False)
    remaining_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3, asdecimal=True), nullable=False)
    unit: Mapped[str] = mapped_column(String(20), nullable=False)  # base_unit
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(14, 4, asdecimal=True), nullable=False)  # cost per base unit
    supplier_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("suppliers.id", ondelete="SET NULL"), nullable=True)
    purchase_order_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, nullable=True)
    goods_receipt_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, nullable=True)
    purchase_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True)
    expiry_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(30), default="ACTIVE", index=True)  # ACTIVE, DEPLETED, EXPIRED, QUARANTINED
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    raw_material = relationship("RawMaterial")
    supplier = relationship("Supplier")

    def __init__(self, **kwargs):
        if "initial_quantity" in kwargs and "received_quantity" not in kwargs:
            kwargs["received_quantity"] = kwargs.pop("initial_quantity")
        if "cost_per_unit" in kwargs and "unit_cost" not in kwargs:
            kwargs["unit_cost"] = kwargs.pop("cost_per_unit")
        if "received_date" in kwargs and "received_at" not in kwargs:
            kwargs["received_at"] = kwargs.pop("received_date")
        if "unit" not in kwargs:
            kwargs["unit"] = "kg"
        p_date = kwargs.get("purchase_date")
        if p_date is not None and not isinstance(p_date, datetime):
            from datetime import date
            if isinstance(p_date, date):
                kwargs["purchase_date"] = datetime(p_date.year, p_date.month, p_date.day, tzinfo=timezone.utc)
        super().__init__(**kwargs)

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "outlet_id": str(self.outlet_id),
            "raw_material_id": str(self.raw_material_id),
            "batch_number": self.batch_number,
            "received_quantity": float(self.received_quantity or 0),
            "remaining_quantity": float(self.remaining_quantity or 0),
            "unit": self.unit,
            "unit_cost": float(self.unit_cost or 0),
            "supplier_id": str(self.supplier_id) if self.supplier_id else None,
            "goods_receipt_id": str(self.goods_receipt_id) if self.goods_receipt_id else None,
            "received_at": self.received_at.isoformat() if self.received_at else None,
            "expiry_date": self.expiry_date.isoformat() if self.expiry_date else None,
            "status": self.status,
            "version": self.version,
        }


class StockLedgerEntry(Base, OutletScopedMixin):
    __tablename__ = "stock_ledger_entries"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    raw_material_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("raw_materials.id", ondelete="CASCADE"), nullable=False, index=True)
    batch_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("stock_batches.id", ondelete="SET NULL"), nullable=True, index=True)
    movement_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)  # RECEIPT, SALE_CONSUMPTION, WASTAGE, ADJUSTMENT, RETURN, TRANSFER_IN, TRANSFER_OUT, STOCK_COUNT, OPENING
    transaction_type = synonym("movement_type")
    quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3, asdecimal=True), nullable=False)  # signed Decimal
    unit: Mapped[str] = mapped_column(String(20), nullable=False)
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(14, 4, asdecimal=True), default=Decimal("0.0000"))
    total_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2, asdecimal=True), default=Decimal("0.00"))
    reference_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)  # order, grn, stock_count, wastage, manual
    reference_id: Mapped[Optional[str]] = mapped_column(String(120), nullable=True, index=True)
    actor_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reason: Mapped[str] = mapped_column(String(255), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True)

    raw_material = relationship("RawMaterial")
    batch = relationship("StockBatch")

    def __init__(self, **kwargs):
        if "transaction_type" in kwargs and "movement_type" not in kwargs:
            kwargs["movement_type"] = kwargs.pop("transaction_type")
        if "quantity_change" in kwargs and "quantity" not in kwargs:
            kwargs["quantity"] = kwargs.pop("quantity_change")
        if "movement_type" not in kwargs:
            kwargs["movement_type"] = "ADJUSTMENT"
        if "reference_type" not in kwargs:
            kwargs["reference_type"] = "manual"
        if "unit" not in kwargs:
            kwargs["unit"] = "kg"
        super().__init__(**kwargs)

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "outlet_id": str(self.outlet_id),
            "raw_material_id": str(self.raw_material_id),
            "batch_id": str(self.batch_id) if self.batch_id else None,
            "movement_type": self.movement_type,
            "transaction_type": self.movement_type,
            "quantity": float(self.quantity or 0),
            "unit": self.unit,
            "unit_cost": float(self.unit_cost or 0),
            "total_cost": float(self.total_cost or 0),
            "reference_type": self.reference_type,
            "reference_id": self.reference_id,
            "actor_id": str(self.actor_id) if self.actor_id else None,
            "reason": self.reason,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Recipe(Base, OutletScopedMixin):
    __tablename__ = "recipes"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    menu_item_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("menu_items.id", ondelete="CASCADE"), nullable=True, index=True)
    portion_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("item_portions.id", ondelete="SET NULL"), nullable=True, index=True)
    modifier_option_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("modifier_options.id", ondelete="SET NULL"), nullable=True, index=True)
    sub_recipe_name: Mapped[Optional[str]] = mapped_column(String(150), nullable=True, index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    yield_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3, asdecimal=True), default=Decimal("1.000"))
    yield_unit: Mapped[str] = mapped_column(String(20), default="serving")
    prep_loss_pct: Mapped[Decimal] = mapped_column(Numeric(6, 2, asdecimal=True), default=Decimal("0.00"))
    cook_loss_pct: Mapped[Decimal] = mapped_column(Numeric(6, 2, asdecimal=True), default=Decimal("0.00"))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    effective_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    effective_to: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    menu_item = relationship("MenuItem")
    portion = relationship("ItemPortion")
    modifier_option = relationship("ModifierOption")
    items = relationship("RecipeItem", foreign_keys="[RecipeItem.recipe_id]", back_populates="recipe", cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "outlet_id": str(self.outlet_id),
            "menu_item_id": str(self.menu_item_id) if self.menu_item_id else None,
            "portion_id": str(self.portion_id) if self.portion_id else None,
            "modifier_option_id": str(self.modifier_option_id) if self.modifier_option_id else None,
            "sub_recipe_name": self.sub_recipe_name,
            "version": self.version,
            "yield_quantity": float(self.yield_quantity or 1),
            "yield_unit": self.yield_unit,
            "prep_loss_pct": float(self.prep_loss_pct or 0),
            "cook_loss_pct": float(self.cook_loss_pct or 0),
            "is_active": self.is_active,
            "effective_from": self.effective_from.isoformat() if self.effective_from else None,
            "effective_to": self.effective_to.isoformat() if self.effective_to else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "items": [it.to_dict() for it in self.items] if hasattr(self, "items") and self.items else [],
        }


class RecipeItem(Base, OutletScopedMixin):
    __tablename__ = "recipe_items"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    recipe_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("recipes.id", ondelete="CASCADE"), nullable=False, index=True)
    raw_material_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("raw_materials.id", ondelete="CASCADE"), nullable=True, index=True)
    sub_recipe_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("recipes.id", ondelete="SET NULL"), nullable=True, index=True)
    quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3, asdecimal=True), nullable=False)
    unit: Mapped[str] = mapped_column(String(20), nullable=False)
    wastage_pct: Mapped[Decimal] = mapped_column(Numeric(6, 2, asdecimal=True), default=Decimal("0.00"))

    recipe = relationship("Recipe", foreign_keys=[recipe_id], back_populates="items")
    raw_material = relationship("RawMaterial", foreign_keys=[raw_material_id])
    sub_recipe = relationship("Recipe", foreign_keys=[sub_recipe_id])

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "outlet_id": str(self.outlet_id),
            "recipe_id": str(self.recipe_id),
            "raw_material_id": str(self.raw_material_id) if self.raw_material_id else None,
            "sub_recipe_id": str(self.sub_recipe_id) if self.sub_recipe_id else None,
            "quantity": float(self.quantity or 0),
            "unit": self.unit,
            "wastage_pct": float(self.wastage_pct or 0),
            "material_name": self.raw_material.name if self.raw_material else (self.sub_recipe.sub_recipe_name if self.sub_recipe else None),
        }


class OrderCogsSnapshot(Base, OutletScopedMixin):
    __tablename__ = "order_cogs_snapshots"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    order_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    total_cogs: Mapped[Decimal] = mapped_column(Numeric(14, 2, asdecimal=True), nullable=False)
    selling_price_total: Mapped[Decimal] = mapped_column(Numeric(14, 2, asdecimal=True), nullable=False)
    food_cost_pct: Mapped[Decimal] = mapped_column(Numeric(6, 2, asdecimal=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    order = relationship("Order")
    items = relationship("OrderCogsItemSnapshot", back_populates="snapshot", cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "outlet_id": str(self.outlet_id),
            "order_id": str(self.order_id),
            "total_cogs": float(self.total_cogs or 0),
            "selling_price_total": float(self.selling_price_total or 0),
            "food_cost_pct": float(self.food_cost_pct or 0),
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "items": [it.to_dict() for it in self.items] if hasattr(self, "items") and self.items else [],
        }


class OrderCogsItemSnapshot(Base):
    __tablename__ = "order_cogs_item_snapshots"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    snapshot_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("order_cogs_snapshots.id", ondelete="CASCADE"), nullable=False, index=True)
    order_item_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("order_items.id", ondelete="CASCADE"), nullable=False, index=True)
    recipe_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("recipes.id", ondelete="SET NULL"), nullable=True)
    recipe_version: Mapped[int] = mapped_column(Integer, default=1)
    raw_material_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("raw_materials.id", ondelete="SET NULL"), nullable=True)
    batch_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("stock_batches.id", ondelete="SET NULL"), nullable=True)
    quantity_consumed: Mapped[Decimal] = mapped_column(Numeric(14, 3, asdecimal=True), nullable=False)
    unit: Mapped[str] = mapped_column(String(20), nullable=False)
    unit_cost_at_consumption: Mapped[Decimal] = mapped_column(Numeric(14, 4, asdecimal=True), nullable=False)
    extended_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2, asdecimal=True), nullable=False)

    snapshot = relationship("OrderCogsSnapshot", back_populates="items")
    raw_material = relationship("RawMaterial")
    batch = relationship("StockBatch")

    def __init__(self, **kwargs):
        if "cogs_snapshot_id" in kwargs and "snapshot_id" not in kwargs:
            kwargs["snapshot_id"] = kwargs.pop("cogs_snapshot_id")
        elif "cogs_snapshot_id" in kwargs:
            kwargs.pop("cogs_snapshot_id")

        if "unit_cost" in kwargs and "unit_cost_at_consumption" not in kwargs:
            kwargs["unit_cost_at_consumption"] = kwargs.pop("unit_cost")
        elif "unit_cost" in kwargs:
            kwargs.pop("unit_cost")

        if "total_cost" in kwargs and "extended_cost" not in kwargs:
            kwargs["extended_cost"] = kwargs.pop("total_cost")
        elif "total_cost" in kwargs:
            kwargs.pop("total_cost")

        kwargs.pop("tenant_id", None)
        kwargs.pop("outlet_id", None)
        super().__init__(**kwargs)

    @property
    def cogs_snapshot_id(self):
        return self.snapshot_id

    @cogs_snapshot_id.setter
    def cogs_snapshot_id(self, val):
        self.snapshot_id = val

    @property
    def unit_cost(self):
        return self.unit_cost_at_consumption

    @unit_cost.setter
    def unit_cost(self, val):
        self.unit_cost_at_consumption = val

    @property
    def total_cost(self):
        return self.extended_cost

    @total_cost.setter
    def total_cost(self, val):
        self.extended_cost = val

    def to_dict(self):
        return {
            "id": str(self.id),
            "snapshot_id": str(self.snapshot_id),
            "order_item_id": str(self.order_item_id),
            "recipe_id": str(self.recipe_id) if self.recipe_id else None,
            "recipe_version": self.recipe_version,
            "raw_material_id": str(self.raw_material_id) if self.raw_material_id else None,
            "material_name": self.raw_material.name if self.raw_material else None,
            "batch_id": str(self.batch_id) if self.batch_id else None,
            "quantity_consumed": float(self.quantity_consumed or 0),
            "unit": self.unit,
            "unit_cost_at_consumption": float(self.unit_cost_at_consumption or 0),
            "extended_cost": float(self.extended_cost or 0),
        }


class PurchaseOrder(Base, OutletScopedMixin):
    __tablename__ = "purchase_orders"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    po_number: Mapped[str] = mapped_column(String(50), nullable=False, unique=True, index=True)
    supplier_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("suppliers.id", ondelete="RESTRICT"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(30), default="DRAFT", index=True)  # DRAFT, SUBMITTED, APPROVED, PARTIALLY_RECEIVED, RECEIVED, CANCELLED
    expected_delivery_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    total_estimated_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2, asdecimal=True), default=Decimal("0.00"))
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    approved_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    supplier = relationship("Supplier")
    items = relationship("PurchaseOrderItem", back_populates="purchase_order", cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "outlet_id": str(self.outlet_id),
            "po_number": self.po_number,
            "supplier_id": str(self.supplier_id),
            "supplier_name": self.supplier.name if self.supplier else None,
            "status": self.status,
            "expected_delivery_date": self.expected_delivery_date.isoformat() if self.expected_delivery_date else None,
            "total_estimated_amount": float(self.total_estimated_amount or 0),
            "notes": self.notes,
            "created_by_id": str(self.created_by_id) if self.created_by_id else None,
            "approved_by_id": str(self.approved_by_id) if self.approved_by_id else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "items": [it.to_dict() for it in self.items] if hasattr(self, "items") and self.items else [],
        }


class PurchaseOrderItem(Base):
    __tablename__ = "purchase_order_items"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    purchase_order_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("purchase_orders.id", ondelete="CASCADE"), nullable=False, index=True)
    raw_material_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("raw_materials.id", ondelete="RESTRICT"), nullable=False, index=True)
    ordered_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3, asdecimal=True), nullable=False)
    received_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3, asdecimal=True), default=Decimal("0.000"))
    unit: Mapped[str] = mapped_column(String(20), nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(14, 4, asdecimal=True), nullable=False)
    tax_pct: Mapped[Decimal] = mapped_column(Numeric(6, 2, asdecimal=True), default=Decimal("0.00"))
    total_price: Mapped[Decimal] = mapped_column(Numeric(14, 2, asdecimal=True), nullable=False)

    purchase_order = relationship("PurchaseOrder", back_populates="items")
    raw_material = relationship("RawMaterial")

    def __init__(self, **kwargs):
        kwargs.pop("tenant_id", None)
        kwargs.pop("outlet_id", None)
        super().__init__(**kwargs)

    def to_dict(self):
        return {
            "id": str(self.id),
            "purchase_order_id": str(self.purchase_order_id),
            "raw_material_id": str(self.raw_material_id),
            "material_name": self.raw_material.name if self.raw_material else None,
            "ordered_quantity": float(self.ordered_quantity or 0),
            "received_quantity": float(self.received_quantity or 0),
            "unit": self.unit,
            "unit_price": float(self.unit_price or 0),
            "tax_pct": float(self.tax_pct or 0),
            "total_price": float(self.total_price or 0),
        }


class GoodsReceipt(Base, OutletScopedMixin):
    __tablename__ = "goods_receipts"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    grn_number: Mapped[str] = mapped_column(String(50), nullable=False, unique=True, index=True)
    purchase_order_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("purchase_orders.id", ondelete="SET NULL"), nullable=True, index=True)
    supplier_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("suppliers.id", ondelete="RESTRICT"), nullable=False, index=True)
    invoice_number: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    invoice_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    total_received_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2, asdecimal=True), default=Decimal("0.00"))
    received_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    supplier = relationship("Supplier")
    purchase_order = relationship("PurchaseOrder")
    items = relationship("GoodsReceiptItem", back_populates="goods_receipt", cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "outlet_id": str(self.outlet_id),
            "grn_number": self.grn_number,
            "purchase_order_id": str(self.purchase_order_id) if self.purchase_order_id else None,
            "supplier_id": str(self.supplier_id),
            "supplier_name": self.supplier.name if self.supplier else None,
            "invoice_number": self.invoice_number,
            "invoice_date": self.invoice_date.isoformat() if self.invoice_date else None,
            "total_received_amount": float(self.total_received_amount or 0),
            "received_by_id": str(self.received_by_id) if self.received_by_id else None,
            "received_at": self.received_at.isoformat() if self.received_at else None,
            "items": [it.to_dict() for it in self.items] if hasattr(self, "items") and self.items else [],
        }


class GoodsReceiptItem(Base):
    __tablename__ = "goods_receipt_items"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    goods_receipt_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("goods_receipts.id", ondelete="CASCADE"), nullable=False, index=True)
    raw_material_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("raw_materials.id", ondelete="RESTRICT"), nullable=False, index=True)
    received_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3, asdecimal=True), nullable=False)
    unit: Mapped[str] = mapped_column(String(20), nullable=False)
    actual_unit_cost: Mapped[Decimal] = mapped_column(Numeric(14, 4, asdecimal=True), nullable=False)
    total_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2, asdecimal=True), nullable=False)
    batch_number: Mapped[str] = mapped_column(String(100), nullable=False)
    expiry_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    batch_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("stock_batches.id", ondelete="SET NULL"), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    goods_receipt = relationship("GoodsReceipt", back_populates="items")
    raw_material = relationship("RawMaterial")
    batch = relationship("StockBatch")

    def __init__(self, **kwargs):
        kwargs.pop("tenant_id", None)
        kwargs.pop("outlet_id", None)
        super().__init__(**kwargs)

    def to_dict(self):
        return {
            "id": str(self.id),
            "goods_receipt_id": str(self.goods_receipt_id),
            "raw_material_id": str(self.raw_material_id),
            "material_name": self.raw_material.name if self.raw_material else None,
            "received_quantity": float(self.received_quantity or 0),
            "unit": self.unit,
            "actual_unit_cost": float(self.actual_unit_cost or 0),
            "total_cost": float(self.total_cost or 0),
            "batch_number": self.batch_number,
            "expiry_date": self.expiry_date.isoformat() if self.expiry_date else None,
            "batch_id": str(self.batch_id) if self.batch_id else None,
            "notes": self.notes,
        }


class StockCountSession(Base, OutletScopedMixin):
    __tablename__ = "stock_count_sessions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    session_number: Mapped[str] = mapped_column(String(50), nullable=False, unique=True, index=True)
    status: Mapped[str] = mapped_column(String(30), default="IN_PROGRESS", index=True)  # IN_PROGRESS, FINALIZED, CANCELLED
    actor_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    finalized_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    items = relationship("StockCountItem", back_populates="session", cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "outlet_id": str(self.outlet_id),
            "session_number": self.session_number,
            "status": self.status,
            "actor_id": str(self.actor_id) if self.actor_id else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "finalized_at": self.finalized_at.isoformat() if self.finalized_at else None,
            "items": [it.to_dict() for it in self.items] if hasattr(self, "items") and self.items else [],
        }


class StockCountItem(Base):
    __tablename__ = "stock_count_items"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    session_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("stock_count_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    raw_material_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("raw_materials.id", ondelete="RESTRICT"), nullable=False, index=True)
    system_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3, asdecimal=True), nullable=False)
    counted_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3, asdecimal=True), nullable=False)
    variance_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3, asdecimal=True), nullable=False)
    variance_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2, asdecimal=True), default=Decimal("0.00"))
    reason: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    session = relationship("StockCountSession", back_populates="items")
    raw_material = relationship("RawMaterial")

    def __init__(self, **kwargs):
        if "expected_quantity" in kwargs and "system_quantity" not in kwargs:
            kwargs["system_quantity"] = kwargs.pop("expected_quantity")
        if "notes" in kwargs:
            notes_val = kwargs.pop("notes")
            if "reason" not in kwargs or not kwargs["reason"]:
                kwargs["reason"] = notes_val
        kwargs.pop("tenant_id", None)
        kwargs.pop("outlet_id", None)
        kwargs.pop("unit", None)
        super().__init__(**kwargs)

    @property
    def expected_quantity(self):
        return self.system_quantity

    @expected_quantity.setter
    def expected_quantity(self, val):
        self.system_quantity = val

    def to_dict(self):
        return {
            "id": str(self.id),
            "session_id": str(self.session_id),
            "raw_material_id": str(self.raw_material_id),
            "material_name": self.raw_material.name if self.raw_material else None,
            "system_quantity": float(self.system_quantity or 0),
            "counted_quantity": float(self.counted_quantity or 0),
            "variance_quantity": float(self.variance_quantity or 0),
            "variance_cost": float(self.variance_cost or 0),
            "reason": self.reason,
        }


class WastageRecord(Base, OutletScopedMixin):
    __tablename__ = "wastage_records"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    raw_material_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("raw_materials.id", ondelete="RESTRICT"), nullable=False, index=True)
    batch_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("stock_batches.id", ondelete="SET NULL"), nullable=True, index=True)
    quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3, asdecimal=True), nullable=False)
    unit: Mapped[str] = mapped_column(String(20), nullable=False)
    reason: Mapped[str] = mapped_column(String(50), nullable=False)  # SPOILAGE, BURNED, OVERPREPARATION, DAMAGED, EXPIRED, OTHER
    cost_impact: Mapped[Decimal] = mapped_column(Numeric(14, 2, asdecimal=True), default=Decimal("0.00"))
    actor_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True)

    raw_material = relationship("RawMaterial")
    batch = relationship("StockBatch")

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "outlet_id": str(self.outlet_id),
            "raw_material_id": str(self.raw_material_id),
            "material_name": self.raw_material.name if self.raw_material else None,
            "batch_id": str(self.batch_id) if self.batch_id else None,
            "quantity": float(self.quantity or 0),
            "unit": self.unit,
            "reason": self.reason,
            "cost_impact": float(self.cost_impact or 0),
            "actor_id": str(self.actor_id) if self.actor_id else None,
            "notes": self.notes,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


# =============================================================================
# PHASE 3C — CUSTOMER 360, IDENTITY, LOYALTY, VOUCHERS, REFERRALS,
#             CAMPAIGNS, SEGMENTATION & GROWTH ANALYTICS
# =============================================================================


class Customer(Base):
    """Authoritative CRM customer master. Separate from User (auth) table."""
    __tablename__ = "customers"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    primary_outlet_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid, ForeignKey("outlets.id", ondelete="SET NULL"), nullable=True
    )
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, unique=True
    )
    name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)  # E.164 normalized
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)  # lowercase normalized
    date_of_birth: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)  # YYYY-MM-DD
    preferred_language: Mapped[str] = mapped_column(String(10), default="en")
    marketing_consent: Mapped[bool] = mapped_column(Boolean, default=False)
    whatsapp_consent: Mapped[bool] = mapped_column(Boolean, default=False)
    sms_consent: Mapped[bool] = mapped_column(Boolean, default=False)
    email_consent: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(20), default="active", index=True)
    # active | archived | merged
    merged_into_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid, ForeignKey("customers.id", ondelete="SET NULL"), nullable=True
    )
    merged_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    first_visit_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_visit_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    # Cached aggregates — updated by loyalty_engine / order settlement
    total_orders: Mapped[int] = mapped_column(Integer, default=0)
    total_spend_paise: Mapped[int] = mapped_column(Integer, default=0)
    total_refund_paise: Mapped[int] = mapped_column(Integer, default=0)
    loyalty_balance: Mapped[int] = mapped_column(Integer, default=0)
    loyalty_tier: Mapped[str] = mapped_column(String(20), default="bronze", index=True)
    tier_since: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (
        Index("ix_customers_tenant_phone", "tenant_id", "phone"),
        Index("ix_customers_tenant_email", "tenant_id", "email"),
        Index("ix_customers_tenant_status", "tenant_id", "status"),
    )

    def to_dict(self, mask_pii: bool = False):
        phone_val = self.phone
        email_val = self.email
        if mask_pii:
            if phone_val and len(phone_val) >= 7:
                phone_val = phone_val[:5] + "*** ***" + phone_val[-3:]
            elif phone_val:
                phone_val = "***"
            if email_val and "@" in email_val:
                u, d = email_val.split("@", 1)
                masked_u = (u[0] + "***" + u[-1]) if len(u) > 2 else "***"
                masked_d = (d[0] + "***" + d[-1]) if len(d) > 2 else "***"
                email_val = f"{masked_u}@{masked_d}"
            elif email_val:
                email_val = "***"

        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "primary_outlet_id": str(self.primary_outlet_id) if self.primary_outlet_id else None,
            "user_id": str(self.user_id) if self.user_id else None,
            "name": self.name,
            "phone": phone_val,
            "email": email_val,
            "date_of_birth": None if mask_pii else self.date_of_birth,
            "preferred_language": self.preferred_language,
            "marketing_consent": self.marketing_consent,
            "whatsapp_consent": self.whatsapp_consent,
            "sms_consent": self.sms_consent,
            "email_consent": self.email_consent,
            "status": self.status,
            "first_visit_at": self.first_visit_at.isoformat() if self.first_visit_at else None,
            "last_visit_at": self.last_visit_at.isoformat() if self.last_visit_at else None,
            "total_orders": self.total_orders,
            "total_spend_paise": self.total_spend_paise,
            "total_refund_paise": self.total_refund_paise,
            "loyalty_balance": self.loyalty_balance,
            "loyalty_tier": self.loyalty_tier,
            "tier_since": self.tier_since.isoformat() if self.tier_since else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class CustomerMergeLog(Base):
    """Immutable audit log of authorized customer identity merges."""
    __tablename__ = "customer_merge_log"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    source_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("customers.id", ondelete="SET NULL"), nullable=True)
    target_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("customers.id", ondelete="SET NULL"), nullable=True)
    actor_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    idempotency_key: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    correlation_id: Mapped[uuid.UUID] = mapped_column(Uuid, default=uuid.uuid4)
    merged_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class LoyaltyPolicy(Base):
    """Configurable loyalty earning policy per tenant (one active per tenant)."""
    __tablename__ = "loyalty_policies"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(100), default="Default Policy")
    # Points earned per 100 paise (₹1) of eligible spend
    earn_per_100_paise: Mapped[Decimal] = mapped_column(Numeric(10, 4), default=Decimal("1.0000"))
    earn_base: Mapped[str] = mapped_column(String(30), default="net_paid")
    # net_paid | subtotal | discounted_subtotal
    min_order_paise: Mapped[int] = mapped_column(Integer, default=0)
    multiplier_bronze: Mapped[Decimal] = mapped_column(Numeric(6, 4), default=Decimal("1.0000"))
    multiplier_silver: Mapped[Decimal] = mapped_column(Numeric(6, 4), default=Decimal("1.2500"))
    multiplier_gold: Mapped[Decimal] = mapped_column(Numeric(6, 4), default=Decimal("1.5000"))
    multiplier_platinum: Mapped[Decimal] = mapped_column(Numeric(6, 4), default=Decimal("2.0000"))
    min_redeem_points: Mapped[int] = mapped_column(Integer, default=10)
    max_redeem_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("50.00"))
    expiry_days: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # NULL = never
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    @property
    def max_redeem_percentage(self):
        return self.max_redeem_pct

    @max_redeem_percentage.setter
    def max_redeem_percentage(self, value):
        self.max_redeem_pct = Decimal(str(value))

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "name": self.name,
            "earn_per_100_paise": str(self.earn_per_100_paise),
            "earn_base": self.earn_base,
            "min_order_paise": self.min_order_paise,
            "multiplier_bronze": str(self.multiplier_bronze),
            "multiplier_silver": str(self.multiplier_silver),
            "multiplier_gold": str(self.multiplier_gold),
            "multiplier_platinum": str(self.multiplier_platinum),
            "min_redeem_points": self.min_redeem_points,
            "max_redeem_pct": str(self.max_redeem_pct),
            "expiry_days": self.expiry_days,
            "active": self.active,
        }


class LoyaltyTierConfig(Base):
    """Configurable tier qualification thresholds per tenant."""
    __tablename__ = "loyalty_tier_configs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(30), nullable=False)  # bronze, silver, gold, platinum
    rank: Mapped[int] = mapped_column(Integer, nullable=False)  # 1, 2, 3, 4
    spend_threshold_paise: Mapped[int] = mapped_column(Integer, default=0)
    order_threshold: Mapped[int] = mapped_column(Integer, default=0)
    evaluation_window_days: Mapped[int] = mapped_column(Integer, default=365)
    badge_color: Mapped[str] = mapped_column(String(20), default="#cd7f32")
    active: Mapped[bool] = mapped_column(Boolean, default=True)

    __table_args__ = (
        Index("ix_loyalty_tier_configs_tenant_rank", "tenant_id", "rank"),
    )


class LoyaltyTierHistory(Base):
    """Immutable record of every customer tier transition."""
    __tablename__ = "loyalty_tier_history"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    customer_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True)
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    old_tier: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    new_tier: Mapped[str] = mapped_column(String(20), nullable=False)
    reason: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    evaluated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    actor_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)


class CouponRedemptionLog(Base):
    """Immutable per-redemption record — prevents double coupon redemption."""
    __tablename__ = "coupon_redemption_log"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    campaign_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("campaigns.id", ondelete="CASCADE"), nullable=False, index=True)
    customer_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, nullable=True, index=True)
    order_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("orders.id", ondelete="SET NULL"), nullable=True, index=True)
    discount_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    redeemed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class VoucherRedemption(Base):
    """Immutable per-use redemption log for vouchers."""
    __tablename__ = "voucher_redemptions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    voucher_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("vouchers.id", ondelete="CASCADE"), nullable=False, index=True)
    customer_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, nullable=True, index=True)
    order_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("orders.id", ondelete="SET NULL"), nullable=True)
    amount_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    redeemed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class MarketingCampaign(Base):
    """Marketing campaign engine entity. Distinct from the promo-code 'campaigns' table."""
    __tablename__ = "marketing_campaigns"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    outlet_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("outlets.id", ondelete="SET NULL"), nullable=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    objective: Mapped[str] = mapped_column(String(50), default="general")
    # win_back | welcome | birthday | first_purchase | post_purchase | general
    status: Mapped[str] = mapped_column(String(20), default="draft", index=True)
    # draft | scheduled | running | paused | completed | cancelled
    audience_filter: Mapped[dict] = mapped_column(JSON, default=dict)
    channel: Mapped[str] = mapped_column(String(30), default="whatsapp")
    offer_type: Mapped[str] = mapped_column(String(30), default="none")
    # coupon_code | voucher | points_bonus | none
    offer_payload: Mapped[dict] = mapped_column(JSON, default=dict)
    message_template: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    frequency_cap_days: Mapped[int] = mapped_column(Integer, default=7)
    start_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    end_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    budget_paise: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    executed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_by: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (
        Index("ix_marketing_campaigns_tenant_status", "tenant_id", "status"),
        Index("ix_marketing_campaigns_tenant_start", "tenant_id", "start_at"),
    )

    @property
    def total_sent(self) -> int:
        return 0

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "outlet_id": str(self.outlet_id) if self.outlet_id else None,
            "name": self.name,
            "objective": self.objective,
            "status": self.status,
            "channel": self.channel,
            "offer_type": self.offer_type,
            "offer_payload": self.offer_payload,
            "frequency_cap_days": self.frequency_cap_days,
            "start_at": self.start_at.isoformat() if self.start_at else None,
            "end_at": self.end_at.isoformat() if self.end_at else None,
            "executed_at": self.executed_at.isoformat() if self.executed_at else None,
            "cancelled_at": self.cancelled_at.isoformat() if self.cancelled_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class CampaignAudienceSnapshot(Base):
    """Per-recipient record frozen at campaign execution time."""
    __tablename__ = "campaign_audience_snapshots"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    marketing_campaign_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("marketing_campaigns.id", ondelete="CASCADE"), nullable=False, index=True
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(20), default="queued", index=True)
    # queued | sending | sent | delivered | failed | cancelled
    idempotency_key: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    provider_msg_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    queued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    delivered_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    failed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class CampaignAttribution(Base):
    """Order-level attribution linking an order to a marketing campaign."""
    __tablename__ = "campaign_attribution"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    marketing_campaign_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("marketing_campaigns.id", ondelete="CASCADE"), nullable=False, index=True
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True)
    order_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    attributed_revenue_paise: Mapped[int] = mapped_column(Integer, default=0)
    attributed_discount_paise: Mapped[int] = mapped_column(Integer, default=0)
    attribution_window_days: Mapped[int] = mapped_column(Integer, default=7)
    attributed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    @property
    def campaign_id(self):
        return self.marketing_campaign_id

    @campaign_id.setter
    def campaign_id(self, val):
        self.marketing_campaign_id = val


class CustomerSegment(Base):
    """Named reusable customer segment with deterministic filter rules."""
    __tablename__ = "customer_segments"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    filter_rules: Mapped[dict] = mapped_column(JSON, default=dict)
    # Supported: recency_days, min_spend_paise, max_spend_paise, min_orders,
    #   max_orders, tier, no_order_in_days, first_order_in_days
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )


class ConsentLog(Base):
    """Immutable append-only record of each consent action per customer per channel."""
    __tablename__ = "consent_log"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    customer_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True)
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    channel: Mapped[str] = mapped_column(String(20), nullable=False)  # whatsapp | sms | email | push
    action: Mapped[str] = mapped_column(String(20), nullable=False)   # opt_in | opt_out
    source: Mapped[str] = mapped_column(String(50), default="pos")    # pos | web | qr | admin
    ip_address: Mapped[Optional[str]] = mapped_column(String(45), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class MessageLog(Base):
    """Durable outbound message audit. One row per send attempt."""
    __tablename__ = "message_log"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    customer_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True)
    campaign_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid, ForeignKey("marketing_campaigns.id", ondelete="SET NULL"), nullable=True, index=True
    )
    channel: Mapped[str] = mapped_column(String(20), nullable=False)
    provider: Mapped[str] = mapped_column(String(30), default="mock")
    provider_msg_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="queued", index=True)
    # queued | sending | sent | delivered | failed
    idempotency_key: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    delivered_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    failed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    __table_args__ = (
        Index("ix_message_log_tenant_customer_created", "tenant_id", "customer_id", "created_at"),
    )


# =============================================================================
# PHASE 3D: OMNICHANNEL, ADVANCED KITCHEN OS & JAYA-AI MODELS
# =============================================================================

class OmnichannelChannel(Base, OutletScopedMixin):
    """Configuration and credentials for external sales channels (Zomato, Swiggy, Web, WhatsApp)."""
    __tablename__ = "omnichannel_channels"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    channel_code: Mapped[str] = mapped_column(String(30), nullable=False, index=True)  # ZOMATO, SWIGGY, DOTPE, DIRECT_WEB, WHATSAPP
    display_name: Mapped[str] = mapped_column(String(100), nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    markup_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("0.00"))
    webhook_secret: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    api_key: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    store_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    config: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (
        Index("ix_omnichannel_tenant_outlet_channel", "tenant_id", "outlet_id", "channel_code", unique=True),
    )


class AggregatorOrder(Base, OutletScopedMixin):
    """External metadata mapping and rider tracking for omnichannel orders."""
    __tablename__ = "aggregator_orders"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    order_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    channel: Mapped[str] = mapped_column(String(30), nullable=False, index=True)  # ZOMATO, SWIGGY, DOTPE, DIRECT_WEB, WHATSAPP
    external_order_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    external_status: Mapped[str] = mapped_column(String(50), default="PLACED")
    raw_payload: Mapped[dict] = mapped_column(JSON, default=dict)
    customer_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    customer_phone: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    delivery_address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    rider_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    rider_phone: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    rider_status: Mapped[str] = mapped_column(String(40), default="UNASSIGNED")  # UNASSIGNED, ASSIGNED, ARRIVED, PICKED_UP, DELIVERED, CANCELLED
    prep_time_minutes: Mapped[int] = mapped_column(Integer, default=20)
    estimated_delivery_time: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    cancellation_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (
        Index("ix_aggregator_orders_tenant_chan_ext", "tenant_id", "channel", "external_order_id", unique=True),
    )


class WebhookEventLog(Base, OutletScopedMixin):
    """Audit log and idempotency guard for inbound external webhooks."""
    __tablename__ = "webhook_event_logs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    provider: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    event_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(50), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(150), unique=True, nullable=False, index=True)
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    signature: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="RECEIVED", index=True)  # RECEIVED, PROCESSED, DUPLICATE, FAILED, OUT_OF_ORDER
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    processed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class ChannelMenuOverride(Base, OutletScopedMixin):
    """Channel-specific price markups, availability, and item 86ing overrides."""
    __tablename__ = "channel_menu_overrides"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    channel_code: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    menu_item_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("menu_items.id", ondelete="CASCADE"), nullable=False, index=True)
    external_item_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    is_available: Mapped[bool] = mapped_column(Boolean, default=True)
    is_86ed: Mapped[bool] = mapped_column(Boolean, default=False)
    channel_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 2), nullable=True)
    channel_markup_percent: Mapped[Optional[Decimal]] = mapped_column(Numeric(5, 2), nullable=True)
    reason: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (
        Index("ix_channel_menu_override_unique", "tenant_id", "outlet_id", "channel_code", "menu_item_id", unique=True),
    )


class MenuSyncLog(Base, OutletScopedMixin):
    """Audit and retry queue for external menu/price push operations."""
    __tablename__ = "menu_sync_logs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    channel_code: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(50), nullable=False)  # FULL_SYNC, PRICE_UPDATE, STOCK_86, UN_86
    status: Mapped[str] = mapped_column(String(30), default="PENDING", index=True)  # PENDING, IN_PROGRESS, SUCCESS, FAILED, RETRYING
    retry_count: Mapped[int] = mapped_column(Integer, default=0)
    max_retries: Mapped[int] = mapped_column(Integer, default=3)
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    synced_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class AggregatorSettlement(Base, OutletScopedMixin):
    """Settlement statement parsing and reconciliation ledger for delivery platforms."""
    __tablename__ = "aggregator_settlements"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    channel: Mapped[str] = mapped_column(String(30), nullable=False, index=True)  # ZOMATO, SWIGGY
    statement_reference: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    currency: Mapped[str] = mapped_column(String(10), default="INR")
    gross_sales: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    customer_discounts: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    restaurant_discounts: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    platform_discounts: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    packaging_charges: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    delivery_charges: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    commission_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    tcs_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    tds_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    net_expected_payout: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    actual_bank_payout: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    variance: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    status: Mapped[str] = mapped_column(String(30), default="EXPECTED", index=True)  # EXPECTED, RECEIVED, PARTIAL, VARIANCE, RECONCILED, DISPUTED
    dispute_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict)
    reconciled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class AggregatorOrderReconciliation(Base, OutletScopedMixin):
    """Line-item reconciliation matching internal orders to aggregator statement lines."""
    __tablename__ = "aggregator_order_reconciliations"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    settlement_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("aggregator_settlements.id", ondelete="CASCADE"), nullable=False, index=True)
    order_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("orders.id", ondelete="SET NULL"), nullable=True, index=True)
    external_order_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    gross_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    commission_deducted: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    tax_deducted: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    net_payout: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    expected_net: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    variance: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    status: Mapped[str] = mapped_column(String(30), default="MATCHED", index=True)  # MATCHED, VARIANCE, MISSING_IN_DB, MISSING_IN_STATEMENT
    discrepancy_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class ItemPrepSLA(Base, OutletScopedMixin):
    """Target preparation times, pacing priorities, and warning thresholds per menu item."""
    __tablename__ = "item_prep_slas"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    menu_item_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("menu_items.id", ondelete="CASCADE"), nullable=False, index=True)
    station_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("kitchen_stations.id", ondelete="SET NULL"), nullable=True, index=True)
    target_prep_time_seconds: Mapped[int] = mapped_column(Integer, default=600)  # default 10m
    warning_threshold_seconds: Mapped[int] = mapped_column(Integer, default=480)  # default 8m
    pacing_priority: Mapped[int] = mapped_column(Integer, default=1)  # 1 (Cook first) to 5 (Prep right before plating)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    __table_args__ = (
        Index("ix_item_prep_slas_tenant_outlet_item", "tenant_id", "outlet_id", "menu_item_id", unique=True),
    )


class KitchenStationTicket(Base, OutletScopedMixin):
    """Parallel sub-ticket routed to an individual kitchen station from a master order KOT."""
    __tablename__ = "kitchen_station_tickets"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    kot_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("kots.id", ondelete="CASCADE"), nullable=False, index=True)
    order_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    station_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("kitchen_stations.id", ondelete="CASCADE"), nullable=False, index=True)
    ticket_number: Mapped[str] = mapped_column(String(50), nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="PENDING", index=True)  # PENDING, PREPARING, READY, SERVED, CANCELLED
    items_json: Mapped[list] = mapped_column(JSON, default=list)
    target_prep_seconds: Mapped[int] = mapped_column(Integer, default=600)
    delay_dispatch_seconds: Mapped[int] = mapped_column(Integer, default=0)
    dispatched_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    ready_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    bumped_by: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class DeliveryZone(Base, OutletScopedMixin):
    """Geofenced delivery radius rules, distance fees, and minimum order values."""
    __tablename__ = "delivery_zones"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    max_radius_km: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    min_order_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    base_delivery_fee: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("30.00"))
    per_km_fee: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("5.00"))
    free_delivery_threshold: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 2), nullable=True)
    estimated_minutes: Mapped[int] = mapped_column(Integer, default=40)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class CustomerAddress(Base, TenantScopedMixin):
    """Customer delivery addresses for direct web and WhatsApp orders."""
    __tablename__ = "customer_addresses"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    customer_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True)
    label: Mapped[str] = mapped_column(String(50), default="Home")
    address_line: Mapped[str] = mapped_column(Text, nullable=False)
    landmark: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    city: Mapped[str] = mapped_column(String(80), default="Hyderabad")
    pincode: Mapped[str] = mapped_column(String(20), nullable=False)
    latitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    longitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class RiderAssignment(Base, OutletScopedMixin):
    """In-house or 3rd-party logistics rider assignment and dispatch lifecycle."""
    __tablename__ = "rider_assignments"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    order_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    rider_name: Mapped[str] = mapped_column(String(100), nullable=False)
    rider_phone: Mapped[str] = mapped_column(String(30), nullable=False)
    provider: Mapped[str] = mapped_column(String(40), default="IN_HOUSE")  # IN_HOUSE, SHADOWFAX, DUNZO, PORTER
    external_rider_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    status: Mapped[str] = mapped_column(String(40), default="ASSIGNED", index=True)  # ASSIGNED, ARRIVED_AT_STORE, PICKED_UP, IN_TRANSIT, DELIVERED, FAILED, CANCELLED
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    picked_up_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    delivered_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class AIActionAuditLog(Base, OutletScopedMixin):
    """Immutable audit trail for JayaAI action mode with preview, confirmation, and rollback state."""
    __tablename__ = "ai_action_audit_logs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    action_id: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    action_type: Mapped[str] = mapped_column(String(50), nullable=False)  # COUPON_CREATE, ITEM_86, PURCHASE_ORDER_CREATE, LOYALTY_POINTS_ADJUST, PRICE_UPDATE
    actor_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    actor_role: Mapped[str] = mapped_column(String(40), default="system")
    status: Mapped[str] = mapped_column(String(30), default="PREVIEWED", index=True)  # PREVIEWED, CONFIRMED, EXECUTED, REJECTED, ROLLED_BACK
    preview_data: Mapped[dict] = mapped_column(JSON, default=dict)
    before_snapshot: Mapped[dict] = mapped_column(JSON, default=dict)
    after_snapshot: Mapped[dict] = mapped_column(JSON, default=dict)
    rollback_payload: Mapped[dict] = mapped_column(JSON, default=dict)
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    executed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class AIDemandForecast(Base, OutletScopedMixin):
    """Historical time-series demand predictions for sales volume and raw ingredient requirements."""
    __tablename__ = "ai_demand_forecasts"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    forecast_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    forecast_type: Mapped[str] = mapped_column(String(30), nullable=False)  # HOURLY_SALES, DAILY_CATEGORY, INGREDIENT_CONSUMPTION
    target_id: Mapped[str] = mapped_column(String(100), nullable=False)
    target_name: Mapped[str] = mapped_column(String(120), nullable=False)
    predicted_value: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    confidence_lower: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    confidence_upper: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    actual_value: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 2), nullable=True)
    accuracy_error: Mapped[Optional[Decimal]] = mapped_column(Numeric(6, 4), nullable=True)
    model_version: Mapped[str] = mapped_column(String(40), default="prophet_v1")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class AIMenuEngineeringSnapshot(Base, OutletScopedMixin):
    """Kasavana & Smith BCG 4-Quadrant Menu Matrix snapshot evaluating profitability vs popularity."""
    __tablename__ = "ai_menu_engineering_snapshots"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    snapshot_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    menu_item_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("menu_items.id", ondelete="CASCADE"), nullable=False, index=True)
    item_name: Mapped[str] = mapped_column(String(120), nullable=False)
    sales_volume: Mapped[int] = mapped_column(Integer, default=0)
    total_revenue: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    total_cogs: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    gross_profit: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    food_cost_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("0.00"))
    popularity_index: Mapped[float] = mapped_column(Float, default=0.0)
    margin_index: Mapped[float] = mapped_column(Float, default=0.0)
    quadrant: Mapped[str] = mapped_column(String(30), nullable=False)  # STAR, PLOWHORSE, PUZZLE, DOG
    recommended_action: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class AICustomerChurnRisk(Base, TenantScopedMixin):
    """Predictive customer churn probability based on inter-order arrival variance."""
    __tablename__ = "ai_customer_churn_risks"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    customer_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True)
    churn_probability: Mapped[float] = mapped_column(Float, nullable=False)  # 0.0 to 1.0
    days_since_last_order: Mapped[int] = mapped_column(Integer, default=0)
    predicted_ltv: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    risk_tier: Mapped[str] = mapped_column(String(20), default="LOW")  # LOW, MEDIUM, HIGH, CRITICAL
    suggested_campaign_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, nullable=True)
    suggested_voucher_code: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    is_actioned: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class AIMarketBasketRule(Base, OutletScopedMixin):
    """Association rules for smart cross-sell and upselling based on co-occurrence in orders."""
    __tablename__ = "ai_market_basket_rules"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    antecedent_items: Mapped[list] = mapped_column(JSON, default=list)  # list of item names
    consequent_items: Mapped[list] = mapped_column(JSON, default=list)  # list of item names
    support: Mapped[float] = mapped_column(Float, default=0.0)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    lift: Mapped[float] = mapped_column(Float, default=0.0)
    suggested_upsell_phrase: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


# ==============================================================================
# PHASE 4: ENTERPRISE SAAS, CENTRAL KITCHEN & MULTI-OUTLET COMMAND MODELS
# ==============================================================================

class SaaSSubscriptionPlan(Base):
    """SaaS pricing tiers with feature entitlements, quota ceilings, and pricing."""
    __tablename__ = "saas_subscription_plans"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)  # STARTER, GROWTH, ENTERPRISE
    tier_code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    price_monthly: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    price_annual: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    max_outlets: Mapped[int] = mapped_column(Integer, default=1)
    max_monthly_orders: Mapped[int] = mapped_column(Integer, default=1000)
    max_staff_accounts: Mapped[int] = mapped_column(Integer, default=5)
    features: Mapped[list] = mapped_column(JSON, default=list)  # list of feature flag strings
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    def __init__(self, **kwargs):
        if "included_features" in kwargs and "features" not in kwargs:
            kwargs["features"] = kwargs.pop("included_features")
        kwargs.pop("max_tables_per_outlet", None)
        super().__init__(**kwargs)

    def to_dict(self):
        return {
            "id": str(self.id),
            "name": self.name,
            "tier_code": self.tier_code,
            "price_monthly": float(self.price_monthly),
            "price_annual": float(self.price_annual),
            "max_outlets": self.max_outlets,
            "max_monthly_orders": self.max_monthly_orders,
            "max_staff_accounts": self.max_staff_accounts,
            "features": self.features or [],
            "is_active": self.is_active,
        }


class TenantSubscription(Base, TenantScopedMixin):
    """Tenant active subscription lifecycle, renewal dates, and billing status."""
    __tablename__ = "tenant_subscriptions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    plan_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("saas_subscription_plans.id", ondelete="RESTRICT"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(30), default="active")  # trialing, active, past_due, canceled, paused
    billing_cycle: Mapped[str] = mapped_column(String(20), default="monthly")  # monthly, annual
    current_period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    current_period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    trial_end: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    cancel_at_period_end: Mapped[bool] = mapped_column(Boolean, default=False)
    external_customer_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    external_subscription_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    plan = relationship("SaaSSubscriptionPlan")

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "plan_id": str(self.plan_id),
            "status": self.status,
            "billing_cycle": self.billing_cycle,
            "current_period_start": self.current_period_start.isoformat() if self.current_period_start else None,
            "current_period_end": self.current_period_end.isoformat() if self.current_period_end else None,
            "trial_end": self.trial_end.isoformat() if self.trial_end else None,
            "cancel_at_period_end": self.cancel_at_period_end,
            "plan_name": self.plan.name if self.plan else None,
        }


class TenantUsageMeter(Base, TenantScopedMixin):
    """Granular monthly usage counters for quota enforcement."""
    __tablename__ = "tenant_usage_meters"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    metric_name: Mapped[str] = mapped_column(String(50), nullable=False, index=True)  # orders_count, active_devices, staff_accounts
    period_month: Mapped[str] = mapped_column(String(7), nullable=False, index=True)  # YYYY-MM
    quantity: Mapped[int] = mapped_column(Integer, default=0)
    last_updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "metric_name": self.metric_name,
            "period_month": self.period_month,
            "quantity": self.quantity,
            "last_updated_at": self.last_updated_at.isoformat() if self.last_updated_at else None,
        }


class FeatureFlag(Base, TenantScopedMixin):
    """Tenant-level and global feature toggles."""
    __tablename__ = "feature_flags"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    flag_key: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    rules: Mapped[dict] = mapped_column(JSON, default=dict)
    description: Mapped[str] = mapped_column(String(255), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id) if self.tenant_id else None,
            "flag_key": self.flag_key,
            "is_enabled": self.is_enabled,
            "rules": self.rules or {},
            "description": self.description,
        }


class CentralKitchenFacility(Base, OutletScopedMixin):
    """Specialized hub outlet producing semi-finished goods and bulk raw stock."""
    __tablename__ = "central_kitchen_facilities"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    facility_name: Mapped[str] = mapped_column(String(120), nullable=False)
    capacity_kg_per_day: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("1000.00"))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "outlet_id": str(self.outlet_id),
            "facility_name": self.facility_name,
            "capacity_kg_per_day": float(self.capacity_kg_per_day),
            "is_active": self.is_active,
        }


class CentralKitchenBatch(Base, OutletScopedMixin):
    """Production runs of prepared bases, gravies, and marinades."""
    __tablename__ = "central_kitchen_batches"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    batch_code: Mapped[str] = mapped_column(String(60), unique=True, nullable=False, index=True)
    product_name: Mapped[str] = mapped_column(String(120), nullable=False)
    recipe_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, nullable=True)
    produced_quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    remaining_quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    unit: Mapped[str] = mapped_column(String(20), default="kg")
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    prepared_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="quality_passed")  # in_production, quality_passed, quarantined, depleted

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "outlet_id": str(self.outlet_id),
            "batch_code": self.batch_code,
            "product_name": self.product_name,
            "produced_quantity": float(self.produced_quantity),
            "remaining_quantity": float(self.remaining_quantity),
            "unit": self.unit,
            "unit_cost": float(self.unit_cost),
            "prepared_at": self.prepared_at.isoformat() if self.prepared_at else None,
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
            "status": self.status,
        }


class InterOutletTransfer(Base, TenantScopedMixin):
    """Stock movement order from Central Kitchen to Outlet or between Outlets."""
    __tablename__ = "inter_outlet_transfers"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    transfer_number: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    source_outlet_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("outlets.id", ondelete="RESTRICT"), nullable=False, index=True)
    destination_outlet_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("outlets.id", ondelete="RESTRICT"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(30), default="requested")  # requested, approved, dispatched, received, rejected, cancelled
    total_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    notes: Mapped[str] = mapped_column(Text, default="")
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    dispatched_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    received_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    dispatched_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, nullable=True)
    received_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, nullable=True)

    items = relationship("InterOutletTransferItem", back_populates="transfer", cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "transfer_number": self.transfer_number,
            "source_outlet_id": str(self.source_outlet_id),
            "destination_outlet_id": str(self.destination_outlet_id),
            "status": self.status,
            "total_cost": float(self.total_cost),
            "notes": self.notes,
            "requested_at": self.requested_at.isoformat() if self.requested_at else None,
            "dispatched_at": self.dispatched_at.isoformat() if self.dispatched_at else None,
            "received_at": self.received_at.isoformat() if self.received_at else None,
            "items": [item.to_dict() for item in self.items],
        }


class InterOutletTransferItem(Base):
    """Line items inside an inter-outlet transfer."""
    __tablename__ = "inter_outlet_transfer_items"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    transfer_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("inter_outlet_transfers.id", ondelete="CASCADE"), nullable=False, index=True)
    raw_material_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("raw_materials.id", ondelete="RESTRICT"), nullable=False)
    requested_qty: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    dispatched_qty: Mapped[Decimal] = mapped_column(Numeric(12, 3), default=Decimal("0.000"))
    received_qty: Mapped[Decimal] = mapped_column(Numeric(12, 3), default=Decimal("0.000"))
    discrepancy_qty: Mapped[Decimal] = mapped_column(Numeric(12, 3), default=Decimal("0.000"))  # transit wastage / missing
    unit: Mapped[str] = mapped_column(String(20), default="kg")
    batch_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, nullable=True)
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))

    transfer = relationship("InterOutletTransfer", back_populates="items")
    raw_material = relationship("RawMaterial")

    def to_dict(self):
        return {
            "id": str(self.id),
            "transfer_id": str(self.transfer_id),
            "raw_material_id": str(self.raw_material_id),
            "material_name": self.raw_material.name if self.raw_material else None,
            "requested_qty": float(self.requested_qty),
            "dispatched_qty": float(self.dispatched_qty),
            "received_qty": float(self.received_qty),
            "discrepancy_qty": float(self.discrepancy_qty),
            "unit": self.unit,
            "unit_cost": float(self.unit_cost),
        }


class FranchiseAgreement(Base, OutletScopedMixin):
    """Franchise commercial terms, royalty calculations, and contract dates."""
    __tablename__ = "franchise_agreements"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    franchisee_name: Mapped[str] = mapped_column(String(120), nullable=False)
    franchisee_contact: Mapped[str] = mapped_column(String(50), default="")
    royalty_percentage: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("5.00"))  # 5% of net sales
    flat_monthly_fee: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    agreement_start_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    agreement_end_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="active")  # active, expired, terminated
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "outlet_id": str(self.outlet_id),
            "franchisee_name": self.franchisee_name,
            "franchisee_contact": self.franchisee_contact,
            "royalty_percentage": float(self.royalty_percentage),
            "flat_monthly_fee": float(self.flat_monthly_fee),
            "agreement_start_date": self.agreement_start_date.isoformat(),
            "agreement_end_date": self.agreement_end_date.isoformat(),
            "status": self.status,
        }


class FranchiseRoyaltyLedger(Base, OutletScopedMixin):
    """Monthly franchise royalty billing and settlement ledger."""
    __tablename__ = "franchise_royalty_ledgers"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    agreement_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("franchise_agreements.id", ondelete="CASCADE"), nullable=False, index=True)
    billing_period: Mapped[str] = mapped_column(String(7), nullable=False, index=True)  # YYYY-MM
    gross_sales: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    net_sales: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    calculated_royalty: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    flat_fee: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    total_due: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    paid_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending, invoiced, paid, disputed
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    agreement = relationship("FranchiseAgreement")

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "outlet_id": str(self.outlet_id),
            "agreement_id": str(self.agreement_id),
            "billing_period": self.billing_period,
            "gross_sales": float(self.gross_sales),
            "net_sales": float(self.net_sales),
            "calculated_royalty": float(self.calculated_royalty),
            "flat_fee": float(self.flat_fee),
            "total_due": float(self.total_due),
            "paid_amount": float(self.paid_amount),
            "status": self.status,
        }


class EmployeeProfile(Base, OutletScopedMixin):
    """Staff workforce records, designation, compensation, and active status."""
    __tablename__ = "employee_profiles"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    employee_code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    role_title: Mapped[str] = mapped_column(String(60), nullable=False)  # Head Chef, Sous Chef, Waiter, Cashier, Barista
    department: Mapped[str] = mapped_column(String(40), default="floor")  # kitchen, floor, bar, management
    employment_type: Mapped[str] = mapped_column(String(30), default="full_time")  # full_time, part_time, contract
    base_salary_monthly: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    hourly_rate: Mapped[Decimal] = mapped_column(Numeric(8, 2), default=Decimal("0.00"))
    bank_account_number: Mapped[str] = mapped_column(String(50), default="")
    ifsc_code: Mapped[str] = mapped_column(String(20), default="")
    pos_access_pin_hash: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="active")  # active, inactive, on_leave, terminated
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "outlet_id": str(self.outlet_id),
            "employee_code": self.employee_code,
            "full_name": self.full_name,
            "role_title": self.role_title,
            "department": self.department,
            "employment_type": self.employment_type,
            "base_salary_monthly": float(self.base_salary_monthly),
            "hourly_rate": float(self.hourly_rate),
            "status": self.status,
            "joined_at": self.joined_at.isoformat() if self.joined_at else None,
        }


class ShiftRoster(Base, OutletScopedMixin):
    """Weekly staff shift scheduling and station assignment."""
    __tablename__ = "shift_rosters"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    employee_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("employee_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    roster_date: Mapped[str] = mapped_column(String(10), nullable=False, index=True)  # YYYY-MM-DD
    start_time: Mapped[str] = mapped_column(String(8), nullable=False)  # HH:MM:SS
    end_time: Mapped[str] = mapped_column(String(8), nullable=False)    # HH:MM:SS
    shift_type: Mapped[str] = mapped_column(String(20), default="morning")  # morning, evening, night, double
    assigned_station_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="scheduled")  # scheduled, completed, absent, swapped
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    employee = relationship("EmployeeProfile")

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "outlet_id": str(self.outlet_id),
            "employee_id": str(self.employee_id),
            "employee_name": self.employee.full_name if self.employee else None,
            "roster_date": self.roster_date,
            "start_time": self.start_time,
            "end_time": self.end_time,
            "shift_type": self.shift_type,
            "status": self.status,
        }


class AttendanceRecord(Base, OutletScopedMixin):
    """Clock-in and clock-out timestamps with hours worked verification."""
    __tablename__ = "attendance_records"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    employee_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("employee_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    clock_in_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    clock_out_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    total_hours: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("0.00"))
    verified_by_pin: Mapped[bool] = mapped_column(Boolean, default=True)
    status: Mapped[str] = mapped_column(String(20), default="present")  # present, late, half_day, overtime
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    employee = relationship("EmployeeProfile")

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "outlet_id": str(self.outlet_id),
            "employee_id": str(self.employee_id),
            "employee_name": self.employee.full_name if self.employee else None,
            "clock_in_at": self.clock_in_at.isoformat() if self.clock_in_at else None,
            "clock_out_at": self.clock_out_at.isoformat() if self.clock_out_at else None,
            "total_hours": float(self.total_hours),
            "status": self.status,
        }


class TipsDistributionLedger(Base, OutletScopedMixin):
    """Daily/weekly tip pool collection and staff disbursement."""
    __tablename__ = "tips_distribution_ledgers"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    distribution_date: Mapped[str] = mapped_column(String(10), nullable=False, index=True)  # YYYY-MM-DD
    total_tips_collected: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    distribution_method: Mapped[str] = mapped_column(String(30), default="equal_split")  # equal_split, hours_worked_ratio
    distribution_breakdown: Mapped[dict] = mapped_column(JSON, default=dict)  # {employee_id: amount}
    payout_status: Mapped[str] = mapped_column(String(20), default="pending")  # pending, disbursed
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "outlet_id": str(self.outlet_id),
            "distribution_date": self.distribution_date,
            "total_tips_collected": float(self.total_tips_collected),
            "distribution_method": self.distribution_method,
            "distribution_breakdown": self.distribution_breakdown or {},
            "payout_status": self.payout_status,
        }


class PayrollRun(Base, OutletScopedMixin):
    """Monthly payroll batch calculation and authorization."""
    __tablename__ = "payroll_runs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    payroll_month: Mapped[str] = mapped_column(String(7), nullable=False, index=True)  # YYYY-MM
    total_gross: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    total_deductions: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    total_net: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    status: Mapped[str] = mapped_column(String(20), default="draft")  # draft, approved, disbursed
    processed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    approved_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, nullable=True)

    items = relationship("PayrollEmployeeItem", back_populates="payroll_run", cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "outlet_id": str(self.outlet_id),
            "payroll_month": self.payroll_month,
            "total_gross": float(self.total_gross),
            "total_deductions": float(self.total_deductions),
            "total_net": float(self.total_net),
            "status": self.status,
            "processed_at": self.processed_at.isoformat() if self.processed_at else None,
            "items": [item.to_dict() for item in self.items],
        }


class PayrollEmployeeItem(Base):
    """Line item pay-slip breakdown per staff member in a payroll run."""
    __tablename__ = "payroll_employee_items"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    payroll_run_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("payroll_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    employee_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("employee_profiles.id", ondelete="RESTRICT"), nullable=False)
    basic_pay: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    overtime_pay: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    tips_share: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    allowances: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    deductions: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    net_pay: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    payment_status: Mapped[str] = mapped_column(String(20), default="pending")  # pending, paid

    payroll_run = relationship("PayrollRun", back_populates="items")
    employee = relationship("EmployeeProfile")

    def to_dict(self):
        return {
            "id": str(self.id),
            "payroll_run_id": str(self.payroll_run_id),
            "employee_id": str(self.employee_id),
            "employee_name": self.employee.full_name if self.employee else None,
            "basic_pay": float(self.basic_pay),
            "overtime_pay": float(self.overtime_pay),
            "tips_share": float(self.tips_share),
            "allowances": float(self.allowances),
            "deductions": float(self.deductions),
            "net_pay": float(self.net_pay),
            "payment_status": self.payment_status,
        }


class TaskItem(Base, OutletScopedMixin):
    """Staff operational task assignment and completion tracking."""
    __tablename__ = "task_items"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    category: Mapped[str] = mapped_column(String(50), default="general")  # kitchen, floor, bar, inventory, cleaning, general
    priority: Mapped[str] = mapped_column(String(20), default="medium")  # low, medium, high, urgent
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending, in_progress, completed, cancelled
    assigned_to_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("employee_profiles.id", ondelete="SET NULL"), nullable=True, index=True)
    assigned_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    due_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("employee_profiles.id", ondelete="SET NULL"), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    assigned_to = relationship("EmployeeProfile", foreign_keys=[assigned_to_id])
    completed_by = relationship("EmployeeProfile", foreign_keys=[completed_by_id])

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "outlet_id": str(self.outlet_id),
            "title": self.title,
            "description": self.description,
            "category": self.category,
            "priority": self.priority,
            "status": self.status,
            "assigned_to_id": str(self.assigned_to_id) if self.assigned_to_id else None,
            "assigned_to_name": self.assigned_to.full_name if self.assigned_to else None,
            "assigned_by_id": str(self.assigned_by_id) if self.assigned_by_id else None,
            "due_at": self.due_at.isoformat() if self.due_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "completed_by_id": str(self.completed_by_id) if self.completed_by_id else None,
            "completed_by_name": self.completed_by.full_name if self.completed_by else None,
            "notes": self.notes,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Checklist(Base, OutletScopedMixin):
    """Operational checklists for shift opening, closing, hygiene, and handover."""
    __tablename__ = "checklists"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    checklist_type: Mapped[str] = mapped_column(String(50), default="opening")  # opening, closing, hygiene, inventory, shift_handover
    department: Mapped[str] = mapped_column(String(50), default="all")  # kitchen, floor, bar, billing, all
    items: Mapped[list] = mapped_column(JSON, default=list)  # list of {"id": str, "title": str, "required": bool}
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "outlet_id": str(self.outlet_id),
            "title": self.title,
            "checklist_type": self.checklist_type,
            "department": self.department,
            "items": self.items or [],
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class ChecklistRun(Base, OutletScopedMixin):
    """Execution record of an operational checklist during a shift."""
    __tablename__ = "checklist_runs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    checklist_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("checklists.id", ondelete="CASCADE"), nullable=False, index=True)
    shift_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, nullable=True)
    completed_by_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("employee_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    verified_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="completed")  # in_progress, completed, verified, rejected
    responses: Mapped[dict] = mapped_column(JSON, default=dict)  # {"item_id": {"completed": bool, "note": str}}
    manager_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    checklist = relationship("Checklist")
    completed_by = relationship("EmployeeProfile", foreign_keys=[completed_by_id])
    verified_by = relationship("User", foreign_keys=[verified_by_id])

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "outlet_id": str(self.outlet_id),
            "checklist_id": str(self.checklist_id),
            "checklist_title": self.checklist.title if self.checklist else None,
            "shift_id": str(self.shift_id) if self.shift_id else None,
            "completed_by_id": str(self.completed_by_id),
            "completed_by_name": self.completed_by.full_name if self.completed_by else None,
            "verified_by_id": str(self.verified_by_id) if self.verified_by_id else None,
            "verified_by_name": self.verified_by.email if self.verified_by else None,
            "status": self.status,
            "responses": self.responses or {},
            "manager_notes": self.manager_notes,
            "verified_at": self.verified_at.isoformat() if self.verified_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class ShiftHandover(Base, OutletScopedMixin):
    """Formal shift handover record between outgoing and incoming staff."""
    __tablename__ = "shift_handovers"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    shift_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, nullable=True)
    from_staff_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("employee_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    to_staff_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("employee_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    cash_float_transferred: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    cash_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    handover_notes: Mapped[str] = mapped_column(Text, default="")
    pending_orders_count: Mapped[int] = mapped_column(Integer, default=0)
    checklist_run_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("checklist_runs.id", ondelete="SET NULL"), nullable=True)
    manager_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    manager_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    manager_notes: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending, verified, rejected
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    from_staff = relationship("EmployeeProfile", foreign_keys=[from_staff_id])
    to_staff = relationship("EmployeeProfile", foreign_keys=[to_staff_id])
    checklist_run = relationship("ChecklistRun", foreign_keys=[checklist_run_id])

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "outlet_id": str(self.outlet_id),
            "shift_id": str(self.shift_id) if self.shift_id else None,
            "from_staff_id": str(self.from_staff_id),
            "from_staff_name": self.from_staff.full_name if self.from_staff else None,
            "to_staff_id": str(self.to_staff_id),
            "to_staff_name": self.to_staff.full_name if self.to_staff else None,
            "cash_float_transferred": float(self.cash_float_transferred),
            "cash_verified": self.cash_verified,
            "handover_notes": self.handover_notes,
            "pending_orders_count": self.pending_orders_count,
            "checklist_run_id": str(self.checklist_run_id) if self.checklist_run_id else None,
            "manager_verified": self.manager_verified,
            "manager_id": str(self.manager_id) if self.manager_id else None,
            "manager_notes": self.manager_notes,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "verified_at": self.verified_at.isoformat() if self.verified_at else None,
        }


class WhiteLabelConfig(Base, TenantScopedMixin):
    """Custom branding, colors, logos, and receipt styles per tenant."""
    __tablename__ = "white_label_configs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    brand_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("brands.id", ondelete="SET NULL"), nullable=True)
    app_title: Mapped[str] = mapped_column(String(120), default="Restaurant OS")
    logo_url: Mapped[str] = mapped_column(String(255), default="")
    favicon_url: Mapped[str] = mapped_column(String(255), default="")
    primary_color: Mapped[str] = mapped_column(String(30), default="#D97706")  # Warm Amber
    secondary_color: Mapped[str] = mapped_column(String(30), default="#1E293B")
    font_family: Mapped[str] = mapped_column(String(50), default="Inter")
    receipt_header: Mapped[str] = mapped_column(Text, default="Thank you for dining with us!")
    receipt_footer: Mapped[str] = mapped_column(Text, default="Visit again soon!")
    support_email: Mapped[str] = mapped_column(String(120), default="")
    support_phone: Mapped[str] = mapped_column(String(30), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "brand_id": str(self.brand_id) if self.brand_id else None,
            "app_title": self.app_title,
            "logo_url": self.logo_url,
            "primary_color": self.primary_color,
            "secondary_color": self.secondary_color,
            "font_family": self.font_family,
            "receipt_header": self.receipt_header,
            "receipt_footer": self.receipt_footer,
            "support_email": self.support_email,
            "support_phone": self.support_phone,
        }


class CustomDomainMapping(Base, TenantScopedMixin):
    """Custom FQDN routing mapping domain to tenant."""
    __tablename__ = "custom_domain_mappings"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    domain_name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    ssl_status: Mapped[str] = mapped_column(String(20), default="pending")  # pending, active, failed
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "domain_name": self.domain_name,
            "ssl_status": self.ssl_status,
            "is_verified": self.is_verified,
        }


class TenantApiKey(Base, TenantScopedMixin):
    """Hashed developer API keys with fine-grained RBAC scopes."""
    __tablename__ = "tenant_api_keys"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    key_prefix: Mapped[str] = mapped_column(String(16), nullable=False, index=True)  # e.g. jaya_live_
    hashed_key: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    scopes: Mapped[list] = mapped_column(JSON, default=list)  # ["orders:read", "inventory:sync", "pos:write"]
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_used_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "key_prefix": self.key_prefix,
            "name": self.name,
            "scopes": self.scopes or [],
            "is_active": self.is_active,
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
            "last_used_at": self.last_used_at.isoformat() if self.last_used_at else None,
        }


class DeveloperWebhookSubscription(Base, TenantScopedMixin):
    """Outbound developer webhooks dispatched to ERPs and accounting systems."""
    __tablename__ = "developer_webhook_subscriptions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    target_url: Mapped[str] = mapped_column(String(255), nullable=False)
    secret_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    subscribed_events: Mapped[list] = mapped_column(JSON, default=list)  # ["order.created", "stock.low", "shift.closed"]
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    failure_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "target_url": self.target_url,
            "subscribed_events": self.subscribed_events or [],
            "is_active": self.is_active,
            "failure_count": self.failure_count,
        }


class DeveloperWebhookDelivery(Base):
    """Delivery log and retry status for outbound developer webhooks."""
    __tablename__ = "developer_webhook_deliveries"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    subscription_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("developer_webhook_subscriptions.id", ondelete="CASCADE"), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(60), nullable=False)
    payload: Mapped[dict] = mapped_column(JSON, nullable=False)
    status_code: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    response_body: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    attempt_count: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(20), default="delivered")  # delivered, failed, dead_letter
    delivered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    def to_dict(self):
        return {
            "id": str(self.id),
            "subscription_id": str(self.subscription_id),
            "event_type": self.event_type,
            "status_code": self.status_code,
            "attempt_count": self.attempt_count,
            "status": self.status,
            "delivered_at": self.delivered_at.isoformat(),
        }


class PrinterStationMapping(Base, OutletScopedMixin):
    """Hardware printer routing per kitchen station or POS bill counter."""
    __tablename__ = "printer_station_mappings"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    station_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("kitchen_stations.id", ondelete="SET NULL"), nullable=True)
    printer_name: Mapped[str] = mapped_column(String(80), nullable=False)
    connection_type: Mapped[str] = mapped_column(String(30), default="network_ip")  # network_ip, usb, bluetooth
    network_address: Mapped[str] = mapped_column(String(120), nullable=False)  # 192.168.1.200:9100 or COM3
    paper_width_mm: Mapped[int] = mapped_column(Integer, default=80)  # 80mm or 58mm
    is_bill_printer: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    station = relationship("KitchenStation")

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "outlet_id": str(self.outlet_id),
            "station_id": str(self.station_id) if self.station_id else None,
            "printer_name": self.printer_name,
            "connection_type": self.connection_type,
            "network_address": self.network_address,
            "paper_width_mm": self.paper_width_mm,
            "is_bill_printer": self.is_bill_printer,
            "is_active": self.is_active,
        }


class DevicePairingCode(Base, OutletScopedMixin):
    """Short-lived 6-digit PIN for pairing physical hardware POS/KDS tablets."""
    __tablename__ = "device_pairing_codes"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    pairing_pin: Mapped[str] = mapped_column(String(6), nullable=False, index=True)
    device_type: Mapped[str] = mapped_column(String(40), default="pos_terminal")
    device_name: Mapped[str] = mapped_column(String(80), default="Terminal")
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    is_used: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "outlet_id": str(self.outlet_id),
            "pairing_pin": self.pairing_pin,
            "device_type": self.device_type,
            "device_name": self.device_name,
            "expires_at": self.expires_at.isoformat(),
            "is_used": self.is_used,
        }


class PrintJob(Base, OutletScopedMixin):
    """Persistent hardware print queue for ESC/POS receipt and KOT thermal printing."""
    __tablename__ = "print_jobs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    printer_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("printer_station_mappings.id", ondelete="SET NULL"), nullable=True)
    station_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("kitchen_stations.id", ondelete="SET NULL"), nullable=True)
    order_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("orders.id", ondelete="CASCADE"), nullable=True)
    job_type: Mapped[str] = mapped_column(String(30), default="receipt")  # receipt, kot, test_slip, shift_summary
    status: Mapped[str] = mapped_column(String(20), default="queued")  # queued, printing, completed, failed
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, default=5)
    payload_text: Mapped[str] = mapped_column(Text, nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    idempotency_key: Mapped[Optional[str]] = mapped_column(String(120), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    printer = relationship("PrinterStationMapping")
    station = relationship("KitchenStation")
    order = relationship("Order")

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "outlet_id": str(self.outlet_id),
            "printer_id": str(self.printer_id) if self.printer_id else None,
            "station_id": str(self.station_id) if self.station_id else None,
            "order_id": str(self.order_id) if self.order_id else None,
            "job_type": self.job_type,
            "status": self.status,
            "attempts": self.attempts,
            "max_attempts": self.max_attempts,
            "payload_text": self.payload_text,
            "error_message": self.error_message,
            "idempotency_key": self.idempotency_key,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class FraudIncident(Base, OutletScopedMixin):
    """Suspicious loss prevention events flagged by rule-based anomaly scoring."""
    __tablename__ = "fraud_incidents"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    incident_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)  # post_bill_void, excessive_discount, drawer_pop_no_sale, cash_variance
    severity: Mapped[str] = mapped_column(String(20), default="medium")  # low, medium, high, critical
    risk_score: Mapped[int] = mapped_column(Integer, default=50)  # 0 to 100
    details: Mapped[dict] = mapped_column(JSON, default=dict)
    cashier_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    is_resolved: Mapped[bool] = mapped_column(Boolean, default=False)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, nullable=True)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    cashier = relationship("User")

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "outlet_id": str(self.outlet_id),
            "incident_type": self.incident_type,
            "severity": self.severity,
            "risk_score": self.risk_score,
            "details": self.details or {},
            "cashier_user_id": str(self.cashier_user_id) if self.cashier_user_id else None,
            "is_resolved": self.is_resolved,
            "notes": self.notes,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class AIGovernanceMetric(Base, TenantScopedMixin):
    """Audit telemetry for AI query evaluation, latency, tokens, and safety."""
    __tablename__ = "ai_governance_metrics"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    query_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    model_name: Mapped[str] = mapped_column(String(60), default="gemini-1.5-flash")
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0)
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0)
    latency_ms: Mapped[float] = mapped_column(Float, default=0.0)
    sql_complexity_score: Mapped[int] = mapped_column(Integer, default=1)
    safety_passed: Mapped[bool] = mapped_column(Boolean, default=True)
    feedback_rating: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # 1 to 5 stars
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    def to_dict(self):
        return {
            "id": str(self.id),
            "tenant_id": str(self.tenant_id),
            "query_hash": self.query_hash,
            "model_name": self.model_name,
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "latency_ms": self.latency_ms,
            "safety_passed": self.safety_passed,
            "feedback_rating": self.feedback_rating,
            "recorded_at": self.recorded_at.isoformat() if self.recorded_at else None,
        }


