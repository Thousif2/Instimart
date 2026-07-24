from datetime import datetime, timedelta
import psycopg2
from psycopg2.extras import DictCursor

def get_predictive_stock_alerts(conn, vendor_id, forecast_days=5, lookback_days=30):
    """
    Calculates sales velocity over `lookback_days` and predicts stockouts 
    occurring within `forecast_days`.
    """
    cur = conn.cursor(cursor_factory=DictCursor)
    
    # Fetch daily sales history per product for this vendor
    query = '''
        SELECT 
            p.id AS product_id,
            p.name AS product_name,
            p.quantity AS current_stock,
            p.category,
            COALESCE(SUM(oi.quantity), 0) AS total_units_sold,
            MAX(o.created_at) AS last_sold_date
        FROM products p
        LEFT JOIN order_items oi ON p.id = oi.product_id
        LEFT JOIN orders o ON oi.order_id = o.id AND o.created_at >= NOW() - INTERVAL '%s days'
        WHERE p.vendor_id = %s
        GROUP BY p.id, p.name, p.quantity, p.category;
    '''
    cur.execute(query, (lookback_days, vendor_id))
    rows = cur.fetchall()
    cur.close()

    alerts = []
    
    for row in rows:
        current_stock = row['current_stock']
        total_sold = float(row['total_units_sold'])

        # --- ADD THESE DEBUG PRINTS ---
        print(f"DEBUG PRODUCT: {row['product_name']} | Stock: {current_stock} | Sold: {total_sold}")
        
        # Calculate daily sales velocity (average units sold per day)
        daily_velocity = total_sold / lookback_days if lookback_days > 0 else 0.0
        
        # Calculate projected days remaining
        if daily_velocity > 0:
            days_remaining = current_stock / daily_velocity
        else:
            days_remaining = 999.0  # Infinite if no recent sales
            
        print(f"DEBUG MATH: velocity={daily_velocity}, days_remaining={days_remaining}")
        # Flag if stock will deplete within forecast window or if stock is already 0
        if days_remaining <= forecast_days or current_stock == 0 or current_stock <= (total_sold * 0.2):
            alerts.append({
                'product_id': row['product_id'],
                'name': row['product_name'],
                'current_stock': current_stock,
                'category': row['category'],
                'daily_velocity': round(daily_velocity, 2),
                'days_remaining': round(days_remaining, 1) if days_remaining != 999.0 else 'N/A',
                'status': 'OUT_OF_STOCK' if current_stock == 0 else 'CRITICAL_REORDER'
            })
            
    # Sort by urgency (fewest days remaining first)
    alerts.sort(key=lambda x: (x['current_stock'] > 0, x['days_remaining'] if isinstance(x['days_remaining'], float) else 0))
    return alerts


def get_frequently_bought_together(conn, product_ids, limit=4):
    """
    Given a list of product IDs (e.g. items in cart), returns recommended products 
    frequently co-purchased in the same orders.
    """
    if not product_ids:
        return []

    cur = conn.cursor(cursor_factory=DictCursor)
    
    # Query order_items to find products that share order_ids with input products
    query = '''
        SELECT 
            p.id,
            p.name,
            p.price,
            p.category,
            COUNT(oi_recommend.product_id) AS co_occurrence_count
        FROM order_items oi_base
        JOIN order_items oi_recommend ON oi_base.order_id = oi_recommend.order_id
        JOIN products p ON oi_recommend.product_id = p.id
        WHERE oi_base.product_id = ANY(%s)
          AND oi_recommend.product_id != ALL(%s)
          AND p.quantity > 0
        GROUP BY p.id, p.name, p.price, p.category
        ORDER BY co_occurrence_count DESC, p.id DESC
        LIMIT %s;
    '''
    
    cur.execute(query, (product_ids, product_ids, limit))
    recommendations = cur.fetchall()
    cur.close()
    
    return [dict(rec) for rec in recommendations]