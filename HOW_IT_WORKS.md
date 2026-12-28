# How This GitHub Profile README Works

This repository generates a single animated SVG profile card (`assets/profile.svg`) using Python and keeps it updated automatically with GitHub Actions.

It is **semi-dynamic**: live GitHub stats, activity, avatar, and recent commits are fetched automatically every day, while your bio, projects, and toolbox are edited directly in code.

## Architecture

```mermaid
flowchart LR
    A["Trigger: daily cron / push to scripts/ / manual run"] --> B[".github/workflows/readme.yml"]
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
| `README.md` | The profile page shown on GitHub: top GIF banner, quick links bar, and `<img src="assets/profile.svg">`. |
| `scripts/build.py` | Fetches live GitHub data and builds the entire `850x1400` animated SVG from scratch. |
| `.github/workflows/readme.yml` | GitHub Action that runs `scripts/build.py` and commits `assets/profile.svg` when it changes. |
| `assets/profile.svg` | Generated output file. Do **not** edit this by hand — your changes will be overwritten on the next rebuild. |

## What Updates Automatically vs Manually

### Auto-fetched (live from GitHub)
Inside `scripts/build.py`:
- **`fetch()`** calls the GitHub GraphQL API using `GH_TOKEN` to get:
  - Total commits this year (`totalCommitContributions`)
  - Pull requests (`pullRequests.totalCount`)
  - Total stars across up to 100 public, non-fork repos
  - Contribution calendar (last 38 weeks displayed as a heatmap)
  - Current streak, best streak, and past-12-months total
  - Latest 5 commits authored by `USER` across the 8 most recently pushed public, non-fork repos (excluding the profile README repo itself)
- **`avatar()`** downloads `https://github.com/<USER>.png?size=240` and embeds it directly into the SVG as a base64 image. If the download fails, it falls back to a generated identicon.

### Edited manually
- **`PROJECTS`** in `scripts/build.py` — the 6 project cards (title, 2 description lines, tech stack, status label, accent color).
- **`STACK`** in `scripts/build.py` — the 5 toolbox rows and their skill badges.
- **About text** in `render()` inside `scripts/build.py` — display name, bio lines, and the blinking status message.
- **Banner & top links** in `README.md` — GIF URL, quick links, and image `alt` text.

## Common Edits

### 1. Replace a project
Edit the tuple you want to swap in `PROJECTS` inside `scripts/build.py`:
```python
("Title", "Short description line 1", "Short description line 2", "Tech stack", "Status", GREEN)
```
Available accent color constants: `GREEN`, `BLUE`, `AMBER`.

Commit and push — GitHub Actions will rebuild `assets/profile.svg` automatically.

### 2. Add or remove project rows
The card layout uses fixed vertical (`y`) coordinates and expects **6 projects** (2 columns x 3 rows). If you change the number of rows:
- Each row adds or removes `132` px.
- Update the `y` positions for `toolbox`, `activity`, and `latest commits` inside `render()`.
- Update `height="1400"` and `viewBox="0 0 850 1400"` at the bottom of `render()` by the same delta.

### 3. Update skills / toolbox
Edit `STACK` in `scripts/build.py`. Keep it to 5 rows (or adjust the toolbox panel height `202` and the `y` coordinates below it).

### 4. Update top links or banner
Edit `README.md` directly — no rebuild needed.

## Automation Schedule

`.github/workflows/readme.yml` runs on:
1. **Schedule:** Daily at `03:17 UTC` (`cron: "17 3 * * *"`).
2. **Push:** Whenever anything under `scripts/**` or `.github/workflows/readme.yml` changes.
3. **Manual:** From the **Actions** tab via `workflow_dispatch`.

If the rebuilt `assets/profile.svg` differs from the committed version, the bot (`github-actions[bot]`) commits it with `chore: rebuild profile card` and pushes.

## Running Locally

You can run the script with no third-party dependencies (Python standard library only):

```bash
# Preview layout without live data (shows "-" placeholders for stats)
python scripts/build.py
```

To include live GitHub stats locally, set `GH_TOKEN` to a personal access token first:

```powershell
# PowerShell
$env:GH_TOKEN = "your_token_here"
python scripts/build.py
```

## Notes on Rendering & Animation
- Section headings and big stat numbers use a custom 5x7 bitmap pixel font (`G`) rendered as SVG `<path>` elements so they look identical on every OS/browser.
- Each project card gets a deterministic 7x7 mirrored identicon generated from the SHA-256 hash of its title.
- Entrance fade-ins (`.in`) and the blinking terminal cursor (`.blink`) use inline CSS animations and automatically turn off when the viewer has `prefers-reduced-motion: reduce` enabled.
