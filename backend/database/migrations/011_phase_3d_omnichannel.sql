-- Phase 3D Omnichannel & AI Data Model

-- 1. Orders Omnichannel Expansion
ALTER TABLE orders 
ADD COLUMN IF NOT EXISTS channel VARCHAR(50) DEFAULT 'direct',
ADD COLUMN IF NOT EXISTS channel_order_id VARCHAR(100);

CREATE INDEX IF NOT EXISTS idx_orders_channel ON orders(channel);
CREATE INDEX IF NOT EXISTS idx_orders_channel_order_id ON orders(channel_order_id);

-- 2. Channel Price Synchronization
CREATE TABLE IF NOT EXISTS channel_prices (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES tenants(id),
    outlet_id UUID NOT NULL REFERENCES outlets(id),
    menu_item_id UUID NOT NULL REFERENCES menu_items(id) ON DELETE CASCADE,
    channel VARCHAR(50) NOT NULL,
    price INTEGER NOT NULL,
    active BOOLEAN DEFAULT true,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (outlet_id, menu_item_id, channel)
);

CREATE INDEX IF NOT EXISTS idx_channel_prices_item_channel ON channel_prices(menu_item_id, channel);

-- 3. Aggregator Settlements
CREATE TABLE IF NOT EXISTS aggregator_settlements (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES tenants(id),
    outlet_id UUID NOT NULL REFERENCES outlets(id),
    channel VARCHAR(50) NOT NULL,
    payout_date DATE NOT NULL,
    total_orders INTEGER NOT NULL,
    gross_sales INTEGER NOT NULL,
    platform_fees INTEGER NOT NULL,
    tcs INTEGER NOT NULL,
    net_payout INTEGER NOT NULL,
    status VARCHAR(20) DEFAULT 'pending',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_aggregator_settlements_date ON aggregator_settlements(channel, payout_date);

-- 4. Multi-station KDS Routing & Kitchen Pacing
ALTER TABLE menu_categories
ADD COLUMN IF NOT EXISTS routing_station VARCHAR(50) DEFAULT 'Main Kitchen';

ALTER TABLE menu_items
ADD COLUMN IF NOT EXISTS prep_time_seconds INTEGER DEFAULT 600;

ALTER TABLE kot_items
ADD COLUMN IF NOT EXISTS station_id VARCHAR(50) DEFAULT 'Main Kitchen',
ADD COLUMN IF NOT EXISTS target_completion_time TIMESTAMP WITH TIME ZONE;

-- 8. JayaAI Forecasting
CREATE TABLE IF NOT EXISTS ai_forecasts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES tenants(id),
    outlet_id UUID NOT NULL REFERENCES outlets(id),
    target_date DATE NOT NULL,
    predicted_sales INTEGER NOT NULL,
    predicted_footfall INTEGER NOT NULL,
    confidence_interval VARCHAR(20),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (outlet_id, target_date)
);

-- 9. Churn Prediction
ALTER TABLE customers
ADD COLUMN IF NOT EXISTS churn_risk_score DECIMAL(5,2) DEFAULT 0.0;
