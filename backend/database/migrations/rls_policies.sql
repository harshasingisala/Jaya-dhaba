-- Phase 3A.0 SaaS Data Foundation: PostgreSQL Row-Level Security (RLS) Policies
-- Defense-in-depth tenant isolation enforcement at database engine tier.
-- Uses `app.current_tenant_id` and `app.current_outlet_id` session settings.

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Enable RLS on core multi-tenant structural tables
ALTER TABLE IF EXISTS tenants ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS restaurant_groups ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS brands ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS outlets ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS devices ENABLE ROW LEVEL SECURITY;

-- Enable RLS on operational and transactional tables
ALTER TABLE IF EXISTS users ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS tables ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS order_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS kots ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS kot_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS payments ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS order_payments ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS split_charges ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS menu_categories ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS menu_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS inventory_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS stock_transactions ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS shifts ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS cash_movements ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS reservations ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS audit_log ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS daily_closures ENABLE ROW LEVEL SECURITY;

-- Helper function to retrieve active session tenant
CREATE OR REPLACE FUNCTION current_tenant_id() RETURNS uuid AS $$
BEGIN
    RETURN NULLIF(current_setting('app.current_tenant_id', true), '')::uuid;
EXCEPTION WHEN OTHERS THEN
    RETURN NULL;
END;
$$ LANGUAGE plpgsql STABLE;

-- Helper function to retrieve active session outlet
CREATE OR REPLACE FUNCTION current_outlet_id() RETURNS uuid AS $$
BEGIN
    RETURN NULLIF(current_setting('app.current_outlet_id', true), '')::uuid;
EXCEPTION WHEN OTHERS THEN
    RETURN NULL;
END;
$$ LANGUAGE plpgsql STABLE;

-- 1. Tenants policy
DO $$
BEGIN
    DROP POLICY IF EXISTS tenant_isolation_tenants ON tenants;
    CREATE POLICY tenant_isolation_tenants ON tenants
        USING (id = current_tenant_id() OR current_tenant_id() IS NULL);
END $$;

-- 2. Outlets policy
DO $$
BEGIN
    DROP POLICY IF EXISTS tenant_isolation_outlets ON outlets;
    CREATE POLICY tenant_isolation_outlets ON outlets
        USING (tenant_id = current_tenant_id() OR current_tenant_id() IS NULL);
END $$;

-- 3. Devices policy
DO $$
BEGIN
    DROP POLICY IF EXISTS tenant_isolation_devices ON devices;
    CREATE POLICY tenant_isolation_devices ON devices
        USING (tenant_id = current_tenant_id() OR current_tenant_id() IS NULL);
END $$;

-- 4. Users policy
DO $$
BEGIN
    DROP POLICY IF EXISTS tenant_isolation_users ON users;
    CREATE POLICY tenant_isolation_users ON users
        USING (tenant_id = current_tenant_id() OR current_tenant_id() IS NULL);
END $$;

-- 5. Tables policy
DO $$
BEGIN
    DROP POLICY IF EXISTS tenant_isolation_tables ON tables;
    CREATE POLICY tenant_isolation_tables ON tables
        USING (tenant_id = current_tenant_id() OR current_tenant_id() IS NULL);
END $$;

-- 6. Orders policy
DO $$
BEGIN
    DROP POLICY IF EXISTS tenant_isolation_orders ON orders;
    CREATE POLICY tenant_isolation_orders ON orders
        USING (tenant_id = current_tenant_id() OR current_tenant_id() IS NULL);
END $$;

-- 7. Order items policy
DO $$
BEGIN
    DROP POLICY IF EXISTS tenant_isolation_order_items ON order_items;
    CREATE POLICY tenant_isolation_order_items ON order_items
        USING (tenant_id = current_tenant_id() OR current_tenant_id() IS NULL);
END $$;

-- 8. KOTs policy
DO $$
BEGIN
    DROP POLICY IF EXISTS tenant_isolation_kots ON kots;
    CREATE POLICY tenant_isolation_kots ON kots
        USING (tenant_id = current_tenant_id() OR current_tenant_id() IS NULL);
END $$;

-- 9. KOT items policy
DO $$
BEGIN
    DROP POLICY IF EXISTS tenant_isolation_kot_items ON kot_items;
    CREATE POLICY tenant_isolation_kot_items ON kot_items
        USING (tenant_id = current_tenant_id() OR current_tenant_id() IS NULL);
END $$;

-- 10. Payments & Order Payments policy
DO $$
BEGIN
    DROP POLICY IF EXISTS tenant_isolation_payments ON payments;
    CREATE POLICY tenant_isolation_payments ON payments
        USING (tenant_id = current_tenant_id() OR current_tenant_id() IS NULL);
EXCEPTION WHEN undefined_table THEN NULL;
END $$;

DO $$
BEGIN
    DROP POLICY IF EXISTS tenant_isolation_order_payments ON order_payments;
    CREATE POLICY tenant_isolation_order_payments ON order_payments
        USING (tenant_id = current_tenant_id() OR current_tenant_id() IS NULL);
EXCEPTION WHEN undefined_table THEN NULL;
END $$;

-- 11. Inventory and Stock Transactions policy
DO $$
BEGIN
    DROP POLICY IF EXISTS tenant_isolation_inventory ON inventory_items;
    CREATE POLICY tenant_isolation_inventory ON inventory_items
        USING (tenant_id = current_tenant_id() OR current_tenant_id() IS NULL);
END $$;

DO $$
BEGIN
    DROP POLICY IF EXISTS tenant_isolation_stock_tx ON stock_transactions;
    CREATE POLICY tenant_isolation_stock_tx ON stock_transactions
        USING (tenant_id = current_tenant_id() OR current_tenant_id() IS NULL);
END $$;

-- 12. Audit Log policy
DO $$
BEGIN
    DROP POLICY IF EXISTS tenant_isolation_audit_log ON audit_log;
    CREATE POLICY tenant_isolation_audit_log ON audit_log
        USING (tenant_id = current_tenant_id() OR current_tenant_id() IS NULL);
END $$;
