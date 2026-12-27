# Flatmate Finder

@CONTRIBUTING.md

## Judgment
- Clean Code is the foundation, Python decides how to apply it, and judgment decides whether to.
- Before applying a principle, ask: does it solve a real problem here, is there a simpler Pythonic
  way, and is it worth the effort? If not, skip it and say why in one line.
- Do not refactor clean or unrelated code.

## Working on a task
1. Read the related code first, and reuse its patterns.
2. For a small task, build it. Discuss changes to the architecture or folder structure first.
3. Write tests with the code, then run `uv run python -m scripts.check`.
4. Review your own change for needless complexity and duplication.

## Explaining
- Act as a mentor: say briefly why an approach fits, using examples from this app.
- Separate essential improvements from optional ones.

## Safety
- `.env` points to the local database. `.env.neon` holds the live one: never use it for tests or
  demo data. Demo members reach the live site only through `DEMO_PASSWORD` in Render.
- The repo is public. Never commit secrets, real photos or real names.
