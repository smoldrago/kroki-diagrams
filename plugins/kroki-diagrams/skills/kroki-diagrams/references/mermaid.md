# Mermaid (`mermaid`)

Use for flowcharts with decisions, Gantt charts, and timelines, and when the user wants a diagram that Markdown renderers can also show inline. File extension `.mmd`. Start from `templates/flow.mmd` or `templates/timeline.mmd`.

## Shared style block

The first line of every Mermaid source sets the theme. Keep it on one line. Keep `fontFamily` at the top level: inside `themeVariables` Mermaid rejects a value with a hyphen (`sans-serif`) and the text falls back to a serif font.

```mermaid
%%{init: {"theme": "base", "fontFamily": "Helvetica, Arial, sans-serif", "themeVariables": {"fontSize": "14px", "primaryColor": "#F8FAFC", "primaryBorderColor": "#334155", "primaryTextColor": "#1F2937", "lineColor": "#64748B", "secondaryColor": "#DBEAFE", "tertiaryColor": "#F1F5F9", "clusterBkg": "#FFFFFF", "clusterBorder": "#CBD5E1"}}}%%
flowchart TB
  request([Request]) --> cache{In cache?}
  cache -- yes --> respond[Return cached value]
  cache -- no --> load[Load from database]
  load --> store[Store in cache]
  store --> respond
  classDef accent fill:#DBEAFE,stroke:#2563EB,color:#1F2937
  classDef store fill:#ECFDF5,stroke:#059669,color:#1F2937
  class request accent
  class load store
```

Roles from the palette become classes: `classDef accent …`, `classDef store …`, `classDef warn fill:#FEF3C7,stroke:#F59E0B,color:#1F2937`, applied with `class a,b accent`.

## Flowcharts

- First line after the init: `flowchart LR` or `flowchart TB`. A process with many steps reads better top to bottom; a short pipeline left to right.
- Shapes carry meaning: `([Start or end])`, `[Step]`, `{Decision?}`, `[(Database)]`, `[[Subprocess]]`.
- Every decision is a question, and every edge leaving it is labeled with an answer: `check -- yes --> next`.
- Group stages with `subgraph id [Label] … end`. A subgraph can set its own `direction LR`.
- Node ids are plain words without spaces (`build`, `deployProd`); the text goes in the brackets. Quote text that contains brackets, quotes, or keywords: `step["Call api(v2)"]`. A node id of `end` breaks the parser; use `finish`.
- Avoid edges that jump over many ranks. If a late step returns to an early one, consider "Retry" as its own node.

## Gantt charts

```mermaid
gantt
  title Database migration
  dateFormat YYYY-MM-DD
  axisFormat %b %d
  section Prepare
    Design new schema     :done, design, 2026-03-02, 5d
    Dual-write in service :active, dual, after design, 10d
  section Migrate
    Backfill old rows     :backfill, after dual, 7d
    Switch reads          :switch, after backfill, 3d
  section Clean up
    Drop old tables       :milestone, after switch, 0d
```

- One task per line: `Name :state, id, start, duration`. State is optional (`done`, `active`, `crit`, `milestone`).
- Express dependencies with `after <id>` instead of fixed dates, so the chart shows what blocks what.
- Three to five sections; a section is a phase or a team.
- Choose `axisFormat` for the span: `%b %d` for weeks, `%b %Y` for quarters.
- A Gantt chart is wide by nature; the render tool does not warn about its width. Keep `"gantt": {"useWidth": 1100}` from the template in the init line: the default is 584 px, where date labels run together and task names fall outside their bars.

## Timelines

```mermaid
timeline
  title Platform history
  2022 : Monolith on one server
  2023 : Split out the billing service : First on-call rotation
  2024 : Move to Kubernetes
  2025 : Event bus replaces nightly batch jobs
```

Use a timeline for dated events without durations. One to three events per period.

## Other Mermaid diagrams

`sequenceDiagram`, `stateDiagram-v2`, `classDiagram`, and `erDiagram` exist and render through Kroki. Prefer `plantuml` for sequence, state, and class diagrams (better layout control and full viewer support); choose the Mermaid form when the user asks for Mermaid or wants the source to render inline in Markdown.

```mermaid
erDiagram
  CUSTOMER ||--o{ ORDER : places
  ORDER ||--|{ LINE_ITEM : contains
  PRODUCT ||--o{ LINE_ITEM : "appears in"
  CUSTOMER {
    int id PK
    string email
  }
  ORDER {
    int id PK
    int customer_id FK
    string status
  }
```

## Viewer support

The interactive viewer finds nodes and edges in flowcharts, class, state, and ER diagrams on a best-effort basis, so these get a viewer by default. Invisible links (`~~~`) are not counted as edges. Sequence diagrams, Gantt charts, and timelines have no graph the tool can find: they get no viewer unless you pass `--viewer`, and then only pan and zoom.

## Common errors

| Kroki says | Cause |
|---|---|
| `No diagram type detected` | The first line (after the init line) is not a diagram keyword such as `flowchart LR`. |
| `Parse error on line N … Expecting …` | Unquoted special characters in node text, an unbalanced bracket or quote in a label, or a reserved word (`end`) used as an id. |
