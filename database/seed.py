"""Database connection helpers re-exported for convenience."""
from database.db import get_conn, init_db  # noqa: F401

if __name__ == "__main__":
    init_db()
    print("DukaanIQ database initialised and seeded.")
