# DukaanIQ — Project Documentation

## 1. Overview

DukaanIQ is a business-intelligence web platform for a retail store
("dukaan" = shop). It turns transactional data into KPIs, charts,
customer segments, inventory alerts, forecasts and exportable reports,
with a rule-based assistant that answers business questions from the
live database.

**Audience:** final-year project demonstration and data-analyst portfolio.
Everything visible in the UI is computed from real rows — there are no
hard-coded chart values and no fake AI claims.

## 2. Architecture

```
Browser (HTML/CSS/JS + Chart.js CDN)
   │  fetch /api/*  (JSON, session cookie)
Flask app.py ──auth──► users table (Werkzeug hash)
   ├── python/sales_analysis.py ──► SQL (parameterized) ──► Database
   ├── python/assistant.py (intent → SQL) ────────────────► Database
   ├── python/sales_prediction.py (sklearn) ──► sales_forecasts table
   ├── python/customer_segmentation.py (Pandas RFM)
   ├── python/data_cleaning.py (Pandas) ──► dataset/retail_sales.csv
   └── exports: openpyxl (Excel), csv, reportlab (PDF)
Database: MySQL (production) · SQLite (zero-setup demo) — one SQL codebase
```

Design choices worth defending in a viva:

- **One query layer, two engines.** `database/db.py` converts `?`
  placeholders to `%s` for PyMySQL, so identical business SQL runs on
  SQLite and MySQL. `database/schema.sql` is the canonical MySQL DDL.
- **Price snapshots.** `order_items` stores purchase/selling price *at
  sale time*, so historical profit stays correct even if catalogue
  prices change later.
- **Assistant honesty.** With no LLM API key configured, a keyword-intent
  engine over real SQL is more reliable (and auditable) than a canned
  chatbot. The UI and code state this plainly.
- **Forecast honesty.** Daily revenue is too noisy for a naive model
  (hold-out R² ≈ 0). Training on the 7-day rolling average with trend /
  weekday / month / lag features gives R² ≈ 0.35 on unseen days —
  modest, realistic, and reported with MAE/RMSE and limitations.

## 3. Database design (`dukaaniq_db`)

| Table | Purpose | Key relationships |
|---|---|---|
| `users` | Login accounts (hashed passwords) | — |
| `categories` | Product categories | 1 → `products` |
| `products` | Catalogue, purchase/selling price | → `categories`, 1 → `inventory` |
| `customers` | Buyers with city/region | 1 → `orders` |
| `orders` | Order header (date, status, payment) | → `customers`, 1 → `order_items` |
| `order_items` | Lines with price snapshots | → `orders`, → `products` |
| `inventory` | Stock qty + minimum level per product | → `products` (unique) |
| `sales_forecasts` | Latest model run (30 days + bounds) | — |

Indexes: `orders(order_date)`, `order_items(product_id)`,
`customers(region)`, product name/category. All FKs are
`ON UPDATE CASCADE`; deletes are restricted except inventory/order_items
cascade from their parents.

**Seed data** (`database/db.py`, deterministic RNG): 365 days ending
"today", ~1,900 orders with growth trend, weekend and Oct–Dec seasonal
uplift, 3% cancellations, 10% discounted lines, and customer lifecycles
(30 regular, 5 churned mid-year, 5 recent joiners) so every RFM segment
is populated. Two products start out-of-stock and four low-stock for the
alerts demo. `dataset/retail_sales.csv` is exported from the same rows
and is pivot-table/Excel-ready.

## 4. Module guide

- **`config.py`** — all settings from environment variables (`.env` supported).
- **`database/db.py`** — connection context manager, `fetchall/fetchone/execute`,
  SQLite DDL, seeding, CSV export.
- **`python/data_cleaning.py`** — runnable Pandas pipeline: dedupe, date
  parsing, missing-value handling, revenue/profit derivation.
- **`python/sales_analysis.py`** — KPIs (+previous-period growth),
  monthly trend, category/product/region/customer breakdowns,
  daily/weekly/monthly/yearly series, search, Pandas insights.
- **`python/sales_prediction.py`** — see §2; recursive 30-day forecast,
  hold-out evaluation, persists to `sales_forecasts`; graceful
  `insufficient_data` response below 60 days of history.
- **`python/customer_segmentation.py`** — RFM quintiles (R inverted) and
  rules: Champions (R/F/M ≥ 4, recency ≤ 45d), New (≤2 orders, ≤60d),
  At-Risk (≥5 orders, >90d inactive), Loyal (F ≥ 4, M ≥ 3, ≤90d),
  Lost (>150d), else Regular.
- **`python/assistant.py`** — intents: top product, profitable category,
  monthly revenue (incl. named months & month-to-date caveat),
  best month, low sellers, AOV, top customer, region, growth
  (complete months), low stock, forecast, totals; friendly fallback.
- **`app.py`** — routes/APIs below; Excel (3 sheets, autofilter),
  CSV, and ReportLab PDF exports.
- **`static/js/dashboard.js`** — KPI cards + 6 Chart.js charts, re-rendered
  on filter change; **`app.js`** — ₹ formatting (en-IN), fetch/401 handling.
- **`powerbi/POWER_BI_GUIDE.md`** — ODBC connection, relationships, DAX.

## 5. API reference (all require login; `401` JSON otherwise)

| Endpoint | Description |
|---|---|
| `GET /api/meta` | Categories + min/max order dates |
| `GET /api/kpis?start=&end=&category=` | KPI set with growth vs previous equal period |
| `GET /api/dashboard` | KPIs + trend/categories/top products/regions/customers/insights |
| `GET /api/sales/series?period=daily\|weekly\|monthly\|yearly` | Time-bucketed revenue/profit |
| `GET /api/sales/search?q=&start=&end=&category=` | Transaction search (max 200 rows + totals) |
| `GET /api/sales/product-summary` | Filtered top-10 products (SQL aggregation) |
| `GET /api/forecast[?refresh=1]` | Model metrics + 30-day forecast (daily cache) |
| `GET /api/customers` | RFM table + segment summary |
| `GET /api/inventory` | Stock rows with computed status + summary |
| `POST /api/inventory/{id}/adjust` | `{delta}` or `{stock_qty}` |
| `POST /api/assistant` | `{question}` → `{answer, rows}` |
| `GET /api/export/excel` / `transactions.csv` | XLSX / CSV exports (filter-aware) |
| `GET /api/export/business-pdf` | All-time PDF report |
| `GET /api/export/monthly-pdf?month=YYYY-MM` | Monthly PDF report |

Pages: `/login`, `/dashboard`, `/sales`, `/assistant`, `/prediction`,
`/customers`, `/inventory`, `/reports`, `/settings` (password change).

## 6. Security

Salted Werkzeug password hashes, signed session cookies (8 h),
parameterized SQL everywhere, validated inputs (dates, period enums,
password length, negative stock), credentials only via environment
variables, generic 500 handling. Demo credentials exist only because
the first-run seeder creates the account — change them immediately
in Settings or via `DUKANIQ_ADMIN_*`. On startup the seeder also
guarantees the configured admin exists with a verifying password
(case-insensitive email lookup; drifted hashes are repaired with a
console warning — disable with `DUKANIQ_ENSURE_ADMIN_PASSWORD=0`).
Login normalizes the email (all whitespace removed, lowercased) and
accepts a stripped-password retry, so copy-paste whitespace cannot
cause spurious "Invalid email or password" failures; empty submissions
return a distinct validation message (HTTP 400).

## 7. Verification performed

`test_e2e.py` (server must be running) asserts: login flow; all 9 pages
return 200; dashboard payload completeness; all four series periods;
forecast status + 30 rows; 40 RFM customers across 5 segments;
inventory counts and ± adjustment round-trip; 13 assistant questions
return substantive answers; Excel starts with `PK`, PDFs with `%PDF`;
anonymous API access returns 401. Analytics CLIs were also run
standalone (`data_cleaning` totals tie to SQL KPIs).

## 8. Limitations & future work

- Forecast ignores promotions, holidays, prices and stock-outs;
  natural extensions: holiday calendar features, Prophet/ARIMA ensemble,
  per-category forecasts.
- Assistant is intent-based (no free-form NLP/LLM). With an API key,
  the same SQL intents could be exposed as tools to an LLM.
- Inventory is a current-stock snapshot with manual adjustment; a
  purchase/stock-ledger workflow would add audit history.
- Single-user demo auth (no roles/permissions UI), SQLite demo mode.
- Power BI `.pbix` is intentionally not shipped; the guide rebuilds it.
