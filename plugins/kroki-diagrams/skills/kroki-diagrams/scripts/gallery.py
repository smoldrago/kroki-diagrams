#!/usr/bin/env python3
import argparse
import json
import sys
from pathlib import Path
from urllib.parse import quote

import page


def entry(meta_path, root):
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        item = {key: str(meta.get(key) or "") for key in ("title", "engine", "summary", "link")}
        for key in ("svg", "png", "viewer", "source"):
            target = meta_path.parent / Path(str(meta.get(key) or "-")).name
            item[key] = quote(target.relative_to(root).as_posix()) if target.is_file() else ""
    except (OSError, ValueError, AttributeError, RecursionError):
        return None
    item["engine"] = item["engine"] or "unknown"
    return item if item["svg"] else None


def target_file(root):
    for target in (root / "index.html", root / "diagram-gallery.html"):
        if not target.exists() or page.owns(target, "gallery"):
            return target
    raise OSError(f"'{target.parent}' already has its own index.html and diagram-gallery.html")


def build(root):
    items = [entry(path, root) for path in sorted(root.glob("*/*.diagram.json"))]
    diagrams = sorted(filter(None, items), key=lambda item: item["title"].lower())
    target = target_file(root)
    title = f"Diagram gallery: {root.resolve().name}"
    target.write_text(page.build("gallery", title, {"diagrams": diagrams}), encoding="utf-8")
    return target, len(diagrams)


def main():
    parser = argparse.ArgumentParser(
        description="Rebuild the gallery page for a diagrams folder. Every sub-folder that holds a "
        "<name>.diagram.json (written by render.py) becomes one entry. The page is written to "
        "<folder>/index.html, or to <folder>/diagram-gallery.html when an unrelated index.html is already there."
    )
    parser.add_argument("folder", type=Path, help="folder that contains the diagram artifact folders")
    root = parser.parse_args().folder
    if not root.is_dir():
        print(f"error: '{root}' is not a folder", file=sys.stderr)
        return 1
    try:
        target, count = build(root)
    except OSError as error:
        print(f"error: cannot write the gallery: {error}", file=sys.stderr)
        return 1
    print(f"gallery: {target} ({count} diagrams)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
