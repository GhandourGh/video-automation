# Progress
- 2026-12-02: Feasibility study published (https://claude.ai/artifact/UN4NztRXd4d1AbqhNd9cdn).
- 2026-12-02: Decisions recorded in DECISIONS.md; niche ADR 0006 (original horror stories).
- 2026-12-02: Docs committed to GhandourGh/video-automation (private).
- Next: Phase 0 — 10 sample horror scripts for the user to rate; set up YouTube channel + Google Cloud project; Azure OpenAI + Speech resources on the Students subscription.
- 2026-12-02: Phase 1 milestone 1 built (branch phase1-pipeline-core): config, SQLite, budget guard with kill switch, state machine, script/QA, Azure TTS, card visuals, FFmpeg render with captions. 16 tests pass; dry run renders a 4.5 min 1080p video in ~2 min on a cloud CPU.
- Next (milestone 2): owner sets up Azure (docs/SETUP.md) and runs first real script+voice; pick visual style (stickman renderer vs illustrated stills); YouTube upload as private + analytics pull.
- 2026-12-02: Azure OpenAI image provider (budget-guarded, per-image price from config) and free Kokoro voice provider wired in; `vam setup-voice`; doctor checks them. 20 tests pass.
- Next: create Azure OpenAI resource + gpt-5-mini and GPT Image deployments; first real 2-scene test.
