
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "tickets.db"


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    with get_connection() as conn:
        # Create tables if they do not already exist.
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS tickets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject TEXT NOT NULL,
            customer_email TEXT NOT NULL,
            product_area TEXT NOT NULL
                CHECK(product_area IN (
                    'Billing',
                    'Bug',
                    'Feature Request',
                    'Account'
                )),
            status TEXT NOT NULL DEFAULT 'Open'
                CHECK(status IN ('Open', 'Closed')),

            priority TEXT,
            ai_summary TEXT,
            synthesis_cost REAL DEFAULT 0,
            domain_flag TEXT NOT NULL DEFAULT 'Unknown',

            reply_count INTEGER NOT NULL DEFAULT 0,
            last_activity TEXT,
            ai_error TEXT,

            ai_status TEXT NOT NULL DEFAULT 'Pending',
            priority_reason TEXT,
            review_required INTEGER NOT NULL DEFAULT 0,

            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS replies (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticket_id INTEGER NOT NULL
                REFERENCES tickets(id) ON DELETE CASCADE,
            sender_type TEXT NOT NULL
                CHECK(sender_type IN ('Customer', 'Agent')),
            message TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        """)

        # Migrate existing databases by adding any missing columns.
        existing_columns = {
            row["name"]
            for row in conn.execute(
                "PRAGMA table_info(tickets)"
            ).fetchall()
        }

        new_columns = {
            "ai_status": "TEXT NOT NULL DEFAULT 'Pending'",
            "priority_reason": "TEXT",
            "review_required": "INTEGER NOT NULL DEFAULT 0",
        }

        for column_name, column_definition in new_columns.items():
            if column_name not in existing_columns:
                conn.execute(
                    f"ALTER TABLE tickets ADD COLUMN "
                    f"{column_name} {column_definition}"
                )
