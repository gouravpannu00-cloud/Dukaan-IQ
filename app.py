"""DukaanIQ — Flask application (multi-tenant).

Run:  python app.py   (then open http://127.0.0.1:5000)
Database: SQLite by default (zero-setup demo); MySQL when DUKANIQ_DB=mysql.
Every data table is scoped by user_id — shop owners see only their own data.
"""
import io
import os
import re
import secrets
from datetime import date, datetime, timedelta
from functools import wraps

from flask import (abort, Flask, flash, jsonify, redirect, render_template,
                   request, send_file, session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

import config
from database.db import (execute, fetchall, fetchone, get_user_shop,
                         init_db, update_shop)
from python import sales_analysis as sa
from python.assistant import answer_question
from python.customer_segmentation import segments_summary
from python.sales_prediction import forecast as run_forecast

app = Flask(__name__)
app.secret_key = config.SECRET_KEY
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(hours=8)
app.config["JSON_SORT_KEYS"] = False
app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024  # 2 MB uploads
app.config["UPLOAD_FOLDER"] = os.path.join(config.BASE_DIR, "static", "uploads", "logos")
ALLOWED_LOGO_EXT = {"png", "jpg", "jpeg", "gif", "webp"}

try:
    init_db()
except Exception as exc:
    app.logger.error("Database initialisation failed: %s", exc)
    raise

_forecast_cache = {}


# ----------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------
def _uid():
    return session.get("user_id")


def _logged_in():
    return bool(_uid())


def _owns(model_table, id_col, id_val):
    """Return True if the row belongs to the logged-in user; else abort 404."""
    row = fetchone(f"SELECT user_id FROM {model_table} WHERE {id_col} = ?", (id_val,))
    if not row or row["user_id"] != _uid():
        abort(404)
    return row


def _user_shop_or_404():
    shop = get_user_shop(_uid())
    if not shop:
        abort(404, description="Shop not found. Please complete your shop profile first.")
    return shop


def _date_param(name):
    value = request.args.get(name) or None
    if value:
        try:
            datetime.strptime(value, "%Y-%m-%d")
        except ValueError:
            raise ValueError(f"Invalid date for '{name}', expected YYYY-MM-DD")
    return value


def _filters():
    start, end = _date_param("start"), _date_param("end")
    if start and end and start > end:
        raise ValueError("Start date must be on or before end date.")
    category = request.args.get("category") or None
    if category and not category.isdigit():
        raise ValueError("Category must be a valid category ID.")
    category_id = int(category) if category else None
    return start, end, category_id


def _error_response(message, status=400):
    return jsonify({"error": message}), status


def _inr(value):
    return f"Rs.{float(value):,.2f}"


def _allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_LOGO_EXT


@app.before_request
def _protect_api_and_pages():
    public = {"login", "register", "forgot_password", "reset_password", "static"}
    if request.endpoint in public or request.path in ("/login", "/register", "/forgot-password"):
        return None
    if not session.get("user_id"):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Authentication required"}), 401
        return redirect(url_for("login"))
    return None


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not _logged_in():
            if request.path.startswith("/api/"):
                return jsonify({"error": "Authentication required"}), 401
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapper


# ----------------------------------------------------------------------
# auth
# ----------------------------------------------------------------------
@app.route("/register", methods=["GET", "POST"])
def register():
    if _logged_in():
        return redirect(url_for("dashboard"))
    error = None
    if request.method == "POST":
        full_name = (request.form.get("full_name") or "").strip()
        email = "".join((request.form.get("email") or "").split()).lower()
        password = request.form.get("password") or ""
        confirm = request.form.get("confirm_password") or ""
        shop_name = (request.form.get("shop_name") or "").strip()
        shop_category = (request.form.get("shop_category") or "").strip()
        shop_location = (request.form.get("shop_location") or "").strip()
        contact_number = (request.form.get("contact_number") or "").strip()

        if not all([full_name, email, password, confirm, shop_name]):
            error = "All required fields must be filled."
        elif not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
            error = "Please enter a valid email address."
        elif len(password) < 8:
            error = "Password must be at least 8 characters."
        elif password != confirm:
            error = "Passwords do not match."
        elif fetchone("SELECT user_id FROM users WHERE LOWER(email) = ?", (email,)):
            error = "An account with this email already exists."
        else:
            try:
                uid = execute(
                    "INSERT INTO users (full_name, email, password_hash, role)"
                    " VALUES (?, ?, ?, 'owner')",
                    (full_name, email, generate_password_hash(password)))
                execute(
                    "INSERT INTO shops (user_id, shop_name, shop_category, shop_location,"
                    " contact_number, description) VALUES (?, ?, ?, ?, ?, ?)",
                    (uid, shop_name, shop_category or None, shop_location or None,
                     contact_number or None,
                     f"{shop_name} — a retail business powered by DukaanIQ."))
                session.permanent = True
                session["user_id"] = uid
                session["user_name"] = full_name
                session["user_email"] = email
                session["user_role"] = "owner"
                flash("Welcome to DukaanIQ! Your shop account has been created.", "success")
                return redirect(url_for("dashboard"))
            except Exception as exc:
                error = f"Registration failed: {exc}"
    return render_template("register.html", error=error, config=config)


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = "".join((request.form.get("email") or "").split()).lower()
        password = request.form.get("password") or ""
        if not email or not password.strip():
            return (render_template("login.html", config=config,
                                    error="Please enter both your email and password."),
                    400)
        user = fetchone("SELECT * FROM users WHERE LOWER(email) = ?", (email,))
        verified = bool(user) and (
            check_password_hash(user["password_hash"], password)
            or check_password_hash(user["password_hash"], password.strip())
        )
        if verified:
            session.permanent = True
            session["user_id"] = user["user_id"]
            session["user_name"] = user["full_name"]
            session["user_email"] = user["email"]
            session["user_role"] = user.get("role", "manager")
            flash(f"Welcome back, {user['full_name']}!", "success")
            return redirect(url_for("dashboard"))
        return render_template("login.html", error="Invalid email or password.", config=config), 401
    if _logged_in():
        return redirect(url_for("dashboard"))
    return render_template("login.html", config=config)


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("login"))


@app.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if _logged_in():
        return redirect(url_for("dashboard"))
    error = success = None
    if request.method == "POST":
        email = "".join((request.form.get("email") or "").split()).lower()
        user = fetchone("SELECT user_id FROM users WHERE LOWER(email) = ?", (email,))
        if not user:
            # Don't reveal whether the email exists.
            success = "If an account exists for this email, a reset link has been sent."
            return render_template("forgot_password.html", error=error, success=success,
                                   config=config)
        token = secrets.token_urlsafe(32)
        expires = (datetime.utcnow() + timedelta(hours=1)).isoformat()
        execute("DELETE FROM password_resets WHERE user_id = ?", (user["user_id"],))
        execute(
            "INSERT INTO password_resets (user_id, token, expires_at) VALUES (?, ?, ?)",
            (user["user_id"], token, expires))
        # In production this token would be emailed. For local demo we show it.
        success = (f"A password-reset token has been generated for this account. "
                   f"Use this token on the reset page: <code>{token}</code>")
    return render_template("forgot_password.html", error=error, success=success, config=config)


@app.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token):
    if _logged_in():
        return redirect(url_for("dashboard"))
    reset = fetchone(
        "SELECT * FROM password_resets WHERE token = ? AND used = 0", (token,))
    error = None
    if not reset or datetime.fromisoformat(reset["expires_at"]) < datetime.utcnow():
        abort(404, description="Invalid or expired reset token.")
    if request.method == "POST":
        password = request.form.get("password") or ""
        confirm = request.form.get("confirm_password") or ""
        if len(password) < 8:
            error = "Password must be at least 8 characters."
        elif password != confirm:
            error = "Passwords do not match."
        else:
            execute(
                "UPDATE users SET password_hash = ? WHERE user_id = ?",
                (generate_password_hash(password), reset["user_id"]))
            execute("UPDATE password_resets SET used = 1 WHERE token = ?", (token,))
            flash("Your password has been reset. Please log in.", "success")
            return redirect(url_for("login"))
    return render_template("reset_password.html", error=error, token=token, config=config)


# ----------------------------------------------------------------------
# pages
# ----------------------------------------------------------------------
@app.route("/")
@login_required
def index():
    return redirect(url_for("dashboard"))


@app.route("/dashboard")
@login_required
def dashboard():
    shop = _user_shop_or_404()
    has_data = bool(fetchone(
        "SELECT 1 FROM orders WHERE user_id = ? LIMIT 1", (_uid(),)))
    return render_template("dashboard.html", user=session, shop=shop,
                           has_data=has_data, today=date.today().isoformat())


@app.route("/my-shop", methods=["GET", "POST"])
@login_required
def my_shop():
    shop = _user_shop_or_404()
    message = error = None
    if request.method == "POST":
        shop_name = (request.form.get("shop_name") or "").strip()
        shop_category = (request.form.get("shop_category") or "").strip()
        shop_location = (request.form.get("shop_location") or "").strip()
        contact_number = (request.form.get("contact_number") or "").strip()
        description = (request.form.get("description") or "").strip()
        logo_path = shop.get("logo_path")
        file = request.files.get("logo")
        if file and file.filename:
            if not _allowed_file(file.filename):
                error = "Logo must be an image (png, jpg, jpeg, gif, webp)."
            else:
                os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
                fname = secure_filename(f"shop_{_uid()}_{file.filename}")
                file.save(os.path.join(app.config["UPLOAD_FOLDER"], fname))
                logo_path = f"uploads/logos/{fname}"
        if not error and shop_name:
            update_shop(_uid(), shop_name, shop_category, shop_location,
                        contact_number, description, logo_path)
            session["user_name"] = shop_name  # keep header in sync
            message = "Shop profile updated successfully."
            shop = get_user_shop(_uid())
        elif not error:
            error = "Shop name is required."
    return render_template("my_shop.html", user=session, shop=shop,
                           message=message, error=error)


@app.route("/sales")
@login_required
def sales_page():
    return render_template("sales.html", user=session, today=date.today().isoformat())


@app.route("/assistant")
@login_required
def assistant_page():
    suggestions = [
        "Which product generates the highest revenue?",
        "Which category has the highest profit?",
        "What is the total monthly revenue?",
        "Which products have low sales?",
        "Which month has the highest sales?",
        "What is the average order value?",
        "Which products are low in stock?",
        "What is the month-on-month growth?",
        "What sales do you forecast for the next 30 days?",
    ]
    return render_template("assistant.html", user=session, suggestions=suggestions)


@app.route("/prediction")
@login_required
def prediction_page():
    return render_template("prediction.html", user=session)


@app.route("/customers")
@login_required
def customers_page():
    return render_template("customers.html", user=session, today=date.today().isoformat())


@app.route("/inventory")
@login_required
def inventory_page():
    return render_template("inventory.html", user=session)


@app.route("/expenses")
@login_required
def expenses_page():
    return render_template("expenses.html", user=session)


@app.route("/products")
@login_required
def products_page():
    return render_template("products.html", user=session)


@app.route("/powerbi")
@login_required
def powerbi_page():
    return render_template("powerbi.html", user=session, shop=_user_shop_or_404())


@app.get("/powerbi/setup-guide")
@login_required
def powerbi_setup_guide():
    guide_path = os.path.join(config.BASE_DIR, "powerbi", "POWER_BI_GUIDE.md")
    return send_file(guide_path, as_attachment=True,
                     download_name="DukaanIQ_Power_BI_Setup_Guide.md",
                     mimetype="text/markdown")


@app.route("/reports")
@login_required
def reports_page():
    months = fetchall(
        "SELECT DISTINCT substr(order_date, 1, 7) AS m FROM orders WHERE user_id = ? ORDER BY m DESC",
        (_uid(),))
    return render_template("reports.html", user=session,
                           months=[r["m"] for r in months])


@app.route("/settings", methods=["GET", "POST"])
@login_required
def settings_page():
    message = error = None
    if request.method == "POST":
        current = request.form.get("current_password") or ""
        new = request.form.get("new_password") or ""
        confirm = request.form.get("confirm_password") or ""
        user = fetchone("SELECT * FROM users WHERE user_id = ?", (_uid(),))
        if not user or not check_password_hash(user["password_hash"], current):
            error = "Current password is incorrect."
        elif len(new) < 8 or new != confirm:
            error = "New password must be at least 8 characters and match the confirmation."
        else:
            execute("UPDATE users SET password_hash = ? WHERE user_id = ?",
                    (generate_password_hash(new), _uid()))
            message = "Password updated successfully."
    user = fetchone("SELECT * FROM users WHERE user_id = ?", (_uid(),))
    shop = get_user_shop(_uid())
    return render_template("settings.html", user=session, shop=shop,
                           message=message, error=error, config=config)


# ----------------------------------------------------------------------
# API: dashboard / sales (all user-scoped)
# ----------------------------------------------------------------------
@app.get("/api/meta")
@login_required
def api_meta():
    bounds = fetchone(
        "SELECT MIN(order_date) AS lo, MAX(order_date) AS hi FROM orders WHERE user_id = ?",
        (_uid(),))
    categories = fetchall("SELECT category_id, category_name FROM categories ORDER BY category_name")
    shop = get_user_shop(_uid())
    return jsonify({
        "categories": categories,
        "date_min": bounds["lo"] if bounds else None,
        "date_max": bounds["hi"] if bounds else None,
        "db_mode": config.DB_MODE,
        "shop": shop,
    })


@app.get("/api/kpis")
@login_required
def api_kpis():
    try:
        start, end, category_id = _filters()
    except ValueError as exc:
        return _error_response(str(exc))
    return jsonify(sa.kpis(_uid(), start, end, category_id))


@app.get("/api/dashboard")
@login_required
def api_dashboard():
    try:
        start, end, category_id = _filters()
    except ValueError as exc:
        return _error_response(str(exc))
    uid = _uid()
    categories = sa.revenue_by_category(uid, start, end, category_id)
    expense_months = sa.monthly_expenses(uid, start, end)
    expenses_by_month = {row["month"]: row["expenses"] for row in expense_months}
    monthly_trend = sa.monthly_trend(uid, start, end, category_id)
    for row in monthly_trend:
        row["expenses"] = expenses_by_month.get(row["month"], 0)
    return jsonify({
        "kpis": sa.kpis(uid, start, end, category_id),
        "monthly_trend": monthly_trend,
        "revenue_by_category": categories,
        "profit_by_category": categories,
        "top_products": sa.top_products(uid, 10, start, end, category_id),
        "sales_by_region": sa.sales_by_region(uid, start, end, category_id),
        "top_customers": sa.customer_purchase_analysis(uid, 10, start, end, category_id),
        "insights": sa.insights(uid),
        "expenses": sa.expenses_summary(uid, start, end),
        "expenses_by_month": expense_months,
        "customer_growth": sa.customer_growth(uid, start, end),
        "order_performance": sa.order_performance(uid, start, end),
        "inventory_overview": sa.inventory_overview(uid, category_id),
    })


@app.get("/api/dashboard/transactions")
@login_required
def api_dashboard_transactions():
    try:
        start, end, category_id = _filters()
        page = max(1, int(request.args.get("page", "1")))
        per_page = min(100, max(1, int(request.args.get("per_page", "10"))))
    except ValueError as exc:
        return _error_response(f"Invalid dashboard filter: {exc}")

    q = (request.args.get("q") or "").strip()[:100]
    sort_options = {
        "date": "o.order_date",
        "order": "o.order_id",
        "customer": "c.full_name",
        "product": "MIN(p.product_name)",
        "amount": "SUM(oi.quantity * oi.selling_price)",
    }
    sort = sort_options.get(request.args.get("sort", "date"), "o.order_date")
    direction = "ASC" if request.args.get("direction") == "asc" else "DESC"
    where = ["o.user_id = ?", "o.status = 'Completed'", "p.user_id = o.user_id",
             "c.user_id = o.user_id"]
    params = [_uid()]
    if start:
        where.append("o.order_date >= ?")
        params.append(start)
    if end:
        where.append("o.order_date <= ?")
        params.append(end)
    if category_id:
        where.append("p.category_id = ?")
        params.append(category_id)
    if q:
        where.append("(CAST(o.order_id AS CHAR) LIKE ? OR c.full_name LIKE ? "
                     "OR p.product_name LIKE ?)")
        search = f"%{q}%"
        params.extend([search, search, search])

    joins = """FROM orders o
        JOIN customers c ON c.customer_id = o.customer_id
        JOIN order_items oi ON oi.order_id = o.order_id
        JOIN products p ON p.product_id = oi.product_id"""
    where_sql = " AND ".join(where)
    total = fetchone(
        f"SELECT COUNT(DISTINCT o.order_id) AS n {joins} WHERE {where_sql}", params)["n"]
    rows = fetchall(
        f"""SELECT o.order_id, o.order_date, o.status AS order_status,
                   o.payment_mode, c.full_name AS customer,
                   GROUP_CONCAT(DISTINCT p.product_name) AS product,
                   SUM(oi.quantity) AS quantity,
                   SUM(oi.quantity * oi.selling_price) AS amount
            {joins} WHERE {where_sql}
            GROUP BY o.order_id, o.order_date, o.status, o.payment_mode, c.full_name
            ORDER BY {sort} {direction}, o.order_id DESC
            LIMIT ? OFFSET ?""",
        params + [per_page, (page - 1) * per_page])
    for row in rows:
        row["amount"] = round(float(row["amount"]), 2)
    return jsonify({"rows": rows, "page": page, "per_page": per_page,
                    "total": int(total), "pages": (int(total) + per_page - 1) // per_page})


@app.get("/api/dashboard/orders/<int:order_id>")
@login_required
def api_dashboard_order_details(order_id):
    rows = fetchall(
        """SELECT o.order_id, o.order_date, o.status AS order_status,
                  o.payment_mode, c.full_name AS customer,
                  p.product_name AS product, oi.quantity, oi.selling_price,
                  (oi.quantity * oi.selling_price) AS amount,
                  (oi.quantity * oi.purchase_price) AS cost
           FROM orders o
           JOIN customers c ON c.customer_id = o.customer_id AND c.user_id = o.user_id
           JOIN order_items oi ON oi.order_id = o.order_id
           JOIN products p ON p.product_id = oi.product_id AND p.user_id = o.user_id
           WHERE o.order_id = ? AND o.user_id = ? ORDER BY p.product_name""",
        (order_id, _uid()))
    if not rows:
        abort(404)
    for row in rows:
        row["amount"] = round(float(row["amount"]), 2)
        row["cost"] = round(float(row["cost"]), 2)
    return jsonify({"order": rows[0], "items": rows,
                    "total": round(sum(row["amount"] for row in rows), 2)})


@app.get("/api/dashboard/search")
@login_required
def api_dashboard_search():
    q = (request.args.get("q") or "").strip()[:100]
    if len(q) < 2:
        return jsonify({"rows": []})
    like = f"%{q}%"
    products = fetchall(
        """SELECT product_id AS id, product_name AS title, category_name AS detail
           FROM products p JOIN categories c ON c.category_id = p.category_id
           WHERE p.user_id = ? AND p.is_active = 1 AND p.product_name LIKE ?
           ORDER BY p.product_name LIMIT 4""",
        (_uid(), like))
    customers = fetchall(
        """SELECT customer_id AS id, full_name AS title,
                  COALESCE(city, 'Customer profile') AS detail
           FROM customers WHERE user_id = ? AND full_name LIKE ?
           ORDER BY full_name LIMIT 4""",
        (_uid(), like))
    sales = sa.search_sales(_uid(), q, limit=20)
    seen_orders = set()
    order_results = []
    for row in sales:
        if row["order_id"] not in seen_orders:
            seen_orders.add(row["order_id"])
            order_results.append({
                "kind": "order", "id": row["order_id"], "title": f"Order #{row['order_id']}",
                "detail": f"{row['customer']} · {row['product']}",
            })
        if len(order_results) == 4:
            break
    results = (
        [{"kind": "product", **row, "detail": f"Product · {row['detail']}"} for row in products]
        + [{"kind": "customer", **row, "detail": f"Customer · {row['detail']}"} for row in customers]
        + order_results
    )
    return jsonify({"rows": results[:10]})


@app.get("/api/sales/series")
@login_required
def api_sales_series():
    period = request.args.get("period", "monthly")
    if period not in ("daily", "weekly", "monthly", "yearly"):
        return _error_response("period must be daily, weekly, monthly or yearly")
    try:
        start, end, category_id = _filters()
    except ValueError as exc:
        return _error_response(str(exc))
    return jsonify({"period": period,
                    "rows": sa.sales_series(_uid(), period, start, end, category_id)})


@app.get("/api/sales/product-summary")
@login_required
def api_sales_product_summary():
    try:
        start, end, category_id = _filters()
    except ValueError as exc:
        return _error_response(str(exc))
    where = ["o.status = 'Completed'", "o.user_id = ?"]
    params = [_uid()]
    if start:
        where.append("o.order_date >= ?"); params.append(start)
    if end:
        where.append("o.order_date <= ?"); params.append(end)
    if category_id:
        where.append("p.category_id = ?"); params.append(category_id)
    rows = fetchall(
        f"""SELECT p.product_name AS product, SUM(oi.quantity) AS units,
                   ROUND(SUM(oi.quantity * oi.selling_price), 2) AS revenue,
                   ROUND(SUM(oi.quantity * (oi.selling_price - oi.purchase_price)), 2) AS profit
            FROM order_items oi JOIN orders o ON o.order_id = oi.order_id
            JOIN products p ON p.product_id = oi.product_id AND p.user_id = o.user_id
            WHERE {' AND '.join(where)} GROUP BY p.product_name
            ORDER BY revenue DESC LIMIT 10""", params)
    return jsonify({"rows": rows})


@app.get("/api/sales/search")
@login_required
def api_sales_search():
    try:
        start, end, category_id = _filters()
    except ValueError as exc:
        return _error_response(str(exc))
    q = (request.args.get("q") or "").strip()
    rows = sa.search_sales(_uid(), q, start, end, category_id, limit=200)
    totals = {
        "revenue": round(sum(r["revenue"] for r in rows), 2),
        "profit": round(sum(r["profit"] for r in rows), 2),
        "rows": len(rows),
    }
    return jsonify({"rows": rows, "totals": totals})


# ----------------------------------------------------------------------
# API: products (CRUD, user-scoped)
# ----------------------------------------------------------------------
@app.get("/api/products")
@login_required
def api_products_list():
    category = request.args.get("category") or None
    where = ["user_id = ?", "is_active = 1"]
    params = [_uid()]
    if category:
        where.append("category_id = ?"); params.append(category)
    rows = fetchall(
        f"""SELECT p.*, c.category_name AS category
            FROM products p JOIN categories c ON c.category_id = p.category_id
            WHERE {' AND '.join(where)} ORDER BY p.product_name""", params)
    for r in rows:
        r["purchase_price"] = round(float(r["purchase_price"]), 2)
        r["selling_price"] = round(float(r["selling_price"]), 2)
    return jsonify({"rows": rows})


@app.post("/api/products")
@login_required
def api_products_create():
    data = request.get_json(silent=True) or request.form
    name = (data.get("product_name") or "").strip()
    product_id_code = (data.get("product_id_code") or "").strip() or None
    category_id = data.get("category_id")
    purchase_price = data.get("purchase_price")
    selling_price = data.get("selling_price")
    unit = (data.get("unit") or "pcs").strip()
    stock_qty = data.get("stock_qty", 0)
    min_stock = data.get("min_stock", 10)
    if not name or not category_id:
        return _error_response("Product name and category are required.")
    try:
        pid = execute(
            "INSERT INTO products (user_id, product_name, product_id_code, category_id,"
            " purchase_price, selling_price, unit) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (_uid(), name, product_id_code, int(category_id),
             float(purchase_price or 0), float(selling_price or 0), unit))
        execute(
            "INSERT INTO inventory (user_id, product_id, stock_qty, min_stock)"
            " VALUES (?, ?, ?, ?)",
            (_uid(), pid, int(stock_qty or 0), int(min_stock or 10)))
        return jsonify({"product_id": pid, "message": "Product added."}), 201
    except Exception as exc:
        return _error_response(str(exc))


@app.put("/api/products/<int:product_id>")
@login_required
def api_products_update(product_id):
    _owns("products", "product_id", product_id)
    data = request.get_json(silent=True) or request.form
    fields = []
    params = []
    for col in ("product_name", "product_id_code", "category_id", "unit"):
        if col in data and data.get(col) is not None:
            fields.append(f"{col} = ?"); params.append(data.get(col))
    for col in ("purchase_price", "selling_price", "stock_qty", "min_stock"):
        if col in data and data.get(col) is not None:
            fields.append(f"{col} = ?"); params.append(float(data.get(col)))
    if not fields:
        return _error_response("No fields to update.")
    params.append(product_id)
    execute(f"UPDATE products SET {', '.join(fields)} WHERE product_id = ?", tuple(params))
    if "stock_qty" in data or "min_stock" in data:
        execute(
            "UPDATE inventory SET stock_qty = COALESCE(?, stock_qty), min_stock = COALESCE(?, min_stock),"
            " last_updated = CURRENT_TIMESTAMP WHERE product_id = ?",
            (data.get("stock_qty"), data.get("min_stock"), product_id))
    return jsonify({"message": "Product updated."})


@app.delete("/api/products/<int:product_id>")
@login_required
def api_products_delete(product_id):
    _owns("products", "product_id", product_id)
    execute("UPDATE products SET is_active = 0 WHERE product_id = ?", (product_id,))
    return jsonify({"message": "Product archived."})


# ----------------------------------------------------------------------
# API: customers (CRUD, user-scoped)
# ----------------------------------------------------------------------
@app.get("/api/customers-list")
@login_required
def api_customers_list():
    rows = fetchall(
        "SELECT * FROM customers WHERE user_id = ? ORDER BY full_name", (_uid(),))
    return jsonify({"rows": rows})


@app.post("/api/customers")
@login_required
def api_customers_create():
    data = request.get_json(silent=True) or request.form
    name = (data.get("full_name") or "").strip()
    email = (data.get("email") or "").strip() or None
    phone = (data.get("phone") or "").strip() or None
    city = (data.get("city") or "").strip() or None
    region = (data.get("region") or "North").strip()
    registered_on = data.get("registered_on") or date.today().isoformat()
    if not name:
        return _error_response("Customer name is required.")
    cid = execute(
        "INSERT INTO customers (user_id, full_name, email, phone, city, region, registered_on)"
        " VALUES (?, ?, ?, ?, ?, ?, ?)",
        (_uid(), name, email, phone, city, region, registered_on))
    return jsonify({"customer_id": cid, "message": "Customer added."}), 201


@app.put("/api/customers/<int:customer_id>")
@login_required
def api_customers_update(customer_id):
    _owns("customers", "customer_id", customer_id)
    data = request.get_json(silent=True) or request.form
    fields = []
    params = []
    for col in ("full_name", "email", "phone", "city", "region", "registered_on"):
        if col in data and data.get(col) is not None:
            fields.append(f"{col} = ?"); params.append(data.get(col))
    if not fields:
        return _error_response("No fields to update.")
    params.append(customer_id)
    execute(f"UPDATE customers SET {', '.join(fields)} WHERE customer_id = ?", tuple(params))
    return jsonify({"message": "Customer updated."})


@app.delete("/api/customers/<int:customer_id>")
@login_required
def api_customers_delete(customer_id):
    _owns("customers", "customer_id", customer_id)
    execute("DELETE FROM customers WHERE customer_id = ?", (customer_id,))
    return jsonify({"message": "Customer deleted."})


# ----------------------------------------------------------------------
# API: sales (create orders)
# ----------------------------------------------------------------------
@app.post("/api/sales")
@login_required
def api_sales_create():
    data = request.get_json(silent=True) or {}
    customer_name = (data.get("customer_name") or "").strip()
    payment_mode = (data.get("payment_mode") or "Cash").strip()
    sale_date = data.get("sale_date") or date.today().isoformat()
    items = data.get("items") or []
    if not customer_name or not items:
        return _error_response("Customer name and at least one item are required.")
    try:
        datetime.strptime(sale_date, "%Y-%m-%d")
        prepared_items = []
        for item in items:
            product_id = int(item.get("product_id") or item.get("product"))
            quantity = int(item.get("quantity") or 0)
            selling_price = float(item.get("selling_price") or 0)
            product = fetchone(
                "SELECT purchase_price FROM products"
                " WHERE product_id = ? AND user_id = ? AND is_active = 1",
                (product_id, _uid()))
            if not product:
                return _error_response("A selected product is not available in this shop.")
            if quantity < 1 or selling_price < 0:
                return _error_response("Each item needs a positive quantity and a non-negative price.")
            prepared_items.append((product_id, quantity, selling_price,
                                   float(product["purchase_price"])))

        # Find or create the customer for this user
        cust = fetchone(
            "SELECT customer_id FROM customers WHERE user_id = ? AND full_name = ? LIMIT 1",
            (_uid(), customer_name))
        if not cust:
            cid = execute(
                "INSERT INTO customers (user_id, full_name, phone, city, region, registered_on)"
                " VALUES (?, ?, NULL, NULL, 'North', ?)",
                (_uid(), customer_name, sale_date))
        else:
            cid = cust["customer_id"]
        oid = execute(
            "INSERT INTO orders (user_id, customer_id, order_date, status, payment_mode)"
            " VALUES (?, ?, ?, 'Completed', ?)",
            (_uid(), cid, sale_date, payment_mode))
        for pid, qty, price, pur_price in prepared_items:
            execute(
                "INSERT INTO order_items (order_id, product_id, quantity,"
                " purchase_price, selling_price) VALUES (?, ?, ?, ?, ?)",
                (oid, pid, qty, pur_price, price))
        return jsonify({"order_id": oid, "message": "Sale recorded."}), 201
    except (TypeError, ValueError) as exc:
        return _error_response(f"Invalid sale data: {exc}")
    except Exception:
        app.logger.exception("Sale could not be recorded for user %s", _uid())
        return _error_response("The sale could not be recorded. Please review the details and try again.", 500)


# ----------------------------------------------------------------------
# API: inventory (CRUD, user-scoped)
# ----------------------------------------------------------------------
@app.get("/api/inventory")
@login_required
def api_inventory():
    rows = fetchall(
        """SELECT p.product_id, p.product_name, c.category_name AS category,
                  p.purchase_price, p.selling_price, i.stock_qty, i.min_stock, i.location,
                  COALESCE(sold.units, 0) AS units_sold
           FROM products p
           JOIN categories c ON c.category_id = p.category_id
           JOIN inventory i ON i.product_id = p.product_id AND i.user_id = p.user_id
           LEFT JOIN (
               SELECT oi.product_id, SUM(oi.quantity) AS units
               FROM order_items oi JOIN orders o ON o.order_id = oi.order_id
               WHERE o.status = 'Completed' AND o.user_id = ? GROUP BY oi.product_id
           ) sold ON sold.product_id = p.product_id
           WHERE p.user_id = ? ORDER BY p.product_name""",
        (_uid(), _uid()))
    for r in rows:
        r["purchase_price"] = round(float(r["purchase_price"]), 2)
        r["selling_price"] = round(float(r["selling_price"]), 2)
        r["stock_value"] = round(r["stock_qty"] * r["purchase_price"], 2)
        r["status"] = ("Out of Stock" if r["stock_qty"] == 0
                       else "Low Stock" if r["stock_qty"] <= r["min_stock"] else "In Stock")
    summary = {
        "total_products": len(rows),
        "in_stock": sum(1 for r in rows if r["status"] == "In Stock"),
        "low_stock": sum(1 for r in rows if r["status"] == "Low Stock"),
        "out_of_stock": sum(1 for r in rows if r["status"] == "Out of Stock"),
        "stock_value": round(sum(r["stock_value"] for r in rows), 2),
    }
    return jsonify({"rows": rows, "summary": summary})


@app.post("/api/inventory")
@login_required
def api_inventory_create():
    data = request.get_json(silent=True) or request.form
    product_id = data.get("product_id")
    stock_qty = data.get("stock_qty")
    min_stock = data.get("min_stock")
    location = (data.get("location") or "Main Store").strip()
    if not product_id or stock_qty is None:
        return _error_response("Product and stock quantity are required.")
    _owns("products", "product_id", product_id)
    row = fetchone("SELECT inventory_id FROM inventory WHERE product_id = ?", (product_id,))
    if row:
        execute(
            "UPDATE inventory SET stock_qty = ?, min_stock = ?, location = ?,"
            " last_updated = CURRENT_TIMESTAMP WHERE product_id = ?",
            (int(stock_qty), int(min_stock or 10), location, product_id))
    else:
        execute(
            "INSERT INTO inventory (user_id, product_id, stock_qty, min_stock, location)"
            " VALUES (?, ?, ?, ?, ?)",
            (_uid(), int(product_id), int(stock_qty), int(min_stock or 10), location))
    return jsonify({"product_id": int(product_id), "message": "Inventory updated."})


@app.post("/api/inventory/<int:product_id>/adjust")
@login_required
def api_inventory_adjust(product_id):
    _owns("inventory", "product_id", product_id)
    payload = request.get_json(silent=True) or {}
    delta = payload.get("delta")
    stock_qty = payload.get("stock_qty")
    if delta is None and stock_qty is None:
        return _error_response("Provide 'delta' or 'stock_qty'")
    row = fetchone("SELECT stock_qty FROM inventory WHERE product_id = ?", (product_id,))
    new_qty = row["stock_qty"] + int(delta) if delta is not None else int(stock_qty)
    if new_qty < 0:
        return _error_response("Stock cannot go below zero")
    execute("UPDATE inventory SET stock_qty = ?, last_updated = CURRENT_TIMESTAMP WHERE product_id = ?",
            (new_qty, product_id))
    return jsonify({"product_id": product_id, "stock_qty": new_qty})


# ----------------------------------------------------------------------
# API: expenses (CRUD, user-scoped)
# ----------------------------------------------------------------------
@app.get("/api/expenses")
@login_required
def api_expenses():
    start = request.args.get("start") or None
    end = request.args.get("end") or None
    where = ["user_id = ?"]
    params = [_uid()]
    if start:
        where.append("expense_date >= ?"); params.append(start)
    if end:
        where.append("expense_date <= ?"); params.append(end)
    rows = fetchall(
        f"SELECT * FROM expenses WHERE {' AND '.join(where)} ORDER BY expense_date DESC", params)
    for r in rows:
        r["amount"] = round(float(r["amount"]), 2)
    return jsonify({"rows": rows})


@app.post("/api/expenses")
@login_required
def api_expenses_create():
    data = request.get_json(silent=True) or request.form
    category = (data.get("expense_category") or "").strip()
    description = (data.get("description") or "").strip()
    amount = data.get("amount")
    expense_date = data.get("expense_date") or date.today().isoformat()
    if not category or not description or amount is None:
        return _error_response("Category, description and amount are required.")
    try:
        eid = execute(
            "INSERT INTO expenses (user_id, expense_category, description, amount, expense_date)"
            " VALUES (?, ?, ?, ?, ?)",
            (_uid(), category, description, float(amount), expense_date))
        return jsonify({"expense_id": eid, "message": "Expense added."}), 201
    except Exception as exc:
        return _error_response(str(exc))


@app.delete("/api/expenses/<int:expense_id>")
@login_required
def api_expenses_delete(expense_id):
    _owns("expenses", "expense_id", expense_id)
    execute("DELETE FROM expenses WHERE expense_id = ?", (expense_id,))
    return jsonify({"message": "Expense deleted."})


# ----------------------------------------------------------------------
# API: prediction / customers / assistant
# ----------------------------------------------------------------------
@app.get("/api/forecast")
@login_required
def api_forecast():
    refresh = request.args.get("refresh") == "1"
    today = date.today().isoformat()
    cache_key = f"{_uid()}_{today}"
    if not refresh and _forecast_cache.get("key") == cache_key and "data" in _forecast_cache:
        return jsonify(_forecast_cache["data"])
    data = run_forecast(_uid(), 30)
    _forecast_cache.update(key=cache_key, data=data)
    return jsonify(data)


@app.get("/api/customers")
@login_required
def api_customers_rfm():
    return jsonify(segments_summary(_uid()))


@app.post("/api/assistant")
@login_required
def api_assistant():
    payload = request.get_json(silent=True) or {}
    question = (payload.get("question") or "").strip()
    if not question:
        return _error_response("Question is required")
    if len(question) > 500:
        return _error_response("Question is too long (max 500 characters)")
    return jsonify(answer_question(_uid(), question))


# ----------------------------------------------------------------------
# exports: Excel / CSV / PDF (user-scoped)
# ----------------------------------------------------------------------
def _transactions(user_id, start=None, end=None, category_id=None, limit=10000):
    return sa.search_sales(user_id, "", start, end, category_id, limit=limit)


@app.get("/api/export/excel")
@login_required
def export_excel():
    from openpyxl import Workbook
    from openpyxl.styles import Font
    from openpyxl.utils import get_column_letter
    try:
        start, end, category_id = _filters()
    except ValueError as exc:
        return _error_response(str(exc))
    wb = Workbook()
    ws = wb.active
    ws.title = "Transactions"
    headers = ["Order Date", "Order ID", "Customer", "City", "Region", "Product",
               "Category", "Qty", "Purchase Price", "Selling Price", "Revenue", "Profit", "Payment"]
    ws.append(headers)
    for cell in ws[1]:
        cell.font = Font(bold=True)
    for r in _transactions(_uid(), start, end, category_id):
        ws.append([r["order_date"], r["order_id"], r["customer"], r["city"], r["region"],
                   r["product"], r["category"], r["quantity"], r["purchase_price"],
                   r["selling_price"], r["revenue"], r["profit"], r["payment_mode"]])
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    for col in range(1, len(headers) + 1):
        ws.column_dimensions[get_column_letter(col)].width = 14
    ws2 = wb.create_sheet("Monthly Summary")
    ws2.append(["Month", "Revenue", "Profit", "Orders"])
    for cell in ws2[1]:
        cell.font = Font(bold=True)
    for r in sa.monthly_trend(_uid(), start, end, category_id):
        ws2.append([r["month"], r["revenue"], r["profit"], r["orders"]])
    ws3 = wb.create_sheet("Category Summary")
    ws3.append(["Category", "Revenue", "Profit", "Units"])
    for cell in ws3[1]:
        cell.font = Font(bold=True)
    for r in sa.revenue_by_category(_uid()):
        ws3.append([r["category"], r["revenue"], r["profit"], r["units"]])
    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    stamp = date.today().isoformat()
    return send_file(buffer, as_attachment=True,
                     download_name=f"dukaaniq_sales_{stamp}.xlsx",
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


@app.get("/api/export/transactions.csv")
@login_required
def export_csv():
    import csv as csv_module
    try:
        start, end, category_id = _filters()
    except ValueError as exc:
        return _error_response(str(exc))
    rows = _transactions(_uid(), start, end, category_id)
    buffer = io.StringIO()
    writer = csv_module.writer(buffer)
    writer.writerow(["Order Date", "Order ID", "Customer", "City", "Region", "Product",
                     "Category", "Qty", "Purchase Price", "Selling Price", "Revenue", "Profit", "Payment"])
    for r in rows:
        writer.writerow([r["order_date"], r["order_id"], r["customer"], r["city"], r["region"],
                         r["product"], r["category"], r["quantity"], r["purchase_price"],
                         r["selling_price"], r["revenue"], r["profit"], r["payment_mode"]])
    stamp = date.today().isoformat()
    return send_file(io.BytesIO(buffer.getvalue().encode("utf-8")), as_attachment=True,
                     download_name=f"dukaaniq_transactions_{stamp}.csv", mimetype="text/csv")


def _build_pdf(title, subtitle, kpi_rows, table_title, headers, rows):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import (Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle)
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=36, rightMargin=36,
                            topMargin=36, bottomMargin=36)
    styles = getSampleStyleSheet()
    story = [Paragraph(f"DukaanIQ — {title}", styles["Title"]),
             Paragraph(subtitle, styles["Normal"]), Spacer(1, 14)]
    kpi_table = Table([[Paragraph(f"<b>{k}</b>", styles["Normal"]),
                        Paragraph(str(v), styles["Normal"])] for k, v in kpi_rows],
                      colWidths=[220, 260])
    kpi_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#10294b")),
        ("TEXTCOLOR", (0, 0), (0, -1), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
        ("ROWBACKGROUNDS", (1, 0), (1, -1), [colors.white, colors.HexColor("#eef2f7")]),
        ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(kpi_table)
    story.append(Spacer(1, 18))
    story.append(Paragraph(table_title, styles["Heading2"]))
    data = [headers] + [[str(c) for c in row] for row in rows]
    width = 523 / len(headers)
    table = Table(data, colWidths=[width] * len(headers), repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#10294b")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#eef2f7")]),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(table)
    story.append(Spacer(1, 16))
    story.append(Paragraph("Generated by DukaanIQ from live database data. Figures cover completed orders only.",
                           styles["Normal"]))
    doc.build(story)
    buffer.seek(0)
    return buffer


@app.get("/api/export/business-pdf")
@login_required
def export_business_pdf():
    k = sa.kpis(_uid(), _with_growth=False)
    kpi_rows = [
        ("Total Revenue", _inr(k["total_revenue"])),
        ("Total Profit", _inr(k["total_profit"])),
        ("Profit Margin", f"{k['profit_margin']}%"),
        ("Total Orders", str(k["total_orders"])),
        ("Total Customers", str(k["total_customers"])),
        ("Average Order Value", _inr(k["avg_order_value"])),
    ]
    rows = [[r["product"], r["category"], r["units"], _inr(r["revenue"]), _inr(r["profit"])]
            for r in sa.top_products(_uid(), 10)]
    buffer = _build_pdf("Business Performance Report",
                        f"Generated {datetime.now():%d %b %Y, %H:%M}",
                        kpi_rows, "Top 10 Products by Revenue",
                        ["Product", "Category", "Units", "Revenue", "Profit"], rows)
    return send_file(buffer, as_attachment=True,
                     download_name=f"dukaaniq_business_report_{date.today().isoformat()}.pdf",
                     mimetype="application/pdf")


@app.get("/api/export/monthly-pdf")
@login_required
def export_monthly_pdf():
    month = request.args.get("month") or ""
    try:
        datetime.strptime(month, "%Y-%m")
    except ValueError:
        return _error_response("Provide ?month=YYYY-MM")
    y, m = map(int, month.split("-"))
    start = date(y, m, 1)
    end = date(y + (1 if m == 12 else 0), 1 if m == 12 else m + 1, 1) - timedelta(days=1)
    k = sa.kpis(_uid(), start.isoformat(), end.isoformat(), _with_growth=False)
    kpi_rows = [
        ("Month", month),
        ("Total Revenue", _inr(k["total_revenue"])),
        ("Total Profit", _inr(k["total_profit"])),
        ("Profit Margin", f"{k['profit_margin']}%"),
        ("Total Orders", str(k["total_orders"])),
        ("Average Order Value", _inr(k["avg_order_value"])),
    ]
    rows = [[r["order_date"], r["product"], r["category"], r["quantity"],
             _inr(r["revenue"]), _inr(r["profit"])]
            for r in _transactions(_uid(), start.isoformat(), end.isoformat(), None, limit=5000)]
    buffer = _build_pdf(f"Monthly Performance Report — {month}",
                        f"Period {start} to {end} · Generated {datetime.now():%d %b %Y, %H:%M}",
                        kpi_rows, "Transactions in Period",
                        ["Date", "Product", "Category", "Qty", "Revenue", "Profit"], rows[:200])
    return send_file(buffer, as_attachment=True,
                     download_name=f"dukaaniq_monthly_{month}.pdf", mimetype="application/pdf")


@app.errorhandler(404)
def not_found(_exc):
    if request.path.startswith("/api/"):
        return jsonify({"error": "Not found"}), 404
    return redirect(url_for("login")) if not _logged_in() else ("Not found", 404)


@app.errorhandler(403)
def forbidden(_exc):
    if request.path.startswith("/api/"):
        return jsonify({"error": "Forbidden"}), 403
    return "Forbidden", 403


@app.errorhandler(500)
def server_error(_exc):
    app.logger.exception("Server error")
    if request.path.startswith("/api/"):
        return jsonify({"error": "Internal server error"}), 500
    return "Internal server error", 500


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="127.0.0.1", port=port, debug=os.environ.get("FLASK_DEBUG") == "1")
