"""Draws assets/profile.svg: one animated developer-terminal profile card with live GitHub data.

Sections that update automatically (via GitHub GraphQL API when GH_TOKEN is set):
  - Avatar image (embedded as base64, falls back to a geometric identicon)
  - KPI strip (commits this year, merged PRs, total stars, best streak)
  - 31-day contribution bar chart + streak & totals panel
  - Top languages by bytes + open source merged PRs breakdown
  - Commit milestone progress bar + latest 4 commits
  - Sync timestamp in the footer

Sections that are edited manually in this file:
  - USER, PROJECTS, STACK, and the hero bio text inside render()

No third-party packages required (Python 3.12 stdlib only).
"""
import base64
import collections
import datetime as dt
import hashlib
import json
import os
import pathlib
import sys
import urllib.request
from xml.sax.saxutils import escape

# --- Config & Palette (obsidian-slate + emerald / cyan / amber) ---------------
USER = "Mahmoud7111"
DISPLAY_NAME = "MAHMOUD SAYED"
OUT = pathlib.Path(__file__).resolve().parents[1] / "assets" / "profile.svg"

BG = "#0b0f14"       # outer card canvas
PANEL = "#111821"    # elevated inner cards / badges
LINE = "#1e293b"     # subtle borders & dashed dividers
INK = "#f1f5f9"      # primary bright text
MUTED = "#94a3b8"    # secondary descriptions
DIM = "#64748b"      # micro labels / timestamps
FAINT = "#475569"    # footer text

EMERALD = "#34d399"  # primary accent
CYAN = "#38bdf8"     # secondary accent
AMBER = "#f59e0b"    # status accent (in progress)
VIOLET = "#a78bfa"   # KPI highlight accent

SANS = "'Segoe UI',Ubuntu,Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,Consolas,monospace"

# 5x7 bitmap pixel font: each glyph is 7 dot-separated integers (5 bits per row).
G = dict(zip(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789> -",
    """14.17.17.31.17.17.17 30.17.17.30.17.17.30 14.17.16.16.16.17.14 30.17.17.17.17.17.30
31.16.16.30.16.16.31 31.16.16.30.16.16.16 14.17.16.23.17.17.15 17.17.17.31.17.17.17 14.4.4.4.4.4.14 7.2.2.2.2.18.12
17.18.20.24.20.18.17 16.16.16.16.16.16.31 17.27.21.21.17.17.17 17.25.21.19.17.17.17 14.17.17.17.17.17.14 30.17.17.30.16.16.16
14.17.17.17.21.18.13 30.17.17.30.20.18.17 15.16.16.14.1.1.30 31.4.4.4.4.4.4 17.17.17.17.17.17.14 17.17.17.17.17.10.4
17.17.17.21.21.21.10 17.17.10.4.10.17.17 17.17.10.4.4.4.4 31.1.2.4.8.16.31 14.17.19.21.25.17.14 4.12.4.4.4.4.14
14.17.1.2.4.8.31 31.2.4.2.1.17.14 2.6.10.18.31.2.2 31.16.30.1.1.17.14 6.8.16.30.17.17.14 31.1.2.4.8.8.8
14.17.17.14.17.17.14 14.17.17.15.1.2.12 8.4.2.1.2.4.8""".split()
))
G.update({" ": "0.0.0.0.0.0.0", "-": "0.0.0.31.0.0.0"})

# Fallback colors for languages if GitHub omits one.
LANG_COLORS = [EMERALD, CYAN, AMBER, VIOLET, "#f472b6", "#fb7185"]

# --- Manual Content -----------------------------------------------------------
# Format: (title, description_line_1, description_line_2, tech_label, status_label, accent_color)
# Layout expects 6 cards in a 2-column grid (3 rows). If you add or remove rows,
# shift the y-coordinates for "stack", "total commits", "footer", and SVG height in render().
PROJECTS = [
    ("Van Der Linde", "Luxury watch store with a 3D", "configurator and AI chatbot. I lead.", "React, MongoDB", "Live", EMERALD),
    ("TypeFlow", "Typing tutor that adapts to speed", "and accuracy. I built the database.", "Next.js, Prisma", "In progress", AMBER),
    ("MIU Guide", "Redesign of the MIU university", "portal on a design-token system.", "React, Vite", "Web app", CYAN),
    ("Portfolio", "Terminal-style site with an AI", "chatbot behind a rate-limited proxy.", "React, Groq", "Live", EMERALD),
    ("Fraud Detection", "Flags risky e-commerce orders", "from transaction and location data.", "Python, pandas", "DEPI capstone", VIOLET),
    ("Padel Booking", "Court booking and reminders for", "a fictional club. Concept build.", "Web app", "In progress", AMBER),
]

# Format: (category_label, [tool_badges]) — 5 rows fit inside the Stack section.
STACK = [
    ("web", ["React", "Next.js", "Vite", "Node.js", "Express", "Framer Motion"]),
    ("data", ["pandas", "NumPy", "scikit-learn", "Web scraping", "CRISP-DM"]),
    ("databases", ["PostgreSQL", "Prisma", "MongoDB", "MySQL"]),
    ("languages", ["TypeScript", "JavaScript", "Python", "C++", "Java", "SQL"]),
    ("tools", ["Claude Code", "Antigravity", "Git", "Docker", "CI/CD", "Jira"]),
]


# --- SVG Primitives -----------------------------------------------------------
def text(s, x, y, size=13, fill=MUTED, weight=400, font=SANS, anchor="start", extra=""):
    """Emit an XML-escaped SVG <text> element."""
    return (
        f'<text x="{x}" y="{y}" font-family="{font}" font-size="{size}" '
        f'font-weight="{weight}" fill="{fill}" text-anchor="{anchor}" {extra}>{escape(str(s))}</text>'
    )


def rect(x, y, w, h, fill, rx=0, extra=""):
    """Emit an SVG <rect> element with optional corner radius and extra attributes."""
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" {extra}/>'


def panel(x, y, w, h, rx=8, fill=PANEL, stroke=LINE):
    """Draw a rounded card panel with a hairline border."""
    return rect(x, y, w, h, fill, rx, f'stroke="{stroke}" stroke-width="1"')


def hline(y, x1=26, x2=834, color=LINE):
    """Draw a crisp dashed horizontal divider line."""
    return f'<path d="M{x1} {y}H{x2}" stroke="{color}" stroke-dasharray="4 5"/>'


def vline(x, y1, y2, color=LINE):
    """Draw a crisp dashed vertical divider line."""
    return f'<path d="M{x} {y1}V{y2}" stroke="{color}" stroke-dasharray="4 5"/>'


def pixel(s, x, y, z, fill):
    """Render string `s` using the 5x7 bitmap font G as a single <path> (z = pixel size)."""
    d = "".join(
        f"M{x + (i * 6 + c) * z} {y + r * z}h{z}v{z}h-{z}z"
        for i, ch in enumerate(str(s).upper())
        for r, bits in enumerate(G.get(ch, G[" "]).split("."))
        for c in range(5)
        if int(bits) >> (4 - c) & 1
    )
    return f'<path fill="{fill}" d="{d}"/>'


def identicon(seed, x, y, cell, color):
    """Generate a deterministic 7x7 horizontally mirrored identicon from SHA-256(seed)."""
    h = hashlib.sha256(seed.encode()).digest()
    return "".join(
        rect(x + cx * cell, y + r * cell, cell, cell, color, rx=1)
        for r in range(7)
        for c in range(4)
        if h[r * 4 + c] % 2
        for cx in {c, 6 - c}
    )


def section_label(title, subtitle, x, y):
    """Render an uppercase monospace section label with an optional muted suffix."""
    s = text(title, x, y, 11, INK, 700, MONO)
    if subtitle:
        offset = x + len(title) * 7.2 + 8
        s += text(f"·  {subtitle}", round(offset, 1), y, 11, DIM, 400, MONO)
    return s


def fmt_milestone(n):
    """Pick the next clean commit milestone above `n` (500, 1K, 2K, 5K, ...)."""
    for m in (250, 500, 1000, 2000, 3000, 5000, 10000):
        if n < m:
            label = f"{m // 1000}K" if m >= 1000 else str(m)
            return m, label
    m = ((n // 5000) + 1) * 5000
    return m, f"{m // 1000}K"


def fmt_short_date(iso_date):
    """Convert 'YYYY-MM-DD' into 'nov 28'."""
    try:
        return dt.date.fromisoformat(iso_date).strftime("%b %d").lower()
    except Exception:
        return iso_date


# --- Live Data Fetching -------------------------------------------------------
def fetch():
    """Fetch live GitHub stats, languages, PRs, calendar, and commits via GraphQL API.

    Returns None when GH_TOKEN is not set so offline local renders still work.
    """
    token = os.getenv("GH_TOKEN")
    if not token:
        return None

    q = """query($u:String!){
      user(login:$u){
        mergedPRs:pullRequests(states:MERGED){totalCount}
        prRepos:pullRequests(states:MERGED,first:60,orderBy:{field:CREATED_AT,direction:DESC}){
          nodes{repository{nameWithOwner stargazerCount isPrivate}}
        }
        repositories(first:100,ownerAffiliations:OWNER,privacy:PUBLIC,isFork:false,orderBy:{field:PUSHED_AT,direction:DESC}){
          totalCount
          nodes{
            name
            stargazerCount
            languages(first:8,orderBy:{field:SIZE,direction:DESC}){
              edges{size node{name color}}
            }
          }
        }
        recent:repositories(first:8,ownerAffiliations:OWNER,privacy:PUBLIC,isFork:false,orderBy:{field:PUSHED_AT,direction:DESC}){
          nodes{
            name
            defaultBranchRef{
              target{
                ... on Commit{
                  history(first:10){
                    nodes{messageHeadline committedDate author{user{login}}}
                  }
                }
              }
            }
          }
        }
        contributionsCollection{
          totalCommitContributions
          contributionCalendar{
            totalContributions
            weeks{
              contributionDays{date weekday contributionCount}
            }
          }
        }
      }
    }"""

    req = urllib.request.Request(
        "https://api.github.com/graphql",
        json.dumps({"query": q, "variables": {"u": USER}}).encode(),
        {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": f"{USER}-profile-readme",
        },
    )
    res = json.load(urllib.request.urlopen(req, timeout=20))
    if res.get("errors"):
        sys.exit(res["errors"])

    u = res["data"]["user"]
    col = u["contributionsCollection"]

    # Flatten contribution calendar into chronological daily entries.
    days = sorted(
        (d["date"], d["contributionCount"])
        for w in col["contributionCalendar"]["weeks"]
        for d in w["contributionDays"]
    )
    counts = [c for _, c in days]
    run = best = 0
    for n in counts:
        run = run + 1 if n else 0
        best = max(best, run)
    cur = 0
    for n in reversed(counts if counts and counts[-1] else counts[:-1]):  # empty today keeps streak
        if not n:
            break
        cur += 1

    last_31 = days[-31:]

    # Aggregate language bytes across public, non-fork owned repositories.
    lang_bytes = collections.Counter()
    lang_color = {}
    for repo in u["repositories"]["nodes"]:
        for edge in (repo.get("languages") or {}).get("edges") or []:
            name = edge["node"]["name"]
            lang_bytes[name] += edge["size"]
            if edge["node"].get("color"):
                lang_color[name] = edge["node"]["color"]
    total_bytes = sum(lang_bytes.values()) or 1
    top_langs = [
        (name, sz * 100.0 / total_bytes, lang_color.get(name, LANG_COLORS[i % len(LANG_COLORS)]))
        for i, (name, sz) in enumerate(lang_bytes.most_common(6))
    ]

    # Count merged PRs per public repository (prefer external repos if available).
    ext_prs = collections.Counter()
    all_prs = collections.Counter()
    repo_stars = {}
    for node in (u.get("prRepos") or {}).get("nodes") or []:
        repo = node.get("repository")
        if not repo or repo.get("isPrivate"):
            continue
        rname = repo["nameWithOwner"]
        all_prs[rname] += 1
        repo_stars[rname] = repo.get("stargazerCount", 0)
        if not rname.lower().startswith(f"{USER.lower()}/"):
            ext_prs[rname] += 1
    pr_source = ext_prs if ext_prs else all_prs
    top_pr_repos = [(r, repo_stars.get(r, 0), cnt) for r, cnt in pr_source.most_common(3)]

    # Keep only commits authored by USER and exclude the profile README repo itself.
    commits = []
    for r in u["recent"]["nodes"]:
        if r["name"].lower() == USER.lower() or not r.get("defaultBranchRef"):
            continue
        target = r["defaultBranchRef"].get("target") or {}
        for c in (target.get("history") or {}).get("nodes") or []:
            login = ((c.get("author") or {}).get("user") or {}).get("login")
            if login == USER:
                commits.append((c["committedDate"], r["name"], c["messageHeadline"]))

    return {
        "commits": col["totalCommitContributions"],
        "prs": u["mergedPRs"]["totalCount"],
        "stars": sum(r["stargazerCount"] for r in u["repositories"]["nodes"]),
        "public_repos": u["repositories"]["totalCount"],
        "best": best,
        "current": cur,
        "year": col["contributionCalendar"]["totalContributions"],
        "last_31": last_31,
        "langs": top_langs,
        "top_pr_repos": top_pr_repos,
        "log": sorted(commits, reverse=True)[:4],
    }


def avatar():
    """Download GitHub avatar and embed it as a base64 data URI; fall back to an identicon."""
    try:
        req = urllib.request.Request(
            f"https://github.com/{USER}.png?size=240",
            headers={"User-Agent": f"{USER}-profile-readme"},
        )
        raw = urllib.request.urlopen(req, timeout=15).read()
        kind = "png" if raw[:4] == b"\x89PNG" else "jpeg"
        return (
            f'<image x="712" y="58" width="114" height="114" clip-path="url(#av-clip)" '
            f'href="data:image/{kind};base64,{base64.b64encode(raw).decode()}"/>'
        )
    except Exception:
        return identicon(USER, 720, 66, 14, EMERALD)


# --- Layout Assembly ----------------------------------------------------------
def render(data, face):
    """Assemble all SVG sections vertically into a single 860x1540 card."""
    d = data or {}
    now = dt.datetime.now(dt.timezone.utc)
    synced_short = now.strftime("%b %d").lower()
    synced_full = now.strftime("%Y-%m-%d %H:%M utc")

    defs = f"""<defs>
      <linearGradient id="accent-top" x1="0" y1="0" x2="1" y2="0">
        <stop offset="0%" stop-color="{EMERALD}"/>
        <stop offset="55%" stop-color="{CYAN}"/>
        <stop offset="100%" stop-color="{AMBER}"/>
      </linearGradient>
      <linearGradient id="bar-grad" x1="0" y1="1" x2="0" y2="0">
        <stop offset="0%" stop-color="{CYAN}"/>
        <stop offset="100%" stop-color="{EMERALD}"/>
      </linearGradient>
      <linearGradient id="mile-grad" x1="0" y1="0" x2="1" y2="0">
        <stop offset="0%" stop-color="{EMERALD}"/>
        <stop offset="100%" stop-color="{CYAN}"/>
      </linearGradient>
      <clipPath id="av-clip"><rect x="712" y="58" width="114" height="114" rx="10"/></clipPath>
    </defs>"""

    # Outer canvas
    b = rect(1, 1, 858, 1538, BG, 12, f'stroke="{LINE}" stroke-width="1"')
    b += rect(1, 1, 858, 3, "url(#accent-top)", 2)

    # 1. Top micro-bar (y: 0..42)
    b += f'<circle cx="28" cy="23" r="3.5" fill="{EMERALD}" class="pulse"/>'
    b += text(USER, 40, 27, 12, INK, 700, MONO)
    b += text("~/profile  ·  gh-actions", 834, 27, 11, DIM, 400, MONO, "end")
    b += hline(44)

    # 2. Hero / About section (y: 44..198) — edit bio text directly below
    b += pixel(DISPLAY_NAME, 26, 66, 5, INK)
    b += text("AI student at MIU  ·  Full-stack web developer.", 26, 126, 14, INK)
    b += text("Completed the DEPI IBM Data Scientist program.", 26, 148, 13, MUTED)
    b += text("> open to freelance web projects", 26, 178, 12, EMERALD, 400, MONO)
    b += rect(260, 168, 7, 13, EMERALD, extra='class="blink"')
    # Framed avatar with corner brackets
    b += rect(710, 56, 118, 118, PANEL, 11, f'stroke="{LINE}"') + face
    b += (
        f'<path d="M706 72V52H726 M812 52H832V72 M706 158V178H726 M812 178H832V158" '
        f'fill="none" stroke="{EMERALD}" stroke-width="2" stroke-linecap="round"/>'
    )
    b += hline(198)

    # 3. KPI stats strip (y: 214..286)
    kpis = [
        ("commits", "COMMITS THIS YEAR", EMERALD, ""),
        ("prs", "MERGED PRS", CYAN, ""),
        ("stars", "TOTAL STARS", AMBER, ""),
        ("best", "BEST STREAK", VIOLET, "D"),
    ]
    for i, (k, label, color, suffix) in enumerate(kpis):
        x = 26 + i * 204
        b += panel(x, 214, 194, 72, rx=8)
        b += rect(x + 14, 214, 28, 3, color, rx=1)
        val = str(d.get(k, "-")) + (suffix if d else "")
        b += pixel(val, x + 16, 232, 4, INK)
        b += text(label, x + 16, 274, 10, DIM, 400, MONO)
    b += hline(302)

    # 4. Contributions (31-day vertical bar chart) + Totals / Streaks (y: 302..522)
    last_31 = d.get("last_31") or []
    sum_31 = sum(c for _, c in last_31)
    sub_31 = f"{sum_31} in the last 31 days" if d else "awaiting sync"
    b += section_label("CONTRIBUTIONS", sub_31, 26, 326)
    max_day = max((c for _, c in last_31), default=0)
    peak_idx = next((i for i, (_, c) in enumerate(last_31) if c == max_day and c > 0), -1)
    chart_base = 480
    chart_max_h = 112
    for i in range(31):
        bx = 28 + i * 16
        c = last_31[i][1] if i < len(last_31) else 0
        if c > 0 and max_day > 0:
            bh = max(8, round(c * chart_max_h / max_day))
            b += f'<g class="in" style="animation-delay:{i * .018:.2f}s">'
            b += rect(bx, chart_base - bh, 11, bh, "url(#bar-grad)", rx=2)
            if i == peak_idx:
                b += text(str(c), bx + 5.5, chart_base - bh - 6, 10, INK, 700, MONO, "middle")
            b += "</g>"
        else:
            b += rect(bx, chart_base - 2, 11, 2, LINE, rx=1)
    b += hline(486, 26, 524, LINE)
    start_lbl = fmt_short_date(last_31[0][0]) if last_31 else "-31d"
    b += text(start_lbl, 26, 504, 10, DIM, 400, MONO)
    b += text("today", 524, 504, 10, DIM, 400, MONO, "end")

    b += vline(548, 314, 510)
    b += section_label("TOTALS", "", 572, 326)
    totals_rows = [
        ("year", "contributions (12m)"),
        ("current", "day streak, current"),
        ("best", "day streak, best"),
    ]
    for i, (k, lbl) in enumerate(totals_rows):
        ry = 354 + i * 40
        v = str(d.get(k, "-"))
        b += pixel(v, 572, ry, 3, INK)
        b += text(lbl, 668, ry + 16, 12, MUTED, 400, MONO)
    cur_s = d.get("current", 0)
    best_s = max(d.get("best", 0), 1)
    fill_w = min(192, round(192 * cur_s / best_s)) if d else 0
    b += rect(572, 480, 192, 8, PANEL, rx=4, extra=f'stroke="{LINE}"')
    if fill_w:
        b += rect(572, 480, fill_w, 8, EMERALD, rx=4)
    b += text(f"{cur_s}/{d.get('best', 0)}" if d else "-/-", 834, 488, 11, INK, 700, MONO, "end")
    b += hline(522)

    # 5. Languages (by bytes) + Open Source (merged PRs) (y: 522..724)
    b += section_label("LANGUAGES", "by bytes", 26, 548)
    langs = d.get("langs") or []
    if langs:
        for i, (name, pct, color) in enumerate(langs):
            ly = 576 + i * 24
            b += text(name.lower()[:12], 26, ly + 8, 11, MUTED, 400, MONO)
            b += rect(120, ly, 240, 10, PANEL, rx=3, extra=f'stroke="{LINE}"')
            lw = max(4, round(240 * pct / 100.0))
            b += f'<g class="in" style="animation-delay:{i * .06:.2f}s">{rect(120, ly, lw, 10, color, rx=3)}</g>'
            b += text(f"{pct:.1f}%", 424, ly + 8, 11, INK, 600, MONO, "end")
    else:
        b += text("$ waiting for live language stats", 26, 594, 12, DIM, 400, MONO)

    b += vline(446, 534, 710)
    b += section_label("OPEN SOURCE", "merged prs", 470, 548)
    pr_val = str(d.get("prs", "-"))
    b += pixel(pr_val, 470, 574, 4, INK)
    b += text("merged pull requests", 552, 588, 13, INK, 600)
    repos_cnt = f"{d['public_repos']} public repos" if d else "public non-fork repos"
    b += text(repos_cnt, 552, 606, 11, DIM, 400, MONO)
    pr_repos = d.get("top_pr_repos") or []
    for i, (rname, stars, cnt) in enumerate(pr_repos):
        ry = 640 + i * 24
        short = rname if len(rname) <= 34 else rname[:31] + "..."
        b += text(short, 470, ry, 11, CYAN, 400, MONO)
        b += text(f"{stars}★", 784, ry, 11, DIM, 400, MONO, "end")
        b += text(str(cnt), 834, ry, 11, INK, 700, MONO, "end")
    if not pr_repos:
        b += text("no merged PR breakdown yet", 470, 646, 11, DIM, 400, MONO)
    b += hline(724)

    # 6. Projects Showcase (2x3 grid, y: 724..1084) — edit PROJECTS list at top
    b += section_label("PROJECTS", f"{len(PROJECTS)} selected", 26, 750)
    for i, (title, l1, l2, tech, status, color) in enumerate(PROJECTS):
        px = 26 + (i % 2) * 412
        py = 768 + (i // 2) * 106
        b += f'<g class="in" style="animation-delay:{i * .08:.2f}s">'
        b += panel(px, py, 396, 94, rx=8)
        b += rect(px, py + 12, 3, 70, color, rx=1.5)
        b += rect(px + 14, py + 14, 46, 46, BG, rx=6, extra=f'stroke="{LINE}"')
        b += identicon(title, px + 23, py + 23, 4, color)
        b += text(title, px + 72, py + 28, 14, INK, 700, MONO)
        b += text(l1, px + 72, py + 46, 11.5, MUTED)
        b += text(l2, px + 72, py + 62, 11.5, MUTED)
        b += f'<circle cx="{px + 20}" cy="{py + 78}" r="3" fill="{color}"/>'
        b += text(status, px + 29, py + 82, 10.5, color, 600, MONO)
        b += text(tech, px + 382, py + 82, 10.5, DIM, 400, MONO, "end")
        b += "</g>"
    b += hline(1092)

    # 7. Stack / Toolbox (y: 1092..1262) — edit STACK list at top
    total_tools = sum(len(tools) for _, tools in STACK)
    b += section_label("STACK", f"{total_tools} tools", 26, 1118)
    cat_colors = [EMERALD, CYAN, AMBER, VIOLET, EMERALD]
    for i, (cat, tools) in enumerate(STACK):
        sy = 1138 + i * 26
        c = cat_colors[i % len(cat_colors)]
        b += f'<circle cx="30" cy="{sy + 10}" r="2.5" fill="{c}"/>'
        b += text(cat, 40, sy + 14, 11, MUTED, 600, MONO)
        tx = 136
        for t in tools:
            w = round(len(t) * 7.2) + 20
            b += rect(tx, sy, w, 20, PANEL, rx=5, extra=f'stroke="{LINE}"')
            b += text(t, tx + w / 2, sy + 14, 10.5, INK, 400, MONO, "middle")
            tx += w + 7
    b += hline(1276)

    # 8. Commit milestone bar + Latest commits (y: 1276..1492)
    b += section_label("TOTAL COMMITS", f"past 12 months  ·  synced {synced_short}", 26, 1300)
    commits_yr = d.get("commits", 0)
    milestone, mile_lbl = fmt_milestone(commits_yr)
    b += pixel(str(d.get("commits", "-")), 26, 1318, 4, INK)
    b += text("commits this year", 122, 1338, 12, MUTED, 400, MONO)
    bar_w = 720
    mile_fill = min(bar_w, round(bar_w * commits_yr / milestone)) if d else 0
    b += rect(26, 1356, bar_w, 12, PANEL, rx=3, extra=f'stroke="{LINE}"')
    if mile_fill:
        b += rect(26, 1356, mile_fill, 12, "url(#mile-grad)", rx=3)
    # Subtle quarter tick marks on the milestone bar
    for q in (1, 2, 3):
        qx = 26 + q * bar_w // 4
        b += f'<path d="M{qx} 1356V1368" stroke="{BG}" stroke-width="1.5"/>'
    mile_text = f"{commits_yr}/{mile_lbl}" if d else f"-/{mile_lbl}"
    b += text(mile_text, 834, 1366, 12, INK, 700, MONO, "end")

    log = d.get("log") or []
    for i, (when, repo, msg) in enumerate(log):
        ry = 1402 + i * 22
        msg_cut = msg if len(msg) <= 56 else msg[:53] + "..."
        b += f'<g class="in" style="animation-delay:{.25 + i * .1:.2f}s">'
        b += text(when[:10], 26, ry, 11, DIM, 400, MONO)
        b += text(repo[:22], 112, ry, 11, CYAN, 600, MONO)
        b += text(msg_cut, 290, ry, 11, MUTED, 400, MONO)
        b += "</g>"
    if not log:
        b += text("$ waiting for the first GitHub Actions sync", 26, 1412, 12, EMERALD, 400, MONO)

    # 9. Footer strip (y: 1492..1538)
    b += hline(1494)
    b += text("regenerated every 6h by github actions", 26, 1519, 10, FAINT, 400, MONO)
    b += text(f"last sync {synced_full}", 834, 1519, 10, FAINT, 400, MONO, "end")

    # Inline CSS animations (automatically disabled for reduced-motion preference)
    css = (
        ".in{animation:in .5s ease-out backwards}"
        "@keyframes in{from{opacity:0;transform:translateY(6px)}}"
        ".blink{animation:blink 1.1s steps(1) infinite}"
        "@keyframes blink{50%{opacity:0}}"
        ".pulse{animation:pulse 2.4s ease-in-out infinite}"
        "@keyframes pulse{0%,100%{opacity:1}50%{opacity:.35}}"
        "@media(prefers-reduced-motion:reduce){.in,.blink,.pulse{animation:none}}"
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="860" height="1540" '
        f'viewBox="0 0 860 1540">{defs}<style>{css}</style>{b}</svg>'
    )


if __name__ == "__main__":
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(render(fetch(), avatar()), encoding="utf-8")
