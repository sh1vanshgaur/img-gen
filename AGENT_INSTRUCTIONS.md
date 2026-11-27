# Img Gen — Agent Instructions (v2: clean & minimal)

This **replaces the previous version of this file**. Build a **clean, minimal AI image generation website**. One prompt bar, great-looking results, nothing else competing for attention. The only decoration is a small **pixelated cat** that sits on the prompt bar.

A Milestone 1 scaffold already exists (React/Vite in `frontend/`, FastAPI in `backend/`, a `Makefile`). **Keep the scaffold and stack. Remove the old bakery/pastel theme, the oven image and any bakery art or microcopy, and rework the UI as described below.** Work milestone by milestone and commit after each one.

---

## 1. Product

A single-page generator:
1. The user types a prompt in a large prompt bar and presses Enter or clicks Generate.
2. The image appears large and centered, with a skeleton while loading.
3. Actions on a result: **Download**, **Copy prompt**, **Regenerate** (new seed), **Use as starting prompt** (puts the prompt back in the bar).
4. A quiet **history** grid (collapsible, below or in a side drawer) shows previous images, stored in SQLite and served from disk.

### Prompt bar controls (keep it tidy)
- Text area (auto-grows, max 500 chars), Enter to submit, Shift+Enter for a newline.
- **Model** dropdown with human names: Fast / Balanced / Best (see §3).
- **Aspect ratio** chips: 1:1, 3:2, 2:3, 16:9.
- An **Advanced** disclosure containing seed, steps, and an "Enhance prompt" toggle.
- A small, muted line: "~N free generations left today (est.)".

### Explicitly out of scope now
The previous arena features (multi-provider compare, blind voting, Elo leaderboard) and the captioning mode are **removed from the UI**. Delete the dead code if it exists, or move it to a `legacy/` folder. Do not build them. No accounts, payments, video, or editing.

---

## 2. Design: clean and minimal

- **Palette:** near-white `#FAFAF9` background with `#111` text in light mode, and `#0E0E10` with `#EDEDED` in dark mode. One restrained accent colour for the primary button and focus rings (e.g. a single calm indigo). Everything else is neutral greys. Respect `prefers-color-scheme` and add a small theme toggle.
- **Type:** Inter (Google Fonts, with a system-ui fallback). Two weights. Generous size and line height.
- **Layout:** centred column, max width about 720px for the prompt bar and about 1100px for results, with lots of whitespace. The prompt bar is the hero, either vertically centred on first load or docked at the bottom once an image exists. Mobile-first and fully usable at 375px.
- **Components:** thin 1px borders, 12–16px radii, very subtle shadows, no gradients. No emojis, confetti, mascots or playful microcopy. Labels are plain and short ("Generate", "Download", "Aspect ratio").
- **Motion:** only subtle fades and a skeleton shimmer. Nothing bouncy. Disable everything under `prefers-reduced-motion`.
- **Accessibility:** WCAG AA contrast, visible focus rings, keyboard operable, descriptive alt text (use the prompt), `aria-live` for status and errors.
- The app name is a working title ("Img Gen"). Keep it in one config constant so it's easy to rename.

### The pixel cat (personal touch)
- A small **pixel-art cat** sits on the **top edge of the prompt bar**, near the left or right corner, as if perched on it. Roughly 48–64px tall, never covering the text area or controls, and it must not shift the layout.
- **Do NOT generate it, draw it yourself, or use the imagegen skill. Do not use any AI-generated image.** Source an existing **SVG or vector** from the internet:
  1. Search for a pixel-art cat SVG on sources with clear licences (e.g. SVG Repo, OpenGameArt, Iconify icon sets, itch.io free assets).
  2. Accept only **CC0 / public domain / MIT or equivalent** licences. Check the licence on the source page itself. If the licence is unclear or "non-commercial only", skip it.
  3. Save it as `frontend/src/assets/pixel-cat.svg`, and record the author, source URL and licence in a new `CREDITS.md`.
  4. If the best match is a PNG sprite, only convert it to SVG if its licence allows derivatives (trace the pixel grid exactly into `<rect>` elements, not an auto-smoothing tracer). Otherwise pick a different asset.
  5. Render it crisp: `shape-rendering: crispEdges` and `image-rendering: pixelated`. Use `currentColor` or CSS variables where the SVG allows, so it works in light and dark mode. If it doesn't, ensure it looks fine on both backgrounds.
  6. Optional, only if the SVG has separate shapes: a very subtle idle blink or tail flick via CSS, disabled under reduced motion.
- **If no suitable licensed asset can be found, stop and ask the user. Do not fabricate one.**
- Do not use the imagegen skill anywhere in this project. All other art is simple CSS.

---

## 3. Image quality (a known problem: results looked bad)

Cause: the default fast model (FLUX.1 schnell, 4 steps) trades quality for speed, and free-tier allowances reward cheap models. Fix it on three fronts.

1. **Model tiers on Cloudflare Workers AI** (free allowance: 10,000 Neurons/day, resets 00:00 UTC; credentials `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN`). Check Cloudflare's *current* model catalog and pricing page for the exact model IDs and neuron costs, and keep them in `providers.yaml`, never hardcoded:
   - **Fast:** `flux-1-schnell`, with steps raised to the model's maximum (currently 8) instead of the default 4.
   - **Balanced:** a FLUX.2 klein variant (the smaller one is cheap per image).
   - **Best:** the highest-quality model that still fits the free allowance, e.g. the larger FLUX.2 klein. It costs far more Neurons per image, so only a few free generations a day. Show this tradeoff honestly in the UI via the "free generations left" estimate per tier.
   - Compute each tier's estimated cost per image from the published neuron pricing and the chosen size and steps, and use it for the remaining-runs estimate.
2. **Prompt enhancement (optional toggle, default on):** before generating, send the prompt to the free Gemini text model (`GEMINI_API_KEY`) with a short system prompt that expands it into a detailed, photographic or illustrative description (subject, lighting, composition, style) *without changing the user's intent*. Show the enhanced prompt in a collapsible "Prompt used" line so it's transparent. Fall back silently to the original prompt if Gemini is down or rate-limited.
3. **Resolution and aspect:** default to 1024px on the long side. Do not upscale small outputs with naive resizing.

**Benchmark script (dev only, not part of the UI):** `scripts/model_bench.py` runs the same 6 varied prompts (portrait, landscape, product, text-in-image, illustration, abstract) through every configured tier and saves results to `bench/` with the tier and seed in the filename and a simple `index.html` contact sheet. The user will look at it and choose the default tier. Do not pick the default by guesswork.

Optional free fallback: Pollinations.ai (no key). Treat it as best-effort and never let a failure break a request.

---

## 4. Architecture (unchanged stack, simplified)

- **Frontend:** React + Vite + TypeScript + Tailwind. Framer Motion is optional, and only for fades.
- **Backend:** FastAPI + httpx (async) + Pydantic + SQLite (SQLAlchemy). Keep the existing `Makefile` targets (`setup`, `dev`, `backend`, `frontend`, `test`).
- **Provider abstraction:** keep a small `ImageProvider` interface (`generate(prompt, size, seed, steps) -> ImageResult` with `latency_ms`, `model`, `est_cost_usd`, `error`). Cloudflare is the main implementation, plus a `MockProvider` (placeholder images, so everything runs with **no keys**), plus optional Pollinations. A `PromptEnhancer` interface with a Gemini implementation and a no-op one.
- **API:**
  - `GET /api/models` returns the tiers, their labels and the estimated free runs left today.
  - `POST /api/generate` takes `{prompt, model, aspect, seed?, steps?, enhance}` and returns the image URL, the prompt used, seed, latency and cost estimate.
  - `GET /api/history` (paginated) and `DELETE /api/history/{id}`.
  - `GET /api/health`.
- **Free-tier tracking:** count Neurons used per UTC day locally, expose "~N left today (est.)", and refuse gracefully (a clear message and the option to switch tier) when the allowance is used up or the API returns 429.
- **Safety and hardening:** validate and cap inputs (prompt ≤ 500 chars, allowed aspect ratios only), rate limit per IP (e.g. slowapi), 60s timeouts with 2 retries and backoff on 429/5xx, friendly errors (never raw stack traces), keys only in `backend/.env` (never in client code, logs or git), and a `.gitignore` covering `.env`, `.venv`, `node_modules`, and generated images.

---

## 5. Milestones (Milestone 1 scaffold already exists; don't redo it)

1. **Reskin:** remove the bakery theme and art, install the minimal design tokens, light/dark theme, and the centred layout with the prompt bar (mock generation only).
2. **Pixel cat:** find and add a licensed pixel-cat SVG as described in §2, with `CREDITS.md`, placed on the prompt bar. Show the user which asset you chose and its licence.
3. **Real generation:** Cloudflare provider with the Fast tier, file storage, SQLite history, the result view and its actions (download, copy, regenerate).
4. **Quality:** the Balanced and Best tiers, the model dropdown, the free-runs estimate, the Gemini prompt enhancer, and `scripts/model_bench.py`. Run the benchmark and tell the user where to find the contact sheet.
5. **History and polish:** history grid and drawer, delete, empty states, error states, loading skeletons, keyboard shortcuts.
6. **Harden and ship:** rate limiting, tests (backend: provider mocks, validation, the free-tier counter; frontend: key components), README (setup, env vars, how to add a model), screenshots, deploy notes.

## 6. Definition of done

- Runs with **zero keys** in mock mode, and a full real flow works on **free tiers only** (Cloudflare + a free Gemini key), with no credit card.
- The UI is visibly minimal: no leftover bakery colours, art or copy anywhere.
- The pixel cat is a **real, licensed, internet-sourced SVG** (credited in `CREDITS.md`), not generated or hand-drawn by the agent, and it never overlaps controls.
- The benchmark contact sheet exists so the user can choose the default model tier.
- No secrets in the repo or client code. A provider failure never crashes the app.
- Good at 375px and on desktop, in light and dark mode.

## 7. Working agreement

- Read this file first, then do a short plan and start with Milestone 1 of this version (the reskin).
- After each milestone: run tests, summarize in 3–5 lines, and commit.
- Never invent API endpoints, model IDs or licences. Check the current docs and source pages, and cite the doc link in a code comment.
- Don't use the imagegen skill. Ask the user before adding any new dependency that isn't in this spec.
