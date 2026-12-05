"""Turns one sample (a file in samples/anim/) and its numbers into a complete web page."""

import json
import re
from pathlib import Path

ANIM = Path(__file__).parent / "anim"


def page(file: str, data: dict) -> str:
    """One sample as a complete web page: shared style and helpers, its data, its own code.

    A sample that starts with a line like `<!-- needs: mountain3d.js -->` also gets that
    helper file from samples/anim/, placed after the shared helpers.
    """
    body = (ANIM / file).read_text(encoding="utf-8")
    extra = "".join("\n" + (ANIM / name).read_text(encoding="utf-8")
                    for name in re.findall(r"<!-- needs: (\S+) -->", body))
    payload = json.dumps(data, separators=(",", ":")).replace("</", "<\\/")
    return (
        "<!doctype html><html lang='en'><head><meta charset='utf-8'>"
        f"<style>{(ANIM / 'shared.css').read_text(encoding='utf-8')}</style>"
        f"<script>const DATA = {payload};\n{(ANIM / 'shared.js').read_text(encoding='utf-8')}{extra}</script>"
        f"</head><body>{body}</body></html>"
    )
