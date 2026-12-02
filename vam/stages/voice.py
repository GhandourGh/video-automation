"""Voice stage: one TTS call per sentence, joined with short pauses.

Sentence-level synthesis gives exact caption timings without a speech aligner,
and lets a single bad sentence be regenerated without paying for the whole track.
Files are named by a hash of their text, so a re-run after a crash reuses them.
"""
from __future__ import annotations

import hashlib
import wave
from pathlib import Path

from ..providers.tts import SAMPLE_RATE, write_silence
from .script import split_sentences


def _concat_wavs(parts: list[Path], out: Path) -> float:
    frames = 0
    with wave.open(str(out), "wb") as dst:
        dst.setnchannels(1)
        dst.setsampwidth(2)
        dst.setframerate(SAMPLE_RATE)
        for p in parts:
            with wave.open(str(p), "rb") as src:
                if src.getframerate() != SAMPLE_RATE or src.getnchannels() != 1:
                    raise ValueError(f"unexpected audio format in {p}")
                data = src.readframes(src.getnframes())
                frames += src.getnframes()
                dst.writeframes(data)
    return frames / SAMPLE_RATE


def run(video: dict, *, tts, workdir: Path, pause_s: float) -> dict:
    vid = video["id"]
    audio_dir = workdir / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    pause = audio_dir / "pause.wav"
    write_silence(pause, pause_s)

    timeline = []
    all_parts: list[Path] = []
    t = 0.0
    for i, scene in enumerate(video["data"]["script"]["scenes"]):
        scene_start = t
        segments = []
        for sentence in split_sentences(scene["narration"]):
            h = hashlib.sha1(f"{tts.name}|{sentence}".encode()).hexdigest()[:12]
            wav = audio_dir / f"{i:02d}_{h}.wav"
            if not wav.exists():
                tmp = wav.with_suffix(".part")
                tts.synth(sentence, tmp, stage="voice", video_id=vid)
                tmp.rename(wav)
            with wave.open(str(wav), "rb") as w:
                dur = w.getnframes() / w.getframerate()
            segments.append({"text": sentence, "start": round(t, 3), "end": round(t + dur, 3)})
            all_parts += [wav, pause]
            t += dur + pause_s
        timeline.append({"scene": i, "start": round(scene_start, 3), "end": round(t, 3), "segments": segments})

    narration = workdir / "narration.wav"
    total = _concat_wavs(all_parts, narration)
    return {"timeline": timeline, "narration_wav": str(narration), "duration_s": round(total, 2)}
