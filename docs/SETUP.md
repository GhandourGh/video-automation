# Setup (MacBook Air M1)

## 1. Tools
```bash
brew install ffmpeg uv
git clone https://github.com/GhandourGh/video-automation && cd video-automation
uv venv && uv pip install -e ".[dev,kokoro]"
vam setup-voice         # downloads the free Kokoro narrator (~350 MB, once)
source .venv/bin/activate
vam make --dry-run      # $0 end-to-end test with fake story, silent audio, test cards
```

## 2. Azure (Azure for Students credit)
In https://portal.azure.com, one resource group (e.g. `vam`), region close to you (e.g. West Europe / Sweden Central):

1. **Azure OpenAI** (in Azure AI Foundry): create the resource, then deploy two models (Global Standard):
   - `gpt-5-mini` (scripts) -> `AZURE_OPENAI_DEPLOYMENT`
   - the current GPT Image model in the catalog (scene illustrations) -> `AZURE_OPENAI_IMAGE_DEPLOYMENT`
   Copy the endpoint and a key.
   - Not verified: Students-subscription quota for these models, and the per-image price.
     `config.yaml` uses placeholder prices ($0.02 per low-quality image); check the Azure pricing page.
   - Known (2026-12-02): Azure for Students had 0 quota for every GPT Image model. Fallback: `images.provider: openai`
     with `OPENAI_API_KEY` + `OPENAI_IMAGE_MODEL` from platform.openai.com (prepaid credit, auto-recharge off).
   - Students subscriptions allow only some regions; Poland Central worked for gpt-5-mini.
2. **Speech is not needed**: narration uses Kokoro (free, runs on your Mac). Switch `voice.provider: azure`
   only if you want an Azure neural voice (then create a Speech resource, Free F0).

Never paste keys into chat. Put them in `.env` (copy `.env.example`). `.env` is git-ignored.

## 3. Check and run
```bash
vam doctor          # tools present, env vars present (not proof the keys work)
vam make            # first real video: script -> voice -> illustrations -> render
vam status          # spend today/month, recent videos
vam kill "reason"   # emergency stop: every paid call is refused
vam resume
```
Output: `data/videos/<id>/final.mp4`. Set `images.provider: cards` for a $0 image-free test; card videos cannot be approved for publishing.

## Spending limits (config.yaml)
`$15/month`, `$1/day`, `$0.40/video`, `1 video/day`. Enforced in code before every paid call (see ADR 0003).
Hitting the monthly cap trips the kill switch. Alerts at 50/80/100% go to the log and to `VAM_NOTIFY_URL` if set
(e.g. install the ntfy app and use `https://ntfy.sh/<your-random-topic>`).
