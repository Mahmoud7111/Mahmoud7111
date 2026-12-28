# How This GitHub Profile README Works

This repository generates a **100% dynamic** Unix / ASCII `neofetch`-style GitHub profile using Python's standard library only, split into clickable SVGs so every pinned repository and contact link opens directly instead of redirecting to a raw SVG blob page.

Every stat, repo card, bio field, language percentage, and activity row comes directly from the GitHub GraphQL API — nothing is hardcoded in the layout except your handle (`USER`), portrait URL (`AVATAR_URL`), and contact links (`LINK_CARDS`).

## Architecture

```mermaid
flowchart LR
    A["Trigger: every 6h / push to scripts/ / manual run"] --> B[".github/workflows/readme.yml"]
    B --> C["scripts/build.py"]
    D["GitHub GraphQL API + AVATAR_URL GIF"] --> C
    C --> E["assets/profile.svg + repo-*.svg + gitlog.svg + link-*.svg"]
    C --> F["Updates README.md pinned-repo URLs"]
    E --> G["Auto-commit & push"]
    F --> G
```

## Files

| File | Purpose |
| --- | --- |
| `README.md` | Renders `profile.svg`, auto-updated clickable `repo-*.svg` cards (between `PINNED_REPOS` markers), `gitlog.svg`, and the 4 clickable `link-*.svg` cards. |
| `scripts/build.py` | Fetches all live GitHub data, generates every SVG in `assets/`, and updates the pinned-repo link block in `README.md`. |
| `.github/workflows/readme.yml` | Runs `scripts/build.py` every 6 hours (with concurrency & rebase protection) and commits `assets/*.svg README.md`. |
| `assets/profile.svg` | Top dossier panel (wordmark, `01 · NEOFETCH`, `02 · ACTIVITY`, `03 · LANGUAGES & MATRIX`, `04` header). Wrapped in a profile link so it never opens as a raw blob. |
| `assets/repo-*.svg` | Individual clickable pinned-repository cards (`432x102`). Generated live on GitHub Actions. |
| `assets/gitlog.svg` | Bottom panel (`05 · GIT LOG` + footer). Wrapped in a profile link. |
| `assets/link-*.svg` | 4 clickable terminal keycap contact cards (Portfolio, LinkedIn, Email, Repos). |
| `.gitattributes` | Marks `assets/*.svg` as `merge=ours` to prevent local merge conflicts with bot commits. |
| `.gitignore` | Excludes Python cache files, local `.env` secrets, and OS/editor metadata. |
| `AGENTS.md` | Rules and verification steps for AI coding agents working in this repo. |

## Card Sections (All Dynamic)

1. **Top index line + ASCII wordmark** — Handle, revision date, and ANSI-shadow block wordmark (`MAHMOUD SAYED`), all with staggered `.fade` reveal animations.
2. **01 · Neofetch dossier** — Framed animated GIF portrait (`AVATAR_URL`, embedded as base64 with an ASCII offline fallback) beside live GitHub metadata and palette swatches.
3. **02 · Activity `[31-day histogram]`** — 31-day bar chart with peak highlight beside 12m contributions, yearly commits, current/longest streak, merged PRs, and issues/repos.
4. **03 · Languages & Matrix** — Top 6 languages with ASCII bar meters beside a compact 24-week contribution density grid.
5. **04 · Pinned Repos `[clickable repo-*.svg]`** — Automatically pulls your pinned GitHub repositories (tops up with most recently pushed public non-fork repos if fewer than 6 are pinned). Each card is a standalone SVG wrapped in its real `<a href="https://github.com/...">` URL inside `README.md`.
6. **05 · Git Log `[contribution activity]`** — Latest 6 public commits and PRs across **all** repositories you contributed to via `contributionsCollection.commitContributionsByRepository` and `pullRequestContributions`.
7. **Clickable link cards (`assets/link-*.svg`)** — 4 matching matte terminal keycap SVGs wrapped in real `<a>` links.

> **Note on private contributions:** GitHub's built-in `GITHUB_TOKEN` only counts **public** contributions in `contributionsCollection`. To match your logged-in profile total including private contributions, store a PAT with `read:user` scope as a secret and pass it as `GH_TOKEN` in `.github/workflows/readme.yml`.

## Common Edits

- **Change displayed projects:** Pin/unpin repositories directly on your GitHub profile page — both the `repo-*.svg` cards and their `README.md` URLs update automatically on the next workflow run.
- **Change bio, location, company, or website:** Edit your GitHub profile settings — no code edit needed.
- **Change portrait GIF:** Update `AVATAR_URL` at the top of `scripts/build.py`.
- **Change clickable link cards:** Update `LINK_CARDS` in `scripts/build.py` and the matching `<a href="...">` URLs in `README.md`.

## Running Locally

Zero third-party dependencies (Python standard library only):

```bash
# Offline preview (safe: leaves existing README.md pinned-repo block untouched)
python scripts/build.py
```

With live GitHub data:

```powershell
$env:GH_TOKEN = "your_token_here"
python scripts/build.py
```
