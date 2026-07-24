-- Customer Shopping Activity View
CREATE OR REPLACE VIEW vw_customer_shopping_activity AS
SELECT 
    u.id as customer_id,
    u.username as customer_name,
    COUNT(DISTINCT o.id) as total_orders_placed,
    COUNT(DISTINCT CASE WHEN o.status = 'completed' THEN o.id END) as completed_orders,
    COUNT(DISTINCT CASE WHEN o.status = 'pending' THEN o.id END) as pending_orders,
    COUNT(DISTINCT c.id) as total_carts_created,
    COALESCE(SUM(o.total_amount), 0) as total_spent,
    MAX(o.created_at) as last_purchase_date
FROM users u
LEFT JOIN orders o ON u.id = o.user_id
LEFT JOIN carts c ON u.id = c.user_id
WHERE u.role = 'customer'
GROUP BY u.id, u.username;

-- Vendor Sales Analysis View
CREATE OR REPLACE VIEW vw_vendor_sales_analysis AS
SELECT 
    p.vendor_id,
    u.username as vendor_name,
    p.id as product_id,
    p.name as product_name,
    p.category,
    COUNT(DISTINCT oi.order_id) as total_orders,
    SUM(oi.quantity) as total_quantity,
    SUM(oi.quantity * oi.price) as total_revenue,
    p.quantity as current_stock
FROM products p
JOIN users u ON p.vendor_id = u.id
LEFT JOIN order_items oi ON p.id = oi.product_id
GROUP BY p.vendor_id, u.username, p.id, p.name, p.category, p.quantity;

-- Product Inventory Status View
CREATE OR REPLACE VIEW vw_product_inventory_status AS
SELECT 
    p.id,
    p.name as product_name,
    p.category,
    p.quantity as current_stock,
    u.username as vendor_name,
    CASE 
        WHEN p.quantity <= 10 THEN 'low'
        WHEN p.quantity <= 20 THEN 'medium'
        ELSE 'high'
    END as stock_status
FROM products p
JOIN users u ON p.vendor_id = u.id;

-- Category Sales Report View
CREATE OR REPLACE VIEW vw_category_sales_report AS
SELECT 
    p.category,
    COUNT(DISTINCT oi.order_id) as total_orders,
    SUM(oi.quantity) as total_quantity,
    SUM(oi.quantity * oi.price) as total_revenue,
    AVG(oi.price) as average_price
FROM products p
JOIN order_items oi ON p.id = oi.product_id
GROUP BY p.category;

-- Customer Order Summary View
CREATE OR REPLACE VIEW vw_customer_order_summary AS
SELECT 
    u.id as customer_id,
    u.username as customer_name,
    COUNT(DISTINCT o.id) as total_orders,
    COALESCE(SUM(o.total_amount), 0) as total_spent,
    MAX(o.created_at) as last_order_date
FROM users u
LEFT JOIN orders o ON u.id = o.user_id
WHERE u.role = 'customer'
GROUP BY u.id, u.username; 