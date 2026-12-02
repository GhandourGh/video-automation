"""Fake story generator for `vam make --dry-run` and tests: exercises every stage for $0."""
from __future__ import annotations

import json
import random

WORDS = ("quiet morning ledger window coffee receipt elevator badge invoice umbrella"
         " lantern harbor signature contract hallway napkin ticket garden ladder"
         " envelope compass mirror bracelet keyboard blanket station").split()


def fake_handler(seed: int = 0):
    rng = random.Random(seed)

    def handler(stage: str, system: str, user: str) -> dict:
        if stage == "premise":
            n = rng.randint(100, 999)
            return {"title": f"The Cleaner Everyone Ignored Owned The Building ({n})",
                    "logline": "A cleaner is mocked, then revealed as the owner.",
                    "hook_line": "Nobody at the gala knew who was holding the mop.",
                    "twist": "hidden identity"}
        if stage == "write":
            scenes = []
            for i in range(10):
                body = " ".join(rng.choice(WORDS) for _ in range(58))
                scenes.append({
                    "narration": f"Scene {i + 1} begins. {body.capitalize()}. The room went silent.",
                    "visual": f"Illustrated frame {i + 1}: a crowded room, one person standing apart.",
                })
            return {"title": json.loads(user)["premise"]["title"], "scenes": scenes,
                    "description": "Test story. What would you have done?", "tags": ["test"]}
        if stage == "qa":
            return {"scores": {k: 8 for k in ("hook", "arc", "twist", "originality", "pacing", "policy_safety")},
                    "problems": [], "fix_instructions": ""}
        raise ValueError(stage)

    return handler
