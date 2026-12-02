# ADR 0007: Reuse agent-video-toolkit tools and the stickman Code Engine renderer as libraries
Status: proposed 2026-12-02

Evaluated (both MIT, both actively maintained as of 2026-12-02):

## digitalsamba/agent-video-toolkit (Python + Remotion)
- Has: voiceover (ElevenLabs / Qwen3-TTS), FLUX.2 images, ACE-Step music, caption alignment, QC (loudness, picture), 9:16 cut-downs, youtube_upload.py, youtube_stats.py, media_spend.py (JSONL spend ledger), video_job.py (brief→MP4, experimental).
- Open models run on the user's Modal account (Starter plan advertises $30/month free compute) — potentially cheaper than paid TTS/image APIs.
- Designed for explainers with a human director inside Claude Code, not for narrative stories or unattended runs. Remotion free only up to 3 people.
- Use: import individual tools (voiceover, captions, qc, youtube_upload/stats, media_spend). Do not adopt its agent workflow as the orchestrator.

## kaomei/stickman-video-director (agent skill + Node renderer)
- 18 drawn styles. B "Code Engine": JSON manifest → local Node (canvas, sharp) + FFmpeg render with captions, SFX, resumable shot cache. A "Model Engine" relies on Google Flow in a browser with manual credits → not automatable.
- Built around mandatory human approval gates ("never run approve based on your own checks") and long agent-driven review; each video would burn many agent tokens → incompatible with the $15/month cap if run as-is.
- Use: B renderer (B1 Minimal Line / B2 Colorful Hand-Drawn) as a visual style candidate; our pipeline generates the manifest deterministically.

## Why
Drawn stickman styles are a differentiator against the realistic AI-image drama channels and make character consistency cheap. Running either project as an "agent per video" is too expensive and not unattended; using their scripts as libraries keeps per-video cost in cents.

## Open question
A/B test: stickman-style drama stories vs illustrated-still drama stories (first 20 videos).
