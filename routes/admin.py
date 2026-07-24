from flask import Blueprint, render_template, request, jsonify
from datetime import datetime, timedelta
from sqlalchemy import func, extract
from VV.models import Order, OrderItem, Product, User, Category
from VV import db
from flask import flash, redirect, url_for
from flask_login import login_required, current_user

# ... existing code ...

# ... rest of the existing code ...

@admin_bp.route('/dashboard')
@login_required
def admin_dashboard():
    if not current_user.is_admin:
        flash('Access denied. Admin privileges required.', 'danger')
        return redirect(url_for('main.index'))

    # Get dashboard data
    total_products = Product.query.count()
    total_orders = Order.query.count()
    low_stock_items = Product.query.filter(Product.quantity <= 10).all()
    total_revenue = db.session.query(func.sum(Order.total_amount)).scalar() or 0
    recent_orders = Order.query.order_by(Order.created_at.desc()).limit(5).all()
    
    # Get sales data for chart - last 24 hours in hourly intervals
    yesterday = datetime.now() - timedelta(days=1)
    sales_data = db.session.query(
        func.date_trunc('hour', Order.created_at).label('date'),
        func.sum(Order.total_amount).label('total_sales')
    ).filter(Order.created_at >= yesterday)\
     .group_by('date')\
     .order_by('date')\
     .all()
    
    # Convert to hours since yesterday
    sales_labels = [f"Hour {i+1}" for i in range(len(sales_data))]
    sales_values = [float(row.total_sales or 0) for row in sales_data]
    
    # Get category data for inventory chart
    category_data = db.session.query(
        Category.name,
        func.count(Product.id)
    ).join(Product).group_by(Category.name).all()
    
    category_labels = [row[0] for row in category_data]
    category_values = [row[1] for row in category_data]

    return render_template('admin/dashboard.html',
                         total_products=total_products,
                         total_orders=total_orders,
                         low_stock_items=low_stock_items,
                         total_revenue=total_revenue,
                         recent_orders=recent_orders,
                         sales_labels=sales_labels,
                         sales_data=sales_values,
                         category_labels=category_labels,
                         category_data=category_values)

# ... rest of the existing code ... 