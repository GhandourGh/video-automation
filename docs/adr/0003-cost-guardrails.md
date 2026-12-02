# ADR 0003: App-enforced spending limits
Status: proposed
Every paid call goes through one wrapper: estimate → reserve against per-video, daily and monthly caps → refuse if over → record actual. Kill-switch flag checked by every job; auto-set on cap or error spike. Prefer prepaid balances (OpenAI credits, Azure credit) as the outer hard cap. Alerts at 50/80/100%. Cloud budget alerts are not relied on.
