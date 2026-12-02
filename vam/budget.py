"""Hard spending limits enforced by the app itself.

Every paid call goes through `BudgetGuard.charge(...)`:
  1. refuse if the kill switch is on;
  2. reserve the estimated cost and refuse if any cap would be crossed
     (open reservations count as spent, so parallel calls cannot overshoot);
  3. run the call;
  4. settle with the actual cost. If the call raised, the estimate is kept as
     the cost, because a provider may bill a request that timed out.

Cloud billing alerts are not relied on: they notify, they do not stop spend.
"""
from __future__ import annotations

import json
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone

from .config import BudgetCfg
from .db import DB, now_iso
from .notify import notify

KILL_KEY = "kill_switch"


class BudgetExceeded(Exception):
    """A cap would be crossed. The pipeline parks work instead of retrying."""


class KillSwitchOn(Exception):
    """The machine is stopped. Nothing paid may run until `vam resume`."""


@dataclass
class Charge:
    ledger_id: int
    estimate_usd: float
    actual_usd: float | None = None

    def settle(self, actual_usd: float) -> None:
        self.actual_usd = max(0.0, float(actual_usd))


def _month_start(now: datetime) -> str:
    return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0).isoformat(timespec="seconds")


def _day_start(now: datetime) -> str:
    return now.replace(hour=0, minute=0, second=0, microsecond=0).isoformat(timespec="seconds")


class BudgetGuard:
    def __init__(self, db: DB, cfg: BudgetCfg):
        self.db = db
        self.cfg = cfg

    # --- kill switch ----------------------------------------------------
    def kill(self, reason: str) -> None:
        if self.is_killed():
            return
        self.db.set_setting(KILL_KEY, json.dumps({"reason": reason, "at": now_iso()}))
        self.db.log_event("kill_switch", f"Machine stopped: {reason}")
        notify(f"Video machine STOPPED: {reason}. Run `vam resume` after checking.")

    def resume(self) -> None:
        self.db.delete_setting(KILL_KEY)
        self.db.log_event("kill_switch", "Machine resumed")

    def is_killed(self) -> bool:
        return self.db.get_setting(KILL_KEY) is not None

    def kill_reason(self) -> str | None:
        raw = self.db.get_setting(KILL_KEY)
        return json.loads(raw)["reason"] if raw else None

    # --- totals ---------------------------------------------------------
    def _spent(self, where: str, args: tuple) -> float:
        row = self.db.conn.execute(
            f"SELECT COALESCE(SUM(COALESCE(actual_usd, estimate_usd)), 0) FROM ledger WHERE {where}",
            args,
        ).fetchone()
        return float(row[0])

    def spent_today(self, now: datetime | None = None) -> float:
        now = now or datetime.now(timezone.utc)
        return self._spent("ts >= ?", (_day_start(now),))

    def spent_month(self, now: datetime | None = None) -> float:
        now = now or datetime.now(timezone.utc)
        return self._spent("ts >= ?", (_month_start(now),))

    def spent_video(self, video_id: str) -> float:
        return self._spent("video_id = ?", (video_id,))

    def videos_today(self, now: datetime | None = None) -> int:
        now = now or datetime.now(timezone.utc)
        return self.db.videos_created_since(_day_start(now))

    def can_start_video(self) -> tuple[bool, str]:
        if self.is_killed():
            return False, f"kill switch on: {self.kill_reason()}"
        if self.videos_today() >= self.cfg.max_videos_per_day:
            return False, f"daily video limit reached ({self.cfg.max_videos_per_day})"
        if self.spent_month() >= self.cfg.monthly_cap:
            return False, "monthly cap reached"
        if self.spent_today() >= self.cfg.daily_cap:
            return False, "daily cap reached"
        return True, "ok"

    # --- the guard ------------------------------------------------------
    @contextmanager
    def charge(self, *, stage: str, provider: str, estimate_usd: float,
               video_id: str | None = None, **meta):
        if self.is_killed():
            raise KillSwitchOn(self.kill_reason() or "stopped")
        estimate_usd = max(0.0, float(estimate_usd))

        checks = [
            ("monthly", self.spent_month(), self.cfg.monthly_cap),
            ("daily", self.spent_today(), self.cfg.daily_cap),
        ]
        if video_id:
            checks.append(("per-video", self.spent_video(video_id), self.cfg.per_video_cap))
        for name, spent, cap in checks:
            if spent + estimate_usd > cap + 1e-9:
                msg = (f"{name} cap ${cap:.2f} would be crossed: spent ${spent:.4f} "
                       f"+ estimate ${estimate_usd:.4f} ({stage}/{provider})")
                self.db.log_event("budget_refused", msg, video_id)
                if name == "monthly":
                    self.kill("monthly budget cap reached")
                raise BudgetExceeded(msg)

        month_before = self.spent_month()
        cur = self.db.conn.execute(
            "INSERT INTO ledger(ts, video_id, stage, provider, estimate_usd, status, meta) "
            "VALUES(?,?,?,?,?,'reserved',?)",
            (now_iso(), video_id, stage, provider, estimate_usd, json.dumps(meta)),
        )
        charge = Charge(ledger_id=cur.lastrowid, estimate_usd=estimate_usd)
        try:
            yield charge
        finally:
            actual = charge.actual_usd if charge.actual_usd is not None else estimate_usd
            self.db.conn.execute(
                "UPDATE ledger SET actual_usd=?, status='settled' WHERE id=?",
                (actual, charge.ledger_id),
            )
            self._threshold_alerts(month_before, self.spent_month())

    def _threshold_alerts(self, before: float, after: float) -> None:
        cap = self.cfg.monthly_cap
        for t in sorted(self.cfg.alert_thresholds):
            if before < cap * t <= after:
                pct = int(t * 100)
                self.db.log_event("budget_alert", f"{pct}% of monthly budget used (${after:.2f}/${cap:.2f})")
                notify(f"Video machine: {pct}% of the monthly budget used (${after:.2f} of ${cap:.2f}).")
                if t >= 1.0:
                    self.kill("monthly budget cap reached")

    def summary(self) -> dict:
        return {
            "killed": self.is_killed(),
            "kill_reason": self.kill_reason(),
            "spent_today": round(self.spent_today(), 4),
            "daily_cap": self.cfg.daily_cap,
            "spent_month": round(self.spent_month(), 4),
            "monthly_cap": self.cfg.monthly_cap,
            "videos_today": self.videos_today(),
            "max_videos_per_day": self.cfg.max_videos_per_day,
        }
