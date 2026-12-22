"""Sales forecasting with scikit-learn — scoped to a single user.

Daily shop revenue is noisy, so the model trains on the 7-day rolling
average of the *current user's* daily revenue. Hold-out metrics (last 20% of
days) are shown on the Prediction page. Forecasts are saved to
``sales_forecasts`` with the user's user_id.
"""
import os
import sys
from datetime import timedelta

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from database.db import execute, fetchall  # noqa: E402

MODEL_NAME = "LinearRegression on 7-day rolling revenue"


def daily_revenue(user_id):
    rows = fetchall(
        """SELECT o.order_date AS d, SUM(oi.quantity * oi.selling_price) AS rev
           FROM order_items oi JOIN orders o ON o.order_id = oi.order_id
           WHERE o.status = 'Completed' AND o.user_id = ?
           GROUP BY o.order_date ORDER BY o.order_date""",
        (user_id,))
    if not rows:
        return pd.Series(dtype=float)
    s = pd.Series({pd.Timestamp(r["d"]): float(r["rev"]) for r in rows}).sort_index()
    return s.asfreq("D").fillna(0.0)


def _feature_vector(series, pos, date):
    return np.array([
        pos, date.dayofweek, date.month,
        series.iloc[pos - 7],
        series.iloc[max(0, pos - 7):pos].mean(),
        series.iloc[max(0, pos - 28):pos].mean(),
    ], dtype=float)


def _fit(X, y):
    try:
        from sklearn.linear_model import LinearRegression
        return LinearRegression().fit(X, y), MODEL_NAME
    except ImportError:  # pragma: no cover
        Xd = np.column_stack([X, np.ones(len(X))])
        coef, *_ = np.linalg.lstsq(Xd, y, rcond=None)
        return ("numpy", coef), "NumPy least-squares fallback"


def _predict(model, X):
    if isinstance(model, tuple):
        return np.column_stack([X, np.ones(len(X))]) @ model[1]
    return model.predict(X)


def forecast(user_id, days=30):
    raw = daily_revenue(user_id)
    if len(raw) < 60:
        return {
            "status": "insufficient_data",
            "message": f"Only {len(raw)} days of sales history — at least 60 are needed to train the model.",
            "history": [{"date": str(d.date()), "revenue": round(float(v), 2)} for d, v in raw.items()],
            "rolling": [], "forecast": [], "metrics": {},
        }

    smooth = raw.rolling(7).mean().dropna()
    positions = list(range(28, len(smooth)))
    X = np.array([_feature_vector(smooth, p, smooth.index[p]) for p in positions])
    y = smooth.iloc[28:].to_numpy()
    split = int(len(X) * 0.8)

    model, model_name = _fit(X[:split], y[:split])
    preds = _predict(model, X[split:])
    actual = y[split:]
    mae = float(np.mean(np.abs(actual - preds)))
    rmse = float(np.sqrt(np.mean((actual - preds) ** 2)))
    ss_tot = float(np.sum((actual - actual.mean()) ** 2))
    r2 = 1 - float(np.sum((actual - preds) ** 2)) / ss_tot if ss_tot else 0.0

    model, model_name = _fit(X, y)
    extended = smooth.copy()
    future = []
    for _ in range(days):
        pos = len(extended)
        nxt = extended.index[-1] + timedelta(days=1)
        value = float(_predict(model, _feature_vector(extended, pos, nxt).reshape(1, -1))[0])
        value = max(value, 0.0)
        extended.loc[nxt] = value
        future.append({
            "date": str(nxt.date()), "predicted_revenue": round(value, 2),
            "lower_bound": round(max(value - 1.96 * rmse, 0.0), 2),
            "upper_bound": round(value + 1.96 * rmse, 2),
        })

    execute("DELETE FROM sales_forecasts WHERE user_id = ?", (user_id,))
    for f in future:
        execute(
            "INSERT INTO sales_forecasts (user_id, forecast_date, predicted_revenue,"
            " lower_bound, upper_bound, model_name) VALUES (?, ?, ?, ?, ?, ?)",
            (user_id, f["date"], f["predicted_revenue"], f["lower_bound"],
             f["upper_bound"], model_name))

    tail_raw, tail_smooth = raw.tail(90), smooth.tail(90)
    return {
        "status": "ok",
        "model": model_name,
        "metrics": {"mae": round(mae, 2), "rmse": round(rmse, 2), "r2": round(r2, 3),
                    "train_days": int(split), "test_days": int(len(actual))},
        "history": [{"date": str(d.date()), "revenue": round(float(v), 2)} for d, v in tail_raw.items()],
        "rolling": [{"date": str(d.date()), "revenue": round(float(v), 2)} for d, v in tail_smooth.items()],
        "forecast": future,
        "next_7_days_total": round(sum(f["predicted_revenue"] for f in future[:7]), 2),
        "next_30_days_total": round(sum(f["predicted_revenue"] for f in future), 2),
        "limitations": ("Trained on 7-day rolling-average revenue. Assumes recent trend and weekly "
                        "seasonality persist; promotions, price changes, stock-outs and holidays "
                        "are not modelled."),
    }
