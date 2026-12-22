"""Rule-based AI Business Assistant — scoped to a single user.

Matches the user's question to an analytical intent, runs parameterized SQL
filtered by user_id, and answers with real numbers plus a data table.
No external AI is configured; the assistant states this plainly.
"""
import re

from database.db import fetchall, fetchone
from python.sales_analysis import COMPLETED, kpis

MONTHS = {name: i + 1 for i, name in enumerate(
    ["january", "february", "march", "april", "may", "june",
     "july", "august", "september", "october", "november", "december"])}


def _inr(value):
    return f"Rs.{float(value):,.0f}"


def _latest_month(user_id):
    row = fetchone(
        "SELECT MAX(order_date) AS d FROM orders WHERE status = 'Completed' AND user_id = ?",
        (user_id,))
    return row["d"][:7] if row and row["d"] else None


def _month_range(month_yyyy_mm):
    y, m = month_yyyy_mm.split("-")
    start = f"{y}-{int(m):02d}-01"
    from datetime import date, timedelta
    end_year, end_month = int(y), int(m) + 1
    if end_month == 13:
        end_year, end_month = end_year + 1, 1
    return start, (date(end_year, end_month, 1) - timedelta(days=1)).isoformat()


def _period_kpis(user_id, month):
    start, end = _month_range(month)
    return kpis(user_id, start, end, _with_growth=False)


def _top_product(user_id):
    row = fetchone(
        f"""SELECT p.product_name, c.category_name, SUM(oi.quantity) units,
                   SUM(oi.quantity * oi.selling_price) revenue,
                   SUM(oi.quantity * (oi.selling_price - oi.purchase_price)) profit
            FROM order_items oi JOIN orders o ON o.order_id = oi.order_id
            JOIN products p ON p.product_id = oi.product_id AND p.user_id = o.user_id
            JOIN categories c ON c.category_id = p.category_id
            WHERE {COMPLETED} AND o.user_id = ?
            GROUP BY p.product_name, c.category_name ORDER BY revenue DESC LIMIT 1""",
        (user_id,))
    rows = fetchall(
        f"""SELECT p.product_name AS Product, c.category_name AS Category, SUM(oi.quantity) AS Units,
                   ROUND(SUM(oi.quantity * oi.selling_price), 2) AS Revenue,
                   ROUND(SUM(oi.quantity * (oi.selling_price - oi.purchase_price)), 2) AS Profit
            FROM order_items oi JOIN orders o ON o.order_id = oi.order_id
            JOIN products p ON p.product_id = oi.product_id AND p.user_id = o.user_id
            JOIN categories c ON c.category_id = p.category_id
            WHERE {COMPLETED} AND o.user_id = ?
            GROUP BY p.product_name, c.category_name ORDER BY revenue DESC LIMIT 5""",
        (user_id,))
    answer = (f"The highest-revenue product is **{row['product_name']}** ({row['category_name']}) "
              f"with {_inr(row['revenue'])} revenue from {row['units']} units sold "
              f"and {_inr(row['profit'])} profit.") if row else "No completed sales found yet."
    return {"answer": answer, "rows": rows or []}


def _profitable_category(user_id):
    rows = fetchall(
        f"""SELECT c.category_name AS Category,
                   ROUND(SUM(oi.quantity * oi.selling_price), 2) AS Revenue,
                   ROUND(SUM(oi.quantity * (oi.selling_price - oi.purchase_price)), 2) AS Profit,
                   ROUND(SUM(oi.quantity * (oi.selling_price - oi.purchase_price)) * 100.0 /
                         NULLIF(SUM(oi.quantity * oi.selling_price), 0), 1) AS `Margin %`
            FROM order_items oi JOIN orders o ON o.order_id = oi.order_id
            JOIN products p ON p.product_id = oi.product_id AND p.user_id = o.user_id
            JOIN categories c ON c.category_id = p.category_id
            WHERE {COMPLETED} AND o.user_id = ?
            GROUP BY c.category_name ORDER BY profit DESC""",
        (user_id,))
    if not rows:
        return {"answer": "No completed sales found yet.", "rows": []}
    top = rows[0]
    return {"answer": (f"**{top['Category']}** is the most profitable category with "
                       f"{_inr(top['Profit'])} profit ({top['Margin %']}% margin) on "
                       f"{_inr(top['Revenue'])} revenue."), "rows": rows}


def _monthly_revenue(user_id, question):
    latest = _latest_month(user_id)
    month = latest
    for name, num in MONTHS.items():
        if re.search(rf"\b{name[:3]}\w*\b", question):
            row = fetchone(
                "SELECT substr(order_date, 1, 7) AS m FROM orders WHERE user_id = ? "
                "AND substr(order_date, 6, 2) = ? ORDER BY order_date DESC LIMIT 1",
                (user_id, f"{num:02d}"))
            if row:
                month = row["m"]
            break
    k = _period_kpis(user_id, month)
    note = ""
    if month == latest:
        _, month_end = _month_range(month)
        row = fetchone("SELECT MAX(order_date) AS d FROM orders WHERE status = 'Completed' AND user_id = ?",
                       (user_id,))
        if row and row["d"] < month_end:
            note = f" (month to date, through {row['d']})"
    return {"answer": (f"Revenue in **{month}** was {_inr(k['total_revenue'])}{note} from "
                       f"{k['total_orders']} orders with {_inr(k['total_profit'])} profit "
                       f"({k['profit_margin']}% margin)."),
            "rows": [{"Month": month, "Revenue": k["total_revenue"], "Profit": k["total_profit"],
                      "Orders": k["total_orders"], "Customers": k["total_customers"],
                      "Avg Order Value": k["avg_order_value"]}]}


def _best_month(user_id):
    row = fetchone(
        f"""SELECT substr(o.order_date, 1, 7) AS m, SUM(oi.quantity * oi.selling_price) rev,
                   COUNT(DISTINCT o.order_id) ords
            FROM order_items oi JOIN orders o ON o.order_id = oi.order_id
            WHERE {COMPLETED} AND o.user_id = ? GROUP BY m ORDER BY rev DESC LIMIT 1""",
        (user_id,))
    rows = fetchall(
        f"""SELECT substr(o.order_date, 1, 7) AS Month,
                   ROUND(SUM(oi.quantity * oi.selling_price), 2) AS Revenue,
                   COUNT(DISTINCT o.order_id) AS Orders
            FROM order_items oi JOIN orders o ON o.order_id = oi.order_id
            WHERE {COMPLETED} AND o.user_id = ? GROUP BY Month ORDER BY Revenue DESC LIMIT 5""",
        (user_id,))
    if not row:
        return {"answer": "No completed sales found yet.", "rows": []}
    return {"answer": (f"The highest-sales month was **{row['m']}** with {_inr(row['rev'])} "
                       f"revenue across {row['ords']} orders."), "rows": rows or []}


def _low_sales(user_id):
    rows = fetchall(
        f"""SELECT p.product_name AS Product, c.category_name AS Category, SUM(oi.quantity) AS Units,
                   ROUND(SUM(oi.quantity * oi.selling_price), 2) AS Revenue
            FROM order_items oi JOIN orders o ON o.order_id = oi.order_id
            JOIN products p ON p.product_id = oi.product_id AND p.user_id = o.user_id
            JOIN categories c ON c.category_id = p.category_id
            WHERE {COMPLETED} AND o.user_id = ?
            GROUP BY p.product_name, c.category_name ORDER BY revenue ASC LIMIT 5""",
        (user_id,))
    if not rows:
        return {"answer": "No completed sales found yet.", "rows": []}
    names = ", ".join(f"{r['Product']} ({_inr(r['Revenue'])})" for r in rows[:3])
    return {"answer": (f"The weakest-selling products by revenue are: {names}. Consider "
                       f"promotions, bundling or reviewing purchase prices for these lines."),
            "rows": rows}


def _low_stock(user_id):
    rows = fetchall(
        """SELECT p.product_name AS Product, c.category_name AS Category, i.stock_qty AS Stock,
                  i.min_stock AS `Min Stock`
           FROM inventory i
           JOIN products p ON p.product_id = i.product_id AND p.user_id = i.user_id
           JOIN categories c ON c.category_id = p.category_id
           WHERE i.user_id = ? AND i.stock_qty <= i.min_stock ORDER BY i.stock_qty ASC""",
        (user_id,))
    if not rows:
        return {"answer": "No low-stock alerts — every product is above its minimum stock level.",
                "rows": []}
    out = sum(1 for r in rows if r["Stock"] == 0)
    return {"answer": (f"There are **{len(rows)}** products at or below minimum stock "
                       f"({out} completely out of stock). Reorder the items below first."),
            "rows": rows}


def _growth(user_id):
    latest = _latest_month(user_id)
    y, m = map(int, latest.split("-"))
    prev = f"{y - 1}-12" if m == 1 else f"{y}-{m - 1:02d}"
    cur, old = _period_kpis(user_id, latest), _period_kpis(user_id, prev)
    pct = round((cur["total_revenue"] - old["total_revenue"]) / old["total_revenue"] * 100, 1) \
        if old["total_revenue"] else 0.0
    return {"answer": (f"Comparing complete months: revenue moved from {_inr(old['total_revenue'])} "
                       f"in {prev} to {_inr(cur['total_revenue'])} in {latest} ({pct:+.1f}% "
                       f"month-on-month). Profit margin is {cur['profit_margin']}%."),
            "rows": [
                {"Month": prev, "Revenue": old["total_revenue"], "Profit": old["total_profit"],
                 "Orders": old["total_orders"]},
                {"Month": latest, "Revenue": cur["total_revenue"], "Profit": cur["total_profit"],
                 "Orders": cur["total_orders"]},
            ]}


def _forecast_answer(user_id):
    from python.sales_prediction import forecast as run_forecast
    result = run_forecast(user_id, 30)
    if result["status"] != "ok":
        return {"answer": result["message"], "rows": []}
    rows = result["forecast"][:7]
    return {"answer": (f"The forecasting model ({result['model']}) expects about "
                       f"{_inr(result['next_7_days_total'])} revenue over the next 7 days and "
                       f"{_inr(result['next_30_days_total'])} over the next 30 days. "
                       f"Hold-out accuracy: MAE {_inr(result['metrics']['mae'])}, R² "
                       f"{result['metrics']['r2']}. See the Sales Prediction page."),
            "rows": [{"Date": r["date"], "Predicted Revenue": r["predicted_revenue"]} for r in rows]}


def answer_question(user_id, question):
    q = " " + (question or "").lower().strip() + " "
    try:
        if any(w in q for w in ("low stock", "low in stock", "out of stock", "running out", "reorder")) \
                or ("stock" in q and "low" in q):
            result = _low_stock(user_id)
        elif "forecast" in q or "predict" in q or "next month" in q:
            result = _forecast_answer(user_id)
        elif "growth" in q or "trend" in q or ("compare" in q and "month" in q):
            result = _growth(user_id)
        elif ("highest revenue product" in q or "top product" in q
              or ("product" in q and "highest" in q) or "best-selling" in q or "best selling" in q):
            result = _top_product(user_id)
        elif "categor" in q and ("profit" in q or "highest" in q or "best" in q):
            result = _profitable_category(user_id)
        elif "low sales" in q or "weak" in q or "least" in q:
            result = _low_sales(user_id)
        elif "best month" in q or "highest sales month" in q or ("month" in q and "highest" in q):
            result = _best_month(user_id)
        elif "monthly revenue" in q or "this month" in q or "last month" in q \
                or any(m in q for m in MONTHS):
            result = _monthly_revenue(user_id, q)
        elif "average order" in q or "aov" in q:
            k = kpis(user_id, _with_growth=False)
            result = {
                "answer": (f"The average order value is **{_inr(k['avg_order_value'])}** "
                           f"({_inr(k['total_revenue'])} across {k['total_orders']} completed orders)."),
                "rows": [{"Total Revenue": k["total_revenue"],
                          "Orders": k["total_orders"],
                          "Avg Order Value": k["avg_order_value"]}],
            }
        elif "top customer" in q or "best customer" in q or "highest spend" in q:
            rows = fetchall(
                f"""SELECT c.full_name AS Customer, c.city AS City, COUNT(DISTINCT o.order_id) AS Orders,
                           ROUND(SUM(oi.quantity * oi.selling_price), 2) AS Spend
                    FROM orders o JOIN order_items oi ON oi.order_id = o.order_id
                    JOIN customers c ON c.customer_id = o.customer_id AND c.user_id = o.user_id
                    WHERE {COMPLETED} AND o.user_id = ?
                    GROUP BY c.full_name, c.city ORDER BY Spend DESC LIMIT 5""",
                (user_id,))
            result = {"answer": (f"Your top customer is **{rows[0]['Customer']}** ({rows[0]['City']}) "
                                  f"with {_inr(rows[0]['Spend'])} spent over {rows[0]['Orders']} orders. Top 5 below."),
                      "rows": rows}
        elif "region" in q:
            rows = fetchall(
                f"""SELECT c.region AS Region, ROUND(SUM(oi.quantity * oi.selling_price), 2) AS Revenue,
                           COUNT(DISTINCT o.order_id) AS Orders
                    FROM order_items oi JOIN orders o ON o.order_id = oi.order_id
                    JOIN customers c ON c.customer_id = o.customer_id AND c.user_id = o.user_id
                    WHERE {COMPLETED} AND o.user_id = ?
                    GROUP BY c.region ORDER BY Revenue DESC""",
                (user_id,))
            result = {"answer": f"The strongest region is **{rows[0]['Region']}** with {_inr(rows[0]['Revenue'])} revenue.",
                      "rows": rows}
        elif any(w in q for w in ("total revenue", "total profit", "how much", "summary",
                                  "overview", "margin", "profit")):
            k = kpis(user_id, _with_growth=False)
            result = {"answer": (f"Overall: revenue {_inr(k['total_revenue'])}, profit "
                                  f"{_inr(k['total_profit'])} ({k['profit_margin']}% margin) from "
                                  f"{k['total_orders']} completed orders by {k['total_customers']} "
                                  f"customers. Average order value {_inr(k['avg_order_value'])}."),
                      "rows": [{"Revenue": k["total_revenue"], "Profit": k["total_profit"],
                                "Orders": k["total_orders"], "Customers": k["total_customers"],
                                "Avg Order Value": k["avg_order_value"],
                                "Profit Margin %": k["profit_margin"]}]}
        else:
            k = kpis(user_id, _with_growth=False)
            totals = (f"Current totals: {_inr(k['total_revenue'])} revenue, "
                      f"{_inr(k['total_profit'])} profit, {k['total_orders']} orders.")
            result = {"answer": (
                "I answer from the live DukaanIQ database using rule-based analysis (no external AI is configured). "
                'Try: "Which product generates the highest revenue?", "Which category has the highest profit?", '
                '"What is the total monthly revenue?", "Which products have low sales?", "Which month has the '
                'highest sales?" or "What is the average order value?". ' + totals),
                "rows": []}
        result["question"] = question
        return result
    except Exception as exc:
        return {"question": question,
                "answer": f"I couldn't compute that from the database ({exc}). Please rephrase.",
                "rows": []}
