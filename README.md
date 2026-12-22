# DukaanIQ — AI-Powered Business Intelligence & Retail Analytics Platform

A complete, working web application that helps a small/medium retail store
understand **sales, profit, customers, inventory and future performance**
from one database. Built with Flask + Pandas + scikit-learn, Chart.js,
and MySQL (with a zero-setup SQLite demo mode).

![stack](https://img.shields.io/badge/Python-Flask-blue) ![db](https://img.shields.io/badge/MySQL%20%7C%20SQLite-green)

## Features

| Module | What it does |
|---|---|
| **Dashboard** | 8 live KPIs (revenue, profit, orders, customers, AOV, products, margin, growth vs previous period) + 6 interactive charts, date/category filters |
| **Sales Analytics** | Daily/weekly/monthly/yearly series, period comparison table, top products, full-text transaction search |
| **AI Business Assistant** | Rule-based analytical assistant answering business questions from **live SQL** (no external AI configured — it says so). Try: *"Which category has the highest profit?"* |
| **Sales Prediction** | scikit-learn forecast of the next 7/30 days with confidence band, MAE/RMSE/R², saved to `sales_forecasts` |
| **Customer Analytics** | RFM segmentation: Champions, Loyal, New, At-Risk, Lost, Regular |
| **Inventory** | Stock levels, low/out-of-stock alerts, ± stock adjustment |
| **Reports & Export** | Excel workbook (3 sheets), CSV, business PDF report, monthly PDF report |
| **Settings** | Profile, database/system info, change password |

## Quick start (Windows 11, zero setup)

```powershell
cd C:\Users\hp\Desktop\DukaanIQ
python -m pip install -r requirements.txt
python app.py
```

Open <http://127.0.0.1:5000> and sign in with the demo account:

| Email | Password |
|---|---|
| `admin@dukaaniq.com` | `admin123` |

On first run the app creates `instance/dukaaniq.db`, seeds a realistic
year of retail data (~1,900 orders, 27 products, 40 customers), writes
`dataset/retail_sales.csv`, and creates the admin user above
(also shown on the login page). Change the password in **Settings**,
or override with environment variables (below).

## Running on MySQL (production mode)

The application SQL is identical for both engines. To use MySQL:

```powershell
mysql -u root -p < database\schema.sql
mysql -u root -p dukaaniq_db < database\sample_data.sql
python -m database.seed
$env:DUKANIQ_DB = "mysql"
$env:MYSQL_HOST = "127.0.0.1"; $env:MYSQL_USER = "root"; $env:MYSQL_PASSWORD = "your-password"
python app.py
```

`database/schema.sql` defines `dukaaniq_db` with the 7 required tables
(`customers`, `products`, `categories`, `orders`, `order_items`,
`inventory`, `sales_forecasts`) plus `users` for login — primary/foreign
keys, indexes, InnoDB. `sample_data.sql` loads the catalogue/customers;
`python -m database.seed` adds the generated orders and the admin user.

## Configuration (environment variables)

Copy `.env.example` to `.env` (loaded automatically via `python-dotenv`
when present) or set variables in your shell. See `config.py` for defaults.

| Variable | Default | Purpose |
|---|---|---|
| `DUKANIQ_SECRET_KEY` | dev placeholder | Flask session signing — **set a real value in production** |
| `DUKANIQ_DB` | `sqlite` | `mysql` to use MySQL |
| `MYSQL_HOST/PORT/USER/PASSWORD/DATABASE` | `127.0.0.1:3306/root//dukaaniq_db` | MySQL connection |
| `DUKANIQ_ADMIN_EMAIL/PASSWORD/NAME` | `admin@dukaaniq.com`/`admin123` | First admin account |
| `DUKANIQ_ENSURE_ADMIN_PASSWORD` | `1` | Repair demo-admin hash on startup if it drifted from `DUKANIQ_ADMIN_PASSWORD`; set `0` in production |
| `PORT` | `5000` | Server port |

## Project structure

```
DukaanIQ/
├── app.py                  # Flask routes, auth, JSON APIs, exports (Excel/PDF/CSV)
├── config.py               # Environment-based configuration
├── requirements.txt
├── database/
│   ├── schema.sql          # MySQL DDL (dukaaniq_db)
│   ├── sample_data.sql     # MySQL static seed (categories/products/customers/inventory)
│   ├── db.py               # DB layer (SQLite/MySQL), deterministic seeder, CSV export
│   └── seed.py             # python -m database.seed
├── dataset/retail_sales.csv   # Pivot-ready export (auto-generated)
├── python/
│   ├── data_cleaning.py    # Pandas cleaning pipeline (runnable)
│   ├── sales_analysis.py   # KPIs, trends, breakdowns, search, insights
│   ├── sales_prediction.py # scikit-learn forecasting (7-day rolling revenue)
│   ├── customer_segmentation.py  # RFM segmentation
│   └── assistant.py        # Rule-based AI assistant (intent → SQL)
├── templates/              # login, dashboard, sales, assistant, prediction,
│                           # customers, inventory, reports, settings (+ base layout)
├── static/css/style.css    # Dark-navy professional theme
├── static/js/              # app.js helpers + dashboard.js charts
├── powerbi/POWER_BI_GUIDE.md
└── documentation/PROJECT_DOCUMENTATION.md
```

## Analytics notes (honesty over hype)

- **Assistant:** no external LLM is configured, so the assistant is a
  transparent rule-based system: keyword intent → parameterized SQL →
  real numbers with a supporting table. Unknown questions get a helpful
  refusal listing what it *can* answer.
- **Forecasting:** daily revenue is noisy, so the model trains on the
  **7-day rolling average** with features [trend, weekday, month, lag-7,
  rolling-7, rolling-28]. Hold-out metrics (last 20% of days) are shown
  on the Prediction page. Promotions/holidays are *not* modelled —
  the limitations are stated in the UI.
- **RFM:** quintile scores + documented business rules.
- Revenue/profit always use **completed orders** and sale-time price snapshots.

## Power BI

Connect Power BI Desktop to the same MySQL database and rebuild the
dashboard with DAX — full steps, relationships and measures in
[`powerbi/POWER_BI_GUIDE.md`](powerbi/POWER_BI_GUIDE.md).
(No `.pbix` is shipped, and none is claimed.)

## Security

- Passwords hashed with Werkzeug (salted); login required for every page/API;
  sessions are signed cookies with an 8-hour lifetime.
- **All SQL is parameterized**; credentials come from environment variables.
- Input validation on dates, quantities and passwords; generic error pages.

## Testing

```powershell
python app.py            # in one terminal
python test_auth.py      # auth suite: login/logout/session/validation cases
python test_e2e.py       # end-to-end API checks (expects server on :5000)
```

The e2e script covers login, every page, KPIs, all four sales series,
forecast, RFM, inventory adjust, 13 assistant questions, Excel/CSV/PDF
exports (file magic bytes), and unauthenticated-access rejection.
Analytics modules also run standalone:
`python -m python.data_cleaning`, `python -m python.sales_prediction`,
`python -m python.customer_segmentation`.

## Documentation

See [`documentation/PROJECT_DOCUMENTATION.md`](documentation/PROJECT_DOCUMENTATION.md)
for architecture, database design, API reference and viva talking points.
