"""Visuals stage: one image per scene, cached by scene index."""
from __future__ import annotations

from pathlib import Path


def run(video: dict, *, images, workdir: Path, size: tuple[int, int]) -> dict:
    vid = video["id"]
    img_dir = workdir / "images"
    img_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for i, scene in enumerate(video["data"]["script"]["scenes"]):
        out = img_dir / f"{i:02d}.png"
        if not out.exists():
            tmp = img_dir / f"{i:02d}.part.png"
            images.make(scene["visual"], scene["narration"], tmp, size, stage="visuals", video_id=vid)
            tmp.rename(out)
        paths.append(str(out))
    return {"images": paths, "images_provider": images.name, "publishable": images.publishable}
