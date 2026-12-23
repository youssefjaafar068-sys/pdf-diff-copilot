"""Environment settings and filesystem paths.

All paths and settings are read through this module so tests can monkeypatch
``app.config.DB_PATH``, ``app.config.UPLOAD_DIR``, etc. and re-run ``init_db()``.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

try:  # pragma: no cover - optional convenience loader
    from dotenv import load_dotenv

    load_dotenv()
except Exception:  # pragma: no cover
    pass


BASE_DIR = Path(__file__).resolve().parent.parent
# Serverless hosts (e.g. Vercel) mount the bundle read-only, so DATA_DIR can be
# pointed at a writable path such as /tmp/pdfdiff-data via the environment.
DATA_DIR = Path(os.environ.get("DATA_DIR") or BASE_DIR / "data").expanduser()
UPLOAD_DIR = DATA_DIR / "uploads"
IMAGE_DIR = DATA_DIR / "page_images"
STATIC_DIR = Path(__file__).resolve().parent / "static"
DB_PATH = DATA_DIR / "pdf_diff.db"

ALLOWED_EXTENSIONS = {".pdf"}


def _env_bool(name: str, default: bool = False) -> bool:
    val = os.environ.get(name)
    if val is None:
        return default
    return val.strip().lower() in ("1", "true", "yes", "on")


def _env_int(name: str, default: int) -> int:
    val = os.environ.get(name)
    if val is None or val.strip() == "":
        return default
    try:
        return int(val)
    except ValueError:
        return default


def _env_float(name: str, default: float) -> float:
    val = os.environ.get(name)
    if val is None or val.strip() == "":
        return default
    try:
        return float(val)
    except ValueError:
        return default


PROVIDERS: dict[str, dict[str, str]] = {
    "openai": {
        "label": "OpenAI",
        "base_url": "https://api.openai.com/v1",
        "default_model": "gpt-4o-mini",
        "default_vision_model": "gpt-4o-mini",
    },
    "google": {
        "label": "Google Gemini",
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
        "default_model": "gemini-2.5-flash",
        "default_vision_model": "gemini-2.5-flash",
    },
    "anthropic": {
        "label": "Anthropic Claude",
        "base_url": "https://api.anthropic.com/v1",
        "default_model": "claude-3-5-haiku-latest",
        "default_vision_model": "claude-3-5-haiku-latest",
    },
}


@dataclass
class Settings:
    provider: str = field(default_factory=lambda: os.environ.get("LLM_PROVIDER", "openai").strip().lower())
    openai_api_key: str = field(default_factory=lambda: os.environ.get("OPENAI_API_KEY", "").strip())
    openai_base_url: str = field(
        default_factory=lambda: os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").strip()
    )
    model_name: str = field(default_factory=lambda: os.environ.get("MODEL_NAME", "gpt-4o-mini").strip())
    # Optional separate model/endpoint for vision/OCR calls; falls back to text settings.
    vision_model_name: str = field(default_factory=lambda: os.environ.get("VISION_MODEL_NAME", "").strip())
    vision_base_url: str = field(default_factory=lambda: os.environ.get("VISION_BASE_URL", "").strip())

    max_upload_mb: int = field(default_factory=lambda: _env_int("MAX_UPLOAD_MB", 50))
    max_doc_tokens: int = field(default_factory=lambda: _env_int("MAX_DOC_TOKENS", 60000))
    page_render_dpi: int = field(default_factory=lambda: _env_int("PAGE_RENDER_DPI", 150))
    max_workers: int = field(default_factory=lambda: _env_int("MAX_WORKERS", 2))

    request_timeout: float = field(default_factory=lambda: _env_float("REQUEST_TIMEOUT", 120.0))
    max_retries: int = field(default_factory=lambda: _env_int("MAX_RETRIES", 3))

    # Serverless hosts freeze the process after the response, so a background
    # thread would never finish; when enabled, documents are processed inline.
    sync_processing: bool = field(
        default_factory=lambda: _env_bool("SYNC_PROCESSING", bool(os.environ.get("VERCEL")))
    )

    price_input_per_1m: float = field(default_factory=lambda: _env_float("PRICE_INPUT_PER_1M", 2.50))
    price_cached_input_per_1m: float = field(default_factory=lambda: _env_float("PRICE_CACHED_INPUT_PER_1M", 0.30))
    price_output_per_1m: float = field(default_factory=lambda: _env_float("PRICE_OUTPUT_PER_1M", 10.00))

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


settings = Settings()


def ensure_dirs() -> None:
    for d in (DATA_DIR, UPLOAD_DIR, IMAGE_DIR):
        d.mkdir(parents=True, exist_ok=True)
