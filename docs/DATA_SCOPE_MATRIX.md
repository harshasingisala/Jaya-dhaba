# JAYA DHABA OS — DATA SCOPE CLASSIFICATION & OWNERSHIP MATRIX

## 1. Scope Classifications

Every entity in JAYA DHABA OS belongs to exactly one ownership policy:

### GLOBAL
Platform-level records managed across the entire multi-tenant system.
- `tenants`: Root entity representing a restaurant business / SaaS subscriber.
- `restaurant_groups`: Groups of brands/outlets belonging to a tenant.
- `site_settings`: Global system defaults.

### TENANT-SCOPED
Entities owned by a tenant. May be shared across all outlets of that tenant or scoped to a specific brand.
- `brands`: Brand identity under a tenant/group.
- `users`: Staff, managers, owners, and customers belonging to a tenant.
- `menu_categories`: Food and beverage categories under a tenant.
- `menu_items`: Menu catalog items, recipes, nutritional info.
- `campaigns`: Marketing and promotional discount campaigns.
- `vouchers`: Gift vouchers and discount coupons.
- `referrals`: Customer referral reward programs.
- `pricing_rules`: Dynamic happy-hour or day-based pricing rules.
- `pairing_rules`: Smart recommendation item pairings.
- `chat_log`: Conversational AI chat sessions per tenant.

### OUTLET-SCOPED
Entities physically located at or tied to a single brick-and-mortar outlet.
- `outlets`: Physical branch or cloud kitchen unit.
- `floors`: Physical floors within an outlet.
- `sections`: Dining sections within a floor.
- `tables` (`RestaurantTable`): Dining tables within a section/floor.
- `kitchen_stations`: Food prep stations (Tandoor, Chinese, Curry, etc.) at an outlet.
- `shifts`: Cashier register shifts.
- `cash_movements`: Cash register additions, drops, payouts, refunds.
- `devices`: POS terminals, KDS displays, kitchen printers, kiosks registered to an outlet.
- `daily_closures`: End-of-day revenue reconciliation per outlet.

### TENANT + OUTLET CONTEXTUAL
Operational and financial transactional records that carry both `tenant_id` and `outlet_id`.
- `orders`: Dine-in, pickup, delivery, or counter POS orders.
- `order_items`: Line items in an order.
- `kots`: Kitchen Order Tickets dispatched to stations.
- `kot_items`: Line items on a KOT.
- `payments`: Online payment records (Razorpay/Stripe).
- `order_payments`: POS tender records (Cash, UPI, Card, Split).
- `split_charges`: Multi-customer split bill payments.
- `inventory_items`: Raw stock counts per menu item at an outlet.
- `stock_transactions`: Real-time stock increments/decrements.
- `reservations`: Table reservations at an outlet.
- `dish_ratings`: Customer reviews on dishes.
- `feedback`: Dining feedback.
- `loyalty_ledger`: Customer points transactions.
- `audit_log`: System security and operational audit entries.
- `order_number_counter`: Sequence counters scoped per `(tenant_id, outlet_id, name)`.

---

## 2. Ownership Invariants Matrix

The system guarantees relational ownership consistency across all multi-domain transactions:

1. `Order.tenant_id == Table.tenant_id` AND `Order.outlet_id == Table.outlet_id`
2. `KOT.tenant_id == Order.tenant_id` AND `KOT.outlet_id == Order.outlet_id`
3. `KOTItem.kot_id -> KOT.tenant_id == MenuItem.tenant_id`
4. `OrderPayment.tenant_id == Order.tenant_id` AND `OrderPayment.outlet_id == Order.outlet_id`
5. `Payment.tenant_id == Order.tenant_id` AND `Payment.outlet_id == Order.outlet_id`
6. `CashMovement.tenant_id == Shift.tenant_id` AND `CashMovement.outlet_id == Shift.outlet_id`
7. `StockTransaction.tenant_id == InventoryItem.tenant_id` AND `StockTransaction.outlet_id == InventoryItem.outlet_id`
8. `Reservation.tenant_id == Table.tenant_id` AND `Reservation.outlet_id == Table.outlet_id`

Cross-tenant or cross-outlet relationships fail atomically and rollback the transaction.

---

## 3. Migration Dependency Graph

The non-destructive migration must execute in exact topological order:

```mermaid
graph TD
    T[tenants] --> G[restaurant_groups]
    T --> B[brands]
    G --> O[outlets]
    B --> O
    T --> U[users]
    O --> D[devices]
    O --> KS[kitchen_stations]
    O --> FL[floors]
    FL --> SEC[sections]
    SEC --> TB[tables]
    T --> MC[menu_categories]
    MC --> MI[menu_items]
    O --> SH[shifts]
    SH --> CM[cash_movements]
    TB --> ORD[orders]
    ORD --> OI[order_items]
    ORD --> KOT[kots]
    KOT --> KI[kot_items]
    ORD --> OP[order_payments]
    ORD --> PM[payments]
    ORD --> SC[split_charges]
    MI --> II[inventory_items]
    II --> ST[stock_transactions]
    TB --> RES[reservations]
```
