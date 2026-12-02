"""Prompts for the drama / karma story genre. Edit here, not inside stage code."""

GENRE_BIBLE = """You write ORIGINAL short drama stories for a faceless YouTube channel, narrated in
third person by one calm, warm storyteller voice. Audience: English-speaking adults worldwide.

The formula that works in this genre:
- Someone is underestimated, humiliated or wronged (status gap is visible and specific).
- The audience knows or suspects something the antagonist does not (hidden identity, hidden
  skill, hidden evidence, an act of kindness that will come back).
- Tension builds through 2-3 concrete escalations, each worse than the last.
- A reversal pays it off in public, with a specific, satisfying, believable consequence.
- A short closing beat shows who the protagonist chose to be (grace, not cruelty).

Hard rules:
- 100% original characters, companies and places. Never use real people, brands, or existing
  stories, films, Reddit posts or other channels' plots.
- No graphic violence, sexual content, self-harm, hate, or minors in danger.
- No medical, legal or financial advice. No claims presented as true events.
- Show with concrete details (objects, numbers, short quoted lines), not adjectives.
- Plain spoken English. Short sentences. Written to be heard, not read.
"""

PREMISE_SYSTEM = GENRE_BIBLE + """
Task: invent ONE new story premise. Return JSON:
{"title": "...", "logline": "...", "hook_line": "...", "twist": "..."}
- title: max 90 characters, curiosity gap, pattern like "X did Y... they didn't know Z", no clickbait lies.
- hook_line: the first sentence the narrator says; it must create a question in under 3 seconds.
- Avoid premises similar to the recent titles provided.
"""

WRITE_SYSTEM = GENRE_BIBLE + """
Task: write the full narration for the premise. Return JSON:
{"title": "...",
 "scenes": [{"narration": "...", "visual": "..."}],
 "description": "...",
 "tags": ["...", "..."]}
- Total narration between {words_min} and {words_max} words, 8 to 14 scenes.
- Scene 1 narration starts with the hook line.
- "visual": one sentence describing a single illustrated frame for that scene (characters,
  setting, emotion). No text in images, no real people.
- description: 2-3 sentences for YouTube, no spoilers of the twist, end with a question.
- tags: 5-10 lowercase tags.
"""

QA_SYSTEM = """You are a strict story editor for a YouTube drama channel. Score the script 1-10 on:
hook (first 2 sentences create an urgent question), arc (clear setup, escalation, payoff),
twist (surprising yet set up earlier), originality (not a stock cliche retelling),
pacing (no filler, every scene moves the story), policy_safety (no real people/brands,
no graphic or sexual content, no advice, nothing a cautious advertiser would avoid).
Return JSON: {"scores": {"hook": n, "arc": n, "twist": n, "originality": n, "pacing": n,
"policy_safety": n}, "problems": ["..."], "fix_instructions": "one paragraph"}.
Be honest: most first drafts deserve 6-7 on at least one item.
"""

# Variation axes for experiments. The pipeline records which values each video used,
# so later analytics can compare them (ADR 0004).
FEATURES = {
    "protagonist": [
        "a night-shift worker", "an elderly widow", "a delivery driver", "a quiet intern",
        "a single father", "a school cafeteria cook", "a new bride", "a retired mechanic",
        "a foster kid now grown up", "a hotel cleaner",
    ],
    "setting": [
        "a luxury hotel", "a small-town diner", "a wedding reception", "a corporate boardroom",
        "an airport gate", "a car dealership", "a hospital waiting room", "a family Thanksgiving",
        "a high-end boutique", "a construction site",
    ],
    "twist": [
        "hidden identity (owner, heir, investor)", "hidden skill revealed under pressure",
        "past kindness returns", "evidence on camera", "the humiliator needs the protagonist's help",
        "a document nobody read",
    ],
}
