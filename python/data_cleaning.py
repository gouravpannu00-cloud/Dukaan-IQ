"""Data cleaning utilities (Pandas).

Used both as a runnable script (``python -m python.data_cleaning``) to
regenerate ``dataset/retail_sales.csv`` from the database and as a library
offering ``clean_dataframe`` for the analytics modules.
"""
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def clean_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Clean a raw retail-sales frame: types, duplicates, missing values."""
    df = df.copy()
    # exact + business-key duplicates
    df = df.drop_duplicates()
    # parse dates, drop rows with unusable keys, fill harmless gaps
    df["OrderDate"] = pd.to_datetime(df["OrderDate"], errors="coerce")
    df = df.dropna(subset=["OrderDate", "OrderID", "Product", "Category"])
    for col in ("City", "Region", "Customer", "PaymentMode"):
        if col in df:
            df[col] = df[col].fillna("Unknown").astype(str).str.strip()
    df["Status"] = df.get("Status", "Completed").fillna("Completed")
    numeric = ["Quantity", "PurchasePrice", "SellingPrice"]
    for col in numeric:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=numeric)
    df = df[df["Quantity"] > 0]
    df["Revenue"] = df["Quantity"] * df["SellingPrice"]
    df["Profit"] = df["Quantity"] * (df["SellingPrice"] - df["PurchasePrice"])
    df["ProfitMarginLine"] = (df["Profit"] / df["Revenue"].replace(0, pd.NA)).fillna(0)
    if "user_id" in df.columns:
        df["user_id"] = pd.to_numeric(df["user_id"], errors="coerce")
    return df.sort_values(["OrderDate", "OrderID"]).reset_index(drop=True)


def load_dataset(path=None) -> pd.DataFrame:
    import config

    path = path or config.CSV_PATH
    return clean_dataframe(pd.read_csv(path))


def main():
    from database import db

    db.init_db()
    df = load_dataset()
    print(f"Cleaned dataset: {len(df)} line items")
    print(f"Date range: {df['OrderDate'].min().date()} .. {df['OrderDate'].max().date()}")
    completed = df[df["Status"] == "Completed"]
    print(f"Completed revenue: Rs.{completed['Revenue'].sum():,.2f}")
    print(f"Completed profit:  Rs.{completed['Profit'].sum():,.2f}")
    print(df.groupby("Category")[["Revenue", "Profit"]].sum().round(2))


if __name__ == "__main__":
    main()
