# How This GitHub Profile README Works

This repository generates a single animated developer-terminal SVG profile card (`assets/profile.svg`) using Python and keeps it updated automatically with GitHub Actions.

It is **semi-dynamic**: live GitHub stats, language breakdown, PRs, 31-day activity chart, avatar, and recent commits are fetched automatically every 6 hours, while your bio, projects, and stack are edited directly in code.

## Architecture

```mermaid
flowchart LR
    A["Trigger: every 6h / push to scripts/ / manual run"] --> B[".github/workflows/readme.yml"]
    B --> C["scripts/build.py"]
    D["GitHub GraphQL API + avatar URL"] --> C
    E["Manual lists in build.py (PROJECTS, STACK, bio)"] --> C
    C --> F["assets/profile.svg"]
    F --> G["Auto-commit & push"]
    G --> H["README.md displays profile.svg"]
```

## Files

| File | Purpose |
| --- | --- |
| `README.md` | The profile page shown on GitHub: top banner, quick links bar, and `<img src="assets/profile.svg">`. |
| `scripts/build.py` | Fetches live GitHub data and renders the entire `860x1540` animated SVG from scratch. |
| `.github/workflows/readme.yml` | GitHub Action that runs `scripts/build.py` and commits `assets/profile.svg` when it changes. |
| `assets/profile.svg` | Generated output file. Do **not** edit this by hand — changes are overwritten on the next rebuild. |
| `AGENTS.md` | Rules and verification steps for AI coding agents working in this repo. |
| `.gitignore` | Excludes Python cache files, local `.env` secrets, and OS/editor metadata. |

## Card Sections

1. **Top micro-bar** — Live status dot, handle, and `~/profile · gh-actions` label.
2. **Hero / About** — Pixel display name, bio lines, blinking cursor status, and framed GitHub avatar (base64 embedded).
3. **KPI strip** — Commits this year, merged PRs, total stars, and best streak.
4. **Contributions + Totals** — 31-day vertical bar chart (with peak label) beside 12-month total and streak progress bar.
5. **Languages + Open Source** — Top 6 languages by bytes (colored bars) beside merged pull requests and top contributed repos.
6. **Projects** — 2x3 card grid from `PROJECTS` with geometric identicons, status dots, and tech tags.
7. **Stack** — 5 categorized badge rows from `STACK`.
8. **Total Commits + Latest Commits** — Milestone progress bar (`500`, `1K`, `2K`, ...) plus the 4 most recent public commits.
9. **Footer** — Refresh cadence and last UTC sync timestamp.

## Common Edits

### Replace a project
Edit a tuple in `PROJECTS` inside `scripts/build.py`:
```python
("Title", "Short description line 1", "Short description line 2", "Tech stack", "Status", EMERALD)
```
Accent constants: `EMERALD`, `CYAN`, `AMBER`, `VIOLET`.

Commit and push — GitHub Actions will rebuild `assets/profile.svg` automatically.

### Add or remove project rows
The layout expects **6 projects** (2 columns x 3 rows). Each row is `106` px tall. If you add or remove a row, shift the `y` coordinates for **Stack**, **Total Commits**, **Footer**, and the SVG `height` / `viewBox` in `render()`.

### Update skills / stack
Edit `STACK` in `scripts/build.py` (5 rows fit cleanly in the Stack section).

### Update top links or banner
Edit `README.md` directly — no rebuild needed.

## Automation Schedule

`.github/workflows/readme.yml` runs on:
1. **Schedule:** Every 6 hours (`cron: "0 */6 * * *"`).
2. **Push:** Whenever anything under `scripts/**` or `.github/workflows/readme.yml` changes.
3. **Manual:** From the **Actions** tab via `workflow_dispatch`.

If `assets/profile.svg` changes, `github-actions[bot]` commits it with `chore: rebuild profile card` and pushes.

## Running Locally

Zero third-party dependencies (Python standard library only):

```bash
# Preview layout without live data (renders "-" placeholders)
python scripts/build.py
```

To include live GitHub stats locally, set `GH_TOKEN` first:

```powershell
# PowerShell
$env:GH_TOKEN = "your_token_here"
python scripts/build.py
```
