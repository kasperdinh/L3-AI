PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS products (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    category TEXT NOT NULL,           -- shirt, tshirt, polo, trousers, jeans, jacket, blazer, shorts
    gender TEXT NOT NULL,             -- male, female, unisex
    fit TEXT NOT NULL,                -- slim, regular, oversize
    fabric TEXT NOT NULL,
    features_json TEXT NOT NULL,      -- JSON array of feature strings
    price_vnd INTEGER NOT NULL CHECK (price_vnd >= 0),
    description TEXT NOT NULL,
    care_note TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS product_skus (
    sku_id TEXT PRIMARY KEY,
    product_id TEXT NOT NULL,
    size TEXT NOT NULL,               -- S, M, L, XL, XXL
    color TEXT NOT NULL,
    stock INTEGER NOT NULL CHECK (stock >= 0),
    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE,
    UNIQUE (product_id, size, color)
);

CREATE TABLE IF NOT EXISTS size_charts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    garment_group TEXT NOT NULL,      -- top, bottom
    gender TEXT NOT NULL,             -- male, female
    size TEXT NOT NULL,
    height_min_cm INTEGER NOT NULL,
    height_max_cm INTEGER NOT NULL,
    weight_min_kg INTEGER NOT NULL,
    weight_max_kg INTEGER NOT NULL,
    chest_min_cm INTEGER,
    chest_max_cm INTEGER,
    waist_min_cm INTEGER,
    waist_max_cm INTEGER,
    hip_min_cm INTEGER,
    hip_max_cm INTEGER,
    garment_length_cm INTEGER,
    UNIQUE (garment_group, gender, size)
);

CREATE TABLE IF NOT EXISTS promo_codes (
    code TEXT PRIMARY KEY,
    discount_percent INTEGER NOT NULL CHECK (discount_percent > 0 AND discount_percent <= 100),
    min_order_vnd INTEGER NOT NULL DEFAULT 0,
    max_discount_vnd INTEGER NOT NULL,
    description TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS carts (
    session_id TEXT PRIMARY KEY,
    promo_code TEXT,
    state TEXT NOT NULL DEFAULT 'browse', -- browse, cart, review, confirm, paid
    confirm_token TEXT,
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS cart_items (
    session_id TEXT NOT NULL,
    sku_id TEXT NOT NULL,
    qty INTEGER NOT NULL CHECK (qty > 0),
    PRIMARY KEY (session_id, sku_id),
    FOREIGN KEY (session_id) REFERENCES carts(session_id) ON DELETE CASCADE,
    FOREIGN KEY (sku_id) REFERENCES product_skus(sku_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS orders (
    order_id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'paid',  -- paid, cancelled
    subtotal_vnd INTEGER NOT NULL,
    discount_vnd INTEGER NOT NULL,
    shipping_fee_vnd INTEGER NOT NULL,
    total_vnd INTEGER NOT NULL,
    promo_code TEXT,
    customer_name TEXT,
    customer_phone TEXT,
    shipping_address TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS order_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id TEXT NOT NULL,
    sku_id TEXT NOT NULL,
    product_id TEXT NOT NULL,
    product_name TEXT NOT NULL,
    size TEXT NOT NULL,
    color TEXT NOT NULL,
    unit_price_vnd INTEGER NOT NULL,
    qty INTEGER NOT NULL CHECK (qty > 0),
    line_total_vnd INTEGER NOT NULL,
    FOREIGN KEY (order_id) REFERENCES orders(order_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS traces (
    trace_id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    endpoint TEXT NOT NULL,
    request_json TEXT NOT NULL,
    response_json TEXT NOT NULL,
    events_json TEXT NOT NULL,
    prompt_tokens INTEGER NOT NULL DEFAULT 0,
    completion_tokens INTEGER NOT NULL DEFAULT 0,
    latency_ms INTEGER NOT NULL DEFAULT 0,
    error_code TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS session_states (
    session_id TEXT PRIMARY KEY,
    history_json TEXT NOT NULL DEFAULT '[]',
    products_json TEXT NOT NULL DEFAULT '[]',
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS feedback (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    trace_id TEXT NOT NULL,
    session_id TEXT NOT NULL,
    rating TEXT NOT NULL CHECK (rating IN ('up', 'down')),
    comment TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
