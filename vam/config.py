"""Configuration: config.yaml for behaviour, environment variables for secrets."""
from __future__ import annotations

import os
from pathlib import Path

import yaml
from pydantic import BaseModel, Field


class BudgetCfg(BaseModel):
    monthly_cap: float = 15.0
    daily_cap: float = 1.0
    per_video_cap: float = 0.40
    max_videos_per_day: int = 1
    alert_thresholds: list[float] = Field(default_factory=lambda: [0.5, 0.8, 1.0])


class PipelineCfg(BaseModel):
    max_attempts_per_stage: int = 2
    max_script_rewrites: int = 1
    max_stage_runs_per_invocation: int = 20


class StoryCfg(BaseModel):
    genre: str = "drama_karma"
    words_min: int = 520
    words_max: int = 760
    qa_min_score: int = 7
    repetition_max_overlap: float = 0.18


class VoiceCfg(BaseModel):
    provider: str = "kokoro"            # kokoro (free, local) | azure
    name: str = "en-US-AndrewMultilingualNeural"   # Azure voice
    kokoro_voice: str = "am_michael"
    kokoro_speed: float = 0.95
    sentence_pause_s: float = 0.25


class ImagesCfg(BaseModel):
    provider: str = "azure"             # azure | cards (test only)
    size: str = "1536x1024"
    quality: str = "low"
    style: str = ("Warm 2D storybook illustration, soft painterly shading, cinematic lighting, "
                  "expressive faces, no text, no letters, no logos.")


class RenderCfg(BaseModel):
    width: int = 1920
    height: int = 1080
    fps: int = 30
    font: str = "DejaVu Sans"


class LlmPrice(BaseModel):
    input_per_m: float
    output_per_m: float


class PricingCfg(BaseModel):
    llm: dict[str, LlmPrice] = Field(
        default_factory=lambda: {"gpt-5-mini": LlmPrice(input_per_m=0.25, output_per_m=2.0)}
    )
    tts: dict[str, float] = Field(default_factory=lambda: {"azure_neural_per_m_chars": 16.0})
    # Per image, by quality. Placeholders until checked on the official pricing page.
    image: dict[str, float] = Field(default_factory=lambda: {"low": 0.02, "medium": 0.07, "high": 0.25})


class Config(BaseModel):
    budget: BudgetCfg = BudgetCfg()
    pipeline: PipelineCfg = PipelineCfg()
    story: StoryCfg = StoryCfg()
    voice: VoiceCfg = VoiceCfg()
    images: ImagesCfg = ImagesCfg()
    render: RenderCfg = RenderCfg()
    pricing: PricingCfg = PricingCfg()
    data_dir: Path = Path("data")

    @property
    def db_path(self) -> Path:
        return self.data_dir / "vam.db"

    @property
    def models_dir(self) -> Path:
        return self.data_dir / "models"


def load_dotenv(path: Path = Path(".env")) -> None:
    """Minimal .env loader (no extra dependency). Existing env vars win."""
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip())


def load_config(path: Path | str = "config.yaml") -> Config:
    load_dotenv()
    path = Path(path)
    raw = yaml.safe_load(path.read_text()) if path.exists() else {}
    cfg = Config(**(raw or {}))
    data_dir = os.environ.get("VAM_DATA_DIR")
    if data_dir:
        cfg.data_dir = Path(data_dir)
    cfg.data_dir.mkdir(parents=True, exist_ok=True)
    return cfg


def env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"Missing environment variable {name}. See .env.example.")
    return value
