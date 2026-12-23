#!/usr/bin/env python3
import base64
import functools
import hashlib
import http.server
import json
import multiprocessing
import os
import re
import shutil
import subprocess
import sys
import threading
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent
KROKI = os.environ.get("KROKI_URL", "https://kroki.io").rstrip("/")
SCRATCH = TMP = ROOT / ".e2e-tmp"
WORKERS = 4
LINT = [sys.executable, str(ROOT / "tools" / "lint.py")]
SKILL = ROOT / "plugins" / "kroki-diagrams" / "skills" / "kroki-diagrams"
RENDER = [sys.executable, str(SKILL / "scripts" / "render.py")]
GALLERY = [sys.executable, str(SKILL / "scripts" / "gallery.py")]
BROWSER = ["node", str(ROOT / "tools" / "browser.mjs")]
MARKER = '<meta name="generator" content="kroki-diagrams gallery">'
TEMPLATES = {"sequence.puml": "plantuml", "components.puml": "plantuml", "c4-container.puml": "c4plantuml",
             "dependency-graph.dot": "graphviz", "change.dot": "graphviz", "flow.mmd": "mermaid",
             "timeline.mmd": "mermaid", "data-model.erd": "erd"}
CHAIN = "digraph { rankdir=LR; " + " -> ".join(f"step{n}" for n in range(40)) + " }"
LONG_SEQUENCE = "@startuml\n" + "".join(f"A -> B : call {n}\nB --> A : reply {n}\n" for n in range(45)) + "@enduml\n"
HUB = "digraph { " + " ".join(f"hub -> n{n};" for n in range(9)) + " }"
WEB = "digraph { " + " ".join(f"m{n} -> m{(n + 1) % 8}; m{n} -> m{(n + 3) % 8};" for n in range(8)) + " }"
CROWD = ("@startuml\n" + "".join(f"participant P{n}\n" for n in range(10))
         + "".join(f"P{n} -> P{n + 1} : step {n}\n" for n in range(9)) + "@enduml\n")
STEREO = ("@startuml\ncomponent \"Hub\" <<svc>> as H\n"
          + "".join(f"component C{n}\nH --> C{n}\n" for n in range(8)) + "@enduml\n")
TABLES = "".join(f"[E{n}]\n*id\n" for n in range(13)) + "".join(f"E{n} 1--* E{n + 1}\n" for n in range(12))
FLOW = [(n, n + 1) for n in range(14)] + [(n, n + 4) for n in range(0, 11, 3)]
STRIPES = [range(group, 15, 3) for group in range(3)]
FLAT_DOT = " ".join(f"n{a} -> n{b};" for a, b in FLOW)
STRIPED_DOT = " ".join(f"subgraph cluster_{group[0]} {{ {' '.join(f'n{n};' for n in group)} }}" for group in STRIPES)
STRIPED_PUML = "".join(f"package G{group[0]} {{\n" + "".join(f"component n{n}\n" for n in group) + "}\n"
                       for group in STRIPES) + "".join(f"n{a} --> n{b}\n" for a, b in FLOW)
DENSITY = {
    "hub.dot": (HUB, ["'hub' has 9 edges (limit 7)"], ["edges between", "nodes (limit"]),
    "web.dot": (WEB, ["16 edges between 8 nodes (2.0 per node, limit 1.5)"], ["has", "nodes (limit"]),
    "chain.dot": (CHAIN, ["40 nodes (limit 25)"], ["edges between", "has"]),
    "crowd.puml": (CROWD, ["10 participants (limit 8)"], ["messages (limit", "nodes (limit"]),
    "long.puml": (LONG_SEQUENCE, ["90 messages (limit 30)"], ["participants (limit", "nodes (limit", "px tall"]),
    "stereo.puml": (STEREO, ["'Hub' has 8 edges (limit 7)"], ["«"]),
    "tables.erd": (TABLES, ["13 nodes (limit 12)"], ["has", "edges between"]),
    "tangle.dot": (f"digraph {{ {STRIPED_DOT} {FLAT_DOT} }}", ["edge crossings (limit 9)"], ["has", "nodes (limit"]),
    "stripes.puml": (f"@startuml\n{STRIPED_PUML}@enduml\n", ["edge crossings (limit 9)"], ["has", "nodes (limit"]),
    "flat.dot": (f"digraph {{ {FLAT_DOT} }}", [], ["edge crossings", "has", "nodes (limit"]),
    "layers.dot": ("digraph { {a; b; c} -> {x; y; z} }", [], ["edge crossings"]),
}
COUNTS = {
    "noted.puml": ("@startuml\ncomponent X\ncomponent Y\nX --> Y\n"
                   + "".join(f"note left of X : n{n}\n" for n in range(9)) + "@enduml\n", "2 nodes, 1 edges"),
    "fork.puml": ("@startuml\nstate f <<fork>>\nstate j <<join>>\n[*] --> f\nf --> A\nf --> B\nA --> j\nB --> j\n"
                  "j --> [*]\n@enduml\n", "6 nodes, 6 edges"),
    "hidden.mmd": ("flowchart LR\n  a --> b\n  a ~~~ x\n", "3 nodes, 1 edges"),
}
LONG_KINDS = {
    "long.puml": (LONG_SEQUENCE, "sequence", "height"),
    "long-seq.mmd": ("sequenceDiagram\n" + "".join(f"  A->>B: call {n}\n" for n in range(60)), "sequence", "height"),
    "history.mmd": ("timeline\n" + "".join(f"  {2000 + n} : event {n}\n" for n in range(30)), "timeline", "width"),
    "plan.puml": ("@startgantt\n[T0] lasts 20 days\n" + "".join(
        f"[T{n}] lasts 20 days\n[T{n}] starts at [T{n - 1}]'s end\n" for n in range(1, 12)) + "@endgantt\n",
        "gantt", "width"),
}
COMPLEX_PY = "def f(x):\n" + "".join(f"    if x == {n}:\n        return {n}\n" for n in range(12)) + "    return x\n"
COMPLEX_JS = "function f(x) {\n" + "".join(f"  if (x === {n}) x += 1;\n" for n in range(12)) + "  return x;\n}\nf(1);\n"
REJECTED = {
    "comment.py": ("x = 1  # note\n", "comment"),
    "docstring.py": ('def f():\n    """Doc."""\n    return 1\n', "docstring"),
    "statement.py": ('def f():\n    x = 1\n    """Explains."""\n    return x\n', "string statement"),
    "suppressed.py": (COMPLEX_PY.replace("def f(x):", "def f(x):  # noqa"), "C901"),
    "complex.py": (COMPLEX_PY, "C901"),
    "binary.py": (b"x = '\xff\xfe'\n", "cannot check"),
    "comment.js": ("const x = 1; // note\nx.toString();\n", "Comments are not allowed"),
    "suppressed.js": ("/* eslint-disable */\n" + COMPLEX_JS, "complexity"),
    "complex.js": (COMPLEX_JS, "complexity"),
    "comment.css": ("a { color: red; } /* note */\n", "comment"),
    "comment.html": ("<p>don't</p> <!-- note --> <p>won't</p>\n", "comment"),
    "inline.html": ("<script>\nlet x = 1; // note\n</script>\n", "inline code"),
    "script.sh": ("#!/bin/sh\necho hi\n", "no linter"),
    "module.cjs": ("module.exports = 1;\n", "no linter"),
    "missing.py": (None, "not a file"),
}
ACCEPTED = {
    "clean.py": "#!/usr/bin/env python3\nprint('# not a comment')\n",
    "clean.js": "const x = '// not a comment';\nx.toString();\n",
    "clean.css": "a::before { content: '/* not a comment */'; }\n",
    "clean.html": "<p>don't</p><style>{{css}}</style><script>{{js}}</script>\n",
}


def run(command, cwd=ROOT, **options):
    return subprocess.run(command, cwd=cwd, capture_output=True, text=True, **options)


def expect(condition, message):
    if not condition:
        raise AssertionError(message)


def write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(content, str):
        path.write_text(content, encoding="utf-8")
    elif content is not None:
        path.write_bytes(content)
    return path


def kroki(path):
    request = urllib.request.Request(f"{KROKI}/{path}", headers={"User-Agent": "kroki-diagrams"})
    return urllib.request.urlopen(request, timeout=120)


def check_kroki_reachable():
    with kroki("health") as response:
        expect(response.status == 200, f"{KROKI}/health answered {response.status}")


def check_repository_is_lint_clean():
    result = run(LINT)
    expect(result.returncode == 0, f"lint failed on the repository:\n{result.stdout}{result.stderr}")


def check_lint_rejects_violations():
    for name, (content, reason) in REJECTED.items():
        result = run(LINT + [str(write(TMP / name, content))])
        expect(result.returncode == 2, f"lint accepted {name} (exit {result.returncode})")
        expect(reason in result.stderr, f"lint rejected {name} without '{reason}' on stderr:\n{result.stderr}")


def check_lint_accepts_clean_files():
    for name, content in ACCEPTED.items():
        result = run(LINT + [str(write(TMP / name, content))])
        expect(result.returncode == 0, f"lint rejected {name}:\n{result.stdout}{result.stderr}")


def scratch_clone():
    clone = TMP / "clone"
    run(["git", "clone", "-q", str(ROOT), str(clone)], check=True)
    for name in ("tools/lint.py", "eslint.config.mjs", "ruff.toml"):
        shutil.copy2(ROOT / name, clone / name)
    return clone


def check_claude_hook_runs_lint():
    settings = json.loads((ROOT / ".claude" / "settings.json").read_text())
    entry = settings["hooks"]["PostToolUse"][0]
    expect({"Edit", "Write"} <= set(entry["matcher"].split("|")), "PostToolUse hook does not match Edit and Write")
    command = entry["hooks"][0]["command"]
    clone = scratch_clone()
    environment = {**os.environ, "CLAUDE_PROJECT_DIR": str(clone)}
    expect(run(command, shell=True, env=environment).returncode == 0, "PostToolUse command fails on the clean repo")
    write(clone / "e2e_hook_probe.py", REJECTED["comment.py"][0])
    result = run(command, shell=True, env=environment)
    expect(result.returncode == 2 and "e2e_hook_probe.py" in result.stderr, "PostToolUse command missed a comment")


def commit(clone, name, staged, working=None):
    write(clone / name, staged)
    run(["git", "add", "--", name], clone, check=True)
    if working is not None:
        write(clone / name, working)
    result = run(["git", "commit", "-m", name], clone)
    run(["git", "reset", "-q", "--hard"], clone)
    return result.returncode


def check_git_hook_blocks_staged_violations():
    hooks = ROOT / run(["git", "config", "core.hooksPath"]).stdout.strip()
    expect(hooks.resolve() == (ROOT / ".githooks").resolve(),
           "this checkout does not use its own hook; run: git config core.hooksPath .githooks")
    clone = scratch_clone()
    for setting in ("core.hooksPath=.githooks", "user.name=e2e", "user.email=e2e@example.invalid"):
        run(["git", "config", *setting.split("=")], clone, check=True)
    run(["git", "commit", "-qanm", "lint under test"], clone)
    bad, good = REJECTED["comment.py"][0], "x = 1\n"
    expect(commit(clone, "base.py", good) == 0, "hook rejected a clean commit")
    expect(commit(clone, "bad.py", bad) != 0, "hook accepted a staged comment")
    expect(commit(clone, "hidden.py", bad, good) != 0, "hook checked the working tree, not the staged content")
    expect(commit(clone, "é.py", bad) != 0, "hook skipped a file with a non-ASCII name")
    write(clone / "untracked.py", bad)
    expect(commit(clone, "fine.py", good) == 0, "hook let an untracked file block a clean commit")


def artifact(name, content=None, folder=None):
    folder = folder or TMP / "diagrams" / Path(name).stem
    return write(folder / name, (SKILL / "templates" / name).read_text() if content is None else content)


def render(source, *options, kroki=KROKI):
    return run(RENDER + [str(source), *options], env={**os.environ, "KROKI_URL": kroki})


def rendered(source, *options):
    result = render(source, *options)
    expect(result.returncode == 0, f"render of {source.name} failed ({result.returncode}):\n{result.stderr}")
    return result.stdout


def check_render_writes_svg_png_meta_and_link():
    for name, engine in TEMPLATES.items():
        source = artifact(name)
        output = rendered(source, "--summary", f"Summary of {name}")
        svg, png = source.with_suffix(".svg"), source.with_suffix(".png")
        expect(ET.parse(svg).getroot().tag.endswith("svg"), f"{svg.name} is not an SVG")
        expect(png.read_bytes().startswith(b"\x89PNG") and png.stat().st_size > 1000, f"{png.name} is not a PNG")
        meta = json.loads(source.with_suffix(".diagram.json").read_text())
        expect(meta["engine"] == engine and meta["summary"] == f"Summary of {name}", f"wrong metadata: {meta}")
        expect(meta["title"] and meta["svg"] == svg.name and meta["png"] == png.name, f"wrong metadata: {meta}")
        expect(f"link: {meta['link']}" in output and "layout: ok" in output, f"unexpected report:\n{output}")
        prefix = f"https://kroki.io/{engine}/svg/"
        expect(meta["link"].startswith(prefix), f"link is not a public Kroki link: {meta['link']}")
        payload = meta["link"][len(prefix):]
        decoded = zlib.decompress(base64.urlsafe_b64decode(payload))
        expect(decoded == source.read_bytes(), "link does not hold the source")
        with kroki(f"{engine}/svg/{payload}") as response:
            expect(b"<svg" in response.read(), f"Kroki does not render the link payload of {name}")


def check_render_keeps_title_and_summary():
    source = artifact("flow.mmd")
    rendered(source, "--title", "Release pipeline", "--summary", "From push to production.")
    expect("note: no summary" not in rendered(source), "second render lost the summary")
    meta = json.loads(source.with_suffix(".diagram.json").read_text())
    expect(meta["title"] == "Release pipeline" and meta["summary"] == "From push to production.", f"lost: {meta}")
    plain = artifact("order_flow-v2.dot", "digraph { a -> b }")
    expect("note: no summary" in rendered(plain), "missing summary is not reported")
    expect(json.loads(plain.with_suffix(".diagram.json").read_text())["title"] == "Order flow v2", "bad default title")


def check_render_rejects_bad_source_without_writing():
    for name, engine, hint in (("bad.puml", "plantuml", "line"), ("bad.dot", "graphviz", "valid SVG"),
                               ("bad.mmd", "mermaid", "Error"), ("bad.erd", "erd", "unexpected")):
        source = artifact(name, "@startuml\nfoo -> -> bar !!!\nclass {\n", TMP / engine)
        result = render(source)
        expect(result.returncode == 2, f"{engine}: exit {result.returncode} for a broken source")
        expect("error: Kroki" in result.stderr and hint in result.stderr, f"{engine}: {result.stderr}")
        expect(sorted(item.name for item in source.parent.iterdir()) == [name], f"{engine}: files were written")
    source = artifact("flow.mmd")
    rendered(source)
    before = source.with_suffix(".svg").read_bytes()
    source.write_text("flowchart LR\n  A[[[ broken\n")
    expect(render(source).returncode == 2, "broken re-render did not fail")
    expect(source.with_suffix(".svg").read_bytes() == before, "broken re-render replaced the good SVG")


def check_render_exit_codes_for_bad_input_and_network():
    source = artifact("flow.mmd")
    result = render(source, kroki="http://127.0.0.1:9")
    expect(result.returncode == 3 and "cannot reach Kroki" in result.stderr, f"unreachable: {result.returncode}")
    expect(not source.with_suffix(".svg").exists(), "unreachable Kroki still produced a file")
    rendered(artifact("twin.dot", "digraph { a -> b }"))
    twin = render(artifact("twin.puml", "@startuml\na -> b\n@enduml\n"), kroki="http://127.0.0.1:9")
    expect(twin.returncode == 1 and "belongs to 'twin.dot'" in twin.stderr, f"metadata owner: {twin.stderr}")
    expect(render(TMP / "missing.puml").returncode == 1, "missing source is not exit 1")
    expect(render(artifact("empty.puml", "  \n")).returncode == 1, "empty source is not exit 1")
    unknown = render(artifact("notes.txt", "digraph { a -> b }"))
    expect(unknown.returncode == 1 and "--engine" in unknown.stderr, "unknown extension is not exit 1")
    expect("layout: ok" in rendered(artifact("notes.txt", "digraph { a -> b }"), "--engine", "graphviz"), "--engine")
    other = artifact("other.d2", "a -> b")
    expect("png: not available" in rendered(other, "-e", "d2"), "engine without PNG support is not reported")
    expect(other.with_suffix(".svg").exists() and not other.with_suffix(".png").exists(), "d2 output files")


def check_render_reports_layout_problems_but_not_long_shapes():
    wide = rendered(artifact("chain.dot", CHAIN))
    expect("layout warning" in wide and "px wide" in wide and "aspect ratio" in wide, f"wide chain:\n{wide}")
    tall = rendered(artifact("chain-tall.dot", CHAIN.replace("rankdir=LR", "rankdir=TB")))
    expect("layout warning" in tall and "px tall" in tall, f"tall chain:\n{tall}")
    for name, (content, kind, side) in LONG_KINDS.items():
        source = artifact(name, content)
        output = rendered(source)
        meta = json.loads(source.with_suffix(".diagram.json").read_text())
        expect(meta["kind"] == kind and meta[side] > 2000, f"{name} is no long {kind}: {meta}")
        shape = [word for word in ("px wide", "px tall", "aspect ratio") if word in output]
        expect(not shape, f"{name} ({kind}, {meta['width']}x{meta['height']}) was reported for its shape:\n{output}")


def check_render_keeps_fonts():
    source = artifact("sequence.puml")
    rendered(source)
    texts = [node for node in ET.parse(source.with_suffix(".svg")).iter() if node.get("textLength")]
    expect(texts, "PlantUML no longer writes textLength")
    expect(all(node.get("lengthAdjust") == "spacingAndGlyphs" for node in texts), "measured text spreads its letters")
    header = '%%{init: {"themeVariables": {"fontFamily": "Arial, sans-serif"}}}%%\n'
    for name, body in {"font.mmd": "flowchart LR\n a --> b\n",
                       "font-gantt.mmd": "gantt\n dateFormat YYYY-MM-DD\n section S\n A :a, 2026-01-01, 3d\n"}.items():
        dropped = rendered(artifact(name, header + body))
        expect("layout warning: Mermaid dropped the font" in dropped, f"{name}: dropped font not reported:\n{dropped}")
        plain = rendered(artifact(f"plain-{name}", body))
        expect("dropped the font" not in plain, f"{name}: false font warning:\n{plain}")


def check_render_counts_nodes_edges_hubs_and_sequence_size():
    for name, (content, wanted, unwanted) in DENSITY.items():
        output = rendered(artifact(name, content))
        warnings = [line for line in output.splitlines() if line.startswith("layout warning: ")]
        found = [text for text in wanted if any(text in line for line in warnings)]
        wrong = [text for text in unwanted if any(text in line for line in warnings)]
        expect(found == wanted and not wrong, f"{name}: wanted {wanted}, unwanted {wrong}:\n{output}")
    many = "digraph { " + " ".join(f"h{h} -> x{h}_{n};" for h in range(5) for n in range(8)) + " }"
    output = rendered(artifact("hubs.dot", many))
    expect(output.count("has 8 edges (limit 7)") == 3 and "2 more nodes have more than 7 edges" in output, output)
    expect("layout: ok" in rendered(artifact("pair.dot", "digraph { a -> b }")), "a small graph got a warning")
    for name, (content, counts) in COUNTS.items():
        output = rendered(artifact(name, content))
        expect(f"(full support: {counts})" in output and "layout: ok" in output, f"{name}: wanted {counts}:\n{output}")


def check_render_survives_hostile_input():
    own = artifact("own.svg", "digraph { a -> b }")
    result = render(own, "-e", "graphviz")
    expect(result.returncode == 1 and own.read_text() == "digraph { a -> b }", "the tool overwrote its own input")
    for content in ("[1, 2]", "null", '{"title": 5, "summary": 7}'):
        source = artifact("odd.dot", "digraph { a -> b }")
        write(source.with_suffix(".diagram.json"), content)
        rendered(source)
        meta = json.loads(source.with_suffix(".diagram.json").read_text())
        expect(meta["title"] == "Odd" and meta["summary"] == "", f"odd metadata {content} leaked: {meta}")
    twin = artifact("odd.d2", "a -> b")
    result = render(twin, "-e", "d2")
    expect(result.returncode == 1 and "odd.dot" in result.stderr, "a twin source replaced another diagram's outputs")
    for options in ([], ["--bogus"], [str(twin), "-e", "graph viz"], [str(twin), "-e", "../graphviz"]):
        result = run(RENDER + options)
        expect(result.returncode == 1 and "Traceback" not in result.stderr, f"{options}: exit {result.returncode}")
    result = render(artifact("odd.dot", "digraph { a -> b }"), kroki="kroki-without-scheme")
    expect(result.returncode == 3 and "Traceback" not in result.stderr, f"bad KROKI_URL: exit {result.returncode}")
    names = [hashlib.sha256(str(n).encode()).hexdigest()[:16] for n in range(260)]
    big = artifact("big.dot", "digraph {" + "".join(f"n{a} -> n{b};" for a, b in zip(names, names[1:])) + "}")
    expect("Kroki refuses GET links" in rendered(big), "an over-long link is not reported")
    includes = {"!include <C4/C4_Context>": "c4plantuml", "!include_once <C4/C4_Container>": "c4plantuml",
                "!include https://example.invalid/C4_Component.puml": "c4plantuml",
                "!include C4Styles.iuml": "plantuml"}
    for line, engine in includes.items():
        source = write(TMP / "detect" / "detect.puml", f"@startuml\n{line}\nrectangle box\n@enduml\n")
        result = render(source)
        seen = result.stderr if result.returncode else source.with_suffix(".diagram.json").read_text()
        expect(f"the {engine} source" in seen or f'"engine": "{engine}"' in seen, f"{line} is not {engine}: {seen}")


def browse(page, *steps, fragment=""):
    result = run(BROWSER + [page.resolve().as_uri() + fragment, json.dumps(steps)], timeout=120)
    expect(result.returncode == 0 and result.stdout.strip(),
           f"browser run on {page.name} failed (exit {result.returncode}, output {result.stdout!r}):\n{result.stderr}")
    return json.loads(result.stdout)


def self_contained(page):
    text = page.read_text()
    external = re.findall(r"<link\b|<script[^>]*\bsrc=|@import|url\((?![\"']?#)|<iframe", text)
    expect(not external, f"{page.name} loads external resources: {external}")
    expect("{{" not in text, f"{page.name} still contains a template placeholder")
    return text


def gallery_of(*names):
    for name in names:
        rendered(artifact(name), "--title", f"Title of {name}", "--summary", f"Summary of {name}")
    return TMP / "diagrams" / "index.html"


def check_gallery_lists_every_diagram():
    page = gallery_of("sequence.puml", "components.puml", "flow.mmd", "data-model.erd")
    expect(MARKER in self_contained(page), "the gallery page has no generator marker")
    cards = "[...document.querySelectorAll('.card')]"
    titles, summaries, chips, previews, links, count = browse(
        page,
        {"eval": f"{cards}.map((card) => card.querySelector('h2').textContent)"},
        {"eval": f"{cards}.map((card) => card.querySelector('p').textContent)"},
        {"eval": "[...document.querySelectorAll('#filters button')].map((chip) => chip.textContent)"},
        {"eval": f"Promise.all({cards}.map((card) => card.querySelector('img').decode().then(() => "
                 "card.querySelector('img').naturalWidth)))"},
        {"eval": f"{cards}.flatMap((card) => [...card.querySelectorAll('a')].map((a) => a.getAttribute('href')))"},
        {"eval": "document.getElementById('count').textContent"},
    )
    expect(titles == sorted(f"Title of {name}" for name in ("sequence.puml", "components.puml", "flow.mmd",
                                                              "data-model.erd")), f"cards: {titles}")
    expect("Summary of flow.mmd" in summaries, f"summaries: {summaries}")
    expect(chips == ["All4", "erd1", "mermaid1", "plantuml2"], f"engine filter: {chips}")
    expect(all(width > 0 for width in previews), f"a preview image did not load: {previews}")
    expect("flow/flow.svg" in links and "flow/flow.mmd" in links, f"links: {links}")
    expect(all((page.parent / link).is_file() for link in links), f"a link points nowhere: {links}")
    expect(count == "4 of 4 diagrams", f"count: {count}")


def check_gallery_search_filter_views_theme_and_copy():
    page = gallery_of("sequence.puml", "components.puml", "flow.mmd")
    shown = "[...document.querySelectorAll('.card h2')].map((title) => title.textContent)"
    link = json.loads((TMP / "diagrams" / "components" / "components.diagram.json").read_text())["link"]
    results = browse(
        page,
        {"clickOn": "#search"}, {"type": "flow.mmd"}, {"eval": shown},
        {"clickOn": "#search"}, {"type": " nothing matches"}, {"eval": "document.getElementById('empty').innerText"},
        {"clickOn": "#empty button"}, {"eval": shown},
        {"clickOn": "#filters button:nth-child(3)"}, {"eval": shown},
        {"eval": "document.querySelector('#filters [aria-pressed=true]').textContent"},
        {"clickOn": "#filters button:nth-child(1)"},
        {"clickOn": "#view-list"}, {"eval": "document.getElementById('cards').className"},
        {"eval": "getComputedStyle(document.querySelector('.card')).flexDirection"},
        {"clickOn": "#view-grid"}, {"eval": "document.getElementById('cards').className"},
        {"eval": "document.documentElement.dataset.theme"},
        {"clickOn": "#kd-theme"}, {"eval": "document.documentElement.dataset.theme"},
        {"eval": "getComputedStyle(document.body).backgroundColor"},
        {"clickOn": "#kd-theme"}, {"eval": "getComputedStyle(document.body).backgroundColor"},
        {"clickOn": ".card:nth-child(1) button"}, {"eval": "navigator.clipboard.readText()"},
        {"eval": "document.getElementById('kd-toast').className"},
    )
    expect(results[0] == ["Title of flow.mmd"], f"search: {results[0]}")
    expect("No diagram matches" in results[1], f"no-match state: {results[1]}")
    expect(len(results[2]) == 3, f"clearing the search: {results[2]}")
    expect(results[3] == ["Title of components.puml", "Title of sequence.puml"] and results[4] == "plantuml2",
           f"engine filter: {results[3]} {results[4]}")
    expect(results[5:8] == ["list", "row", "grid"], f"view toggle: {results[5:8]}")
    expect(sorted(results[8:10]) == ["dark", "light"] and results[10] != results[11], f"theme: {results[8:12]}")
    expect(results[12] == link and "show" in results[13], f"copy link: {results[12:]}")


def check_search_text_and_results_agree_after_back():
    gallery = gallery_of("dependency-graph.dot", "components.puml", "flow.mmd")
    viewer = TMP / "diagrams" / "dependency-graph" / "dependency-graph.html"
    away = {"navigate": f"location.href = {json.dumps(viewer.as_uri())}"}
    back = {"navigate": "history.back()"}
    cards = "[document.getElementById('search').value, document.querySelectorAll('.card').length]"
    found = browse(gallery, {"clickOn": "#search"}, {"type": "flow.mmd"}, {"eval": cards}, away, back, {"eval": cards})
    expect(found[0] == ["flow.mmd", 1] and found[1] in (["flow.mmd", 1], ["", 3]), f"gallery after Back: {found}")
    away = {"navigate": f"location.href = {json.dumps(gallery.as_uri())}"}
    nodes = "[document.getElementById('kd-search').value, document.querySelectorAll('#kd-nodes li').length]"
    found = browse(viewer, {"eval": nodes}, {"clickOn": "#kd-search"}, {"type": "pricing"}, {"eval": nodes}, away, back,
                   {"eval": nodes})
    expect(found[1] == ["pricing", 1] and found[2] in (["pricing", 1], found[0]), f"viewer after Back: {found}")


class QuietServer(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def check_keyboard_focus_survives_back_over_http():
    gallery_of("dependency-graph.dot")
    handler = functools.partial(QuietServer, directory=str(TMP / "diagrams"))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    pages = {"index.html": "document.querySelector('.card a.button[href$=\".html\"]')",
             "dependency-graph/dependency-graph.html": "document.querySelector('#kd-nodes button')"}
    focused = "document.activeElement.textContent"
    for path, target in pages.items():
        steps = [{"eval": f"{target}.focus()"}, {"eval": focused}, {"navigate": "location.href = '/dependency-graph/'"},
                 {"navigate": "history.back()"}, {"eval": focused}]
        result = run(BROWSER + [f"http://127.0.0.1:{server.server_port}/{path}", json.dumps(steps)], timeout=120)
        expect(result.returncode == 0, f"browser run on {path} failed:\n{result.stderr}")
        _, before, after = json.loads(result.stdout)
        expect(before and before == after, f"{path}: focus was on {before!r}, after Back on {after[:40]!r}")
    server.shutdown()


def check_gallery_empty_state_and_rebuild():
    empty = TMP / "none"
    empty.mkdir()
    result = run(GALLERY + [str(empty)])
    expect(result.returncode == 0 and "(0 diagrams)" in result.stdout, f"empty gallery: {result.stdout}{result.stderr}")
    text, hidden = browse(empty / "index.html", {"eval": "document.getElementById('empty').innerText"},
                          {"eval": "document.getElementById('empty').hidden"})
    expect("No diagrams yet" in text and "render.py" in text and hidden is False, f"empty state: {text}")
    page = gallery_of("flow.mmd", "data-model.erd")
    shutil.rmtree(TMP / "diagrams" / "flow")
    write(TMP / "diagrams" / "junk" / "junk.diagram.json", "[1, 2")
    result = run(GALLERY + [str(page.parent)])
    expect("(1 diagrams)" in result.stdout, f"rebuild after a delete: {result.stdout}{result.stderr}")
    expect(browse(page, {"eval": "document.querySelectorAll('.card').length"}) == [1], "stale card after rebuild")
    expect(run(GALLERY + [str(TMP / "missing")]).returncode == 1, "missing folder is not exit 1")


def check_gallery_respects_no_gallery_and_foreign_index():
    source = artifact("flow.mmd")
    output = rendered(source, "--no-gallery")
    expect("gallery:" not in output and not (TMP / "diagrams" / "index.html").exists(), "--no-gallery wrote a gallery")
    foreign = write(TMP / "diagrams" / "index.html", "<h1>Project documentation</h1>")
    output = rendered(source)
    expect("diagram-gallery.html (1 diagrams)" in output, f"foreign index.html: {output}")
    expect(foreign.read_text() == "<h1>Project documentation</h1>", "a foreign index.html was overwritten")
    expect(MARKER in (TMP / "diagrams" / "diagram-gallery.html").read_text(), "fallback gallery page is missing")
    here = write(TMP / "solo" / "one" / "one.dot", "digraph { a -> b }")
    result = run(RENDER + ["one.dot"], cwd=here.parent)
    expect(result.returncode == 0 and (TMP / "solo" / "index.html").exists(), f"relative source: {result.stderr}")


def check_gallery_survives_hostile_metadata_and_names():
    hostile = "see <!-- <script> </script> {{css}} \\1 & \"quotes\" " + "x" * 300
    odd = artifact("a#b ?%41.dot", "digraph { a -> b }", TMP / "diagrams" / "ha#sh %20")
    rendered(odd, "--title", hostile, "--summary", hostile)
    page = gallery_of("flow.mmd")
    metas = {"list": "[" * 100000, "paths": json.dumps({"svg": "flow.svg", "source": "/etc/passwd"}),
             "up": json.dumps({"svg": "../flow/flow.svg", "source": "../../e2e.py", "engine": ""})}
    for name, content in metas.items():
        shutil.copy(TMP / "diagrams" / "flow" / "flow.svg", write(TMP / "diagrams" / name / "flow.svg", ""))
        write(TMP / "diagrams" / name / "x.diagram.json", content)
    result = run(GALLERY + [str(page.parent)])
    expect(result.returncode == 0 and "(4 diagrams)" in result.stdout, f"gallery: {result.stdout}{result.stderr}")
    cards = "[...document.querySelectorAll('.card')]"
    titles, loaded, sources, chips, fits, search = browse(
        page,
        {"eval": f"{cards}.map((card) => card.querySelector('h2').textContent)"},
        {"eval": f"Promise.all({cards}.map((card) => card.querySelector('img').decode().then(() => true)))"},
        {"eval": f"{cards}.map((card) => card.innerText.includes('Source'))"},
        {"eval": "[...document.querySelectorAll('#filters button')].map((chip) => chip.textContent)"},
        {"size": [400, 800]},
        {"eval": f"{cards}.every((card) => card.scrollWidth <= card.clientWidth + 1 && "
                 "card.querySelector('h2').scrollWidth <= card.clientWidth)"},
        {"eval": "document.getElementById('search').getBoundingClientRect().width"},
    )
    expect(hostile in titles and len(titles) == 4, f"hostile metadata broke the page: {titles}")
    expect(all(loaded), "a preview with special characters in its path did not load")
    expect(sorted(sources) == [False, False, True, True], f"source links must stay inside the folder: {sources}")
    expect(chips == ["All4", "graphviz1", "mermaid1", "unknown2"], f"engine chips: {chips}")
    expect(fits and search >= 120, f"narrow layout: cards fit {fits}, search box {search} px wide")
    href = browse(page, {"eval": "[...document.links].map((a) => a.href).find((h) => h.endsWith('.dot'))"})
    expect(Path(urllib.parse.unquote(urllib.parse.urlparse(href[0]).path)) == odd.resolve(), f"source link: {href}")


def check_gallery_folder_choice_and_failures():
    real = artifact("g.dot", "digraph { a -> b }", TMP / "real" / "store")
    link = TMP / "linked" / "docs" / "art"
    link.mkdir(parents=True)
    (link / "g.dot").symlink_to(real)
    output = rendered(link / "g.dot")
    expect((link.parent / "index.html").exists() and "docs/index.html (1 diagrams)" in output, f"symlink: {output}")
    blocked = artifact("b.dot", "digraph { a -> b }", TMP / "blocked" / "b")
    for name in ("index.html", "diagram-gallery.html"):
        write(TMP / "blocked" / name, "my own page")
    result = render(blocked)
    expect(result.returncode == 1 and "the diagram is rendered" in result.stderr, f"blocked gallery: {result.stderr}")
    expect(blocked.with_suffix(".svg").exists(), "the render was lost with the gallery")
    expect((TMP / "blocked" / "diagram-gallery.html").read_text() == "my own page", "a foreign page was overwritten")


def check_browser_driver_fails_fast():
    for chrome, message in ((shutil.which("false"), "Chromium exited"), ("/nonexistent", "cannot start Chromium")):
        result = run(BROWSER + ["about:blank", "[]"], env={**os.environ, "CHROME_BIN": chrome}, timeout=30)
        expect(result.returncode == 1 and message in result.stderr, f"{chrome}: {result.returncode} {result.stderr}")
    result = run(BROWSER + ["about:blank", '[{"eval": "missing()"}]'], timeout=30)
    expect(result.returncode == 1 and "eval failed" in result.stderr, f"failing step: {result.stderr}")


VIEW = "(() => { const m = new DOMMatrix(getComputedStyle(document.getElementById('kd-canvas')).transform); " \
       "return [Math.round(m.e), Math.round(m.f), Math.round(m.a * 1000) / 1000]; })()"
LEVELS = {"sequence.puml": ("full", 5, 7), "components.puml": ("full", 6, 5), "c4-container.puml": ("full", 6, 5),
          "dependency-graph.dot": ("full", 7, 7), "flow.mmd": ("full", 7, 7), "data-model.erd": ("full", 4, 3),
          "timeline.mmd": ("basic", 0, 0)}
DIRECTIONS = "digraph { a -> b; b -> c [dir=back]; c -> d [dir=none]; d -> e [dir=both]; lonely }"


REVERSED = {"eval": "[...document.querySelectorAll('#kd-canvas .kd-rev')].map((line) => "
                    "line.closest('g').querySelector('title').textContent).sort()"}
DETAIL = {"eval": "document.getElementById('kd-detail').innerText.replace(/\\s+/g, ' ')"}
ARROWS = """[...document.querySelectorAll('#kd-canvas g.message')].map((group) => {
  const line = group.querySelector('line.kd-flow');
  const head = group.querySelector('polygon').getBoundingClientRect();
  const ends = [0, line.getTotalLength()].map((at) => line.getPointAtLength(at).matrixTransform(line.getScreenCTM()).x);
  const gaps = ends.map((x) => Math.abs(x - head.left - head.width / 2));
  return (gaps[1] < gaps[0]) === line.classList.contains('kd-rev');
})"""
MESSAGES = "@startuml\nparticipant A\nparticipant B\nA -> B: one\nA <- B: two\nB -> A: three\nB <- A: four\n@enduml\n"
SHAPES = {
    "links.puml": ("@startuml\ncomponent \"api-to-hub\" as x\ncomponent hub\ncomponent Front\npackage Box {\n"
                   "component inner\n}\nx --> hub\nhub <--> Front\nFront *-- inner\nhub --> Box\nFront <-- x\n"
                   "@enduml\n", "full support: 5 nodes, 5 edges", "#Front",
                   "Front ← receives from (1) api-to-hub — linked with (2) hub inner"),
    "state.puml": ("@startuml\n[*] --> Idle\nIdle --> Busy\nBusy --> [*]\n@enduml\n",
                   "full support: 4 nodes, 3 edges", "#Busy", "Busy → sends to (1) end ← receives from (1) Idle"),
    "ids.mmd": ("flowchart TB\n  a_b --> c\n  a --> d\n  b_c --> d\n  subgraph S\n    x[\"Two<br/>lines\"]\n  end\n"
                "  c --> S\n", "full support: 7 nodes, 4 edges", "#c", "c → sends to (1) S ← receives from (1) a_b"),
    "states.mmd": ("stateDiagram-v2\n  [*] --> Idle\n  Idle --> Done\n  Done --> [*]\n",
                  "full support: 4 nodes, 3 edges", "#Done", "Done → sends to (1) end ← receives from (1) Idle"),
    "heads.dot": ("digraph { a -> b [label=x, arrowhead=odot]; b -> c [dir=both]; c -> d [dir=back]; "
                  "d -> a [arrowhead=none]; kd [id=\"kd-data\"]; stage [id=\"kd-stage\"] }",
                  "full support: 6 nodes, 4 edges", "#a", "a → sends to (1) b — linked with (1) d"),
    "lines.dot": ("digraph { a [label=\"reader.py,\\nwriter.py\"]; b [label=\"server.py\\nMCP tools\"]; a -> b }",
                  "full support: 2 nodes, 1 edges", "#server.py", "server.py ← receives from (1) reader.py, writer.py"),
    "wrapped.puml": ("@startuml\n!include <C4/C4_Container>\nContainer(a, \"Customer notification orchestration "
                     "service\", \"Go\", \"Sends mail\")\nContainerDb(b, \"Outbox\", \"PostgreSQL\", \"Mail queue\")\n"
                     "Rel(a, b, \"Reads\")\n@enduml\n", "full support: 2 nodes, 1 edges", "#Outbox",
                     "Outbox ← receives from (1) Customer notification orchestration service"),
    "members.puml": ("@startuml\nskinparam classFontStyle bold\nskinparam classAttributeFontStyle bold\n"
                     "class Order {\nid: int\ntotal: int\n}\nclass Cart\nCart --> Order\n@enduml\n",
                     "full support: 2 nodes, 1 edges", "#Cart", "Cart → sends to (1) Order"),
    "record.dot": ("digraph { r [shape=record, label=\"{Name,|field a|field b}\"]; r -> x }",
                   "full support: 2 nodes, 1 edges", "#x", "x ← receives from (1) Name,"),
}


def viewer_of(name, content=None):
    source = artifact(name, content)
    return source.with_suffix(".html"), rendered(source, "--viewer", "--summary", f"Summary of {name}")


def marked(mark, what="> title"):
    return {"eval": f"[...document.querySelectorAll('#kd-canvas .{mark} {what}')].map((e) => e.textContent).sort()"}


def count(selector):
    return {"eval": f"document.querySelectorAll('{selector}').length"}


def check_viewer_reports_support_level_per_engine():
    for name, (level, nodes, edges) in LEVELS.items():
        page, output = viewer_of(name)
        expect(f"viewer: {page} ({level} support: {nodes} nodes, {edges} edges)" in output, f"{name}: {output}")
        text = self_contained(page)
        expect("<svg" in text and "<!--" not in text and "<?" not in text, f"{name}: the inline SVG is not clean")
        shown, listed, side, width = browse(
            page, {"eval": "document.getElementById('kd-level').textContent"}, count("#kd-nodes button"),
            {"eval": "getComputedStyle(document.getElementById('kd-side')).display === 'none'"},
            {"eval": "document.querySelector('#kd-canvas svg').getBoundingClientRect().width"})
        expect(shown == f"{level} · {nodes} nodes · {edges} edges" and listed == nodes, f"{name}: page says {shown}")
        expect(side == (nodes == 0) and width > 100, f"{name}: sidebar hidden={side}, diagram {width} px wide")


def check_viewer_selection_highlights_dims_and_resets():
    page, _ = viewer_of("dependency-graph.dot")
    selected, out, incoming, dimmed, opacity, display, animation, detail, after = browse(
        page, {"clickOn": "#kd-canvas #node3"},
        marked("kd-sel"), marked("kd-out"), marked("kd-in"), marked("kd-dim"),
        {"eval": "getComputedStyle(document.querySelector('#kd-canvas .kd-dim')).opacity"},
        {"eval": "getComputedStyle(document.querySelector('#kd-canvas .kd-dim')).display"},
        {"eval": "getComputedStyle(document.querySelector('#kd-canvas path.kd-flow')).animationName"},
        {"eval": "document.getElementById('kd-detail').innerText"},
        {"click": [270, 400]}, count("#kd-canvas .kd-sel, #kd-canvas .kd-dim, #kd-canvas .kd-on"))
    expect(selected == ["orders"], f"clicked orders, selected {selected}")
    expect(out == ["orders->db", "orders->pricing"] and incoming == ["cli->orders", "server->orders"],
           f"connected edges: out {out}, in {incoming}")
    expect(dimmed == ["http", "inventory", "inventory->db", "pricing->http", "server->inventory"], f"dimmed: {dimmed}")
    expect(0 < float(opacity) < 0.5 and display != "none", f"dimmed parts must stay visible: {opacity} {display}")
    expect(animation == "kd-flow", f"no flow animation on connected edges: {animation}")
    expect("sends to (2)" in detail and "receives from (2)" in detail and "pricing" in detail, f"detail: {detail}")
    expect(after == 0, "a click on empty space did not reset the selection")


def check_viewer_flow_direction_follows_the_arrowheads():
    page, output = viewer_of("directions.dot", DIRECTIONS)
    expect("6 nodes, 4 edges" in output, f"directions: {output}")
    out, incoming, linked, reverse, detail = browse(
        page, marked("kd-out"), marked("kd-in"), marked("kd-link"), REVERSED, DETAIL, fragment="#c")
    expect((out, incoming, linked) == (["b->c"], [], ["c->d"]), f"edges of c: out {out}, in {incoming}, plain {linked}")
    expect(reverse == ["b->c"] and "sends to (1)" in detail and "linked with (1)" in detail, f"{reverse} {detail}")
    page, _ = viewer_of("back.puml", "@startuml\ncomponent a\ncomponent b\ncomponent c\na <-- b\nb -- c\n@enduml\n")
    detail = browse(page, DETAIL, fragment="#a")[0]
    expect("receives from (1)" in detail and "sends to" not in detail, f"PlantUML reversed arrow: {detail}")
    page, _ = viewer_of("sequence.puml")
    selected, out, incoming, sending = browse(
        page, count("#kd-canvas .kd-sel"), count("#kd-canvas .kd-out"), count("#kd-canvas .kd-in"),
        marked("kd-out", "text"), fragment="#Order%20API")
    expect((selected, out, incoming) == (2, 3, 2), f"sequence participant: {selected} parts, {out} out, {incoming} in")
    expect(sending == ["201 Created", "Insert order", "OrderPlaced"], f"messages sent by Order API: {sending}")
    page, _ = viewer_of("flow.mmd")
    out, incoming = browse(page, count("#kd-canvas .kd-out"), count("#kd-canvas .kd-in"), fragment="#Tests%20pass%3F")
    expect((out, incoming) == (2, 1), f"Mermaid decision node: {out} out, {incoming} in")
    page, _ = viewer_of("messages.puml", MESSAGES)
    wrong = browse(page, {"eval": ARROWS}, fragment="#A")[0]
    expect(wrong == [False] * 4, f"sequence messages animated against their arrowhead: {wrong}")


def check_viewer_reads_special_shapes_of_each_engine():
    for name, (content, level, fragment, wanted) in SHAPES.items():
        page, output = viewer_of(name, content)
        detail = browse(page, DETAIL, fragment=fragment)[0]
        expect(level in output and detail == wanted, f"{name}: {output.splitlines()[2:3]} / {detail}")
    listed, selected = browse(TMP / "diagrams" / "ids" / "ids.html", count("#kd-nodes button"),
                              count("#kd-canvas .kd-sel"), fragment="#%E0%A4%A")
    expect((listed, selected) == (7, 0), f"a malformed link fragment broke the viewer: {listed} listed, {selected}")


def check_viewer_handles_narrow_windows_wide_diagrams_and_focus():
    page, _ = viewer_of("chain.dot", CHAIN)
    side, fits, map_height, focused = browse(
        page, {"size": [600, 700]}, {"eval": "getComputedStyle(document.getElementById('kd-side')).display"},
        {"size": [1280, 800]}, {"key": "0"},
        {"eval": "document.getElementById('kd-canvas').getBoundingClientRect().width <= "
                 "document.getElementById('kd-stage').clientWidth"},
        {"eval": "document.getElementById('kd-minimap').getBoundingClientRect().height"},
        {"clickOn": "#kd-nodes li:nth-child(3) button"},
        {"eval": "[document.activeElement.textContent, document.activeElement.getAttribute('aria-pressed')]"})
    expect(side != "none", "the node list is not reachable in a narrow window")
    expect(fits and map_height >= 24, f"wide diagram: fits={fits}, minimap {map_height} px high")
    expect(focused == ["step10", "true"], f"focus after choosing a node from the list: {focused}")


def check_viewer_pan_zoom_with_mouse_buttons_keys_and_minimap():
    page, _ = viewer_of("dependency-graph.dot")
    names = "fit wheel key0 key1 plus minus left down drag in out full fitted map".split()
    steps = [{"wheel": [700, 400, -300]}, {"key": "0"}, {"key": "1"}, {"key": "+"}, {"key": "-"}, {"key": "ArrowLeft"},
             {"key": "ArrowDown"}, {"drag": [600, 200, 700, 280]}, {"clickOn": "#kd-in"}, {"clickOn": "#kd-out"},
             {"clickOn": "#kd-actual"}, {"clickOn": "#kd-fit"}, {"click": [1200, 730]}]
    script = [{"eval": VIEW}] + [part for step in steps for part in (step, {"eval": VIEW})]
    *views, label, loaded, frame, selection = browse(
        page, *script, {"eval": "document.getElementById('kd-zoom').textContent"},
        {"eval": "((map) => map.decode().then(() => map.naturalWidth))(document.getElementById('kd-map'))"},
        {"eval": "document.getElementById('kd-window').getBoundingClientRect().width"}, count("#kd-canvas .kd-sel"))
    view = dict(zip(names, views))
    expect(view["fit"][2] > 1 and view["wheel"][2] > view["fit"][2], f"wheel zoom: {view['fit']} -> {view['wheel']}")
    expect(view["key0"] == view["fit"] and view["key1"][2] == 1, f"keys 0 and 1: {view['key0']} {view['key1']}")
    expect(view["plus"][2] == 1.25 and view["minus"][2] == 1, f"keys + and -: {view['plus']} {view['minus']}")
    expect(view["left"][0] == view["minus"][0] + 60 and view["down"][1] == view["left"][1] - 60, "arrow keys")
    expect([view["drag"][i] - view["down"][i] for i in (0, 1)] == [100, 80], f"drag: {view['down']} -> {view['drag']}")
    expect(view["in"][2] == 1.25 and view["out"][2] == 1, f"zoom buttons: {view['in']} {view['out']}")
    expect(view["full"][2] == 1 and view["fitted"] == view["fit"], f"100% and fit: {view['full']} {view['fitted']}")
    expect(view["map"][:2] != view["fitted"][:2] and view["map"][2] == view["fitted"][2], f"minimap: {view['map']}")
    expect(label == f"{round(view['map'][2] * 100)}%" and loaded > 0 and frame > 4, f"{label}, {loaded}, {frame}")
    expect(selection == 0, "panning or the minimap changed the selection")


def check_viewer_search_theme_copy_and_deep_link():
    page, _ = viewer_of("dependency-graph.dot")
    link = json.loads(page.with_suffix(".diagram.json").read_text())["link"]
    canvas = "getComputedStyle(document.getElementById('kd-canvas')).filter"
    focus, found, picked, cleared, first, theme, second, copied = browse(
        page, {"key": "/"}, {"eval": "document.activeElement.id"}, {"type": "PRI"},
        {"eval": "document.getElementById('kd-nodes').innerText.trim()"},
        {"clickOn": "#kd-nodes button"}, marked("kd-sel"), {"key": "Escape"}, count("#kd-canvas .kd-sel"),
        {"eval": canvas}, {"clickOn": "#kd-theme"}, {"eval": "document.documentElement.dataset.theme"},
        {"eval": canvas},
        {"clickOn": "#kd-copy"}, {"eval": "navigator.clipboard.readText()"})
    expect(focus == "kd-search" and found == "pricing", f"search: focus {focus}, list {found}")
    expect(picked == ["pricing"] and cleared == 0, f"list selection {picked}, after Escape {cleared}")
    expect(sorted(["invert" in first, "invert" in second]) == [False, True] and theme in ("dark", "light"), "theme")
    expect(copied == link, f"copied {copied}")
    pressed = {"eval": "document.querySelector('#kd-nodes [aria-pressed=true]').textContent"}
    selected, pressed = browse(page, marked("kd-sel"), pressed, fragment="#http%20client")
    expect(selected == ["http"] and pressed == "http client", f"deep link selected {selected} / {pressed}")


def check_viewer_is_refreshed_and_shown_in_the_gallery():
    page, _ = viewer_of("dependency-graph.dot")
    source = page.with_suffix(".dot")
    rendered(artifact("flow.mmd"), "--summary", "No viewer here", "--no-viewer")
    source.write_text(source.read_text().replace("cli -> orders;", "cli -> orders; cli -> brand_new_node;"))
    output = rendered(source)
    expect("8 nodes, 8 edges" in output and "brand_new_node" in page.read_text(), f"viewer not refreshed: {output}")
    badges = "[...document.querySelectorAll('.card')].map((card) => card.innerText.includes('interactive'))"
    tags, links = browse(TMP / "diagrams" / "index.html", {"eval": badges},
                         {"eval": "[...document.links].map((a) => a.getAttribute('href'))"})
    expect(tags == [True, False], f"interactive badge per card: {tags}")
    expect(links.count("dependency-graph/dependency-graph.html") == 2 and "flow/flow.html" not in links, f"{links}")
    write(page.with_suffix(".diagram.json"), "{}")
    expect("viewer:" in rendered(source), "a viewer was not refreshed after its metadata was lost")
    page.write_text("<p>my own page</p>")
    result = run(RENDER + [str(source), "--viewer"])
    expect(result.returncode == 1 and "not a viewer" in result.stderr, f"foreign page: {result.stderr}")
    output = rendered(source)
    expect("viewer:" not in output and page.read_text() == "<p>my own page</p>", "foreign page overwritten")
    expect("is not a viewer made by this tool" in output, f"no note about the foreign page:\n{output}")
    page.unlink()
    expect("viewer:" in rendered(source) and page.exists(), "a deleted viewer of a graph diagram did not come back")
    removed = rendered(source, "--no-viewer")
    expect("viewer:" not in removed and f"removed: {page}" in removed and not page.exists(), "--no-viewer kept it")
    quoted = '<h1>notes</h1><script>var t=\'<meta name="generator" content="kroki-diagrams viewer">\'</script>\n'
    page.write_text(quoted)
    kept = rendered(source, "--no-viewer")
    expect("removed:" not in kept and page.read_text() == quoted, f"a foreign page was deleted:\n{kept}")
    expect(json.loads(page.with_suffix(".diagram.json").read_text())["viewer"] is None, "stale viewer in metadata")


def check_viewer_is_built_by_default_for_graph_diagrams_only():
    pair = artifact("pair.dot", "digraph { a -> b }")
    page = pair.with_suffix(".html")
    output = rendered(pair)
    expect(f"viewer: {page} (full support: 2 nodes, 1 edges)" in output and page.exists(), f"no viewer:\n{output}")
    expect(json.loads(pair.with_suffix(".diagram.json").read_text())["viewer"] == page.name, "viewer not in metadata")
    for name in ("timeline.mmd", "long-seq.mmd"):
        source = artifact(name, LONG_KINDS[name][0] if name in LONG_KINDS else None)
        output = rendered(source)
        expect("viewer:" not in output and not source.with_suffix(".html").exists(), f"{name} got a viewer:\n{output}")
        forced = rendered(source, "--viewer")
        expect("(basic support: 0 nodes, 0 edges)" in forced, f"{name}: --viewer did not force it:\n{forced}")
        expect("viewer:" in rendered(source), f"{name}: a forced viewer was not refreshed")
    both = render(pair, "--viewer", "--no-viewer")
    expect(both.returncode == 1 and "not allowed with" in both.stderr, f"--viewer with --no-viewer: {both.stderr}")


FENCES = {"plantuml": "plantuml", "dot": "graphviz", "mermaid": "mermaid", "erd": "erd"}
DOCS = [SKILL / "SKILL.md", *sorted((SKILL / "references").glob("*.md"))]


def check_skill_frontmatter_and_links():
    text = (SKILL / "SKILL.md").read_text()
    front = re.match(r"---\n(.*?)\n---\n", text, re.DOTALL)
    expect(front, "SKILL.md has no frontmatter")
    fields = dict(line.split(": ", 1) for line in front.group(1).splitlines())
    expect(set(fields) == {"name", "description"}, f"frontmatter fields: {sorted(fields)}")
    expect(fields["name"] == SKILL.name == "kroki-diagrams", "the skill name must equal its folder name")
    expect(100 < len(fields["description"]) <= 1024, f"description has {len(fields['description'])} characters")
    expect(len(DOCS) >= 6, f"only {len(DOCS)} instruction files")
    for doc in DOCS:
        body = doc.read_text()
        links = re.findall(r"\]\((?!https?:)([^)#]+)", body)
        for target in links + re.findall(r"`((?:templates|scripts)/[\w.-]+)`", body):
            base = SKILL if target.startswith(("templates/", "scripts/")) else doc.parent
            expect((base / target).is_file(), f"{doc.name} points at a missing file: {target}")
    helps = set(re.findall(r"--[a-z][a-z-]+", run(RENDER + ["--help"]).stdout))
    for flag in set(re.findall(r"(?<![\w-])--[a-z][a-z-]+", "".join(doc.read_text() for doc in DOCS))):
        expect(flag in helps, f"the instructions mention {flag}, which the tools do not have")


def check_skill_examples_render():
    seen = 0
    for doc in DOCS:
        for language, body in re.findall(r"```(\w*)\n(.*?)```", doc.read_text(), re.DOTALL):
            expect(language in FENCES or language in ("bash", "text"), f"{doc.name}: unchecked fence '{language}'")
            if language in FENCES:
                seen += 1
                end = {"graphviz": ".dot", "mermaid": ".mmd", "erd": ".erd"}.get(FENCES[language], ".puml")
                source = artifact(f"example-{seen}{end}", body, TMP / "examples" / f"example-{seen}")
                output = rendered(source, "--no-gallery")
                expect("layout: ok" in output, f"example {seen} in {doc.name} has a layout problem:\n{output}")
    expect(seen >= 10, f"only {seen} examples found in the instructions")


PLUGIN = ROOT / "plugins" / "kroki-diagrams"
AGENT_PLUGINS = "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json"
MARKETPLACE = "kroki-diagrams-marketplace"
INSTALL = f"kroki-diagrams@{MARKETPLACE}"
HARNESSES = {
    "### Claude Code": ["claude plugin marketplace add", f"claude plugin install {INSTALL}"],
    "### omp": ["omp plugin marketplace add", f"omp plugin install {INSTALL}"],
    "### pi": ["~/.pi/agent/skills/kroki-diagrams", "pi --skill"],
    "### Antigravity CLI (`agy`)": [
        "agy plugin validate", "agy plugin install", "~/.gemini/config/plugins/kroki-diagrams",
    ],
}


def check_packaging_has_one_skill_copy_and_valid_manifests():
    tracked = run(["git", "ls-files", "-co", "--exclude-standard"]).stdout.splitlines()
    skills = [name for name in tracked if name.endswith("SKILL.md")]
    expect(skills == [str((SKILL / "SKILL.md").relative_to(ROOT))], f"skill copies in the repository: {skills}")
    catalog = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text())
    entry = catalog["plugins"][0]
    expect(catalog["name"] == MARKETPLACE and catalog["owner"]["name"], f"marketplace name: {catalog['name']}")
    expect(entry["name"] == "kroki-diagrams", f"plugin name: {entry['name']}")
    expect((ROOT / entry["source"]).resolve() == PLUGIN, f"marketplace source: {entry['source']}")
    manifest = json.loads((PLUGIN / "plugin.json").read_text())
    known = {"$schema", "name", "version", "description"}
    expect(set(manifest) <= known, f"manifest keys outside the set both agy and Agent Plugins read: {sorted(manifest)}")
    expect(manifest.get("$schema") == AGENT_PLUGINS, f"not an Agent Plugins manifest: {manifest.get('$schema')}")
    version = manifest.get("version")
    expect(isinstance(version, str) and version and version == entry.get("version"), f"plugin version {version!r}")
    expect(manifest.get("name") == PLUGIN.name == SKILL.name, "plugin, folder and skill names differ")
    expect(PLUGIN.parent.name == "plugins" and SKILL.parent == PLUGIN / "skills", "agy plugin layout")
    expect(not (PLUGIN / "hooks").exists() and not (PLUGIN / ".claude-plugin").exists(), "second manifest or hooks")
    expect("MIT License" in (ROOT / "LICENSE").read_text(), "LICENSE is not MIT")


def check_readme_documents_every_harness():
    readme = (ROOT / "README.md").read_text()
    parts = re.split(r"^(### .+)$", readme, flags=re.MULTILINE)
    sections = dict(zip(parts[1::2], parts[2::2]))
    for heading, commands in HARNESSES.items():
        expect(heading in sections, f"README has no section '{heading}'")
        missing = [command for command in commands if command not in sections[heading]]
        expect("```bash" in sections[heading] and not missing, f"README '{heading}' lacks {missing or 'commands'}")
    for path in set(re.findall(r"(?<![\w/~.-])((?:plugins|tools|docs|\.claude-plugin)/[\w./-]+\w)", readme)):
        example = path.startswith(("docs/diagrams", "docs/migration"))
        expect(example or (ROOT / path).exists(), f"README names a missing path: {path}")
    helps = set(re.findall(r"--[a-z][a-z-]+", run(RENDER + ["--help"]).stdout))
    flags = set(re.findall(r"`(--[a-z][a-z-]+)`", readme))
    expect(flags and flags <= helps, f"README names flags the tool does not have: {flags - helps}")


def check_claude_code_validates_and_installs_the_plugin():
    env = {**os.environ, "CLAUDE_CONFIG_DIR": str(TMP / "claude-config")}
    steps = [["plugin", "validate", str(ROOT)], ["plugin", "validate", str(PLUGIN)],
             ["plugin", "marketplace", "add", str(ROOT)], ["plugin", "install", INSTALL],
             ["plugin", "details", "kroki-diagrams"]]
    for step in steps:
        result = run(["claude", *step], env=env, timeout=120)
        expect(result.returncode == 0, f"claude {' '.join(step)} failed:\n{result.stdout}{result.stderr}")
    expect(re.search(r"Skills \(1\)\s+kroki-diagrams", result.stdout), f"no skill installed:\n{result.stdout}")


def check_skill_runs_from_a_linked_install_in_another_project():
    home, project = TMP / "home", TMP / "project"
    shutil.copytree(PLUGIN, home / "clone" / "plugins" / "kroki-diagrams")
    (home / ".agents" / "skills").mkdir(parents=True)
    linked = home / ".agents" / "skills" / "kroki-diagrams"
    linked.symlink_to(home / "clone" / "plugins" / "kroki-diagrams" / "skills" / "kroki-diagrams")
    source = write(project / "docs" / "diagrams" / "flow" / "flow.mmd", (linked / "templates" / "flow.mmd").read_text())
    command = [sys.executable, str(linked / "scripts" / "render.py"), "docs/diagrams/flow/flow.mmd", "--viewer"]
    result = run(command, cwd=project, env={**os.environ, "HOME": str(home)})
    expect(result.returncode == 0, f"render from a linked install failed:\n{result.stderr}")
    made = sorted(path.name for path in source.parent.iterdir())
    expect(made == ["flow.diagram.json", "flow.html", "flow.mmd", "flow.png", "flow.svg"], f"outputs: {made}")
    expect("gallery: docs/diagrams/index.html" in result.stdout, f"gallery line: {result.stdout}")
    self_contained(source.with_suffix(".html"))
    self_contained(project / "docs" / "diagrams" / "index.html")


def follow_parent():
    parent = multiprocessing.parent_process()
    threading.Thread(target=lambda: (parent.join(), os._exit(1)), daemon=True).start()


def perform(name):
    global TMP
    TMP = SCRATCH / name
    TMP.mkdir(parents=True)
    try:
        globals()[name]()
    except KeyboardInterrupt:
        os._exit(130)
    except Exception as error:
        return f"FAIL {name}: {str(error) or type(error).__name__}"
    return f"PASS {name}"


def main():
    missing = [tool for tool in ("node", os.environ.get("CHROME_BIN") or "chromium") if not shutil.which(tool)]
    if missing:
        print(f"cannot run the checks, not found: {', '.join(missing)}. Install node 22 or newer and chromium, or set "
              "CHROME_BIN to the path of a Chromium-based browser", file=sys.stderr)
        return 1
    checks = [name for name in globals() if name.startswith("check_")]
    shutil.rmtree(SCRATCH, ignore_errors=True)
    failed = 0
    with ProcessPoolExecutor(WORKERS, initializer=follow_parent) as pool:
        for line in pool.map(perform, checks):
            failed += line.startswith("FAIL")
            print(line, flush=True)
    shutil.rmtree(SCRATCH, ignore_errors=True)
    print(f"{len(checks) - failed}/{len(checks)} checks passed against {KROKI}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
