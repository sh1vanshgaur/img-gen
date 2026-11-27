# Img Gen

A minimal image generator with three Cloudflare tiers, optional Gemini prompt enhancement, and local image history.

## Quick start

Use Python 3.11+ and Node 22.12+ (see `.nvmrc`).

```sh
make setup
make dev
```

Open [Img Gen](http://localhost:5173). Without keys, Mock mode generates labeled geometric placeholders and saves them to history. Enter submits the prompt, Shift+Enter adds a line, and `/` focuses the prompt. If the default ports are busy, use `make dev API_PORT=8025 FRONTEND_PORT=5191` and open the selected frontend port.

![Img Gen prompt bar on desktop in light mode](docs/desktop-light.png)

![Img Gen generated result on a 375px screen in dark mode](docs/mobile-dark.png)

## Free-tier generation

Copy `backend/.env.example` to `backend/.env`, set `CLOUDFLARE_ACCOUNT_ID` and a `CLOUDFLARE_API_TOKEN` from the Workers AI template (Workers AI Read and Edit), and restart the backend. A Workers Free account enforces Cloudflare's upstream daily allowance. To enable prompt enhancement, add `GEMINI_API_KEY` from a free Google AI Studio project. Gemini receives the prompt only when enhancement is enabled for a real generation. [Cloudflare REST setup](https://developers.cloudflare.com/workers-ai/get-started/rest-api/) · [Gemini API keys](https://aistudio.google.com/docs/api-key)

| Tier | Cloudflare model | Steps | Estimated runs on a fresh daily allowance |
| --- | --- | ---: | ---: |
| Fast | FLUX.1 schnell | 8 default, 1–8 allowed | 104 at 8 steps |
| Balanced | FLUX.2 klein 4B | 4 fixed | 95 |
| Best | FLUX.2 klein 9B | 4 fixed | 7 |

The estimate uses up to 1024 pixels on the long side, conservatively counts 512px tiles, and treats the first megapixel of Best as a fixed charge. Cloudflare's free cap is 10,000 Neurons per account at 00:00 UTC. Local tracking includes requests through this instance. Other account traffic and upstream billing rounding may change the actual balance. Fast uses a center crop for non-square output because its documented request has no dimensions. The app does not upscale it. Fast leaves seed selection to Cloudflare. [Cloudflare pricing](https://developers.cloudflare.com/workers-ai/platform/pricing/) · [Fast model schema](https://developers.cloudflare.com/workers-ai/models/flux-1-schnell/)

Other backend settings are in [backend/.env.example](backend/.env.example).

## Compare the tiers

Start the service with Cloudflare credentials and enough free allowance for 18 images. Then run the benchmark from the project root.

```sh
.venv/bin/python scripts/model_bench.py
```

Open `bench/index.html` to compare six prompts across the enabled tiers with the same seed where supported. The run draws from the server's shared allowance and saves the images to regular history. Run with `--mock` against a key-free server to check the workflow at `bench/mock/index.html`. After choosing a winner, set `IMG_GEN_DEFAULT_MODEL` to `fast`, `balanced`, or `best` and restart the backend.

## Model configuration

Add an entry under `models` in [backend/providers.yaml](backend/providers.yaml). Include the verified Cloudflare model ID, request format, step limits, and price units. The adapter handles FLUX JSON (square source with optional cropping) and FLUX.2 multipart (native dimensions, fixed steps). Add an adapter test if a new model requires a different request or response shape.

## Tests

`make test` runs pytest and builds the TypeScript frontend. For the browser test, start Img Gen in mock mode with a clean data directory, launch Firefox with a dedicated profile and `--remote-debugging-port 9222`, then run `node frontend/tests/browser.mjs`. Set `IMG_GEN_SCREENSHOTS=docs` to refresh the screenshots. The browser check generates mock images and tests deletion in that local database.

## Deployment

For a single-origin deployment, run `make setup` and `npm --prefix frontend run build` in the build step. Set `IMG_GEN_SERVE_FRONTEND=true` and point `IMG_GEN_DATA_DIR` at a persistent volume, then start the service.

```sh
.venv/bin/python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

Use a single app instance with a persistent SQLite volume. Put it behind HTTPS and restrict access to the intended users because the app has a shared history. If the reverse proxy passes client IPs, configure Uvicorn to trust forwarded headers only from that proxy. Health checks can use `/api/health`. Store credentials in the host's backend environment.

Pixel asset attribution is in [CREDITS.md](CREDITS.md).

## Hugging Face models

Add `HF_TOKEN` to `backend/.env` and restart FastAPI. Use a token with permission to make Inference Providers calls and an account with inference credits. Z-Image Turbo and Qwen-Image appear as paid choices in the model menu with an estimated price for the selected aspect ratio. They also work on a setup without Cloudflare credentials. [Hugging Face text-to-image API](https://huggingface.co/docs/inference-providers/tasks/text-to-image) · [Billing](https://huggingface.co/docs/inference-providers/main/pricing)

Z-Image Turbo uses 8 steps by default, with 1–8 available. Qwen-Image uses the provider's 30-step default. At 1024×1024, the listed rates estimate about $0.0052 and $0.04 respectively. Qwen-Image rounds up to whole megapixels. [Z-Image Turbo pricing](https://fal.ai/models/fal-ai/z-image/turbo) · [Qwen-Image pricing](https://fal.ai/models/fal-ai/qwen-image)

Use `.venv/bin/python scripts/model_bench.py --include-paid` to include both models in the six-prompt benchmark. This submits paid requests.
