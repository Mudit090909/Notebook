from fastapi import FastAPI, Form, UploadFile, File, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from typing import List
import psycopg2
import cloudinary
import cloudinary.uploader
from datetime import datetime
import json

app = FastAPI()

# ── DATABASE CONFIG ──────────────────────
DB_CONFIG = {
    "host":     "localhost",
    "port":     5432,
    "dbname":   "requests_board",
    "user":     "admin",
    "password": "",
}

# ── CLOUDINARY CONFIG ── fill these in ───
CLOUDINARY_CLOUD_NAME = "dnihpbalb"
CLOUDINARY_API_KEY    = "552636847712963"
CLOUDINARY_API_SECRET = "uItZrRkv3P519ZtBA7O9t0L-RkQ"

cloudinary.config(
    cloud_name = CLOUDINARY_CLOUD_NAME,
    api_key    = CLOUDINARY_API_KEY,
    api_secret = CLOUDINARY_API_SECRET,
)

# ── ADMIN PIN ────────────────────────────
ADMIN_PIN = "9999"

# ── TEAM MEMBERS ─────────────────────────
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

STATUS_ORDER = ["Requested", "In Progress", "Done"]
TYPES        = ["Feature", "Bug"]

# ──────────────────────────────────────────
# DATABASE HELPERS
# ──────────────────────────────────────────

def get_connection():
    return psycopg2.connect(**DB_CONFIG)

def migrate():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("ALTER TABLE requests ADD COLUMN IF NOT EXISTS image_url TEXT;")
    cur.execute("ALTER TABLE requests ADD COLUMN IF NOT EXISTS type TEXT DEFAULT 'Feature';")
    cur.execute("ALTER TABLE requests ADD COLUMN IF NOT EXISTS images TEXT DEFAULT '[]';")
    cur.execute("ALTER TABLE requests ADD COLUMN IF NOT EXISTS assignee TEXT DEFAULT '';")
    cur.execute("ALTER TABLE requests ADD COLUMN IF NOT EXISTS priority TEXT DEFAULT 'P1';")
    cur.execute("ALTER TABLE requests ADD COLUMN IF NOT EXISTS deadline DATE DEFAULT NULL;")
    cur.execute("""
        CREATE TABLE IF NOT EXISTS status_history (
            id          SERIAL PRIMARY KEY,
            request_id  INTEGER NOT NULL,
            status      TEXT NOT NULL,
            note        TEXT,
            changed_at  TIMESTAMP NOT NULL DEFAULT NOW()
        );
    """)
    conn.commit()
    cur.close()
    conn.close()

def get_all_requests(status_filter=None, type_filter=None, assignee_filter=None, priority_filter=None, requester_filter=None):
    conn = get_connection()
    cur = conn.cursor()
    query = "SELECT id, title, body, requester, status, created_at, images, type, assignee, priority, deadline FROM requests WHERE 1=1"
    params = []
    if status_filter and status_filter != "All":
        query += " AND status = %s"
        params.append(status_filter)
    if type_filter and type_filter != "All":
        query += " AND type = %s"
        params.append(type_filter)
    if assignee_filter and assignee_filter != "All":
        query += " AND assignee = %s"
        params.append(assignee_filter)
    if priority_filter and priority_filter != "All":
        query += " AND priority = %s"
        params.append(priority_filter)
    if requester_filter and requester_filter != "All":
        query += " AND requester = %s"
        params.append(requester_filter)
    query += " ORDER BY created_at DESC;"
    cur.execute(query, params)
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return rows

def get_request_by_id(request_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT id, title, body, requester, status, created_at, images, type, assignee, priority, deadline FROM requests WHERE id = %s;", (request_id,))
    row = cur.fetchone()
    cur.close()
    conn.close()
    return row

def get_counts():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT status, COUNT(*) FROM requests GROUP BY status;")
    status_counts = {r[0]: r[1] for r in cur.fetchall()}
    cur.execute("SELECT assignee, COUNT(*) FROM requests WHERE assignee != '' GROUP BY assignee;")
    assignee_counts = {r[0]: r[1] for r in cur.fetchall()}
    cur.execute("SELECT requester, COUNT(*) FROM requests WHERE requester != '' GROUP BY requester;")
    requester_counts = {r[0]: r[1] for r in cur.fetchall()}
    cur.execute("SELECT priority, COUNT(*) FROM requests GROUP BY priority;")
    priority_counts = {r[0]: r[1] for r in cur.fetchall()}
    cur.execute("SELECT COUNT(*) FROM requests;")
    total = cur.fetchone()[0]
    cur.close()
    conn.close()
    return total, status_counts, assignee_counts, priority_counts, requester_counts

def save_request(title, body, requester, req_type="Feature", image_urls=None, assignee="", priority="P1", deadline=None):
    conn = get_connection()
    cur = conn.cursor()
    images_json = json.dumps(image_urls or [])
    cur.execute(
        "INSERT INTO requests (title, body, requester, status, type, images, assignee, priority, deadline) VALUES (%s, %s, %s, 'Requested', %s, %s, %s, %s, %s);",
        (title, body, requester, req_type, images_json, assignee, priority, deadline or None)
    )
    conn.commit()
    cur.close()
    conn.close()

def get_next_status(current):
    idx = STATUS_ORDER.index(current)
    return STATUS_ORDER[idx + 1] if idx < len(STATUS_ORDER) - 1 else current

def advance_status(request_id, note=None):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT status FROM requests WHERE id = %s;", (request_id,))
    row = cur.fetchone()
    if row:
        next_status = get_next_status(row[0])
        cur.execute("UPDATE requests SET status = %s WHERE id = %s;", (next_status, request_id))
        cur.execute(
            "INSERT INTO status_history (request_id, status, note) VALUES (%s, %s, %s);",
            (request_id, next_status, note or None)
        )
        conn.commit()
    cur.close()
    conn.close()

def get_status_history(request_id):
    conn = get_connection()
    cur = conn.cursor()
    # Also include the original Requested entry from the request itself
    cur.execute("SELECT created_at FROM requests WHERE id = %s;", (request_id,))
    req_row = cur.fetchone()
    history = []
    if req_row:
        history.append(("Requested", req_row[0], None))
    cur.execute(
        "SELECT status, changed_at, note FROM status_history WHERE request_id = %s ORDER BY changed_at ASC;",
        (request_id,)
    )
    for r in cur.fetchall():
        history.append((r[0], r[1], r[2]))
    cur.close()
    conn.close()
    return history

def delete_request(request_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM requests WHERE id = %s;", (request_id,))
    conn.commit()
    cur.close()
    conn.close()

def parse_images(images_raw):
    """Safely parse images JSON, fallback to empty list."""
    if not images_raw:
        return []
    try:
        return json.loads(images_raw)
    except Exception:
        return []

# ──────────────────────────────────────────
# SHARED
# ──────────────────────────────────────────

FONT_LINK = '<link href="https://fonts.googleapis.com/css2?family=Poppins:wght@400;500;600;700;800&display=swap" rel="stylesheet">'

STATUS_STYLES = {
    "Requested":   ("🟡", "#F59E0B", "#FEF3C7"),
    "In Progress": ("🔵", "#3B82F6", "#DBEAFE"),
    "Done":        ("🟢", "#10B981", "#D1FAE5"),
}

TYPE_STYLES = {
    "Feature": ("✨", "#7C3AED", "#EDE9FE"),
    "Bug":     ("🐛", "#DC2626", "#FEE2E2"),
}

BASE_STYLES = """
    *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
    :root {
        --bg: #F2EFE9; --surface: #FFFFFF; --forest: #1B4332;
        --forest2: #2D6A4F; --ink: #1A1A1A; --muted: #6B7280;
        --border: #E5E0D8; --radius: 16px; --red: #DC2626;
    }
    body { background: var(--bg); font-family: 'Poppins', sans-serif; color: var(--ink); min-height: 100vh; padding-bottom: 100px; }
    header { background: var(--forest); padding: 20px 20px 16px; position: sticky; top: 0; z-index: 10; }
    .header-inner { max-width: 480px; margin: 0 auto; display: flex; align-items: center; gap: 14px; }
    .back-btn { color: rgba(255,255,255,0.7); font-size: 22px; text-decoration: none; line-height: 1; }
    header h1 { font-family: 'Poppins', sans-serif; font-size: 22px; font-weight: 800; color: #FFF; }
    header p { font-size: 13px; color: rgba(255,255,255,0.55); margin-top: 2px; }
    .overlay { display: none; position: fixed; inset: 0; background: rgba(0,0,0,0.45); z-index: 100; align-items: flex-end; justify-content: center; }
    .overlay.open { display: flex; }
    .sheet { background: var(--surface); width: 100%; max-width: 480px; border-radius: 24px 24px 0 0; padding: 24px 20px 40px; animation: sheetUp 0.3s cubic-bezier(0.34,1.56,0.64,1); max-height: 85vh; overflow-y: auto; box-sizing: border-box; }
    @keyframes sheetUp { from { transform: translateY(100%); } to { transform: translateY(0); } }
    .sheet-handle { width: 40px; height: 4px; background: var(--border); border-radius: 2px; margin: 0 auto 20px; }
    .sheet h2 { font-family: 'Poppins', sans-serif; font-size: 20px; font-weight: 800; margin-bottom: 8px; }
    .sheet p { font-size: 14px; color: var(--muted); margin-bottom: 20px; }
    .field { margin-bottom: 16px; }
    label { display: block; font-size: 13px; font-weight: 600; color: var(--muted); text-transform: uppercase; letter-spacing: 0.5px; margin-bottom: 6px; }
    select, input[type="text"], input[type="password"], textarea { width: 100%; padding: 13px 14px; border: 1.5px solid var(--border); border-radius: 12px; font-family: 'Poppins', sans-serif; font-size: 15px; color: var(--ink); background: var(--bg); outline: none; transition: border-color 0.2s; -webkit-appearance: none; box-sizing: border-box; }
    select:focus, input:focus, textarea:focus { border-color: var(--forest2); }
    textarea { resize: none; height: 90px; }
    .btn-submit { width: 100%; padding: 16px; background: var(--forest); color: white; font-family: 'Poppins', sans-serif; font-size: 16px; font-weight: 700; border: none; border-radius: 14px; cursor: pointer; margin-top: 4px; }
    .btn-delete-confirm { width: 100%; padding: 16px; background: var(--red); color: white; font-family: 'Poppins', sans-serif; font-size: 16px; font-weight: 700; border: none; border-radius: 14px; cursor: pointer; margin-top: 4px; }
    .pin-error { color: #EF4444; font-size: 13px; margin-bottom: 12px; font-weight: 500; }
"""

def render_member_options():
    return "\n".join(f'<option value="{m}">{m}</option>' for m in TEAM_MEMBERS)

# ──────────────────────────────────────────
# IMAGE GRID HELPERS
# ──────────────────────────────────────────

def is_image_url(url):
    return any(url.lower().split("?")[0].endswith(ext) for ext in [".jpg", ".jpeg", ".png", ".gif", ".webp", ".heic"])

def render_image_strip(images, max_preview=2):
    if not images:
        return ""
    preview = images[:max_preview]
    remaining = len(images) - max_preview
    imgs = ""
    for url in preview:
        if is_image_url(url):
            imgs += f'<img class="strip-img" src="{url}" alt="attachment">'
        else:
            ext = url.split(".")[-1].split("?")[0].upper()[:4]
            imgs += f'<div class="strip-file">{ext}</div>'
    badge = f'<div class="strip-more">+{remaining}</div>' if remaining > 0 else ""
    return f'<div class="image-strip">{imgs}{badge}</div>'

def render_image_gallery(images):
    if not images:
        return ""
    items = ""
    for url in images:
        if is_image_url(url):
            items += f'<img class="gallery-img" src="{url}" alt="attachment" onclick="openLightbox(\'{url}\')">'
        else:
            fname = url.split("/")[-1].split("?")[0]
            ext   = fname.split(".")[-1].upper()[:4]
            items += f'<a class="gallery-file" href="{url}" target="_blank" rel="noopener"><span class="gallery-file-ext">{ext}</span><span class="gallery-file-name">{fname}</span></a>'
    return f"""
    <div class="detail-section">
        <p class="detail-label">Attachments ({len(images)})</p>
        <div class="gallery">{items}</div>
    </div>
    """

# ──────────────────────────────────────────
# FILTER BAR
# ──────────────────────────────────────────

def render_filter_bar(status_filter, assignee_filter, priority_filter, requester_filter, total, status_counts, assignee_counts, priority_counts, requester_counts):
    def opt(val, label, current):
        sel = "selected" if current == val else ""
        return f'<option value="{val}" {sel}>{label}</option>'

    # Status options
    status_opts = opt("All", "All Statuses", status_filter)
    for s in STATUS_ORDER:
        c = status_counts.get(s, 0)
        status_opts += opt(s, f"{s} ({c})", status_filter)

    # Priority options
    priority_opts = opt("All", "All Priorities", priority_filter)
    for p, icon in [("P0","🔴"), ("P1","🟠"), ("P2","🔵")]:
        c = priority_counts.get(p, 0)
        priority_opts += opt(p, f"{icon} {p} ({c})", priority_filter)

    # Assigned by (requester) options
    requester_opts = opt("All", "Assigned By: All", requester_filter)
    for name in sorted(requester_counts.keys()):
        c = requester_counts.get(name, 0)
        requester_opts += opt(name, f"{name} ({c})", requester_filter)

    # Assigned to options
    assignee_opts = opt("All", "Assigned To: All", assignee_filter)
    for name in sorted(assignee_counts.keys()):
        c = assignee_counts.get(name, 0)
        assignee_opts += opt(name, f"{name} ({c})", assignee_filter)

    return f"""
    <div class="filter-bar">
        <div class="filter-dropdowns">
            <select class="filter-select" onchange="applyFilter('status', this.value)">{status_opts}</select>
            <select class="filter-select" onchange="applyFilter('priority', this.value)">{priority_opts}</select>
            <select class="filter-select" onchange="applyFilter('requester', this.value)">{requester_opts}</select>
            <select class="filter-select" onchange="applyFilter('assignee', this.value)">{assignee_opts}</select>
        </div>
    </div>
    <script>
        function applyFilter(key, value) {{
            const params = new URLSearchParams(window.location.search);
            params.set(key, value);
            window.location.href = '/?' + params.toString();
        }}
    </script>
    """

# ──────────────────────────────────────────
# BOARD PAGE
# ──────────────────────────────────────────

def render_card(row, status_filter="All", assignee_filter="All", priority_filter="All"):
    rid, title, body, requester, status, created_at, images_raw, req_type, assignee, priority, deadline = row
    images         = parse_images(images_raw)
    priority_class = f"priority-{priority.lower()}" if priority else "priority-p1"
    priority_icon  = {"P0": "🔴", "P1": "🟠", "P2": "🔵"}.get(priority, "🟠")
    deadline_str   = deadline.strftime("%-d %b %Y") if deadline else None
    deadline_html  = f'<p class="card-deadline">📅 Due {deadline_str}</p>' if deadline_str else ""
    date_str       = created_at.strftime("%-d %b '%y, %I:%M %p")
    s_icon, s_color, s_bg = STATUS_STYLES.get(status, ("⚪","#6B7280","#F3F4F6"))
    t_icon, t_color, t_bg = TYPE_STYLES.get(req_type, ("","#6B7280","#F3F4F6"))
    date_str   = created_at.strftime("%-d %b, %I:%M %p")
    body_html  = f'<p class="card-body">{body}</p>' if body else ""
    images_html = render_image_strip(images)

    if status != "Done":
        next_s   = get_next_status(status)
        move_btn = f'''<form method="POST" action="/advance" style="display:inline;">
                    <input type="hidden" name="request_id" value="{rid}">
                    <input type="hidden" name="pin" value="{ADMIN_PIN}">
                    <input type="hidden" name="note" value="">
                    <button type="submit" class="btn-advance">Move to {next_s} →</button>
                </form>'''
    else:
        move_btn = '<span class="done-label">✅ Completed</span>'

    return f"""
    <a href="/request/{rid}" class="card-link">
        <div class="card">
            <div class="card-top">
                <div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap;">
                    <span class="badge" style="color:{s_color};background:{s_bg};">{s_icon} {status}</span>
                    <span class="badge {priority_class}">{priority_icon} {priority}</span>
                </div>
                <div style="display:flex;align-items:center;gap:8px;">
                    <span class="card-date">{date_str}</span>
                    <button class="btn-trash" onclick="event.preventDefault();showDeleteModal({rid})" title="Delete">
                        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14H6L5 6"/><path d="M10 11v6"/><path d="M14 11v6"/><path d="M9 6V4h6v2"/></svg>
                    </button>
                </div>
            </div>
            <h3 class="card-title">{title}</h3>
            {deadline_html}
            {body_html}
            {images_html}
            <div class="card-footer">
                <div class="card-meta">
                    <span class="card-requester"><span class="meta-label">From </span>{requester}</span>
                    {"" if not assignee else f'<span class="card-assignee"><span class="meta-label">To </span>{assignee}</span>'}
                </div>
                {move_btn}
            </div>
        </div>
    </a>
    """

def render_board(rows, status_filter="All", assignee_filter="All", priority_filter="All", requester_filter="All", error=None, delete_error=None):
    total, status_counts, assignee_counts, priority_counts, requester_counts = get_counts()
    cards_html     = "".join(render_card(r, status_filter, assignee_filter, priority_filter) for r in rows) if rows else '<p class="empty">No requests match this filter.</p>'
    member_options = render_member_options()
    filter_bar     = render_filter_bar(status_filter, assignee_filter, priority_filter, requester_filter, total, status_counts, assignee_counts, priority_counts, requester_counts)
    error_html     = f'<p class="pin-error">{error}</p>' if error else ""
    del_error_html = f'<p class="pin-error">{delete_error}</p>' if delete_error else ""
    auto_open_del  = 'openModal("delete-overlay");' if delete_error else ""

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0">
    <title>Request Board</title>
    <link rel="preconnect" href="https://fonts.googleapis.com">
    {FONT_LINK}
    <style>
        {BASE_STYLES}
        .filter-bar {{ background: var(--forest); padding: 0 16px 14px; }}
        .filter-dropdowns {{ max-width: 480px; margin: 0 auto; display: grid; grid-template-columns: 1fr 1fr; gap: 8px; padding-top: 8px; }}
        .filter-select {{ width: 100%; padding: 8px 12px; border-radius: 10px; border: 1.5px solid rgba(255,255,255,0.2); background: rgba(255,255,255,0.1); color: white; font-family: 'Poppins', sans-serif; font-size: 12px; font-weight: 500; outline: none; cursor: pointer; -webkit-appearance: none; appearance: none; background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='12' viewBox='0 0 24 24' fill='none' stroke='white' stroke-width='2.5'%3E%3Cpolyline points='6 9 12 15 18 9'/%3E%3C/svg%3E"); background-repeat: no-repeat; background-position: right 10px center; padding-right: 28px; }}
        .filter-select option {{ background: #1B4332; color: white; }}
        .board {{ max-width: 480px; margin: 0 auto; padding: 16px; display: flex; flex-direction: column; gap: 12px; }}
        .card-link {{ text-decoration: none; color: inherit; display: block; }}
        .card {{ background: var(--surface); border-radius: var(--radius); padding: 16px; border: 1px solid var(--border); box-shadow: 0 1px 4px rgba(0,0,0,0.06); animation: slideIn 0.25s ease; }}
        @keyframes slideIn {{ from {{ opacity: 0; transform: translateY(8px); }} to {{ opacity: 1; transform: translateY(0); }} }}
        .card-top {{ display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 10px; gap: 8px; }}
        .badge {{ font-size: 12px; font-weight: 600; padding: 3px 10px; border-radius: 20px; white-space: nowrap; }}
        .card-date {{ font-size: 11px; color: var(--muted); white-space: nowrap; }}
        .card-title {{ font-family: 'Poppins', sans-serif; font-size: 16px; font-weight: 700; line-height: 1.35; margin-bottom: 6px; }}
        .card-body {{ font-size: 14px; color: var(--muted); line-height: 1.5; margin-bottom: 10px; }}
        /* image strip on card */
        .image-strip {{ display: flex; gap: 6px; margin-bottom: 10px; }}
        .strip-img {{ width: 72px; height: 72px; object-fit: cover; border-radius: 8px; border: 1px solid var(--border); flex-shrink: 0; }}
        .strip-file {{ width: 72px; height: 72px; border-radius: 8px; background: var(--bg); border: 1px solid var(--border); display: flex; align-items: center; justify-content: center; font-size: 12px; font-weight: 700; color: var(--forest2); flex-shrink: 0; }}
        .strip-more {{ width: 72px; height: 72px; border-radius: 8px; background: var(--bg); border: 1px solid var(--border); display: flex; align-items: center; justify-content: center; font-size: 14px; font-weight: 700; color: var(--muted); flex-shrink: 0; }}
        .card-footer {{ border-top: 1px solid var(--border); padding-top: 10px; margin-top: 6px; display: flex; justify-content: space-between; align-items: center; }}
        .card-meta {{ display: flex; flex-direction: column; gap: 2px; }}
        .card-requester {{ font-size: 13px; font-weight: 600; color: var(--forest2); }}
        .card-assignee {{ font-size: 13px; font-weight: 600; color: var(--muted); }}
        .meta-label {{ font-size: 10px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.5px; opacity: 0.55; margin-right: 2px; }}
        .priority-p0 {{ color: #DC2626; background: #FEE2E2; }}
        .priority-p1 {{ color: #D97706; background: #FEF3C7; }}
        .priority-p2 {{ color: #2563EB; background: #DBEAFE; }}
        .card-deadline {{ font-size: 11px; color: var(--muted); margin-top: 6px; }}
        .btn-advance {{ font-size: 12px; font-weight: 600; color: var(--forest); background: none; border: 1.5px solid var(--forest); border-radius: 20px; padding: 5px 12px; cursor: pointer; }}
        .btn-trash {{ background: none; border: none; cursor: pointer; padding: 4px; color: var(--muted); opacity: 0.45; display: flex; align-items: center; transition: opacity 0.15s, color 0.15s; }}
        .done-label {{ font-size: 12px; color: #10B981; font-weight: 600; }}
        .empty {{ text-align: center; color: var(--muted); font-size: 15px; padding: 60px 0; }}
        .fab {{ position: fixed; bottom: 28px; right: 24px; width: 58px; height: 58px; border-radius: 50%; background: var(--forest); color: white; font-size: 28px; border: none; cursor: pointer; display: flex; align-items: center; justify-content: center; box-shadow: 0 4px 16px rgba(27,67,50,0.4); z-index: 50; }}
        .type-toggle {{ display: flex; gap: 8px; }}
        .type-btn {{ flex: 1; padding: 12px; border: 1.5px solid var(--border); border-radius: 12px; background: var(--bg); font-family: 'Poppins', sans-serif; font-size: 14px; font-weight: 600; color: var(--muted); cursor: pointer; text-align: center; }}
        .type-btn.selected-feature {{ border-color: #7C3AED; background: #EDE9FE; color: #7C3AED; }}
        .type-btn.selected-bug {{ border-color: #DC2626; background: #FEE2E2; color: #DC2626; }}
        .type-btn.selected-p0 {{ border-color: #DC2626; background: #FEE2E2; color: #DC2626; }}
        .type-btn.selected-p1 {{ border-color: #D97706; background: #FEF3C7; color: #D97706; }}
        .type-btn.selected-p2 {{ border-color: #2563EB; background: #DBEAFE; color: #2563EB; }}
        input[type="date"] {{ width: 100%; padding: 13px 14px; border: 1.5px solid var(--border); border-radius: 12px; font-family: 'Poppins', sans-serif; font-size: 15px; color: var(--ink); background: var(--bg); outline: none; -webkit-appearance: none; box-sizing: border-box; }}
        /* file upload */
        .file-upload-area {{ border: 1.5px dashed var(--border); border-radius: 12px; background: var(--bg); padding: 16px; cursor: pointer; text-align: center; }}
        .file-upload-area.has-files {{ border-color: var(--forest2); }}
        .file-upload-area p {{ font-size: 14px; color: var(--muted); margin-bottom: 4px; }}
        .file-upload-area span {{ font-size: 12px; color: var(--muted); }}
        input[type="file"] {{ display: none; }}
        .file-preview {{ display: flex; flex-wrap: wrap; gap: 8px; margin-top: 10px; }}
        .file-thumb {{ position: relative; width: 64px; height: 64px; }}
        .file-thumb img {{ width: 64px; height: 64px; object-fit: cover; border-radius: 8px; border: 1px solid var(--border); }}
        .file-thumb-generic {{ width: 64px; height: 64px; border-radius: 8px; background: var(--bg); border: 1px solid var(--border); display: flex; align-items: center; justify-content: center; font-size: 11px; font-weight: 700; color: var(--forest2); }}
        .file-thumb-remove {{ position: absolute; top: -6px; right: -6px; background: var(--red); color: white; border: none; border-radius: 50%; width: 18px; height: 18px; font-size: 10px; cursor: pointer; display: flex; align-items: center; justify-content: center; }}
    </style>
</head>
<body>
    <header>
        <div class="header-inner">
            <div>
                <h1>Request Board</h1>
                <p>{total} request{"s" if total != 1 else ""} total</p>
            </div>
        </div>
        {filter_bar}
    </header>

    <div class="board">{cards_html}</div>
    <button class="fab" onclick="openModal('submit-overlay')">+</button>

    <!-- Submit Modal -->
    <div class="overlay" id="submit-overlay" onclick="closeOnBg(event,'submit-overlay')">
        <div class="sheet">
            <div class="sheet-handle"></div>
            <h2>New Request</h2>
            <form method="POST" action="/submit" enctype="multipart/form-data" id="submit-form">
                <div class="field">
                    <label>Who are you?</label>
                    <select name="requester" required>
                        <option value="" disabled selected>Select your name</option>
                        {member_options}
                    </select>
                </div>
                <div class="field">
                    <label>Assign To</label>
                    <select name="assignee" required>
                        <option value="" disabled selected>Select assignee</option>
                        {member_options}
                    </select>
                </div>
                <div class="field">
                    <label>Title</label>
                    <input type="text" name="title" placeholder="e.g. Fix referral button" required>
                </div>
                <div class="field">
                    <label>Description (optional)</label>
                    <textarea name="body" placeholder="More details..."></textarea>
                </div>
                <div class="field">
                    <label>Priority</label>
                    <div class="type-toggle">
                        <button type="button" class="type-btn priority-btn" id="btn-p0" onclick="selectPriority('P0')">🔴 P0</button>
                        <button type="button" class="type-btn priority-btn selected-p1" id="btn-p1" onclick="selectPriority('P1')">🟠 P1</button>
                        <button type="button" class="type-btn priority-btn" id="btn-p2" onclick="selectPriority('P2')">🔵 P2</button>
                    </div>
                    <input type="hidden" name="priority" id="priority-input" value="P1">
                </div>
                <div class="field">
                    <label>Deadline</label>
                    <input type="date" name="deadline" onclick="try{{this.showPicker()}}catch(e){{}}">
                </div>
                <div class="field">
                    <label>Attachments (optional)</label>
                    <div class="file-upload-area" id="upload-area" onclick="document.getElementById('image-input').click()">
                        <p>📎 Tap to attach files</p>
                        <span>Images, PDFs, videos, docs — anything</span>
                        <div class="file-preview" id="file-preview"></div>
                    </div>
                    <input type="file" id="image-input" name="images" accept="*/*" multiple>
                </div>
                <button type="submit" class="btn-submit">Submit Request →</button>
            </form>
        </div>
    </div>

    <!-- Delete PIN Modal -->
    <div class="overlay" id="delete-overlay" onclick="closeOnBg(event,'delete-overlay')">
        <div class="sheet">
            <div class="sheet-handle"></div>
            <h2>Delete Request</h2>
            <p>This cannot be undone. Enter your PIN to confirm.</p>
            {del_error_html}
            <form method="POST" action="/delete">
                <input type="hidden" name="request_id" id="delete-request-id" value="0">
                <input type="hidden" name="status_filter" value="{status_filter}">
                <input type="hidden" name="assignee_filter" value="{assignee_filter}">
                <input type="hidden" name="priority_filter" value="{priority_filter}">
                <input type="hidden" name="requester_filter" value="{requester_filter}">
                <div class="field">
                    <label>Enter your PIN</label>
                    <input type="password" name="pin" placeholder="••••" maxlength="4" required>
                </div>
                <button type="submit" class="btn-delete-confirm">Delete →</button>
            </form>
        </div>
    </div>

    <script>
        function openModal(id) {{ document.getElementById(id).classList.add('open'); }}
        function closeOnBg(e, id) {{ if (e.target === document.getElementById(id)) document.getElementById(id).classList.remove('open'); }}
        function showDeleteModal(requestId) {{
            document.getElementById('delete-request-id').value = requestId;
            openModal('delete-overlay');
        }}
        document.getElementById('delete-overlay').querySelector('form').addEventListener('submit', function(e) {{
            const rid = document.getElementById('delete-request-id').value;
            if (!rid || rid === '0') {{ e.preventDefault(); alert('Something went wrong. Please try again.'); }}
        }});
        function selectType(type) {{
            document.getElementById('type-input').value = type;
            document.getElementById('btn-feature').className = 'type-btn' + (type === 'Feature' ? ' selected-feature' : '');
            document.getElementById('btn-bug').className = 'type-btn' + (type === 'Bug' ? ' selected-bug' : '');
        }}

        function selectPriority(p) {{
            document.getElementById('priority-input').value = p;
            ['p0','p1','p2'].forEach(x => {{
                document.getElementById('btn-' + x).className = 'type-btn priority-btn' + (p.toLowerCase() === x ? ' selected-' + x : '');
            }});
        }}
        document.querySelector('select[name="requester"]').addEventListener('change', function() {{
            const selected = this.value;
            const assigneeSelect = document.querySelector('select[name="assignee"]');
            const current = assigneeSelect.value;
            Array.from(assigneeSelect.options).forEach(opt => {{
                if (opt.value === '') return; // keep placeholder
                opt.hidden = opt.value === selected;
            }});
            // Reset if currently selected assignee is same as requester
            if (current === selected) assigneeSelect.value = '';
        }});

        // Multi-image preview
        let selectedFiles = new DataTransfer();
        document.getElementById('image-input').addEventListener('change', function() {{
            Array.from(this.files).forEach(f => selectedFiles.items.add(f));
            this.files = selectedFiles.files;
            renderPreviews();
        }});
        function renderPreviews() {{
            const preview = document.getElementById('file-preview');
            const area    = document.getElementById('upload-area');
            preview.innerHTML = '';
            Array.from(selectedFiles.files).forEach((file, i) => {{
                const thumb = document.createElement('div');
                thumb.className = 'file-thumb';
                if (file.type.startsWith('image/')) {{
                    const reader = new FileReader();
                    reader.onload = e => {{
                        thumb.innerHTML = `<img src="${{e.target.result}}"><button type="button" class="file-thumb-remove" onclick="removeFile(${{i}})">✕</button>`;
                    }};
                    reader.readAsDataURL(file);
                }} else {{
                    const ext = file.name.split('.').pop().toUpperCase().slice(0,4);
                    thumb.innerHTML = `<div class="file-thumb-generic">${{ext}}</div><button type="button" class="file-thumb-remove" onclick="removeFile(${{i}})">✕</button>`;
                }}
                preview.appendChild(thumb);
            }});
            area.classList.toggle('has-files', selectedFiles.files.length > 0);
        }}
        function removeFile(index) {{
            const dt = new DataTransfer();
            Array.from(selectedFiles.files).forEach((f, i) => {{ if (i !== index) dt.items.add(f); }});
            selectedFiles = dt;
            document.getElementById('image-input').files = selectedFiles.files;
            renderPreviews();
        }}
        {auto_open_del}
    </script>
</body>
</html>"""

# ──────────────────────────────────────────
# DETAIL PAGE
# ──────────────────────────────────────────

def render_detail(row, error=None, delete_error=None):
    rid, title, body, requester, status, created_at, images_raw, req_type, assignee, priority, deadline = row
    images        = parse_images(images_raw)
    s_icon, s_color, s_bg = STATUS_STYLES.get(status, ("⚪","#6B7280","#F3F4F6"))
    t_icon, t_color, t_bg = TYPE_STYLES.get(req_type, ("","#6B7280","#F3F4F6"))
    date_str       = created_at.strftime("%d %B %Y, %I:%M %p")
    error_html     = f'<p class="pin-error">{error}</p>' if error else ""
    del_error_html = f'<p class="pin-error">{delete_error}</p>' if delete_error else ""
    auto_open_del  = 'openModal("delete-overlay");' if delete_error else ""

    body_section    = f'<div class="detail-section"><p class="detail-label">Description</p><p class="detail-text">{body}</p></div>' if body else ""
    gallery_section = render_image_gallery(images)

    # Timeline
    history = get_status_history(rid)
    timeline_items = ""
    for i, (h_status, h_time, h_note) in enumerate(history):
        h_icon, h_color, h_bg = STATUS_STYLES.get(h_status, ("⚪","#6B7280","#F3F4F6"))
        h_date = h_time.strftime("%-d %b '%y, %I:%M %p")
        note_html = f'<p class="timeline-note">"{h_note}"</p>' if h_note else ""
        connector = '<div class="timeline-connector"></div>' if i < len(history) - 1 else ""
        timeline_items += f"""
        <div class="timeline-item">
            <div class="timeline-dot" style="background:{h_color};"></div>
            <div class="timeline-content">
                <span class="timeline-status" style="color:{h_color};">{h_icon} {h_status}</span>
                <span class="timeline-time">{h_date}</span>
                {note_html}
            </div>
        </div>
        {connector}
        """
    timeline_section = f"""
    <div class="detail-section">
        <p class="detail-label">Timeline</p>
        <div class="timeline">{timeline_items}</div>
    </div>
    """ if history else ""

    # Notes field only when moving to Done
    is_moving_to_done = status == "In Progress"
    notes_field = """
        <div class="field">
            <label>Completion Notes (optional)</label>
            <textarea name="note" placeholder="What was done? Any context..."></textarea>
        </div>
    """ if is_moving_to_done else '<input type="hidden" name="note" value="">'

    if status != "Done":
        next_s = get_next_status(status)
        if status == "In Progress":
            action_btn = f'''<form method="POST" action="/advance">
                <input type="hidden" name="request_id" value="{rid}">
                <input type="hidden" name="pin" value="{ADMIN_PIN}">
                <input type="hidden" name="from_detail" value="1">
                <div class="field" style="margin-top:12px;">
                    <label>Completion Notes (optional)</label>
                    <textarea name="note" placeholder="What was done? Any context..."></textarea>
                </div>
                <button type="submit" class="btn-action">Move to Done →</button>
            </form>'''
        else:
            action_btn = f'''<form method="POST" action="/advance">
                <input type="hidden" name="request_id" value="{rid}">
                <input type="hidden" name="pin" value="{ADMIN_PIN}">
                <input type="hidden" name="from_detail" value="1">
                <input type="hidden" name="note" value="">
                <button type="submit" class="btn-action">Move to {next_s} →</button>
            </form>'''
    else:
        action_btn = '<div class="done-banner">✅ This request is completed</div>'

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0">
    <title>{title}</title>
    <link rel="preconnect" href="https://fonts.googleapis.com">
    {FONT_LINK}
    <style>
        {BASE_STYLES}
        .content {{ max-width: 480px; margin: 0 auto; padding: 24px 16px; }}
        .detail-top {{ display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 16px; }}
        .badges {{ display: flex; gap: 8px; flex-wrap: wrap; }}
        .detail-badge {{ display: inline-flex; align-items: center; gap: 6px; font-size: 13px; font-weight: 600; padding: 5px 14px; border-radius: 20px; }}
        .priority-p0-detail {{ background: #FEE2E2; color: #DC2626; }}
        .priority-p1-detail {{ background: #FEF3C7; color: #D97706; }}
        .priority-p2-detail {{ background: #DBEAFE; color: #2563EB; }}
        .btn-trash-detail {{ background: none; border: 1.5px solid #FEE2E2; border-radius: 10px; padding: 8px 12px; font-size: 16px; cursor: pointer; color: var(--red); }}
        .detail-title {{ font-family: 'Poppins', sans-serif; font-size: 24px; font-weight: 800; line-height: 1.25; margin-bottom: 8px; }}
        .detail-meta {{ font-size: 13px; color: var(--muted); margin-bottom: 24px; }}
        .detail-meta span {{ color: var(--forest2); font-weight: 600; }}
        .detail-section {{ background: var(--surface); border-radius: var(--radius); padding: 16px; border: 1px solid var(--border); margin-bottom: 12px; }}
        .detail-label {{ font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.6px; color: var(--muted); margin-bottom: 8px; }}
        .detail-text {{ font-size: 15px; line-height: 1.6; }}
        .timeline {{ display: flex; flex-direction: column; }}
        .timeline-item {{ display: flex; align-items: flex-start; gap: 12px; }}
        .timeline-dot {{ width: 10px; height: 10px; border-radius: 50%; flex-shrink: 0; margin-top: 4px; }}
        .timeline-content {{ display: flex; flex-direction: column; gap: 2px; padding-bottom: 4px; }}
        .timeline-status {{ font-size: 13px; font-weight: 700; }}
        .timeline-time {{ font-size: 11px; color: var(--muted); }}
        .timeline-note {{ font-size: 13px; color: var(--ink); margin-top: 4px; font-style: italic; background: var(--bg); border-radius: 8px; padding: 8px 10px; border-left: 3px solid var(--forest2); }}
        .timeline-connector {{ width: 2px; height: 16px; background: var(--border); margin-left: 4px; }}
        /* gallery */
        .gallery {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: 8px; }}
        .gallery-img {{ width: 100%; aspect-ratio: 1; object-fit: cover; border-radius: 10px; cursor: pointer; border: 1px solid var(--border); }}
        .gallery img:first-child:last-child {{ grid-column: 1 / -1; aspect-ratio: 16/9; }}
        .gallery-file {{ display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 6px; background: var(--bg); border: 1px solid var(--border); border-radius: 10px; padding: 16px 8px; text-decoration: none; color: var(--ink); }}
        .gallery-file-ext {{ font-size: 16px; font-weight: 800; color: var(--forest2); }}
        .gallery-file-name {{ font-size: 10px; color: var(--muted); text-align: center; word-break: break-all; }}
        /* lightbox */
        .lightbox {{ display: none; position: fixed; inset: 0; background: rgba(0,0,0,0.9); z-index: 200; align-items: center; justify-content: center; padding: 20px; }}
        .lightbox.open {{ display: flex; }}
        .lightbox img {{ max-width: 100%; max-height: 100%; border-radius: 10px; object-fit: contain; }}
        .lightbox-close {{ position: absolute; top: 16px; right: 20px; color: white; font-size: 28px; cursor: pointer; background: none; border: none; }}
        .btn-action {{ width: 100%; padding: 16px; background: var(--forest); color: white; font-family: 'Poppins', sans-serif; font-size: 16px; font-weight: 700; border: none; border-radius: 14px; cursor: pointer; margin-top: 12px; }}
        .done-banner {{ background: #D1FAE5; color: #065F46; font-weight: 600; font-size: 14px; padding: 14px; border-radius: 14px; text-align: center; margin-top: 12px; }}
        input[type="password"] {{ width: 100%; padding: 13px 14px; border: 1.5px solid var(--border); border-radius: 12px; font-family: 'Poppins', sans-serif; font-size: 15px; color: var(--ink); background: var(--bg); outline: none; -webkit-appearance: none; }}
        input[type="password"]:focus {{ border-color: var(--forest2); }}
    </style>
</head>
<body>
    <header>
        <div class="header-inner">
            <a href="/" class="back-btn">←</a>
            <h1>Request Detail</h1>
        </div>
    </header>

    <div class="content">
        <div class="detail-top">
            <div class="badges">
                <span class="detail-badge" style="color:{s_color};background:{s_bg};">{s_icon} {status}</span>
            </div>
            <button class="btn-trash-detail" onclick="openModal('delete-overlay')">🗑</button>
        </div>
        <h2 class="detail-title">{title}</h2>
        <p class="detail-meta">Requested by <span>{requester}</span> · Assigned to <span>{assignee if assignee else "Unassigned"}</span> · {date_str}</p>
        <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:20px;">
            <span class="detail-badge priority-{priority.lower() if priority else 'p1'}-detail">{"🔴" if priority=="P0" else "🟠" if priority=="P1" else "🔵"} {priority or "Medium"} Priority</span>
            {"" if not deadline else f'<span class="detail-badge" style="background:#F0FDF4;color:#166534;">📅 Due {deadline.strftime("%-d %b %Y")}</span>'}
        </div>
        {body_section}
        {gallery_section}
        {timeline_section}
        {action_btn}
    </div>

    <!-- Lightbox -->
    <div class="lightbox" id="lightbox" onclick="closeLightbox()">
        <button class="lightbox-close" onclick="closeLightbox()">✕</button>
        <img id="lightbox-img" src="" alt="">
    </div>

    <!-- Delete PIN Modal -->
    <div class="overlay" id="delete-overlay" onclick="closeOnBg(event,'delete-overlay')">
        <div class="sheet">
            <div class="sheet-handle"></div>
            <h2>Delete Request</h2>
            <p>This cannot be undone. Enter your PIN to confirm.</p>
            {del_error_html}
            <form method="POST" action="/delete">
                <input type="hidden" name="request_id" value="{rid}">
                <input type="hidden" name="from_detail" value="1">
                <div class="field">
                    <label>Enter your PIN</label>
                    <input type="password" name="pin" placeholder="••••" maxlength="4" required>
                </div>
                <button type="submit" class="btn-delete-confirm">Delete →</button>
            </form>
        </div>
    </div>

    <script>
        function openModal(id) {{ document.getElementById(id).classList.add('open'); }}
        function closeOnBg(e, id) {{ if (e.target === document.getElementById(id)) document.getElementById(id).classList.remove('open'); }}
        function openLightbox(url) {{
            document.getElementById('lightbox-img').src = url;
            document.getElementById('lightbox').classList.add('open');
        }}
        function closeLightbox() {{ document.getElementById('lightbox').classList.remove('open'); }}
        {auto_open_del}
    </script>
</body>
</html>"""

# ──────────────────────────────────────────
# STARTUP
# ──────────────────────────────────────────

@app.on_event("startup")
def startup():
    migrate()

# ──────────────────────────────────────────
# ROUTES
# ──────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    status_filter    = request.query_params.get("status", "All")
    assignee_filter  = request.query_params.get("assignee", "All")
    priority_filter  = request.query_params.get("priority", "All")
    requester_filter = request.query_params.get("requester", "All")
    rows = get_all_requests(status_filter, "All", assignee_filter, priority_filter, requester_filter)
    return render_board(rows, status_filter, assignee_filter, priority_filter, requester_filter)

@app.get("/request/{request_id}", response_class=HTMLResponse)
def detail(request_id: int):
    row = get_request_by_id(request_id)
    if not row:
        return RedirectResponse("/")
    return render_detail(row)

@app.post("/submit")
async def submit_request(
    title:     str             = Form(...),
    body:      str             = Form(""),
    requester: str             = Form(...),
    assignee:  str             = Form(""),
    priority:  str             = Form("P1"),
    deadline:  str             = Form(""),
    images:    List[UploadFile] = File([]),
):
    image_urls = []
    for image in images:
        if image and image.filename:
            contents  = await image.read()
            result    = cloudinary.uploader.upload(contents, folder="request_board", resource_type="auto")
            image_urls.append(result.get("secure_url"))
    save_request(title.strip(), body.strip(), requester, "Feature", image_urls, assignee, priority, deadline or None)
    return RedirectResponse("/", status_code=303)

@app.post("/advance")
def advance_request(
    request_id:       int = Form(...),
    pin:              str = Form(""),
    from_detail:      int = Form(0),
    note:             str = Form(""),
    status_filter:    str = Form("All"),
    assignee_filter:  str = Form("All"),
    priority_filter:  str = Form("All"),
    requester_filter: str = Form("All"),
):
    advance_status(request_id, note.strip() or None)
    if from_detail:
        return RedirectResponse(f"/request/{request_id}", status_code=303)
    return RedirectResponse(f"/?status={status_filter}&assignee={assignee_filter}&priority={priority_filter}&requester={requester_filter}", status_code=303)

@app.post("/delete")
def delete_request_route(
    request_id:       int = Form(...),
    pin:              str = Form(...),
    from_detail:      int = Form(0),
    status_filter:    str = Form("All"),
    assignee_filter:  str = Form("All"),
    priority_filter:  str = Form("All"),
    requester_filter: str = Form("All"),
):
    if pin != ADMIN_PIN:
        if from_detail:
            row = get_request_by_id(request_id)
            return HTMLResponse(render_detail(row, delete_error="Wrong PIN. Try again."))
        rows = get_all_requests(status_filter, "All", assignee_filter, priority_filter, requester_filter)
        return HTMLResponse(render_board(rows, status_filter, assignee_filter, priority_filter, requester_filter, delete_error="Wrong PIN. Try again."))
    delete_request(request_id)
    return RedirectResponse(f"/?status={status_filter}&assignee={assignee_filter}&priority={priority_filter}&requester={requester_filter}", status_code=303)