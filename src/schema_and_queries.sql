-- ====================================================================
-- Retail Sales & Inventory Intelligence System - Schema & Views
-- Database: SQLite
-- ====================================================================

-- Enable Foreign Key Support
PRAGMA foreign_keys = ON;

-- --------------------------------------------------------------------
-- 1. Table Creation DDL (Reference Schema)
-- --------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS categories (
    category_id INTEGER PRIMARY KEY,
    category_name TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS brands (
    brand_id INTEGER PRIMARY KEY,
    brand_name TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS products (
    product_id INTEGER PRIMARY KEY,
    product_name TEXT NOT NULL,
    brand_id INTEGER NOT NULL,
    category_id INTEGER NOT NULL,
    model_year INTEGER NOT NULL,
    list_price REAL NOT NULL,
    FOREIGN KEY (brand_id) REFERENCES brands (brand_id) ON DELETE CASCADE,
    FOREIGN KEY (category_id) REFERENCES categories (category_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS stores (
    store_id INTEGER PRIMARY KEY,
    store_name TEXT NOT NULL,
    phone TEXT,
    email TEXT,
    street TEXT,
    city TEXT,
    state TEXT,
    zip_code TEXT
);

CREATE TABLE IF NOT EXISTS staffs (
    staff_id INTEGER PRIMARY KEY,
    first_name TEXT NOT NULL,
    last_name TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL,
    phone TEXT,
    active INTEGER NOT NULL,
    store_id INTEGER NOT NULL,
    manager_id INTEGER,
    FOREIGN KEY (store_id) REFERENCES stores (store_id) ON DELETE CASCADE,
    FOREIGN KEY (manager_id) REFERENCES staffs (staff_id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS customers (
    customer_id INTEGER PRIMARY KEY,
    first_name TEXT NOT NULL,
    last_name TEXT NOT NULL,
    phone TEXT,
    email TEXT NOT NULL,
    street TEXT,
    city TEXT,
    state TEXT,
    zip_code TEXT
);

CREATE TABLE IF NOT EXISTS orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER,
    order_status INTEGER NOT NULL, -- 1 = Pending; 2 = Processing; 3 = Rejected; 4 = Completed
    order_date TEXT NOT NULL,
    required_date TEXT NOT NULL,
    shipped_date TEXT,
    store_id INTEGER NOT NULL,
    staff_id INTEGER NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customers (customer_id) ON DELETE SET NULL,
    FOREIGN KEY (store_id) REFERENCES stores (store_id) ON DELETE CASCADE,
    FOREIGN KEY (staff_id) REFERENCES staffs (staff_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS order_items (
    order_id INTEGER,
    item_id INTEGER,
    product_id INTEGER NOT NULL,
    quantity INTEGER NOT NULL,
    list_price REAL NOT NULL,
    discount REAL NOT NULL DEFAULT 0.0,
    PRIMARY KEY (order_id, item_id),
    FOREIGN KEY (order_id) REFERENCES orders (order_id) ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products (product_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS stocks (
    store_id INTEGER,
    product_id INTEGER,
    quantity INTEGER NOT NULL,
    PRIMARY KEY (store_id, product_id),
    FOREIGN KEY (store_id) REFERENCES stores (store_id) ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products (product_id) ON DELETE CASCADE
);

-- --------------------------------------------------------------------
-- 2. Performance Indexes
-- --------------------------------------------------------------------
CREATE INDEX IF NOT EXISTS idx_orders_customer ON orders(customer_id);
CREATE INDEX IF NOT EXISTS idx_orders_store ON orders(store_id);
CREATE INDEX IF NOT EXISTS idx_orders_staff ON orders(staff_id);
CREATE INDEX IF NOT EXISTS idx_orders_date ON orders(order_date);
CREATE INDEX IF NOT EXISTS idx_order_items_product ON order_items(product_id);
CREATE INDEX IF NOT EXISTS idx_products_brand ON products(brand_id);
CREATE INDEX IF NOT EXISTS idx_products_category ON products(category_id);
CREATE INDEX IF NOT EXISTS idx_stocks_product ON stocks(product_id);

-- --------------------------------------------------------------------
-- 3. SQL Views for Business Use Cases
-- --------------------------------------------------------------------

-- Use Case 1: Store-wise and Region-wise Sales Analysis
-- Provides aggregate sales by store name, store city, and store state (region)
DROP VIEW IF EXISTS view_sales_by_store_region;
CREATE VIEW view_sales_by_store_region AS
SELECT 
    s.store_id,
    s.store_name,
    s.city AS store_city,
    s.state AS store_state,
    COUNT(DISTINCT o.order_id) AS total_orders,
    SUM(oi.quantity) AS total_items_sold,
    ROUND(SUM(oi.quantity * oi.list_price * (1 - oi.discount)), 2) AS total_revenue
FROM stores s
LEFT JOIN orders o ON s.store_id = o.store_id
LEFT JOIN order_items oi ON o.order_id = oi.order_id
GROUP BY s.store_id, s.store_name, s.city, s.state;


-- Use Case 2: Product-wise Sales and Inventory Trends
-- Summarizes sales volume, revenue generated, and current stock level of each product
DROP VIEW IF EXISTS view_product_sales_inventory;
CREATE VIEW view_product_sales_inventory AS
SELECT 
    p.product_id,
    p.product_name,
    c.category_name,
    b.brand_name,
    p.list_price,
    p.model_year,
    COALESCE(SUM(oi.quantity), 0) AS total_sold,
    ROUND(COALESCE(SUM(oi.quantity * oi.list_price * (1 - oi.discount)), 0), 2) AS total_revenue,
    COALESCE((SELECT SUM(quantity) FROM stocks WHERE product_id = p.product_id), 0) AS current_stock
FROM products p
JOIN categories c ON p.category_id = c.category_id
JOIN brands b ON p.brand_id = b.brand_id
LEFT JOIN order_items oi ON p.product_id = oi.product_id
GROUP BY p.product_id, p.product_name, c.category_name, b.brand_name, p.list_price, p.model_year;


-- Use Case 3: Staff Performance Reports
-- Tracks staff members, their store location, manager, and sales performance metrics
DROP VIEW IF EXISTS view_staff_performance;
CREATE VIEW view_staff_performance AS
SELECT 
    st.staff_id,
    st.first_name || ' ' || st.last_name AS staff_name,
    st.email AS staff_email,
    st.active AS is_active,
    s.store_name,
    m.first_name || ' ' || m.last_name AS manager_name,
    COUNT(DISTINCT o.order_id) AS total_orders_handled,
    ROUND(COALESCE(SUM(oi.quantity * oi.list_price * (1 - oi.discount)), 0), 2) AS total_sales_revenue,
    CASE 
        WHEN COUNT(DISTINCT o.order_id) > 0 THEN 
            ROUND(COALESCE(SUM(oi.quantity * oi.list_price * (1 - oi.discount)), 0) / COUNT(DISTINCT o.order_id), 2)
        ELSE 0 
    END AS average_order_value
FROM staffs st
JOIN stores s ON st.store_id = s.store_id
LEFT JOIN staffs m ON st.manager_id = m.staff_id
LEFT JOIN orders o ON st.staff_id = o.staff_id
LEFT JOIN order_items oi ON o.order_id = oi.order_id
GROUP BY st.staff_id, st.first_name, st.last_name, st.email, st.active, s.store_name, m.first_name, m.last_name;


-- Use Case 4: Customer Orders and Order Frequency
-- Analyzes order counts, revenue, and date metrics per customer
DROP VIEW IF EXISTS view_customer_orders;
CREATE VIEW view_customer_orders AS
SELECT 
    c.customer_id,
    c.first_name || ' ' || c.last_name AS customer_name,
    c.email AS customer_email,
    c.city AS customer_city,
    c.state AS customer_state,
    COUNT(DISTINCT o.order_id) AS total_orders,
    ROUND(COALESCE(SUM(oi.quantity * oi.list_price * (1 - oi.discount)), 0), 2) AS total_spend,
    MIN(o.order_date) AS first_order_date,
    MAX(o.order_date) AS last_order_date
FROM customers c
LEFT JOIN orders o ON c.customer_id = o.customer_id
LEFT JOIN order_items oi ON o.order_id = oi.order_id
GROUP BY c.customer_id, c.first_name, c.last_name, c.email, c.city, c.state;


-- Use Case 5: Revenue and Discount Analysis
-- Investigates the relationship between discount tiers and sales performance
DROP VIEW IF EXISTS view_revenue_and_discounts;
CREATE VIEW view_revenue_and_discounts AS
SELECT 
    oi.discount AS discount_rate,
    COUNT(DISTINCT oi.order_id) AS number_of_orders,
    SUM(oi.quantity) AS total_quantity_sold,
    ROUND(SUM(oi.quantity * oi.list_price), 2) AS gross_revenue,
    ROUND(SUM(oi.quantity * oi.list_price * oi.discount), 2) AS total_discount_given,
    ROUND(SUM(oi.quantity * oi.list_price * (1 - oi.discount)), 2) AS net_revenue,
    ROUND(AVG(oi.list_price), 2) AS average_item_price
FROM order_items oi
GROUP BY oi.discount;


-- Use Case 6: Shipping Delay Analysis
-- Monitors logistics and delays (shipped vs. required date)
DROP VIEW IF EXISTS view_delayed_shipments;
CREATE VIEW view_delayed_shipments AS
SELECT 
    o.order_id,
    o.order_date,
    o.required_date,
    o.shipped_date,
    c.first_name || ' ' || c.last_name AS customer_name,
    s.store_name,
    CASE 
        WHEN o.shipped_date IS NULL THEN 'Pending'
        WHEN o.shipped_date > o.required_date THEN 'Delayed'
        ELSE 'On Time'
    END AS shipping_status,
    CASE 
        WHEN o.shipped_date IS NULL THEN NULL
        ELSE CAST(julianday(o.shipped_date) - julianday(o.required_date) AS INTEGER)
    END AS days_delay
FROM orders o
JOIN customers c ON o.customer_id = c.customer_id
JOIN stores s ON o.store_id = s.store_id;


-- Use Case 7: Customer Demographics and Geographic Concentration
-- Measures distribution of customers, orders, and sales across geographic boundaries
DROP VIEW IF EXISTS view_customer_demographics;
CREATE VIEW view_customer_demographics AS
SELECT 
    c.state AS customer_state,
    c.city AS customer_city,
    COUNT(DISTINCT c.customer_id) AS total_customers,
    COUNT(DISTINCT o.order_id) AS total_orders,
    ROUND(COALESCE(SUM(oi.quantity * oi.list_price * (1 - oi.discount)), 0), 2) AS total_revenue
FROM customers c
LEFT JOIN orders o ON c.customer_id = o.customer_id
LEFT JOIN order_items oi ON o.order_id = oi.order_id
GROUP BY c.state, c.city;
