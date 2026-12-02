# User decisions (2026-12-02)
- Language: English, global audience. Not Arabic.
- Niche: viral stories → original horror (ADR 0006).
- Repo: yes, private GitHub repo `video-automation`.
- Azure credit: Azure for Students (~$80 left; subscription disables when credit runs out = hard stop; expires 12 months after activation).
- Human approval on first 30 videos: yes.
- Monthly hard cap: as low as possible → start at $15/month app-enforced, $1/day, $0.25/video. No TikTok aggregator until the channel shows traction (keeps fixed cost $0).

# Update 2026-12-02 13:35 (Paris)
- Horror dropped by the user. ADR 0006 superseded.
- Format: 3–5 minute YouTube videos telling one story (long-form, not Shorts). Shorts cut-downs optional later for discovery.
- Genre: original drama / karma stories with a status-reversal twist (confirmed 2026-12-02, user said "ok lets start"). See docs/research/2026-12-youtube-story-landscape.md.
- Visual style: open experiment, stickman renderer vs illustrated stills (ADR 0007). Test cards until then.

# Update 2026-12-02 14:06 (Paris)
- No Higgsfield. Images via OpenAI (GPT Image) or Google (Gemini / Nano Banana) APIs. Consumer ChatGPT/Gemini subscriptions cannot be called by the pipeline; an API key with billing (or the Azure credit) is needed.
- Test clips (2026-12-02) chose: warm storybook illustration style tested well; Kokoro-82M voice (free, local, Apache-2.0) tested well as narrator (am_michael).
- Image cost (unverified): Nano Banana ~$0.039/image per a third-party summary; ~10 images/video ≈ $0.40, which equals the per-video cap. Verify official prices before wiring.

# Update 2026-12-02 (Paris)
- Images: Azure OpenAI GPT Image model, paid from the Azure for Students credit (user: "set it up on Azure"). Quality `low`, 1536x1024, one image per scene.
- Voice: Kokoro `am_michael` locally, $0. Azure Speech optional.
