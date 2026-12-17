"""Build the self-contained offline review dashboard (review.html)."""

from __future__ import annotations

import importlib.resources as pkg_resources
import json
import re
from pathlib import Path

from .config import resolve_data_dir

_PLACEHOLDER_RE = re.compile(r"(__SUBS_JSON__|__DEFAULT_LANG__|__APP_JS__)")


def _safe_embed_json(data: object) -> str:
    """Serialize JSON for safe embedding inside an HTML <script> block."""
    raw = json.dumps(data, ensure_ascii=False)
    return (
        raw.replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def build_review_html(
    data_dir: str | Path | None = None,
    output_path: str | Path | None = None,
    default_lang: str = "en",
) -> Path:
    """Embed classified channel JSON and offline UI assets into a single HTML file."""
    d_dir = resolve_data_dir(data_dir)
    classified_path = d_dir / "subs_classified.json"
    if not classified_path.exists():
        raise FileNotFoundError(f"Missing {classified_path}. Run 'yt-sub-cleaner classify' first.")

    subs = json.loads(classified_path.read_text(encoding="utf-8"))
    assets_dir = pkg_resources.files("yt_sub_cleaner") / "assets"
    tpl = (assets_dir / "review_template.html").read_text(encoding="utf-8")
    app_js = (assets_dir / "review_app.js").read_text(encoding="utf-8")

    lang = "zh" if default_lang == "zh" else "en"
    replacements = {
        "__SUBS_JSON__": _safe_embed_json(subs),
        "__DEFAULT_LANG__": json.dumps(lang),
        "__APP_JS__": app_js,
    }
    html = _PLACEHOLDER_RE.sub(lambda m: replacements[m.group(0)], tpl)

    out = Path(output_path).expanduser().resolve() if output_path else (d_dir.parent / "review.html")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    print(f"Generated interactive dashboard: {out}")
    return out
