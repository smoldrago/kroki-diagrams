---
name: kroki-diagrams
description: Creates, updates and audits software diagrams as source text in the repository and renders them through Kroki - sequence and request-flow diagrams, C4 context/container/component views, architecture and dependency graphs, ER and data-model diagrams, state machines, flowcharts, Gantt charts and timelines, and plain text trees. Use when the user asks to diagram, draw, visualize, map or sketch code, a system, an architecture, a flow, a data model, dependencies or a plan, asks whether an existing diagram still matches the code, or mentions PlantUML, C4, Graphviz/DOT, Mermaid, ERD or Kroki. Not for UI mockups, freeform graphics, image editing, screenshots, slides, or charts of numerical data.
---

# Kroki diagrams

Turn code, documentation, or a description into a small, readable diagram that lives in the repository as source text, rendered through [Kroki](https://kroki.io/).

`SKILL_DIR` below is the directory that contains this file. The tools need only `python3` (3.9+); there is nothing to install. They render on the server in the `KROKI_URL` environment variable, or on `https://kroki.io` when it is not set.

**Out of scope:** UI mockups, freeform graphics, image editing, screenshots, slides, and charts of numerical data. Say so and stop; do not bend a diagram engine into one of these.

## Workflow

Follow the steps in order. Do not skip step 6. One exception: when the user only asks whether an existing diagram is still correct, follow "Auditing an existing diagram" in [references/evidence.md](references/evidence.md) instead; you need nothing else from this file.

### 1. Read before you draw

Read the code, documentation, or request that the diagram must describe. Write down two lists before you choose anything:

- **Must appear:** every component, actor, constraint, and grouping the user named, in their words.
- **Sources:** the files and documents you actually read. You need them for the edge check and for the report.

Draw only what the sources support, and mark everything you inferred in the report. **No evidence, no edge:** when the diagram describes code you can read, every edge needs a line of code or configuration that makes it true. Folder names and the order of steps in a README are hints, not evidence. Read [references/evidence.md](references/evidence.md) before you draw code; it says what proves each kind of edge and how to check every edge. Note the file and line while you read, so you do not have to search again. These notes are for your own check; do not print them in the report.

### 2. Choose the artifact from the intent, then the engine

Decide what question the reader wants answered. The question picks the artifact; the artifact picks the engine.

| The reader asks | Artifact | Engine | Start from |
|---|---|---|---|
| What happens, in what order, between whom? | Sequence diagram | `plantuml` | `templates/sequence.puml` |
| What are the systems and containers, and who uses them? | C4 context or container view | `c4plantuml` | `templates/c4-container.puml` |
| What parts does this service have and how are they wired? | Component diagram | `plantuml` | `templates/components.puml` |
| What depends on what? (modules, packages, services, build targets) | Dependency graph | `graphviz` | `templates/dependency-graph.dot` |
| What does a change, migration, or refactoring add, remove, or alter? | Before/after graph | `graphviz` | `templates/change.dot` |
| What are the steps and decisions of a process? | Flowchart | `mermaid` | `templates/flow.mmd` |
| What states exist and what moves between them? | State diagram | `plantuml` | [references/plantuml.md](references/plantuml.md) |
| What tables or entities exist and how do they relate? | ER diagram | `erd`, or `mermaid` `erDiagram` when crow's-foot detail matters | `templates/data-model.erd` |
| What classes or types exist and how do they relate? | Class diagram | `plantuml` | [references/plantuml.md](references/plantuml.md) |
| What happens when, and what blocks what? (plan, roadmap, migration) | Gantt chart or timeline | `mermaid` | `templates/timeline.mmd` |
| How is the repository or a config laid out? | Plain text tree | none | [references/artifact-selection.md](references/artifact-selection.md) |

Rules:

- **One concern per diagram.** If the request mixes structure ("the services"), runtime behavior ("how a request flows"), and data ("the tables"), make one diagram for each. Never merge them into one overloaded picture.
- **Engines.** Primary: `plantuml`, `c4plantuml`, `graphviz`, `mermaid`. Secondary: `erd`. Use any other Kroki engine only when the user names it; then pass it with `--engine`.
- **Some answers are text.** Ask whether the reader learns more from a picture than from a short paragraph. A directory layout, a short list, or a two-column mapping is clearer as a text tree or a table in Markdown. Then write that and render nothing.
- When the choice is not obvious, read [references/artifact-selection.md](references/artifact-selection.md).

### 3. Choose the location

1. **Follow the repository.** Search for existing diagram sources (`*.puml`, `*.dot`, `*.mmd`, `*.erd`, `*.diagram.json`) and for folders named `diagrams`. If there is an established location, use it and keep its naming. If the existing sources lie flat in that folder, do not move them; give each new diagram its own folder inside it (rule 3), and pass `--no-gallery` when you re-render one of the flat sources, because the gallery would land one level above the diagrams folder.
2. **Otherwise** use `docs/diagrams/`. If the repository has no `docs/` but has another documentation folder (`doc/`, `documentation/`, `architecture/`), put `diagrams/` inside that one.
3. **One folder per diagram.** `<diagrams>/<name>/<name>.<ext>`, with `<name>` in lowercase kebab-case that says what the diagram shows (`checkout-request-flow`, not `diagram1`). Extensions: `.puml`, `.dot`, `.mmd`, `.erd`.
4. The gallery page is written one level above the artifact folders, normally `<diagrams>/index.html`. If that folder already has an `index.html` of its own, the tool leaves it alone and writes `<diagrams>/diagram-gallery.html`. The `gallery:` line of the render output names the file; report that path. Never edit the gallery by hand.

### 4. Write the source for a reader, not for completeness

Copy the matching file from `SKILL_DIR/templates/` and replace its content. The templates carry the shared visual style, so diagrams from different engines look like one family. Then apply these rules:

- **Clarity beats completeness.** An overview has at most about 12 nodes; a detailed diagram at most about 25. Above that, split by concern or by level (overview + one diagram per area).
- **One dominant direction.** Set it explicitly (`left to right direction`, `rankdir=LR`, `flowchart TB`, `LAYOUT_LEFT_RIGHT()`). Flows read left to right, hierarchies top to bottom.
- **Group related nodes** in a boundary, cluster, package, or subgraph with a short label.
- **Collapse repeated infrastructure.** Logging, metrics, auth middleware, config, and "everything talks to the database" edges become one node with a note, or are left out.
- **Label edges with verbs** ("publishes", "reads"). Keep labels under about four words; move detail into a note or the text around the diagram.
- **Name things as the code names them**, so a reader can search for them.
- **Accent one or two nodes at most:** the subject or the entry point. When everything is accented, nothing is. The header color of ER tables and the bar color of Gantt charts belong to the shared style and do not count.

Engine-specific syntax, layout levers, and the style blocks are in [references/plantuml.md](references/plantuml.md), [references/c4.md](references/c4.md), [references/graphviz.md](references/graphviz.md), [references/mermaid.md](references/mermaid.md), and [references/erd.md](references/erd.md). The reasoning behind the limits and the fixes for each layout warning are in [references/readability.md](references/readability.md).

### 5. Render

```bash
python3 SKILL_DIR/scripts/render.py docs/diagrams/checkout-request-flow/checkout-request-flow.puml \
  --title "Checkout request flow" \
  --summary "How an order travels from the browser to the database and the event bus."
```

- The engine is inferred from the extension (and from a C4 `!include`); pass `--engine` otherwise.
- `--summary` is one line that says what the diagram shows. The gallery shows it, so write it for a human who has not seen the diagram.
- The tool writes `<name>.svg`, `<name>.png`, and `<name>.diagram.json` next to the source, and `<name>.html` (the interactive viewer) for every graph diagram. It updates the gallery and prints the shareable link and any layout warning, including warnings about too many nodes, too many edges, and nodes with too many edges.
- Exit code 2 means Kroki rejected the source: the message contains Kroki's error with the line number. Fix the source and render again. Nothing was written.
- Exit code 3 means the Kroki server could not be reached. Tell the user and name the `KROKI_URL` in use; do not invent a render.
- All flags: `python3 SKILL_DIR/scripts/render.py --help`.

### 6. Look at the result and fix it

A render that succeeded is not yet a good diagram. Do all of this before you report:

1. **Open the PNG** (`<name>.png`) with your image-reading tool and look at it. Do not judge the layout from the source.
2. **Look for these defects in the picture:** a label that is cut off, too small, or on top of something; edges that cross where another order or direction would avoid it; an edge that runs through a node it does not belong to; an edge label far from its edge; no clear reading direction; something huge next to something tiny; a crowded corner next to an empty half. Name the worst defect you see and fix it. If you see none, note for each item what in the picture rules it out (not in the report); "looks fine" is not a check.
3. **Act on every `layout warning` line** from the tool. [references/readability.md](references/readability.md) lists the fix for each one.
4. **Re-read the request** and your "must appear" list from step 1. Confirm that every named component, constraint, and grouping is in the diagram with the name the user used. Add what is missing; if you left something out on purpose, you must say so in the report.
5. **Check every edge** of a diagram of code in the final source against the code, as "Check every edge before you report" in [references/evidence.md](references/evidence.md) describes. Remove an edge without evidence.
6. Fix the source and render again. Repeat until the picture is clean. Two or three rounds are normal.

### 7. Check the interactive viewer

Every graph diagram gets an interactive viewer: when the tool finds nodes and edges in the SVG, it writes `<name>.html` next to it without a flag. Diagrams without a graph (Gantt charts, timelines, Mermaid sequence diagrams) get none; add `--viewer` when the user wants pan and zoom for one of them anyway. Use `--no-viewer` only when the user does not want a viewer; it removes a viewer the tool made before, and it applies to that render only, so pass it on every later render of that diagram.

The viewer is one self-contained `<name>.html` next to the SVG: pan, zoom, node search, click a node to highlight its connections and see the direction of flow, minimap, dark and light theme. The tool prints the support level it reached (`full`, `partial`, or `basic`) and the number of nodes and edges it found. Node selection is reliable for `plantuml`, `c4plantuml`, and `graphviz`; it is best effort for `mermaid` and `erd`. If the level is `basic` and the user wanted to explore connections, say so, or move the diagram to `graphviz` or `plantuml`.

A viewer does not make a tangled diagram readable. Fix every warning about nodes, edges, or a node with too many edges in step 6 first.

### 8. Report

End with a short report. The reader opens the files, so give the links and what the picture cannot show:

- **Artifact:** the type you chose and, in one sentence, why it answers the request. One entry per diagram if you made several.
- **Links:** for each diagram the source file and the page or picture to open: the viewer, without a viewer the PNG, without a PNG the SVG. Then once the gallery page, when the tool printed a `gallery:` line. Write them as links or paths that open from the conversation.
- **Sources:** one line with the main files or folders you read. For a diagram of code, add the commit, and that every edge was checked against it.
- **Inferred:** what you inferred instead of read, and each edge with a side you could not check. Leave this line out when there is nothing.
- **Left out:** anything the user named that is not in the diagram, and why; in an overview of a repository also the top-level source folders it does not show. Write "nothing" if nothing.

Do not print the diagram source, the list of evidence per edge, or the long `https://kroki.io/...` URL from the `link:` line. Give one of them only when the user asks for it. The "Copy link" button in the viewer and on the gallery card copies that URL; when the user wants to share a diagram that has neither, give the URL.

## Updating an existing diagram

Edit the existing source file in place and render it again with the same command. Title and summary are kept when you do not pass them. Do not create a second folder for a new version of the same diagram.

Before you extend an old diagram of code, audit it as described in [references/evidence.md](references/evidence.md): new edges on top of false ones make it worse.

## Gallery

Every render updates the gallery (`<diagrams>/index.html`, see step 3), a page that lists all diagrams in that location with search, engine filter, and links. Use `--no-gallery` to skip the update, and `python3 SKILL_DIR/scripts/gallery.py <diagrams>` to rebuild the page after you delete or move an artifact folder.
