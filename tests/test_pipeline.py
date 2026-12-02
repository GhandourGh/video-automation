import subprocess
from pathlib import Path

from vam.budget import BudgetGuard
from vam.dryrun import fake_handler
from vam.errors import TransientError
from vam.pipeline import Pipeline, Providers
from vam.providers.images import CardImages
from vam.providers.llm import FakeLLM
from vam.providers.tts import FakeTTS


def make_pipe(db, cfg, llm=None, guard=None):
    guard = guard or BudgetGuard(db, cfg.budget)
    return Pipeline(db, cfg, guard, Providers(llm or FakeLLM(fake_handler()), FakeTTS(), CardImages()),
                    retry_delay_s=0)


def test_dry_run_end_to_end(db, cfg):
    pipe = make_pipe(db, cfg)
    vid = pipe.start_new()
    res = pipe.advance(vid)
    assert res.state == "awaiting_approval", res.message
    v = db.get_video(vid)
    path = Path(v["data"]["video_path"])
    assert path.exists() and path.stat().st_size > 0
    assert abs(v["data"]["render_check"]["duration_s"] - v["data"]["duration_s"]) < 1.5
    assert v["data"]["publishable"] is False  # card visuals are never publishable


def test_transient_error_retries_once_then_parks(db, cfg):
    calls = []

    def flaky(stage, system, user):
        calls.append(stage)
        raise TransientError("503")

    pipe = make_pipe(db, cfg, llm=FakeLLM(flaky))
    vid = pipe.start_new()
    res = pipe.advance(vid)
    assert res.state == "parked"
    assert len(calls) == cfg.pipeline.max_attempts_per_stage


def test_quality_failure_parks_after_one_rewrite(db, cfg):
    base = fake_handler()

    def harsh(stage, system, user):
        if stage == "qa":
            return {"scores": {"hook": 3}, "problems": ["weak hook"], "fix_instructions": "stronger hook"}
        return base(stage, system, user)

    llm = FakeLLM(harsh)
    pipe = make_pipe(db, cfg, llm=llm)
    vid = pipe.start_new()
    res = pipe.advance(vid)
    assert res.state == "parked" and "QA" in res.message
    assert llm.calls.count("write") == cfg.pipeline.max_script_rewrites + 1


def test_kill_switch_pauses_guarded_stage(db, cfg):
    guard = BudgetGuard(db, cfg.budget)

    class GuardedLLM(FakeLLM):
        def complete_json(self, **kw):
            with guard.charge(stage=kw["stage"], provider="x", estimate_usd=0.01, video_id=kw["video_id"]):
                return super().complete_json(**kw)

    pipe = make_pipe(db, cfg, llm=GuardedLLM(fake_handler()), guard=guard)
    vid = pipe.start_new()
    guard.kill("test")
    res = pipe.advance(vid)
    assert res.state == "new" and res.message.startswith("paused")
    guard.resume()
    assert pipe.advance(vid).state == "awaiting_approval"


def test_cli_dry_run(tmp_path):
    conf = tmp_path / "config.yaml"
    conf.write_text("render: {width: 320, height: 180, fps: 10}\n")
    out = subprocess.run(["python", "-m", "vam.cli", "--config", str(conf), "make", "--dry-run"], capture_output=True, text=True,
                         cwd=Path(__file__).parents[1], env={"VAM_DATA_DIR": str(tmp_path), "PATH": "/usr/bin:/bin"})
    assert out.returncode == 0, out.stderr[-2000:]
    assert "awaiting_approval" in out.stdout
