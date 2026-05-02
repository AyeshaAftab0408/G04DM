import re, os

OUTPUT = "/home/claude/templates"
os.makedirs(OUTPUT, exist_ok=True)

# ── NEW SIDEBAR CSS ──────────────────────────────────────────────────────────
SIDEBAR_CSS = """
  /* ── UNIFIED ADMIN SIDEBAR ── */
  .sidebar{position:fixed;top:0;left:0;bottom:0;width:220px;background:#111;border-right:1px solid #1e1e1e;display:flex;flex-direction:column;z-index:100;}
  .sidebar-brand{padding:24px 20px;border-bottom:1px solid #1e1e1e;}
  .sidebar-brand a{font-family:'Bebas Neue',sans-serif;font-size:26px;letter-spacing:0.08em;color:#fff;text-decoration:none;display:block;}
  .sidebar-brand a span{color:#e63312;}
  .sidebar-brand small{display:block;font-family:'DM Mono',monospace;font-size:9px;letter-spacing:0.15em;text-transform:uppercase;color:#444;margin-top:2px;}
  .sidebar-role{margin:12px 16px;background:rgba(230,51,18,0.12);border:1px solid rgba(230,51,18,0.2);border-radius:4px;padding:6px 12px;font-family:'DM Mono',monospace;font-size:10px;letter-spacing:0.12em;text-transform:uppercase;color:#e63312;text-align:center;}
  .nav-section{padding:16px 0;border-bottom:1px solid #1e1e1e;}
  .nav-section-label{padding:0 20px 8px;font-family:'DM Mono',monospace;font-size:9px;letter-spacing:0.15em;;color:#333;}
  .nav-link{display:flex;align-items:center;gap:10px;padding:9px 20px;color:#666;text-decoration:none;font-size:13px;font-weight:500;transition:all 0.15s;position:relative;}
  .nav-link:hover{color:#f0f0f0;background:rgba(255,255,255,0.03);}
  .nav-link.active{color:#fff;background:rgba(230,51,18,0.08);}
  .nav-link{text-transform:none !important;}
  .nav-link.active::before{content:'';position:absolute;left:0;top:0;bottom:0;width:2px;background:#e63312;}
  .nav-icon{font-size:15px;width:20px;text-align:center;}
  .sidebar-footer{margin-top:auto;padding:20px;border-top:1px solid #1e1e1e;}
  .back-home{display:block;text-align:center;background:#161616;border:1px solid #252525;color:#555;font-family:'DM Mono',monospace;font-size:10px;letter-spacing:0.1em;text-transform:uppercase;padding:8px;border-radius:4px;text-decoration:none;transition:all 0.2s;}
  .back-home:hover{color:#f0f0f0;border-color:#333;}
"""

# ── NEW SIDEBAR HTML (parameterised by active_page key) ─────────────────────
def sidebar_html(active):
    def a(key, icon, label, href):
        cls = ' active' if active == key else ''
        return f'<a href="{href}" class="nav-link{cls}"><span class="nav-icon">{icon}</span> {label}</a>'
    return f"""
<aside class="sidebar">
  <div class="sidebar-brand">
    <a href="/admin_dashboard" style="color: red;">GO4DM</a>
    <small>Disaster Management</small>
  </div>
  <div class="sidebar-role">🛡 Admin Access</div>
  <div class="nav-section">
    <div class="nav-section-label">Operations</div>
    {a('dashboard','📊','Dashboard','/admin_dashboard')}
    {a('queue','🚨','Rescue Queue','/queue')}
    {a('assignments','📋','Assign Teams','/assignments')}
    {a('allocations','📦','Allocate Resources','/allocations')}
  </div>
  <div class="nav-section">
    <div class="nav-section-label">Management</div>
    {a('admin','🛡','Admins','/admin')}
    {a('array','👥','Citizens','/array')}
    {a('stack','🏥','Resources','/stack')}
    {a('teams','🚑','Teams','/teams')}
    {a('linkedlist','🔗','Volunteers','/linkedlist')}
  </div>
  <div class="nav-section">
    <div class="nav-section-label">Analytics</div>
    {a('views','🔍','Database Views','/views')}
  </div>
  <div class="sidebar-footer">
    <a href="/" class="back-home">← Back to Home</a>
  </div>
</aside>"""

# ── HELPERS ──────────────────────────────────────────────────────────────────
def strip_old_sidebar_css(css_block):
    """Remove old .sidebar / .sidebar-logo / .nav-links / .nav-section rules."""
    patterns = [
        r'\.sidebar\b[^}]*\}',
        r'\.sidebar-logo[^}]*\}',
        r'\.nav-links[^}]*\}',
        r'\.nav-links\s+a[^}]*\}',
        r'\.nav-links\s+a[^}]*:[^}]*\}',
        r'\.nav-section\b(?!\-label)[^}]*\}',
    ]
    for p in patterns:
        css_block = re.sub(p, '', css_block, flags=re.DOTALL)
    return css_block

def inject_sidebar_css(html, extra_css):
    """Append new CSS just before closing </style>."""
    return html.replace('</style>', extra_css + '\n  </style>', 1)

def replace_sidebar_html(html, new_sidebar, old_margin='230px', new_margin='220px'):
    """Replace everything from <div class="sidebar"> … </div> (the old sidebar)
       with the new <aside> sidebar. Also fix .main margin-left."""
    # Handle both <div class="sidebar"> and <aside class="sidebar">
    html = re.sub(
        r'<(?:div|aside)\s+class="sidebar">.*?</(?:div|aside)>',
        new_sidebar, html, count=1, flags=re.DOTALL
    )
    # Fix margin-left on .main
    html = html.replace(f'margin-left:{old_margin}', f'margin-left:{new_margin}')
    html = html.replace(f'margin-left: {old_margin}', f'margin-left:{new_margin}')
    return html

def fix_dashboard_link(html):
    """Replace href="/" in sidebar links with /admin_dashboard."""
    # Only in nav-link hrefs pointing to "/"
    return html.replace('href="/"', 'href="/admin_dashboard"', 1) if False else html

def process(filename, active_key):
    src = f"/mnt/user-data/uploads/{filename}"
    dst = f"{OUTPUT}/{filename}"
    with open(src, 'r', encoding='utf-8') as f:
        html = f.read()
    html = inject_sidebar_css(html, SIDEBAR_CSS)
    html = replace_sidebar_html(html, sidebar_html(active_key))
    with open(dst, 'w', encoding='utf-8') as f:
        f.write(html)
    print(f"✓ {filename}")

# Process all 9 admin pages
process("admin.html",       "admin")
process("allocations.html", "allocations")
process("array.html",       "array")
process("assignments.html", "assignments")
process("linkedlist.html",  "linkedlist")
process("queue.html",       "queue")
process("stack.html",       "stack")
process("teams.html",       "teams")
process("views.html",       "views")

# home.html, landing.html, citizenportal.html already correct — just copy
import shutil
for f in ["home.html", "landing.html", "citizenportal.html"]:
    shutil.copy(f"/mnt/user-data/uploads/{f}", f"{OUTPUT}/{f}")
    print(f"✓ {f} (copied as-is)")

print("\nAll done.")