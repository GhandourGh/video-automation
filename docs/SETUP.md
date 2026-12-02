# Setup (MacBook Air M1)

## 1. Tools
```bash
brew install ffmpeg uv
git clone https://github.com/GhandourGh/video-automation && cd video-automation
uv venv && uv pip install -e ".[dev]"
source .venv/bin/activate
vam make --dry-run      # $0 end-to-end test with fake story, silent audio, test cards
```

## 2. Azure (Azure for Students credit)
In https://portal.azure.com, one resource group (e.g. `vam`), region close to you (e.g. West Europe / Sweden Central):

1. **Azure OpenAI** (in Azure AI Foundry): create the resource, then deploy model `gpt-5-mini`
   (Global Standard). Copy the endpoint, a key and the deployment name.
   - Not verified: whether your Students subscription is allowed to create Azure OpenAI resources
     or has quota for this model. If creation is refused, tell the assistant; the fallback is
     OpenAI's API with prepaid credit (prepaid = natural hard cap).
2. **Speech** service: create it, pricing tier **Free F0** (500k characters/month of neural voice).
   Copy key and region.

Never paste keys into chat. Put them in `.env` (copy `.env.example`). `.env` is git-ignored.

## 3. Check and run
```bash
vam doctor          # tools present, env vars present (not proof the keys work)
vam make            # first real video: script -> voice -> test-card visuals -> render
vam status          # spend today/month, recent videos
vam kill "reason"   # emergency stop: every paid call is refused
vam resume
```
Output: `data/videos/<id>/final.mp4`. Card visuals are test-only and cannot be approved for publishing.

## Spending limits (config.yaml)
`$15/month`, `$1/day`, `$0.40/video`, `1 video/day`. Enforced in code before every paid call (see ADR 0003).
Hitting the monthly cap trips the kill switch. Alerts at 50/80/100% go to the log and to `VAM_NOTIFY_URL` if set
(e.g. install the ntfy app and use `https://ntfy.sh/<your-random-topic>`).
