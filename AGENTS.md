# AGENTS.md

Guidelines for AI coding agents working in this repository.

## Project Overview
This is a GitHub profile README repository (`Mahmoud7111/Mahmoud7111`).
- `scripts/build.py` generates `assets/profile.svg` — a **100% dynamic** Unix / ASCII `neofetch`-style terminal dossier using Python 3.12 stdlib only.
- `.github/workflows/readme.yml` runs `scripts/build.py` every 6 hours (`0 */6 * * *`), on pushes to `scripts/**` or the workflow file, and via `workflow_dispatch`, then commits any changes to `assets/profile.svg`.
- `README.md` renders `assets/profile.svg` plus minimal text links (no duplicate banner GIF, no badge walls).
- `HOW_IT_WORKS.md` documents the architecture and common edits.
- `.gitattributes` marks `assets/profile.svg` as `merge=ours` to avoid local merge conflicts with bot commits (requires `git config merge.ours.driver true` locally).

## Design & Content Decisions
- **100% dynamic data.** Fetch profile metadata, pinned repositories (`pinnedItems`, topped up with recently pushed public non-fork repos), languages by bytes, contribution calendar/histogram, streaks, and `git log --graph` commits from the GitHub GraphQL API. Do **not** reintroduce hardcoded `PROJECTS`, `STACK`, or bio copy.
- **No AI slop.** Keep the matte charcoal-olive terminal aesthetic (`#0d0f0e` background, `#131614` surface, `#242925` hairline borders, `#e4e2dc` bone ink, restrained sage `#7fc99b` + sparse brass `#d4b178`). No neon gradients, glowing orbs, or fake window chrome.
- **Unified grid rhythm.** Use `PAD = 32`, `SEC_TOP = 28`, `SEC_BOT = 30`, indexed section rules (`01`..`05`), and the shared `x = 440` center gutter for two-column sections.
- **Animated portrait.** Embed `AVATAR_URL` as a base64 data URI inside `assets/profile.svg` (with a `4_000_000`-byte guard and `FALLBACK_ASCII` offline fallback).

## Rules & Conventions
- **Do not hand-edit `assets/profile.svg`.** Always modify `scripts/build.py` and re-run it to regenerate the SVG.
- **Zero external Python dependencies.** Keep `scripts/build.py` strictly on Python 3.12 stdlib (`urllib`, `json`, `base64`, `collections`, `datetime`, `pathlib`, `textwrap`, etc.).
- **Safe offline fallback.** `python scripts/build.py` must succeed even without `GH_TOKEN` or network access.
- **Never commit secrets or tokens.** Use `GH_TOKEN` via environment variable / GitHub Actions secrets.
- **Keep SVG self-contained & accessible.** Inline CSS animations only, and always include `@media (prefers-reduced-motion: reduce)`.
- **Keep conflict protection intact.** Preserve `concurrency` and `git pull --rebase -X theirs origin main` in `.github/workflows/readme.yml`, and preserve `.gitattributes`.
- **Keep docs in sync.** When changing layout sections, schedule, or required tokens/secrets, update `HOW_IT_WORKS.md`.

## Verification
After editing `scripts/build.py`:
1. `python -m py_compile scripts/build.py`
2. `python scripts/build.py` (confirms offline rendering works without errors)
3. Inspect `assets/profile.svg` for valid XML and expected dimensions (`xml.etree.ElementTree.parse`).
4. If editing `WORDMARK`, confirm every row has the exact same character length.
