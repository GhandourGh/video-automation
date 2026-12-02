"""Script stage: premise -> full story -> deterministic checks -> LLM editor score -> one rewrite."""
from __future__ import annotations

import json
import random
import re

from ..config import StoryCfg
from ..errors import QualityRejected
from ..prompts import FEATURES, PREMISE_SYSTEM, QA_SYSTEM, WRITE_SYSTEM

SENTENCE_SPLIT = re.compile(r"(?<=[.!?…])[\"”’]?\s+(?=[\"“A-Z0-9])")


def split_sentences(text: str) -> list[str]:
    text = re.sub(r"\s+", " ", text).strip()
    parts = SENTENCE_SPLIT.split(text)
    return [p.strip() for p in parts if p.strip()]


def word_count(text: str) -> int:
    return len(re.findall(r"[A-Za-z0-9']+", text))


def trigrams(text: str) -> set[tuple[str, ...]]:
    words = re.findall(r"[a-z0-9']+", text.lower())
    return {tuple(words[i:i + 3]) for i in range(len(words) - 2)}


def max_overlap(text: str, others: list[str]) -> float:
    """Share of this script's 3-grams that already appear in one past script."""
    mine = trigrams(text)
    if not mine:
        return 0.0
    return max((len(mine & trigrams(o)) / len(mine) for o in others), default=0.0)


def pick_features(rng: random.Random) -> dict:
    return {axis: rng.choice(values) for axis, values in FEATURES.items()}


def deterministic_problems(script: dict, cfg: StoryCfg, past: list[str]) -> list[str]:
    problems = []
    scenes = script.get("scenes") or []
    if not 8 <= len(scenes) <= 14:
        problems.append(f"needs 8-14 scenes, has {len(scenes)}")
    if any(not s.get("narration") or not s.get("visual") for s in scenes):
        problems.append("every scene needs narration and visual")
    text = " ".join(s.get("narration", "") for s in scenes)
    wc = word_count(text)
    if not cfg.words_min <= wc <= cfg.words_max:
        problems.append(f"narration must be {cfg.words_min}-{cfg.words_max} words, has {wc}")
    title = script.get("title", "")
    if not 10 <= len(title) <= 100:
        problems.append("title must be 10-100 characters")
    overlap = max_overlap(text, past)
    if overlap > cfg.repetition_max_overlap:
        problems.append(f"too similar to a previous script ({overlap:.0%} shared phrases)")
    return problems


def run(video: dict, *, llm, db, cfg: StoryCfg, max_rewrites: int, rng: random.Random | None = None) -> dict:
    vid = video["id"]
    rng = rng or random.Random()
    features = video["data"].get("features") or pick_features(rng)

    premise = video["data"].get("premise")
    if not premise:
        user = json.dumps({
            "constraints": features,
            "recent_titles_to_avoid": db.past_titles(limit=50),
        })
        premise = llm.complete_json(system=PREMISE_SYSTEM, user=user, stage="premise", video_id=vid).data
        db.update_video(vid, data={"features": features, "premise": premise}, title=premise.get("title"))

    write_system = WRITE_SYSTEM.replace("{words_min}", str(cfg.words_min)).replace("{words_max}", str(cfg.words_max))
    past = db.past_scripts(exclude=vid)
    feedback = None
    last_report = None
    for attempt in range(max_rewrites + 1):
        user = {"premise": premise, "features": features}
        if feedback:
            user["previous_draft_problems"] = feedback
        script = llm.complete_json(system=write_system, user=json.dumps(user), stage="write",
                                   video_id=vid, max_output_tokens=9000).data

        problems = deterministic_problems(script, cfg, past)
        if not problems:
            report = llm.complete_json(system=QA_SYSTEM, user=json.dumps(script), stage="qa",
                                       video_id=vid, max_output_tokens=4000).data
            scores = report.get("scores", {})
            low = {k: v for k, v in scores.items() if not isinstance(v, (int, float)) or v < cfg.qa_min_score}
            if scores and not low:
                text = " ".join(s["narration"] for s in script["scenes"])
                db.log_event("qa_pass", f"Script passed QA on attempt {attempt + 1}", vid, scores=scores)
                return {
                    "script": script,
                    "script_text": text,
                    "qa": report,
                    "word_count": word_count(text),
                    "title": script["title"],
                }
            problems = [f"low score {k}={v}" for k, v in low.items()] + report.get("problems", [])
            feedback = report.get("fix_instructions") or "; ".join(problems)
            last_report = report
        else:
            feedback = "; ".join(problems)
        db.log_event("qa_fail", f"Attempt {attempt + 1} failed: {'; '.join(problems)[:500]}", vid)

    raise QualityRejected(f"script failed QA after {max_rewrites + 1} attempts: {feedback}"
                          + (f" (last scores {last_report.get('scores')})" if last_report else ""))
