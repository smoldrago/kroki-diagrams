<p>
  <img src="banner.jpg" alt="The words kroki-diagrams next to a flow diagram, both made of cut paper" width="1200">
</p>

# kroki-diagrams

An agent skill for generating software diagrams that live in your repo as plain text and render through [Kroki](https://kroki.io/).

https://github.com/user-attachments/assets/672ae406-8be5-4567-829e-8a3146ee8e04

Ask a coding agent for a diagram out of the box and you usually get a tangled wall of Mermaid dumped into chat, often with invented arrows. `kroki-diagrams` turns that into a real workflow: your agent reads the codebase first, picks the right diagram type and engine, renders the image, inspects the PNG for layout glitches, and saves an interactive viewer plus a searchable gallery right in your repo.

Works with **Claude Code**, **omp**, **pi**, and **Antigravity CLI (`agy`)**.

## What it does

- **Reads before it draws.** The agent checks actual source files and configs so edges reflect what the code really does, and cites the files it read. You can also point it at an old diagram to audit whether it has drifted from the codebase.
- **Picks the right diagram and engine.** Sequence and component diagrams go to PlantUML, system/container architecture to C4, dependency and before/after change graphs to Graphviz, flowcharts and Gantt timelines to Mermaid, and schemas to ERD. When a plain Markdown tree or table is clearer than a picture, it writes that instead.
- **Checks its own work.** Every render runs through Kroki to produce an SVG and a PNG preview. The agent opens the PNG, fixes cut-off labels, awkward crossings, or overcrowded layouts, and responds to density warnings before handing you the result.
- **Generates an interactive viewer and gallery.** Graph diagrams automatically get a standalone HTML viewer you can open straight from disk: pan, zoom, search nodes, toggle dark/light themes, and click any node to trace incoming and outgoing flow. Every render also updates a local gallery page (`index.html`) covering all diagrams in the folder.

## Prerequisites

- **Python 3.9+** (standard library only, no dependencies to install).
- **A browser** to open the generated HTML viewer and gallery (everything works offline from `file://`).
- **Kroki.** Defaults to public `https://kroki.io`, so zero setup is needed to start. For private codebases or faster renders, run Kroki locally with Docker (see [Local Kroki server](#local-kroki-server)).

## Install

### Claude Code

```bash
claude plugin marketplace add smoldrago/kroki-diagrams
claude plugin install kroki-diagrams@kroki-diagrams-marketplace
```

From a local clone, pass the path instead: `claude plugin marketplace add /path/to/kroki-diagrams`. Inside an active session you can also run `/plugin marketplace add smoldrago/kroki-diagrams` and `/plugin install kroki-diagrams@kroki-diagrams-marketplace`.

Verify with `claude plugin details kroki-diagrams`; it should list `kroki-diagrams` under Skills. Claude picks it up automatically when you ask for a diagram, or you can invoke `/kroki-diagrams:kroki-diagrams` directly.

### omp

omp uses the same marketplace catalog format as Claude Code:

```bash
omp plugin marketplace add smoldrago/kroki-diagrams
omp plugin install kroki-diagrams@kroki-diagrams-marketplace
```

From a local clone: `omp plugin marketplace add /path/to/kroki-diagrams`. Inside a session: `/marketplace add smoldrago/kroki-diagrams`, `/marketplace install kroki-diagrams@kroki-diagrams-marketplace`, then `/reload keep`.

Verify with `omp plugin list`. The skill is available as `/skill:kroki-diagrams`.

### pi

Clone the repo and symlink the skill into pi's skills folder:

```bash
git clone https://github.com/smoldrago/kroki-diagrams.git ~/.local/share/kroki-diagrams
mkdir -p ~/.pi/agent/skills
ln -s ~/.local/share/kroki-diagrams/plugins/kroki-diagrams/skills/kroki-diagrams ~/.pi/agent/skills/kroki-diagrams
```

Pull updates anytime with `git -C ~/.local/share/kroki-diagrams pull`. Want to try it without installing? Run `pi --skill /path/to/kroki-diagrams/plugins/kroki-diagrams/skills/kroki-diagrams`. Once loaded, it's available as `/skill:kroki-diagrams`.

### Antigravity CLI (`agy`)

Clone the repo, validate the plugin manifest, and install it:

```bash
git clone https://github.com/smoldrago/kroki-diagrams.git ~/.local/share/kroki-diagrams
agy plugin validate ~/.local/share/kroki-diagrams/plugins/kroki-diagrams
agy plugin install ~/.local/share/kroki-diagrams/plugins/kroki-diagrams
```

This installs the plugin globally into `~/.gemini/config/plugins/kroki-diagrams` (you can also symlink `plugins/kroki-diagrams` there directly if you want `git pull` to update it in place). For a single project, link or copy into `<project>/.agents/plugins/kroki-diagrams` instead. Verify with `agy plugin list`, and toggle it anytime with `agy plugin enable kroki-diagrams` and `agy plugin disable kroki-diagrams`.

### Shared install (pi, omp, and Antigravity)

All three tools read plain skills from `~/.agents/skills/`. If you use more than one, a single symlink covers them all without going through a plugin system:

```bash
git clone https://github.com/smoldrago/kroki-diagrams.git ~/.local/share/kroki-diagrams
mkdir -p ~/.agents/skills
ln -s ~/.local/share/kroki-diagrams/plugins/kroki-diagrams/skills/kroki-diagrams ~/.agents/skills/kroki-diagrams
```

Pick either this shared link or a harness-specific install above; doing both registers the skill twice.

<details>
<summary>Upgrading from v1</summary>

v2 is a full rewrite. Your existing diagram source files still render, though output filenames changed (`<name>.svg`, `<name>.html`, etc. instead of `source.*` / `rendered.svg` / `interactive.html`).

- **Claude Code:** Run `claude plugin marketplace update kroki-diagrams-marketplace`, then `claude plugin update kroki-diagrams@kroki-diagrams-marketplace`.
- **pi:** Remove `~/.pi/agent/skills/kroki-diagrams` (`install-pi.sh` is gone) and follow the [pi](#pi) instructions above.
- **Codex:** v2 isn't packaged or tested for Codex; v1 remains on tag `v1.5.0`.
- **Existing diagrams:** Delete the old `index.html` first (v2 won't overwrite a gallery it didn't create, falling back to `diagram-gallery.html` instead), then ask your agent to re-render your old sources so they appear in the new gallery.

</details>

## Using it with your agent

Just ask for the diagram you need in plain English. A few prompts that work well:

- *"Diagram how a checkout request flows through our services."*
- *"Give me a C4 container view of this repo."*
- *"Map the dependency graph between packages so I can click through it."*
- *"Show what moving from direct calls to a queue adds and removes."*
- *"Draw the data model for the billing tables."*
- *"Make a Gantt chart for the migration plan in `docs/migration.md`."*
- *"Check if `docs/diagrams/checkout-request-flow` still matches the code."*

### What lands in your repo

By default, the agent keeps each diagram in its own folder under `docs/diagrams/` (or follows whatever diagrams folder your repo already uses):

```text
docs/diagrams/
├── index.html                               # searchable gallery of all diagrams
└── checkout-request-flow/
    ├── checkout-request-flow.puml           # text source (version-controlled)
    ├── checkout-request-flow.svg            # rendered diagram
    ├── checkout-request-flow.png            # preview image the agent inspects
    ├── checkout-request-flow.html           # interactive viewer (for graph diagrams)
    └── checkout-request-flow.diagram.json   # gallery metadata & shareable link
```

To update a diagram later, ask your agent to edit it, or tweak the source file yourself and ask the agent to re-render. Every render also prints a shareable `https://kroki.io/...` URL that works in any browser.

### Exploring diagrams in the interactive viewer

Open any `<name>.html` directly in your browser:

- **Navigate:** Drag to pan, scroll to zoom, or use `+`, `-`, `0` (fit), `1` (100%), arrow keys, `/` (search nodes), and `Esc` (reset).
- **Trace connections:** Click a node to dim everything unrelated and animate its connections (**orange** for outgoing edges, **teal** for incoming edges).
- **Deep-link a node:** Append `#Node%20Name` to the URL (e.g. `checkout-request-flow.html#Order%20API`) to open the viewer focused on that node.

Node highlighting has full support on PlantUML (including sequence diagrams), C4, and Graphviz, and best-effort support on Mermaid and ERD.

### Re-rendering manually (optional)

Your agent runs the bundled scripts for you, so you rarely need to touch them. If you edit a source file by hand and want to re-render without spinning up an agent, call `render.py` from wherever the skill is installed (for example `~/.agents/skills/kroki-diagrams` or your clone's `plugins/kroki-diagrams/skills/kroki-diagrams`):

```bash
python3 <skill-dir>/scripts/render.py docs/diagrams/checkout-request-flow/checkout-request-flow.puml
```

Useful flags if you need them: `--title`, `--summary`, `--engine` (inferred from the file extension by default), `--viewer` (force a viewer on non-graph diagrams like Gantt charts), `--no-viewer`, and `--no-gallery`. Run with `--help` for all options, or run `python3 <skill-dir>/scripts/gallery.py docs/diagrams` to rebuild a gallery after deleting or moving diagram folders.

## Local Kroki server

By default, diagram source text is sent to `https://kroki.io` for rendering. If you're working on private code, or generating lots of diagrams and want faster turnaround, run Kroki locally with Docker (~6 GB disk space). From a clone of this repository (where `compose.yaml` lives):

```bash
docker compose up -d
export KROKI_URL=http://localhost:8010
```

Add `export KROKI_URL=http://localhost:8010` to your shell profile so your agents pick it up automatically. The compose file binds port `8010` to `127.0.0.1` only and restarts automatically (`docker compose down` stops and removes it). Even when rendering locally, the printed shareable link still points to `https://kroki.io` so you can paste it anywhere.

## License

MIT. See [LICENSE](LICENSE). If you're curious about the internals or want to contribute, check out [SPEC.md](SPEC.md) and [architecture.md](architecture.md).
