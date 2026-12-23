# Architecture

This file is the only documentation of the code (CLAUDE.md rule 3). Source files carry no comments.

## Development tooling

| Path | Role |
|---|---|
| `tools/lint.py` | The single lint entry point. Runs `ruff check --ignore-noqa`, `eslint --no-inline-config` and the no-comments check. Exit 0 when clean, exit 2 otherwise; every diagnostic goes to stderr, because that is the stream Claude Code feeds back to the agent. Without arguments it checks every tracked and untracked (not ignored) file; with paths it checks only those files. |
| `ruff.toml` | Python rules: `C901` (max complexity 8), `PLR0911`, `PLR0912`, `PLR0915`, plus `E`, `F`, `W`, `B`. |
| `eslint.config.mjs` | Flat config without imports. `complexity` 8, `max-depth` 3, basic correctness rules, and a local rule `local/no-comments` that reports every JavaScript comment. `.js` files are browser scripts, `.mjs` files are modules. |
| `.githooks/pre-commit` | Symlink to `tools/lint.py`. When the tool is started under the name `pre-commit` it exports the git index to a temporary folder (`git checkout-index`) and lints that, so the check covers exactly the staged content: an unstaged fix does not hide a staged violation, and unrelated untracked files do not block a commit. Activate once per clone with `git config core.hooksPath .githooks`. |
| `.claude/settings.json` | Claude Code `PostToolUse` hook on file edits. Runs `tools/lint.py` on the working tree; exit 2 feeds the errors back to the agent. |
| `tools/browser.mjs` | Drives headless Chromium through the DevTools protocol (Node 22 built-in `WebSocket`, no packages): opens a page, performs real clicks, typing, wheel and key input, and prints the results of `eval` steps as JSON. Only the e2e script uses it. `CHROME_BIN` selects the browser. It closes Chromium and removes its temporary profile on every path, and fails after 60 seconds or when Chromium exits early, so a broken page cannot hang the e2e script. |
| `e2e.py` | The e2e script. Runs the real tools against the Kroki server at `KROKI_URL` and checks real output. Every function named `check_*` is one check. Four checks run at a time, each in its own process with its own scratch folder `.e2e-tmp/<check name>/` (ignored by git), so a check must not write anywhere else in the repository and must not depend on another check. The results are printed in the order of the file. With the local Kroki server, eight at a time was hardly faster than four. Exit 0 when all checks pass, 1 otherwise. When `node` or the browser is missing, the script stops with one message before any check runs. The git hook is checked with real commits in a scratch clone. |

### No-comments check

- Python (`.py`, or no suffix and a python shebang): `tokenize` finds comment tokens; `ast` finds docstrings and every other bare string statement, because a string statement is a comment in disguise. A shebang on line 1 is allowed.
- JavaScript (`.js`, `.mjs`): the `local/no-comments` ESLint rule, so strings and regular expressions never cause false positives.
- CSS: a per-line search for `/*` after quoted strings are blanked.
- HTML: a per-line search for `<!--`, and for a `<script>` or `<style>` element that holds anything but a `{{placeholder}}`. Inline code would escape the linters, and the product keeps JavaScript and CSS in their own files anyway.
- Languages without a linter here (`.sh`, `.bash`, `.zsh`, `.cjs`, `.jsx`, `.ts`, `.tsx`, `.htm`, `.pyi`, `.scss`, `.less`, or a non-python shebang) are rejected outright. Rule 2 requires a complexity linter for every language, and only `ruff` and `eslint` are available.
- `harness-docs/` and `docs/changes/` are excluded: the first is third-party documentation, the second is generated output.

## The skill

One copy of the skill lives in `plugins/kroki-diagrams/skills/kroki-diagrams/`. Everything in it runs with the Python 3 standard library only (3.9 or newer), because the folder is copied into harness directories and must work there without an install step.

| Path (inside the skill) | Role |
|---|---|
| `SKILL.md` | The skill instructions an agent loads: scope, the eight-step workflow (read, choose artifact then engine, choose location, write, render, look and fix, viewer, report). Frontmatter has only `name` and `description`, the two fields every supported harness reads. It names the skill folder `SKILL_DIR` and never assumes an install path. |
| `references/*.md` | Loaded on demand from links in `SKILL.md`: artifact selection, evidence (what proves an edge in a diagram of code, the check of every edge before the report, the audit of an existing diagram), readability rules and the fix for each layout warning, and one file per engine (`plantuml`, `c4`, `graphviz`, `mermaid`, `erd`) with the shared style block, layout levers and common Kroki errors. |
| `scripts/render.py` | The render tool (CLI). Reads a source file, renders SVG and PNG through Kroki, writes the outputs and the metadata next to the source, prints the report. |
| `scripts/model.py` | What the tools know about a rendered SVG: parse it, measure it (pixel size and diagram kind), judge the layout, and extract the graph (nodes, edges, direction) per engine. |
| `scripts/viewer.py` | Builds the interactive viewer page from the extracted graph: a cleaned inline SVG and the page data. |
| `scripts/gallery.py` | The gallery tool (CLI and library). Collects the metadata of every artifact folder and writes the gallery page. |
| `scripts/page.py` | Builds one self-contained HTML page from a template in `assets/`: it puts the CSS, the JavaScript and a JSON data block inline. `page.owns` tells whether an existing file is a page this tool made: the generator marker must be one of the first eight lines, where the templates put it. |
| `assets/base.css`, `assets/base.js` | Shared by all generated pages: color tokens for the light and dark theme, buttons, the toolbar, the toast; the `kd` helper object (page data, theme toggle, local storage, copy to clipboard, element builder). |
| `assets/gallery.html`, `.css`, `.js` | The gallery page: template, layout, behavior. |
| `assets/viewer.html`, `.css`, `.js` | The viewer page: template, layout and highlight styles, behavior. |
| `templates/` | One starter source per artifact type, all in the same visual style (palette, font, rounded boxes). The skill instructions point agents at them; the e2e script renders them. |

### Render flow

1. Input checks (exit 1): usage errors, a missing or empty source, a source that has the extension of an output file (`.svg`, `.png`, `.html`, `.json`), an engine name that is not `[a-z0-9]+`, and a `<name>.diagram.json` that belongs to another source with the same stem.
2. Engine: `--engine`, else from the file extension (`.puml`, `.dot`/`.gv`, `.mmd`, `.erd`); a PlantUML source with an `!include` of the C4 library (`<C4/...>` or a `C4_*.puml` file or URL) becomes `c4plantuml`.
3. `POST $KROKI_URL/<engine>/svg` and `/png` with the source as the body. `KROKI_URL` defaults to `https://kroki.io`.
4. Nothing is written until both answers are known to be good. An HTTP error ends with exit 2 and Kroki's message; so does a 200 answer that is not an SVG (Graphviz answers 200 with an empty body for some broken sources) or not a PNG. A connection failure, a malformed HTTP answer or an unusable `KROKI_URL` ends with exit 3. The only tolerated PNG failure is Kroki's "Unsupported output format" (for example `d2`): the PNG is reported as not available and a stale one is removed.
5. Outputs next to the source: `<name>.svg`, `<name>.png`, `<name>.diagram.json`.
6. The shareable link is always `https://kroki.io/<engine>/svg/<payload>` (payload: zlib deflate, then URL-safe base64), also when another server rendered, so it opens in any browser. Kroki refuses GET URLs over 4096 characters; the tool says so when a link is longer.

### Fonts in the SVG

PlantUML, Structurizr and the blockdiag family write a `textLength` on measured text (PlantUML skips single characters), measured with the fonts of the Kroki server. A browser with another font fills the difference with space between the letters. `render.py` therefore adds `lengthAdjust="spacingAndGlyphs"`, which scales the letters instead: the spacing is even, and every label keeps the width its box was laid out for. Removing `textLength` was rejected, because labels then sit off-center in their boxes. This is the only change the tool makes to the SVG file; the PNG and the link payload are untouched.

Mermaid drops a `themeVariables` value that contains a hyphen, so `fontFamily: "…, sans-serif"` there leaves the diagram without a font and the browser uses serif. The templates set `fontFamily` at the top level of the init block. When the root style rule of a Mermaid SVG starts with `font-size` instead of `font-family`, the font was dropped and the tool prints a layout warning.

### Metadata (`<name>.diagram.json`)

`title`, `engine`, `summary`, `link`, `kind`, `width`, `height`, `source`, `svg`, `png`, `viewer`. File names are relative to the artifact folder. Title and summary are kept from the previous render when the flags are not given, so a re-render after a layout fix needs no retyping; a previous file that is not a JSON object with string values is ignored. The file contains no timestamp, so an unchanged diagram produces no git diff.

### Layout check

`model.measure` reads the pixel size from `width`/`height` (absolute units converted to px) or from the `viewBox`, and the diagram kind from `data-diagram-type` (PlantUML) or `aria-roledescription` (Mermaid); engines whose SVG carries no kind get it from the engine name (`seqdiag` is a sequence diagram). `model.layout_problems` reports: wider than 1600 px, taller than 2000 px, or an aspect ratio above 3:1 when the long side is over 1000 px. Kinds that are long by nature are exempt on their long axis and from the ratio rule: `sequence` (tall), `gantt`, `timeline`, `timing`, `chronology`, `journey`, `gitgraph` (wide). Warnings do not change the exit code; they tell the agent what to change.

`render.py` extracts the graph (`model.analyze`, see Interactive viewer) on every render, also without a viewer, and `model.graph_problems` counts it: more nodes than the limit (25; 12 for ER diagrams, whose kind is `er`); at least 15 edges and more than 1.5 edges per node; a node with more than 7 edges (the first three such hubs by name, then a count). Sequence diagrams have their own limits instead: more than 8 participants or more than 30 messages. Wide kinds and diagrams where no node is found get no count warning. These are the "split above" values in `references/readability.md` for detail diagrams, ER diagrams, sequence diagrams, and edges per node. The overview limit (15) depends on the purpose of the diagram, which the tool cannot know, so it stays a rule in the prose.

When none of these count warnings fires, `model.crossings` counts the pairs of edges that cross, and more than 9 give a warning. It samples each cubic Bézier curve of an edge into short lines and tests them pairwise. A line that ends exactly on another one counts on one side only, because Graphviz often sends two edges through the same joint, and the points are rounded, so that two edges on one straight line do not cross by a rounding error; two edges that share a node are never a pair. The order matters: too many edges or a hub is the cause and the crossings are the effect, and the earlier limits keep the number of pairs small. Only a path of one `M` and any number of `C` commands is read, which is what Graphviz and PlantUML write (PlantUML repeats the `C`); Mermaid paths have other commands, so Mermaid gets no crossing warning, and neither do PlantUML `handwritten` and Graphviz `style=tapered` edges. The limit was measured: three nodes that each connect to three others always cross 9 times and are still easy to read; the diagrams and templates of this repository have at most 1 crossing, random graphs of up to 20 nodes and 28 edges without groups at most 5, and the same graphs with groups that cut across the flow up to 37. Edges through nodes and labels on nodes were tried too and left out, because Graphviz routes around nodes and the checks never found one.

### Generated pages

A generated page is one HTML file with no external resource. `page.build(name, title, data, **slots)` reads `assets/<name>.html` and fills its `{{placeholders}}` in a single pass: `css` (`base.css` + `<name>.css`), `js` (`base.js` + `<name>.js`), `data` (JSON inside a `<script type="application/json">`, with every `<` written as `\u003c`, so no metadata text can open a comment or close the script element), `title` (HTML-escaped) and any extra slot. The page scripts read the data through `kd.data` and build the DOM with `textContent`, so metadata can never inject markup.

Theme: `base.js` sets `data-theme` on `<html>` from local storage, else from the system preference; the CSS tokens switch on that attribute. A rendered diagram keeps its own colors, so in the dark theme every element with class `diagram` gets an invert-and-rotate-hue filter: the white background becomes dark and the hues stay. The surface behind a diagram has class `paper`: white in the light theme and the inverted white in the dark theme, so the filter never touches borders. The theme is stored only when the user clicks the toggle; until then the page follows the system preference. Stored values are validated against the allowed ones.

### Gallery

`gallery.build(folder)` reads every `<folder>/*/*.diagram.json`, drops entries whose SVG is missing or whose metadata is unreadable, and writes `<folder>/index.html`. The page shows one card per diagram (SVG preview, title, engine, summary, links to SVG, source and viewer, copy-link button), a search box, engine filter chips with counts, a grid and a list view, the theme toggle, and an empty state that explains how to render the first diagram. Previews and links are relative, percent-encoded paths to the files in the artifact folders. Only the file name of each metadata path is used, so a metadata file cannot make the page link outside its own folder. A source link or a copy button appears only when there is something to link or copy.

When the user returns with the Back button, the browser puts the typed search text back after the page has drawn itself. The gallery and the node search of the viewer therefore read their search box again on `pageshow`, so the text and the results always agree. When the browser restores the whole page from its back/forward cache (`event.persisted`), nothing is drawn again, because a redraw would replace the focused button and a keyboard user would lose their place.

If `<folder>/index.html` exists and does not carry the gallery's generator marker in its first lines (`page.owns`), it belongs to someone else: the gallery goes to `<folder>/diagram-gallery.html` instead, and if that file is foreign too the tool fails instead of overwriting. The gallery folder is the parent of the folder the source path names; symlinks are not resolved, so the gallery lands where the outputs land. A gallery that cannot be written ends the render with exit 1 and a message that says the diagram itself was rendered. `render.py` calls `gallery.build` for the folder above the artifact folder after every successful render, unless `--no-gallery` is given.

### Interactive viewer

A render writes `<name>.html` when the extracted graph has level `full` (nodes and edges), when `--viewer` is given, or when the file already exists and is a viewer this tool made (`page.owns`), so a viewer never shows an older picture than the SVG, also when the metadata was lost. `--no-viewer` skips the viewer for that render, deletes a viewer this tool made, and prints `removed: <path> (--no-viewer)`; the next render without the flag builds it again. `--viewer` and `--no-viewer` exclude each other. Any other `<name>.html` belongs to someone else: `--viewer` then fails with exit 1, and any other render leaves the file alone and prints a note when the diagram would have got a viewer. The tool prints `viewer: <path> (<level> support: N nodes, M edges)`.

**Graph extraction (Python, `model.analyze`).** The SVG is only read, never rewritten: the result refers to SVG elements by their existing `id`. Output: `nodes` (label, element ids), `edges` (element id, `from` and `to` as node indexes, `directed`), and `level`.

| Engine | Nodes | Edges and direction |
|---|---|---|
| `plantuml`, `c4plantuml` | `g.entity`, the state markers `g.start_entity` and `g.end_entity`; in sequence diagrams `g.participant` (head and tail share one `data-entity-uid`). Notes (`data-qualified-name` `GMN<n>`) are not nodes, and their connectors are not edges. A link end without any SVG element (a fork or join bar, the point of an association class) becomes a node `junction <n>` without elements. | `g.link` and `g.message` with `data-entity-1/2`. A message runs from 1 to 2; a message with two arrowheads is undirected. A link gets its direction from the picture (see below); composition and aggregation links are undirected because their diamond is not an arrowhead. |
| `graphviz`, `erd`, any other engine | `g.node` with its `<title>` | `g.edge` with title `a->b` or `a--b` (ports are dropped). Direction comes from the picture. |
| `mermaid` | `g.node` with an id | elements with `data-edge`, except invisible links (class `edge-thickness-invisible`, written `~~~`); the ends are found by splitting `data-id` (`L_a_b_0`) at each `_` so that both halves name a node. When several splits fit, or none does (state diagrams use `edge0`), the ends of the drawn line (`data-points`) decide: the nearest node positions win. Directed when only `marker-end` is set. Sequence, Gantt and timeline diagrams have no such elements. |

Direction from the picture (`model.arrow_side`): a polygon or ellipse within 15 px of the end of the edge path is an arrowhead at the target, within 15 px of the start an arrowhead at the source (the edge is reversed). Heads on both sides or on none mean undirected. Shapes far from both ends, such as label boxes, are ignored. Names are never parsed out of path ids, so a node called `api-to-hub` is safe.

Containers (PlantUML `g.cluster`, Mermaid subgraphs) become nodes only when an edge ends at them. Labels are Mermaid's first `nodeLabel` (the name of a class, not its members), else the first text line of the node (all text elements that share the `y` of the first one), skipping stereotype lines (`«…»`). The name goes on with the next line when both lines are bold (PlantUML wraps a long C4 name) or when the line ends with a comma (a list of names), but only in the same font size and at normal line spacing (at most 1.3 times the font size), because a member or a column starts after a larger gap; any other second line is a subtitle, so a C4 box is listed as "Order API", a PlantUML `component "Hub" <<svc>>` as "Hub", and an ER table by its name. Levels: `full` (nodes and edges), `partial` (nodes only), `basic` (nothing found: pan and zoom only).

**Page (`viewer.js`).** The SVG is inline, with XML declaration, doctype, processing instructions and comments removed. The script resolves the element ids inside the SVG only, tags node elements with `data-kd-node`, and keeps one view state `{x, y, k}` that is applied as a CSS transform on the canvas.

- Pan and zoom: pointer drag, wheel (zooms at the pointer), buttons, keys (`+`, `-`, `0` fit, `1` 100%, arrows; ignored with Ctrl, Meta or Alt). A press that moves less than 4 px is a click; a cancelled pointer is neither. The smallest zoom is 5%, or the fit scale when a very large diagram needs less.
- Selection: click a node, or pick it in the searchable list, or open the page with `#<node label>` (a malformed fragment selects nothing). The node gets `kd-sel`; connected edges get `kd-on` plus `kd-out`, `kd-in` or `kd-link` (undirected); everything unrelated gets `kd-dim` (lower opacity, still visible). Click on empty space or `Esc` resets. Keyboard focus stays on the chosen list entry.
- Flow direction: on a directed connected edge the longest `path` or `line` of the group (the shaft, not an arrowhead stroke) gets `kd-flow`, a moving dash pattern. Dashes move along the drawing direction, so the script compares both ends of the shaft with the centers of the two nodes and adds `kd-rev` when it was drawn from target to source; PlantUML draws every sequence message left to right. The side panel lists "sends to", "receives from" and "linked with" neighbors as buttons.
- Minimap: an `<img>` of the serialized SVG with a frame for the visible region; click or drag moves the view. Each side is at least 24 px, with its own scale per axis, so a very long diagram still has a usable map.
- Below 720 px the node panel moves above the diagram instead of beside it.
- Theme toggle and copy-link come from `base.js`.

Page element ids start with `kd-`, and every page element comes before the inline SVG in the document, so an SVG element that happens to use the same id cannot take its place. Page styles reset `box-sizing` and `line-height` inside the SVG, because Mermaid labels are HTML inside `foreignObject` and would otherwise inherit page CSS. `[hidden]` is forced to `display: none`, because page styles that set `display` would otherwise show hidden parts.

## Packaging

There is one copy of the skill: `plugins/kroki-diagrams/skills/kroki-diagrams/`. Every harness reaches that folder; nothing is generated or duplicated.

| File | Harness | Role |
|---|---|---|
| `.claude-plugin/marketplace.json` | Claude Code, omp | Marketplace catalog at the repository root with one plugin entry whose `source` is `./plugins/kroki-diagrams`. The entry is the whole plugin manifest (there is no `.claude-plugin/plugin.json`); Claude Code finds `skills/` in the plugin folder by convention. omp reads the same catalog format. |
| `plugins/kroki-diagrams/plugin.json` | Antigravity (`agy`), omp | One manifest for two readers. It declares the Agent Plugins 1.0.0 `$schema`, so omp treats the folder as a portable Agent Plugins package and loads `skills/<name>/SKILL.md` through its `agent-plugins` provider. Without the schema, omp's `claude-plugins` provider also finds `skills/` by convention, but a user can disable that provider (`disabledProviders`) and then gets no skill; the schema makes the skill load either way. Antigravity reads the file as its native manifest, or as an Agent Plugins manifest when its `enable-agent-plugins-spec` flag is on (`agy plugin validate` says so and passes). The keys are the ones both formats accept with the same type: `$schema`, `name` (required by Agent Plugins), `version` (equal to the marketplace entry; without it Antigravity's marketplace does not list the plugin), `description`. Antigravity's `author` may be a string while Agent Plugins requires an object, so the manifest has none. The folder sits in a `plugins/` directory and has `skills/<name>/SKILL.md`, the documented native layout. Claude Code ignores this file. |
| `SKILL.md` frontmatter | pi, and the shared `~/.agents/skills/` folder | A plain Agent Skills folder: `name` equals the folder name, plus `description`. pi, omp and Antigravity find it in their skill folders; the README installs it there by symlink, or by copy where a harness does not follow links (only the Claude Code and omp documentation mention symlinks). |

The README gives the exact commands per harness. The tools find their own files relative to the script (`Path(__file__)`), so the skill runs from a plugin cache, a clone or a symlink, from any working directory.

## Decisions

- **No shell scripts.** The lint tool (which is also the git hook) and the e2e script are Python, so `ruff` covers them and only two linters are needed.
- **One lint entry point** for both hooks, so the Claude Code hook and the git hook can never disagree.
- **Python for the tools.** `python3` is present on macOS and Linux developer machines, the standard library covers HTTP, zlib, JSON and XML, and `ruff` gives the required complexity lint.
- **PNG comes from Kroki**, not from a local rasterizer: no third-party package may be required.
- **Metadata per source file** (`<name>.diagram.json`), not per folder, so a folder that holds two sources with different names still works. Two sources with the same stem would share their outputs; the tool refuses the second one.
- **Layout warnings never fail the run.** The render is valid; the warning is advice for the next iteration.
- **Gallery previews are the SVG files themselves**, referenced by relative path, not embedded copies. The page stays small and can never show a stale picture; it has no external dependency beyond the artifact folders it lists.
- **A real browser in the e2e script.** The generated pages are the product, so the checks click, type and read the clipboard in headless Chromium instead of inspecting HTML text.
- **Graph extraction in Python, interaction in JavaScript.** The render tool must report the support level and the counts, so the analysis cannot live only in the browser. Referring to elements by id avoids re-serializing the SVG, which would break Mermaid's embedded HTML.
- **Instructions are checked like code.** The e2e script renders every fenced diagram example in the skill instructions on the real Kroki server and fails on a layout warning, checks that every linked file exists and that every `--flag` the instructions mention is in the tools' `--help`. An instruction file that teaches a broken or unreadable example cannot be committed.
- **The report links, it does not print.** The agent checks every edge against the code, but keeps the list in its notes: the operator found the full source and a table of evidence in the conversation to be noise. The Kroki link stays out as well, because it holds the whole encoded source and is hundreds of characters long. The one exception is an audit the user asks for, where the table is the answer. This replaces the "Report" point of R1 in `SPEC.md`, which still asks for the source and the Kroki link in the report.
- **Marketplace entry instead of a Claude plugin manifest.** Antigravity knows `.claude-plugin/plugin.json` as the mark of a Claude Code extension that it imports by staging, and treats a folder with `plugin.json` as native. A folder with both would depend on undocumented precedence. With the manifest data in the marketplace entry, the plugin folder carries exactly one manifest, and Claude Code finds `skills/` by convention. The same root `plugin.json` declares the Agent Plugins schema, so omp loads the skill through its portable provider even when its legacy `claude-plugins` provider is disabled; the skill passes the strict Agent Skills frontmatter rules that provider applies.
- **No `package.json`.** pi could also load the skill as a package, but the supplied pi documentation gives no install command for that, so the README documents the skill-folder link, which it does describe.
- **The e2e script installs the plugin with the real `claude` CLI** in a throwaway `CLAUDE_CONFIG_DIR`, so the developer's own Claude Code configuration is never touched. `agy`, `pi` and `omp` cannot be run here; for them the script checks the manifest keys, the layout and a render through a symlinked install.
- **Selection by deep link** (`viewer.html#Node%20label`) costs a few lines and lets a reviewer, the gallery, or documentation point at one node.
