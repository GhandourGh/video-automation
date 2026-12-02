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
