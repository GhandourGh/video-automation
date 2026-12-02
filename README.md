# Video Automation (AI content machine)

Status: **Phase 1 — pipeline core built (script → voice → render with hard spending caps). Setup: docs/SETUP.md.**

## Goal
Autonomous pipeline that researches, scripts, voices, renders, publishes and measures short videos, and improves from data. Human only for approvals, errors, money and policy.

## Current plan (MVP)
One genre (original drama / karma stories, English, 3–5 min), one YouTube channel, 1 video/day, running on a MacBook Air M1:
trend sources → script (LLM) → QA rubric + fact check → Azure Neural TTS → stock + generated stills → FFmpeg render → human approval (first 30 videos) → YouTube Data API upload → 48h metrics into PostgreSQL.

## Key constraints (verified 2026-12-02)
- TikTok Direct Post: unaudited = private only, 5 users/day; audit rejects personal/internal tools → use an audited aggregator (Upload-Post) in Phase 3.
- YouTube: public uploads allowed without audit; uploads have a separate 100/day bucket.
- YouTube demonetizes mass-produced/template AI content → quality over volume.
- Snapchat Spotlight: approval required → skipped.

See `docs/adr/` for decisions and `docs/PROGRESS.md` for status.
