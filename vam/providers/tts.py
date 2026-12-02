"""Text to speech. Synthesises one sentence at a time so caption timings are exact."""
from __future__ import annotations

import wave
from pathlib import Path
from typing import Protocol
from xml.sax.saxutils import escape

import requests

from ..budget import BudgetGuard
from ..config import env
from ..errors import PermanentError, TransientError

SAMPLE_RATE = 24000


class TTS(Protocol):
    name: str

    def synth(self, text: str, out_wav: Path, *, stage: str, video_id: str | None) -> float:
        """Write a mono 16-bit WAV and return its duration in seconds."""


def wav_duration(path: Path) -> float:
    with wave.open(str(path), "rb") as w:
        return w.getnframes() / float(w.getframerate())


class AzureTTS:
    def __init__(self, guard: BudgetGuard, voice: str, price_per_m_chars: float, timeout: int = 60):
        self.guard = guard
        self.voice = voice
        self.key = env("AZURE_SPEECH_KEY")
        self.region = env("AZURE_SPEECH_REGION")
        self.price = price_per_m_chars
        self.name = f"azure-tts:{voice}"
        self.timeout = timeout

    def synth(self, text, out_wav, *, stage, video_id) -> float:
        ssml = (
            '<speak version="1.0" xml:lang="en-US">'
            f'<voice name="{self.voice}">{escape(text)}</voice></speak>'
        )
        # Billing counts characters, including SSML markup.
        estimate = len(ssml) / 1e6 * self.price
        with self.guard.charge(stage=stage, provider=self.name, estimate_usd=estimate,
                               video_id=video_id, chars=len(ssml)) as charge:
            try:
                r = requests.post(
                    f"https://{self.region}.tts.speech.microsoft.com/cognitiveservices/v1",
                    headers={
                        "Ocp-Apim-Subscription-Key": self.key,
                        "Content-Type": "application/ssml+xml",
                        "X-Microsoft-OutputFormat": "riff-24khz-16bit-mono-pcm",
                        "User-Agent": "vam",
                    },
                    data=ssml.encode("utf-8"),
                    timeout=self.timeout,
                )
            except requests.RequestException as exc:
                raise TransientError(f"TTS request failed: {exc}") from exc
            if r.status_code == 429 or r.status_code >= 500:
                charge.settle(0.0)
                raise TransientError(f"TTS HTTP {r.status_code}")
            if r.status_code >= 400:
                charge.settle(0.0)
                raise PermanentError(f"TTS HTTP {r.status_code}: {r.text[:200]}")
            out_wav.write_bytes(r.content)
            charge.settle(estimate)
        return wav_duration(out_wav)


class FakeTTS:
    """Silent audio at ~150 words per minute. For tests and `--dry-run`."""

    name = "fake-tts"

    def synth(self, text, out_wav, *, stage, video_id) -> float:
        seconds = max(0.6, len(text.split()) / 2.5)
        frames = int(seconds * SAMPLE_RATE)
        with wave.open(str(out_wav), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(SAMPLE_RATE)
            w.writeframes(b"\x00\x00" * frames)
        return wav_duration(out_wav)


def write_silence(path: Path, seconds: float) -> None:
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SAMPLE_RATE)
        w.writeframes(b"\x00\x00" * int(seconds * SAMPLE_RATE))


KOKORO_FILES = {
    "kokoro-v1.0.onnx": "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx",
    "voices-v1.0.bin": "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin",
}


def download_kokoro(models_dir: Path) -> None:
    models_dir.mkdir(parents=True, exist_ok=True)
    for name, url in KOKORO_FILES.items():
        dest = models_dir / name
        if dest.exists():
            continue
        tmp = dest.with_suffix(".part")
        with requests.get(url, stream=True, timeout=60) as r:
            r.raise_for_status()
            with open(tmp, "wb") as f:
                for chunk in r.iter_content(1 << 20):
                    f.write(chunk)
        tmp.rename(dest)


class KokoroTTS:
    """Kokoro-82M (Apache-2.0) via kokoro-onnx: free, runs locally on CPU, good narration quality."""

    def __init__(self, guard: BudgetGuard, models_dir: Path, voice: str, speed: float):
        try:
            from kokoro_onnx import Kokoro
        except ImportError as exc:
            raise PermanentError("kokoro-onnx not installed: pip install -e '.[kokoro]'") from exc
        model, voices = models_dir / "kokoro-v1.0.onnx", models_dir / "voices-v1.0.bin"
        if not model.exists() or not voices.exists():
            raise PermanentError("Kokoro model files missing: run `vam setup-voice`")
        self.engine = Kokoro(str(model), str(voices))
        self.guard, self.voice, self.speed = guard, voice, speed
        self.name = f"kokoro:{voice}"

    def synth(self, text, out_wav, *, stage, video_id) -> float:
        import numpy as np

        # $0, but still recorded so the ledger shows every generation
        with self.guard.charge(stage=stage, provider=self.name, estimate_usd=0.0, video_id=video_id):
            samples, sr = self.engine.create(text, voice=self.voice, speed=self.speed, lang="en-us")
        pcm = (np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes()
        if sr != SAMPLE_RATE:
            raise PermanentError(f"unexpected Kokoro sample rate {sr}")
        with wave.open(str(out_wav), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(sr)
            w.writeframes(pcm)
        return wav_duration(out_wav)


def build_tts(cfg, guard: BudgetGuard):
    if cfg.voice.provider == "kokoro":
        return KokoroTTS(guard, cfg.models_dir, cfg.voice.kokoro_voice, cfg.voice.kokoro_speed)
    if cfg.voice.provider == "azure":
        return AzureTTS(guard, cfg.voice.name, cfg.pricing.tts["azure_neural_per_m_chars"])
    raise ValueError(f"unknown voice.provider {cfg.voice.provider!r}")
