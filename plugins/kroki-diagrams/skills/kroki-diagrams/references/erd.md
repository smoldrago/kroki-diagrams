# ERD (`erd`)

Use for a compact entity-relationship diagram of tables and their relations. File extension `.erd`. Start from `templates/data-model.erd`. Choose `mermaid` `erDiagram` instead (see [mermaid.md](mermaid.md)) when the reader needs crow's-foot notation or column types.

## Syntax

```erd
title {label: "Library data model", size: "18", font: "Helvetica"}
entity {bgcolor: "#F8FAFC", border-color: "#334155", font: "Helvetica", size: "12"}
header {bgcolor: "#DBEAFE", color: "#1F2937", font: "Helvetica", size: "13"}
relationship {color: "#64748B", font: "Helvetica", size: "10"}

[member]
*id
name
email

[loan]
*id
+member_id
+book_id
due_on

[book]
*id
title
isbn

member 1--* loan {label: "borrows"}
book 1--* loan {label: "is lent as"}
```

- The four lines at the top are the shared style. Keep them first, before any entity.
- `[name]` starts an entity. Each following line is an attribute.
- `*` marks a primary key, `+` a foreign key, `*+` a column that is both.
- Relations come after all entities: `left CARD--CARD right`, with an optional `{label: "…"}`.
- Cardinalities: `1` exactly one, `?` zero or one, `*` zero or more, `+` one or more.
- Entity names with spaces or punctuation need backticks or quotes: `` `order item` ``.

## What to include

- The entities the question is about, up to about 10. A whole schema of 60 tables is not a diagram; draw one per bounded context.
- Key columns always (`*`, `+`). Other columns only when they explain the model (a status, a type discriminator). Leave out audit columns such as `created_at` and `updated_at`.
- Join tables of pure many-to-many relations can be drawn as a `*--*` relation instead of an entity, unless they carry their own data.
- Name tables and columns exactly as the schema or the ORM models name them.
- Read the real schema (migrations, DDL, ORM models). Do not guess cardinalities; if the source does not say, state the assumption in the report.

## Layout

`erd` lays out with Graphviz and offers little control. The order of entities in the file matters most: put the central entity first and its neighbors next. If the picture is tangled, the diagram has too many entities; split it by area and repeat the shared entity in both parts.

## Common errors

| Kroki says | Cause |
|---|---|
| `unexpected "["` or `expecting …` with line and column | A syntax error at that position; often an unbalanced bracket or a malformed relation line. |
| `Unknown entity '…' in relationship` | The relation names an entity that is not declared, or the spelling differs. |
