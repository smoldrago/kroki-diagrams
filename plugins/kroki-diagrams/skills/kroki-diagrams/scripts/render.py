#!/usr/bin/env python3
import argparse
import base64
import http.client
import json
import os
import re
import sys
import urllib.error
import urllib.request
import zlib
from pathlib import Path

import gallery
import model
import page
import viewer

PUBLIC = "https://kroki.io"
EXTENSIONS = {".puml": "plantuml", ".plantuml": "plantuml", ".dot": "graphviz", ".gv": "graphviz",
              ".mmd": "mermaid", ".mermaid": "mermaid", ".erd": "erd"}
OUTPUTS = (".svg", ".png", ".html", ".json")
LINK_LIMIT = 4096
MEASURED_TEXT = re.compile(rb'(<text\b[^>]*?) (?:lengthAdjust="\w+" )?(?=textLength=")')
DROPPED_FONT = re.compile(rb"<style>#[\w-]+\{font-size:")
EPILOG = """exit codes:
  0  rendered (layout warnings do not change the exit code)
  1  bad input (usage error, missing or empty source, unknown engine), or the outputs or the gallery
     cannot be written
  2  Kroki rejected the source or answered without a usable SVG; no file is written
  3  Kroki could not be reached; no file is written

environment:
  KROKI_URL  Kroki server that renders (default https://kroki.io)"""


class Failure(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


class Parser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(1, f"error: {message}\n")


def detect_engine(path, text):
    engine = EXTENSIONS.get(path.suffix.lower())
    if engine is None:
        raise Failure(1, f"cannot infer the engine from '{path.name}'; pass --engine")
    if engine == "plantuml" and re.search(r"^\s*!include\w*\s+\S*(C4_|<C4/)", text, re.MULTILINE | re.IGNORECASE):
        return "c4plantuml"
    return engine


def fetch(engine, fmt, source):
    server = os.environ.get("KROKI_URL", "").strip().rstrip("/") or PUBLIC
    headers = {"Content-Type": "text/plain; charset=utf-8", "User-Agent": "kroki-diagrams"}
    try:
        request = urllib.request.Request(f"{server}/{engine}/{fmt}", data=source, headers=headers)
        with urllib.request.urlopen(request, timeout=120) as response:
            return response.read()
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", "replace").strip()
        raise Failure(2, f"Kroki rejected the {engine} source as {fmt} (HTTP {error.code}):\n{detail}") from None
    except (OSError, ValueError, http.client.HTTPException) as error:
        raise Failure(3, f"cannot reach Kroki at {server}: {error!r}") from None


def fetch_png(engine, source):
    try:
        data = fetch(engine, "png", source)
    except Failure as failure:
        if "Unsupported output format" not in str(failure):
            raise
        return None
    if not data.startswith(b"\x89PNG"):
        raise Failure(2, f"Kroki answered without a valid PNG for the {engine} source")
    return data


def share_link(engine, source):
    payload = base64.urlsafe_b64encode(zlib.compress(source, 9)).decode("ascii")
    return f"{PUBLIC}/{engine}/svg/{payload}"


def previous_meta(path, source):
    try:
        meta = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(meta, dict):
        return {}
    if isinstance(meta.get("source"), str) and meta["source"] != source.name:
        raise Failure(1, f"'{path.name}' belongs to '{meta['source']}'; rename '{source.name}' so that the "
                         "outputs of the two sources do not overwrite each other")
    return {key: value for key, value in meta.items() if isinstance(value, str)}


def load(args):
    source = args.source
    if source.suffix.lower() in OUTPUTS:
        raise Failure(1, f"'{source.name}' has the extension of an output file; use .puml, .dot, .mmd, .erd or .txt")
    if not source.is_file() or not source.read_bytes().strip():
        raise Failure(1, f"source file '{source}' is missing or empty")
    data = source.read_bytes()
    engine = args.engine or detect_engine(source, data.decode("utf-8", "replace"))
    if not re.fullmatch(r"[a-z0-9]+", engine):
        raise Failure(1, f"'{engine}' is not a Kroki engine name")
    return data, engine


def render(args):
    source = args.source
    data, engine = load(args)
    svg_path, png_path, html_path, meta_path = (source.with_suffix(end) for end in (*OUTPUTS[:3], ".diagram.json"))
    old = previous_meta(meta_path, source)
    ours = page.owns(html_path, "viewer")
    foreign = html_path.exists() and not ours
    if args.viewer and foreign:
        raise Failure(1, f"'{html_path.name}' exists and is not a viewer made by this tool; move it or rename "
                         f"'{source.name}' before using --viewer")
    svg = MEASURED_TEXT.sub(rb'\1 lengthAdjust="spacingAndGlyphs" ', fetch(engine, "svg", data))
    root = model.parse(svg)
    if root is None:
        raise Failure(2, f"Kroki answered without a valid SVG for the {engine} source; check the syntax")
    png = fetch_png(engine, data)
    graph = model.analyze(root, engine)
    wanted = not (args.no_viewer or foreign) and (args.viewer or ours or graph["level"] == "full")
    meta = describe(args, source, engine, data, root, old)
    meta.update(svg=svg_path.name, png=png_path.name if png else None, viewer=html_path.name if wanted else None)
    files = {svg_path: svg, png_path: png}
    if wanted or ours:
        files[html_path] = viewer.build(svg, meta, graph).encode("utf-8") if wanted else None
    files[meta_path] = (json.dumps(meta, indent=2) + "\n").encode("utf-8")
    save(source, files)
    report(source, meta, graph, svg, root)
    viewer_notes(args, html_path, ours and not wanted, foreign and graph["level"] == "full")
    if args.gallery:
        update_gallery(Path(os.path.relpath(Path(os.path.abspath(source)).parent.parent)))


def viewer_notes(args, path, removed, skipped):
    if removed:
        print(f"removed: {path} (--no-viewer)")
    if skipped and not args.no_viewer:
        print(f"note: '{path}' is not a viewer made by this tool, so no viewer was written; move that file to get "
              "one")


def describe(args, source, engine, data, root, old):
    width, height, kind = model.measure(root, engine)
    return {
        "title": args.title or old.get("title") or source.stem.replace("-", " ").replace("_", " ").capitalize(),
        "engine": engine,
        "summary": args.summary if args.summary is not None else old.get("summary", ""),
        "link": share_link(engine, data),
        "kind": kind,
        "width": width,
        "height": height,
        "source": source.name,
    }


def save(source, files):
    try:
        for path, content in files.items():
            path.write_bytes(content) if content is not None else path.unlink(missing_ok=True)
    except OSError as error:
        raise Failure(1, f"cannot write the outputs next to '{source}': {error}") from None


def update_gallery(folder):
    try:
        target, count = gallery.build(folder)
    except OSError as error:
        raise Failure(1, f"the diagram is rendered, but the gallery in '{folder}' cannot be written: {error}") from None
    print(f"gallery: {target} ({count} diagrams)")


def report(source, meta, graph, svg, root):
    print(f"svg: {source.with_name(meta['svg'])}")
    print(f"png: {source.with_name(meta['png']) if meta['png'] else 'not available for engine ' + meta['engine']}")
    if meta["viewer"]:
        found = f"{graph['level']} support: {len(graph['nodes'])} nodes, {len(graph['edges'])} edges"
        print(f"viewer: {source.with_name(meta['viewer'])} ({found})")
    print(f"meta: {source.with_suffix('.diagram.json')}")
    print(f"link: {meta['link']}")
    problems = model.layout_problems(meta["width"], meta["height"], meta["kind"]) + model.graph_problems(
        root, graph, meta["kind"])
    if meta["engine"] == "mermaid" and DROPPED_FONT.search(svg):
        problems.append('Mermaid dropped the font, so text without its own font falls back to serif: put "fontFamily" '
                        'at the top level of the init block, not in "themeVariables", where a value with a hyphen is '
                        'rejected')
    for problem in problems:
        print(f"layout warning: {problem}")
    if not problems:
        print(f"layout: ok ({meta['width']}x{meta['height']} px, {meta['kind']})")
    if len(meta["link"]) > LINK_LIMIT:
        print(f"note: the link is {len(meta['link'])} characters long; Kroki refuses GET links over {LINK_LIMIT}, "
              "so share the SVG file instead or make the source smaller")
    if not meta["summary"]:
        print("note: no summary yet; pass --summary so the gallery can describe this diagram")


def main():
    parser = Parser(
        description="Render a diagram source file through Kroki. Writes <name>.svg, a <name>.png preview and "
        "<name>.diagram.json (gallery metadata) next to the source, prints a shareable kroki.io link, "
        "reports layout and density problems and updates the gallery page in the folder above the diagram "
        "folder. When the tool finds nodes and edges in the diagram (a graph diagram) it also writes "
        "<name>.html, an interactive viewer.",
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("source", type=Path, help="diagram source file, for example docs/diagrams/login/login.puml")
    parser.add_argument("-e", "--engine", type=str.lower, help="Kroki engine: plantuml, c4plantuml, graphviz, "
                        "mermaid, erd, or any other Kroki engine (default: inferred from the file extension)")
    parser.add_argument("-t", "--title", help="title for the gallery (default: kept from the last render, "
                        "else derived from the file name)")
    parser.add_argument("-s", "--summary", help="one line that says what the diagram shows (default: kept "
                        "from the last render)")
    choice = parser.add_mutually_exclusive_group()
    choice.add_argument("--viewer", action="store_true", help="build the interactive viewer <name>.html also when "
                        "the tool finds no graph in the diagram (graph diagrams get one without this flag); the "
                        "tool reports the support level (full, partial, basic), and later renders refresh the viewer")
    choice.add_argument("--no-viewer", action="store_true", help="do not build the interactive viewer, and remove "
                        "one this tool made before")
    parser.add_argument("--no-gallery", dest="gallery", action="store_false", help="do not update the gallery page")
    try:
        render(parser.parse_args())
    except Failure as failure:
        print(f"error: {failure}", file=sys.stderr)
        return failure.code
    return 0


if __name__ == "__main__":
    sys.exit(main())
