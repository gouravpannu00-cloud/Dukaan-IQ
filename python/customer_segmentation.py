"""Customer segmentation using RFM analysis — scoped to a single user."""
import os
import sys
from datetime import date

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def rfm_dataframe(user_id):
    from database.db import fetchall
    rows = fetchall(
        """SELECT c.customer_id, c.full_name, c.city, c.region,
                  MAX(o.order_date) AS last_date,
                  COUNT(DISTINCT o.order_id) AS frequency,
                  SUM(oi.quantity * oi.selling_price) AS monetary
           FROM customers c
           JOIN orders o ON o.customer_id = c.customer_id AND o.user_id = c.user_id AND o.status = 'Completed'
           JOIN order_items oi ON oi.order_id = o.order_id
           WHERE c.user_id = ?
           GROUP BY c.customer_id, c.full_name, c.city, c.region""",
        (user_id,))
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows)
    df["last_date"] = pd.to_datetime(df["last_date"])
    reference = df["last_date"].max()
    df["recency"] = (reference - df["last_date"]).dt.days
    df["frequency"] = df["frequency"].astype(int)
    df["monetary"] = df["monetary"].astype(float).round(2)
    df["avg_purchase_value"] = (df["monetary"] / df["frequency"]).round(2)
    df["last_purchase"] = df["last_date"].dt.strftime("%Y-%m-%d")

    def quintile(series, invert=False):
        try:
            scores = pd.qcut(series.rank(method="first"), 5, labels=[1, 2, 3, 4, 5]).astype(int)
        except ValueError:
            scores = pd.Series([3] * len(series), index=series.index)
        return 6 - scores if invert else scores

    df["R"] = quintile(df["recency"], invert=True)
    df["F"] = quintile(df["frequency"])
    df["M"] = quintile(df["monetary"])
    df["rfm_score"] = df["R"].astype(str) + df["F"].astype(str) + df["M"].astype(str)

    def segment(r):
        if r["R"] >= 4 and r["F"] >= 4 and r["M"] >= 4 and r["recency"] <= 45:
            return "Champions"
        if r["frequency"] <= 2 and r["recency"] <= 60:
            return "New"
        if r["frequency"] >= 5 and r["recency"] > 90:
            return "At-Risk"
        if r["F"] >= 4 and r["M"] >= 3 and r["recency"] <= 90:
            return "Loyal"
        if r["recency"] > 150:
            return "Lost"
        return "Regular"

    df["segment"] = df.apply(segment, axis=1)
    return df


def segments_summary(user_id):
    df = rfm_dataframe(user_id)
    if df.empty:
        return {"customers": [], "summary": [], "reference_date": str(date.today())}
    summary = (
        df.groupby("segment")
        .agg(customers=("customer_id", "count"), revenue=("monetary", "sum"),
             avg_spend=("monetary", "mean"))
        .reset_index()
        .sort_values("revenue", ascending=False))
    cols = ["customer_id", "full_name", "city", "region", "recency", "frequency",
            "monetary", "avg_purchase_value", "last_purchase", "R", "F", "M",
            "rfm_score", "segment"]
    return {
        "reference_date": str(df["last_date"].max().date()),
        "customers": df.sort_values("monetary", ascending=False)[cols].to_dict("records"),
        "summary": [{"segment": r["segment"], "customers": int(r["customers"]),
                     "revenue": round(float(r["revenue"]), 2),
                     "avg_spend": round(float(r["avg_spend"]), 2)}
                    for r in summary.to_dict("records")],
    }
