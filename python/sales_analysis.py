"""Sales analysis queries — all scoped to a single user (multi-tenant).

Every function requires ``user_id`` and appends ``AND user_id = ?`` (or the
equivalent join) so one shop owner can never read another owner's data.
"""
from datetime import date, timedelta

from database.db import fetchall, fetchone

COMPLETED = "o.status = 'Completed'"


def _base_where(user_id, start=None, end=None, category_id=None):
    where = [COMPLETED, "o.user_id = ?"]
    params = [user_id]
    if start:
        where.append("o.order_date >= ?")
        params.append(start)
    if end:
        where.append("o.order_date <= ?")
        params.append(end)
    if category_id:
        where.append("p.category_id = ?")
        params.append(category_id)
    return " AND ".join(where), params


def kpis(user_id, start=None, end=None, category_id=None, _with_growth=True):
    where, params = _base_where(user_id, start, end, category_id)
    row = fetchone(
        f"""SELECT COALESCE(SUM(oi.quantity * oi.selling_price), 0) AS revenue,
                   COALESCE(SUM(oi.quantity * (oi.selling_price - oi.purchase_price)), 0) AS profit,
                   COUNT(DISTINCT o.order_id) AS orders,
                   COUNT(DISTINCT o.customer_id) AS customers
            FROM order_items oi
            JOIN orders o ON o.order_id = oi.order_id
            JOIN products p ON p.product_id = oi.product_id AND p.user_id = o.user_id
            WHERE {where}""",
        params,
    )
    revenue, profit = float(row["revenue"] or 0), float(row["profit"] or 0)
    orders = int(row["orders"] or 0)
    expense_total = expenses_summary(user_id, start, end)["total"]
    net_profit = profit - expense_total
    customer_where = ["user_id = ?"]
    customer_params = [user_id]
    if start:
        customer_where.append("registered_on >= ?")
        customer_params.append(start)
    if end:
        customer_where.append("registered_on <= ?")
        customer_params.append(end)
    customer_count = fetchone(
        f"SELECT COUNT(*) AS n FROM customers WHERE {' AND '.join(customer_where)}",
        customer_params)
    product_where = ["user_id = ?", "is_active = 1"]
    product_params = [user_id]
    if category_id:
        product_where.append("category_id = ?")
        product_params.append(category_id)
    product_count = fetchone(
        f"SELECT COUNT(*) AS n FROM products WHERE {' AND '.join(product_where)}",
        product_params)
    prev = {"revenue": 0.0, "profit": 0.0, "net_profit": 0.0}
    if _with_growth and start and end:
        prev = _previous_period_kpis(user_id, start, end, category_id)
    return {
        "total_revenue": round(revenue, 2),
        "total_profit": round(profit, 2),
        "gross_profit": round(profit, 2),
        "total_expenses": round(expense_total, 2),
        "net_profit": round(net_profit, 2),
        "total_orders": orders,
        "total_customers": int((customer_count or {}).get("n", 0)),
        "total_products": int((product_count or {}).get("n", 0)),
        "avg_order_value": round(revenue / orders, 2) if orders else 0.0,
        "profit_margin": round(net_profit / revenue * 100, 2) if revenue else 0.0,
        "revenue_growth_pct": _pct_change(revenue, prev["revenue"]) if _with_growth else None,
        "profit_growth_pct": _pct_change(profit, prev["profit"]) if _with_growth else None,
        "net_profit_growth_pct": _pct_change(net_profit, prev["net_profit"]) if _with_growth else None,
    }


def _previous_period_kpis(user_id, start, end, category_id):
    if not (start and end):
        return {"revenue": 0.0, "profit": 0.0}
    s, e = date.fromisoformat(start), date.fromisoformat(end)
    span = (e - s).days + 1
    ps, pe = s - timedelta(days=span), s - timedelta(days=1)
    k = kpis(user_id, ps.isoformat(), pe.isoformat(), category_id, _with_growth=False)
    return {"revenue": k.get("total_revenue", 0), "profit": k.get("total_profit", 0),
            "net_profit": k.get("net_profit", 0)}


def _pct_change(current, previous):
    if not previous:
        return None
    return round((current - previous) / previous * 100, 2)


def monthly_trend(user_id, start=None, end=None, category_id=None):
    where, params = _base_where(user_id, start, end, category_id)
    rows = fetchall(
        f"""SELECT substr(o.order_date, 1, 7) AS month,
                   SUM(oi.quantity * oi.selling_price) AS revenue,
                   SUM(oi.quantity * (oi.selling_price - oi.purchase_price)) AS profit,
                   COUNT(DISTINCT o.order_id) AS orders
            FROM order_items oi JOIN orders o ON o.order_id = oi.order_id
            JOIN products p ON p.product_id = oi.product_id AND p.user_id = o.user_id
            WHERE {where} GROUP BY month ORDER BY month""",
        params,
    )
    return [{"month": r["month"], "revenue": round(float(r["revenue"]), 2),
             "profit": round(float(r["profit"]), 2), "orders": int(r["orders"])} for r in rows]


def revenue_by_category(user_id, start=None, end=None, category_id=None):
    where, params = _base_where(user_id, start, end, category_id)
    rows = fetchall(
        f"""SELECT c.category_name AS category,
                   SUM(oi.quantity * oi.selling_price) AS revenue,
                   SUM(oi.quantity * (oi.selling_price - oi.purchase_price)) AS profit,
                   SUM(oi.quantity) AS units
            FROM order_items oi JOIN orders o ON o.order_id = oi.order_id
            JOIN products p ON p.product_id = oi.product_id AND p.user_id = o.user_id
            JOIN categories c ON c.category_id = p.category_id
            WHERE {where} GROUP BY c.category_name ORDER BY revenue DESC""",
        params,
    )
    return [{"category": r["category"], "revenue": round(float(r["revenue"]), 2),
             "profit": round(float(r["profit"]), 2), "units": int(r["units"])} for r in rows]


def top_products(user_id, limit=10, start=None, end=None, category_id=None):
    where, params = _base_where(user_id, start, end, category_id)
    params.append(int(limit))
    rows = fetchall(
        f"""SELECT p.product_name AS product, c.category_name AS category,
                   SUM(oi.quantity) AS units,
                   SUM(oi.quantity * oi.selling_price) AS revenue,
                   SUM(oi.quantity * (oi.selling_price - oi.purchase_price)) AS profit
            FROM order_items oi JOIN orders o ON o.order_id = oi.order_id
            JOIN products p ON p.product_id = oi.product_id AND p.user_id = o.user_id
            JOIN categories c ON c.category_id = p.category_id
            WHERE {where} GROUP BY p.product_name, c.category_name
            ORDER BY revenue DESC LIMIT ?""",
        params,
    )
    return [{"product": r["product"], "category": r["category"], "units": int(r["units"]),
             "revenue": round(float(r["revenue"]), 2), "profit": round(float(r["profit"]), 2)}
            for r in rows]


def sales_by_region(user_id, start=None, end=None, category_id=None):
    where, params = _base_where(user_id, start, end, category_id)
    rows = fetchall(
        f"""SELECT c.region AS region, c.city AS city,
                   SUM(oi.quantity * oi.selling_price) AS revenue,
                   COUNT(DISTINCT o.order_id) AS orders
            FROM order_items oi JOIN orders o ON o.order_id = oi.order_id
            JOIN customers c ON c.customer_id = o.customer_id AND c.user_id = o.user_id
            JOIN products p ON p.product_id = oi.product_id AND p.user_id = o.user_id
            WHERE {where} GROUP BY c.region, c.city ORDER BY revenue DESC""",
        params,
    )
    by_region = {}
    for r in rows:
        slot = by_region.setdefault(r["region"], {"region": r["region"], "revenue": 0.0,
                                                   "orders": 0, "cities": []})
        slot["revenue"] += float(r["revenue"])
        slot["orders"] += int(r["orders"])
        slot["cities"].append({"city": r["city"], "revenue": round(float(r["revenue"]), 2)})
    return [{"region": v["region"], "revenue": round(v["revenue"], 2), "orders": v["orders"],
             "cities": v["cities"]} for v in sorted(by_region.values(), key=lambda x: -x["revenue"])]


def customer_purchase_analysis(user_id, limit=10, start=None, end=None, category_id=None):
    where, params = _base_where(user_id, start, end, category_id)
    params.append(int(limit))
    rows = fetchall(
        f"""SELECT c.full_name AS customer, c.city AS city, c.region AS region,
                   COUNT(DISTINCT o.order_id) AS orders,
                   SUM(oi.quantity * oi.selling_price) AS spent
            FROM orders o JOIN order_items oi ON oi.order_id = o.order_id
            JOIN customers c ON c.customer_id = o.customer_id AND c.user_id = o.user_id
            JOIN products p ON p.product_id = oi.product_id AND p.user_id = o.user_id
            WHERE {where} GROUP BY c.full_name, c.city, c.region
            ORDER BY spent DESC LIMIT ?""",
        params,
    )
    return [{"customer": r["customer"], "city": r["city"], "region": r["region"],
             "orders": int(r["orders"]), "spent": round(float(r["spent"]), 2)} for r in rows]


def sales_series(user_id, period="monthly", start=None, end=None, category_id=None):
    if period == "daily":
        bucket = "o.order_date"
    elif period == "weekly":
        bucket = "strftime('%Y-W%W', o.order_date)"
    elif period == "yearly":
        bucket = "substr(o.order_date, 1, 4)"
    else:
        bucket = "substr(o.order_date, 1, 7)"
    where, params = _base_where(user_id, start, end, category_id)
    sql = f"""SELECT {bucket} AS period,
                     SUM(oi.quantity * oi.selling_price) AS revenue,
                     SUM(oi.quantity * (oi.selling_price - oi.purchase_price)) AS profit,
                     COUNT(DISTINCT o.order_id) AS orders,
                     SUM(oi.quantity) AS units
              FROM order_items oi JOIN orders o ON o.order_id = oi.order_id
              JOIN products p ON p.product_id = oi.product_id AND p.user_id = o.user_id
              WHERE {where} GROUP BY period ORDER BY period"""
    try:
        rows = fetchall(sql, params)
    except Exception:
        if period == "weekly":
            sql = sql.replace("strftime('%Y-W%W', o.order_date)", "DATE_FORMAT(o.order_date, '%x-W%v')")
            rows = fetchall(sql, params)
        else:
            raise
    return [{"period": str(r["period"]), "revenue": round(float(r["revenue"]), 2),
             "profit": round(float(r["profit"]), 2), "orders": int(r["orders"]),
             "units": int(r["units"])} for r in rows]


def search_sales(user_id, q="", start=None, end=None, category_id=None, limit=200):
    where, params = _base_where(user_id, start, end, category_id)
    where_parts = [where] if isinstance(where, str) else list(where)
    if q:
        like = f"%{q}%"
        where_parts.append("(p.product_name LIKE ? OR c.full_name LIKE ? OR o.order_id LIKE ?)")
        params.extend([like, like, like])
    params.append(int(limit))
    where_sql = " AND ".join(where_parts)
    rows = fetchall(
        f"""SELECT o.order_id, o.order_date, c.full_name AS customer, c.city, c.region,
                   p.product_name AS product, cat.category_name AS category,
                   oi.quantity, oi.purchase_price, oi.selling_price,
                   (oi.quantity * oi.selling_price) AS revenue,
                   (oi.quantity * (oi.selling_price - oi.purchase_price)) AS profit,
                   o.payment_mode, o.status
            FROM order_items oi JOIN orders o ON o.order_id = oi.order_id
            JOIN customers c ON c.customer_id = o.customer_id AND c.user_id = o.user_id
            JOIN products p ON p.product_id = oi.product_id AND p.user_id = o.user_id
            JOIN categories cat ON cat.category_id = p.category_id
            WHERE {where_sql}
            ORDER BY o.order_date DESC, o.order_id DESC LIMIT ?""",
        params,
    )
    for r in rows:
        for key in ("purchase_price", "selling_price", "revenue", "profit"):
            r[key] = round(float(r[key]), 2)
    return rows


def expenses_summary(user_id, start=None, end=None):
    where = ["user_id = ?"]
    params = [user_id]
    if start:
        where.append("expense_date >= ?"); params.append(start)
    if end:
        where.append("expense_date <= ?"); params.append(end)
    row = fetchone(
        f"SELECT COALESCE(SUM(amount), 0) AS total FROM expenses WHERE {' AND '.join(where)}",
        params)
    by_cat = fetchall(
        f"SELECT expense_category, COALESCE(SUM(amount), 0) AS total FROM expenses "
        f"WHERE {' AND '.join(where)} GROUP BY expense_category ORDER BY total DESC",
        params)
    return {"total": round(float(row["total"] or 0), 2),
            "by_category": [{"category": r["expense_category"], "total": round(float(r["total"]), 2)}
                            for r in by_cat]}


def monthly_expenses(user_id, start=None, end=None):
    where = ["user_id = ?"]
    params = [user_id]
    if start:
        where.append("expense_date >= ?")
        params.append(start)
    if end:
        where.append("expense_date <= ?")
        params.append(end)
    rows = fetchall(
        f"""SELECT substr(expense_date, 1, 7) AS month, SUM(amount) AS expenses
            FROM expenses WHERE {' AND '.join(where)}
            GROUP BY month ORDER BY month""",
        params)
    return [{"month": r["month"], "expenses": round(float(r["expenses"]), 2)}
            for r in rows]


def customer_growth(user_id, start=None, end=None):
    where = ["user_id = ?"]
    params = [user_id]
    if start:
        where.append("registered_on >= ?")
        params.append(start)
    if end:
        where.append("registered_on <= ?")
        params.append(end)
    rows = fetchall(
        f"""SELECT substr(registered_on, 1, 7) AS month, COUNT(*) AS customers
            FROM customers WHERE {' AND '.join(where)}
            GROUP BY month ORDER BY month""",
        params)
    return [{"month": r["month"], "customers": int(r["customers"])}
            for r in rows]


def order_performance(user_id, start=None, end=None):
    where = ["user_id = ?"]
    params = [user_id]
    if start:
        where.append("order_date >= ?")
        params.append(start)
    if end:
        where.append("order_date <= ?")
        params.append(end)
    rows = fetchall(
        f"""SELECT substr(o.order_date, 1, 7) AS month,
                   COUNT(DISTINCT o.order_id) AS orders,
                   SUM(CASE WHEN o.status = 'Completed' THEN 1 ELSE 0 END) AS completed,
                   SUM(CASE WHEN o.status != 'Completed' THEN 1 ELSE 0 END) AS other
            FROM orders o WHERE {' AND '.join(where)}
            GROUP BY month ORDER BY month""",
        params)
    return [{"month": r["month"], "orders": int(r["orders"]),
             "completed": int(r["completed"] or 0), "other": int(r["other"] or 0)}
            for r in rows]


def inventory_overview(user_id, category_id=None):
    where = ["i.user_id = ?", "p.is_active = 1"]
    params = [user_id]
    if category_id:
        where.append("p.category_id = ?")
        params.append(category_id)
    rows = fetchall(
        """SELECT CASE WHEN i.stock_qty = 0 THEN 'Out of stock'
                       WHEN i.stock_qty <= i.min_stock THEN 'Low stock'
                       ELSE 'In stock' END AS status,
                  COUNT(*) AS products
           FROM inventory i JOIN products p
             ON p.product_id = i.product_id AND p.user_id = i.user_id
           WHERE """ + " AND ".join(where) + """
           GROUP BY status""",
        params)
    counts = {r["status"]: int(r["products"]) for r in rows}
    return [{"status": label, "products": counts.get(label, 0)}
            for label in ("In stock", "Low stock", "Out of stock")]


def insights(user_id):
    trend = monthly_trend(user_id)
    if not trend:
        return []
    cats = revenue_by_category(user_id)
    products = top_products(user_id, 1)
    bounds = fetchone(
        "SELECT MIN(order_date) AS lo, MAX(order_date) AS hi FROM orders WHERE user_id = ?",
        (user_id,))
    total_lines = fetchone(
        "SELECT COUNT(*) AS n FROM order_items oi JOIN orders o ON o.order_id = oi.order_id"
        " WHERE o.user_id = ? AND o.status = 'Completed'", (user_id,))
    low_stock = fetchone(
        """SELECT COUNT(*) AS n FROM inventory i JOIN products p
             ON p.product_id = i.product_id AND p.user_id = i.user_id
           WHERE i.user_id = ? AND p.is_active = 1 AND i.stock_qty <= i.min_stock""",
        (user_id,))
    best_month = max(trend, key=lambda r: r["revenue"])
    best_cat = max(cats, key=lambda r: r["profit"]) if cats else None
    top_product = products[0] if products else None
    last = trend[-1]["revenue"]
    prev = trend[-2]["revenue"] if len(trend) > 1 else trend[-1]["revenue"]
    growth = round((last - prev) / prev * 100, 1) if prev else 0.0
    return [
        {"label": "Highest-revenue month", "value": f"{best_month['month']} (Rs.{best_month['revenue']:,.0f})"},
        {"label": "Most profitable category", "value": str(best_cat["category"]) if best_cat else "—"},
        {"label": "Top revenue product", "value": str(top_product["product"]) if top_product else "—"},
        {"label": "Latest month vs previous", "value": f"{growth:+.1f}% revenue change"},
        {"label": "Days covered",
         "value": f"{bounds['lo']} to {bounds['hi']}" if bounds and bounds["lo"] else "—"},
        {"label": "Line items analysed",
         "value": f"{int((total_lines or {}).get('n', 0)):,}"},
        {"label": "Products needing restock",
         "value": f"{int((low_stock or {}).get('n', 0)):,}"},
    ]
