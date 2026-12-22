# DukaanIQ Power BI Setup Guide

This guide uses DukaanIQ's existing MySQL schema (`dukaaniq_db`). The Power BI report is a separate client: importing data does not automatically inherit the web app's session or shop permissions.

## 1. Prerequisites and MySQL connection

- Install Power BI Desktop for Windows.
- Install the supported 64-bit MySQL connector/ODBC driver compatible with your Power BI Desktop version.
- Ensure MySQL is running, the database `dukaaniq_db` exists, and the workstation can reach the configured host/port (default MySQL port: `3306`).
- Use a dedicated, least-privilege **read-only** MySQL account. Use TLS and a private network/VPN for remote connections. Do not use the MySQL root account or embed passwords in a PBIX file.

In Power BI Desktop:

1. Open Power BI Desktop.
2. Select **Home → Get data**.
3. Choose **MySQL database** (or the approved MySQL ODBC source if required by the installed connector).
4. Enter the MySQL server host and port, for example `127.0.0.1:3306`.
5. Enter database name `dukaaniq_db`.
6. Authenticate with the approved read-only credentials.
7. Select only the shop-scoped tables or views the report needs.
8. Use **Transform Data** to review data types and relationships, then select **Load**.

Depending on the Power BI and connector versions, a MySQL connector or ODBC driver may be required. Match its bitness to Power BI Desktop and restart Desktop after installing it.

## 2. Tables and data model

| Table | Use | Tenant key / important columns |
|---|---|---|
| `users` | Shop owner identity | `user_id`, `email` (do not import `password_hash`) |
| `shops` | Shop profile | `shop_id`, `user_id`, `shop_name` |
| `products` | Product and price catalog | `product_id`, `user_id`, `category_id`, `purchase_price`, `selling_price` |
| `customers` | Customer profiles | `customer_id`, `user_id`, `registered_on` |
| `orders` | Sales header and date/status | `order_id`, `user_id`, `customer_id`, `order_date`, `status`, `payment_mode` |
| `order_items` | Product/quantity/price snapshots | `order_item_id`, `order_id`, `product_id`, `quantity`, `purchase_price`, `selling_price` |
| `inventory` | Current stock levels | `product_id`, `user_id`, `stock_qty`, `min_stock` |
| `expenses` | Operating expenses | `user_id`, `expense_category`, `amount`, `expense_date` |

Suggested relationships (one-to-many, single-direction filtering where possible):

- `users[user_id]` → `shops[user_id]`, `products[user_id]`, `customers[user_id]`, `orders[user_id]`, `inventory[user_id]`, and `expenses[user_id]`.
- `customers[customer_id]` → `orders[customer_id]`.
- `orders[order_id]` → `order_items[order_id]`.
- `products[product_id]` → `order_items[product_id]` and `inventory[product_id]`.
- The existing MySQL `categories` lookup can relate to `products[category_id]`.

Avoid ambiguous bidirectional relationships. Add a calendar table and relate its date to `orders[order_date]`; use a second/inactive date relationship or a separate date role for `expenses[expense_date]`.

### Shop privacy and shared reports

**Never import every shop's private records into an unsecured report or treat a shop slicer as access control.** The safest design is a separate read-only MySQL account and shop-filtered database/view or dataset for each shop. If using a shared Power BI semantic model, establish and verify a trusted identity-to-`user_id` mapping, configure row-level security so it propagates to every tenant-owned fact, and test with each role using **View as**. Restrict Build, export, and workspace permissions. DukaanIQ login does not authenticate a Power BI viewer.

## 3. DAX measures

Create each measure from **Modeling → New measure**. The expressions use the schema's actual column names and count completed sales only.

```DAX
Total Revenue =
CALCULATE(
    SUMX(order_items, order_items[quantity] * order_items[selling_price]),
    orders[status] = "Completed"
)

Total Profit =
CALCULATE(
    SUMX(
        order_items,
        order_items[quantity] * (order_items[selling_price] - order_items[purchase_price])
    ),
    orders[status] = "Completed"
)

Total Expenses =
SUM(expenses[amount])

Net Profit =
[Total Profit] - [Total Expenses]

Total Orders =
CALCULATE(
    DISTINCTCOUNT(orders[order_id]),
    orders[status] = "Completed"
)

Total Customers =
CALCULATE(
    DISTINCTCOUNT(orders[customer_id]),
    orders[status] = "Completed"
)

Average Order Value =
DIVIDE([Total Revenue], [Total Orders], 0)

Profit Margin =
DIVIDE([Net Profit], [Total Revenue], 0)
```

`Total Profit` is gross profit: revenue less the purchase cost recorded on each order line. `Net Profit` then subtracts business expenses. Format monetary measures as currency and `Profit Margin` as a percentage. `DIVIDE` safely returns zero when its denominator is zero. Keep a tenant-scoped dataset/RLS role in place for every measure.

## 4. Dashboard tutorial

- **KPI cards:** Total Revenue, Total Profit, Total Expenses, Net Profit, Total Orders, Total Customers, Average Order Value, and Profit Margin.
- **Monthly sales line chart:** Calendar month on the X-axis; Total Revenue and Total Profit as values.
- **Category sales bar chart:** `categories[category_name]` and Total Revenue, sorted by revenue.
- **Profit analysis:** Compare gross profit, expenses, and net profit by month/category without subtracting COGS twice.
- **Customer analysis:** Use registration dates and completed-order customer counts with a clear date context.
- **Inventory analysis:** Show `products[product_name]`, `inventory[stock_qty]` and `inventory[min_stock]`; highlight out-of-stock and low-stock values.
- **Date slicers:** Use calendar date/month/year and ensure order and expense date relationships behave as intended.
- **Interactive filters:** Add category and authorized-shop filters, then verify every visual interaction and RLS role.

## 5. Preview

The in-app guide includes an illustrative layout preview. It is a design sketch only: it is not connected to the database and contains no business results.

## 6. Help and troubleshooting

- **Connector/driver missing:** Install the supported 64-bit connector/ODBC driver matching Power BI Desktop, then restart Desktop.
- **Connection refused / timeout:** Check that MySQL is running, the host and port are correct, and firewall/VPN rules allow the trusted client.
- **Access denied:** Check the dedicated account's grants for only the approved database/views; do not broaden access to resolve an error.
- **TLS/SSL error:** Configure TLS settings to match the server and verify the certificate/network path with your administrator.
- **Wrong totals:** Check relationship cardinality, duplicate filter paths, completed-order status, price snapshots, and that expenses are not deducted twice.
- **Date values appear as text:** Set `order_date`, `expense_date`, and `registered_on` to Date types; check the Power Query locale.
- **Refresh:** In Desktop, choose **Home → Refresh**. For scheduled service refresh, configure a gateway with the same secured source and credentials, then test refresh after publishing.
- **Report design:** Use consistent units/currency, clear date context, restrained colors, readable contrast, descriptive titles, and a visible refresh timestamp. Do not expose customer contact details unnecessarily.
