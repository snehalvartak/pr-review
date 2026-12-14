# Generate diagrams for a PR review

Use this guide after the independent check. The [skill](../SKILL.md)
defines the review rules. The [HTML template](../template.html) supplies
the layout, legend and Mermaid styles.

## Pick a view

| What would the reviewer need to trace? | Primary view | Template slot |
|---|---|---|
| Which exit can this input reach? | Flow, top to bottom | `{{DELTA FLOWCHART}}` |
| Which component acts first, waits or retries? | Interaction, chronological | `{{DELTA SEQUENCE …}}` |
| Which caller or registration reaches this code? | Calls, left to right | `{{CALL GRAPH}}` |
| Did a constant, expression, field or assertion change without a new path? | Value, Shape or Tests row | Corresponding table |

Use Interaction when ordering determines correctness. A Calls graph can
still show who invokes the entry point. For a branch that also changes
a payload, add a linked Shape row and count the concern once.

## Build the graph

1. Read the whole function on each side of the filtered diff. Number
   the after source with `git show "$AFTER:src/profile.py" | cat -n`.
   For a rename, use the old path on the before side.
2. Trace one normal input and one failure or boundary input through
   each version. Record the conditions, calls and exits in order.
3. Give corresponding steps the same ID, even when lines moved.
   Mark an edited step `:::mod`. Mark a new or vanished step `:::add`
   or `:::del`. Compare edges separately. An unchanged step can gain a
   new incoming edge.
4. Put after-file lines on surviving steps. Keep removed steps unnumbered.
   Attach each independent concern to its cause with `⚠1`, `⚠2`, etc.
   Use the nearest surviving line in the concern list for a deletion.

The examples below render on their own. **When filling the template**,
copy only the graph body into the slot. Keep the template's existing
diagram declaration and class definitions. The sequence and Calls examples
use illustrative line numbers.

## Flow — one branch changes the response

In the mixed fixture, the old function returned both fields for everyone.
The new version has two exits.

```python
def profile(user):
    if user.hidden:
        return {"id": user.id}
    return {"id": user.id, "display_name": user.name}
```

```mermaid
flowchart TD
  classDef add fill:#dafbe1,stroke:#1a7f37,color:#111
  classDef mod fill:#fff8c5,stroke:#9a6700,color:#111
  a(["profile(user) · L1"])
  b{"hidden? · L2"}:::add
  c(["return id · L3"]):::add
  d(["return id, display_name · L4 ⚠1"]):::mod
  a -.-x d
  a ==> b
  b ==>|yes| c
  b ==>|no| d
```

The old direct path disappeared. The return itself survived with a
renamed key. Link the diagram to a Shape row showing `−name` for hidden
users and `−name +display_name` otherwise. An example concern is
**⚠1 L4 · Could callers still read name?**

## Interaction — acknowledgment moves after persistence

Read the red message as the old position and the green message as the
new one. The worker acknowledges once in each version. The example
assumes the write is awaited and a failed write prevents acknowledgment.

```mermaid
sequenceDiagram
  participant Q as Queue
  participant W as Worker
  participant D as Store
  Q->>W: deliver · L8
  rect rgba(248,81,73,0.12)
    W--xQ: ✗ acknowledge
  end
  W->>D: await write · L9
  rect rgba(46,160,67,0.15)
    W->>Q: acknowledge · L10 ⚠1
  end
```

**⚠1 L10 · Could redelivery duplicate a completed write?** Check the
write's idempotency before keeping this concern. Use `par` only for
actual concurrency. Use `alt` for mutually exclusive paths.

## Calls — a route bypasses a guard

```mermaid
flowchart LR
  classDef del fill:#ffebe9,stroke:#cf222e,stroke-dasharray:5 4,color:#111
  classDef lane fill:#8b949e0a,stroke:#8b949e88,stroke-dasharray:3 3
  subgraph api["app.py"]
    r(["GET /admin/export · L9 ⚠1"])
    g(["require_admin"]):::del
    h["export_users · L10"]
  end
  subgraph util["export.py"]
    t["to_csv · L1"]
  end
  r -.-x g
  g -.-x h
  r ==> h
  h --> t
  class api,util lane
```

**⚠1 app.py:9 · Can non-admin users now export records?** The deleted
node represents this registration. It makes no claim about other uses
of the guard. Keep the weakened authorization assertion in Tests.

## Check the rendered report

- Follow the old path using unchanged and removed edges. Repeat with
  unchanged and added edges for the new path. Verify both against source.
- Keep each Flow or Interaction within 15 nodes or messages. Collapse
  unchanged spans first. Preserve changed exits and numbered concerns.
- Use short alphanumeric Mermaid IDs. Avoid `end` as an ID. HTML-escape
  `&`, `<` and `>` in inserted text and encode quotes in Mermaid labels
  as `#quot;`. Leave Mermaid arrows intact.
- Give each HTML target a unique ID. For example, link
  `#f-profile-profile` to `#s-profile-profile`. Use a distinct suffix
  for a secondary Value row. Click each chip and check its destination.
- Verify every graph renders, including those below the fold. If the
  local page shows raw Mermaid, check CDN access. If only one diagram
  fails, check duplicate declarations, quotes and unmatched blocks.
- Confirm analyzed + skipped + unverified equals the included file count.
  A missing check requires a partial report. Keep coverage zeros visible.
