#!/usr/bin/env python3
import argparse
import base64
import json
import pathlib
import re
import subprocess
import sys
import zlib

from build_diagram_index import META_FILENAME, build_diagram_index
from build_interactive_kroki_html import build_interactive_html_file

SUPPORTED_ENGINES = [
    "plantuml",
    "c4plantuml",
    "mermaid",
    "graphviz",
    "bpmn",
    "erd",
]

# Source files follow the `<artifact-name>/source.<ext>` convention, so these
# stems carry no meaning and the artifact folder name is used as the title.
GENERIC_STEMS = {"source", "diagram", "main", "index"}

# PlantUML sizes each <text> with the Kroki server's font metrics via textLength.
# Browsers render Arial narrower, so the gap is spread between glyphs ("1 0").
TEXT_LENGTH_ATTRS = re.compile(rb'\s(?:textLength|lengthAdjust)="[^"]*"')


# Tested Gantt header: Mermaid's defaults render Gantt charts ~580px wide in a serif font.
GANTT_INIT = """%%{init: {
  'theme': 'base',
  'themeVariables': {
    'fontFamily': 'Arial, sans-serif',
    'fontSize': '14px',
    'primaryColor': '#EEF4FB',
    'primaryBorderColor': '#4A90D9',
    'primaryTextColor': '#1A1A2E'
  },
  'gantt': {'useWidth': 1100, 'barHeight': 28, 'barGap': 6, 'fontSize': 14, 'sectionFontSize': 14, 'leftPadding': 140},
  'themeCSS': 'text { font-family: Arial, Helvetica, sans-serif !important; }'
}}%%
"""
INIT_BLOCK = re.compile(r"^\s*%%\{init:.*?\}%%\s*\n", re.DOTALL)
TITLE_LINE = re.compile(r"^\s*title\s+(.+?)\s*$", re.MULTILINE | re.IGNORECASE)
SEQUENCE_HINT = re.compile(
    r"^\s*(sequenceDiagram|participant|actor|boundary|control|entity|database|collections|queue)\b",
    re.MULTILINE,
)

MAX_WIDTH_PX = 1600
MAX_WIDE_RATIO = 3.0
MAX_TALL_RATIO = 2.0
# Below this size a diagram reads fine at any shape, so shape warnings are skipped.
MIN_SHAPE_CHECK_PX = 600


def artifact_title(input_path: pathlib.Path) -> str:
    name = input_path.stem
    if name.lower() in GENERIC_STEMS and input_path.parent.name:
        name = input_path.parent.name
    return name.replace("-", " ").replace("_", " ").title()


def apply_gantt_header(source: str) -> tuple[str, str | None]:
    """Give Mermaid Gantt charts the tested header unless the source already sets Gantt options."""
    body = INIT_BLOCK.sub("", source, count=1)
    if not body.lstrip().startswith("gantt"):
        return source, None
    if "useWidth" in source:
        return source, None
    if body != source:
        return GANTT_INIT + body, "Replaced the init block with the tested Gantt header."
    return GANTT_INIT + source, "Added the tested Gantt header."


def summary_from_source(source: str) -> str | None:
    match = TITLE_LINE.search(source)
    return match.group(1).strip().strip('"') if match else None


def svg_size(svg: bytes) -> tuple[float, float] | None:
    """Return the SVG's drawn size in CSS px."""
    head = svg[:4096].decode("utf-8", errors="ignore")
    tag = re.search(r"<svg\b[^>]*>", head, re.DOTALL)
    if not tag:
        return None
    attrs = tag.group(0)

    def length(name: str) -> float | None:
        m = re.search(rf'\s{name}="([\d.]+)(px|pt)?"', attrs)
        if not m:
            return None
        return float(m.group(1)) * (4 / 3 if m.group(2) == "pt" else 1)

    width, height = length("width"), length("height")
    if width and height:
        return width, height
    vb = re.search(r'viewBox="[\d.-]+[ ,]+[\d.-]+[ ,]+([\d.]+)[ ,]+([\d.]+)"', attrs)
    if vb:
        return float(vb.group(1)), float(vb.group(2))
    return None


def size_warnings(engine: str, source: str, svg: bytes) -> list[str]:
    size = svg_size(svg)
    if not size:
        return []
    width, height = size
    warnings = []
    if width > MAX_WIDTH_PX:
        warnings.append(
            f"{width:.0f}px wide (limit ~{MAX_WIDTH_PX}px). Switch to top-to-bottom, wrap long labels, or split the diagram."
        )
    # Gantt charts are timelines: a wide, short chart is the expected shape.
    is_gantt = engine == "mermaid" and INIT_BLOCK.sub("", source, count=1).lstrip().startswith("gantt")
    if max(width, height) < MIN_SHAPE_CHECK_PX:
        return warnings
    if not is_gantt and width / height > MAX_WIDE_RATIO:
        warnings.append(
            f"{width / height:.1f}:1 wide strip (limit {MAX_WIDE_RATIO:.0f}:1). Switch direction, stack groups, or split it."
        )
    is_sequence = engine in ("plantuml", "mermaid") and SEQUENCE_HINT.search(source)
    if not is_sequence and height / width > MAX_TALL_RATIO:
        warnings.append(
            f"1:{height / width:.1f} tall column (limit 1:{MAX_TALL_RATIO:.0f}). Switch to left-to-right or split it."
        )
    return warnings


def build_kroki_url(engine: str, fmt: str, source: str) -> str:
    compressor = zlib.compressobj(level=9, wbits=-15)
    compressed = compressor.compress(source.encode("utf-8")) + compressor.flush()
    encoded = base64.urlsafe_b64encode(compressed).decode("ascii").rstrip("=")
    return f"https://kroki.io/{engine}/{fmt}/{encoded}"


def render(engine: str, fmt: str, source: str) -> bytes:
    result = subprocess.run(
        [
            "curl",
            "-sS",
            "-X",
            "POST",
            f"https://kroki.io/{engine}/{fmt}",
            "-H",
            "Content-Type: text/plain; charset=utf-8",
            "--data-binary",
            "@-",
        ],
        input=source.encode("utf-8"),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if result.returncode != 0:
        stderr = result.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(stderr or f"curl failed with code {result.returncode}")
    return result.stdout


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Render PlantUML or C4-PlantUML diagrams through Kroki."
    )
    parser.add_argument(
        "--engine",
        required=True,
        choices=SUPPORTED_ENGINES,
        help="Kroki engine to use.",
    )
    parser.add_argument("--input", required=True, help="Path to .puml source file.")
    parser.add_argument(
        "--format",
        default="svg",
        choices=["svg", "png", "pdf", "txt"],
        help="Output format.",
    )
    parser.add_argument(
        "--output",
        help="Path to write the rendered output. Defaults next to input with matching extension.",
    )
    parser.add_argument(
        "--interactive-output",
        help="Optional HTML output path for an interactive SVG wrapper.",
    )
    parser.add_argument(
        "--interactive-title",
        help="Title used by the interactive HTML wrapper.",
    )
    parser.add_argument(
        "--summary",
        help="One line saying what the diagram shows, used on the gallery card. "
        "Falls back to the source's title line; required when neither exists and the gallery is built.",
    )
    parser.add_argument(
        "--no-preview",
        action="store_true",
        help="Do not write the PNG preview next to an SVG render.",
    )
    parser.add_argument(
        "--skip-index",
        action="store_true",
        help="Do not create or update the parent index.html.",
    )
    parser.add_argument(
        "--print-url-only",
        action="store_true",
        help="Only print the shareable Kroki GET URL and do not render via POST.",
    )
    args = parser.parse_args()

    # Resolve so a relative `--input source.dot` still yields the artifact folder name
    # and the index lands in the folder above the artifact, not inside it.
    input_path = pathlib.Path(args.input).resolve()
    source = input_path.read_text(encoding="utf-8")
    notes = []
    if args.engine == "mermaid":
        source, note = apply_gantt_header(source)
        if note:
            notes.append(note)
    url = build_kroki_url(args.engine, args.format, source)

    if args.print_url_only:
        print(url)
        return 0

    output_path = pathlib.Path(args.output).resolve() if args.output else input_path.with_suffix(f".{args.format}")
    builds_index = not args.skip_index and output_path.name == "rendered.svg"

    summary = args.summary or summary_from_source(source)
    if builds_index and not summary:
        print(
            'Render failed: pass --summary "<one line saying what the diagram shows>" '
            "(or add a title line to the source) so the gallery card describes the diagram.",
            file=sys.stderr,
        )
        return 1

    try:
        rendered = render(args.engine, args.format, source)
    except RuntimeError as exc:
        print(f"Render failed: {exc}", file=sys.stderr)
        print(f"Kroki URL: {url}", file=sys.stderr)
        return 1

    text_probe = rendered[:2048].decode("utf-8", errors="ignore")
    if "<svg" not in text_probe and args.format == "svg":
        print("Render failed: Kroki did not return SVG output", file=sys.stderr)
        print(text_probe.strip(), file=sys.stderr)
        print(f"Kroki URL: {url}", file=sys.stderr)
        return 1

    if args.format == "svg" and args.engine in ("plantuml", "c4plantuml"):
        rendered = TEXT_LENGTH_ATTRS.sub(b"", rendered)

    output_path.write_bytes(rendered)
    print(f"Rendered: {output_path}")
    for note in notes:
        print(f"Note: {note}")

    if args.format == "svg" and not args.no_preview:
        # Kroki renders PNG server-side, so Mermaid labels survive (local rsvg drops them).
        preview_path = output_path.with_suffix(".png")
        try:
            png = render(args.engine, "png", source)
            if not png.startswith(b"\x89PNG"):
                raise RuntimeError(png[:300].decode("utf-8", errors="replace").strip())
            preview_path.write_bytes(png)
            print(f"Preview PNG: {preview_path} (open it and check the layout before returning)")
        except RuntimeError as exc:
            print(f"Preview failed: {exc}", file=sys.stderr)

    if args.format == "svg":
        for warning in size_warnings(args.engine, source, rendered):
            print(f"Warning: {warning}")

    interactive_summary = None
    if args.interactive_output:
        if args.format != "svg":
            print("Interactive build failed: --interactive-output requires --format svg", file=sys.stderr)
            return 1
        interactive_path = pathlib.Path(args.interactive_output)
        title = args.interactive_title or artifact_title(input_path)
        interactive_summary = build_interactive_html_file(
            engine=args.engine,
            svg_text=rendered.decode("utf-8"),
            output_path=interactive_path,
            title=title,
            kroki_url=url,
        )
        print(f"Interactive HTML: {interactive_path}")
        print(
            "Interactive summary:"
            f" tier={interactive_summary['tier']}"
            f" nodes={interactive_summary['nodes']}"
            f" edges={interactive_summary['edges']}"
        )

    artifact_dir = output_path.parent
    title = args.interactive_title or artifact_title(input_path)
    meta = {
        "title": title,
        "engine": args.engine,
        "format": args.format,
        "summary": summary or f"Rendered with {args.engine}.",
        "kroki_url": url,
    }
    if interactive_summary:
        meta["interactive_tier"] = interactive_summary["tier"]
    (artifact_dir / META_FILENAME).write_text(json.dumps(meta, indent=2), encoding="utf-8")

    if builds_index:
        index_path = build_diagram_index(root=artifact_dir.parent)
        print(f"Index HTML: {index_path}")

    print(f"Kroki URL: {url}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
