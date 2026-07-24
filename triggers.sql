-- =============================================
-- Database Triggers for Inventory Management
-- =============================================

-- Trigger to update product quantity after order
CREATE OR REPLACE FUNCTION update_product_quantity()
RETURNS TRIGGER AS $$
BEGIN
    -- Update product quantity when order is placed
    UPDATE products
    SET quantity = quantity - NEW.quantity
    WHERE id = NEW.product_id;
    
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_update_product_quantity
AFTER INSERT ON order_items
FOR EACH ROW
EXECUTE FUNCTION update_product_quantity();

-- Trigger to prevent negative quantity
CREATE OR REPLACE FUNCTION prevent_negative_quantity()
RETURNS TRIGGER AS $$
BEGIN
    IF NEW.quantity < 0 THEN
        RAISE EXCEPTION 'Product quantity cannot be negative';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_prevent_negative_quantity
BEFORE UPDATE ON products
FOR EACH ROW
EXECUTE FUNCTION prevent_negative_quantity();

-- Trigger to update order total amount
CREATE OR REPLACE FUNCTION update_order_total()
RETURNS TRIGGER AS $$
DECLARE
    total_amount NUMERIC;
    target_order_id INTEGER;
BEGIN
    -- Determine which order ID to use based on the operation
    IF TG_OP = 'DELETE' THEN
        target_order_id := OLD.order_id;
    ELSE
        target_order_id := NEW.order_id;
    END IF;

    -- Directly update the order total using an inline subquery (no variables needed!)
    UPDATE orders
    SET total_amount = (
        SELECT COALESCE(SUM(quantity * price), 0)
        FROM order_items
        WHERE order_id = target_order_id
    )
    WHERE id = target_order_id;
    
    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    ELSE
        RETURN NEW;
    END IF;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_update_order_total
AFTER INSERT OR UPDATE OR DELETE ON order_items
FOR EACH ROW
EXECUTE FUNCTION update_order_total();

-- Trigger to log order status changes
CREATE OR REPLACE FUNCTION log_order_status_change()
RETURNS TRIGGER AS $$
BEGIN
    IF OLD.status != NEW.status THEN
        INSERT INTO order_status_log (order_id, old_status, new_status, changed_at)
        VALUES (NEW.id, OLD.status, NEW.status, CURRENT_TIMESTAMP);
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_log_order_status_change
AFTER UPDATE ON orders
FOR EACH ROW
EXECUTE FUNCTION log_order_status_change();

-- Trigger to maintain product price history
CREATE OR REPLACE FUNCTION maintain_price_history()
RETURNS TRIGGER AS $$
BEGIN
    IF OLD.price != NEW.price THEN
        INSERT INTO product_price_history (product_id, old_price, new_price, changed_at)
        VALUES (NEW.id, OLD.price, NEW.price, CURRENT_TIMESTAMP);
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_maintain_price_history
AFTER UPDATE ON products
FOR EACH ROW
EXECUTE FUNCTION maintain_price_history();

-- Trigger to check low stock and notify
CREATE OR REPLACE FUNCTION check_low_stock()
RETURNS TRIGGER AS $$
BEGIN
    -- Only trigger if it was previously healthy (> 10) AND is now low (<= 10)
    IF OLD.quantity > 10 AND NEW.quantity <= 10 THEN
        INSERT INTO low_stock_notifications (product_id, current_quantity, notified_at)
        VALUES (NEW.id, NEW.quantity, CURRENT_TIMESTAMP);
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_check_low_stock
AFTER UPDATE ON products
FOR EACH ROW
EXECUTE FUNCTION check_low_stock();

-- Trigger to maintain user activity log
CREATE OR REPLACE FUNCTION log_user_activity()
RETURNS TRIGGER AS $$
BEGIN
    INSERT INTO user_activity_log (user_id, activity_type, activity_details, activity_time)
    VALUES (
        NEW.id,
        CASE 
            WHEN TG_OP = 'INSERT' THEN 'REGISTER'
            WHEN TG_OP = 'UPDATE' THEN 'UPDATE_PROFILE'
            WHEN TG_OP = 'DELETE' THEN 'DELETE_ACCOUNT'
        END,
        json_build_object(
            'username', NEW.username,
            'email', NEW.email,
            'role', NEW.role
        ),
        CURRENT_TIMESTAMP
    );
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_log_user_activity
AFTER INSERT OR UPDATE OR DELETE ON users
FOR EACH ROW
EXECUTE FUNCTION log_user_activity();

-- Trigger to validate cart quantity
CREATE OR REPLACE FUNCTION validate_cart_quantity()
RETURNS TRIGGER AS $$
DECLARE
    available_quantity INTEGER;
BEGIN
    -- Get available product quantity
    SELECT quantity INTO available_quantity
    FROM products
    WHERE id = NEW.product_id;
    
    -- Check if requested quantity is available
    IF NEW.quantity > available_quantity THEN
        RAISE EXCEPTION 'Requested quantity exceeds available stock';
    END IF;
    
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_validate_cart_quantity
BEFORE INSERT OR UPDATE ON cart_items
FOR EACH ROW
EXECUTE FUNCTION validate_cart_quantity();

-- First, ensure your products table has an updated_at column
ALTER TABLE products ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP;

-- Create the trigger function
CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Attach it to the products table
CREATE TRIGGER trg_set_updated_at
BEFORE UPDATE ON products
FOR EACH ROW
EXECUTE FUNCTION set_updated_at();

-- =============================================
-- Required Tables for Triggers
-- =============================================

-- Create order status log table
CREATE TABLE IF NOT EXISTS order_status_log (
    id SERIAL PRIMARY KEY,
    order_id INTEGER REFERENCES orders(id),
    old_status VARCHAR(20),
    new_status VARCHAR(20),
    changed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create product price history table
CREATE TABLE IF NOT EXISTS product_price_history (
    id SERIAL PRIMARY KEY,
    product_id INTEGER REFERENCES products(id),
    old_price NUMERIC(10,2),
    new_price NUMERIC(10,2),
    changed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create low stock notifications table
CREATE TABLE IF NOT EXISTS low_stock_notifications (
    id SERIAL PRIMARY KEY,
    product_id INTEGER REFERENCES products(id),
    current_quantity INTEGER,
    notified_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    is_handled BOOLEAN DEFAULT FALSE
);

-- Create user activity log table
CREATE TABLE IF NOT EXISTS user_activity_log (
    id SERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES users(id),
    activity_type VARCHAR(50),
    activity_details JSONB,
    activity_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP
); 

