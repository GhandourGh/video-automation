# ADR 0001: Single Python service with a Postgres state machine
Status: proposed
Decision: one Python app; each video is a row moving idea→scripted→voiced→visuals→rendered→qa_passed→scheduled→published→measured. Stages are idempotent jobs with retry limits (3 per call, 1 regeneration per stage), failures park the video.
Rejected: n8n (extra infra, hard to test, cost controls weaker), multi-agent frameworks (redundant LLM calls, no measurable gain).
