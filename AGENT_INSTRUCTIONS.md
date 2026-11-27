# 🍰 Pixel Bake-Off — Agent Instructions

Build a **cute, pastel web app** where AI models "compete" on image generation and image captioning. The user sends one prompt or image to 2–3 providers, sees the outputs side by side with **latency and estimated cost**, votes blind on the best one, and a leaderboard builds up over time.

Work milestone by milestone. Commit after each one. Do not skip ahead. Ask only if you are truly blocked; otherwise make a sensible choice and note it in the README.

---

## 1. Product

**Name:** Pixel Bake-Off
**Vibe:** cozy bakery meets arcade. Each provider is a little baker mascot, and each result is a "bake" that comes out of the oven.

### Two modes (tabs)
1. **Generate:** the user types a prompt and picks 2–3 providers. Each returns an image.
2. **Caption:** the user uploads an image and picks a style (short, detailed, alt-text, funny). 2–3 providers each return a caption.

### Core flow
1. User submits input and the providers run **in parallel**.
2. Results appear as cards, **anonymized** as "Baker A / B / C" in random order (blind mode, on by default).
3. Each card shows the output plus a skeleton and oven animation while loading.
4. User picks the winner (a 🏆 button) or "tie" or "all bad".
5. Reveal: provider names, latency (ms), and estimated cost are shown, and the vote is saved.
6. Leaderboard page shows win rate and Elo per provider, per mode.

### Extra features
- **Caption → Generate loop:** a "Bake this caption into an image" button on any caption card sends the caption into Generate.
- **History page:** past rounds as a gallery, with filters for mode and provider.
- **Share/Download:** download an image or copy a caption.
- **Blind mode toggle:** when off, names are visible from the start.

---

## 2. Stack

- **Frontend:** React + Vite + TypeScript + Tailwind, Framer Motion for animation
- **Backend:** FastAPI (Python 3.11+), httpx async, Pydantic models
- **DB:** SQLite via SQLAlchemy
- **Config:** `.env` for keys, `providers.yaml` for provider/model metadata and prices
- **Tests:** pytest for the backend, Vitest for key frontend logic (Elo, state)
- **Run:** `docker compose up` or two commands (`make dev`)

API keys never reach the client.

---

## 3. Provider abstraction (most important part)

```python
class CaptionProvider(Protocol):
    id: str
    async def caption(self, image: bytes, mime: str, style: str) -> CaptionResult: ...

class ImageProvider(Protocol):
    id: str
    async def generate(self, prompt: str, size: str, seed: int | None) -> ImageResult: ...
```

`CaptionResult` and `ImageResult` include: `output` (text, or image bytes/URL), `latency_ms`, `model`, `est_cost_usd`, and `error` (nullable).

Rules:
- Each provider lives in its own file under `backend/providers/`. Adding one means adding one file plus a `providers.yaml` entry.
- Implement a **MockProvider** (placeholder images, canned captions, random latency) so the whole app works with **no keys**. Build and test against it first.
- Real providers, implemented in this order and each enabled only if its key is present. **Free-first:** the app must be fully usable on free tiers.
  - **Generation (free, build first):** **Cloudflare Workers AI** is the primary provider (free daily allowance of 10,000 Neurons, resets 00:00 UTC, no credit card). It hosts several text-to-image models (e.g. FLUX.1 schnell, a FLUX.2 variant, SDXL), so register **each model as its own arena contestant** behind one `CloudflareImageProvider` class and one set of credentials (`CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN`). Check Cloudflare's current model catalog and pricing page for exact model IDs and neuron costs, and read the free allowance from config, not hardcoded.
  - **Generation (free, best-effort extra):** Pollinations.ai, which needs no API key. Reliability and limits are unverified, so treat failures as normal, show a friendly error card, and never let it block a round.
  - **Generation (optional, paid or tiny free credits):** Hugging Face Inference Providers (free accounts only get about $0.10/month in credits), OpenAI images, Together AI. Do not assume any of these are free. Gemini image generation models are reported as unavailable on the Gemini API free tier (quota limit 0), so leave them out unless the user enables billing.
  - **Captioning (free, build first):** Google Gemini vision via a free AI Studio key. Verify the current free-tier model and rate limits in the docs before coding.
  - **Captioning (optional):** Hugging Face (a BLIP or VLM model, subject to the tiny credit budget), OpenAI vision (paid).
- Free-tier awareness: each provider config has `free_tier: {limit, unit, resets}` metadata. Track usage locally per day, show a small "free runs left today (est.)" badge in the UI, and disable a contestant with a clear message when its allowance is used up (or when the provider returns 429/quota errors) instead of retrying forever.
- Because several contestants can share one provider account, the leaderboard ranks **models** (`provider_id` + `model`), not accounts. A round may include 2–3 models, including several from the same provider.
- Cost is an **estimate** from a static price table in `providers.yaml` (per image, per 1K tokens, or per Neuron for Cloudflare, at its published paid rate of $0.011 per 1,000 Neurons). Label it "est." in the UI. For free-tier runs, show both "free" and the would-be paid cost, so the cost comparison between models stays meaningful.
- One provider failing must not break a round. Show a friendly error card ("this baker burnt the cake 🔥") and let the vote ignore it.
- Timeouts of 60s, 2 retries with exponential backoff on 429/5xx.

---

## 4. API

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/providers` | enabled providers, capabilities, prices |
| POST | `/api/rounds/generate` | `{prompt, size, providers[]}` → round with results |
| POST | `/api/rounds/caption` | multipart: image, style, providers[] |
| POST | `/api/rounds/{id}/vote` | `{winner: result_id \| "tie" \| "none"}` |
| GET | `/api/rounds` | history (paginated, filters) |
| GET | `/api/leaderboard?mode=` | win rate, Elo, avg latency, avg cost |

Rounds are returned with results anonymized until a vote is cast (or blind mode is off). The server decides the reveal, not the client.

**Elo:** K=32, start at 1000, pairwise updates between the winner and each loser. Ties count as 0.5. Put this in a pure, unit-tested function.

**Data model:** `rounds(id, mode, input_text, input_image_path, created_at, blind)`, `results(id, round_id, provider_id, model, output_text, output_path, latency_ms, est_cost_usd, error)`, `votes(id, round_id, winner_result_id, outcome)`.

---

## 5. Design system (make it cute, and keep it consistent)

- **Palette:** cream `#FFF8F0` background, strawberry `#FF8FA3`, matcha `#B7E4C7`, blueberry `#A5B4FC`, butter `#FFE8A3`, cocoa `#5B4636` for text. Add dark mode with a warm dark cocoa base.
- **Type:** rounded display font (Fredoka or Nunito) for headings, Inter for body. Load via Google Fonts with a system fallback.
- **Shapes:** large radii (`rounded-3xl`), soft shadows, thick friendly borders, sticker-style cards.
- **Mascots:** one simple inline SVG baker per provider (a different color/hat each), with a blinking idle animation. Simple geometric shapes are fine.
- **Motion:** cards pop in with a spring, the oven "ding" shimmer while loading, confetti on a vote reveal (respect `prefers-reduced-motion`).
- **Microcopy:** playful but short ("Preheating the models…", "Fresh out of the oven!").
- **Layout:** mobile-first. Results are a horizontal swipe carousel on mobile and a 2–3 column grid on desktop.
- **Accessibility:** WCAG AA contrast, visible focus rings, alt text on all generated images (use the prompt), keyboard-operable voting.

---

## 6. Milestones

1. **Scaffold:** monorepo (`/frontend`, `/backend`), FastAPI health check, Vite app with the theme, `.env.example`, `Makefile`, CORS.
2. **Mock end to end:** the abstraction, MockProviders, the generate round API, and the UI with cards and loading states.
3. **Blind voting + reveal:** vote endpoint, reveal logic, confetti, SQLite persistence.
4. **Caption mode:** upload with preview and validation (JPEG/PNG/WebP, ≤5 MB), style selector, caption cards.
5. **Real providers (free-first):** Cloudflare Workers AI generation (2–3 models as separate contestants) and Gemini vision captioning first, then Pollinations, then any optional paid providers. Cost table, latency display, and the free-runs-left badge.
6. **Leaderboard + history:** Elo, win-rate charts (Recharts), the gallery.
7. **Caption → Generate loop** and the blind-mode toggle.
8. **Polish and harden:** rate limiting (e.g. slowapi, 20 rounds/hour per IP), error toasts, empty states, 404 page, security headers, prompt length cap (500 chars).
9. **Ship:** README (architecture diagram, screenshots, setup, how to add a provider), a demo GIF, and deploy notes (Vercel + Render/Railway).

---

## 7. Definition of done

- Runs fully with **zero keys** (mock mode) and gets better as keys are added.
- A complete real demo (generate + caption, blind voting, leaderboard) works using **only free tiers** (Cloudflare Workers AI + Gemini free key, optionally Pollinations), with no credit card.
- No API keys or secrets in client code, logs, or git history.
- A failing provider never crashes a round.
- Blind reveal is enforced server-side.
- Elo and cost calculations have unit tests, and the backend test suite passes in CI (GitHub Actions).
- Works well at 375px wide and on desktop, with dark mode.
- README lets a stranger run it in under 5 minutes.

## 8. Out of scope (for now)

User accounts, payments, video generation, fine-tuning, and image editing and inpainting.

---

## 9. Working agreement

- Start by reading this file, then propose the repo structure in a short plan, then begin Milestone 1.
- After each milestone: run tests, summarize what changed in 3–5 lines, and commit.
- Prefer small, boring, well-typed code over clever code.
- Never invent API endpoints or model names. Check each provider's current docs before writing its client and note the doc link in a code comment.
