# Instructions for AI assistants working on this repo

Read first: README.md, docs/DECISIONS.md, docs/PROGRESS.md, docs/adr/.

## Non-negotiables
- Every paid API call goes through `BudgetGuard.charge(...)` (vam/budget.py). No exceptions, no bypass flags.
- Never raise the caps in config.yaml without the owner's explicit approval.
- Retries are bounded (config.pipeline). Never add unbounded loops or automatic paid retries outside the runner.
- Content must be original fiction (see vam/prompts.py GENRE_BIBLE). No real people, brands, Reddit posts.
- Secrets only via environment / .env. Never commit or log them.
- Card visuals (`CardImages`) are test-only; `publishable` must stay False for them.

## Layout
- vam/config.py, db.py (SQLite), budget.py (caps, ledger, kill switch), pipeline.py (state machine)
- vam/stages/: script (premise, write, QA), voice (sentence TTS), visuals, render (FFmpeg)
- vam/providers/: llm (Azure OpenAI + Fake), tts (Kokoro local/free + Azure + Fake), images (Azure OpenAI GPT Image + Cards)
- tests/: `pytest -q` (no network, no keys, ~3 min because of FFmpeg)

## Working rules
- Update docs/PROGRESS.md and, for decisions, docs/DECISIONS.md or a new ADR in the same change.
- Keep it simple: one Python service, no agent frameworks, no orchestration platforms (ADR 0001).
