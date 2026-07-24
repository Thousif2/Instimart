-- =============================================
-- Database Indexes for Performance Optimization
-- =============================================

-- =============================================
-- Core Performance Indexes
-- =============================================

-- Drop existing indexes if they exist
DROP INDEX IF EXISTS idx_products_vendor_id;
DROP INDEX IF EXISTS idx_orders_status;
DROP INDEX IF EXISTS idx_order_items_order_id;
DROP INDEX IF EXISTS idx_order_items_product_id;
DROP INDEX IF EXISTS idx_orders_created_at;
DROP INDEX IF EXISTS idx_products_quantity;
DROP INDEX IF EXISTS idx_products_vendor_id_quantity;
DROP INDEX IF EXISTS idx_carts_user_id;
DROP INDEX IF EXISTS idx_cart_items_cart_id;
DROP INDEX IF EXISTS idx_cart_items_product_id;
DROP INDEX IF EXISTS idx_orders_user_id;
DROP INDEX IF EXISTS idx_orders_created_at_user_id;
DROP INDEX IF EXISTS idx_products_category;
DROP INDEX IF EXISTS idx_products_subcategory;
DROP INDEX IF EXISTS idx_products_is_featured;
DROP INDEX IF EXISTS idx_products_price;
DROP INDEX IF EXISTS idx_products_name;
DROP INDEX IF EXISTS idx_users_username;
DROP INDEX IF EXISTS idx_order_items_price;
DROP INDEX IF EXISTS idx_orders_payment_method;
DROP INDEX IF EXISTS idx_orders_total_amount;
DROP INDEX IF EXISTS idx_products_vendor_id_category;
DROP INDEX IF EXISTS idx_products_vendor_id_price;

-- Index for vendor-specific product queries
-- Used in: get_pending_orders_for_vendor, get_recent_orders_for_vendor, get_total_sales_for_vendor
-- Improves JOIN performance between products and orders
CREATE INDEX idx_products_vendor_id ON products(vendor_id);

-- Index for order status filtering
-- Used in: get_pending_orders_for_vendor
-- Speeds up filtering of pending orders
CREATE INDEX idx_orders_status ON orders(status);

-- Indexes for order items relationships
-- Used in: Multiple order-related functions
-- Improves JOIN performance between orders and products
CREATE INDEX idx_order_items_order_id ON order_items(order_id);
CREATE INDEX idx_order_items_product_id ON order_items(product_id);

-- Index for chronological order queries
-- Used in: get_recent_orders_for_vendor, get_user_order_history
-- Optimizes ORDER BY created_at DESC operations
CREATE INDEX idx_orders_created_at ON orders(created_at DESC);

-- Index for inventory management
-- Used in: get_low_stock_products
-- Speeds up quantity-based product filtering
CREATE INDEX idx_products_quantity ON products(quantity);

-- Composite index for vendor inventory management
-- Used in: get_low_stock_products
-- Optimizes vendor-specific low stock queries
CREATE INDEX idx_products_vendor_id_quantity ON products(vendor_id, quantity);

-- Indexes for cart operations
-- Used in: get_cart_contents
-- Improves cart-related JOIN operations
CREATE INDEX idx_carts_user_id ON carts(user_id);
CREATE INDEX idx_cart_items_cart_id ON cart_items(cart_id);
CREATE INDEX idx_cart_items_product_id ON cart_items(product_id);

-- Indexes for user order history
-- Used in: get_user_order_history
-- Optimizes user-specific order queries
CREATE INDEX idx_orders_user_id ON orders(user_id);
CREATE INDEX idx_orders_created_at_user_id ON orders(created_at DESC, user_id);

-- =============================================
-- Enhanced Performance Indexes
-- =============================================

-- Indexes for product categorization
-- Used in: Product filtering and category browsing
-- Improves category-based product queries
CREATE INDEX idx_products_category ON products(category);
CREATE INDEX idx_products_subcategory ON products(subcategory);

-- Index for featured products
-- Used in: Homepage and product highlights
-- Optimizes featured product queries
CREATE INDEX idx_products_is_featured ON products(is_featured);

-- Index for price-based operations
-- Used in: Price filtering, sorting, and range queries
-- Improves price-related product searches
CREATE INDEX idx_products_price ON products(price);

-- Index for product search
-- Used in: Product name searches
-- Optimizes LIKE queries on product names
CREATE INDEX idx_products_name ON products(name);

-- Index for user authentication
-- Used in: User lookups and profile queries
-- Improves username-based searches
CREATE INDEX idx_users_username ON users(username);

-- Index for order item pricing
-- Used in: Order total calculations
-- Optimizes price calculations in order items
CREATE INDEX idx_order_items_price ON order_items(price);

-- Index for payment analytics
-- Used in: Payment method filtering
-- Improves payment-specific order queries
CREATE INDEX idx_orders_payment_method ON orders(payment_method);

-- Index for order value analysis
-- Used in: High-value order filtering
-- Optimizes total amount-based queries
CREATE INDEX idx_orders_total_amount ON orders(total_amount);

-- Composite index for vendor category management
-- Used in: Vendor-specific category filtering
-- Improves vendor category queries
CREATE INDEX idx_products_vendor_id_category ON products(vendor_id, category);

-- Composite index for vendor price management
-- Used in: Vendor-specific price queries
-- Optimizes vendor price range queries
CREATE INDEX idx_products_vendor_id_price ON products(vendor_id, price);

-- =============================================
-- Index Usage Notes
-- =============================================
/*
1. These indexes are designed to optimize the most common query patterns
2. While indexes improve read performance, they slightly impact write operations
3. Monitor index usage and remove unused indexes if necessary
4. Consider the trade-off between query performance and storage space
5. Regular maintenance (VACUUM ANALYZE) is recommended to keep indexes efficient
*/ 