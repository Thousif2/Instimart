# Instimart

## Project Overview

This Institutional Marketplace Ecosystem is designed to help college students easily buy and sell used goods within their campus community. Moving beyond a basic storefront, it utilizes secure Role-Based Access Control (RBAC) to isolate workflows for buyers, student vendors, and administrators. Recently optimized for cloud deployment, the platform now features a custom-built predictive inventory engine and dynamic PDF reporting, showcasing a robust and scalable backend built purely with Flask and PostgreSQL.

## 🚀 Key Features

- **Multi-Role Access:** Secure authentication for Customers, Vendors and Admins.
- **Product Catalog:** Categories, featured products, and real-time search capabilities.
- **Smart Shopping:** Shopping cart with "Frequently Bought Together" recommendations and a seamless checkout system. 
- **Predictive Stock Alerts:** A custom-built, lightweight Python math engine that calculates sales velocity and warns vendors if stock will run out in 5 days (or if there is a sudden massive spike in orders).
- **Dynamic PDF Reporting:** Admins can instantly generate and download customized Sales, Inventory, and Customer reports.
- **Sales Analytics:** Dedicated visual dashboards for vendors and managers to track revenue and low-stock items.

## 🛠️ Tech Stack

* **Language:** Python 
* **Framework:** Flask 
* **Database:** PostgreSQL (Neon Serverless Cloud DB)
* **Hosting:** Render
* **Libraries:** `psycopg2-binary` (Database connection), `FPDF` (PDF Generation), `python-dotenv`
* **Tools:** Git, Postman 
  > **Note:** The frontend UI was designed and generated with the assistance of AI tools. Heavy data science libraries (like Pandas and NumPy) were intentionally removed from the backend to ensure the app runs lightning-fast on cloud hosting without memory crashes.

## 🏗️ System Architecture

The system utilizes a relational database schema optimized for transactional integrity. For a visual representation of the database relationships (including Users, Orders, Products, Delivery, and Returns), please refer to the provided ER diagram:
<img width="739" height="650" alt="WhatsApp Image 2026-07-24 at 12 35 54" src="https://github.com/user-attachments/assets/6bc6872b-1ac1-442f-b5f1-5b9025233e14" />

Key relationships include:
* `Users` (One) ↔ (Many) `Orders`
* `Products` (One) ↔ (Many) `OrderDetails`
* `Vendors` (One) ↔ (Many) `Products`
  
## ⚙️ Installation & Setup

1. **Clone the repository:**
   ```bash
   git clone <repository-url>
   cd <repository-directory>
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Set up the Environment:**
   - Create a `.env` file in the root folder.
   - Add your Neon PostgreSQL cloud URL and secret key:
     ```env
     DATABASE_URL=your_neon_database_url_here
     SECRET_KEY=your_secret_key_here
     ```

4. **Run the application:**
   ```bash
   python app.py
   ```
   The webpage will be available at https://instimart.onrender.com 
   > **Note:** It can take some time to load.

## 📡 Key Routes Overview

| Method | Endpoint | Description | Access Level |
| :--- | :--- | :--- | :--- |
| `GET` | `/search` | Search for products by name/category | Customer |
| `POST` | `/checkout` | Process cart items into a pending order | Customer |
| `GET` | `/admin/reports` | Generate PDF sales & inventory reports | Admin |
| `GET` | `/vendor/dashboard` | View sales, orders, and AI stock alerts | Vendor |

## Default Admin Credentials

- **Email:** admin1@gmail.com
- **Password:** 1234
