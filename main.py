from fastapi import FastAPI, Form, UploadFile, File
from fastapi.responses import HTMLResponse, RedirectResponse
import psycopg2
import cloudinary
import cloudinary.uploader
from datetime import datetime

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

# ──────────────────────────────────────────
# DATABASE HELPERS
# ──────────────────────────────────────────

def get_connection():
    return psycopg2.connect(**DB_CONFIG)

def migrate():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("ALTER TABLE requests ADD COLUMN IF NOT EXISTS image_url TEXT;")
    conn.commit()
    cur.close()
    conn.close()

def get_all_requests():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT id, title, body, requester, status, created_at, image_url
        FROM requests ORDER BY created_at DESC;
    """)
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return rows

def get_request_by_id(request_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT id, title, body, requester, status, created_at, image_url
        FROM requests WHERE id = %s;
    """, (request_id,))
    row = cur.fetchone()
    cur.close()
    conn.close()
    return row

def save_request(title, body, requester, image_url=None):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO requests (title, body, requester, status, image_url) VALUES (%s, %s, %s, 'Requested', %s);",
        (title, body, requester, image_url)
    )
    conn.commit()
    cur.close()
    conn.close()

def get_next_status(current):
    idx = STATUS_ORDER.index(current)
    return STATUS_ORDER[idx + 1] if idx < len(STATUS_ORDER) - 1 else current

def advance_status(request_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT status FROM requests WHERE id = %s;", (request_id,))
    row = cur.fetchone()
    if row:
        cur.execute("UPDATE requests SET status = %s WHERE id = %s;", (get_next_status(row[0]), request_id))
        conn.commit()
    cur.close()
    conn.close()

# ──────────────────────────────────────────
# SHARED STYLES
# ──────────────────────────────────────────

BASE_STYLES = """
    *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
    :root {
        --bg: #F2EFE9; --surface: #FFFFFF; --forest: #1B4332;
        --forest2: #2D6A4F; --ink: #1A1A1A; --muted: #6B7280;
        --border: #E5E0D8; --radius: 16px;
    }
    body { background: var(--bg); font-family: 'DM Sans', sans-serif; color: var(--ink); min-height: 100vh; padding-bottom: 60px; }
    header { background: var(--forest); padding: 20px 20px 24px; position: sticky; top: 0; z-index: 10; }
    .header-inner { max-width: 480px; margin: 0 auto; display: flex; align-items: center; gap: 14px; }
    .back-btn { color: rgba(255,255,255,0.7); font-size: 22px; text-decoration: none; line-height: 1; }
    .back-btn:hover { color: white; }
    header h1 { font-family: 'Syne', sans-serif; font-size: 22px; font-weight: 800; color: #FFF; }
    header p { font-size: 13px; color: rgba(255,255,255,0.55); margin-top: 2px; }
"""

FONT_LINK = '<link href="https://fonts.googleapis.com/css2?family=Syne:wght@600;700;800&family=DM+Sans:wght@400;500;600&display=swap" rel="stylesheet">'

STATUS_STYLES = {
    "Requested":   ("🟡", "#F59E0B", "#FEF3C7"),
    "In Progress": ("🔵", "#3B82F6", "#DBEAFE"),
    "Done":        ("🟢", "#10B981", "#D1FAE5"),
}

# ──────────────────────────────────────────
# BOARD PAGE
# ──────────────────────────────────────────

def render_card(row):
    rid, title, body, requester, status, created_at, image_url = row
    icon, color, bg = STATUS_STYLES.get(status, ("⚪", "#6B7280", "#F3F4F6"))
    date_str = created_at.strftime("%-d %b, %I:%M %p")
    body_html = f'<p class="card-body">{body}</p>' if body else ""
    image_html = f'<img class="card-image" src="{image_url}" alt="attachment">' if image_url else ""

    if status != "Done":
        next_s = get_next_status(status)
        btn_html = f'<button class="btn-advance" onclick="event.preventDefault();showPinModal({rid},\'{next_s}\')">Move to {next_s} →</button>'
    else:
        btn_html = '<span class="done-label">✅ Completed</span>'

    return f"""
    <a href="/request/{rid}" class="card-link">
        <div class="card">
            <div class="card-top">
                <span class="badge" style="color:{color};background:{bg};">{icon} {status}</span>
                <span class="card-date">{date_str}</span>
            </div>
            <h3 class="card-title">{title}</h3>
            {body_html}
            {image_html}
            <div class="card-footer">
                <span class="card-requester">↳ {requester}</span>
                {btn_html}
            </div>
        </div>
    </a>
    """

def render_member_options():
    return "\n".join(f'<option value="{m}">{m}</option>' for m in TEAM_MEMBERS)

def render_board(rows, error=None):
    cards_html = "".join(render_card(r) for r in rows) if rows else '<p class="empty">No requests yet. Be the first to add one 👆</p>'
    member_options = render_member_options()
    error_html = f'<p class="pin-error">{error}</p>' if error else ""
    auto_open_pin = 'openModal("pin-overlay");' if error else ""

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
        .board {{ max-width: 480px; margin: 0 auto; padding: 20px 16px; display: flex; flex-direction: column; gap: 12px; }}
        .card-link {{ text-decoration: none; color: inherit; display: block; }}
        .card {{ background: var(--surface); border-radius: var(--radius); padding: 16px; border: 1px solid var(--border); box-shadow: 0 1px 4px rgba(0,0,0,0.06); animation: slideIn 0.25s ease; transition: box-shadow 0.2s; }}
        .card:active {{ box-shadow: 0 4px 12px rgba(0,0,0,0.1); }}
        @keyframes slideIn {{ from {{ opacity: 0; transform: translateY(8px); }} to {{ opacity: 1; transform: translateY(0); }} }}
        .card-top {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; }}
        .badge {{ font-size: 12px; font-weight: 600; padding: 3px 10px; border-radius: 20px; }}
        .card-date {{ font-size: 11px; color: var(--muted); }}
        .card-title {{ font-family: 'Syne', sans-serif; font-size: 16px; font-weight: 700; line-height: 1.35; margin-bottom: 6px; }}
        .card-body {{ font-size: 14px; color: var(--muted); line-height: 1.5; margin-bottom: 10px; }}
        .card-image {{ width: 100%; border-radius: 10px; margin-bottom: 10px; object-fit: cover; max-height: 200px; }}
        .card-footer {{ border-top: 1px solid var(--border); padding-top: 10px; margin-top: 6px; display: flex; justify-content: space-between; align-items: center; }}
        .card-requester {{ font-size: 13px; font-weight: 500; color: var(--forest2); }}
        .btn-advance {{ font-size: 12px; font-weight: 600; color: var(--forest); background: none; border: 1.5px solid var(--forest); border-radius: 20px; padding: 5px 12px; cursor: pointer; }}
        .done-label {{ font-size: 12px; color: #10B981; font-weight: 600; }}
        .empty {{ text-align: center; color: var(--muted); font-size: 15px; padding: 40px 0; }}
        .fab {{ position: fixed; bottom: 28px; right: 24px; width: 58px; height: 58px; border-radius: 50%; background: var(--forest); color: white; font-size: 28px; border: none; cursor: pointer; display: flex; align-items: center; justify-content: center; box-shadow: 0 4px 16px rgba(27,67,50,0.4); z-index: 50; }}
        .overlay {{ display: none; position: fixed; inset: 0; background: rgba(0,0,0,0.45); z-index: 100; align-items: flex-end; justify-content: center; }}
        .overlay.open {{ display: flex; }}
        .sheet {{ background: var(--surface); width: 100%; max-width: 480px; border-radius: 24px 24px 0 0; padding: 24px 20px 40px; animation: sheetUp 0.3s cubic-bezier(0.34,1.56,0.64,1); }}
        @keyframes sheetUp {{ from {{ transform: translateY(100%); }} to {{ transform: translateY(0); }} }}
        .sheet-handle {{ width: 40px; height: 4px; background: var(--border); border-radius: 2px; margin: 0 auto 20px; }}
        .sheet h2 {{ font-family: 'Syne', sans-serif; font-size: 20px; font-weight: 800; margin-bottom: 20px; }}
        .field {{ margin-bottom: 16px; }}
        label {{ display: block; font-size: 13px; font-weight: 600; color: var(--muted); text-transform: uppercase; letter-spacing: 0.5px; margin-bottom: 6px; }}
        select, input[type="text"], input[type="password"], textarea {{ width: 100%; padding: 13px 14px; border: 1.5px solid var(--border); border-radius: 12px; font-family: 'DM Sans', sans-serif; font-size: 15px; color: var(--ink); background: var(--bg); outline: none; transition: border-color 0.2s; -webkit-appearance: none; }}
        select:focus, input:focus, textarea:focus {{ border-color: var(--forest2); }}
        textarea {{ resize: none; height: 90px; }}
        .file-label {{ display: flex; align-items: center; gap: 10px; padding: 13px 14px; border: 1.5px dashed var(--border); border-radius: 12px; background: var(--bg); cursor: pointer; font-size: 14px; color: var(--muted); }}
        input[type="file"] {{ display: none; }}
        .file-label.has-file {{ border-color: var(--forest2); color: var(--forest2); }}
        .btn-submit {{ width: 100%; padding: 16px; background: var(--forest); color: white; font-family: 'Syne', sans-serif; font-size: 16px; font-weight: 700; border: none; border-radius: 14px; cursor: pointer; margin-top: 4px; }}
        .pin-error {{ color: #EF4444; font-size: 13px; margin-bottom: 12px; font-weight: 500; }}
    </style>
</head>
<body>
    <header>
        <div class="header-inner">
            <h1>Request Board</h1>
        </div>
        <div class="header-inner" style="margin-top:4px;">
            <p>{len(rows)} request{"s" if len(rows) != 1 else ""} total</p>
        </div>
    </header>
    <div class="board">{cards_html}</div>
    <button class="fab" onclick="openModal('submit-overlay')">+</button>

    <!-- Submit Modal -->
    <div class="overlay" id="submit-overlay" onclick="closeOnBg(event,'submit-overlay')">
        <div class="sheet">
            <div class="sheet-handle"></div>
            <h2>New Request</h2>
            <form method="POST" action="/submit" enctype="multipart/form-data">
                <div class="field">
                    <label>Who are you?</label>
                    <select name="requester" required>
                        <option value="" disabled selected>Select your name</option>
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
                    <label>Attach Image (optional)</label>
                    <label class="file-label" id="file-label" for="image-input">📎 Tap to attach a screenshot</label>
                    <input type="file" id="image-input" name="image" accept="image/*">
                </div>
                <button type="submit" class="btn-submit">Submit Request →</button>
            </form>
        </div>
    </div>

    <!-- PIN Modal -->
    <div class="overlay" id="pin-overlay" onclick="closeOnBg(event,'pin-overlay')">
        <div class="sheet">
            <div class="sheet-handle"></div>
            <h2 id="pin-title">Move to In Progress</h2>
            {error_html}
            <form method="POST" action="/advance">
                <input type="hidden" name="request_id" id="pin-request-id">
                <div class="field">
                    <label>Enter your PIN</label>
                    <input type="password" name="pin" placeholder="••••" maxlength="4" required>
                </div>
                <button type="submit" class="btn-submit">Confirm →</button>
            </form>
        </div>
    </div>

    <script>
        function openModal(id) {{ document.getElementById(id).classList.add('open'); }}
        function closeOnBg(e, id) {{ if (e.target === document.getElementById(id)) document.getElementById(id).classList.remove('open'); }}
        function showPinModal(requestId, nextStatus) {{
            document.getElementById('pin-request-id').value = requestId;
            document.getElementById('pin-title').textContent = 'Move to ' + nextStatus;
            openModal('pin-overlay');
        }}
        document.getElementById('image-input').addEventListener('change', function() {{
            const label = document.getElementById('file-label');
            if (this.files.length > 0) {{
                label.textContent = '✅ ' + this.files[0].name;
                label.classList.add('has-file');
            }}
        }});
        {auto_open_pin}
    </script>
</body>
</html>"""

# ──────────────────────────────────────────
# DETAIL PAGE
# ──────────────────────────────────────────

def render_detail(row, error=None):
    rid, title, body, requester, status, created_at, image_url = row
    icon, color, bg = STATUS_STYLES.get(status, ("⚪", "#6B7280", "#F3F4F6"))
    date_str = created_at.strftime("%d %B %Y, %I:%M %p")
    error_html = f'<p class="pin-error">{error}</p>' if error else ""
    auto_open_pin = 'openModal("pin-overlay");' if error else ""

    body_section = f"""
    <div class="detail-section">
        <p class="detail-label">Description</p>
        <p class="detail-text">{body}</p>
    </div>
    """ if body else ""

    image_section = f"""
    <div class="detail-section">
        <p class="detail-label">Attachment</p>
        <img class="detail-image" src="{image_url}" alt="attachment">
    </div>
    """ if image_url else ""

    if status != "Done":
        next_s = get_next_status(status)
        action_btn = f'<button class="btn-action" onclick="openModal(\'pin-overlay\')">Move to {next_s} →</button>'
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
        .detail-badge {{ display: inline-flex; align-items: center; gap: 6px; font-size: 13px; font-weight: 600; padding: 5px 14px; border-radius: 20px; margin-bottom: 16px; }}
        .detail-title {{ font-family: 'Syne', sans-serif; font-size: 24px; font-weight: 800; line-height: 1.25; margin-bottom: 8px; }}
        .detail-meta {{ font-size: 13px; color: var(--muted); margin-bottom: 24px; }}
        .detail-meta span {{ color: var(--forest2); font-weight: 600; }}
        .detail-section {{ background: var(--surface); border-radius: var(--radius); padding: 16px; border: 1px solid var(--border); margin-bottom: 12px; }}
        .detail-label {{ font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.6px; color: var(--muted); margin-bottom: 8px; }}
        .detail-text {{ font-size: 15px; line-height: 1.6; color: var(--ink); }}
        .detail-image {{ width: 100%; border-radius: 10px; object-fit: cover; }}
        .btn-action {{ width: 100%; padding: 16px; background: var(--forest); color: white; font-family: 'Syne', sans-serif; font-size: 16px; font-weight: 700; border: none; border-radius: 14px; cursor: pointer; margin-top: 12px; }}
        .done-banner {{ background: #D1FAE5; color: #065F46; font-weight: 600; font-size: 14px; padding: 14px; border-radius: 14px; text-align: center; margin-top: 12px; }}
        .overlay {{ display: none; position: fixed; inset: 0; background: rgba(0,0,0,0.45); z-index: 100; align-items: flex-end; justify-content: center; }}
        .overlay.open {{ display: flex; }}
        .sheet {{ background: var(--surface); width: 100%; max-width: 480px; border-radius: 24px 24px 0 0; padding: 24px 20px 40px; animation: sheetUp 0.3s cubic-bezier(0.34,1.56,0.64,1); }}
        @keyframes sheetUp {{ from {{ transform: translateY(100%); }} to {{ transform: translateY(0); }} }}
        .sheet-handle {{ width: 40px; height: 4px; background: var(--border); border-radius: 2px; margin: 0 auto 20px; }}
        .sheet h2 {{ font-family: 'Syne', sans-serif; font-size: 20px; font-weight: 800; margin-bottom: 20px; }}
        .field {{ margin-bottom: 16px; }}
        label {{ display: block; font-size: 13px; font-weight: 600; color: var(--muted); text-transform: uppercase; letter-spacing: 0.5px; margin-bottom: 6px; }}
        input[type="password"] {{ width: 100%; padding: 13px 14px; border: 1.5px solid var(--border); border-radius: 12px; font-family: 'DM Sans', sans-serif; font-size: 15px; color: var(--ink); background: var(--bg); outline: none; -webkit-appearance: none; }}
        input[type="password"]:focus {{ border-color: var(--forest2); }}
        .btn-submit {{ width: 100%; padding: 16px; background: var(--forest); color: white; font-family: 'Syne', sans-serif; font-size: 16px; font-weight: 700; border: none; border-radius: 14px; cursor: pointer; }}
        .pin-error {{ color: #EF4444; font-size: 13px; margin-bottom: 12px; font-weight: 500; }}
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
        <span class="detail-badge" style="color:{color};background:{bg};">{icon} {status}</span>
        <h2 class="detail-title">{title}</h2>
        <p class="detail-meta">Requested by <span>{requester}</span> · {date_str}</p>

        {body_section}
        {image_section}
        {action_btn}
    </div>

    <!-- PIN Modal -->
    <div class="overlay" id="pin-overlay" onclick="closeOnBg(event,'pin-overlay')">
        <div class="sheet">
            <div class="sheet-handle"></div>
            <h2>Move to {get_next_status(status) if status != 'Done' else 'Done'}</h2>
            {error_html}
            <form method="POST" action="/advance">
                <input type="hidden" name="request_id" value="{rid}">
                <input type="hidden" name="from_detail" value="1">
                <div class="field">
                    <label>Enter your PIN</label>
                    <input type="password" name="pin" placeholder="••••" maxlength="4" required>
                </div>
                <button type="submit" class="btn-submit">Confirm →</button>
            </form>
        </div>
    </div>

    <script>
        function openModal(id) {{ document.getElementById(id).classList.add('open'); }}
        function closeOnBg(e, id) {{ if (e.target === document.getElementById(id)) document.getElementById(id).classList.remove('open'); }}
        {auto_open_pin}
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
def index():
    rows = get_all_requests()
    return render_board(rows)

@app.get("/request/{request_id}", response_class=HTMLResponse)
def detail(request_id: int):
    row = get_request_by_id(request_id)
    if not row:
        return RedirectResponse("/")
    return render_detail(row)

@app.post("/submit")
async def submit_request(
    title:     str        = Form(...),
    body:      str        = Form(""),
    requester: str        = Form(...),
    image:     UploadFile = File(None),
):
    image_url = None
    if image and image.filename:
        contents = await image.read()
        result = cloudinary.uploader.upload(contents, folder="request_board")
        image_url = result.get("secure_url")
    save_request(title.strip(), body.strip(), requester, image_url)
    return RedirectResponse("/", status_code=303)

@app.post("/advance")
def advance_request(
    request_id:  int = Form(...),
    pin:         str = Form(...),
    from_detail: int = Form(0),
):
    if pin != ADMIN_PIN:
        if from_detail:
            row = get_request_by_id(request_id)
            return HTMLResponse(render_detail(row, error="Wrong PIN. Try again."))
        else:
            rows = get_all_requests()
            return HTMLResponse(render_board(rows, error="Wrong PIN. Try again."))
    advance_status(request_id)
    if from_detail:
        return RedirectResponse(f"/request/{request_id}", status_code=303)
    return RedirectResponse("/", status_code=303)
