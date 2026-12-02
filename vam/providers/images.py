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
