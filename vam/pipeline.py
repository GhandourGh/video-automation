"""The state machine. Each video moves one stage at a time; each stage is idempotent.

new -> scripted -> voiced -> visualized -> awaiting_approval -> approved -> (published, milestone 2)
Any stage can send a video to `parked` (needs a human look) with the reason in `error`.
Budget refusals and the kill switch leave the video where it was, so it resumes later.
"""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .budget import BudgetExceeded, BudgetGuard, KillSwitchOn
from .config import Config
from .db import DB
from .errors import PermanentError, QualityRejected, TransientError
from .stages import render, script, visuals, voice

log = logging.getLogger("vam")

TERMINAL = {"awaiting_approval", "approved", "published", "parked", "rejected"}


@dataclass
class Providers:
    llm: object
    tts: object
    images: object


@dataclass
class RunResult:
    video_id: str
    state: str
    message: str


class Pipeline:
    def __init__(self, db: DB, cfg: Config, guard: BudgetGuard, providers: Providers,
                 retry_delay_s: float = 5.0):
        self.db, self.cfg, self.guard, self.p = db, cfg, guard, providers
        self.retry_delay_s = retry_delay_s
        self.stages: dict[str, tuple[str, Callable[[dict], dict]]] = {
            "new": ("scripted", self._script),
            "scripted": ("voiced", self._voice),
            "voiced": ("visualized", self._visuals),
            "visualized": ("awaiting_approval", self._render),
        }

    def workdir(self, vid: str) -> Path:
        d = self.cfg.data_dir / "videos" / vid
        d.mkdir(parents=True, exist_ok=True)
        return d

    # --- stage adapters -------------------------------------------------
    def _script(self, v):
        return script.run(v, llm=self.p.llm, db=self.db, cfg=self.cfg.story,
                          max_rewrites=self.cfg.pipeline.max_script_rewrites)

    def _voice(self, v):
        return voice.run(v, tts=self.p.tts, workdir=self.workdir(v["id"]),
                         pause_s=self.cfg.voice.sentence_pause_s)

    def _visuals(self, v):
        return visuals.run(v, images=self.p.images, workdir=self.workdir(v["id"]),
                           size=(self.cfg.render.width, self.cfg.render.height))

    def _render(self, v):
        return render.run(v, workdir=self.workdir(v["id"]), cfg=self.cfg.render)

    # --- runner ---------------------------------------------------------
    def start_new(self) -> str:
        ok, why = self.guard.can_start_video()
        if not ok:
            raise BudgetExceeded(why)
        vid = self.db.create_video()
        self.db.log_event("created", "New video started", vid)
        return vid

    def advance(self, vid: str) -> RunResult:
        runs = 0
        while True:
            video = self.db.get_video(vid)
            state = video["state"]
            if state in TERMINAL or state not in self.stages:
                return RunResult(vid, state, video.get("error") or "done")
            runs += 1
            if runs > self.cfg.pipeline.max_stage_runs_per_invocation:
                self.guard.kill(f"loop guard tripped on video {vid}")
                return RunResult(vid, state, "loop guard tripped")
            next_state, fn = self.stages[state]
            outcome = self._run_stage(video, state, next_state, fn)
            if outcome is not None:
                return outcome

    def _run_stage(self, video, state, next_state, fn) -> RunResult | None:
        vid = video["id"]
        attempts = self.cfg.pipeline.max_attempts_per_stage
        for attempt in range(1, attempts + 1):
            try:
                result = fn(video)
            except (BudgetExceeded, KillSwitchOn) as exc:
                self.db.update_video(vid, error=f"waiting: {exc}")
                self.db.log_event("paused", f"{state}: {exc}", vid)
                return RunResult(vid, state, f"paused: {exc}")
            except TransientError as exc:
                self.db.log_event("retry", f"{state} attempt {attempt}: {exc}", vid)
                if attempt < attempts:
                    time.sleep(self.retry_delay_s * attempt)
                    video = self.db.get_video(vid)
                    continue
                return self._park(vid, f"{state}: {exc}")
            except (QualityRejected, PermanentError) as exc:
                return self._park(vid, f"{state}: {exc}")
            except Exception as exc:  # unknown bug: never loop on it
                log.exception("unexpected error")
                return self._park(vid, f"{state}: unexpected {type(exc).__name__}: {exc}")
            title = result.pop("title", None)
            self.db.update_video(vid, state=next_state, data=result, title=title, error=None)
            self.db.log_event("stage_done", f"{state} -> {next_state}", vid)
            return None
        return self._park(vid, f"{state}: out of attempts")

    def _park(self, vid: str, reason: str) -> RunResult:
        self.db.update_video(vid, state="parked", error=reason[:2000])
        self.db.log_event("parked", reason[:500], vid)
        return RunResult(vid, "parked", reason)
