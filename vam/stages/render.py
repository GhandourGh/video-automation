"""Render stage: slow push-in per scene image, narration, burned captions, loudness at -14 LUFS."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from ..config import RenderCfg
from ..errors import PermanentError

MAX_CAPTION_WORDS = 7


def _run(cmd: list[str]) -> None:
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise PermanentError(f"ffmpeg failed: {' '.join(cmd[:6])}...\n{proc.stderr[-1500:]}")


def _ass_time(t: float) -> str:
    cs = int(round(t * 100))
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def caption_chunks(segment: dict) -> list[tuple[float, float, str]]:
    """Split a sentence into short caption lines, timed by word share within the sentence."""
    words = segment["text"].split()
    if not words:
        return []
    n = max(1, -(-len(words) // MAX_CAPTION_WORDS))
    size = -(-len(words) // n)
    chunks = [words[i:i + size] for i in range(0, len(words), size)]
    start, end = segment["start"], segment["end"]
    total_chars = sum(len(" ".join(c)) for c in chunks)
    out, t = [], start
    for c in chunks:
        text = " ".join(c)
        d = (end - start) * len(text) / total_chars
        out.append((t, t + d, text))
        t += d
    return out


def write_ass(timeline: list[dict], path: Path, cfg: RenderCfg) -> None:
    size = int(cfg.height * 0.05)
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {cfg.width}
PlayResY: {cfg.height}
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{cfg.font},{size},&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,1,0,0,0,100,100,0,0,1,4,1,2,80,80,{int(cfg.height * 0.08)},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = []
    for scene in timeline:
        for seg in scene["segments"]:
            for a, b, text in caption_chunks(seg):
                safe = re.sub(r"[{}\\]", "", text)
                lines.append(f"Dialogue: 0,{_ass_time(a)},{_ass_time(b)},Default,,0,0,0,,{safe}")
    path.write_text(header + "\n".join(lines) + "\n", encoding="utf-8")


def run(video: dict, *, workdir: Path, cfg: RenderCfg) -> dict:
    data = video["data"]
    timeline, images = data["timeline"], data["images"]
    if len(timeline) != len(images):
        raise PermanentError("timeline and images are out of sync")
    clips_dir = workdir / "clips"
    clips_dir.mkdir(exist_ok=True)
    w, h, fps = cfg.width, cfg.height, cfg.fps

    clip_paths = []
    for scene, img in zip(timeline, images):
        dur = max(0.5, scene["end"] - scene["start"])
        frames = int(round(dur * fps))
        out = clips_dir / f"{scene['scene']:02d}.mp4"
        zoom = f"zoompan=z='min(1+0.10*on/{frames},1.10)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={w}x{h}:fps={fps}"
        _run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-i", img,
              "-vf", f"scale={w * 2}:{h * 2}:force_original_aspect_ratio=increase,crop={w * 2}:{h * 2},{zoom}",
              "-frames:v", str(frames), "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
              "-pix_fmt", "yuv420p", str(out)])
        clip_paths.append(out)

    concat = workdir / "clips.txt"
    concat.write_text("".join(f"file '{p.resolve()}'\n" for p in clip_paths))
    ass = workdir / "captions.ass"
    write_ass(timeline, ass, cfg)
    final = workdir / "final.mp4"
    _run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(concat),
          "-i", data["narration_wav"],
          "-vf", f"ass={ass.as_posix()}",
          "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
          "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
          "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-shortest", "-movflags", "+faststart",
          str(final)])
    return {"video_path": str(final), "render_check": check(final, data["duration_s"])}


def check(path: Path, expected_s: float) -> dict:
    """Post-render sanity: streams present, duration close to the narration."""
    proc = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type",
                           "-of", "json", str(path)], capture_output=True, text=True)
    info = json.loads(proc.stdout or "{}")
    kinds = {s.get("codec_type") for s in info.get("streams", [])}
    duration = float(info.get("format", {}).get("duration", 0))
    ok = {"video", "audio"} <= kinds and abs(duration - expected_s) < 1.5
    if not ok:
        raise PermanentError(f"render check failed: streams={kinds} duration={duration} expected={expected_s}")
    return {"duration_s": round(duration, 2), "streams": sorted(kinds)}
