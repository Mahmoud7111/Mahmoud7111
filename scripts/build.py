"""Draws assets/profile.svg: one animated profile card with live GitHub data.

Sections that update automatically (via GitHub GraphQL API when GH_TOKEN is set):
  - Avatar image (embedded as base64, falls back to an identicon)
  - Stats row (commits this year, pull requests, stars, best streak)
  - Activity heatmap (last 38 weeks) + streak counters
  - Latest 5 commits across the 8 most recently pushed public non-fork repos

Sections that are edited manually in this file:
  - USER, PROJECTS, STACK, and the "about" text inside render()
"""
import base64, datetime as dt, hashlib, json, os, pathlib, sys, urllib.request
from xml.sax.saxutils import escape

# --- Config & Theme -----------------------------------------------------------
USER = "Mahmoud7111"
OUT = pathlib.Path(__file__).resolve().parents[1] / "assets" / "profile.svg"

# GitHub dark-theme palette
PANEL, LINE, INK, DIM, GREEN, BLUE, AMBER = "#161b22", "#2d333b", "#e6edf3", "#8b949e", "#3fb950", "#58a6ff", "#e3b341"
SANS = "'Segoe UI',Ubuntu,Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,Consolas,monospace"

# 5x7 bitmap pixel font: each glyph is 7 dot-separated integers, where each
# 5-bit row encodes which pixels are filled (used for headings and big stats).
G = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789> -", """14.17.17.31.17.17.17 30.17.17.30.17.17.30 14.17.16.16.16.17.14 30.17.17.17.17.17.30
31.16.16.30.16.16.31 31.16.16.30.16.16.16 14.17.16.23.17.17.15 17.17.17.31.17.17.17 14.4.4.4.4.4.14 7.2.2.2.2.18.12
17.18.20.24.20.18.17 16.16.16.16.16.16.31 17.27.21.21.17.17.17 17.25.21.19.17.17.17 14.17.17.17.17.17.14 30.17.17.30.16.16.16
14.17.17.17.21.18.13 30.17.17.30.20.18.17 15.16.16.14.1.1.30 31.4.4.4.4.4.4 17.17.17.17.17.17.14 17.17.17.17.17.10.4
17.17.17.21.21.21.10 17.17.10.4.10.17.17 17.17.10.4.4.4.4 31.1.2.4.8.16.31 14.17.19.21.25.17.14 4.12.4.4.4.4.14
14.17.1.2.4.8.31 31.2.4.2.1.17.14 2.6.10.18.31.2.2 31.16.30.1.1.17.14 6.8.16.30.17.17.14 31.1.2.4.8.8.8
14.17.17.14.17.17.14 14.17.17.15.1.2.12 8.4.2.1.2.4.8""".split()))
G.update({" ": "0.0.0.0.0.0.0", "-": "0.0.0.31.0.0.0"})

# --- Manual Content -----------------------------------------------------------
# Format: (title, description_line_1, description_line_2, tech_label, status_label, accent_color)
# Layout expects 6 cards in a 2-column grid (3 rows). If you add or remove rows,
# shift the y-coordinates for "toolbox", "activity", "latest commits", and SVG height in render().
PROJECTS = [("Van Der Linde", "Luxury watch store with a 3D", "configurator and AI chatbot. I lead.", "React, MongoDB", "Live", GREEN),
    ("TypeFlow", "Typing tutor that adapts to speed", "and accuracy. I built the database.", "Next.js, Prisma", "In progress", AMBER),
    ("MIU Guide", "Redesign of the MIU university", "portal on a design-token system.", "React, Vite", "Web app", BLUE),
    ("Portfolio", "Terminal-style site with an AI", "chatbot behind a rate-limited proxy.", "React, Groq", "Live", GREEN),
    ("Fraud Detection", "Flags risky e-commerce orders", "from transaction and location data.", "Python, pandas", "DEPI capstone", BLUE),
    ("Padel Booking", "Court booking and reminders for", "a fictional club. Concept build.", "Web app", "In progress", AMBER)]
# Format: (category_label, [tool_badges]) — max 5 rows to fit the toolbox panel (height=202).
STACK = [("web", ["React", "Next.js", "Vite", "Node.js", "Express", "Framer Motion"]),
    ("data", ["pandas", "NumPy", "scikit-learn", "Web scraping", "CRISP-DM"]),
    ("databases", ["PostgreSQL", "Prisma", "MongoDB", "MySQL"]),
    ("languages", ["TypeScript", "JavaScript", "Python", "C++", "Java", "SQL"]),
    ("tools", ["Claude Code", "Antigravity", "Git", "Docker", "CI/CD", "Jira"])]

# --- SVG Primitives -----------------------------------------------------------
def text(s, x, y, size=13, fill=DIM, weight=400, font=SANS, anchor="start"):
    """Emit an XML-escaped SVG <text> element."""
    return f'<text x="{x}" y="{y}" font-family="{font}" font-size="{size}" font-weight="{weight}" fill="{fill}" text-anchor="{anchor}">{escape(str(s))}</text>'

def rect(x, y, w, h, fill, rx=0, extra=""):
    """Emit an SVG <rect> element with optional corner radius and extra attributes."""
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" {extra}/>'

def panel(x, y, w, h):
    """Draw a rounded card panel with the standard border stroke."""
    return rect(x, y, w, h, PANEL, 8, f'stroke="{LINE}"')

def pixel(s, x, y, z, fill):
    """Render string `s` using the 5x7 bitmap font G as a single <path> (z = pixel size)."""
    d = "".join(f"M{x+(i*6+c)*z} {y+r*z}h{z}v{z}h-{z}z" for i, ch in enumerate(str(s).upper())
        for r, bits in enumerate(G.get(ch, G[" "]).split(".")) for c in range(5) if int(bits) >> (4-c) & 1)
    return f'<path fill="{fill}" d="{d}"/>'

def identicon(seed, x, y, cell, color):
    """Generate a deterministic 7x7 horizontally mirrored identicon from SHA-256(seed)."""
    h = hashlib.sha256(seed.encode()).digest()
    return "".join(rect(x+cx*cell, y+r*cell, cell, cell, color)
        for r in range(7) for c in range(4) if h[r*4+c] % 2 for cx in {c, 6-c})

def heading(label, y):
    """Draw a '> label' pixel heading followed by a dashed divider line."""
    x = 30 + len(label)*18
    return pixel(">", 4, y, 3, GREEN) + pixel(label, 30, y, 3, GREEN) + f'<path d="M{x+12} {y+11}H846" stroke="#484f58" stroke-dasharray="4 6"/>'

# --- Live Data Fetching -------------------------------------------------------
def fetch():
    """Fetch profile stats, contribution calendar, and recent commits via GitHub GraphQL API.

    Returns None when GH_TOKEN is not set so the card can still render with placeholders.
    """
    token = os.getenv("GH_TOKEN")
    if not token: return None
    # Query PR count, stars across up to 100 public non-fork repos, last 10 commits of the
    # 8 most recently pushed public non-fork repos, and the full contribution calendar.
    q = """query($u:String!){user(login:$u){pullRequests{totalCount}
     repositories(first:100,ownerAffiliations:OWNER,privacy:PUBLIC,isFork:false,orderBy:{field:PUSHED_AT,direction:DESC}){
      nodes{name stargazerCount}}
     recent:repositories(first:8,ownerAffiliations:OWNER,privacy:PUBLIC,isFork:false,orderBy:{field:PUSHED_AT,direction:DESC}){
      nodes{name defaultBranchRef{target{... on Commit{history(first:10){nodes{messageHeadline committedDate author{user{login}}}}}}}}}
     contributionsCollection{totalCommitContributions contributionCalendar{totalContributions weeks{contributionDays{weekday contributionCount}}}}}}"""
    req = urllib.request.Request("https://api.github.com/graphql",
        json.dumps({"query": q, "variables": {"u": USER}}).encode(), {"Authorization": f"Bearer {token}"})
    res = json.load(urllib.request.urlopen(req))
    if res.get("errors"): sys.exit(res["errors"])
    u = res["data"]["user"]
    col = u["contributionsCollection"]
    # Flatten weekly calendar into an ordered daily list to compute streaks.
    weeks = [{d["weekday"]: d["contributionCount"] for d in w["contributionDays"]} for w in col["contributionCalendar"]["weeks"]]
    days = [w[d] for w in weeks for d in sorted(w)]
    run = best = 0
    for n in days:
        run = run+1 if n else 0
        best = max(best, run)
    cur = 0
    for n in reversed(days if days[-1] else days[:-1]):  # an empty today keeps the streak
        if not n: break
        cur += 1
    # Keep only commits authored by USER and exclude the profile README repo itself.
    commits = [(c["committedDate"], r["name"], c["messageHeadline"]) for r in u["recent"]["nodes"] if r["name"] != USER and r["defaultBranchRef"]
        for c in r["defaultBranchRef"]["target"]["history"]["nodes"] if ((c["author"] or {}).get("user") or {}).get("login") == USER]
    return {"commits": col["totalCommitContributions"], "prs": u["pullRequests"]["totalCount"],
        "stars": sum(r["stargazerCount"] for r in u["repositories"]["nodes"]), "best": best, "current": cur,
        "year": col["contributionCalendar"]["totalContributions"], "weeks": weeks, "log": sorted(commits, reverse=True)[:5]}

def avatar():
    """Download GitHub avatar and embed it as a base64 data URI; fall back to an identicon."""
    try:
        raw = urllib.request.urlopen(f"https://github.com/{USER}.png?size=240", timeout=15).read()
        kind = "png" if raw[:4] == b"\x89PNG" else "jpeg"
        return f'<image x="700" y="28" width="112" height="112" href="data:image/{kind};base64,{base64.b64encode(raw).decode()}"/>'
    except Exception:
        return identicon(USER, 707, 35, 14, BLUE)

# --- Layout Assembly ----------------------------------------------------------
def render(data, face):
    """Assemble all SVG sections vertically into a single 850x1400 card."""
    d = data or {}
    # 1. About section (y: 1..173) — edit bio text directly below
    b = panel(1, 1, 848, 172) + pixel(">", 26, 22, 2, GREEN) + pixel("about", 46, 22, 2, GREEN) + text("Mahmoud Sayed", 26, 70, 27, INK, 700)
    b += text("AI student at MIU and full-stack web developer intern at El Zatuna.", 26, 100, 15, INK)
    b += text("Finished the DEPI IBM Data Scientist program.", 26, 122, 15, INK)
    b += text("Open to freelance web projects", 26, 152, 13, GREEN, 400, MONO) + rect(268, 141, 8, 14, GREEN, extra='class="blink"')
    b += rect(696, 24, 120, 120, "none", extra=f'stroke="{INK}" stroke-width="3"') + face
    # 2. Stats row (y: 185..267) — live values from fetch(), "-" when no GH_TOKEN
    b += panel(1, 185, 848, 82)
    for i, (k, label) in enumerate([("commits", "COMMITS THIS YEAR"), ("prs", "PULL REQUESTS"), ("stars", "STARS"), ("best", "BEST STREAK")]):
        x = 28 + i*212
        v = str(d.get(k, "-")) + ("D" if k == "best" and d else "")
        b += pixel(v, x, 201, 4, INK) + text(label, x, 251, 12, DIM, 400, MONO)
    # 3. Projects grid (y: 291..712) — 2 columns x 3 rows from PROJECTS
    b += heading("projects", 291)
    for i, (title, l1, l2, tech, status, color) in enumerate(PROJECTS):
        x, y = 1 + (i % 2)*428, 326 + (i//2)*132
        b += f'<g class="in" style="animation-delay:{i*.12:.2f}s">' + panel(x, y, 420, 122)
        b += rect(x+14, y+16, 78, 78, "#0d1117", 6) + identicon(title, x+25, y+27, 8, color)
        b += text(title, x+108, y+32, 16, INK, 700, MONO) + text(l1, x+108, y+54) + text(l2, x+108, y+72)
        b += text(status, x+108, y+104, 12, color, 600) + text(tech, x+404, y+104, 12, DIM, 400, MONO, "end") + "</g>"
    # 4. Toolbox badges (y: 740..977) — rendered from STACK
    b += heading("toolbox", 740) + panel(1, 775, 848, 202)
    for i, (name, tools) in enumerate(STACK):
        y = 793 + i*36
        b += pixel(name, 24, y+5, 2, [BLUE, AMBER, GREEN][i % 3])
        x = 168
        for t in tools:
            w = round(len(t)*7.6) + 22
            b += rect(x, y, w, 25, "#0d1117", 5, f'stroke="{LINE}"') + text(t, x+w/2, y+17, 12, INK, 400, MONO, "middle")
            x += w + 8
    # 5. Activity heatmap (y: 1001..1190) — last 38 weeks from GitHub contributionCalendar
    b += heading("activity", 1001) + panel(1, 1036, 848, 154)
    weeks = d.get("weeks", [])[-38:]
    top = max((n for w in weeks for n in w.values()), default=0) or 1
    for wi in range(38):
        col = ""
        for day in range(7):
            if weeks and wi < len(weeks) and day not in weeks[wi]: continue
            n = weeks[wi].get(day, 0) if weeks and wi < len(weeks) else 0
            c = "#21262d" if not n else ["#0e4429", "#006d32", "#26a641", "#39d353"][min(3, n*4//top)]
            col += rect(24+wi*16, 1058+day*16, 13, 13, c, 2)
        b += f'<g class="in" style="animation-delay:{wi*.03:.2f}s">{col}</g>'
    for i, (k, label, unit) in enumerate([("current", "CURRENT STREAK", " days"), ("best", "BEST STREAK", " days"), ("year", "PAST 12 MONTHS", "")]):
        y = 1062 + i*42
        b += text(label, 660, y, 11, DIM, 400, MONO) + text(f"{d[k]}{unit}" if d else "-", 660, y+20, 19, INK, 700)
    # 6. Latest commits (y: 1214..1399) — up to 5 recent commits across public non-fork repos
    b += heading("latest commits", 1214) + panel(1, 1249, 848, 150)
    log = d.get("log") or []
    for i, (when, repo, msg) in enumerate(log):
        y = 1275 + i*25
        msg = msg if len(msg) <= 60 else msg[:57] + "..."
        b += f'<g class="in" style="animation-delay:{.4+i*.25}s">' + text(when[:10], 22, y, 12, DIM, 400, MONO)
        b += text(repo[:22], 112, y, 12, BLUE, 400, MONO) + text(msg, 292, y, 12, INK, 400, MONO) + "</g>"
    if not log: b += text("$ waiting for the first workflow run", 22, 1275, 13, GREEN, 400, MONO)
    # Inline CSS animations (respects OS reduced-motion setting)
    css = """.in{animation:in .5s ease-out backwards}@keyframes in{from{opacity:0;transform:translateY(8px)}}
.blink{animation:blink 1.1s steps(1) infinite}@keyframes blink{50%{opacity:0}}
@media(prefers-reduced-motion:reduce){.in,.blink{animation:none}}"""
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="850" height="1400" viewBox="0 0 850 1400"><style>{css}</style>{b}</svg>'

if __name__ == "__main__":
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(render(fetch(), avatar()), encoding="utf-8")
