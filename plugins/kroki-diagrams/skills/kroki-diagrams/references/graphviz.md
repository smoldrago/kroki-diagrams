# Graphviz (`graphviz`)

Use when the edges are the content: module and package dependencies, service call graphs, build targets, network topology. File extension `.dot`. Start from `templates/dependency-graph.dot`.

## Shared style block

```dot
digraph example {
  graph [rankdir=LR, bgcolor="white", fontname="Helvetica", fontsize=13, fontcolor="#334155",
         nodesep=0.35, ranksep=0.8, pad=0.3];
  node [shape=box, style="rounded,filled", fillcolor="#F8FAFC", color="#334155", penwidth=1.2,
        fontname="Helvetica", fontsize=12, fontcolor="#1F2937", margin="0.18,0.10"];
  edge [color="#64748B", fontname="Helvetica", fontsize=10, fontcolor="#334155", arrowsize=0.7];

  api -> core;
  core -> db;
  db [shape=cylinder, fillcolor="#ECFDF5", color="#059669"];
}
```

Accent a node with `fillcolor="#DBEAFE", color="#2563EB"`; mark an external one with `fillcolor="#F1F5F9", color="#94A3B8"`.

## Layout levers, in the order to try them

1. **`rankdir`**: `LR` for dependency and data flows, `TB` for layers and hierarchies. This is the dominant direction; set it always.
2. **Clusters**: `subgraph cluster_name { label="…"; style="rounded"; color="#CBD5E1"; a; b; }`. The name must start with `cluster`. Group by layer, package, or team.
3. **Declaration order**: nodes declared first are placed first on their rank. Declare in reading order.
4. **`{ rank=same; a; b; }`**: forces nodes onto one rank. Use for a row of peers.
5. **`constraint=false`** on an edge: draws the edge without letting it influence ranks. Use for the few back-edges and cross-links that distort the layout.
6. **`ranksep` / `nodesep`**: more space between ranks when edge labels collide, less when the graph is sparse. When labels touch their vertical edges in a `TB` graph, start each edge label with two spaces.
7. **`concentrate=true`** in `graph [...]`: merges parallel edges that share an end. Helps fan-in on shared modules.
8. **`weight=N`** on an edge: higher weight makes the edge shorter and straighter. Use on the main path.
9. **`splines=ortho`**: right-angled edges for layered architecture pictures. Edge labels are placed poorly with it; use `xlabel` or no labels.

## Dependency graphs

- An edge `a -> b` means "a depends on b". Say so in the title or summary; readers confuse it with data flow.
- Aggregate before you draw: file-level imports become package-level edges. One node per package or service.
- Leave out the standard library, the framework, and test code unless the question is about them.
- Remove transitive edges when the graph is dense; mention that you did.
- Cycles are findings. Color the edges of a cycle `#DC2626` and name the cycle in the report.
- Above about 25 nodes, draw one graph between the top-level groups and one graph per group.

```dot
digraph layers {
  graph [rankdir=TB, bgcolor="white", fontname="Helvetica", nodesep=0.4, ranksep=0.6, pad=0.3];
  node [shape=box, style="rounded,filled", fillcolor="#F8FAFC", color="#334155",
        fontname="Helvetica", fontsize=12, fontcolor="#1F2937"];
  edge [color="#64748B", arrowsize=0.7];

  subgraph cluster_api { label="api"; style="rounded"; color="#CBD5E1"; fontname="Helvetica"; routes; schemas; }
  subgraph cluster_domain { label="domain"; style="rounded"; color="#CBD5E1"; fontname="Helvetica"; orders; billing; }
  subgraph cluster_infra { label="infra"; style="rounded"; color="#CBD5E1"; fontname="Helvetica"; postgres; stripe; }

  routes -> schemas;
  routes -> orders;
  orders -> billing;
  orders -> postgres;
  billing -> stripe;
  billing -> orders [color="#DC2626", constraint=false, label="cycle", fontcolor="#DC2626", fontsize=10];
}
```

## Before/after graphs

Use when the question is what a change adds, removes, or alters in the structure. Start from `templates/change.dot`. Draw **one** graph that holds both states, not two graphs side by side: the engine places the nodes of two graphs differently, and the reader then has to search for the difference.

| State | Node | Edge | Text |
|---|---|---|---|
| Unchanged | `color="#94A3B8"` | `color="#94A3B8"` | the name only |
| Added | `fillcolor="#ECFDF5", color="#059669", penwidth=2` | `color="#059669", penwidth=2` | second line `added`; edge label `added: verb` |
| Removed | `fillcolor="#FEF2F2", color="#DC2626", style="rounded,filled,dashed"` | `color="#DC2626", style=dashed` | second line `removed`; edge label `removed: verb` |
| Changed | `fillcolor="#FEF3C7", color="#B45309", penwidth=2` | an edge with a new target is one removed and one added edge | second line `changed: what` |

- Here color means state, not role, and the limit of one or two accented nodes does not apply. Always write the state in the label too: some readers cannot tell the colors apart.
- Show the changed parts and the unchanged neighbors they touch. Leave out the rest of the system.
- Read both states: the two revisions of the code, or the code and the plan. For a planned change, write "planned" in the title. [evidence.md](evidence.md) says how to prove each state.
- A node is **changed** when its role or its connections change. A file that was only rewritten inside is unchanged here. When two nodes were connected before and get a second kind of connection, draw the new one as an added edge next to the old one.
- The limit of 7 edges per node counts removed and added edges together. When neither state alone is over the limit, merge unchanged neighbors to get below it; never drop a changed edge.
- List the changes in the report under "Artifact" with one line each: the state, the name, and the actual difference.
- When only attributes change (versions, sizes, settings) and no node or edge does, use a table. When the question is when each step happens, use a Gantt chart.

## Syntax reminders

- Quote every name that is not a plain identifier: `"http client"`, `"orders-api"`, `"v2"`.
- Give a node a display label that differs from its id with `id [label="Readable name"]`. Break a long label with `\n`.
- `digraph` uses `->`; `graph` (undirected) uses `--`. Mixing them is a syntax error.
- Attributes set with `node [...]` or `edge [...]` apply to everything declared after that line in the same scope.

## Common errors

| Kroki says | Cause |
|---|---|
| `syntax error in line N near '-'` | An unquoted name with a hyphen or dot. Quote it. |
| `syntax error in line N near '->'` | `->` inside `graph { }`; it must be `digraph`. |
| The tool reports that Kroki answered without a valid SVG | The source is not DOT at all (for example the wrong engine for the file). |
