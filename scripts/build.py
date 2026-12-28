"""Draws assets/profile.svg: a Unix/ASCII neofetch-style profile card built 100% from live GitHub data.

Every data field is fetched dynamically via the GitHub GraphQL API when GH_TOKEN is set:
  - Profile metadata (name, bio, location, company, followers, account age)
  - Pinned repositories (user.pinnedItems, falling back to recently pushed public repos)
  - Top languages aggregated by bytes across public non-fork repos
  - 31-day activity histogram (Unicode block bars) & 18-week ASCII density matrix
  - Stats (commits this year, 12m contributions, merged PRs, stars, forks, streaks)
  - Recent commits styled as `git log --graph --oneline` (with real short SHAs)
  - Animated GIF portrait embedded as a base64 data URI (with ASCII fallback)

Zero external dependencies (Python 3.12 stdlib only).
"""
import base64
import collections
import datetime as dt
import json
import os
import pathlib
import sys
import textwrap
import urllib.request
from xml.sax.saxutils import escape

# --- Config & Restrained Palette ----------------------------------------------
USER = "Mahmoud7111"
AVATAR_URL = (
    "https://camo.githubusercontent.com/"
    "0029a0c43120424b01ace43c63f20b9c1ca39d5f85fb43073d8a92adfc9ebd6b/"
    "68747470733a2f2f692e70696e696d672e636f6d2f6f726967696e616c732f34322f"
    "62342f32322f34326234323239613965633331343565646161383935623234313564"
    "643732302e676966"
)
OUT = pathlib.Path(__file__).resolve().parents[1] / "assets" / "profile.svg"
ASSETS_DIR = OUT.parent
README_PATH = pathlib.Path(__file__).resolve().parents[1] / "README.md"
GITLOG_OUT = ASSETS_DIR / "gitlog.svg"
PINNED_START = "<!-- PINNED_REPOS:START -->"
PINNED_END = "<!-- PINNED_REPOS:END -->"

# Clickable terminal keycap cards rendered to assets/link-*.svg and linked from README.md
LINK_CARDS = [
    ("link-portfolio.svg", "01", "PORTFOLIO", "mahmoud7-dev.vercel.app", "sage"),
    ("link-linkedin.svg", "02", "LINKEDIN", "in/mahmoud7111", "sage"),
    ("link-email.svg", "03", "EMAIL", "mahmoudsyd24@gmail.com", "brass"),
    ("link-repos.svg", "04", "REPOS", "github.com/Mahmoud7111", "sage"),
]

# Matte charcoal-olive terminal palette (no neon gradients, no rainbow slop)
BG = "#0d0f0e"
SURFACE = "#131614"
BORDER = "#242925"
INK = "#e4e2dc"      # warm bone primary text
MUTED = "#96948c"    # stone gray secondary
DIM = "#5d5c56"      # graphite rules & metadata
SAGE = "#7fc99b"     # primary phosphor accent
BRASS = "#d4b178"    # sparse warm highlight (stars, peak, PRs)

MONO = "'JetBrains Mono','Cascadia Code','Fira Code',ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"

# Hand-aligned ASCII wordmark (ANSI-shadow style) for the terminal banner
WORDMARK = [
    "███╗   ███╗ █████╗ ██╗  ██╗███╗   ███╗ ██████╗ ██╗   ██╗██████╗     ███████╗ █████╗ ██╗   ██╗███████╗██████╗ ",
    "████╗ ████║██╔══██╗██║  ██║████╗ ████║██╔═══██╗██║   ██║██╔══██╗    ██╔════╝██╔══██╗╚██╗ ██╔╝██╔════╝██╔══██╗",
    "██╔████╔██║███████║███████║██╔████╔██║██║   ██║██║   ██║██║  ██║    ███████╗███████║ ╚████╔╝ █████╗  ██║  ██║",
    "██║╚██╔╝██║██╔══██║██╔══██║██║╚██╔╝██║██║   ██║██║   ██║██║  ██║    ╚════██║██╔══██║  ╚██╔╝  ██╔══╝  ██║  ██║",
    "██║ ╚═╝ ██║██║  ██║██║  ██║██║ ╚═╝ ██║╚██████╔╝╚██████╔╝██████╔╝    ███████║██║  ██║   ██║   ███████╗██████╔╝",
    "╚═╝     ╚═╝╚═╝  ╚═╝╚═╝  ╚═╝╚═╝     ╚═╝ ╚═════╝  ╚═════╝ ╚═════╝     ╚══════╝╚═╝  ╚═╝   ╚═╝   ╚══════╝╚═════╝ ",
]

# Offline ASCII emblem shown inside the avatar box when AVATAR_URL can't be fetched
FALLBACK_ASCII = [
    "  .----------------.  ",
    "  |  >_  dev/null  |  ",
    "  |                |  ",
    "  |   [##########] |  ",
    "  |   [##  ..  ##] |  ",
    "  |   [##########] |  ",
    "  |                |  ",
    "  |  status: idle  |  ",
    "  '----------------'  ",
]

# Fixed canvas geometry (unified vertical rhythm & generous breathing room)
W = 880
CHAR_W = 7.22
PAD = 32
INNER_W = W - PAD * 2  # 816px usable width
SEC_TOP = 28           # space from section divider down to first content row
SEC_BOT = 30           # space from last content row down to next section divider


# --- SVG Helpers --------------------------------------------------------------
def txt(s, x, y, size=12, fill=INK, weight=400, anchor="start", extra=""):
    """Emit an XML-escaped monospace <text> element preserving whitespace."""
    return (
        f'<text x="{x}" y="{y}" font-family="{MONO}" font-size="{size}" '
        f'font-weight="{weight}" fill="{fill}" text-anchor="{anchor}" '
        f'xml:space="preserve" {extra}>{escape(str(s))}</text>'
    )


def rect(x, y, w, h, fill, rx=0, extra=""):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" {extra}/>'


def rule_line(index_label, y, meta_right="", width=INNER_W, color=BORDER):
    """Draw a uniform indexed section divider: `── 01 · neofetch ──────── meta ──`."""
    x1, x2 = PAD, PAD + width
    parts = [f'<path d="M{x1} {y}H{x2}" stroke="{color}" stroke-width="1"/>']
    if index_label:
        lw = len(index_label) * 7.2 + 16
        parts.append(rect(x1, y - 9, lw, 18, BG))
        parts.append(txt(index_label, x1 + 4, y + 4, 11, SAGE, 600))
    if meta_right:
        rw = len(meta_right) * 6.5 + 16
        parts.append(rect(x2 - rw, y - 9, rw, 18, BG))
        parts.append(txt(meta_right, x2 - 4, y + 4, 10.5, DIM, 400, "end"))
    return "".join(parts)


def trunc(s, limit):
    s = (s or "").strip().replace("\n", " ")
    return s if len(s) <= limit else s[: limit - 3].rstrip() + "..."


def wrap_lines(s, width, max_lines=2):
    lines = textwrap.wrap((s or "").strip(), width=width)
    if not lines:
        return []
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = trunc(lines[-1], width)
    return lines


def fmt_age(iso_created):
    """Return human account age like '4y 3m' from ISO timestamp."""
    try:
        born = dt.datetime.fromisoformat(iso_created.replace("Z", "+00:00"))
        days = max(0, (dt.datetime.now(dt.timezone.utc) - born).days)
        years, rem = divmod(days, 365)
        months = rem // 30
        if years:
            return f"{years}y {months}m (since {born.year})"
        return f"{months}m (since {born.year})"
    except Exception:
        return "-"


def ascii_bar(pct, width=18):
    """Return a crisp monospace bar like '███████████░░░░░░░'."""
    filled = max(1 if pct > 0 else 0, min(width, round(pct * width / 100.0)))
    return "█" * filled + "░" * (width - filled)


# --- Live Data Fetching (100% dynamic via GitHub GraphQL API) -----------------
def fetch():
    """Fetch all profile, pinned repo, language, activity, and commit data from GitHub.

    Returns None when GH_TOKEN is not set so offline renders still succeed cleanly.
    """
    token = os.getenv("GH_TOKEN")
    if not token:
        return None

    q = """query($u:String!){
      user(login:$u){
        name
        login
        bio
        location
        company
        websiteUrl
        createdAt
        followers{totalCount}
        following{totalCount}
        mergedPRs:pullRequests(states:MERGED){totalCount}
        pinnedItems(first:6,types:REPOSITORY){
          nodes{
            ... on Repository{
              name
              url
              description
              stargazerCount
              forkCount
              pushedAt
              primaryLanguage{name color}
            }
          }
        }
        repositories(first:100,ownerAffiliations:OWNER,privacy:PUBLIC,isFork:false,orderBy:{field:PUSHED_AT,direction:DESC}){
          totalCount
          nodes{
            name
            url
            description
            stargazerCount
            forkCount
            pushedAt
            primaryLanguage{name color}
            languages(first:8,orderBy:{field:SIZE,direction:DESC}){
              edges{size node{name color}}
            }
          }
        }
        recent:repositories(first:8,ownerAffiliations:OWNER,privacy:PUBLIC,isFork:false,orderBy:{field:PUSHED_AT,direction:DESC}){
          nodes{
            name
            nameWithOwner
            isPrivate
            defaultBranchRef{
              target{
                ... on Commit{
                  history(first:10){
                    nodes{oid abbreviatedOid messageHeadline committedDate author{user{login}}}
                  }
                }
              }
            }
          }
        }
        contributionsCollection{
          totalCommitContributions
          totalPullRequestContributions
          totalIssueContributions
          totalRepositoryContributions
          commitContributionsByRepository(maxRepositories:12){
            contributions{totalCount}
            repository{
              name
              nameWithOwner
              isPrivate
              defaultBranchRef{
                target{
                  ... on Commit{
                    history(first:8){
                      nodes{oid abbreviatedOid messageHeadline committedDate author{user{login}}}
                    }
                  }
                }
              }
            }
          }
          pullRequestContributions(first:12,orderBy:{direction:DESC}){
            nodes{
              occurredAt
              pullRequest{
                number
                title
                merged
                repository{name nameWithOwner isPrivate}
              }
            }
          }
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
    res = json.load(urllib.request.urlopen(req, timeout=25))
    if res.get("errors"):
        sys.exit(res["errors"])

    u = res["data"]["user"]
    col = u["contributionsCollection"]
    all_repos = u["repositories"]["nodes"]

    # Pinned repos first; top up with most recently pushed public non-fork repos (excluding profile repo).
    pinned = [n for n in (u.get("pinnedItems") or {}).get("nodes") or [] if n and n.get("name")]
    seen = {r["name"].lower() for r in pinned}
    for r in all_repos:
        if len(pinned) >= 6:
            break
        if r["name"].lower() not in seen and r["name"].lower() != USER.lower():
            pinned.append(r)
            seen.add(r["name"].lower())

    # Flatten contribution calendar chronologically to calculate streaks and recent windows.
    weeks = col["contributionCalendar"]["weeks"]
    days = sorted(
        (d["date"], d["contributionCount"])
        for w in weeks
        for d in w["contributionDays"]
    )
    counts = [c for _, c in days]
    run = best = 0
    for n in counts:
        run = run + 1 if n else 0
        best = max(best, run)
    cur = 0
    for n in reversed(counts if counts and counts[-1] else counts[:-1]):
        if not n:
            break
        cur += 1

    # Aggregate language bytes across all public non-fork owned repositories.
    lang_bytes = collections.Counter()
    for repo in all_repos:
        for edge in (repo.get("languages") or {}).get("edges") or []:
            lang_bytes[edge["node"]["name"]] += edge["size"]
    total_bytes = sum(lang_bytes.values()) or 1
    top_langs = [
        (name, sz * 100.0 / total_bytes)
        for name, sz in lang_bytes.most_common(6)
    ]

    # Collect latest activity across ALL contributed repos (owned + collaborator + external)
    # directly from contributionsCollection so forks/shared repos like adaptive-typing-platform appear.
    events = []
    seen_keys = set()

    def _add_repo_commits(repo_node):
        if not repo_node or repo_node.get("isPrivate"):
            return
        r_full = repo_node.get("nameWithOwner") or repo_node.get("name") or ""
        if r_full.lower().endswith(f"/{USER.lower()}") or r_full.lower() == USER.lower():
            return
        if not repo_node.get("defaultBranchRef"):
            return
        target = repo_node["defaultBranchRef"].get("target") or {}
        for c in (target.get("history") or {}).get("nodes") or []:
            login = ((c.get("author") or {}).get("user") or {}).get("login")
            if login != USER:
                continue
            sha = c.get("abbreviatedOid") or (c.get("oid") or "")[:7]
            if not sha or (r_full, sha) in seen_keys:
                continue
            seen_keys.add((r_full, sha))
            events.append((
                c["committedDate"],
                sha,
                r_full,
                c["messageHeadline"],
            ))

    for entry in col.get("commitContributionsByRepository") or []:
        _add_repo_commits(entry.get("repository"))
    for r in u["recent"]["nodes"]:
        _add_repo_commits(r)

    # Also include recent public PR activity from contributionsCollection
    for node in (col.get("pullRequestContributions") or {}).get("nodes") or []:
        pr = node.get("pullRequest") or {}
        repo = pr.get("repository") or {}
        if repo.get("isPrivate"):
            continue
        r_full = repo.get("nameWithOwner") or repo.get("name") or ""
        if not r_full or r_full.lower().endswith(f"/{USER.lower()}"):
            continue
        num = pr.get("number")
        tag = f"PR#{num}" if num else "PR"
        if (r_full, tag) in seen_keys:
            continue
        seen_keys.add((r_full, tag))
        events.append((
            node.get("occurredAt") or "",
            tag,
            r_full,
            pr.get("title") or "Pull request",
        ))

    # Deduplicate noisy merge commits on same headline/repo and pick newest 6 diverse items
    events.sort(key=lambda x: x[0], reverse=True)
    log_items = events[:6]

    return {
        "name": u.get("name") or u["login"],
        "login": u["login"],
        "bio": u.get("bio") or "",
        "location": u.get("location") or "",
        "company": u.get("company") or "",
        "website": u.get("websiteUrl") or "",
        "created_at": u.get("createdAt") or "",
        "followers": u["followers"]["totalCount"],
        "following": u["following"]["totalCount"],
        "public_repos": u["repositories"]["totalCount"],
        "stars": sum(r.get("stargazerCount", 0) for r in all_repos),
        "forks": sum(r.get("forkCount", 0) for r in all_repos),
        "merged_prs": u["mergedPRs"]["totalCount"],
        "commits_yr": col["totalCommitContributions"],
        "pr_contribs": col["totalPullRequestContributions"],
        "issues": col["totalIssueContributions"],
        "repo_contribs": col["totalRepositoryContributions"],
        "year_total": col["contributionCalendar"]["totalContributions"],
        "current": cur,
        "best": best,
        "last_31": days[-31:],
        "weeks_24": weeks[-24:],
        "langs": top_langs,
        "pinned": pinned[:6],
        "log": log_items,
    }


def load_portrait():
    """Download AVATAR_URL and embed as a base64 data URI (keeps animated GIF self-contained)."""
    try:
        req = urllib.request.Request(
            AVATAR_URL,
            headers={"User-Agent": f"{USER}-profile-readme"},
        )
        raw = urllib.request.urlopen(req, timeout=20).read()
        if raw[:4] == b"GIF8":
            mime = "image/gif"
        elif raw[:4] == b"\x89PNG":
            mime = "image/png"
        elif raw[:2] == b"\xff\xd8":
            mime = "image/jpeg"
        elif raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
            mime = "image/webp"
        else:
            return None
        # Guard against unexpectedly huge assets bloating git history
        if len(raw) > 4_000_000:
            return None
        return f"data:{mime};base64,{base64.b64encode(raw).decode()}"
    except Exception:
        return None


# --- Layout Assembly ----------------------------------------------------------
def render(data, portrait_uri):
    """Render the top dossier SVG (header, wordmark, 01..03, and 04 section header)."""
    d = data or {}
    now = dt.datetime.now(dt.timezone.utc)
    login = d.get("login", USER)

    pinned = d.get("pinned") or []

    y_header = 26
    y_wordmark = 62
    y_hero = y_wordmark + 132             # clean 34px gap below wordmark subtitle
    hero_h = 228                          # fixed portrait + neofetch block height
    y_activity = y_hero + SEC_TOP + hero_h + SEC_BOT
    act_h = 148
    y_split = y_activity + SEC_TOP + act_h + SEC_BOT
    split_h = 144
    y_repos = y_split + SEC_TOP + split_h + SEC_BOT
    total_h = y_repos + 24

    fx, fy, fw, fh = PAD + 6, y_hero + SEC_TOP + 2, 212, 194
    defs = f"""<defs>
      <clipPath id="gif-clip"><rect x="{fx}" y="{fy}" width="{fw}" height="{fh}" rx="3"/></clipPath>
    </defs>"""

    # Seamless top sheet: rounded top corners, open flat bottom edge to join repo-*.svg rows
    r = 6
    b = (
        f'<path d="M0.5 {total_h}V{r}A{r} {r} 0 0 1 {r} 0.5H{W - r}A{r} {r} 0 0 1 {W - 0.5} {r}V{total_h}Z" '
        f'fill="{BG}" stroke="{BORDER}" stroke-width="1"/>'
        f'<line x1="1" y1="{total_h - 0.5}" x2="{W - 1}" y2="{total_h - 0.5}" stroke="{BG}" stroke-width="2"/>'
    )

    # ── Top index line (no fake filled window chrome) ─────────────────────────
    b += '<g class="fade" style="animation-delay:0.00s">'
    b += txt(f"{login.lower()}@github", PAD, y_header, 11.5, SAGE, 700)
    b += txt("  ~  man 7 profile", PAD + len(login) * 7.2 + 52, y_header, 11.5, DIM)
    b += txt(f"rev:{now.strftime('%Y%m%d')}  ·  live telemetry", W - PAD, y_header, 10.5, DIM, 400, "end")
    b += f'<path d="M{PAD} {y_header + 14}H{W - PAD}" stroke="{BORDER}" stroke-width="1"/>'
    b += "</g>"

    # ── ASCII Wordmark banner ─────────────────────────────────────────────────
    for i, line in enumerate(WORDMARK):
        b += f'<g class="fade" style="animation-delay:{i * 0.04:.2f}s">'
        b += txt(line, PAD, y_wordmark + 12 + i * 14, 10.6, INK, 400)
        b += "</g>"
    b += txt(
        "// dynamic dossier generated from github graphql api  ·  zero static profile copy",
        PAD,
        y_wordmark + 104,
        10.5,
        DIM,
    )

    # ── 01 · NEOFETCH (Animated GIF + Live readout) ───────────────────────────
    b += '<g class="fade" style="animation-delay:0.20s">'
    b += rule_line("01 · NEOFETCH", y_hero, f"{login.lower()}@github.com")

    # Left: Animated portrait framed in clean corner ticks
    b += rect(fx - 2, fy - 2, fw + 4, fh + 4, SURFACE, 4, f'stroke="{BORDER}"')
    if portrait_uri:
        b += f'<image x="{fx}" y="{fy}" width="{fw}" height="{fh}" preserveAspectRatio="xMidYMid slice" clip-path="url(#gif-clip)" href="{portrait_uri}"/>'
    else:
        for i, row in enumerate(FALLBACK_ASCII):
            b += txt(row, fx + fw / 2, fy + 38 + i * 16, 11, SAGE, 400, "middle")
    b += (
        f'<path d="M{fx - 6} {fy + 10}V{fy - 6}H{fx + 10} '
        f'M{fx + fw - 10} {fy - 6}H{fx + fw + 6}V{fy + 10} '
        f'M{fx - 6} {fy + fh - 10}V{fy + fh + 6}H{fx + 10} '
        f'M{fx + fw - 10} {fy + fh + 6}H{fx + fw + 6}V{fy + fh - 10}" '
        f'fill="none" stroke="{SAGE}" stroke-width="1.2"/>'
    )
    b += txt(f"[ {login.lower()}.gif ]", fx + fw / 2, fy + fh + 22, 10, DIM, 400, "middle")
    b += "</g>"

    # Right: Live neofetch key/value pairs aligned cleanly to the portrait height
    nx = 286
    ny = y_hero + SEC_TOP + 10
    b += txt(f"{login.lower()}@github", nx, ny, 13.5, SAGE, 700)
    b += f'<path d="M{nx} {ny + 9}H{W - PAD}" stroke="{BORDER}" stroke-width="1"/>'

    info_rows = []
    if d:
        info_rows.append(("name", d["name"], INK))
        bio_lines = wrap_lines(d["bio"], 46, max_lines=2)
        if bio_lines:
            info_rows.append(("bio", bio_lines[0], MUTED))
            for extra in bio_lines[1:]:
                info_rows.append(("", extra, MUTED))
        if d["location"]:
            info_rows.append(("loc", d["location"], INK))
        if d["company"]:
            info_rows.append(("org", d["company"], INK))
        info_rows.append(("uptime", fmt_age(d["created_at"]), INK))
        info_rows.append(("repos", f"{d['public_repos']} public  ·  {d['stars']} stars  ·  {d['forks']} forks", INK))
        info_rows.append(("social", f"{d['followers']} followers  ·  {d['following']} following", INK))
        info_rows.append(("output", f"{d['commits_yr']} commits (yr)  ·  {d['merged_prs']} merged prs", BRASS))
        if d["website"]:
            info_rows.append(("web", d["website"].replace("https://", "").replace("http://", "").rstrip("/"), SAGE))
    else:
        info_rows = [
            ("name", login, INK),
            ("status", "waiting for GH_TOKEN / GitHub Actions sync", BRASS),
            ("repos", "— public  ·  — stars  ·  — forks", MUTED),
            ("social", "— followers  ·  — following", MUTED),
            ("output", "— commits (yr)  ·  — merged prs", MUTED),
        ]

    for i, (k, v, color) in enumerate(info_rows[:9]):
        ry = ny + 28 + i * 19
        b += f'<g class="fade" style="animation-delay:{0.24 + i * 0.03:.2f}s">'
        if k:
            b += txt(f"{k:<8}", nx, ry, 11.5, SAGE, 600)
            b += txt("::", nx + 64, ry, 11.5, DIM)
        b += txt(trunc(v, 54), nx + 84, ry, 11.5, color)
        b += "</g>"

    swatches = [BG, "#2a312c", DIM, MUTED, INK, SAGE, BRASS, "#a66e6e"]
    sy = fy + fh - 10
    b += '<g class="fade" style="animation-delay:0.52s">'
    for i, c in enumerate(swatches):
        b += rect(nx + i * 24, sy, 20, 10, c, 1, f'stroke="{BORDER}" stroke-width="0.6"')
    b += "</g>"

    # ── 02 · ACTIVITY (31-day histogram + Live totals) ────────────────────────
    last_31 = d.get("last_31") or []
    sum_31 = sum(c for _, c in last_31)
    right_lbl = f"{sum_31} contribs in last 31d" if d else "awaiting sync"
    b += rule_line("02 · ACTIVITY", y_activity, right_lbl)

    ay = y_activity + SEC_TOP
    max_day = max((c for _, c in last_31), default=0)
    peak_i = next((i for i, (_, c) in enumerate(last_31) if c == max_day and c > 0), -1)
    base_y = ay + 122
    max_h = 104
    for i in range(31):
        bx = PAD + 2 + i * 16.5
        c = last_31[i][1] if i < len(last_31) else 0
        if c > 0 and max_day > 0:
            bh = max(5, round(c * max_h / max_day))
            col_fill = BRASS if i == peak_i else SAGE
            b += f'<g class="fade" style="animation-delay:{i * 0.015:.2f}s">'
            b += rect(bx, base_y - bh, 11, bh, col_fill, 1)
            if i == peak_i:
                b += txt(str(c), bx + 5.5, base_y - bh - 6, 10, BRASS, 700, "middle")
            b += "</g>"
        else:
            b += rect(bx, base_y - 2, 11, 2, BORDER)
    b += f'<path d="M{PAD} {base_y + 6}H{PAD + 516}" stroke="{BORDER}"/>'
    d_start = last_31[0][0][5:] if last_31 else "-31d"
    d_end = last_31[-1][0][5:] if last_31 else "today"
    b += txt(d_start, PAD, base_y + 22, 10, DIM)
    b += txt(d_end, PAD + 516, base_y + 22, 10, DIM, 400, "end")

    # Right summary table inside a clean recessed panel
    b += '<g class="fade" style="animation-delay:0.45s">'
    b += rect(572, ay, W - PAD - 572, act_h, SURFACE, 4, f'stroke="{BORDER}" stroke-width="1"')
    stat_lines = [
        ("contribs (12m)", str(d["year_total"]) if d else "—", INK),
        ("commits (yr)", str(d["commits_yr"]) if d else "—", SAGE),
        ("current streak", f"{d['current']}d" if d else "—", INK),
        ("longest streak", f"{d['best']}d" if d else "—", BRASS),
        ("merged prs", str(d["merged_prs"]) if d else "—", INK),
        ("issues / repos", f"{d['issues']} / {d['repo_contribs']}" if d else "— / —", MUTED),
    ]
    for i, (label, val, col) in enumerate(stat_lines):
        ry = ay + 24 + i * 21
        b += txt(f"{label:<15}", 590, ry, 11, MUTED)
        b += txt(val, W - PAD - 18, ry, 11.5, col, 700, "end")
    b += "</g>"

    # ── 03 · LANGUAGES & MATRIX (aligned to center gutter x=440) ──────────────
    b += '<g class="fade" style="animation-delay:0.50s">'
    b += rule_line("03 · LANGUAGES & MATRIX", y_split, "by bytes · 24 weeks")
    b += "</g>"

    sy_top = y_split + SEC_TOP
    langs = d.get("langs") or []
    if langs:
        for i, (name, pct) in enumerate(langs):
            ly = sy_top + 16 + i * 22
            b += f'<g class="fade" style="animation-delay:{0.54 + i * 0.04:.2f}s">'
            b += txt(f"{trunc(name.lower(), 12):<12}", PAD, ly, 11.5, INK)
            b += txt(ascii_bar(pct, 16), PAD + 98, ly, 11.5, SAGE if i == 0 else MUTED)
            b += txt(f"{pct:5.1f}%", 418, ly, 11, BRASS if i == 0 else INK, 600, "end")
            b += "</g>"
    else:
        b += '<g class="fade" style="animation-delay:0.56s">'
        b += txt("$ waiting for language telemetry...", PAD, sy_top + 28, 11.5, DIM)
        b += "</g>"

    b += f'<path d="M440 {sy_top}V{sy_top + split_h}" stroke="{BORDER}" stroke-width="1"/>'

    mx, my = 466, sy_top + 4
    weeks_24 = d.get("weeks_24") or []
    m_top = max((day["contributionCount"] for w in weeks_24 for day in w["contributionDays"]), default=0) or 1
    shades = [SURFACE, "#1e3a29", "#2f6b47", SAGE, BRASS]
    for wi in range(24):
        w_days = {day["weekday"]: day["contributionCount"] for day in weeks_24[wi]["contributionDays"]} if wi < len(weeks_24) else {}
        b += f'<g class="fade" style="animation-delay:{0.52 + wi * 0.015:.2f}s">'
        for dow in range(7):
            cnt = w_days.get(dow, 0)
            idx = 0 if cnt == 0 else min(4, 1 + (cnt * 3) // m_top)
            b += rect(mx + wi * 16.0, my + dow * 16.0, 12.5, 12.5, shades[idx], 1.5, f'stroke="{BORDER}" stroke-width="0.5"')
        b += "</g>"
    b += '<g class="fade" style="animation-delay:0.86s">'
    b += txt("less", mx, my + 132, 10, DIM)
    for i, c in enumerate(shades):
        b += rect(mx + 34 + i * 14, my + 123, 10, 10, c, 1, f'stroke="{BORDER}" stroke-width="0.5"')
    b += txt("more", mx + 108, my + 132, 10, DIM)
    b += "</g>"

    # ── 04 · PINNED REPOS header (cards rendered separately as clickable SVGs) ─
    b += '<g class="fade" style="animation-delay:0.65s">'
    meta = f"{len(pinned)} clickable · pinnedItems" if pinned else "pinnedItems"
    b += rule_line("04 · PINNED REPOS", y_repos, meta)
    b += "</g>"

    css = (
        ".fade{animation:fade .45s ease-out backwards}"
        "@keyframes fade{from{opacity:0;transform:translateY(4px)}}"
        "@media(prefers-reduced-motion:reduce){.fade{animation:none}}"
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{total_h}" '
        f'viewBox="0 0 {W} {total_h}">{defs}<style>{css}</style>{b}</svg>'
    )


def render_repo_card(repo, side="left", is_last_row=False, delay=0.0):
    """Render one half-sheet (440px) clickable pinned-repository SVG seamlessly joining profile.svg."""
    w = W // 2  # 440px — two cards side by side equal 880px exactly
    top_pad = 4
    card_h = 96
    bot_pad = 20 if is_last_row else 8
    h = top_pad + card_h + bot_pad

    # Match profile.svg outer PAD=32 and shared x=440 center gutter (8px half-gutter each side)
    if side == "left":
        cx, cw = PAD, 400           # 32..432 (8px to center seam)
        outer_line = f'<line x1="0.5" y1="0" x2="0.5" y2="{h}" stroke="{BORDER}" stroke-width="1"/>'
    else:
        cx, cw = 8, 400             # 8..408 (32px to right edge)
        outer_line = f'<line x1="{w - 0.5}" y1="0" x2="{w - 0.5}" y2="{h}" stroke="{BORDER}" stroke-width="1"/>'

    css = (
        ".fade{animation:fade .45s ease-out backwards}"
        "@keyframes fade{from{opacity:0;transform:translateY(4px)}}"
        "@media(prefers-reduced-motion:reduce){.fade{animation:none}}"
    )
    title = trunc(repo["name"], 32)
    pushed = (repo.get("pushedAt") or "")[:7]
    desc_lines = wrap_lines(repo.get("description") or "No description provided.", 50, max_lines=2)
    lang_name = ((repo.get("primaryLanguage") or {}).get("name") or "—").lower()
    stars = repo.get("stargazerCount", 0)
    forks = repo.get("forkCount", 0)

    parts = [
        rect(0, 0, w, h, BG),
        outer_line,
        f'<g class="fade" style="animation-delay:{delay:.2f}s">',
        rect(cx, top_pad, cw, card_h, SURFACE, 4, f'stroke="{BORDER}" stroke-width="1"'),
        txt(f"▸ {title}", cx + 14, top_pad + 24, 12.5, SAGE, 700),
        txt(f"{pushed}  ↗", cx + cw - 14, top_pad + 24, 10, DIM, 400, "end"),
    ]
    for li, dl in enumerate(desc_lines):
        parts.append(txt(dl, cx + 14, top_pad + 45 + li * 16, 11, MUTED))
    parts.append(txt(lang_name, cx + 14, top_pad + 84, 10.5, INK))
    parts.append(txt(f"★ {stars}   ⑂ {forks}", cx + cw - 14, top_pad + 84, 10.5, BRASS if stars else DIM, 500, "end"))
    parts.append("</g>")
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}"><style>{css}</style>{"".join(parts)}</svg>'
    )


def render_gitlog(data):
    """Render the bottom dossier SVG (05 · GIT LOG + footer), seamlessly joined below repo-*.svg."""
    d = data or {}
    now = dt.datetime.now(dt.timezone.utc)
    synced = now.strftime("%Y-%m-%d %H:%M utc")
    log = d.get("log") or []

    y_gitlog = 12
    gitlog_h = max(1, len(log)) * 32 - 10 if log else 26
    y_footer = y_gitlog + SEC_TOP + gitlog_h + SEC_BOT
    total_h = y_footer + 40

    # Seamless bottom sheet: open flat top edge, rounded bottom corners
    r = 6
    b = (
        f'<path d="M0.5 0V{total_h - r}A{r} {r} 0 0 0 {r} {total_h - 0.5}H{W - r}A{r} {r} 0 0 0 {W - 0.5} {total_h - r}V0Z" '
        f'fill="{BG}" stroke="{BORDER}" stroke-width="1"/>'
        f'<line x1="1" y1="0.5" x2="{W - 1}" y2="0.5" stroke="{BG}" stroke-width="2"/>'
    )

    b += '<g class="fade" style="animation-delay:0.05s">'
    b += rule_line("05 · GIT LOG", y_gitlog, f"latest {len(log)} contribution events" if log else "contribution activity")
    b += "</g>"
    gy_top = y_gitlog + SEC_TOP
    if log:
        for i, (when, tag, repo_full, msg) in enumerate(log):
            ly = gy_top + 12 + i * 32
            is_pr = str(tag).startswith("PR")
            b += f'<g class="fade" style="animation-delay:{0.10 + i * 0.05:.2f}s">'
            b += txt("◆" if is_pr else "*", PAD + 4, ly, 12 if is_pr else 13, BRASS if is_pr else SAGE, 700)
            if i < len(log) - 1:
                b += txt("|", PAD + 4, ly + 16, 11, BORDER)
            b += txt(str(tag)[:7], PAD + 22, ly, 11, BRASS if is_pr else SAGE, 600)
            repo_short = repo_full.split("/")[-1]
            b += txt(f"({trunc(repo_short, 22)})", PAD + 84, ly, 11, SAGE if not is_pr else MUTED)
            b += txt(trunc(msg, 44), PAD + 278, ly, 11, INK)
            b += txt(when[:10], W - PAD, ly, 10.5, DIM, 400, "end")
            b += "</g>"
    else:
        b += '<g class="fade" style="animation-delay:0.12s">'
        b += txt("$ waiting for contribution activity from GitHub Actions...", PAD, gy_top + 16, 11.5, DIM)
        b += "</g>"

    b += '<g class="fade" style="animation-delay:0.42s">'
    b += f'<path d="M{PAD} {y_footer}H{W - PAD}" stroke="{BORDER}" stroke-width="1"/>'
    b += txt("auto-generated every 6h via github actions  ·  zero external deps", PAD, y_footer + 24, 10, DIM)
    b += txt(f"synced {synced}", W - PAD, y_footer + 24, 10, DIM, 400, "end")
    b += "</g>"

    css = (
        ".fade{animation:fade .45s ease-out backwards}"
        "@keyframes fade{from{opacity:0;transform:translateY(4px)}}"
        "@media(prefers-reduced-motion:reduce){.fade{animation:none}}"
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{total_h}" '
        f'viewBox="0 0 {W} {total_h}"><style>{css}</style>{b}</svg>'
    )


def update_readme_pinned(pinned):
    """Rewrite the seamless clickable pinned-repo rows inside README.md between markers."""
    if not pinned or not README_PATH.exists():
        return
    content = README_PATH.read_text(encoding="utf-8")
    if PINNED_START not in content or PINNED_END not in content:
        return
    rows = []
    for row_start in range(0, len(pinned), 2):
        pair = pinned[row_start : row_start + 2]
        links = []
        for offset, repo in enumerate(pair):
            idx = row_start + offset + 1
            url = repo.get("url") or f"https://github.com/{USER}/{repo['name']}"
            alt = escape(repo["name"])
            links.append(
                f'<a href="{escape(url)}" target="_blank" rel="noopener noreferrer">'
                f'<img src="assets/repo-{idx}.svg" width="50%" alt="{alt}"></a>'
            )
        rows.append("  " + "".join(links) + "<br>")
    block = f"{PINNED_START}\n" + "\n".join(rows) + f"\n  {PINNED_END}"
    before, rest = content.split(PINNED_START, 1)
    _, after = rest.split(PINNED_END, 1)
    README_PATH.write_text(f"{before}{block}{after}", encoding="utf-8")


def render_link_card(index, label, subtitle, accent, delay=0.0):
    """Render a compact clickable terminal-style keycap SVG matching profile.svg."""
    w, h = 208, 56
    ac = BRASS if accent == "brass" else SAGE
    css = (
        ".fade{animation:fade .45s ease-out backwards}"
        "@keyframes fade{from{opacity:0;transform:translateY(4px)}}"
        "@media(prefers-reduced-motion:reduce){.fade{animation:none}}"
    )
    body = [
        f'<g class="fade" style="animation-delay:{delay:.2f}s">',
        rect(0.5, 0.5, w - 1, h - 1, BG, 5, f'stroke="{BORDER}" stroke-width="1"'),
        rect(1, 1, w - 2, 18, SURFACE, 4),
        rect(1, 14, w - 2, 5, SURFACE),
        f'<path d="M1 19H{w - 1}" stroke="{BORDER}" stroke-width="1"/>',
        # Crisp corner ticks matching the NEOFETCH portrait frame
        f'<path d="M0 9V0H9 M{w - 9} 0H{w}V9 M0 {h - 9}V{h}H9 M{w - 9} {h}H{w}V{h - 9}" '
        f'fill="none" stroke="{ac}" stroke-width="1.2"/>',
        txt(f"{index} · {label}", 12, 13, 9.5, ac, 700),
        txt("↗", w - 12, 13, 10, DIM, 400, "end"),
        txt("$ ", 12, 41, 10.5, ac, 600),
        txt(trunc(subtitle, 24), 26, 41, 10.5, INK, 400),
        "</g>",
    ]
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}"><style>{css}</style>{"".join(body)}</svg>'
    )


if __name__ == "__main__":
    ASSETS_DIR.mkdir(exist_ok=True)
    data = fetch()
    OUT.write_text(render(data, load_portrait()), encoding="utf-8")
    GITLOG_OUT.write_text(render_gitlog(data), encoding="utf-8")
    if data and data.get("pinned"):
        pinned = data["pinned"]
        total_rows = (len(pinned) + 1) // 2
        for old in ASSETS_DIR.glob("repo-*.svg"):
            old.unlink()
        for i, repo in enumerate(pinned):
            side = "left" if i % 2 == 0 else "right"
            is_last_row = (i // 2) == total_rows - 1
            (ASSETS_DIR / f"repo-{i + 1}.svg").write_text(
                render_repo_card(repo, side=side, is_last_row=is_last_row, delay=i * 0.06),
                encoding="utf-8",
            )
        update_readme_pinned(pinned)
    for i, (fname, idx, label, sub, accent) in enumerate(LINK_CARDS):
        (ASSETS_DIR / fname).write_text(
            render_link_card(idx, label, sub, accent, delay=i * 0.06),
            encoding="utf-8",
        )
