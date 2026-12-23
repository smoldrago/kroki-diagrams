<p>
  <img src="banner.jpg" alt="The words kroki-diagrams next to a flow diagram, both made of cut paper" width="1200">
</p>

# kroki-diagrams

An agent skill that turns code, documentation, or a description into clean, readable diagrams. The diagrams live in your repository as source text and are rendered through [Kroki](https://kroki.io/).

https://github.com/user-attachments/assets/672ae406-8be5-4567-829e-8a3146ee8e04

The skill gives a coding agent the whole diagram workflow, not only "render this text":

1. read the code or the request,
2. choose the artifact that answers it (sequence diagram, C4 container view, dependency graph, ER diagram, flowchart, Gantt chart, or a plain text tree),
3. choose the engine that fits (`plantuml`, `c4plantuml`, `graphviz`, `mermaid`, `erd`),
4. apply layout and style rules so the result is readable,
5. write the source into a sensible folder of the repository,
6. render it through Kroki, look at the result, and fix layout problems (the tool warns about size, shape, and diagrams with too many nodes or edges),
7. build an interactive HTML viewer for every graph diagram,
8. keep a gallery page of all diagrams up to date.

It works in Claude Code, pi, omp, and the Antigravity CLI (`agy`).

## What you get

| Part | Path | What it does |
|---|---|---|
| Skill instructions | `plugins/kroki-diagrams/skills/kroki-diagrams/SKILL.md`, `references/` | The workflow, the artifact and engine chooser, readability rules, per-engine guides |
| Render tool | `scripts/render.py` | Source file in; SVG, PNG preview, metadata, shareable `kroki.io` link, and layout and density warnings out |
| Interactive viewer | `render.py`, for every graph diagram | One self-contained HTML file: pan, zoom, node search, click-to-highlight with flow direction, minimap, dark and light theme |
| Gallery | `scripts/gallery.py`, updated by every render | One self-contained `index.html` per diagrams folder: previews, search, engine filter, grid and list view |
| Templates | `templates/` | A starter source per diagram type in one shared visual style |

## Requirements

- `python3` 3.9 or newer. Nothing to install: the tools use only the standard library.
- A Kroki server. The default is the public `https://kroki.io`, so there is nothing to set up.

  A local server is optional and recommended if you make many diagrams or work on private systems: it is faster, and the diagram text stays on your machine. It needs Docker and about 6 GB of disk space. From a clone of this repository:

  ```bash
  docker compose up -d
  export KROKI_URL=http://localhost:8010
  ```

  Put the `export` line in your shell profile to keep it. `compose.yaml` opens port 8010 to your machine only, and Docker starts the server again after a restart. `docker compose down` removes it.

- A browser, to open the generated viewer and gallery pages. They work from the file system, without a server and without network access.

## Install

There is one copy of the skill in this repository: `plugins/kroki-diagrams/skills/kroki-diagrams/`. Every method below installs that same folder.

### Upgrade from version 1

Version 2 is a rewrite. Diagram sources from version 1 still render, but the scripts, their options, and the output file names are different.

- **Claude Code:** the marketplace and plugin names are the same. Run `claude plugin marketplace update kroki-diagrams-marketplace`, then `claude plugin update kroki-diagrams@kroki-diagrams-marketplace`.
- **pi:** `install-pi.sh` is gone. Delete `~/.pi/agent/skills/kroki-diagrams`, then follow the pi section below.
- **Codex:** version 2 has no Codex package and was not tested there. Version 1 stays available under the tag `v1.5.0`.
- **Existing diagrams:** version 1 wrote `source.<ext>`, `rendered.svg` and `interactive.html`. Version 2 names its outputs after the source file and lists only diagrams that it rendered itself in the gallery. Render the old sources again to list them. Delete the old `index.html` first: version 2 does not overwrite a page it did not make, and writes `diagram-gallery.html` next to it instead.

### Claude Code

The repository is a plugin marketplace (`.claude-plugin/marketplace.json`).

```bash
claude plugin marketplace add smoldrago/kroki-diagrams
claude plugin install kroki-diagrams@kroki-diagrams-marketplace
```

From a local clone: `claude plugin marketplace add /path/to/kroki-diagrams`. Inside a session the same commands are `/plugin marketplace add smoldrago/kroki-diagrams` and `/plugin install kroki-diagrams@kroki-diagrams-marketplace`.

Check it: `claude plugin details kroki-diagrams` lists `Skills (1)  kroki-diagrams`. In a session the skill is `/kroki-diagrams:kroki-diagrams`, and Claude loads it on its own when you ask for a diagram.

### omp

omp reads the same marketplace catalog (it is compatible with the Claude Code plugin registry format).

```bash
omp plugin marketplace add smoldrago/kroki-diagrams
omp plugin install kroki-diagrams@kroki-diagrams-marketplace
```

From a local clone: `omp plugin marketplace add /path/to/kroki-diagrams`. Inside a session: `/marketplace add smoldrago/kroki-diagrams`, then `/marketplace install kroki-diagrams@kroki-diagrams-marketplace`, then `/reload keep`.

Check it: `omp plugin list` shows the plugin; the skill is `/skill:kroki-diagrams`.

### pi

pi loads skills from `~/.pi/agent/skills/` and `~/.agents/skills/`. Clone the repository and link the skill folder:

```bash
git clone https://github.com/smoldrago/kroki-diagrams.git ~/.local/share/kroki-diagrams
mkdir -p ~/.pi/agent/skills
ln -s ~/.local/share/kroki-diagrams/plugins/kroki-diagrams/skills/kroki-diagrams ~/.pi/agent/skills/kroki-diagrams
```

Update later with `git -C ~/.local/share/kroki-diagrams pull`. A copy works too (`cp -R` instead of `ln -s`), but then repeat it after each update. To try the skill without installing it: `pi --skill /path/to/kroki-diagrams/plugins/kroki-diagrams/skills/kroki-diagrams`.

Check it: the skill is `/skill:kroki-diagrams`.

### Antigravity CLI (`agy`)

Antigravity needs its own manifest; it does not load a Claude Code plugin as is. The native plugin is the folder `plugins/kroki-diagrams/`, with its `plugin.json` and its `skills/` folder. A plugin lives in a `plugins/` folder of a customization root:

```bash
git clone https://github.com/smoldrago/kroki-diagrams.git ~/.local/share/kroki-diagrams
agy plugin validate ~/.local/share/kroki-diagrams/plugins/kroki-diagrams
mkdir -p ~/.agents/plugins
ln -s ~/.local/share/kroki-diagrams/plugins/kroki-diagrams ~/.agents/plugins/kroki-diagrams
```

For one project only, link or copy the folder to `<project>/.agents/plugins/kroki-diagrams` instead. If your Antigravity version does not follow the link, copy the folder: `cp -R ~/.local/share/kroki-diagrams/plugins/kroki-diagrams ~/.agents/plugins/`. The plugin is enabled by default; `agy plugin disable kroki-diagrams` and `agy plugin enable kroki-diagrams` switch it.

### One folder for pi, omp, and Antigravity

All three also read plain skills from `~/.agents/skills/<name>/SKILL.md`. One link serves them all, without any plugin system:

```bash
git clone https://github.com/smoldrago/kroki-diagrams.git ~/.local/share/kroki-diagrams
mkdir -p ~/.agents/skills
ln -s ~/.local/share/kroki-diagrams/plugins/kroki-diagrams/skills/kroki-diagrams ~/.agents/skills/kroki-diagrams
```

Use either this link or the harness-specific method above, not both, so the skill is not listed twice.

## Use

Ask the agent for a diagram:

- "Diagram how a checkout request flows through the services."
- "Give me a C4 container view of this repository."
- "Show the dependency graph between the packages, as something I can explore."
- "Show what the move from direct calls to a queue adds and removes."
- "Draw the data model of the billing tables."
- "Make a Gantt chart of the migration plan in docs/migration.md."
- "Is the diagram in docs/diagrams/checkout-request-flow still correct? Check it against the code."

The agent writes each diagram into its own folder, by default under `docs/diagrams/`:

```text
docs/diagrams/
├── index.html                          gallery of all diagrams here
└── checkout-request-flow/
    ├── checkout-request-flow.puml      source (edit this)
    ├── checkout-request-flow.svg       render
    ├── checkout-request-flow.png       preview
    ├── checkout-request-flow.html      interactive viewer (graph diagrams)
    └── checkout-request-flow.diagram.json   title, engine, summary, link
```

### Use the tools yourself

```bash
SKILL=plugins/kroki-diagrams/skills/kroki-diagrams

python3 $SKILL/scripts/render.py docs/diagrams/checkout-request-flow/checkout-request-flow.puml \
  --title "Checkout request flow" \
  --summary "How an order travels from the browser to the database and the event bus."

python3 $SKILL/scripts/gallery.py docs/diagrams
```

`render.py` options:

| Option | Meaning |
|---|---|
| `-e`, `--engine` | Kroki engine. Default: from the extension (`.puml`, `.dot`, `.gv`, `.mmd`, `.erd`); a C4 include selects `c4plantuml` |
| `-t`, `--title` | Title for the gallery and the viewer. Kept from the last render when omitted |
| `-s`, `--summary` | One line that says what the diagram shows. Kept from the last render when omitted |
| `--viewer` | Build the interactive viewer `<name>.html` also when the tool finds no graph in the diagram (Gantt charts, timelines). Graph diagrams get one without this flag, and later renders refresh it |
| `--no-viewer` | Do not build the viewer in this render, and remove one the tool made before. A later render without the flag builds it again |
| `--no-gallery` | Do not update the gallery page |

Exit codes: `0` rendered, `1` bad input, `2` Kroki rejected the source (its error message is printed, nothing is written), `3` Kroki could not be reached.

The printed link always points to `https://kroki.io`, also when another server rendered, so that it opens in any browser.

### Interactive viewer

Drag to pan, scroll to zoom, or use the buttons and the keyboard (`+`, `-`, `0` fit, `1` 100%, arrow keys, `/` search, `Esc` reset). Click a node to highlight it and its edges: outgoing edges are orange, incoming edges are teal, and the dashes move in the direction of flow. Unrelated parts are dimmed, not hidden. A link such as `viewer.html#Order%20API` opens the viewer with that node selected.

Node selection is fully supported for `plantuml` (including sequence diagrams), `c4plantuml`, and `graphviz`, and best effort for `mermaid` and `erd`. The render tool prints the level it reached, for example `viewer: … (full support: 7 nodes, 9 edges)`.

## Development

The product is specified in `SPEC.md`, the development rules are in `CLAUDE.md`, and the code structure is described in `architecture.md`. Each change is explained with a diagram in `docs/changes/` (open `docs/changes/index.html`).

```bash
git config core.hooksPath .githooks
python3 tools/lint.py
docker compose up -d
KROKI_URL=http://localhost:8010 python3 e2e.py
```

The e2e script runs four checks at a time and takes about half a minute with the local server. Against `https://kroki.io` it takes several minutes.

`tools/lint.py` needs `ruff` and `eslint` on the `PATH`. `e2e.py` needs a reachable Kroki server (`KROKI_URL`, default `https://kroki.io`), `node` 22 or newer and `chromium` (or another Chromium-based browser in `CHROME_BIN`) to drive the generated pages, and the `claude` CLI to validate and install the plugin (in a throwaway configuration directory).

## License

MIT, see `LICENSE`.
