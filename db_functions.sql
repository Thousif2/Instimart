-- Function to get pending orders for a vendor
CREATE OR REPLACE FUNCTION get_pending_orders_for_vendor(vendor_id_param INTEGER)
RETURNS TABLE (
    id INTEGER,
    user_id INTEGER,
    total_amount NUMERIC,
    status VARCHAR,
    created_at TIMESTAMP,
    shipping_address TEXT,
    payment_method VARCHAR,
    customer_username VARCHAR
) AS $$
BEGIN
    RETURN QUERY
    SELECT DISTINCT o.id, o.user_id, o.total_amount, o.status, o.created_at, 
           o.shipping_address, o.payment_method, u.username as customer_username
    FROM orders o
    JOIN order_items oi ON o.id = oi.order_id
    JOIN products p ON oi.product_id = p.id
    JOIN users u ON o.user_id = u.id
    WHERE p.vendor_id = vendor_id_param AND o.status = 'pending'
    GROUP BY o.id, u.username;
END;
$$ LANGUAGE plpgsql;

-- Function to get recent orders for a vendor
CREATE OR REPLACE FUNCTION get_recent_orders_for_vendor(vendor_id_param INTEGER)
RETURNS TABLE (
    id INTEGER,
    user_id INTEGER,
    total_amount NUMERIC,
    status VARCHAR,
    created_at TIMESTAMP,
    shipping_address TEXT,
    payment_method VARCHAR,
    customer_username VARCHAR
) AS $$
BEGIN
    RETURN QUERY
    SELECT DISTINCT o.id, o.user_id, o.total_amount, o.status, o.created_at, 
           o.shipping_address, o.payment_method, u.username as customer_username
    FROM orders o
    JOIN order_items oi ON o.id = oi.order_id
    JOIN products p ON oi.product_id = p.id
    JOIN users u ON o.user_id = u.id
    WHERE p.vendor_id = vendor_id_param
    GROUP BY o.id, u.username
    ORDER BY o.created_at DESC
    LIMIT 5;
END;
$$ LANGUAGE plpgsql;

-- Function to get total sales for a vendor
CREATE OR REPLACE FUNCTION get_total_sales_for_vendor(vendor_id_param INTEGER)
RETURNS NUMERIC AS $$
DECLARE
    total NUMERIC;
BEGIN
    SELECT COALESCE(SUM(oi.quantity * oi.price), 0)
    INTO total
    FROM order_items oi
    JOIN products p ON oi.product_id = p.id
    WHERE p.vendor_id = vendor_id_param;
    
    RETURN total;
END;
$$ LANGUAGE plpgsql;

-- Function to get low stock products
CREATE OR REPLACE FUNCTION get_low_stock_products(threshold INTEGER DEFAULT 10)
RETURNS TABLE (
    id INTEGER,
    name VARCHAR(100),
    description TEXT,
    price DECIMAL(10, 2),
    quantity INTEGER,
    category VARCHAR(50),
    subcategory VARCHAR(50),
    vendor_id INTEGER,
    is_featured BOOLEAN,
    vendor_username VARCHAR(80)
) AS $$
BEGIN
    RETURN QUERY
    SELECT p.id, p.name, p.description, p.price, p.quantity, 
           p.category, p.subcategory, p.vendor_id, p.is_featured,
           u.username as vendor_username
    FROM products p
    JOIN users u ON p.vendor_id = u.id
    WHERE p.quantity <= threshold;
END;
$$ LANGUAGE plpgsql;

-- Function to get cart contents
CREATE OR REPLACE FUNCTION get_cart_contents(user_id_param INTEGER)
RETURNS TABLE (
    id INTEGER,
    cart_id INTEGER,
    product_id INTEGER,
    quantity INTEGER,
    price DECIMAL(10, 2),
    product_name VARCHAR(100)
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        ci.id,
        ci.cart_id,
        ci.product_id,
        ci.quantity,
        p.price,
        p.name as product_name
    FROM carts c
    JOIN cart_items ci ON c.id = ci.cart_id
    JOIN products p ON ci.product_id = p.id
    WHERE c.user_id = user_id_param;
END;
$$ LANGUAGE plpgsql;

-- Function to get user order history
CREATE OR REPLACE FUNCTION get_user_order_history(user_id_param INTEGER)
RETURNS TABLE (
    id INTEGER,
    created_at TIMESTAMP,
    status VARCHAR,
    total_amount NUMERIC,
    shipping_address TEXT,
    payment_method VARCHAR,
    quantity INTEGER,
    price NUMERIC,
    product_name VARCHAR,
    product_description TEXT
) AS $$
BEGIN
    RETURN QUERY
    SELECT o.id, o.created_at, o.status, o.total_amount, o.shipping_address, o.payment_method,
           oi.quantity, oi.price,
           p.name as product_name, p.description as product_description
    FROM orders o
    LEFT JOIN order_items oi ON o.id = oi.order_id
    LEFT JOIN products p ON oi.product_id = p.id
    WHERE o.user_id = user_id_param
    ORDER BY o.created_at DESC;
END;
$$ LANGUAGE plpgsql; 