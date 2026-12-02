import pytest

from vam.budget import BudgetExceeded, KillSwitchOn


def test_settles_actual_cost(guard):
    with guard.charge(stage="s", provider="p", estimate_usd=0.10, video_id="v1") as c:
        c.settle(0.03)
    assert guard.spent_video("v1") == pytest.approx(0.03)
    assert guard.spent_today() == pytest.approx(0.03)


def test_failed_call_keeps_estimate(guard):
    with pytest.raises(RuntimeError):
        with guard.charge(stage="s", provider="p", estimate_usd=0.05, video_id="v1"):
            raise RuntimeError("timeout")
    assert guard.spent_video("v1") == pytest.approx(0.05)


def test_per_video_cap_refuses_before_calling(guard):
    called = False
    with guard.charge(stage="s", provider="p", estimate_usd=0.15, video_id="v1"):
        pass
    with pytest.raises(BudgetExceeded):
        with guard.charge(stage="s", provider="p", estimate_usd=0.10, video_id="v1"):
            called = True
    assert not called


def test_daily_cap_counts_open_reservations(guard):
    with guard.charge(stage="s", provider="p", estimate_usd=0.15, video_id="a"):
        with guard.charge(stage="s", provider="p", estimate_usd=0.15, video_id="b"):
            with guard.charge(stage="s", provider="p", estimate_usd=0.15, video_id="c"):
                with pytest.raises(BudgetExceeded):
                    with guard.charge(stage="s", provider="p", estimate_usd=0.15, video_id="d"):
                        pass


def test_kill_switch_blocks_everything(guard):
    guard.kill("test")
    with pytest.raises(KillSwitchOn):
        with guard.charge(stage="s", provider="p", estimate_usd=0.0):
            pass
    ok, why = guard.can_start_video()
    assert not ok and "kill" in why
    guard.resume()
    with guard.charge(stage="s", provider="p", estimate_usd=0.0):
        pass


def test_monthly_cap_trips_kill_switch(guard):
    guard.cfg.daily_cap = 10
    guard.cfg.per_video_cap = 10
    with guard.charge(stage="s", provider="p", estimate_usd=0.9):
        pass
    with pytest.raises(BudgetExceeded):
        with guard.charge(stage="s", provider="p", estimate_usd=0.2):
            pass
    assert guard.is_killed()


def test_reaching_100_percent_kills(guard):
    guard.cfg.daily_cap = 10
    with guard.charge(stage="s", provider="p", estimate_usd=0.5) as c:
        c.settle(1.0)  # actual cost higher than estimated
    assert guard.is_killed()


def test_daily_video_limit(guard, db):
    for _ in range(3):
        db.create_video()
    ok, why = guard.can_start_video()
    assert not ok and "daily video limit" in why
