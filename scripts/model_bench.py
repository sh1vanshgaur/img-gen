"""Run six fixed text-to-image cases across the models enabled by a local Img Gen API."""

import argparse
from html import escape
from pathlib import Path

import httpx

CASES = [
    ("portrait", "2:3", "Editorial portrait of an elderly violin maker in their workshop, side window light, hands resting in frame."),
    ("landscape", "16:9", "An alpine lake after a storm with a single yellow canoe, low rolling clouds and a sharp ridge reflected in the water."),
    ("product", "1:1", "Studio product photograph of a matte cobalt espresso cup and saucer, hard side light, pale paper backdrop."),
    ("text", "3:2", 'A storefront in winter with a green enamel sign reading exactly "NORTH STAR BOOKS", no other text.'),
    ("illustration", "3:2", "Gouache book illustration of a tiny library on a ferry, a reader inside the warm cabin, a pale blue sea."),
    ("abstract", "1:1", "Abstract collage of four folded paper planes, deep graphite and muted rust, clean shadows and a sense of depth."),
]
EXTENSIONS = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp"}


def contact_sheet(output: Path, mode: str, models: list[dict], rows: list[str]) -> None:
    columns = "".join(f"<th>{escape(model['label'])}</th>" for model in models)
    page = f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Img Gen benchmark</title><style>
body{{font:16px system-ui;margin:24px;background:#fafaf9;color:#111}}table{{border-collapse:collapse;width:100%}}
td,th{{padding:12px;border:1px solid #ddd;text-align:left;vertical-align:top}}img{{width:100%;max-width:360px;height:auto}}
td{{min-width:150px}}main{{overflow-x:auto}}caption{{text-align:left;margin:12px 0}}
</style><h1>Img Gen benchmark{mode}</h1><main><table><caption>Same prompt for each model. Same seed where supported. Prompt enhancement disabled.</caption>
<thead><tr><th>Prompt</th>{columns}</tr></thead><tbody>{''.join(rows)}</tbody></table></main></html>"""
    (output / "index.html").write_text(page, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api", default="http://localhost:8000", help="Base URL of the local API")
    parser.add_argument("--output", type=Path, default=Path("bench"))
    parser.add_argument("--seed", type=int, default=1729)
    parser.add_argument("--mock", action="store_true", help="Smoke test against a key-free server")
    parser.add_argument("--include-paid", action="store_true", help="Include billed Hugging Face generations")
    args = parser.parse_args()
    if not 0 <= args.seed <= 2**32 - 1:
        parser.error("--seed must be between 0 and 4294967295")
    output = args.output / "mock" if args.mock else args.output
    rows = []
    failures = 0

    try:
        with httpx.Client(base_url=args.api, timeout=85, trust_env=False) as client:
            model_request = client.get("/api/models")
            model_request.raise_for_status()
            models = [
                model for model in model_request.json()
                if (model["id"] == "mock") == args.mock
                and (args.include_paid or model.get("est_paid_cost_usd") is None)
            ]
            if not models:
                print("No matching models. Configure Cloudflare or use --include-paid with Hugging Face enabled.")
                return 1
            output.mkdir(parents=True, exist_ok=True)

            for category, aspect, prompt in CASES:
                cells = [f"<th scope='row'>{escape(category.title())}<p>{escape(prompt)}</p></th>"]
                for model in models:
                    prefix = f"{category}-{model['id']}-{args.seed}"
                    print(f"Generating {prefix}", flush=True)
                    try:
                        payload = {"prompt": prompt, "model": model["id"], "aspect": aspect, "enhance": False}
                        if model.get("supports_seed", True):
                            payload["seed"] = args.seed
                        response = client.post("/api/generate", json=payload)
                        if not response.is_success:
                            detail = response.json().get("detail")
                            raise ValueError(detail if isinstance(detail, str) else f"HTTP {response.status_code}")
                        result = response.json()
                        image = client.get(result["image_url"])
                        image.raise_for_status()
                        filename = f"{prefix}.{EXTENSIONS[image.headers['content-type']]}"
                        (output / filename).write_bytes(image.content)
                        cells.append(f"<td><img src='{escape(filename)}' alt='{escape(prompt)}'>"
                                     f"<p>{result['latency_ms']} ms · ${result['est_cost_usd']:.5f} est.</p></td>")
                    except (httpx.HTTPError, ValueError, KeyError) as error:
                        failures += 1
                        cells.append(f"<td>{escape(str(error))}</td>")
                rows.append(f"<tr>{''.join(cells)}</tr>")
    except httpx.HTTPError as error:
        print(f"Could not reach the Img Gen API at {args.api}: {error}")
        return 1

    contact_sheet(output, " — mock smoke test" if args.mock else "", models, rows)
    print(f"Contact sheet: {(output / 'index.html').resolve()} ({failures} failed)")
    return int(failures > 0)


if __name__ == "__main__":
    raise SystemExit(main())
