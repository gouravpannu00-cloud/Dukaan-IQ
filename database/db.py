"""Database access layer for DukaanIQ.

Multi-tenant: every data table is scoped by ``user_id`` so one shop owner
can never see another owner's records. All application SQL uses ``?``
placeholders; they are converted to ``%s`` for PyMySQL. Every query is
parameterized — values are never string-interpolated into SQL.

Migration 001 (shops, expenses, user_id columns) is applied automatically
on startup for existing databases via :func:`run_migrations`.
"""
import csv
import os
import random
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta

import config

# --------------------------------------------------------------------------
# fixture data (shared by the SQLite seeder)
# --------------------------------------------------------------------------
CATEGORIES = [
    ("Electronics", "Gadgets, audio and mobile accessories"),
    ("Groceries", "Daily food essentials and staples"),
    ("Clothing", "Men's and women's apparel"),
    ("Home & Kitchen", "Cookware, appliances and home items"),
    ("Personal Care", "Hygiene and grooming products"),
    ("Beverages", "Drinks, juices, tea and coffee"),
]

# (name, category, purchase_price, selling_price, unit, stock, min_stock)
PRODUCTS = [
    ("Wireless Earbuds", "Electronics", 1299, 1999, "pcs", 42, 15),
    ("Bluetooth Speaker", "Electronics", 899, 1499, "pcs", 8, 15),
    ("Power Bank 10000mAh", "Electronics", 799, 1299, "pcs", 35, 12),
    ("Smartphone Stand", "Electronics", 249, 499, "pcs", 0, 20),
    ("USB-C Fast Cable", "Electronics", 149, 299, "pcs", 120, 30),
    ("Basmati Rice 5kg", "Groceries", 329, 449, "pack", 85, 25),
    ("Toor Dal 1kg", "Groceries", 139, 189, "pack", 64, 20),
    ("Whole Wheat Atta 10kg", "Groceries", 379, 499, "pack", 9, 20),
    ("Sugar 1kg", "Groceries", 42, 55, "pack", 210, 50),
    ("Sunflower Oil 1L", "Groceries", 129, 165, "bottle", 96, 30),
    ("Tea Powder 250g", "Groceries", 119, 160, "pack", 58, 15),
    ("Cotton T-Shirt", "Clothing", 299, 599, "pcs", 74, 20),
    ("Casual Shirt", "Clothing", 599, 1199, "pcs", 31, 10),
    ("Slim-Fit Jeans", "Clothing", 899, 1799, "pcs", 26, 10),
    ("Printed Kurti", "Clothing", 699, 1399, "pcs", 5, 12),
    ("Non-Stick Cookware Set", "Home & Kitchen", 1199, 2199, "set", 18, 6),
    ("Pressure Cooker 5L", "Home & Kitchen", 899, 1599, "pcs", 14, 6),
    ("Ceramic Dinner Set", "Home & Kitchen", 999, 1899, "set", 11, 5),
    ("Cotton Bedsheet", "Home & Kitchen", 499, 999, "pcs", 0, 10),
    ("Shampoo 340ml", "Personal Care", 149, 229, "bottle", 88, 20),
    ("Bathing Soap (Pack of 3)", "Personal Care", 99, 149, "pack", 140, 30),
    ("Face Wash 150ml", "Personal Care", 129, 199, "tube", 67, 15),
    ("Hand Wash 500ml", "Personal Care", 79, 119, "bottle", 52, 15),
    ("Cold Drink 750ml", "Beverages", 35, 45, "bottle", 260, 60),
    ("Orange Juice 1L", "Beverages", 99, 130, "pack", 44, 15),
    ("Coffee Powder 200g", "Beverages", 179, 249, "pack", 39, 12),
    ("Energy Drink 250ml", "Beverages", 60, 85, "can", 7, 24),
]

CUSTOMERS = [
    ("Aarav Sharma", "Delhi", "North"), ("Priya Patel", "Ahmedabad", "West"),
    ("Rohit Verma", "Lucknow", "North"), ("Sneha Iyer", "Chennai", "South"),
    ("Karan Mehta", "Mumbai", "West"), ("Ananya Gupta", "Kolkata", "East"),
    ("Vikram Singh", "Jaipur", "North"), ("Divya Nair", "Kochi", "South"),
    ("Rahul Yadav", "Patna", "East"), ("Meera Joshi", "Pune", "West"),
    ("Arjun Reddy", "Hyderabad", "South"), ("Kavita Singh", "Delhi", "North"),
    ("Manish Kumar", "Varanasi", "North"), ("Pooja Desai", "Surat", "West"),
    ("Sanjay Bose", "Kolkata", "East"), ("Neha Kulkarni", "Pune", "West"),
    ("Aditya Rao", "Bengaluru", "South"), ("Shreya Mishra", "Indore", "North"),
    ("Nikhil Agrawal", "Nagpur", "West"), ("Ishita Kapoor", "Delhi", "North"),
    ("Varun Menon", "Kochi", "South"), ("Anjali Tiwari", "Lucknow", "North"),
    ("Deepak Choudhary", "Jaipur", "North"), ("Ritu Saxena", "Kanpur", "North"),
    ("Manoj Pillai", "Chennai", "South"), ("Sunita Devi", "Patna", "East"),
    ("Harsh Vardhan", "Delhi", "North"), ("Pallavi Shah", "Mumbai", "West"),
    ("Kiran Bhosale", "Pune", "West"), ("Ashish Pandey", "Varanasi", "North"),
    ("Rekha Nambiar", "Bengaluru", "South"), ("Suraj Malhotra", "Delhi", "North"),
    ("Tanya Bhatt", "Ahmedabad", "West"), ("Imran Sheikh", "Hyderabad", "South"),
    ("Lakshmi Prasad", "Chennai", "South"), ("Gaurav Thakur", "Patna", "East"),
    ("Nisha Verma", "Jaipur", "North"), ("Rajat Jain", "Indore", "North"),
    ("Farhan Ali", "Kolkata", "East"), ("Swati More", "Mumbai", "West"),
]

# --------------------------------------------------------------------------
# DDL (SQLite default mode) — every data table carries user_id
# --------------------------------------------------------------------------
SQLITE_DDL = [
    """CREATE TABLE IF NOT EXISTS users (
         user_id INTEGER PRIMARY KEY AUTOINCREMENT, full_name TEXT NOT NULL,
         email TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL,
         role TEXT NOT NULL DEFAULT 'manager', phone TEXT,
         created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""",
    """CREATE TABLE IF NOT EXISTS shops (
         shop_id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL UNIQUE,
         shop_name TEXT NOT NULL, shop_category TEXT, shop_location TEXT,
         contact_number TEXT, description TEXT, logo_path TEXT,
         is_active INTEGER NOT NULL DEFAULT 1,
         created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""",
    """CREATE TABLE IF NOT EXISTS categories (
         category_id INTEGER PRIMARY KEY AUTOINCREMENT,
         category_name TEXT NOT NULL UNIQUE, description TEXT)""",
    """CREATE TABLE IF NOT EXISTS products (
         product_id INTEGER PRIMARY KEY AUTOINCREMENT,
         user_id INTEGER NOT NULL, product_name TEXT NOT NULL,
         product_id_code TEXT, category_id INTEGER NOT NULL,
         purchase_price REAL NOT NULL, selling_price REAL NOT NULL,
         unit TEXT NOT NULL DEFAULT 'pcs', is_active INTEGER NOT NULL DEFAULT 1,
         created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""",
    """CREATE TABLE IF NOT EXISTS customers (
         customer_id INTEGER PRIMARY KEY AUTOINCREMENT,
         user_id INTEGER NOT NULL, full_name TEXT NOT NULL,
         email TEXT, phone TEXT, city TEXT, region TEXT NOT NULL DEFAULT 'North',
         registered_on TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS orders (
         order_id INTEGER PRIMARY KEY AUTOINCREMENT,
         user_id INTEGER NOT NULL, customer_id INTEGER NOT NULL,
         order_date TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'Completed',
         payment_mode TEXT NOT NULL DEFAULT 'Cash')""",
    """CREATE TABLE IF NOT EXISTS order_items (
         order_item_id INTEGER PRIMARY KEY AUTOINCREMENT,
         order_id INTEGER NOT NULL, product_id INTEGER NOT NULL,
         quantity INTEGER NOT NULL, purchase_price REAL NOT NULL,
         selling_price REAL NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS inventory (
         inventory_id INTEGER PRIMARY KEY AUTOINCREMENT,
         user_id INTEGER NOT NULL, product_id INTEGER NOT NULL UNIQUE,
         stock_qty INTEGER NOT NULL DEFAULT 0, min_stock INTEGER NOT NULL DEFAULT 10,
         location TEXT NOT NULL DEFAULT 'Main Store',
         last_updated TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""",
    """CREATE TABLE IF NOT EXISTS expenses (
         expense_id INTEGER PRIMARY KEY AUTOINCREMENT,
         user_id INTEGER NOT NULL, expense_category TEXT NOT NULL,
         description TEXT NOT NULL, amount REAL NOT NULL,
         expense_date TEXT NOT NULL,
         created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""",
    """CREATE TABLE IF NOT EXISTS sales_forecasts (
         forecast_id INTEGER PRIMARY KEY AUTOINCREMENT,
         user_id INTEGER NOT NULL, forecast_date TEXT NOT NULL,
         predicted_revenue REAL NOT NULL, lower_bound REAL,
         upper_bound REAL, model_name TEXT NOT NULL,
         created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""",
    """CREATE TABLE IF NOT EXISTS password_resets (
         id INTEGER PRIMARY KEY AUTOINCREMENT,
         user_id INTEGER NOT NULL, token TEXT NOT NULL UNIQUE,
         expires_at TEXT NOT NULL, used INTEGER NOT NULL DEFAULT 0,
         created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""",
    """CREATE TABLE IF NOT EXISTS schema_migrations (
         version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""",
    "CREATE INDEX IF NOT EXISTS idx_orders_date ON orders(order_date)",
    "CREATE INDEX IF NOT EXISTS idx_items_product ON order_items(product_id)",
    "CREATE INDEX IF NOT EXISTS idx_customers_region ON customers(region)",
    "CREATE INDEX IF NOT EXISTS idx_products_user ON products(user_id)",
    "CREATE INDEX IF NOT EXISTS idx_customers_user ON customers(user_id)",
    "CREATE INDEX IF NOT EXISTS idx_orders_user ON orders(user_id)",
    "CREATE INDEX IF NOT EXISTS idx_inventory_user ON inventory(user_id)",
    "CREATE INDEX IF NOT EXISTS idx_forecasts_user ON sales_forecasts(user_id)",
    "CREATE INDEX IF NOT EXISTS idx_expenses_user ON expenses(user_id)",
]


def _adapt(sql):
    return sql.replace("?", "%s") if config.DB_MODE == "mysql" else sql


@contextmanager
def get_conn():
    if config.DB_MODE == "mysql":
        import pymysql
        import pymysql.cursors
        conn = pymysql.connect(cursorclass=pymysql.cursors.DictCursor,
                               autocommit=False, **config.MYSQL_CONFIG)
    else:
        os.makedirs(os.path.dirname(config.SQLITE_PATH), exist_ok=True)
        conn = sqlite3.connect(config.SQLITE_PATH)
        conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def fetchall(sql, params=()):
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute(_adapt(sql), params)
        rows = cur.fetchall()
    return [dict(r) for r in rows]


def fetchone(sql, params=()):
    rows = fetchall(sql, params)
    return rows[0] if rows else None


def execute(sql, params=()):
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute(_adapt(sql), params)
        return cur.lastrowid


def executescript(statements):
    with get_conn() as conn:
        cur = conn.cursor()
        for stmt in statements:
            if stmt.strip():
                cur.execute(_adapt(stmt))


# --------------------------------------------------------------------------
# migration runner
# --------------------------------------------------------------------------
def _migration_applied(version):
    row = fetchone("SELECT 1 FROM schema_migrations WHERE version = ?", (version,))
    return bool(row)


def _mark_migration(version):
    execute("INSERT INTO schema_migrations (version) VALUES (?)", (version,))


def _sqlite_column_exists(table, column):
    rows = fetchall(f"PRAGMA table_info({table})")
    return any(r["name"] == column for r in rows)


def run_migrations():
    """Apply migration 001 (multi-tenancy) to existing databases."""
    executescript([
        "CREATE TABLE IF NOT EXISTS schema_migrations (version INTEGER PRIMARY KEY, "
        "applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)",
    ])
    if _migration_applied(1):
        return

    if config.DB_MODE == "mysql":
        # MySQL migration (AUTO_INCREMENT / ENGINE syntax)
        statements = [
            "CREATE TABLE IF NOT EXISTS shops (",
            "    shop_id INT AUTO_INCREMENT PRIMARY KEY,",
            "    user_id INT NOT NULL UNIQUE,",
            "    shop_name VARCHAR(150) NOT NULL,",
            "    shop_category VARCHAR(100),",
            "    shop_location VARCHAR(150),",
            "    contact_number VARCHAR(30),",
            "    description TEXT,",
            "    logo_path VARCHAR(255),",
            "    is_active TINYINT(1) NOT NULL DEFAULT 1,",
            "    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,",
            "    CONSTRAINT fk_shops_user FOREIGN KEY (user_id)",
            "        REFERENCES users(user_id) ON UPDATE CASCADE ON DELETE CASCADE,",
            "    INDEX idx_shops_user (user_id)",
            ") ENGINE=InnoDB",
            "CREATE TABLE IF NOT EXISTS expenses (",
            "    expense_id INT AUTO_INCREMENT PRIMARY KEY,",
            "    user_id INT NOT NULL,",
            "    expense_category VARCHAR(100) NOT NULL,",
            "    description VARCHAR(255) NOT NULL,",
            "    amount DECIMAL(12,2) NOT NULL,",
            "    expense_date DATE NOT NULL,",
            "    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,",
            "    CONSTRAINT fk_expenses_user FOREIGN KEY (user_id)",
            "        REFERENCES users(user_id) ON UPDATE CASCADE ON DELETE CASCADE,",
            "    INDEX idx_expenses_user (user_id),",
            "    INDEX idx_expenses_date (expense_date)",
            ") ENGINE=InnoDB",
            "CREATE TABLE IF NOT EXISTS password_resets (",
            "    id INT AUTO_INCREMENT PRIMARY KEY,",
            "    user_id INT NOT NULL,",
            "    token VARCHAR(100) NOT NULL UNIQUE,",
            "    expires_at DATETIME NOT NULL,",
            "    used TINYINT(1) NOT NULL DEFAULT 0,",
            "    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,",
            "    CONSTRAINT fk_resets_user FOREIGN KEY (user_id)",
            "        REFERENCES users(user_id) ON UPDATE CASCADE ON DELETE CASCADE",
            ") ENGINE=InnoDB",
        ]
        for stmt in statements:
            if stmt.strip() and not stmt.strip().startswith("--"):
                try:
                    execute(_adapt(stmt))
                except Exception:
                    pass  # table may already exist
        # add user_id columns if missing (MySQL)
        for table in ("products", "customers", "orders", "inventory", "sales_forecasts"):
            try:
                execute(_adapt(f"ALTER TABLE {table} ADD COLUMN user_id INT NULL"))
            except Exception:
                pass
            try:
                execute(_adapt(f"UPDATE {table} SET user_id = 1 WHERE user_id IS NULL"))
            except Exception:
                pass
            try:
                execute(_adapt(f"ALTER TABLE {table} MODIFY user_id INT NOT NULL"))
            except Exception:
                pass
            try:
                execute(_adapt(
                    f"ALTER TABLE {table} ADD CONSTRAINT fk_{table}_user "
                    f"FOREIGN KEY (user_id) REFERENCES users(user_id) "
                    f"ON UPDATE CASCADE ON DELETE CASCADE"))
            except Exception:
                pass
            try:
                execute(_adapt(f"CREATE INDEX idx_{table}_user ON {table}(user_id)"))
            except Exception:
                pass
        # default shop for demo admin
        execute(
            "INSERT IGNORE INTO shops (user_id, shop_name, shop_category, shop_location, description)"
            " SELECT user_id, 'DukaanIQ Demo Store', 'General Store', 'Demo Location',"
            " 'Default shop created during multi-tenancy migration.'"
            " FROM users WHERE email = %s LIMIT 1", (config.ADMIN_EMAIL,))
    else:
        # SQLite migration
        for table in ("products", "customers", "orders", "inventory", "sales_forecasts"):
            if not _sqlite_column_exists(table, "user_id"):
                execute(f"ALTER TABLE {table} ADD COLUMN user_id INTEGER NULL")
            execute(f"UPDATE {table} SET user_id = 1 WHERE user_id IS NULL")
            if not _sqlite_column_exists(table, "user_id_notnull_marker"):
                # SQLite cannot enforce NOT NULL via ALTER; enforce in app code
                pass
        for table in ("products", "customers", "orders", "inventory", "sales_forecasts"):
            try:
                execute(f"CREATE INDEX IF NOT EXISTS idx_{table}_user ON {table}(user_id)")
            except Exception:
                pass
        # default shop for demo admin
        admin = fetchone("SELECT user_id FROM users WHERE LOWER(email) = ? LIMIT 1",
                         (config.ADMIN_EMAIL,))
        if admin:
            execute(
                "INSERT INTO shops (user_id, shop_name, shop_category, shop_location, description)"
                " SELECT ?, 'DukaanIQ Demo Store', 'General Store', 'Demo Location',"
                " 'Default shop created during multi-tenancy migration.'"
                " WHERE NOT EXISTS (SELECT 1 FROM shops WHERE user_id = ?)",
                (admin["user_id"], admin["user_id"]))
    _mark_migration(1)


# --------------------------------------------------------------------------
# seeding
# --------------------------------------------------------------------------
def _seed_admin():
    from werkzeug.security import check_password_hash, generate_password_hash
    email = config.ADMIN_EMAIL
    user = fetchone("SELECT * FROM users WHERE LOWER(email) = ?", (email,))
    if not user:
        execute(
            "INSERT INTO users (full_name, email, password_hash, role) VALUES (?, ?, ?, 'admin')",
            (config.ADMIN_NAME, email, generate_password_hash(config.ADMIN_PASSWORD)),
        )
        print(f"[dukaaniq] Created demo admin account: {email}")
        return
    if user["email"] != email:
        execute("UPDATE users SET email = ? WHERE user_id = ?", (email, user["user_id"]))
    if config.ENSURE_ADMIN_PASSWORD and not check_password_hash(user["password_hash"], config.ADMIN_PASSWORD):
        execute(
            "UPDATE users SET password_hash = ? WHERE user_id = ?",
            (generate_password_hash(config.ADMIN_PASSWORD), user["user_id"]),
        )
        print(f"[dukaaniq] WARNING: repaired demo admin password for {email}")


def _seed_static_for_user(user_id):
    """Seed shared categories + default products/inventory/customers for a given user."""
    cat_ids = {}
    for name, desc in CATEGORIES:
        row = fetchone("SELECT category_id FROM categories WHERE category_name = ?", (name,))
        if row:
            cat_ids[name] = row["category_id"]
        else:
            cat_ids[name] = execute(
                "INSERT INTO categories (category_name, description) VALUES (?, ?)", (name, desc))
    products = []
    for name, cat, purchase, selling, unit, stock, min_stock in PRODUCTS:
        row = fetchone(
            "SELECT product_id FROM products WHERE user_id = ? AND product_name = ?",
            (user_id, name))
        if row:
            pid = row["product_id"]
        else:
            pid = execute(
                "INSERT INTO products (user_id, product_name, category_id, purchase_price,"
                " selling_price, unit) VALUES (?, ?, ?, ?, ?, ?)",
                (user_id, name, cat_ids[cat], purchase, selling, unit))
            execute(
                "INSERT INTO inventory (user_id, product_id, stock_qty, min_stock)"
                " VALUES (?, ?, ?, ?)",
                (user_id, pid, stock, min_stock))
        products.append((pid, name, cat, purchase, selling))
    # seed default customers for this user
    from datetime import date, timedelta
    for i, (name, city, region) in enumerate(CUSTOMERS, start=1):
        fetchone("SELECT customer_id FROM customers WHERE user_id = ? AND full_name = ? AND city = ?",
                 (user_id, name, city)) or execute(
            "INSERT INTO customers (user_id, full_name, email, phone, city, region, registered_on)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (user_id, name, f"{name.split()[0].lower()}{i}@example.com",
             f"98{i:08d}"[:10], city, region,
             (date.today() - timedelta(days=400 - i * 3)).isoformat()))
    return products


def _seed_orders_for_user(user_id, products):
    rng = random.Random(42 + user_id)
    customers = fetchall("SELECT customer_id FROM customers WHERE user_id = ? ORDER BY customer_id",
                         (user_id,))
    if not customers:
        return 0
    profiles = []
    churn_ends = [150, 185, 205, 170, 220]
    for idx in range(len(customers)):
        if idx < 30:
            profiles.append((0, 364, 1.6 - 0.012 * idx))
        elif idx < 35:
            profiles.append((0, churn_ends[idx - 30], 1.1))
        else:
            profiles.append((364 - (80 - (idx - 35) * 12), 364, 0.12))
    end = date.today()
    start = end - timedelta(days=364)
    payment_modes = ["Cash", "UPI", "Card", "Cash", "UPI"]
    made = 0
    for offset in range(365):
        day = start + timedelta(days=offset)
        festival = 1.35 if day.month in (10, 11, 12) else 1.0
        weekend = 1.3 if day.weekday() >= 5 else 1.0
        trend = 0.8 + (offset / 364.0) * 0.5
        mu = 4.2 * festival * weekend * trend
        n_orders = max(1, round(rng.gauss(mu, 1.3)))
        eligible = [(c, w) for c, (s, e, w) in zip(customers, profiles)
                    if s <= offset <= e]
        for _ in range(n_orders):
            customer = rng.choices([c for c, _ in eligible],
                                   weights=[w for _, w in eligible])[0]
            status = "Cancelled" if rng.random() < 0.03 else "Completed"
            oid = execute(
                "INSERT INTO orders (user_id, customer_id, order_date, status, payment_mode)"
                " VALUES (?, ?, ?, ?, ?)",
                (user_id, customer["customer_id"], day.isoformat(), status,
                 rng.choice(payment_modes)))
            n_items = min(rng.choice([1, 1, 2, 2, 3, 4]), len(products))
            for pid, _, cat, purchase, selling in rng.sample(products, n_items):
                qty = (rng.choice([1, 1, 1, 2, 2, 3])
                       if cat in ("Groceries", "Beverages") else rng.choice([1, 1, 2]))
                price = selling * 0.9 if rng.random() < 0.10 else selling
                execute(
                    "INSERT INTO order_items (order_id, product_id, quantity,"
                    " purchase_price, selling_price) VALUES (?, ?, ?, ?, ?)",
                    (oid, pid, qty, purchase, round(price, 2)))
            made += 1
    with_orders = {r["customer_id"] for r in fetchall(
        "SELECT DISTINCT customer_id FROM orders WHERE user_id = ? AND status = 'Completed'",
        (user_id,))}
    for (customer, (win_start, win_end, _w)) in zip(customers, profiles):
        cid = customer["customer_id"]
        if cid in with_orders:
            continue
        day = start + timedelta(days=rng.randint(win_start, win_end))
        oid = execute(
            "INSERT INTO orders (user_id, customer_id, order_date, status, payment_mode)"
            " VALUES (?, ?, ?, 'Completed', 'UPI')",
            (user_id, cid, day.isoformat()))
        for pid, _, _cat, purchase, selling in rng.sample(products, 2):
            execute(
                "INSERT INTO order_items (order_id, product_id, quantity,"
                " purchase_price, selling_price) VALUES (?, ?, ?, ?, ?)",
                (oid, pid, 1, purchase, selling))
        made += 1
    return made


def export_csv(user_id=None):
    """Write dataset/retail_sales.csv (tidy, pivot-table friendly)."""
    params = ()
    user_clause = ""
    if user_id is not None:
        user_clause = "WHERE o.user_id = ?"
        params = (user_id,)
    rows = fetchall(
        f"""
        SELECT o.order_date AS OrderDate, o.order_id AS OrderID, c.full_name AS Customer,
               c.city AS City, c.region AS Region, p.product_name AS Product,
               cat.category_name AS Category, oi.quantity AS Quantity,
               oi.purchase_price AS PurchasePrice, oi.selling_price AS SellingPrice,
               (oi.quantity * oi.selling_price) AS Revenue,
               (oi.quantity * (oi.selling_price - oi.purchase_price)) AS Profit,
               o.payment_mode AS PaymentMode, o.status AS Status
        FROM order_items oi
        JOIN orders o ON o.order_id = oi.order_id
        JOIN customers c ON c.customer_id = o.customer_id
        JOIN products p ON p.product_id = oi.product_id
        JOIN categories cat ON cat.category_id = p.category_id
        {user_clause}
        ORDER BY o.order_date, o.order_id
        """, params)
    os.makedirs(os.path.dirname(config.CSV_PATH), exist_ok=True)
    with open(config.CSV_PATH, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()) if rows else [])
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)


def init_db():
    """Create tables (SQLite) / verify (MySQL), run migrations, seed demo data."""
    if config.DB_MODE == "mysql":
        try:
            fetchone("SELECT 1 FROM categories LIMIT 1")
        except Exception as exc:
            raise RuntimeError(
                "MySQL mode requested but dukaaniq_db is not ready. "
                "Run: mysql -u root -p < database/schema.sql (see README). "
                f"Original error: {exc}") from exc
    else:
        executescript(SQLITE_DDL)
    run_migrations()
    _seed_admin()
    # Ensure demo admin has a shop + seed data only once
    admin = fetchone("SELECT user_id FROM users WHERE LOWER(email) = ? LIMIT 1",
                     (config.ADMIN_EMAIL,))
    if admin:
        uid = admin["user_id"]
        shop = fetchone("SELECT shop_id FROM shops WHERE user_id = ? LIMIT 1", (uid,))
        if not shop:
            execute(
                "INSERT INTO shops (user_id, shop_name, shop_category, shop_location, description)"
                " VALUES (?, 'DukaanIQ Demo Store', 'General Store', 'Demo Location',"
                " 'Default shop created during multi-tenancy migration.')", (uid,))
        existing_products = fetchone(
            "SELECT COUNT(*) n FROM products WHERE user_id = ?", (uid,))
        if (existing_products or {}).get("n", 0) == 0:
            products = _seed_static_for_user(uid)
            _seed_orders_for_user(uid, products)
    if not os.path.exists(config.CSV_PATH):
        export_csv()


# --------------------------------------------------------------------------
# shop helpers
# --------------------------------------------------------------------------
def get_user_shop(user_id):
    return fetchone("SELECT * FROM shops WHERE user_id = ? LIMIT 1", (user_id,))


def update_shop(user_id, shop_name, shop_category, shop_location,
                contact_number, description, logo_path=None):
    fields = ["shop_name = ?", "shop_category = ?", "shop_location = ?",
              "contact_number = ?", "description = ?"]
    params = [shop_name, shop_category, shop_location, contact_number, description]
    if logo_path is not None:
        fields.append("logo_path = ?")
        params.append(logo_path)
    params.append(user_id)
    execute(f"UPDATE shops SET {', '.join(fields)} WHERE user_id = ?", tuple(params))
    return get_user_shop(user_id)
