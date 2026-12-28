# AGENTS.md

Guidelines for AI coding agents working in this repository.

## Project Overview
This is a GitHub profile README repository (`Mahmoud7111/Mahmoud7111`).
- `scripts/build.py` generates `assets/profile.svg` using Python's standard library only (no third-party packages).
- `.github/workflows/readme.yml` runs `scripts/build.py` on a schedule, on pushes to `scripts/**` or the workflow file, and via `workflow_dispatch`, then commits any changes to `assets/profile.svg`.
- `README.md` renders the profile banner, quick links, and `assets/profile.svg`.
- `HOW_IT_WORKS.md` documents the architecture and common edits.

## Rules & Conventions
- **Do not hand-edit `assets/profile.svg`.** Always modify `scripts/build.py` and re-run it to regenerate the SVG.
- **Zero external Python dependencies.** Keep `scripts/build.py` strictly on Python 3.12 stdlib (`urllib`, `json`, `hashlib`, `base64`, `datetime`, `pathlib`, etc.).
- **Safe offline fallback.** `python scripts/build.py` must succeed even without `GH_TOKEN` (rendering graceful placeholder values).
- **Never commit secrets or tokens.** Use `GH_TOKEN` via environment variable / GitHub Actions secrets.
- **Keep SVG self-contained.** Embed the avatar as base64 data URI, keep CSS animations inline, and always include `@media (prefers-reduced-motion: reduce)`.
- **Keep docs in sync.** When changing layout sections, schedule, or required tokens/secrets, update `HOW_IT_WORKS.md`.

## Verification
After editing `scripts/build.py`:
1. `python -m py_compile scripts/build.py`
2. `python scripts/build.py` (confirms offline rendering works without errors)
3. Inspect the generated `assets/profile.svg` for valid XML and expected dimensions.
