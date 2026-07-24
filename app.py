from flask import Flask, render_template, request, redirect, url_for, flash, session, send_file
from datetime import datetime, timezone
import os
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv
import logging
import psycopg2
from psycopg2.extras import DictCursor
import io
import csv
import xlsxwriter
from fpdf import FPDF
from ml_services import get_predictive_stock_alerts
from ml_services import get_frequently_bought_together

# Configure logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

# Load environment variables
load_dotenv()

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'your-secret-key')

def get_db_connection():
    # If we are in the cloud, use the cloud URL
    database_url = os.getenv('DATABASE_URL')
    if database_url:
        return psycopg2.connect(database_url)
    
    # If we are on your local computer, use your local credentials
    return psycopg2.connect(
        host="localhost",
        database="inventory_db",
        user="postgres",
        password="thousif26"
    )

# Login required decorator
def login_required(f):
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in to access this page.')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    decorated_function.__name__ = f.__name__
    return decorated_function

# Role required decorator
def role_required(roles):
    def decorator(f):
        def decorated_function(*args, **kwargs):
            if 'user_id' not in session:
                flash('Please log in to access this page.')
                return redirect(url_for('login'))
            
            conn = get_db_connection()
            cur = conn.cursor(cursor_factory=DictCursor)
            cur.execute('SELECT role FROM users WHERE id = %s', (session['user_id'],))
            user = cur.fetchone()
            cur.close()
            conn.close()
            
            if not user:
                session.pop('user_id', None)
                flash('Your session has expired. Please log in again.')
                return redirect(url_for('login'))
            if user['role'] not in roles:
                flash('You do not have permission to access this page.')
                return redirect(url_for('index'))
            return f(*args, **kwargs)
        decorated_function.__name__ = f.__name__
        return decorated_function
    return decorator

@app.route('/')
def index():
    # Always redirect to login - remove landing page
    return redirect(url_for('login'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        role = request.form.get('role', 'customer')

        logger.debug(f"Attempting to register user: {username}")

        conn = get_db_connection()
        cur = conn.cursor(cursor_factory=DictCursor)
        
        # Check if username or email already exists
        cur.execute('SELECT * FROM users WHERE username = %s', (username,))
        if cur.fetchone():
            logger.debug(f"Username {username} already exists")
            flash('Username already exists. Please choose another.')
            cur.close()
            conn.close()
            return redirect(url_for('register'))
            
        cur.execute('SELECT * FROM users WHERE email = %s', (email,))
        if cur.fetchone():
            logger.debug(f"Email {email} already exists")
            flash('Email already exists. Please use another email.')
            cur.close()
            conn.close()
            return redirect(url_for('register'))

        try:
            # Create new user
            cur.execute('''
                INSERT INTO users (username, email, password_hash, role)
                VALUES (%s, %s, %s, %s)
                RETURNING id
            ''', (username, email, generate_password_hash(password), role))
            user_id = cur.fetchone()['id']
            conn.commit()
            logger.debug(f"Successfully registered user: {username}")

            flash('Registration successful! Please log in.')
            cur.close()
            conn.close()
            return redirect(url_for('login'))
        except Exception as e:
            conn.rollback()
            logger.error(f"Error during registration: {str(e)}")
            flash(f'Error during registration: {str(e)}')
            cur.close()
            conn.close()
            return redirect(url_for('register'))

    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        
        # Special admin login check
        if email == 'admin1@gmail.com' and password == '1234':
            print(f"Admin login attempt with email: {email}")  # Debug log
            conn = get_db_connection()
            cur = conn.cursor(cursor_factory=DictCursor)
            try:
                cur.execute('SELECT * FROM users WHERE email = %s OR username = %s', (email, 'admin1'))
                admin_user = cur.fetchone()
                print(f"Found admin user: {admin_user}")  # Debug log
                
                if not admin_user:
                    print("No admin user found, attempting to create one")  # Debug log
                    try:
                        # Create admin user if not exists
                        cur.execute('''
                            INSERT INTO users (username, email, password_hash, role)
                            VALUES (%s, %s, %s, %s)
                            RETURNING *
                        ''', ('admin1', email, generate_password_hash(password), 'admin'))
                        admin_user = cur.fetchone()
                        conn.commit()
                        print(f"Created new admin user: {admin_user}")  # Debug log
                    except Exception as e:
                        conn.rollback()
                        print(f"Error creating admin user: {e}")  # Debug log
                        # If there's an error (like duplicate username), try to fetch the existing admin user
                        cur.execute('SELECT * FROM users WHERE email = %s OR username = %s', (email, 'admin1'))
                        admin_user = cur.fetchone()
                        print(f"Found existing admin user after error: {admin_user}")  # Debug log
                        if not admin_user:
                            flash('Error creating admin user. Please contact support.', 'error')
                            cur.close()
                            conn.close()
                            return redirect(url_for('login'))
                
                if admin_user:
                    session['user_id'] = admin_user['id']
                    print(f"Setting session user_id to: {admin_user['id']}")  # Debug log
                    cur.close()
                    conn.close()
                    return redirect(url_for('admin_dashboard'))
                else:
                    flash('Admin user not found or could not be created.', 'error')
                    cur.close()
                    conn.close()
                    return redirect(url_for('login'))
            except Exception as e:
                conn.rollback()
                print(f"Error during admin login: {e}")  # Debug log
                flash('An error occurred during login. Please try again.', 'error')
                cur.close()
                conn.close()
                return redirect(url_for('login'))
        
        # Regular user login
        conn = get_db_connection()
        cur = conn.cursor(cursor_factory=DictCursor)
        try:
            cur.execute('SELECT * FROM users WHERE email = %s', (email,))
            user = cur.fetchone()
            
            if user and check_password_hash(user['password_hash'], password):
                session['user_id'] = user['id']
                
                # Update last login time
                try:
                    cur.execute('''
                        UPDATE users 
                        SET last_login = %s 
                        WHERE id = %s
                    ''', (datetime.now(timezone.utc), user['id']))
                    conn.commit()
                except Exception as e:
                    conn.rollback()
                    print(f"Error updating last login time: {e}")  # Log the error but continue
                
                cur.close()
                conn.close()
                
                if user['role'] == 'admin':
                    return redirect(url_for('admin_dashboard'))
                elif user['role'] == 'vendor':
                    return redirect(url_for('vendor_dashboard'))
                elif user['role'] == 'customer':
                    return redirect(url_for('customer_dashboard'))
                else:
                    return redirect(url_for('index'))
            else:
                flash('Invalid email or password', 'error')
                cur.close()
                conn.close()
                return redirect(url_for('login'))
                
        except Exception as e:
            conn.rollback()
            print(f"Login error: {e}")  # Log the error
            flash('An error occurred during login. Please try again.', 'error')
            cur.close()
            conn.close()
            return redirect(url_for('login'))
    
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.pop('user_id', None)
    flash('You have been logged out.')
    return redirect(url_for('index'))

@app.route('/my_orders')
@login_required
@role_required(['customer'])
def my_orders():
    try:
        user_id = session.get('user_id')
        print(f"User ID from session: {user_id}")  # Debug log
        
        conn = get_db_connection()
        cur = conn.cursor(cursor_factory=DictCursor)
        
        # Get user info
        cur.execute('''
            SELECT id, username, email, role 
            FROM users 
            WHERE id = %s
        ''', (user_id,))
        user = cur.fetchone()
        
        # Get orders with their items using function
        cur.execute('SELECT * FROM get_user_order_history(%s)', (user_id,))
        order_rows = cur.fetchall()
        
        # Structure the orders data
        orders = {}
        for row in order_rows:
            order_id = row['id']
            if order_id not in orders:
                orders[order_id] = {
                    'id': order_id,
                    'created_at': row['created_at'],
                    'status': row['status'],
                    'total_amount': float(row['total_amount']) if row['total_amount'] else 0.0,
                    'shipping_address': row['shipping_address'],
                    'payment_method': row['payment_method'],
                    'order_items': []
                }
            
            if row['product_name']:  # If there are items in the order
                orders[order_id]['order_items'].append({
                    'product_name': row['product_name'],
                    'product_description': row['product_description'],
                    'quantity': row['quantity'],
                    'price': float(row['price']) if row['price'] else 0.0
                })
        
        # Convert orders dict to list
        orders_list = list(orders.values())
        
        cur.close()
        conn.close()
        
        return render_template('customer/orders.html', orders=orders_list, user=user)
    except Exception as e:
        print(f"Error in my_orders route: {str(e)}")  # Debug log
        import traceback
        traceback.print_exc()  # Print full traceback
        flash('An error occurred while loading your orders.', 'error')
        return redirect(url_for('customer_dashboard'))

@app.route('/account_details')
@login_required
@role_required(['customer'])
def account_details():
    try:
        conn = get_db_connection()
        cur = conn.cursor(cursor_factory=DictCursor)
        
        cur.execute('''
            SELECT id, username, email, role, created_at, last_login
            FROM users 
            WHERE id = %s
        ''', (session['user_id'],))
        user = cur.fetchone()
        
        print(f"User found for account details: {user['username'] if user else None}")  # Debug log
        
        cur.close()
        conn.close()
        
        return render_template('customer/account.html', user=user)
    except Exception as e:
        print(f"Error in account_details route: {str(e)}")  # Debug log
        flash('An error occurred while loading your account details.', 'error')
        return redirect(url_for('customer_dashboard'))

@app.route('/admin/dashboard')
@login_required
@role_required(['admin'])
def admin_dashboard():
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=DictCursor)
    
    try:
        # Get total products count
        cur.execute('SELECT COUNT(*) FROM products')
        total_products = cur.fetchone()['count']
        
        # Get total orders count
        cur.execute('SELECT COUNT(*) FROM orders')
        total_orders = cur.fetchone()['count']
        
        # Get total revenue
        cur.execute('SELECT COALESCE(SUM(total_amount), 0) FROM orders')
        total_revenue = cur.fetchone()['coalesce']
        
        # Get low stock items (quantity <= 10)
        cur.execute('''
            SELECT p.*, u.username as vendor_name
            FROM products p
            JOIN users u ON p.vendor_id = u.id
            WHERE p.quantity <= 10
            ORDER BY p.quantity ASC
            LIMIT 10
        ''')
        low_stock_items = cur.fetchall()
        
        # Get recent orders
        cur.execute('''
            SELECT o.*, u.username as customer_name
            FROM orders o
            JOIN users u ON o.user_id = u.id
            ORDER BY o.created_at DESC
            LIMIT 10
        ''')
        recent_orders = cur.fetchall()
        
        # Get sales data for chart (last 6 months)
        cur.execute('''
            SELECT DATE_TRUNC('month', created_at) as month,
                   COUNT(*) as order_count,
                   SUM(total_amount) as total_sales
            FROM orders
            WHERE created_at >= NOW() - INTERVAL '6 months'
            GROUP BY month
            ORDER BY month
        ''')
        sales_data = cur.fetchall()
        sales_labels = [row['month'].strftime('%b %Y') for row in sales_data]
        sales_values = [float(row['total_sales']) for row in sales_data]
        
        # Get inventory by category
        cur.execute('''
            SELECT category, COUNT(*) as count
            FROM products
            GROUP BY category
        ''')
        category_data = cur.fetchall()
        category_labels = [row['category'] for row in category_data]
        category_values = [row['count'] for row in category_data]
        
        # Get all categories for the add product form
        cur.execute('SELECT DISTINCT category FROM products')
        categories = [row['category'] for row in cur.fetchall()]
        
        return render_template('admin/dashboard.html',
                             total_products=total_products,
                             total_orders=total_orders,
                             total_revenue=total_revenue,
                             low_stock_items=low_stock_items,
                             recent_orders=recent_orders,
                             sales_labels=sales_labels,
                             sales_data=sales_values,
                             category_labels=category_labels,
                             category_data=category_values,
                             categories=categories)
    finally:
        cur.close()
        conn.close()

@app.route('/admin/add_product', methods=['POST'])
@login_required
@role_required(['admin'])
def admin_add_product():
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=DictCursor)
    
    try:
        name = request.form.get('name')
        category = request.form.get('category')
        price = float(request.form.get('price'))
        quantity = int(request.form.get('quantity'))
        description = request.form.get('description')
        
        # Get the default vendor ID (you might want to change this)
        cur.execute('SELECT id FROM users WHERE role = %s LIMIT 1', ('vendor',))
        vendor = cur.fetchone()
        if not vendor:
            flash('No vendor found. Please create a vendor account first.', 'error')
            return redirect(url_for('admin_dashboard'))
        
        cur.execute('''
            INSERT INTO products (name, category, price, quantity, description, vendor_id)
            VALUES (%s, %s, %s, %s, %s, %s)
        ''', (name, category, price, quantity, description, vendor['id']))
        
        conn.commit()
        flash('Product added successfully!', 'success')
        return redirect(url_for('admin_dashboard'))
    except Exception as e:
        conn.rollback()
        error_msg = str(e)
        if 'Product quantity cannot be negative' in error_msg:
            flash('Invalid entry: Stock quantity cannot be less than zero.', 'warning')
        else:
            flash(f'Error adding product: {error_msg}', 'error')
        return redirect(url_for('admin_dashboard'))
    finally:
        cur.close()
        conn.close()

#extra start
@app.route('/admin/users/<int:user_id>', methods=['GET'])
@login_required
@role_required(['admin'])
def get_user_details(user_id):
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=DictCursor)
    try:
        cur.execute('''
            SELECT u.*, 
                   COUNT(DISTINCT o.id) as total_orders,
                   COALESCE(SUM(o.total_amount), 0) as total_spent
            FROM users u
            LEFT JOIN orders o ON u.id = o.user_id
            WHERE u.id = %s
            GROUP BY u.id
        ''', (user_id,))
        user = cur.fetchone()
        if not user:
            return {"error": "User not found"}, 404
        
        return {
            "id": user["id"],
            "username": user["username"],
            "email": user["email"],
            "role": user["role"],
            "created_at": user["created_at"].strftime("%Y-%m-%d"),
            "last_login": user["last_login"].strftime("%Y-%m-%d %H:%M") if user["last_login"] else None,
            "is_active": user["is_active"],
            "total_orders": user["total_orders"],
            "total_spent": float(user["total_spent"])
        }
    finally:
        cur.close()
        conn.close()

@app.route('/admin/users/<int:user_id>/edit', methods=['POST'])
@login_required
@role_required(['admin'])
def edit_user_details(user_id):
    username = request.form.get("name")
    email = request.form.get("email")
    role = request.form.get("role")
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute('''
            UPDATE users
            SET username = %s, email = %s, role = %s
            WHERE id = %s
        ''', (username, email, role, user_id))
        conn.commit()
        flash('User updated successfully!', 'success')
        return redirect(url_for('admin_users'))
    except Exception as e:
        conn.rollback()
        flash(f'Error updating user: {e}', 'danger')
        return redirect(url_for('admin_users'))
    finally:
        cur.close()
        conn.close()

@app.route('/admin/users/<int:user_id>/toggle-status', methods=['POST'])
@login_required
@role_required(['admin'])
def toggle_user_status(user_id):
    import json
    data = request.get_json()
    new_status = data.get('is_active', True)

    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute('UPDATE users SET is_active = %s WHERE id = %s', (new_status, user_id))
        conn.commit()
        return {'success': True}, 200
    except Exception as e:
        conn.rollback()
        return {'error': str(e)}, 500
    finally:
        cur.close()
        conn.close()
# extra over

@app.route('/admin/restock_product', methods=['POST'])
@login_required
@role_required(['admin'])
def admin_restock_product():
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=DictCursor)
    
    try:
        product_id = request.form.get('product_id')
        quantity = int(request.form.get('quantity'))
        
        cur.execute('''
            UPDATE products
            SET quantity = quantity + %s
            WHERE id = %s
        ''', (quantity, product_id))
        
        conn.commit()
        flash('Product restocked successfully!', 'success')
        return redirect(url_for('admin_dashboard'))
    except Exception as e:
        conn.rollback()
        flash(f'Error restocking product: {str(e)}', 'error')
        return redirect(url_for('admin_dashboard'))
    finally:
        cur.close()
        conn.close()

# Report generation endpoint removed and related UI elements deleted.

@app.route('/vendor/dashboard')
@login_required
def vendor_dashboard():
    if 'user_id' not in session:
        flash('Please log in to access this page.', 'danger')
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=DictCursor)
    
    try:
        cur.execute('SELECT * FROM users WHERE id = %s', (session['user_id'],))
        user = cur.fetchone()
        
        if user['role'] != 'vendor':
            flash('Access denied. Vendor access required.', 'danger')
            return redirect(url_for('index'))
        
        # Get vendor's products
        cur.execute('SELECT * FROM products WHERE vendor_id = %s', (user['id'],))
        products = cur.fetchall()
        
        # Get pending orders using function
        cur.execute('SELECT * FROM get_pending_orders_for_vendor(%s)', (user['id'],))
        pending_orders = cur.fetchall()
        
        # Get recent orders using function
        cur.execute('SELECT * FROM get_recent_orders_for_vendor(%s)', (user['id'],))
        recent_orders = cur.fetchall()
        
        # Get total sales using function with NULL coalescing
        cur.execute('SELECT COALESCE(get_total_sales_for_vendor(%s), 0) as total_sales', (user['id'],))
        total_sales_result = cur.fetchone()
        total_sales = total_sales_result['total_sales'] if total_sales_result else 0
        
        # Get low stock items for this vendor using subquery
        cur.execute('''
            SELECT * FROM get_low_stock_products(10) 
            WHERE vendor_id = %s
        ''', (user['id'],))
        low_stock_items = cur.fetchall()

        # Fetch ML Predictive Low Stock Alerts
        predictive_alerts = get_predictive_stock_alerts(conn, session['user_id'], forecast_days=5)
        
        return render_template('vendor/dashboard.html',
                             user=user,
                             products=products,
                             pending_orders=pending_orders,
                             recent_orders=recent_orders,
                             total_sales=total_sales,
                             low_stock_items=low_stock_items,
                             predictive_alerts=predictive_alerts)
    except Exception as e:
        print(f"Error in vendor_dashboard: {str(e)}")
        flash(f'An error occurred: {str(e)}', 'danger')
        return redirect(url_for('index'))
    finally:
        cur.close()
        conn.close()

@app.route('/customer/dashboard')
@login_required
@role_required(['customer'])
def customer_dashboard():
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=DictCursor)
    
    # Get user details
    cur.execute('SELECT * FROM users WHERE id = %s', (session['user_id'],))
    user = cur.fetchone()
    
    # Get customer shopping activity from view
    cur.execute('SELECT * FROM vw_customer_shopping_activity WHERE customer_id = %s', (session['user_id'],))
    shopping_activity = cur.fetchone()
    
    # Get featured products
    cur.execute('SELECT * FROM products WHERE is_featured = TRUE')
    featured_products = cur.fetchall()
    
    # Get categories
    cur.execute('SELECT DISTINCT category FROM products')
    categories = cur.fetchall()
    
    # Get cart items count
    cur.execute('''
        SELECT COUNT(*) as cart_count 
        FROM cart_items ci 
        JOIN carts c ON ci.cart_id = c.id 
        WHERE c.user_id = %s
    ''', (session['user_id'],))
    cart_count = cur.fetchone()['cart_count']
    
    cur.close()
    conn.close()
    
    return render_template('customer/dashboard.html',
                         user=user,
                         shopping_activity=shopping_activity,
                         featured_products=featured_products,
                         categories=categories,
                         cart_count=cart_count)

@app.route('/manager/dashboard')
@login_required
@role_required(['manager'])
def manager_dashboard():
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=DictCursor)
    
    cur.execute('SELECT * FROM users WHERE id = %s', (session['user_id'],))
    user = cur.fetchone()
    
    # Get statistics
    cur.execute('SELECT COUNT(*) FROM users WHERE role = %s', ('customer',))
    total_customers = cur.fetchone()['count']
    
    cur.execute('SELECT COUNT(*) FROM users WHERE role = %s', ('vendor',))
    total_vendors = cur.fetchone()['count']
    
    cur.execute('SELECT COUNT(*) FROM orders')
    total_orders = cur.fetchone()['count']
    
    cur.execute('SELECT COALESCE(SUM(total_amount), 0) FROM orders')
    total_revenue = cur.fetchone()['coalesce']
    
    # Get recent orders
    cur.execute('''
        # SELECT o.*, u.username as customer_username
        # FROM orders o
        # JOIN users u ON o.user_id = u.id
        # ORDER BY o.created_at DESC
        # LIMIT 5
        SELECT * FROM get_recent_orders();

    ''')
    recent_orders = cur.fetchall()
    
    # Get low stock items
    cur.execute('''
        # SELECT p.*, u.username as vendor_username
        # FROM products p
        # JOIN users u ON p.vendor_id = u.id
        # WHERE p.quantity <= 10
        SELECT * FROM get_low_stock_products();

    ''')
    low_stock_items = cur.fetchall()
    
    cur.close()
    conn.close()
    
    return render_template('manager/dashboard.html',
                         user=user,
                         total_customers=total_customers,
                         total_vendors=total_vendors,
                         total_orders=total_orders,
                         total_revenue=total_revenue,
                         recent_orders=recent_orders,
                         low_stock_items=low_stock_items)

@app.route('/staff/dashboard')
@login_required
@role_required(['staff'])
def staff_dashboard():
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=DictCursor)
    
    cur.execute('SELECT * FROM users WHERE id = %s', (session['user_id'],))
    user = cur.fetchone()
    
    # Get pending orders
    cur.execute('''
        # SELECT o.*, u.username as customer_username
        # FROM orders o
        # JOIN users u ON o.user_id = u.id
        # WHERE o.status = 'pending'
        # ORDER BY o.created_at DESC
        SELECT * FROM get_pending_orders();
    ''')
    pending_orders = cur.fetchall()
    
    # Get recent orders
    cur.execute('''
        # SELECT o.*, u.username as customer_username
        # FROM orders o
        # JOIN users u ON o.user_id = u.id
        # ORDER BY o.created_at DESC
        # LIMIT 5
        SELECT * FROM get_latest_orders();
    ''')
    recent_orders = cur.fetchall()
    
    cur.close()
    conn.close()
    
    return render_template('staff/dashboard.html',
                         user=user,
                         pending_orders=pending_orders,
                         recent_orders=recent_orders)

@app.route('/cart')
def view_cart():
    if 'user_id' not in session:
        flash('Please log in to view your cart.', 'danger')
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=DictCursor)
    
    try:
        # Get cart items using function
        cur.execute('SELECT * FROM get_cart_contents(%s)', (session['user_id'],))
        cart_items = [dict(item) for item in cur.fetchall()]
        
        # Calculate total
        total_amount = sum(float(item['price']) * item['quantity'] for item in cart_items)
        
        cart_data = {
            'cart_items': cart_items,
            'total_amount': total_amount
        }
        # Extract product IDs currently in cart
        cart_product_ids = [item['product_id'] for item in cart_items]
        
        # Get AI/Collaborative Filtering recommendations
        recommendations = get_frequently_bought_together(conn, cart_product_ids, limit=3)

        print("Cart items:", cart_items)  # Debug print
        print("Cart data:", cart_data)    # Debug print
        
        return render_template('customer/cart.html', cart=cart_data, recommendations=recommendations)
        
    except Exception as e:
        print("Error in view_cart:", str(e))  # Debug print
        conn.rollback()
        flash('An error occurred while viewing your cart.', 'danger')
        return redirect(url_for('index'))
    
    finally:
        cur.close()
        conn.close()

@app.route('/checkout', methods=['GET', 'POST'])
def checkout():
    if 'user_id' not in session:
        flash('Please log in to checkout.', 'danger')
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=DictCursor)
    
    try:
        # Get user info
        cur.execute('SELECT * FROM users WHERE id = %s', (session['user_id'],))
        user = cur.fetchone()
        
        # Get cart and items using function
        cur.execute('SELECT * FROM get_cart_contents(%s)', (session['user_id'],))
        cart_items = cur.fetchall()
        
        if not cart_items:
            flash('Your cart is empty!', 'warning')
            return redirect(url_for('view_cart'))
        
        # Calculate total
        total_amount = sum(float(item['price']) * item['quantity'] for item in cart_items)
        
        if request.method == 'POST':
            shipping_address = request.form.get('shipping_address')
            payment_method = request.form.get('payment_method')
            
            if not shipping_address or not payment_method:
                flash('Please provide shipping address and payment method.', 'warning')
                return render_template('customer/checkout.html',
                                    cart_items=cart_items,
                                    total_amount=total_amount,
                                    user=user)
            
            # Create order
            cur.execute('''
                INSERT INTO orders (user_id, total_amount, status, shipping_address, payment_method)
                VALUES (%s, %s, 'pending', %s, %s)
                RETURNING id
            ''', (session['user_id'], total_amount, shipping_address, payment_method))
            order_id = cur.fetchone()['id']
            
            # Add order items
            for item in cart_items:
                cur.execute('''
                    INSERT INTO order_items (order_id, product_id, quantity, price)
                    VALUES (%s, %s, %s, %s)
                ''', (order_id, item['product_id'], item['quantity'], item['price']))
                
            
            # Clear cart
            cur.execute('''
                DELETE FROM cart_items
                WHERE cart_id = %s
            ''', (cart_items[0]['cart_id'],))
            
            conn.commit()
            flash('Order placed successfully!', 'success')
            return redirect(url_for('my_orders'))
        
        return render_template('customer/checkout.html',
                            cart_items=cart_items,
                            total_amount=total_amount,
                            user=user)
        
    except Exception as e:
        conn.rollback()
        error_msg = str(e)
        
        # Check if the error came from our Postgres trigger
        if 'Product quantity cannot be negative' in error_msg:
            flash('Sorry! An item in your cart just went out of stock or you requested more than is available.', 'warning')
        else:
            print("Error in checkout:", error_msg) # Debug print for other errors
            flash('An error occurred while processing your order.', 'danger')
    
        return redirect(url_for('view_cart'))
    
    finally:
        cur.close()
        conn.close()

@app.route('/add_to_cart/<int:product_id>', methods=['POST'])
def add_to_cart(product_id):
    if 'user_id' not in session:
        flash('Please log in to add items to cart.', 'danger')
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=DictCursor)
    
    try:
        # Get product details
        cur.execute('SELECT * FROM products WHERE id = %s', (product_id,))
        product = cur.fetchone()
        
        if not product:
            flash('Product not found.', 'danger')
            return redirect(url_for('index'))
        
        # Check if quantity is available
        quantity = int(request.form.get('quantity', 1))
        if quantity > product['quantity']:
            flash('Not enough stock available.', 'warning')
            return redirect(url_for('index'))
        
        # Get or create cart
        cur.execute('''
            SELECT id FROM carts 
            WHERE user_id = %s
        ''', (session['user_id'],))
        cart = cur.fetchone()
        
        if not cart:
            cur.execute('''
                INSERT INTO carts (user_id) 
                VALUES (%s) 
                RETURNING id
            ''', (session['user_id'],))
            cart = cur.fetchone()
            conn.commit()
        
        # Check if item already in cart
        cur.execute('''
            SELECT id, quantity 
            FROM cart_items 
            WHERE cart_id = %s AND product_id = %s
        ''', (cart['id'], product_id))
        cart_item = cur.fetchone()
        
        if cart_item:
            # Update quantity
            new_quantity = cart_item['quantity'] + quantity
            cur.execute('''
                UPDATE cart_items 
                SET quantity = %s 
                WHERE id = %s
            ''', (new_quantity, cart_item['id']))
        else:
            # Add new item
            cur.execute('''
                INSERT INTO cart_items (cart_id, product_id, quantity) 
                VALUES (%s, %s, %s)
            ''', (cart['id'], product_id, quantity))
        
        conn.commit()
        flash('Item added to cart successfully.', 'success')
        return redirect(url_for('view_cart'))
        
    except Exception as e:
        print("Error in add_to_cart:", str(e))  # Debug print
        conn.rollback()
        flash('An error occurred while adding item to cart.', 'danger')
        return redirect(url_for('index'))
    
    finally:
        cur.close()
        conn.close()

@app.route('/update_cart/<int:item_id>', methods=['POST'])
def update_cart(item_id):
    if 'user_id' not in session:
        flash('Please log in to update your cart.', 'danger')
        return redirect(url_for('login'))
    
    quantity = int(request.form.get('quantity', 0))
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=DictCursor)
    
    try:
        if quantity > 0:
            # Update quantity
            cur.execute('''
                UPDATE cart_items 
                SET quantity = %s 
                WHERE id = %s AND cart_id IN (
                    SELECT id FROM carts WHERE user_id = %s
                )
            ''', (quantity, item_id, session['user_id']))
        else:
            # Remove item
            cur.execute('''
                DELETE FROM cart_items 
                WHERE id = %s AND cart_id IN (
                    SELECT id FROM carts WHERE user_id = %s
                )
            ''', (item_id, session['user_id']))
        
        conn.commit()
        flash('Cart updated successfully.', 'success')
        
    except Exception as e:
        print("Error in update_cart:", str(e))  # Debug print
        conn.rollback()
        flash('An error occurred while updating your cart.', 'danger')
    
    finally:
        cur.close()
        conn.close()
    
    return redirect(url_for('view_cart'))

@app.route('/remove_from_cart/<int:item_id>', methods=['POST'])
def remove_from_cart(item_id):
    if 'user_id' not in session:
        flash('Please log in to remove items from cart.', 'danger')
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=DictCursor)
    
    try:
        cur.execute('''
            DELETE FROM cart_items 
            WHERE id = %s AND cart_id IN (
                SELECT id FROM carts WHERE user_id = %s
            )
        ''', (item_id, session['user_id']))
        
        conn.commit()
        flash('Item removed from cart successfully.', 'success')
        
    except Exception as e:
        print("Error in remove_from_cart:", str(e))  # Debug print
        conn.rollback()
        flash('An error occurred while removing item from cart.', 'danger')
    
    finally:
        cur.close()
        conn.close()
    
    return redirect(url_for('view_cart'))

@app.route('/category/<path:category>')
@login_required
@role_required(['customer'])
def category_products(category):
    try:
        conn = get_db_connection()
        cur = conn.cursor(cursor_factory=DictCursor)
        
        cur.execute('SELECT * FROM users WHERE id = %s', (session['user_id'],))
        user = cur.fetchone()
        
        # Clean up the category string and perform case-insensitive search
        clean_category = category.strip("[]'")
        print(f"Searching for category: {clean_category}")  # Debug log
        
        # Get products for the category (case-insensitive search)
        cur.execute('''
            SELECT * FROM products 
            WHERE LOWER(TRIM(category)) = LOWER(TRIM(%s))
        ''', (clean_category,))
        products = cur.fetchall()
        
        print(f"Found {len(products)} products for category: {clean_category}")  # Debug log
        
        # Get all categories for the navigation
        cur.execute('SELECT DISTINCT category FROM products')
        categories_raw = cur.fetchall()
        categories = [cat['category'].strip("[]'") for cat in categories_raw]
        
        cur.close()
        conn.close()
        
        return render_template('customer/category_products.html',
                             user=user,
                             category=clean_category,
                             products=products,
                             categories=categories)
    except Exception as e:
        print(f"Error in category_products route: {str(e)}")  # Debug log
        import traceback
        traceback.print_exc()  # Print full traceback
        flash('An error occurred while loading the category.', 'error')
        return redirect(url_for('customer_dashboard'))

@app.route('/vendor/add_product', methods=['GET', 'POST'])
@login_required
def add_product():
    if 'user_id' not in session:
        flash('Please log in to access this page.', 'danger')
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=DictCursor)
    
    cur.execute('SELECT * FROM users WHERE id = %s', (session['user_id'],))
    user = cur.fetchone()
    
    if user['role'] != 'vendor':
        flash('Access denied. Vendor access required.', 'danger')
        cur.close()
        conn.close()
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        name = request.form.get('name')
        description = request.form.get('description')
        price = float(request.form.get('price'))
        quantity = int(request.form.get('quantity'))
        category = request.form.get('category')
        subcategory = request.form.get('subcategory')
        
        try:
            cur.execute('''
                INSERT INTO products (name, description, price, quantity, category, subcategory, vendor_id)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            ''', (name, description, price, quantity, category, subcategory, user['id']))
            
            conn.commit()
            flash('Product added successfully!', 'success')
            cur.close()
            conn.close()
            return redirect(url_for('vendor_dashboard'))
        except Exception as e:
            conn.rollback()
            flash(f'Error adding product: {str(e)}', 'danger')
            cur.close()
            conn.close()
            return redirect(url_for('add_product'))
    
    cur.close()
    conn.close()
    return render_template('vendor/add_product.html', user=user)

@app.route('/vendor/edit_product/<int:product_id>', methods=['GET', 'POST'])
@login_required
def edit_product(product_id):
    if 'user_id' not in session:
        flash('Please log in to access this page.', 'danger')
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=DictCursor)
    
    cur.execute('SELECT * FROM users WHERE id = %s', (session['user_id'],))
    user = cur.fetchone()
    
    if user['role'] != 'vendor':
        flash('Access denied. Vendor access required.', 'danger')
        cur.close()
        conn.close()
        return redirect(url_for('index'))
    
    cur.execute('SELECT * FROM products WHERE id = %s', (product_id,))
    product = cur.fetchone()
    
    if not product or product['vendor_id'] != user['id']:
        flash('Access denied. You can only edit your own products.', 'danger')
        cur.close()
        conn.close()
        return redirect(url_for('vendor_dashboard'))
    
    if request.method == 'POST':
        name = request.form.get('name')
        description = request.form.get('description')
        price = float(request.form.get('price'))
        quantity = int(request.form.get('quantity'))
        category = request.form.get('category')
        subcategory = request.form.get('subcategory')
        
        try:
            cur.execute('''
                UPDATE products 
                SET name = %s, description = %s, price = %s, quantity = %s, 
                    category = %s, subcategory = %s
                WHERE id = %s
            ''', (name, description, price, quantity, category, subcategory, product_id))
            
            conn.commit()
            flash('Product updated successfully!', 'success')
            cur.close()
            conn.close()
            return redirect(url_for('vendor_dashboard'))
        except Exception as e:
            conn.rollback()
            error_msg = str(e)
            
            if 'Product quantity cannot be negative' in error_msg:
                flash('Invalid entry: Stock quantity cannot be less than zero.', 'warning')
            else:
                flash(f'Error updating product: {error_msg}', 'danger')
                
            cur.close()
            conn.close()
            return redirect(url_for('edit_product', product_id=product_id))
    
    cur.close()
    conn.close()
    return render_template('vendor/edit_product.html', user=user, product=product)

@app.route('/vendor/delete_product/<int:product_id>', methods=['POST'])
@login_required
def delete_product(product_id):
    if 'user_id' not in session:
        flash('Please log in to access this page.', 'danger')
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=DictCursor)
    
    cur.execute('SELECT * FROM users WHERE id = %s', (session['user_id'],))
    user = cur.fetchone()
    
    if user['role'] != 'vendor':
        flash('Access denied. Vendor access required.', 'danger')
        cur.close()
        conn.close()
        return redirect(url_for('index'))
    
    cur.execute('SELECT * FROM products WHERE id = %s', (product_id,))
    product = cur.fetchone()
    
    if not product or product['vendor_id'] != user['id']:
        flash('Access denied. You can only delete your own products.', 'danger')
        cur.close()
        conn.close()
        return redirect(url_for('vendor_dashboard'))
    
    try:
        cur.execute('DELETE FROM products WHERE id = %s', (product_id,))
        conn.commit()
        flash('Product deleted successfully!', 'success')
    except Exception as e:
        conn.rollback()
        flash(f'Error deleting product: {str(e)}', 'danger')
    finally:
        cur.close()
        conn.close()
    
    return redirect(url_for('vendor_dashboard'))

@app.route('/vendor/orders')
@login_required
def vendor_orders():
    if 'user_id' not in session:
        flash('Please log in to access this page.', 'danger')
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=DictCursor)
    
    cur.execute('SELECT * FROM users WHERE id = %s', (session['user_id'],))
    user = cur.fetchone()
    
    if user['role'] != 'vendor':
        flash('Access denied. Vendor access required.', 'danger')
        cur.close()
        conn.close()
        return redirect(url_for('index'))
    
    cur.execute('''
        SELECT DISTINCT o.*, u.username as customer_username
        FROM orders o
        JOIN order_items oi ON o.id = oi.order_id
        JOIN products p ON oi.product_id = p.id
        JOIN users u ON o.user_id = u.id
        WHERE p.vendor_id = %s
        ORDER BY o.created_at DESC
    ''', (user['id'],))
    orders = cur.fetchall()
    
    cur.close()
    conn.close()
    
    return render_template('vendor/orders.html', user=user, orders=orders)

@app.route('/vendor/sales')
@login_required
def vendor_sales():
    if 'user_id' not in session:
        flash('Please log in to access this page.', 'danger')
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=DictCursor)
    
    cur.execute('SELECT * FROM users WHERE id = %s', (session['user_id'],))
    user = cur.fetchone()
    
    if user['role'] != 'vendor':
        flash('Access denied. Vendor access required.', 'danger')
        cur.close()
        conn.close()
        return redirect(url_for('index'))
    
    # Get sales statistics
    cur.execute('''
        SELECT COALESCE(SUM(oi.quantity * oi.price), 0)
        FROM order_items oi
        JOIN products p ON oi.product_id = p.id
        WHERE p.vendor_id = %s
    ''', (user['id'],))
    total_sales = cur.fetchone()['coalesce']
    
    # Get sales by category
    cur.execute('''
        SELECT p.category, COALESCE(SUM(oi.quantity * oi.price), 0) as total
        FROM order_items oi
        JOIN products p ON oi.product_id = p.id
        WHERE p.vendor_id = %s
        GROUP BY p.category
    ''', (user['id'],))
    sales_by_category = cur.fetchall()
    
    cur.close()
    conn.close()
    
    return render_template('vendor/sales.html',
                         user=user,
                         total_sales=total_sales,
                         sales_by_category=sales_by_category)

@app.route('/vendor/products')
@login_required
@role_required(['vendor']) # Added role protection for security
def vendor_products():
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=DictCursor)
    
    try:
        cur.execute('SELECT * FROM users WHERE id = %s', (session['user_id'],))
        user = cur.fetchone()
        
        # Fetch all products belonging to this vendor
        cur.execute('SELECT * FROM products WHERE vendor_id = %s ORDER BY id DESC', (user['id'],))
        products = cur.fetchall()
        
        return render_template('vendor/products.html', user=user, products=products)
        
    except Exception as e:
        print(f"Error in vendor_products: {str(e)}")
        flash('An error occurred while loading products.', 'danger')
        return redirect(url_for('vendor_dashboard'))
        
    finally:
        cur.close()
        conn.close()

        
@app.route('/vendor/inventory')
@login_required
def vendor_inventory():
    if 'user_id' not in session:
        flash('Please log in to access this page.', 'danger')
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=DictCursor)
    
    cur.execute('SELECT * FROM users WHERE id = %s', (session['user_id'],))
    user = cur.fetchone()
    
    if user['role'] != 'vendor':
        flash('Access denied. Vendor access required.', 'danger')
        cur.close()
        conn.close()
        return redirect(url_for('index'))
    
    cur.execute('SELECT * FROM products WHERE vendor_id = %s', (user['id'],))
    products = cur.fetchall()
    
    cur.execute('''
        SELECT * FROM products 
        WHERE vendor_id = %s AND quantity <= 10
    ''', (user['id'],))
    low_stock_items = cur.fetchall()
    
    cur.close()
    conn.close()
    
    return render_template('vendor/inventory.html',
                         user=user,
                         products=products,
                         low_stock_items=low_stock_items)

@app.route('/search')
@login_required
@role_required(['customer'])
def search_products():
    query = request.args.get('q', '')
    if not query:
        return redirect(url_for('customer_dashboard'))
    
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=DictCursor)
    
    cur.execute('SELECT * FROM users WHERE id = %s', (session['user_id'],))
    user = cur.fetchone()
    
    # Search in product name, description, category, and subcategory
    cur.execute('''
        SELECT * FROM products 
        WHERE LOWER(name) LIKE LOWER(%s)
           OR LOWER(description) LIKE LOWER(%s)
           OR LOWER(category) LIKE LOWER(%s)
           OR LOWER(subcategory) LIKE LOWER(%s)
    ''', (f'%{query}%', f'%{query}%', f'%{query}%', f'%{query}%'))
    products = cur.fetchall()
    
    cur.close()
    conn.close()
    
    return render_template('customer/search_results.html',
                         user=user,
                         products=products,
                         query=query)

@app.route('/vendor/order/<int:order_id>')
@login_required
@role_required(['vendor'])
def view_order(order_id):
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=DictCursor)
    
    cur.execute('SELECT * FROM users WHERE id = %s', (session['user_id'],))
    user = cur.fetchone()
    
    cur.execute('SELECT * FROM orders WHERE id = %s', (order_id,))
    order = cur.fetchone()
    
    # Verify that the order contains products from this vendor
    cur.execute('''
        SELECT oi.*, p.name as product_name
        FROM order_items oi
        JOIN products p ON oi.product_id = p.id
        WHERE oi.order_id = %s AND p.vendor_id = %s
    ''', (order_id, user['id']))
    order_items = cur.fetchall()
    
    if not order_items:
        flash('Order not found or you do not have permission to view this order.', 'danger')
        cur.close()
        conn.close()
        return redirect(url_for('vendor_dashboard'))
    
    cur.close()
    conn.close()
    
    return render_template('vendor/order_details.html',
                         user=user,
                         order=order,
                         order_items=order_items)

@app.route('/vendor/order/<int:order_id>/update', methods=['POST'])
@login_required
@role_required(['vendor'])
def update_order_status(order_id):
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=DictCursor)
    
    cur.execute('SELECT * FROM users WHERE id = %s', (session['user_id'],))
    user = cur.fetchone()
    
    cur.execute('SELECT * FROM orders WHERE id = %s', (order_id,))
    order = cur.fetchone()
    
    # Verify that the order contains products from this vendor
    cur.execute('''
        SELECT oi.*
        FROM order_items oi
        JOIN products p ON oi.product_id = p.id
        WHERE oi.order_id = %s AND p.vendor_id = %s
    ''', (order_id, user['id']))
    order_items = cur.fetchall()
    
    if not order_items:
        flash('Order not found or you do not have permission to update this order.', 'danger')
        cur.close()
        conn.close()
        return redirect(url_for('vendor_dashboard'))
    
    try:
        cur.execute('''
            UPDATE orders 
            SET status = 'completed'
            WHERE id = %s
        ''', (order_id,))
        conn.commit()
        flash('Order status updated successfully!', 'success')
    except Exception as e:
        conn.rollback()
        flash('Error updating order status.', 'danger')
    finally:
        cur.close()
        conn.close()
    
    return redirect(url_for('view_order', order_id=order_id))

@app.route('/vendor/order/<int:order_id>/process', methods=['POST'])
@login_required
@role_required(['vendor'])
def process_order(order_id):
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=DictCursor)
    
    cur.execute('SELECT * FROM users WHERE id = %s', (session['user_id'],))
    user = cur.fetchone()
    
    cur.execute('SELECT * FROM orders WHERE id = %s', (order_id,))
    order = cur.fetchone()
    
    # Verify that the order contains products from this vendor
    cur.execute('''
        SELECT oi.*
        FROM order_items oi
        JOIN products p ON oi.product_id = p.id
        WHERE oi.order_id = %s AND p.vendor_id = %s
    ''', (order_id, user['id']))
    order_items = cur.fetchall()
    
    if not order_items:
        flash('Order not found or you do not have permission to process this order.', 'danger')
        cur.close()
        conn.close()
        return redirect(url_for('vendor_orders'))
    
    try:
        cur.execute('''
            UPDATE orders 
            SET status = 'processing'
            WHERE id = %s
        ''', (order_id,))
        conn.commit()
        flash('Order is now being processed!', 'success')
    except Exception as e:
        conn.rollback()
        flash('Error processing order.', 'danger')
    finally:
        cur.close()
        conn.close()
    
    return redirect(url_for('vendor_orders'))

# Admin Product Management
@app.route('/admin/products')
@login_required
@role_required(['admin'])
def admin_products():
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=DictCursor)
    
    try:
        # Get filter parameters
        filter_type = request.args.get('filter')
        search_query = request.args.get('search', '')
        
        # Base query
        query = '''
            SELECT p.*, u.username as vendor_name,
                   COUNT(oi.id) as times_ordered
            FROM products p
            JOIN users u ON p.vendor_id = u.id
            LEFT JOIN order_items oi ON p.id = oi.product_id
        '''
        
        # Add filters
        params = ()
        if filter_type == 'low_stock':
            query += ' WHERE p.quantity <= 10'
        elif search_query:
            query += ' WHERE LOWER(p.name) LIKE LOWER(%s) OR LOWER(p.category) LIKE LOWER(%s)'
            params = (f'%{search_query}%', f'%{search_query}%')
        
        # Complete query
        query += ' GROUP BY p.id, u.username ORDER BY p.id DESC'
        
        cur.execute(query, params if params else None)
        products = cur.fetchall()
        
        # Get categories for filter
        cur.execute('SELECT DISTINCT category FROM products')
        categories = [row['category'] for row in cur.fetchall()]
        
        return render_template('admin/products.html',
                             products=products,
                             categories=categories,
                             filter_type=filter_type,
                             search_query=search_query)
    finally:
        cur.close()
        conn.close()

@app.route('/admin/edit_product/<int:product_id>', methods=['POST'])
def admin_edit_product(product_id):
    try:
        name = request.form['name']
        category = request.form['category']
        price = float(request.form['price'])
        quantity = int(request.form['quantity'])
        vendor = request.form['vendor']
        
        conn = get_db_connection()
        cur = conn.cursor()
        
        cur.execute("""
            UPDATE products 
            SET name = %s, category = %s, price = %s, quantity = %s, vendor = %s
            WHERE id = %s
        """, (name, category, price, quantity, vendor, product_id))
        
        conn.commit()
        cur.close()
        conn.close()
        
        flash('Product updated successfully!', 'success')
    except Exception as e:
        # Adding a rollback here just in case the database transaction hangs
        try:
            conn.rollback() 
        except:
            pass
            
        error_msg = str(e)
        if 'Product quantity cannot be negative' in error_msg:
            flash('Invalid entry: Stock quantity cannot be less than zero.', 'warning')
        else:
            flash(f'Error updating product: {error_msg}', 'error')
    
    return redirect(url_for('admin_products'))

# Admin User Management
@app.route('/admin/users')
@login_required
@role_required(['admin'])
def admin_users():
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=DictCursor)
    
    try:
        page = request.args.get('page', 1, type=int)
        per_page = 10
        # Add filters
        conditions = []
        params = []
        # Get filter parameters
        role = request.args.get('role')
        search_query = request.args.get('search', '')
        
        # 1) Total count for pagination
        count_sql = 'SELECT COUNT(*) FROM users u'
        if conditions:
            count_sql += ' WHERE ' + ' AND '.join(conditions)
        cur.execute(count_sql, params)
        total_users = cur.fetchone()[0]
        total_pages = (total_users // per_page) + (1 if total_users % per_page else 0)
        
        # Base query
        query = '''
            SELECT u.*,
                   COUNT(DISTINCT o.id) as total_orders,
                   COALESCE(SUM(o.total_amount), 0) as total_spent
            FROM users u
            LEFT JOIN orders o ON u.id = o.user_id
        '''
        
        
        
        if role:
            conditions.append('u.role = %s')
            params.append(role)
        
        if search_query:
            conditions.append('(LOWER(u.username) LIKE LOWER(%s) OR LOWER(u.email) LIKE LOWER(%s))')
            params.extend([f'%{search_query}%', f'%{search_query}%'])
        
        if conditions:
            query += ' WHERE ' + ' AND '.join(conditions)
        
        # Calculate total users for pagination
        # cur.execute(query, params if params else None)
        # total_users = cur.rowcount
        # total_pages = (total_users // per_page) + (1 if total_users % per_page > 0 else 0)
        # Complete query
        query += ''' GROUP BY u.id , u.username, u.email, u.role, u.created_at, u.last_login
                     ORDER BY u.created_at DESC
                     '''
        
        cur.execute(query, params if params else None)
        users = cur.fetchall()
        
        return render_template('admin/users.html',
                             users=users,
                             total_pages= total_pages,
                             page = page,
                             role=role,
                             search_query=search_query)
    finally:
        cur.close()
        conn.close()

@app.route('/admin/user/<int:user_id>', methods=['GET', 'POST'])
@login_required
@role_required(['admin'])
def admin_edit_user(user_id):
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=DictCursor)
    
    try:
        if request.method == 'POST':
            username = request.form.get('username')
            email = request.form.get('email')
            role = request.form.get('role')
            is_active = bool(request.form.get('is_active'))
            
            cur.execute('''
                UPDATE users 
                SET username = %s, email = %s, role = %s, is_active = %s
                WHERE id = %s
            ''', (username, email, role, is_active, user_id))
            conn.commit()
            flash('User updated successfully!', 'success')
            return redirect(url_for('admin_users'))
        
        # Get user details
        cur.execute('SELECT * FROM users WHERE id = %s', (user_id,))
        user = cur.fetchone()
        
        if not user:
            flash('User not found.', 'danger')
            return redirect(url_for('admin_users'))
        
        return render_template('admin/edit_user.html', user=user)
    finally:
        cur.close()
        conn.close()

# Admin Order Management
@app.route('/admin/orders')
@login_required
@role_required(['admin'])
def admin_orders():
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=DictCursor)
    
    try:
        # Get filter parameters
        status = request.args.get('status')
        date_from = request.args.get('date_from')
        date_to = request.args.get('date_to')
        
        # Base query
        query = '''
            SELECT o.*, u.username as customer_name,
                   COUNT(oi.id) as item_count,
                   SUM(oi.quantity * oi.price) as total_amount
            FROM orders o
            JOIN users u ON o.user_id = u.id
            JOIN order_items oi ON o.id = oi.order_id
        '''
        
        # Add filters
        conditions = []
        params = []
        
        if status:
            conditions.append('o.status = %s')
            params.append(status)
        
        if date_from:
            conditions.append('o.created_at >= %s')
            params.append(date_from)
        
        if date_to:
            conditions.append('o.created_at <= %s')
            params.append(date_to)
        
        if conditions:
            query += ' WHERE ' + ' AND '.join(conditions)
        
        # Complete query
        query += ' GROUP BY o.id, u.username ORDER BY o.created_at DESC'
        
        cur.execute(query, params if params else None)
        orders = cur.fetchall()
        
        return render_template('admin/orders.html',
                             orders=orders,
                             status=status,
                             date_from=date_from,
                             date_to=date_to)
    finally:
        cur.close()
        conn.close()

@app.route('/admin/order/<int:order_id>')
@login_required
@role_required(['admin'])
def admin_view_order(order_id):
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=DictCursor)
    
    try:
        # Get order details
        cur.execute('''
            SELECT o.*, u.username as customer_name
            FROM orders o
            JOIN users u ON o.user_id = u.id
            WHERE o.id = %s
        ''', (order_id,))
        order = cur.fetchone()
        
        if not order:
            flash('Order not found.', 'danger')
            return redirect(url_for('admin_orders'))
        
        # Get order items
        cur.execute('''
            SELECT oi.*,
                   p.name as product_name,
                   p.description as product_description,
                   u.username as vendor_name
            FROM order_items oi
            JOIN products p ON oi.product_id = p.id
            JOIN users u ON p.vendor_id = u.id
            WHERE oi.order_id = %s
        ''', (order_id,))
        order_items = cur.fetchall()
        
        return render_template('admin/order_details.html',
                             order=order,
                             order_items=order_items)
    finally:
        cur.close()
        conn.close()

@app.route('/admin/order/<int:order_id>/update', methods=['POST'])
@login_required
@role_required(['admin'])
def admin_update_order(order_id):
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=DictCursor)
    
    try:
        # Get form data
        status = request.form.get('status')
        
        if not status:
            flash('Please select a status.', 'danger')
            return redirect(url_for('admin_view_order', order_id=order_id))
        
        # Update order status
        cur.execute('''
            UPDATE orders 
            SET status = %s
            WHERE id = %s
        ''', (status, order_id))
        
        conn.commit()
        flash('Order status updated successfully!', 'success')
        return redirect(url_for('admin_view_order', order_id=order_id))
    except Exception as e:
        conn.rollback()
        print(f"Error updating order status: {str(e)}")
        flash(f'Error updating order status: {str(e)}', 'danger')
        return redirect(url_for('admin_view_order', order_id=order_id))
    finally:
        cur.close()
        conn.close()

# Admin Category Management
@app.route('/admin/categories')
@login_required
@role_required(['admin'])
def admin_categories():
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=DictCursor)
    
    try:
        # Get category statistics
        cur.execute('''
            SELECT p.category as name,
                   COUNT(DISTINCT p.id) as total_products,
                   COUNT(DISTINCT p.vendor_id) as total_vendors,
                   COUNT(DISTINCT oi.order_id) as total_orders,
                   COALESCE(SUM(oi.quantity), 0) as total_units_sold,
                   COALESCE(SUM(oi.quantity * oi.price), 0) as total_revenue
            FROM products p
            LEFT JOIN order_items oi ON p.id = oi.product_id
            GROUP BY p.category
            ORDER BY total_revenue DESC
        ''')
        categories = cur.fetchall()
        
        return render_template('admin/categories.html', categories=categories)
    finally:
        cur.close()
        conn.close()

# Admin Reports
@app.route('/admin/reports')
@login_required
@role_required(['admin'])
def admin_reports():
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=DictCursor)
    
    try:
        # Support both 'type' and 'report_type' params from different forms
        report_type = request.args.get('type') or request.args.get('report_type') or 'sales'
        format_type = request.args.get('format')

        # If a format is provided, treat this as a generation request and return PDF
        if format_type:
            # Only PDF is supported now
            try:
                if report_type == 'sales':
                    date_from = request.args.get('date_from')
                    date_to = request.args.get('date_to')
                    if not date_from or not date_to:
                        # fallback to last 12 months
                        cur.execute("SELECT NOW() - INTERVAL '12 months' as start_date, NOW() as end_date")
                        dr = cur.fetchone()
                        date_from = date_from or dr['start_date']
                        date_to = date_to or dr['end_date']

                    cur.execute('''
                        SELECT o.id,
                               o.created_at,
                               u.username AS customer_name,
                               p.name AS product_name,
                               oi.quantity,
                               oi.price,
                               (oi.quantity * oi.price) AS item_total
                        FROM orders o
                        JOIN users u ON o.user_id = u.id
                        JOIN order_items oi ON oi.order_id = o.id
                        JOIN products p ON p.id = oi.product_id
                        WHERE o.created_at BETWEEN %s AND %s
                        ORDER BY o.created_at DESC
                    ''', (date_from, date_to))
                    rows = cur.fetchall()
                    title = f"Sales Report ({date_from} to {date_to})"

                elif report_type == 'inventory':
                    category = request.args.get('category')
                    if category:
                        cur.execute('''
                            SELECT p.id, p.name, p.category, p.quantity, u.username as vendor_name
                            FROM products p
                            JOIN users u ON p.vendor_id = u.id
                            WHERE p.category = %s
                            ORDER BY p.quantity ASC
                        ''', (category,))
                    else:
                        cur.execute('''
                            SELECT p.id, p.name, p.category, p.quantity, u.username as vendor_name
                            FROM products p
                            JOIN users u ON p.vendor_id = u.id
                            ORDER BY p.quantity ASC
                        ''')
                    rows = cur.fetchall()
                    title = "Inventory Report"

                else:  # customers
                    date_from = request.args.get('date_from')
                    date_to = request.args.get('date_to')
                    cur.execute('''
                        SELECT u.id, u.username, u.email, COUNT(DISTINCT o.id) as total_orders, COALESCE(SUM(o.total_amount),0) as total_spent
                        FROM users u
                        LEFT JOIN orders o ON u.id = o.user_id
                        WHERE u.role = 'customer' AND (o.created_at BETWEEN %s AND %s OR o.created_at IS NULL)
                        GROUP BY u.id
                        ORDER BY total_spent DESC
                    ''', (date_from, date_to))
                    rows = cur.fetchall()
                    title = f"Customer Report ({date_from} to {date_to})"

                # Build PDF
                pdf = FPDF()
                pdf.add_page()
                pdf.set_font("Arial", size=12)
                pdf.cell(0, 10, txt=title, ln=True, align='C')
                pdf.ln(5)

                # Add table-like output
                if rows:
                    for row in rows:
                        line = ' | '.join([f"{k}: {v}" for k, v in row.items()])
                        pdf.multi_cell(0, 8, txt=line)
                        pdf.ln(1)
                else:
                    pdf.cell(0, 8, txt='No data available for selected parameters.', ln=True)

                pdf_bytes = pdf.output(dest='S').encode('latin-1')
                output = io.BytesIO(pdf_bytes)
                output.seek(0)
                filename = f"{report_type}_report.pdf"
                return send_file(
                    output,
                    mimetype='application/pdf',
                    as_attachment=True,
                    download_name=filename
                )
            except Exception as e:
                flash(f'Error generating report: {str(e)}', 'error')
                return redirect(url_for('admin_reports'))

        # Otherwise render reports page
        if report_type == 'sales':
            cur.execute('''
                SELECT DATE_TRUNC('month', o.created_at) as month,
                       COUNT(DISTINCT o.id) as total_orders,
                       COUNT(DISTINCT o.user_id) as unique_customers,
                       COALESCE(SUM(o.total_amount), 0) as total_revenue
                FROM orders o
                WHERE o.created_at >= NOW() - INTERVAL '12 months'
                GROUP BY month
                ORDER BY month DESC
            ''')
            data = cur.fetchall()
        elif report_type == 'inventory':
            cur.execute('''
                SELECT p.category,
                       COUNT(DISTINCT p.id) as total_products,
                       SUM(p.quantity) as total_stock,
                       COUNT(DISTINCT p.vendor_id) as total_vendors
                FROM products p
                GROUP BY p.category
                ORDER BY total_products DESC
            ''')
            data = cur.fetchall()
        else:
            cur.execute('''
                SELECT u.*,
                       COUNT(DISTINCT o.id) as total_orders,
                       COALESCE(SUM(o.total_amount), 0) as total_spent
                FROM users u
                LEFT JOIN orders o ON u.id = o.user_id
                WHERE u.role = 'customer'
                GROUP BY u.id
                ORDER BY total_spent DESC
            ''')
            data = cur.fetchall()

        return render_template('admin/reports.html',
                             report_type=report_type,
                             data=data)
    finally:
        cur.close()
        conn.close()

@app.route('/admin/add_user', methods=['POST'])
@login_required
@role_required(['admin'])
def admin_add_user():
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Get form data
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        role = request.form['role']
        
        # Check if user already exists
        cursor.execute('SELECT * FROM users WHERE email = ?', (email,))
        if cursor.fetchone():
            flash('User with this email already exists!', 'error')
            return redirect(url_for('admin_users'))
        
        # Hash password
        hashed_password = generate_password_hash(password)
        
        # Insert new user
        cursor.execute('''
            INSERT INTO users (username, email, password, role, is_active)
            VALUES (?, ?, ?, ?, 1)
        ''', (username, email, hashed_password, role))
        
        conn.commit()
        flash('User added successfully!', 'success')
        
    except Exception as e:
        conn.rollback()
        flash(f'Error adding user: {str(e)}', 'error')
    finally:
        conn.close()
    
    return redirect(url_for('admin_users'))

@app.route('/admin/add_category', methods=['POST'])
@login_required
@role_required(['admin'])
def admin_add_category():
    try:
        conn = get_db_connection()
        cur = conn.cursor(cursor_factory=DictCursor)
        
        name = request.form.get('name')
        description = request.form.get('description')
        
        cur.execute('''
            INSERT INTO categories (name, description)
            VALUES (%s, %s)
        ''', (name, description))
        
        conn.commit()
        flash('Category added successfully!', 'success')
        
    except Exception as e:
        conn.rollback()
        flash(f'Error adding category: {str(e)}', 'error')
    finally:
        cur.close()
        conn.close()
    
    return redirect(url_for('admin_categories'))

@app.route('/admin/edit_category/<int:category_id>', methods=['POST'])
@login_required
@role_required(['admin'])
def admin_edit_category(category_id):
    try:
        conn = get_db_connection()
        cur = conn.cursor(cursor_factory=DictCursor)
        
        name = request.form.get('name')
        description = request.form.get('description')
        
        cur.execute('''
            UPDATE categories
            SET name = %s, description = %s
            WHERE id = %s
        ''', (name, description, category_id))
        
        conn.commit()
        flash('Category updated successfully!', 'success')
        
    except Exception as e:
        conn.rollback()
        flash(f'Error updating category: {str(e)}', 'error')
    finally:
        cur.close()
        conn.close()
    
    return redirect(url_for('admin_categories'))

@app.route('/admin/delete_category/<int:category_id>', methods=['POST'])
@login_required
@role_required(['admin'])
def admin_delete_category(category_id):
    try:
        conn = get_db_connection()
        cur = conn.cursor(cursor_factory=DictCursor)
        
        # Get the category name for checking products
        cur.execute('SELECT category FROM products WHERE id = %s', (category_id,))
        category = cur.fetchone()
        
        if not category:
            flash('Category not found.', 'error')
            return redirect(url_for('admin_categories'))
        
        # Check if category has products
        cur.execute('SELECT COUNT(*) FROM products WHERE category = %s', (category['category'],))
        if cur.fetchone()['count'] > 0:
            flash('Cannot delete category that has products. Please remove or reassign products first.', 'error')
            return redirect(url_for('admin_categories'))
        
        # Delete the category
        cur.execute('DELETE FROM products WHERE category = %s', (category['category'],))
        conn.commit()
        flash('Category deleted successfully!', 'success')
        
    except Exception as e:
        conn.rollback()
        flash(f'Error deleting category: {str(e)}', 'error')
    finally:
        cur.close()
        conn.close()
    
    return redirect(url_for('admin_categories'))

@app.route('/admin/delete_product', methods=['POST'])
@login_required
@role_required(['admin'])
def admin_delete_product():
    try:
        product_id = request.form['product_id']
        
        conn = get_db_connection()
        cur = conn.cursor()
        
        cur.execute("""
            DELETE FROM products 
            WHERE id = %s
        """, (product_id,))
        
        conn.commit()
        cur.close()
        conn.close()
        
        flash('Product deleted successfully!', 'success')
    except Exception as e:
        flash(f'Error deleting product: {str(e)}', 'error')
    
    return redirect(url_for('admin_products'))

@app.route('/admin/delete_user/<int:user_id>', methods=['POST'])
@login_required
@role_required(['admin'])
def admin_delete_user(user_id):
    try:
        conn = get_db_connection()
        cur = conn.cursor(cursor_factory=DictCursor)
        
        # Check if user exists and is not an admin
        cur.execute('SELECT role FROM users WHERE id = %s', (user_id,))
        user = cur.fetchone()
        
        if not user:
            flash('User not found.', 'error')
            return redirect(url_for('admin_users'))
        
        if user['role'] == 'admin':
            flash('Cannot delete admin users.', 'error')
            return redirect(url_for('admin_users'))
        
        # Delete user's orders and cart items first
        cur.execute('DELETE FROM order_items WHERE order_id IN (SELECT id FROM orders WHERE user_id = %s)', (user_id,))
        cur.execute('DELETE FROM orders WHERE user_id = %s', (user_id,))
        cur.execute('DELETE FROM cart_items WHERE cart_id IN (SELECT id FROM carts WHERE user_id = %s)', (user_id,))
        cur.execute('DELETE FROM carts WHERE user_id = %s', (user_id,))
        
        # Finally delete the user
        cur.execute('DELETE FROM users WHERE id = %s', (user_id,))
        conn.commit()
        flash('User deleted successfully!', 'success')
        
    except Exception as e:
        conn.rollback()
        flash(f'Error deleting user: {str(e)}', 'error')
    finally:
        cur.close()
        conn.close()
    
    return redirect(url_for('admin_users'))

@app.route('/vendor/sales_analysis')
@login_required
@role_required(['vendor'])
def vendor_sales_analysis():
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=DictCursor)
    
    try:
        # Get vendor sales analysis from view
        cur.execute('SELECT * FROM vw_vendor_sales_analysis WHERE vendor_id = %s', (session['user_id'],))
        sales_data = cur.fetchall()
        
        # Get summary statistics with NULL coalescing
        cur.execute('''
            SELECT 
                COALESCE(SUM(total_revenue), 0) as total_revenue,
                COALESCE(SUM(total_quantity), 0) as total_items_sold,
                COUNT(DISTINCT product_id) as total_products
            FROM vw_vendor_sales_analysis 
            WHERE vendor_id = %s
        ''', (session['user_id'],))
        summary = cur.fetchone()
        
        return render_template('vendor/sales_analysis.html',
                             sales_data=sales_data,
                             summary=summary)
    except Exception as e:
        print(f"Error in vendor_sales_analysis: {str(e)}")
        flash(f'An error occurred while loading sales analysis: {str(e)}', 'danger')
        return redirect(url_for('vendor_dashboard'))
    finally:
        cur.close()
        conn.close()

@app.route('/admin/analytics')
@login_required
@role_required(['admin'])
def admin_analytics():
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=DictCursor)
    
    try:
        # Get customer order summary
        cur.execute('SELECT * FROM vw_customer_order_summary ORDER BY total_spent DESC LIMIT 10')
        top_customers = cur.fetchall()
        
        # Get category sales report
        cur.execute('SELECT * FROM vw_category_sales_report ORDER BY total_revenue DESC')
        category_sales = cur.fetchall()
        
        # Get product inventory status
        cur.execute('SELECT * FROM vw_product_inventory_status WHERE stock_status = %s ORDER BY current_stock ASC LIMIT 10', ('low',))
        low_stock_items = cur.fetchall()
        
        # Get vendor sales analysis summary
        cur.execute('''
            SELECT 
                vendor_id,
                vendor_name,
                SUM(total_revenue) as total_revenue,
                SUM(total_quantity) as total_items_sold,
                COUNT(DISTINCT product_id) as total_products
            FROM vw_vendor_sales_analysis
            GROUP BY vendor_id, vendor_name
            ORDER BY total_revenue DESC
            LIMIT 10
        ''')
        top_vendors = cur.fetchall()
        
        # Get customer shopping activity summary
        cur.execute('''
            SELECT 
                COUNT(DISTINCT customer_id) as total_customers,
                SUM(total_orders_placed) as total_orders,
                SUM(total_spent) as total_revenue,
                AVG(total_spent) as avg_customer_spend
            FROM vw_customer_shopping_activity
        ''')
        customer_summary = cur.fetchone()
        
        return render_template('admin/analytics.html',
                             top_customers=top_customers,
                             category_sales=category_sales,
                             low_stock_items=low_stock_items,
                             top_vendors=top_vendors,
                             customer_summary=customer_summary)
    finally:
        cur.close()
        conn.close()

if __name__ == '__main__':
    app.run(debug=True, port=5001) 
