# PlantUML (`plantuml`)

Use for sequence, component, state, and class diagrams. File extension `.puml`. Every source starts with `@startuml` and ends with `@enduml`.

## Shared style block

Put this at the top of every PlantUML source (the templates already contain it, with the element blocks they need):

```plantuml
@startuml
skinparam backgroundColor #FFFFFF
skinparam shadowing false
skinparam defaultFontName Helvetica
skinparam defaultFontSize 13
skinparam roundCorner 8
skinparam ArrowColor #64748B
skinparam ArrowFontColor #334155
skinparam ArrowFontSize 12
skinparam component {
  BackgroundColor #F8FAFC
  BorderColor #334155
  FontColor #1F2937
}
component Example
@enduml
```

Add one `skinparam <element> { BackgroundColor … BorderColor … }` block per element type you use (`rectangle`, `database`, `queue`, `class`, `state`, `note`), with the colors from the palette in [readability.md](readability.md). Color a single element inline with `#DBEAFE;line:2563EB` after its declaration.

## Sequence diagrams

Start from `templates/sequence.puml`.

- Declare participants explicitly, in the order of first use from left to right: the actor first, stores and queues last. Use the right shape: `actor`, `participant`, `database`, `queue`.
- Give long names an alias: `participant "Order API" as api`. Accent the subject with a color after the alias: `participant "Order API" as api #DBEAFE`.
- `->` is a call, `-->` is a return, `->>` is an asynchronous message. Do not draw a return for every call; draw the returns that carry information.
- Use `activate` / `deactivate` only on the one or two participants whose work matters.
- Group with `alt` / `else`, `opt`, `loop`, `par`, and `group Label`. Keep nesting to two levels.
- Split a long flow with `== Phase name ==` dividers, or into two diagrams.
- Number steps with `autonumber` when the text around the diagram refers to them.
- A note explains one non-obvious thing: `note right of api : Idempotent by order id`.

```plantuml
@startuml
skinparam shadowing false
actor User as user
participant "Web App" as web
participant "Auth API" as auth
database "Users DB" as db

user -> web : Submit login form
web -> auth : POST /sessions
auth -> db : Find user by email
db --> auth : User row
alt password matches
  auth --> web : 201 session token
  web --> user : Dashboard
else wrong password
  auth --> web : 401
  web --> user : Error message
end
@enduml
```

A sequence diagram grows downwards; that is normal. It becomes a problem when it grows sideways: more than about 6 participants means some of them are helpers that can be merged or dropped.

## Component diagrams

Start from `templates/components.puml`.

- Set the direction first: `left to right direction` (flows) or `top to bottom direction` (layers).
- Group with `rectangle "Name" { … }` or `package "Name" { … }`.
- `-->` is a dependency or call; `..>` is a weak or asynchronous relation. Label with a verb.
- The arrow length is a layout hint: `->` keeps nodes on the same rank, `-->` puts the target on the next rank, `--->` two ranks away.
- Direction hints fix single misplaced nodes: `-up->`, `-down->`, `-left->`, `-right->`. They are named for the default top-to-bottom layout. With `left to right direction` the picture is rotated: `-down->` puts the target to the right, `-right->` puts it below, `-up->` to the left, `-left->` above.
- `a -[hidden]-> b` adds an invisible edge to pull two nodes into order. Use at most a few; if you need many, the diagram is too big.
- `together { … }` keeps a set of nodes adjacent.
- Spacing: `skinparam nodesep 40` (between siblings) and `skinparam ranksep 60` (between ranks).
- Do not use `skinparam linetype ortho` when edges have labels; the labels drift away from their edges.

## State diagrams

```plantuml
@startuml
skinparam shadowing false
skinparam state {
  BackgroundColor #F8FAFC
  BorderColor #334155
}
[*] --> Pending : order placed
Pending --> Paid : payment captured
Pending --> Cancelled : timeout or user cancels
Paid --> Shipped : parcel handed over
Shipped --> Delivered : carrier confirms
Paid --> Refunded : refund requested
Delivered --> [*]
Cancelled --> [*]
Refunded --> [*]
@enduml
```

Label every transition with its trigger. Use composite states (`state Active { … }`) only when several states share transitions.

## Class diagrams

```plantuml
@startuml
skinparam shadowing false
skinparam classAttributeIconSize 0
skinparam class {
  BackgroundColor #F8FAFC
  BorderColor #334155
}
hide empty members
interface PaymentGateway {
  +charge(amount, token)
}
class StripeGateway
class OrderService {
  +place(order)
}
PaymentGateway <|.. StripeGateway
OrderService --> PaymentGateway : uses
@enduml
```

Show only the members that explain the relation; `hide empty members` removes empty compartments. `<|--` inheritance, `<|..` implementation, `*--` composition, `o--` aggregation, `-->` use.

## Common errors

| Kroki says | Cause |
|---|---|
| `Syntax Error? (Assumed diagram type: sequence)` | A line that PlantUML cannot parse in any diagram type; often a component keyword inside a sequence diagram or the reverse. The line number points at it. |
| `Syntax Error?` on a line with a name | A name with spaces or punctuation needs quotes and an alias: `component "Order API" as api`. |
| Elements appear twice | The same thing was declared under two names (label in one place, alias in another). Use the alias everywhere. |
| A label shows a bullet, a heading, or bold text you did not ask for | PlantUML reads labels as Creole markup: a line that starts with `*`, `#` or `=`, and `**text**` or `//text//`, are formatting. Reword the label, or put `~` before the character (`~*`, `~#`, `~**`, `~//`). `~` does not work for `=`; write `<U+003D>` instead. |
