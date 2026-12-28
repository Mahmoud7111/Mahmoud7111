# How This GitHub Profile README Works

This repository generates a **100% dynamic** Unix / ASCII `neofetch`-style SVG profile card (`assets/profile.svg`) using Python's standard library only and keeps it updated automatically with GitHub Actions.

Every stat, repo card, bio field, language percentage, and commit row comes directly from the GitHub GraphQL API — nothing is hardcoded in the card layout except your handle (`USER`) and portrait URL (`AVATAR_URL`).

## Architecture

```mermaid
flowchart LR
    A["Trigger: every 6h / push to scripts/ / manual run"] --> B[".github/workflows/readme.yml"]
    B --> C["scripts/build.py"]
    D["GitHub GraphQL API + AVATAR_URL GIF"] --> C
    C --> E["assets/profile.svg"]
    E --> F["Auto-commit & push"]
    F --> G["README.md displays profile.svg"]
```

## Files

| File | Purpose |
| --- | --- |
| `README.md` | Minimal profile entry point: renders `assets/profile.svg` and clean text links. |
| `scripts/build.py` | Fetches all live GitHub data and builds the self-contained ASCII terminal dossier SVG. |
| `.github/workflows/readme.yml` | Runs `scripts/build.py` every 6 hours (with concurrency & rebase protection) and commits `assets/profile.svg`. |
| `assets/profile.svg` | Generated output file. Do **not** edit by hand. |
| `.gitattributes` | Marks `assets/profile.svg` as `merge=ours` to prevent local merge conflicts with bot commits. |
| `.gitignore` | Excludes Python cache files, local `.env` secrets, and OS/editor metadata. |
| `AGENTS.md` | Rules and verification steps for AI coding agents working in this repo. |

## Card Sections (All Dynamic)

1. **Terminal window bar + ASCII wordmark** — Handle, revision date, and crisp ANSI-shadow block wordmark.
2. **Neofetch dossier** — Framed animated GIF portrait (`AVATAR_URL`, embedded as base64 with an ASCII offline fallback) beside live GitHub metadata (name, bio, location, company, account age, public repos, stars, forks, followers/following, commits, merged PRs, website) and palette swatches.
3. **Activity `[31-day histogram]` + Totals** — 31-day bar chart with peak highlight beside 12m contributions, yearly commits, current/longest streak, merged PRs, and issues/repos.
4. **Languages `[by bytes]` + 24-week matrix** — Top 6 languages with ASCII bar meters (`████░░░░`) beside a compact 24-week contribution density grid.
5. **Pinned Repos `[github pinnedItems]`** — Automatically pulls your pinned GitHub repositories (tops up with most recently pushed public non-fork repos if fewer than 6 are pinned), showing name, description, primary language, stars, forks, and last push month.
6. **Git Log `[contribution activity]`** — Latest 6 public commits and PRs across **all** repositories you contributed to (owned, collaborator, and external) via `contributionsCollection.commitContributionsByRepository` and `pullRequestContributions`, showing short SHA or `PR#`, repo name, title, and date.
7. **Footer** — Refresh cadence and UTC sync timestamp.

> **Note on private contributions:** GitHub's built-in `GITHUB_TOKEN` only counts **public** contributions in `contributionsCollection`. If you want private contributions included in your total count to match your logged-in profile page exactly, add a personal access token with `read:user` scope as a repository secret and pass it as `GH_TOKEN`.

## Common Edits

- **Change displayed projects:** Pin/unpin repositories directly on your GitHub profile page — the card updates automatically on the next workflow run.
- **Change bio, location, company, or website:** Edit your GitHub profile settings — no code edit needed.
- **Change portrait GIF:** Update `AVATAR_URL` at the top of `scripts/build.py`.
- **Change top links:** Edit `README.md` directly.

## Automation & Conflict Protection

`.github/workflows/readme.yml` runs on:
1. **Schedule:** Every 6 hours (`cron: "0 */6 * * *"`).
2. **Push:** Whenever anything under `scripts/**` or `.github/workflows/readme.yml` changes.
3. **Manual:** From the **Actions** tab via `workflow_dispatch`.

To avoid conflicts with bot commits:
- The workflow uses `concurrency` (`cancel-in-progress: true`) and runs `git pull --rebase -X theirs origin main` before pushing.
- `.gitattributes` sets `assets/profile.svg merge=ours` (enable once per clone with `git config merge.ours.driver true`).

## Running Locally

Zero third-party dependencies (Python standard library only):

```bash
# Offline preview (renders ASCII fallback emblem & placeholder labels)
python scripts/build.py
```

With live GitHub data:

```powershell
$env:GH_TOKEN = "your_token_here"
python scripts/build.py
```
