# SPEC: kroki-diagrams

This is the specification for a clean-room rewrite. An earlier version of this product exists. You do not have access to it, and you must not try to find it. Build the product from this specification, the harness documentation in `harness-docs/`, and your own judgment.

`harness-docs/` holds local copies of the official documentation of the four harnesses. It is third-party text, so it is not part of the published repository.

Where this specification does not decide something, you decide. This includes the visual design of every generated page, the code structure, the CLI design, the file names inside the skill, and the wording of the skill instructions.

The development rules are in `CLAUDE.md`. They are mandatory.

## 1. Product concept

`kroki-diagrams` is an agent skill. A coding agent uses it to turn code, documentation, or a natural-language description into a clean, readable diagram that lives in the user's repository as source text.

[Kroki](https://kroki.io/) is an HTTP service that renders diagram source text (PlantUML, C4-PlantUML, Graphviz, Mermaid, ERD, and others) to SVG, PNG, and other formats.

The value of the skill is not "render this text". It is the full diagram workflow:

1. The agent reads the code, documentation, or request.
2. It decides what kind of artifact answers the request: for example a sequence diagram, a C4 container diagram, a dependency graph, an ER diagram, a Gantt chart, or a plain text tree.
3. It chooses the engine that fits that artifact best.
4. It applies layout and style rules, so that the result is readable and not a tangle of crossing edges.
5. It writes the diagram source into a sensible location in the user's repository.
6. It renders the source through Kroki and checks the result.
7. It builds an interactive HTML viewer around every graph diagram.
8. It keeps a gallery page of all diagrams in that location up to date.

## 2. Users and harnesses

The skill must install and work in these four agent harnesses:

| Harness | Documentation |
|---|---|
| Claude Code | `harness-docs/claude-code-*.md` |
| pi | `harness-docs/pi-skills.md` |
| omp | `harness-docs/omp-skills.md`, `harness-docs/omp-marketplace.md` |
| Antigravity CLI (`agy`) | `harness-docs/agy-skills.md`, `harness-docs/agy-plugins.md` |

Facts checked on the operator's machine:

- The Antigravity CLI has `agy plugin validate <dir-or-marketplace.json>`. It reports that a Claude Code plugin directory "doesn't load as is" in Antigravity, and that it cannot parse a Claude Code `marketplace.json` whose plugin `source` is a plain string. Antigravity needs its own native manifest.
- pi, omp and Antigravity all read skills from `~/.agents/skills/<name>/SKILL.md` (see their documentation for the exact rules).
- The omp marketplace is compatible with the Claude Code plugin registry format.

Codex is out of scope.

## 3. Functional requirements

### R1. Skill instructions (concept only)

The skill instructions (the `SKILL.md` and any reference files it loads on demand) must make an agent do the following. You write the content. The quality of this content is a main part of the result.

- **Use-case-first selection.** Choose the artifact type from the user's intent first, then the engine. If one request contains several distinct concerns (structure, runtime behavior, data model), produce several diagrams, not one overloaded diagram.
- **Engine scope.** Primary engines: `plantuml`, `c4plantuml`, `graphviz`, `mermaid`. Secondary engine: `erd`. Any other Kroki engine only when the user asks for it explicitly. Some artifacts are better as plain text (for example a repository layout tree) and need no engine.
- **Placement.** Follow an existing diagram location in the repository if there is one. Otherwise choose a sensible documentation location. Use one folder per diagram artifact. The gallery page is at the level above the artifact folders.
- **Readability.** Clarity is more important than completeness. Keep overview diagrams small. Force a dominant layout direction. Group related nodes. Collapse repeated infrastructure. Split diagrams instead of letting them grow past a readable size. Use a consistent visual style across engines.
- **Verification.** After rendering, the agent must look at the rendered result (not only the source) and fix layout problems before it reports back. It must also re-read the request and confirm that every component, constraint, and grouping the user named is in the diagram.
- **Interactive viewer for every graph diagram.** Every diagram with nodes and edges gets an interactive viewer by default. The user can turn it off, and can ask for one on a diagram without a graph.
- **Report.** At the end, the agent gives a short report: what artifact type it chose, links to the files, which sources informed the diagram, and what it inferred or left out. It does not print the diagram source, the evidence per edge, or the long shareable Kroki link unless the user asks; the viewer and the gallery have a button that copies the link. When the user asks whether an existing diagram is correct, the evidence per edge is the answer and is shown.
- **Scope of use.** The skill is for diagrams and structured text artifacts. It is not for UI mockups, freeform graphics, image editing, screenshots, slides, or charts of numerical data.

### R2. Render tool

A command-line tool that the agent runs from the skill directory.

- Input: a diagram source file and its engine.
- It renders the source through Kroki and writes the SVG output, plus a PNG preview that the agent (and a human) can look at.
- It prints a shareable Kroki GET link for the source. The link must open in a normal browser, so it uses the public `https://kroki.io` service, also when rendering happens on another Kroki server.
- It writes per-artifact metadata that the gallery needs: at least a title, the engine, a one-line summary of what the diagram shows, and the shareable link.
- It updates the gallery page (R4) after each render by default, with a way to turn this off.
- It builds the interactive viewer (R3) in the same run for every graph diagram, with a way to turn this off and a way to force it for other diagrams.
- It reports layout problems that make a diagram hard to read, such as a diagram that is too wide for a normal screen or an extreme aspect ratio, so the agent can fix the source and render again. Sequence diagrams and timelines are long by nature; do not report their normal shape as a problem.
- It counts the nodes and edges of graph diagrams and reports diagrams that are too dense to read: too many nodes, too many edges per node, and single nodes with too many edges. The limits match the readability rules of the skill instructions.
- When Kroki returns an error, the tool shows the error in a form the agent can act on, and exits with a non-zero status. It never writes a broken output file as if the render succeeded.
- The Kroki server that renders comes from the environment variable `KROKI_URL`. When it is not set, the default is `https://kroki.io`.

### R3. Interactive viewer

A single self-contained HTML file that wraps a rendered SVG diagram. It must work when opened from the local file system, without a server and without network access.

Required features:

- Pan and zoom with the mouse, with buttons, and with the keyboard. Fit-to-view and 100% controls.
- Click a node to select it: highlight the node, emphasize its connected edges, and dim the unrelated nodes and edges without hiding them. Click empty space to reset.
- Where the SVG shows edge direction (source and target), show the direction of flow on the connected edges of the selected node.
- A searchable list of the nodes. Selecting an entry selects the node in the diagram.
- A minimap that shows the visible region of the diagram.
- A dark theme and a light theme, with a toggle.
- A button that copies the shareable Kroki link.

Engine support levels:

- Full support (node selection and edge direction): `plantuml` (including sequence diagrams), `c4plantuml`, `graphviz`.
- Best effort: `mermaid`, `erd`.
- The tool must report which support level it achieved for a given diagram, and how many nodes and edges it found.

### R4. Gallery page

A single self-contained HTML file at the level above the artifact folders. It lists every rendered diagram artifact in that location.

Required features:

- One entry per diagram with a preview, the title, the engine, and the one-line summary.
- Links to the rendered SVG, and to the interactive viewer when one exists.
- A copy action for each diagram's shareable Kroki link.
- Search over the diagrams.
- Filter by engine, with a count per engine.
- Grid view and list view.
- A dark theme and a light theme, with a toggle.
- A useful empty state when there are no diagrams.
- An indication of which diagrams have an interactive viewer.

### R5. Packaging and installation

- The skill installs into each of the four harnesses in section 2, by the method that is native to that harness (for example a plugin marketplace for Claude Code).
- Each installation method must be documented in the README with the exact commands.
- One copy of the skill content in the repository. Do not keep a separate copy per harness.
- For Antigravity, the native manifest must pass `agy plugin validate` without errors. You cannot run `agy` in your environment; follow `harness-docs/agy-plugins.md` exactly. The operator runs the validation.

## 4. Constraints

- **Runtime language:** you choose. The skill is copied into harness directories and must run there with no install step and no third-party packages, on a normal developer machine (macOS or Linux). Front-end code for the generated pages is plain HTML, CSS, and JavaScript with no external dependencies and no network access at view time.
- **Separate files for front-end code.** JavaScript and CSS live in their own `.js` and `.css` files in the repository, so the linters can check them. The tools put them inline into the generated HTML.
- **Kroki endpoint:** `KROKI_URL`, as in R2.
- **Repository layout:** you decide. The repository must contain the skill, the packaging files for the four harnesses, `README.md`, `architecture.md`, `LICENSE` (MIT), the e2e script (see `CLAUDE.md`), and the lint configuration and hooks. `SPEC.md`, `CLAUDE.md`, and `harness-docs/` stay in the repository unchanged.

## 5. Out of scope

- Codex packaging.
- Any hosted service, server, or desktop application.
- Equal support for every Kroki engine.
- Unit tests and integration tests (see `CLAUDE.md`, rule 1).

## 6. Your environment

You work inside a Docker container. Facts about it:

- The repository is mounted at `/workspace`.
- A real Kroki server with Mermaid support is at `KROKI_URL` (already set). The public internet is blocked, including `kroki.io` and GitHub. Only the model API and the local Kroki server are reachable. Web search and web fetch are disabled.
- Installed: `python3` (3.11), `node` (22), `ruff`, `eslint` (global, no plugins or shared configs; write a flat config that needs no imports), `chromium` (headless, use it to take screenshots of the HTML pages and look at them), `cloc`, `git`, `jq`. Nothing else can be installed, because package registries are blocked. Choose the runtime language with this in mind: rule 2 in `CLAUDE.md` needs a complexity linter for every language you use, and only `ruff` and `eslint` are available.
- `agy`, `pi`, and `omp` are not installed. You can install the Claude Code plugin into the `claude` in this container from the local repository to check it.

## 7. What the operator checks after you finish

These checks happen outside your container. They are listed so you know what "done" means. Do not create test files for them.

1. Install the skill in Claude Code, pi, omp, and Antigravity with the README commands, in a fresh home directory.
2. In each harness, ask for several diagrams of a real repository: a request flow, a system container view, a dependency graph, an ER diagram, and a planning timeline.
3. Look at every rendered SVG, PNG preview, interactive viewer, and the gallery in a browser, in both themes.
4. Run `agy plugin validate` on the Antigravity manifest.
5. Read the code, `architecture.md`, and the change diagrams.
