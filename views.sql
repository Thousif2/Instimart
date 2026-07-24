-- Drop existing views if they exist
DROP VIEW IF EXISTS vw_customer_order_summary;
DROP VIEW IF EXISTS vw_vendor_sales_analysis;
DROP VIEW IF EXISTS vw_product_inventory_status;
DROP VIEW IF EXISTS vw_category_sales_report;
DROP VIEW IF EXISTS vw_customer_shopping_activity;

-- 1. Customer Order Summary View
-- Shows a summary of each customer's orders including total spent and order count
CREATE VIEW vw_customer_order_summary AS
SELECT 
    u.id AS customer_id,
    u.username,
    u.email,
    COUNT(o.id) AS total_orders,
    SUM(o.total_amount) AS total_spent,
    MAX(o.created_at) AS last_order_date,
    AVG(o.total_amount) AS average_order_value
FROM users u
LEFT JOIN orders o ON u.id = o.user_id
WHERE u.role = 'customer'
GROUP BY u.id, u.username, u.email;

-- 2. Vendor Sales Analysis View
-- Provides detailed sales analysis for vendors including revenue and product performance
CREATE VIEW vw_vendor_sales_analysis AS
SELECT 
    v.id AS vendor_id,
    v.username AS vendor_name,
    p.id AS product_id,
    p.name AS product_name,
    p.category,
    COUNT(oi.id) AS total_sold,
    SUM(oi.quantity) AS total_quantity,
    SUM(oi.quantity * oi.price) AS total_revenue,
    p.quantity AS current_stock
FROM users v
JOIN products p ON v.id = p.vendor_id
LEFT JOIN order_items oi ON p.id = oi.product_id
LEFT JOIN orders o ON oi.order_id = o.id
WHERE v.role = 'vendor'
GROUP BY v.id, v.username, p.id, p.name, p.category, p.quantity;

-- 3. Product Inventory Status View
-- Shows current inventory status with low stock alerts
CREATE VIEW vw_product_inventory_status AS
SELECT 
    p.id,
    p.name,
    p.category,
    p.subcategory,
    p.quantity,
    p.price,
    CASE 
        WHEN p.quantity <= 10 THEN 'Low Stock'
        WHEN p.quantity = 0 THEN 'Out of Stock'
        ELSE 'In Stock'
    END AS stock_status,
    u.username AS vendor_name,
    p.is_featured,
    p.discount
FROM products p
JOIN users u ON p.vendor_id = u.id;

-- 4. Category Sales Report View
-- Provides sales analysis by product category
CREATE VIEW vw_category_sales_report AS
SELECT 
    p.category,
    COUNT(DISTINCT o.id) AS total_orders,
    SUM(oi.quantity) AS total_items_sold,
    SUM(oi.quantity * oi.price) AS total_revenue,
    AVG(oi.price) AS average_price,
    COUNT(DISTINCT o.user_id) AS unique_customers
FROM products p
JOIN order_items oi ON p.id = oi.product_id
JOIN orders o ON oi.order_id = o.id
GROUP BY p.category;

-- 5. Customer Shopping Activity View
-- Tracks customer shopping behavior including cart and order activity
CREATE VIEW vw_customer_shopping_activity AS
SELECT 
    u.id AS customer_id,
    u.username,
    u.email,
    u.created_at AS member_since,
    COUNT(DISTINCT c.id) AS total_carts_created,
    COUNT(DISTINCT o.id) AS total_orders_placed,
    SUM(CASE WHEN o.status = 'completed' THEN 1 ELSE 0 END) AS completed_orders,
    SUM(CASE WHEN o.status = 'pending' THEN 1 ELSE 0 END) AS pending_orders,
    MAX(o.created_at) AS last_purchase_date,
    SUM(o.total_amount) AS total_spent
FROM users u
LEFT JOIN carts c ON u.id = c.user_id
LEFT JOIN orders o ON u.id = o.user_id
WHERE u.role = 'customer'
GROUP BY u.id, u.username, u.email, u.created_at; 