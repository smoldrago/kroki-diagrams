# Readability rules and layout fixes

A diagram is read on a laptop screen, in a pull request, or in a document. If the reader has to zoom and scroll to follow one edge, the diagram has failed, however complete it is.

## Limits

| Kind | Target | Split above |
|---|---|---|
| Overview (context, container, top-level dependencies) | 5 to 12 nodes | 15 nodes |
| Detail (components, one subsystem, data model of one area) | up to 20 nodes | 25 nodes |
| Sequence diagram | 3 to 6 participants, up to 20 messages | 8 participants or 30 messages |
| ER diagram | up to 10 entities, key columns only | 12 entities |
| Gantt chart | up to 20 tasks in 3 to 5 sections | 30 tasks |
| Edges per node | up to 5 | a node with 8 or more edges needs a different design |

These are limits for one picture, not for the system. A large system becomes one overview plus several detail diagrams.

## How to split

1. **By level.** One overview where each area is a single node, then one diagram per area. Use the same names in both, so the reader can connect them.
2. **By concern.** Structure, behavior, and data are separate diagrams (see [artifact-selection.md](artifact-selection.md)).
3. **By scenario.** One sequence diagram per use case. The happy path first; errors and retries in a second diagram if they matter.
4. **By boundary.** One dependency graph per layer or per team, plus one graph between the layers.

## How to shrink without splitting

- **Collapse repeated infrastructure.** If every service logs, emits metrics, reads config, and checks auth, do not draw twelve edges to four boxes. Draw one "Platform (logging, metrics, auth)" node, or state it in a note.
- **Merge parallel twins.** Three workers that do the same thing are one node labeled "Worker (×3)".
- **Drop transitive edges.** If A → B → C and also A → C only because of B, draw the direct edges only.
- **Hide the obvious.** Standard library, framework, and test code do not belong in a dependency graph unless the question is about them.
- **Shorten labels.** Node labels: a name and at most one short second line. Edge labels: a verb and an object.

## Direction and grouping

- Set one dominant direction in the source and keep it. Request and data flows: left to right. Hierarchies, layers, and decision flows: top to bottom.
- Put the actor or entry point first in the source and the stores last; most engines place nodes in declaration order along the main direction.
- Group nodes that belong together (a system boundary, a layer, a team, a bounded context). Two to five groups is the useful range; one group around everything adds nothing.
- Keep edges flowing with the dominant direction. An edge that points backwards is either a real feedback loop (keep it, it is information) or a declaration-order problem (reorder).

## Fixing what you see in the PNG

| What you see | Fix |
|---|---|
| Many crossing edges | Reorder declarations so connected nodes are adjacent; group them; remove transitive edges; switch the direction; if still tangled, split. |
| One node with edges to nearly everything | It is infrastructure. Collapse it into a note or remove its edges and mention it in the text. |
| Edge labels overlap or sit on nodes | Shorten labels; increase rank separation (`ranksep`, `skinparam ranksep`); move detail to a note. |
| Long thin chain | Change the direction, or wrap the chain into grouped stages (a cluster per phase). |
| Huge empty areas | Remove invisible helpers and forced ranks; let the engine pack the nodes; check for one very long label that stretches a rank. |
| Tiny text after scaling | Too many nodes for one picture. Split. |
| Boxes of very different sizes | Shorten the longest descriptions; put detail in the text around the diagram. |
| Groups overlap or nest confusingly | Use at most two levels of nesting; a node belongs to one group. |

## Layout warnings from the render tool

The tool measures the rendered SVG, counts the nodes and edges it finds in it, and prints `layout warning:` lines. Every warning needs an action.

| Warning | Meaning | Fix |
|---|---|---|
| `… px wide, more than a normal screen (1600 px)` | The reader must scroll sideways. | Switch the dominant direction to top-to-bottom; shorten labels; reduce nodes per rank by grouping; split. For a sequence diagram: fewer participants (merge or drop helpers) and shorter message text. |
| `… px tall (limit 2000 px)` | The reader must scroll far down. | Switch to left-to-right; group steps into stages; split by scenario or by area. |
| `extreme aspect ratio …` | A ribbon: one long chain or one overfull rank. | Rotate the direction; wrap a chain into rows of grouped stages; break an overfull rank by adding a grouping level. |
| `… nodes (limit 25)`, or `(limit 12)` for an ER diagram | Too much for one picture. | Split by level (an overview where each area is one node, plus one diagram per area) or by concern. An ER diagram: one diagram per area of the data model, key columns only. |
| `… edges between … nodes (… per node, limit 1.5)` | A web: the reader cannot follow one edge. | Drop transitive edges; collapse repeated infrastructure into one node or a note; split by layer or boundary. |
| `'…' has … edges (limit 7)` | A hub: one node connects to nearly everything, and its edges cross every other edge. | If it is infrastructure (logging, config, a shared client, an entry point that imports every module), collapse it into a note or one shared node and drop its edges. Otherwise split the diagram so each part shows only its share of the hub's edges. |
| `… edge crossings (limit 9)` | A tangle, although the number of nodes and edges is fine. Usually the groups cut across the flow, so the engine cannot place connected nodes near each other. | Put nodes that talk to each other into the same group; remove a group that only repeats a label; reorder declarations; draw back-edges with `constraint=false` in Graphviz. If it stays tangled, split by group. |
| `… participants (limit 8)` / `… messages (limit 30)` | A sequence diagram too large to follow. | Merge or drop helper participants; split by scenario, with errors and retries in a second diagram. |

Sequence diagrams are tall by nature and Gantt charts and timelines are wide by nature; the tool does not warn about that shape. A sequence diagram that is too wide, or a Gantt chart that is too tall, still gets a warning. The node and edge counts come from the same graph the interactive viewer uses; when the tool finds no graph (support level `basic`), it cannot count, so look at the PNG. The tool counts crossings only when no other count warning fires, and never for Mermaid, PlantUML `handwritten`, or Graphviz `style=tapered`, so look for them in those PNGs yourself.

After a fix, render again and look at the PNG again. Stop when there is no warning and the picture reads cleanly, not when the tool is merely silent.

## Shared visual style

All templates use one palette, so diagrams from different engines look related:

| Role | Fill | Border / line | Use for |
|---|---|---|---|
| Default node | `#F8FAFC` | `#334155` | ordinary components |
| Accent | `#DBEAFE` | `#2563EB` | the entry point or the subject of the diagram; one or two nodes at most |
| Data store | `#ECFDF5` | `#059669` | databases, buckets, caches |
| Async / attention | `#FEF3C7` | `#F59E0B` | queues, topics, notes, warnings |
| External / muted | `#F1F5F9` | `#94A3B8` | things outside the system |
| Group border | none | `#CBD5E1` | boundaries and clusters |
| Edge | | `#64748B` | all relations |
| Text | `#1F2937` | | labels |

Rules: white background, Helvetica or Arial, rounded boxes, no shadows, no gradients. Color carries meaning (the roles above), never decoration; a diagram that uses only the default node color is fine. C4 diagrams keep the standard C4 colors, because readers know them. In a before/after graph the colors mean added, removed, and changed instead (see [graphviz.md](graphviz.md)).
