import html
import json
import re
from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent / "assets"
HEAD_LINES = 8


def build(name, title, data, **slots):
    def read(part):
        return (ASSETS / part).read_text(encoding="utf-8")

    slots.update(
        title=html.escape(title),
        css=read("base.css") + read(f"{name}.css"),
        js=read("base.js") + read(f"{name}.js"),
        data=json.dumps(data).replace("<", "\\u003c"),
    )
    return re.sub(r"\{\{(\w+)\}\}", lambda match: slots[match.group(1)], read(f"{name}.html"))


def owns(path, name):
    marker = f'<meta name="generator" content="kroki-diagrams {name}">'
    try:
        with path.open(encoding="utf-8", errors="replace") as handle:
            return marker in [handle.readline().strip() for _ in range(HEAD_LINES)]
    except OSError:
        return False
