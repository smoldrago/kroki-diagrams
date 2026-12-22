# Choosing the artifact

Start from the question the reader has, not from the engine you know best. A diagram is good when a reader gets the answer in ten seconds.

## From intent to artifact

| The user says something like | They want to know | Artifact | Engine |
|---|---|---|---|
| "how does a request get from A to B", "what happens when a user logs in", "show the call flow" | order of interactions between a few participants | Sequence diagram | `plantuml` |
| "give me the big picture", "what systems are involved", "who uses this" | systems, people, and their relations | C4 system context | `c4plantuml` |
| "what are the services / apps / databases", "architecture overview", "deployment units" | runnable units inside one system and how they talk | C4 container view | `c4plantuml` |
| "what is inside service X", "how is this module organized" | parts of one unit and their wiring | Component diagram | `plantuml` (or C4 component view when the repository already uses C4) |
| "what depends on what", "import graph", "why is the build slow", "which services call which" | a directed graph of dependencies | Dependency graph | `graphviz` |
| "what does this PR change", "before and after", "what does the migration replace" | which parts and connections are added, removed, or changed | Before/after graph ([graphviz.md](graphviz.md)) | `graphviz` |
| "what are the steps", "what is the decision logic", "CI pipeline", "onboarding process" | steps and branches of a process | Flowchart | `mermaid` |
| "what states can an order be in", "lifecycle of a job" | states and transitions | State diagram | `plantuml` |
| "what tables do we have", "data model", "how are entities related" | entities, keys, cardinalities | ER diagram | `erd` (or `mermaid` `erDiagram`) |
| "class hierarchy", "what implements this interface" | types and their relations | Class diagram | `plantuml` |
| "roadmap", "migration plan", "what blocks what", "when does each phase run" | work over time, with dependencies | Gantt chart | `mermaid` `gantt` |
| "history", "milestones by year" | dated events without durations | Timeline | `mermaid` `timeline` |
| "repository layout", "where do things live", "folder structure" | a hierarchy of names | Plain text tree | none |

## Why these engines

- **`plantuml`** has the best sequence diagrams (activation bars, groups, notes) and solid component, class, and state diagrams. Its SVG output marks every participant and message, so the interactive viewer works fully.
- **`c4plantuml`** is PlantUML with the C4 library. Use it for every C4 view; the fixed vocabulary (Person, System, Container, Rel) keeps architecture views consistent.
- **`graphviz`** has the strongest automatic layout for arbitrary directed graphs. Use it when the edges are the content: dependencies, call graphs, network topology.
- **`mermaid`** is the right tool for flowcharts with decisions, Gantt charts, and timelines, and it is what many Markdown renderers show inline.
- **`erd`** turns a very small text format into a clean ER diagram. Use `mermaid` `erDiagram` instead when the reader needs crow's-foot notation or attribute types.

## Several concerns in one request

Split when the request joins questions of different kinds. Typical splits:

| The request | Produce |
|---|---|
| "Document the architecture of this service" | 1. C4 container view (structure). 2. Sequence diagram of the main request (behavior). 3. ER diagram (data), if the service owns a schema. |
| "Show how the checkout works and what tables it touches" | 1. Sequence diagram. 2. ER diagram of the touched tables. |
| "Diagram the monorepo" | 1. Text tree of the top-level layout. 2. Dependency graph between packages. |
| "Explain the deployment and the release process" | 1. C4 container or deployment view. 2. Flowchart of the release pipeline. |

Give each diagram its own folder and its own summary. Tell the user in the report why you split.

Signs that one diagram is trying to answer two questions: arrows that mean different things (a call, a foreign key, and a "happens before" in one picture), nodes of unrelated kinds side by side (tables next to HTTP endpoints), or a legend that needs more than four entries.

## Level of detail

Pick the zoom level from the question, and stay on it:

- **Context:** the system as one box, its users, and neighboring systems. 5 to 8 nodes.
- **Container:** runnable or deployable units of one system. 6 to 12 nodes.
- **Component:** inside one container. 6 to 15 nodes.
- **Code:** classes or functions. Only on request, and only for a small area.

Do not mix levels: a container view does not show classes, and a context view does not show databases of other teams' systems.

## Text artifacts

Use plain text when the content is a hierarchy of names or a simple mapping. No engine, no render, no gallery entry. Put it in the Markdown document where it is read, or in `<diagrams>/<name>/<name>.md`.

```text
shop/
├── apps/
│   ├── web/            React storefront
│   └── admin/          Back-office UI
├── services/
│   ├── orders/         Order API (FastAPI)
│   └── payments/       Payment adapter
├── libs/
│   └── events/         Shared event schemas
└── infra/              Terraform and Helm charts
```

Rules for trees: directories first, at most three levels deep, one short annotation per line where it helps, and leave out generated and vendored folders. Collapse long runs of similar entries into one line (`… 14 more services`).

A table is better than a diagram for "which service owns which topic", "which environment has which URL", and other two-column facts.

## When the user names the engine

If the user asks for a specific engine or format ("as Mermaid", "in DOT"), use it even if the table says otherwise, and keep the readability rules. If the named engine is not one of `plantuml`, `c4plantuml`, `graphviz`, `mermaid`, `erd`, pass it with `--engine <name>`; the tool sends it to Kroki unchanged. A PNG preview may not exist for such engines; the tool says so.
