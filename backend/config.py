import os
from pathlib import Path
from typing import Literal

import yaml
from dotenv import load_dotenv
from pydantic import BaseModel

BACKEND_DIR = Path(__file__).resolve().parent
ROOT_DIR = BACKEND_DIR.parent
load_dotenv(BACKEND_DIR / ".env")

DATA_DIR = ROOT_DIR / os.getenv("IMG_GEN_DATA_DIR", "data/img-gen")
ACCOUNT_ID = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()
API_TOKEN = os.getenv("CLOUDFLARE_API_TOKEN", "").strip()
HF_TOKEN = os.getenv("HF_TOKEN", "").strip()
GEMINI_KEY = os.getenv("GEMINI_API_KEY", "").strip()
DEFAULT_MODEL = os.getenv("IMG_GEN_DEFAULT_MODEL", "").strip()
GENERATIONS_PER_HOUR = max(1, int(os.getenv("IMG_GEN_GENERATIONS_PER_HOUR", "30")))
SERVE_FRONTEND = os.getenv("IMG_GEN_SERVE_FRONTEND", "").lower() == "true"

ASPECTS = {"1:1": (1024, 1024), "3:2": (1024, 688), "2:3": (688, 1024), "16:9": (1024, 576)}
Aspect = Literal["1:1", "3:2", "2:3", "16:9"]
MAX_SEED = 2**32 - 1


class ModelSpec(BaseModel):
    label: str
    model: str
    request_format: Literal["mock", "json", "multipart", "fal"]
    default_steps: int
    min_steps: int
    max_steps: int
    supports_seed: bool = True
    native_size: tuple[int, int] | None = None
    per_tile: float = 0
    per_step: float = 0
    first_megapixel: float = 0
    additional_megapixel: float = 0


class HuggingFaceModelSpec(ModelSpec):
    request_format: Literal["fal"] = "fal"
    fal_route: str
    usd_per_megapixel: float
    round_megapixels_up: bool = False


class CloudflareSpec(BaseModel):
    daily_neurons: float
    usd_per_neuron: float


class GeminiSpec(BaseModel):
    model: str


class Config(BaseModel):
    cloudflare: CloudflareSpec
    models: dict[str, ModelSpec]
    hugging_face: dict[str, HuggingFaceModelSpec]
    gemini: GeminiSpec


CONFIG = Config.model_validate(yaml.safe_load((BACKEND_DIR / "providers.yaml").read_text()))
MOCK = ModelSpec(label="Mock", model="mock", request_format="mock", default_steps=8, min_steps=1, max_steps=8)


def available_models() -> dict[str, ModelSpec]:
    models = dict(CONFIG.models) if ACCOUNT_ID and API_TOKEN else {"mock": MOCK}
    if HF_TOKEN:
        models.update(CONFIG.hugging_face)
    return models
