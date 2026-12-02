"""Command line: `vam <command>`. Run `vam -h` for the list."""
from __future__ import annotations

import argparse
import json
import logging
import shutil
import sys
from pathlib import Path

from .budget import BudgetExceeded, BudgetGuard
from .config import load_config
from .db import DB
from .pipeline import Pipeline, Providers
from .providers.images import CardImages


def build(args) -> tuple[DB, BudgetGuard, Pipeline]:
    cfg = load_config(args.config)
    if getattr(args, "dry_run", False):
        cfg.data_dir = cfg.data_dir / "dry-run"
        cfg.data_dir.mkdir(parents=True, exist_ok=True)
        cfg.budget.max_videos_per_day = 1000
    db = DB(cfg.db_path)
    guard = BudgetGuard(db, cfg.budget)
    if getattr(args, "dry_run", False):
        from .dryrun import fake_handler
        from .providers.llm import FakeLLM
        from .providers.tts import FakeTTS
        providers = Providers(FakeLLM(fake_handler()), FakeTTS(), CardImages())
    else:
        providers = _real_providers(cfg, guard, getattr(args, "needs_providers", True))
    return db, guard, Pipeline(db, cfg, guard, providers)


def _real_providers(cfg, guard, needed: bool) -> Providers:
    if not needed:
        return Providers(None, None, CardImages())
    from .providers.images import build_images
    from .providers.llm import AzureOpenAI
    from .providers.tts import build_tts
    return Providers(AzureOpenAI(guard, cfg.pricing.llm), build_tts(cfg, guard), build_images(cfg, guard))


def cmd_make(args):
    db, guard, pipe = build(args)
    try:
        vid = pipe.start_new()
    except BudgetExceeded as exc:
        print(f"Not starting: {exc}")
        return 1
    res = pipe.advance(vid)
    print(json.dumps(res.__dict__, indent=2))
    v = db.get_video(vid)
    if v["data"].get("video_path"):
        print(f"Video: {v['data']['video_path']}")
    print(f"Spent on this video: ${guard.spent_video(vid):.4f}")
    return 0 if res.state != "parked" else 2


def cmd_resume_video(args):
    db, guard, pipe = build(args)
    v = db.get_video(args.video_id)
    if v["state"] == "parked" and args.force:
        db.update_video(args.video_id, state=args.state or "new", error=None)
    res = pipe.advance(args.video_id)
    print(json.dumps(res.__dict__, indent=2))


def cmd_status(args):
    args.needs_providers = False
    db, guard, _ = build(args)
    print(json.dumps(guard.summary(), indent=2))
    for v in db.list_videos(args.limit):
        err = f"  ! {v['error'][:120]}" if v["error"] else ""
        print(f"{v['id']}  {v['state']:<18} {(v['title'] or '')[:60]}{err}")


def cmd_kill(args):
    args.needs_providers = False
    _, guard, _ = build(args)
    guard.kill(args.reason or "manual stop")
    print("Machine stopped. No paid call will run until `vam resume`.")


def cmd_resume(args):
    args.needs_providers = False
    _, guard, _ = build(args)
    guard.resume()
    print("Machine resumed.")


def cmd_approve(args):
    args.needs_providers = False
    db, _, _ = build(args)
    v = db.get_video(args.video_id)
    if v["state"] != "awaiting_approval":
        print(f"Video is {v['state']}, not awaiting approval.")
        return 1
    if not v["data"].get("publishable", False) and not args.allow_test_visuals:
        print("This video uses test card visuals and must not be published.")
        return 1
    db.update_video(args.video_id, state="approved" if args.yes else "rejected")
    db.log_event("review", "approved" if args.yes else "rejected", args.video_id, note=args.note or "")
    print("Recorded.")


def cmd_setup_voice(args):
    from .providers.tts import download_kokoro
    cfg = load_config(args.config)
    download_kokoro(cfg.models_dir)
    print(f"Kokoro voice model ready in {cfg.models_dir}")


def cmd_doctor(args):
    ok = True
    for tool in ("ffmpeg", "ffprobe"):
        found = shutil.which(tool)
        print(f"{'OK ' if found else 'MISSING'} {tool}")
        ok &= bool(found)
    cfg = load_config(args.config)
    import os
    needed = ["AZURE_OPENAI_ENDPOINT", "AZURE_OPENAI_API_KEY", "AZURE_OPENAI_DEPLOYMENT"]
    if cfg.images.provider == "azure":
        needed.append("AZURE_OPENAI_IMAGE_DEPLOYMENT")
    if cfg.images.provider == "openai":
        needed += ["OPENAI_API_KEY", "OPENAI_IMAGE_MODEL"]
    if cfg.voice.provider == "azure":
        needed += ["AZURE_SPEECH_KEY", "AZURE_SPEECH_REGION"]
    if cfg.voice.provider == "kokoro":
        present = (cfg.models_dir / "kokoro-v1.0.onnx").exists()
        print(f"{'OK ' if present else 'MISSING'} Kokoro model (run `vam setup-voice`)")
        ok &= present
    for var in needed:
        present = bool(os.environ.get(var))
        print(f"{'OK ' if present else 'MISSING'} {var}")
        ok &= present
    print(f"Data dir: {cfg.data_dir.resolve()}")
    print(f"Caps: ${cfg.budget.monthly_cap}/month, ${cfg.budget.daily_cap}/day, "
          f"${cfg.budget.per_video_cap}/video, {cfg.budget.max_videos_per_day} video(s)/day")
    print("Note: presence of keys is not proof they work; `vam make` makes the first real call.")
    return 0 if ok else 1


def main(argv=None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    ap = argparse.ArgumentParser(prog="vam", description="Video Automation Machine")
    ap.add_argument("--config", default="config.yaml")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("make", help="create one video and run it to awaiting_approval")
    p.add_argument("--dry-run", action="store_true", help="fake LLM/TTS, $0, separate database")
    p.set_defaults(fn=cmd_make)

    p = sub.add_parser("continue", help="continue a video from its current state")
    p.add_argument("video_id")
    p.add_argument("--force", action="store_true", help="un-park a parked video")
    p.add_argument("--state", help="state to restart from when un-parking (default: new)")
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(fn=cmd_resume_video)

    p = sub.add_parser("status", help="budget and recent videos")
    p.add_argument("--limit", type=int, default=20)
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(fn=cmd_status)

    p = sub.add_parser("kill", help="emergency stop: refuse every paid call")
    p.add_argument("reason", nargs="?")
    p.set_defaults(fn=cmd_kill)

    p = sub.add_parser("resume", help="lift the emergency stop")
    p.set_defaults(fn=cmd_resume)

    p = sub.add_parser("review", help="approve or reject a rendered video")
    p.add_argument("video_id")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--yes", action="store_true")
    g.add_argument("--no", dest="yes", action="store_false")
    p.add_argument("--note")
    p.add_argument("--allow-test-visuals", action="store_true")
    p.set_defaults(fn=cmd_approve)

    p = sub.add_parser("setup-voice", help="download the free Kokoro voice model (~350 MB)")
    p.set_defaults(fn=cmd_setup_voice)

    p = sub.add_parser("doctor", help="check tools and configuration")
    p.set_defaults(fn=cmd_doctor)

    args = ap.parse_args(argv)
    return args.fn(args) or 0


if __name__ == "__main__":
    sys.exit(main())
