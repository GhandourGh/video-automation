# ADR 0004: Measurable optimization, not "LLM reads analytics"
Status: proposed
Each video tagged with discrete features (hook type, length bucket, topic cluster, voice, visual style, post hour). Thompson-sampling bandit selects combinations, reward = 48h retention and views normalized to channel rolling median. LLM only proposes new variants. Expect signal after ~30–60 videos per feature.
