"""Scene images.

The real image style (stickman renderer vs illustrated stills) is still an open
experiment (ADR 0007). Until one is wired in, `CardImages` draws a simple
title card per scene so the whole pipeline runs end to end for $0.
Card videos are for testing only and must not be published.
"""
from __future__ import annotations

import textwrap
from pathlib import Path
from typing import Protocol

from PIL import Image, ImageDraw, ImageFont


class Images(Protocol):
    name: str
    publishable: bool

    def make(self, prompt: str, caption: str, out_png: Path, size: tuple[int, int], *,
             stage: str, video_id: str | None) -> None: ...


def _font(size: int) -> ImageFont.ImageFont:
    for path in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/Library/Fonts/Arial Bold.ttf",
    ):
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


class CardImages:
    name = "cards"
    publishable = False

    def make(self, prompt, caption, out_png, size, *, stage, video_id) -> None:
        w, h = size
        img = Image.new("RGB", size, (18, 20, 28))
        draw = ImageDraw.Draw(img)
        for y in range(h):  # soft vertical gradient
            shade = int(18 + 30 * y / h)
            draw.line([(0, y), (w, y)], fill=(shade, shade - 4, shade + 10))
        font = _font(int(h * 0.04))
        text = "\n".join(textwrap.wrap(prompt, width=48)[:6])
        draw.multiline_text((w * 0.08, h * 0.12), text, font=font, fill=(225, 225, 235), spacing=12)
        img.save(out_png)


class AzureImages:
    """GPT Image family over the OpenAI-compatible v1 API, priced per image.

    Default: an Azure OpenAI deployment. `OpenAIImages` reuses it against api.openai.com.
    """

    publishable = True
    label = "azure-image"

    def __init__(self, guard, *, size: str, quality: str, price_per_image: float, style: str,
                 deployment: str | None = None, timeout: int = 240):
        import requests  # local import keeps tests light

        self._requests = requests
        self.guard = guard
        self.url, self.headers, self.deployment = self._target(deployment)
        self.size, self.quality, self.price, self.style = size, quality, price_per_image, style
        self.name = f"{self.label}:{self.deployment}:{quality}"
        self.timeout = timeout

    def _target(self, deployment):
        from ..config import env
        endpoint = env("AZURE_OPENAI_ENDPOINT").rstrip("/")
        return (f"{endpoint}/openai/v1/images/generations", {"api-key": env("AZURE_OPENAI_API_KEY")},
                deployment or env("AZURE_OPENAI_IMAGE_DEPLOYMENT"))

    def make(self, prompt, caption, out_png, size, *, stage, video_id) -> None:
        import base64

        from ..errors import PermanentError, TransientError

        full_prompt = f"{self.style}\n\n{prompt}"
        with self.guard.charge(stage=stage, provider=self.name, estimate_usd=self.price,
                               video_id=video_id) as charge:
            try:
                r = self._requests.post(
                    self.url,
                    headers=self.headers,
                    json={"model": self.deployment, "prompt": full_prompt, "size": self.size,
                          "quality": self.quality, "n": 1, "output_format": "png"},
                    timeout=self.timeout,
                )
            except self._requests.RequestException as exc:
                raise TransientError(f"image request failed: {exc}") from exc
            if r.status_code == 429 or r.status_code >= 500:
                charge.settle(0.0)
                raise TransientError(f"image HTTP {r.status_code}: {r.text[:200]}")
            if r.status_code >= 400:
                charge.settle(0.0)
                # content-filter refusals land here; the stage parks instead of looping
                raise PermanentError(f"image HTTP {r.status_code}: {r.text[:300]}")
            item = r.json()["data"][0]
            out_png.write_bytes(base64.b64decode(item["b64_json"]))
            charge.settle(self.price)


class OpenAIImages(AzureImages):
    """OpenAI API (prepaid credit = hard cap). Model name from OPENAI_IMAGE_MODEL."""

    label = "openai-image"

    def _target(self, deployment):
        from ..config import env
        return ("https://api.openai.com/v1/images/generations",
                {"Authorization": f"Bearer {env('OPENAI_API_KEY')}"},
                deployment or env("OPENAI_IMAGE_MODEL"))


def build_images(cfg, guard):
    if cfg.images.provider == "cards":
        return CardImages()
    if cfg.images.provider == "azure":
        return AzureImages(guard, size=cfg.images.size, quality=cfg.images.quality,
                           price_per_image=cfg.pricing.image[cfg.images.quality], style=cfg.images.style)
    if cfg.images.provider == "openai":
        return OpenAIImages(guard, size=cfg.images.size, quality=cfg.images.quality,
                            price_per_image=cfg.pricing.image[cfg.images.quality], style=cfg.images.style)
    raise ValueError(f"unknown images.provider {cfg.images.provider!r}")
