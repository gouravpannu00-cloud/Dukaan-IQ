"""Central configuration for DukaanIQ.

All secrets come from environment variables — never hard-code credentials.
Set DUKANIQ_DB=mysql plus MYSQL_* variables to run against MySQL
(database/schema.sql + database/sample_data.sql must be applied first).
Otherwise the app uses a local SQLite database (instance/dukaaniq.db),
auto-created and seeded by database/db.py — same tables, same queries.
"""
import os

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # python-dotenv is optional; env vars still work
    pass

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

SECRET_KEY = os.environ.get("DUKANIQ_SECRET_KEY", "dev-only-change-me-in-production")

# --- Database ---------------------------------------------------------------
DB_MODE = os.environ.get("DUKANIQ_DB", "sqlite").lower()  # "sqlite" | "mysql"

MYSQL_CONFIG = {
    "host": os.environ.get("MYSQL_HOST", "127.0.0.1"),
    "port": int(os.environ.get("MYSQL_PORT", "3306")),
    "user": os.environ.get("MYSQL_USER", "root"),
    "password": os.environ.get("MYSQL_PASSWORD", ""),
    "database": os.environ.get("MYSQL_DATABASE", "dukaaniq_db"),
    "charset": "utf8mb4",
}

SQLITE_PATH = os.environ.get(
    "DUKANIQ_SQLITE_PATH", os.path.join(BASE_DIR, "instance", "dukaaniq.db")
)

# --- Demo admin (created on first seed if the users table is empty) ---------
ADMIN_NAME = os.environ.get("DUKANIQ_ADMIN_NAME", "Store Manager")
ADMIN_EMAIL = "".join(os.environ.get("DUKANIQ_ADMIN_EMAIL", "admin@dukaaniq.com").split()).lower()
ADMIN_PASSWORD = os.environ.get("DUKANIQ_ADMIN_PASSWORD", "admin123")
# On startup, repair the demo admin if its stored password no longer matches
# ADMIN_PASSWORD (e.g. DB copied from elsewhere, or password changed via
# Settings in a different environment). Set to "0" in production so a
# deliberate password change is never overwritten.
ENSURE_ADMIN_PASSWORD = os.environ.get("DUKANIQ_ENSURE_ADMIN_PASSWORD", "1").strip().lower() not in ("0", "false", "no", "off")

CSV_PATH = os.path.join(BASE_DIR, "dataset", "retail_sales.csv")
