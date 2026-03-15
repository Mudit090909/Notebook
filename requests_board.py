import psycopg2
import sys
from datetime import datetime

# ── CONFIG ── update these to match your local PostgreSQL setup
DB_CONFIG = {
    "host":     "localhost",
    "port":     5432,
    "dbname":   "requests_board",   # create this DB first: createdb requests_board
    "user":     "admin",         # your postgres username
    "password": "",         # your postgres password
}

# ── TEAM MEMBERS ── update with your actual team names
TEAM_MEMBERS = [
    "Manthan Shah",
    "Dilip Jain",
    "Naimisha Rao",
    "Suraj Beniwal",
    "Archit Mishra",
    "Mudit Agarwal",
    "Manju Bhargavi",
    "Shashvat Nawani",
]

STATUS_REQUESTED = "Requested"

def get_connection():
    return psycopg2.connect(**DB_CONFIG)

def setup_table():
    """Create the requests table if it doesn't exist."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS requests (
            id          SERIAL PRIMARY KEY,
            title       TEXT NOT NULL,
            body        TEXT,
            requester   TEXT NOT NULL,
            status      TEXT NOT NULL DEFAULT 'Requested',
            created_at  TIMESTAMP NOT NULL DEFAULT NOW()
        );
    """)
    conn.commit()
    cur.close()
    conn.close()
    print("✅ Table ready.\n")

def add_request():
    """Interactively add a new request."""
    print("\n── New Request ──────────────────────")

    # Pick requester
    print("Who are you?")
    for i, name in enumerate(TEAM_MEMBERS, 1):
        print(f"  {i}. {name}")
    while True:
        choice = input("Enter number: ").strip()
        if choice.isdigit() and 1 <= int(choice) <= len(TEAM_MEMBERS):
            requester = TEAM_MEMBERS[int(choice) - 1]
            break
        print("  Invalid choice, try again.")

    title = input("Title (one line): ").strip()
    if not title:
        print("Title cannot be empty.")
        return

    body = input("Description (optional, press Enter to skip): ").strip()

    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO requests (title, body, requester, status) VALUES (%s, %s, %s, %s) RETURNING id;",
        (title, body or None, requester, STATUS_REQUESTED)
    )
    new_id = cur.fetchone()[0]
    conn.commit()
    cur.close()
    conn.close()

    print(f"\n✅ Request #{new_id} saved — status: {STATUS_REQUESTED}\n")

def list_requests():
    """Print all requests in a simple table."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT id, title, requester, status, created_at
        FROM requests
        ORDER BY created_at DESC;
    """)
    rows = cur.fetchall()
    cur.close()
    conn.close()

    if not rows:
        print("\n  No requests yet.\n")
        return

    print("\n── All Requests ─────────────────────────────────────────────────")
    print(f"{'ID':<5} {'STATUS':<12} {'REQUESTER':<15} {'TITLE':<35} {'DATE'}")
    print("─" * 85)
    for row in rows:
        rid, title, requester, status, created_at = row
        date_str = created_at.strftime("%d %b %Y %H:%M")
        title_short = title[:33] + ".." if len(title) > 35 else title
        requester_short = requester[:13] + ".." if len(requester) > 15 else requester
        print(f"{rid:<5} {status:<12} {requester_short:<15} {title_short:<35} {date_str}")
    print()

def print_usage():
    print("""
Usage:
  python requests_board.py setup    — create the DB table (run once)
  python requests_board.py add      — add a new request
  python requests_board.py list     — list all requests
""")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print_usage()
        sys.exit(0)

    command = sys.argv[1].lower()

    if command == "setup":
        setup_table()
    elif command == "add":
        setup_table()
        add_request()
    elif command == "list":
        setup_table()
        list_requests()
    else:
        print(f"Unknown command: {command}")
        print_usage()
