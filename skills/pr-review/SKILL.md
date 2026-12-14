---
name: pr-review
description: Use when reviewing AI-generated code changes (a diff, working tree changes, or a branch) and the reviewer needs to see quickly how control flow changed — new branches, loops, early returns, removed error paths, changed call contracts, rewired routes or handlers, weakened tests — rather than read an explanation of the diff.
compatibility: Requires Git, Python 3.12+ and Perl. Uses subagents and an HTML artifact tool when the agent has them; works without either.
---

# PR Review

## Overview

The reviewer already has the diff. What they lack is the *shape* change:
which paths through the code are new, which are gone, and where a caller's
assumptions just broke. This skill renders that as one page of delta
diagrams — before and after merged into a single graph, color-coded —
with independently-found doubts pinned to the nodes that cause them.

**Visuals, not prose.** No summaries, no "why", no restated diff hunks.
Keep labels, locations, coverage and short doubts visible.

## Scope

From the repository root, run the installed skill's `scope.py` once with
Python 3.12+. Use its absolute path. Stop on failure and report the error.
Save the three output fields as BEFORE, AFTER and IGNORED.

- Default: `python3 "$SKILL_DIR/scope.py"` snapshots the working tree
  including staged, unstaged and untracked files, even before the first commit.
- Branch: use `git symbolic-ref --short refs/remotes/origin/HEAD`,
  falling back to main then master. Pass `"<default>...HEAD"`.
- Custom: pass one quoted range, e.g. `"A..B"` for endpoints or
  `"A...B"` for the merge base with B as the tip.

Every DIFF below means `git diff <options> "$BEFORE" "$AFTER"`.
Read full source with `git show "$BEFORE:<old-path>"` and
`git show "$AFTER:<new-path>"`. Use these filtered trees throughout,
including caller searches and independent checks. Treat absent sides as empty.

Empty diff, or nothing left after step 1 → say so, stop.

## Process

### 1. Filter

Drop from everything below, and count as "excluded" in the header:
lockfiles, vendored deps, minified/bundled output, binaries, and generated
files (a `generated`/`do not edit` header, `*.pb.*`, `*_gen.*`,
`dist/`/`build/`). **Not** snapshots or golden files — regenerated
expectations are Tests rows (step 3).

The helper applies the root .prreviewignore with Git's ignore matcher
before snapshotting content. Never reintroduce ignored paths. IGNORED
counts matching paths across both trees, including unchanged files.
Report it separately. X counts only additional changed files dropped
in this step. Omit those files from file and line totals and later DIFFs
using quoted literal exclusions after the revisions, one per path:
`-- ':(top,literal,exclude)path'`. Start with name/status and numstat.

### 2. Detect moves

A piped `git diff` prints no move markers unless color is forced, so run
the scope's `DIFF` with pinned move colors and turn them into text:

```sh
git -c color.diff.oldMoved='bold magenta' -c color.diff.newMoved='bold cyan' \
  diff -M --color=always --color-moved=plain --color-moved-ws=allow-indentation-change \
  <DIFF revs> [-- <exclusions>] \
  | perl -pe 's/^\e\[1;35m-/-MOVED /; s/^\e\[1;36m\+/+MOVED /; s/\e\[[0-9;]*m//g'
```

Use the same BEFORE and AFTER tree IDs for every scope.
`-MOVED`/`+MOVED` lines are relocated code; `rename from`/`rename to`
headers are moved files. No `-C`: a copy is new code, not a move — the
original still exists. Code that was moved (renamed file, function
relocated, helper extracted) is **one** change, not a delete plus an add:

- Moved unchanged → a Rest line: `a.py:fn → b.py:fn (moved)`.
- Moved and edited → classify it as below, diffing against the *old*
  body; header gets `moved from a.py:10`.
- Extracted helper → the parent's chart shows the call as a `mod` node
  `helper() · L40`; the helper gets its own chart only if its body is
  not a verbatim move.

### 3. Classify every change

For each changed function/method, read its **full before and after
source** (see Scope) — never draw from the hunk alone. Choose one primary representation per change. Prefer Interaction over Flow
when both apply. Also show distinct Shape, Value or Wiring effects as linked
rows or edges (e.g. a new branch that drops a response field). Check the
item once across all effects and count its doubts once.

| Bucket | Test | Rendered as |
|---|---|---|
| **Flow** | Branches, loops, returns, raises/throws, try/catch, awaits, or calls added/removed/reordered | Delta flowchart |
| **Interaction** | The changed flow crosses a component boundary (HTTP client ↔ handler, producer ↔ consumer, emit ↔ listener) or its correctness depends on ordering/concurrency (awaits, locks, parallel tasks, retries across a call) | Delta sequence diagram |
| **Wiring** | Code outside functions that changes *what runs*: route/handler tables, middleware or decorator registration, DI bindings, feature flags, cron/queue subscriptions, exported entry points | Nodes and edges in the Calls graph |
| **Value** | Same flow; an expression, constant, default arg, config value, or signature changed | One row: old → new |
| **Shape** | A returned object, API request/response, event payload, DB schema, or struct/type gained, lost, renamed, or retyped fields | One row: key diff `+new −old ~retyped` |
| **Tests** | Test files, snapshots, golden files | Rows for weakened assertions only (see below) |
| **Rest** | Formatting, renames, comments, imports, docs, pure moves | One line: path +a −d |

New functions are **Flow** (all nodes `add`) unless straight-line.
Deleted functions: one `del` node in the Calls graph, no chart, plus any
call sites still referencing it.

**Tests** — list only changes that make a test able to pass where it
previously couldn't. AI edits do this to get green:
- assertion deleted, or made looser (`==` → `in`/`>=`, exact → `ANY`, `assertRaises` removed)
- expected value changed (flag ⚠ if the new value merely matches the changed code)
- test skipped, xfail'd, commented out, or its setup mocks out the code under test
- `try/except` or `catch` wrapped around the call under test
- snapshot/golden files regenerated → one row per group
  (`12 .snap files updated`); ⚠ if the code they capture changed in the
  same diff

New tests and strengthened assertions → one Rest line for the file.

### 4. Find callers

For every Flow/Interaction/Value/Shape item whose return values, raised
errors, params, fields, or side effects changed, grep its call sites. These feed
the Calls graph and the independent check.

### 5. Independent check

Batch up to five related Flow/Interaction/Value/Shape/Wiring items or
five Tests rows per worker. Run at most four workers concurrently, or
fewer if the host requires it. Queue remaining batches. Require a separate
result per item. Retry missing results with the separate pass below.
Give each worker only: before source, after source
with line numbers (`git show … | cat -n`), call sites (for Tests: the old and new test
plus the code under test).
**Not** the conversation, the intent, or your diagram — independence is
the point.

No subagent tool (e.g. pi)? Run each check yourself as a separate pass
*before* drawing: read only the before/after source and callers, write the
doubts down, then move on. Weaker than a fresh context, still better than
checking against your own diagram.

Ask it to return doubts only, each as `L<line> | ≤10 words` (`path:line`
when the item spans files, e.g. Wiring), max 3, ranked by impact, or
`clean`. Lines are **after-file** lines; for removed code, cite the
nearest surviving line. Correctness only: edge cases, error paths,
off-by-one, null/None, contract breaks at call sites, ordering/races,
tests that no longer test anything. No style.

### 6. Draw

See [Generating diagrams](references/diagrams.md) for worked examples,
slot instructions and a rendering checklist.

For local reports skip reading template.html. Write compact input as in
step 7. Only artifact mode needs the HTML template.

**Delta flowchart** (Flow; `flowchart TD`): a single graph that is the
*union* of before and after.

| Element | Syntax |
|---|---|
| Node unchanged | `A["label · L12"]` |
| Node added | `A["label · L12"]:::add` |
| Node removed | `A["label"]:::del` (no line — it's gone) |
| Node changed in place | `A["new label · L12"]:::mod` |
| Edge unchanged / added / removed | `-->` / `==>` / `-.-x` |
| Branch condition | `A{"cond · L8"}` — ≤3 words, diamonds grow fast |
| Entry / exit | `A(["name(args) · L6"])` / `A(["return x · L20"])` |

**Delta sequence diagram** (Interaction; `sequenceDiagram`): participants
are components (functions, services, queues), not lines of code.

| Element | Syntax |
|---|---|
| Message unchanged | `A->>B: label · L12` |
| Message added | wrap in `rect rgba(46,160,67,0.15)` … `end` |
| Message removed | `A--xB: ✗ label` wrapped in `rect rgba(248,81,73,0.12)` … `end` |
| Concurrency | `par` / `and` / `end` blocks; `loop`, `alt`, `opt` as needed |

Rules for both:
- Every surviving node/message carries its after-file line number —
  conditions, entries, and route nodes included. This is how the reader
  jumps to the diff, and how a wrong graph gets caught. Removed nodes
  carry none.
- Labels ≤5 words, code-ish (`raise_for_status`, `retry ≤3`), no sentences.
- Show removed exits explicitly (`raise to caller`, `return 404`) — a
  vanished error path is the most-missed change in AI diffs.
- ≤15 nodes/messages. Collapse untouched stretches: `["… 8 lines"]`.
- Append `⚠n` to the label each doubt anchors to; list doubt text under
  the diagram.
- Node IDs are short and alphanumeric (`n1`, `ret`); never `end`, which
  fails the whole diagram.

**Artifact HTML only: escape everything you fill in** — code reaches labels, table cells,
doubts, and headings alike: `&` → `&amp;`, `<` → `&lt;`, `>` → `&gt;`
everywhere (unescaped, `List<String>` vanishes as a tag). Inside Mermaid
labels also `"` → `#quot;`; a bare `"` fails the whole diagram.

**Artifact anchor IDs** (`f-…`, `t-…`, `s-…`) are path + name, slugged
(`f-src-api-orders-create`), so same-named functions in different files
(`main`, `__init__`) don't collide.

**Calls graph** (`flowchart LR`; include if any changed function has
callers, any function was deleted, or any Wiring changed; doubts from
Wiring items go under it): changed functions, their direct callers,
and Wiring entry points as stadium nodes (`R(["GET /orders"])`,
`F(["flag new_checkout"])`, `M(["auth middleware"])`). Color by delta as
above; a removed registration is a `del` node or `-.-x` edge. Label a
caller edge only when its contract changed: `C -->|"may get None ⚠"| F`
or `C -->|"loses .total ⚠"| F`. When nodes span 2+ modules, group each
module in a lane: `subgraph api["src/api"]` … `end`, then
`class api,web lane` — lanes only, no nesting.

**Large diffs**: full diagrams for at most **8** Flow/Interaction items —
the top 8 by ⚠ count, then by node delta. The rest go in the "More flows"
table as one row each (fn, file:line, nodes +a −d, ⚠ text). Every item
still gets its independent check.

**Order**: diagram sections by ⚠ count desc, then node delta. Header chips
follow the same order and include Value, Shape, and Tests rows with ⚠;
Wiring chips link to `#calls`.

**Header counts** skip zeros and excluded files:
`N files · +a −d · F flows · R wiring · V value/shape · T tests · ⚠ K · X excluded`.

Always show file coverage, including zeros. For each included file,
count it as analyzed only when classification and all applicable checks
finished. Otherwise mark it unverified if attempted or skipped if untouched.
List incomplete paths with a short reason. These three counts must sum to N.
If any are incomplete, mark the report and chat count line PARTIAL.
A missing check is never clean. Show IGNORED as a separate path count.

### 7. Publish

- **Artifact tool available** (Claude Code / claude.ai): load
  `artifact-design` (the tool requires it; the template already follows
  its contract), then publish with `icon: "flow"`.
- **Local report**: write UTF-8 JSON to a private temporary file. Use
  raw text (no HTML escaping), JSON escapes for newlines and quotes, and
  `#quot;` for quotes inside Mermaid labels. Example:

```json
{"scope":"HEAD vs working tree","files":1,"added":3,"deleted":1,
 "analyzed":1,"ignored":0,"excluded":0,
 "items":[["flow","profile","profile.py:1","a([\"profile · L1\"]) ==> b{\"hidden? · L2\"}:::add\nb ==>|yes| c([\"return id · L3\"]):::add\nb ==>|no| d([\"return display_name · L4 ⚠1\"]):::mod\na -.-x d",[["L4","Could callers still read name?"]]],
 ["shape","profile","profile.py:4","−name +display_name",[]]]}
```

Each item is [kind, name, location, body, [[location, doubt], ...]].
Supply ordered items. For flow, calls and interaction give only Mermaid
body lines without declaration or classDef. For value, shape, tests,
rest, wiring (one per registration change) and more use plain text.
Optional skipped and unverified objects map file paths to reasons.
Run from the repo root, using the installed skill directory:

```sh
python3 "$SKILL_DIR/render.py" "$INPUT" "$(git rev-parse --git-path pr-review/report.html)" --fetch
```

Omit --fetch when network access is disabled. If the renderer warns
that only source is available, mention it in the reply. Remove temporary
input after success. Use the printed counts and link the local file.

Chat reply: the link and one line —
`F flows · R wiring · V value/shape · T tests · K ⚠ · A/N files analyzed`.

## Common Mistakes

| Mistake | Fix |
|---|---|
| `git diff HEAD` for the default scope | Use scope.py to include untracked files and apply ignore rules |
| `--color-moved` on piped output | No markers without `--color=always`; use the step 2 pipeline |
| A bare `"` in a Mermaid label, or a node named `end` | `#quot;`; short alphanumeric IDs |
| Drawing before and after as two graphs | One merged graph; color carries the delta |
| Drawing from the hunk | Read full before/after source; hunks hide the surrounding branches |
| Flowchart for a one-expression change | That's a Value row |
| Missing the removed error path | Draw the old exit as a `del` node with a `-.-x` edge |
| Nodes without line numbers | Every surviving node gets `· L<n>` |
| Route/flag/middleware change filed under Rest | That's Wiring — it changes what runs; put it in the Calls graph |
| Test edits filed under Rest, or snapshots excluded as generated | Weakened assertions, skips, and changed expectations (snapshots included) get Tests rows |
| Moved code shown as delete + add | Detect moves first; diff the moved body against its old self |
| Flowchart for a client↔server or producer↔consumer change | Use a sequence diagram |
| 30 full diagrams on one page | Top 8 drawn; the rest are "More flows" rows |
| Charting lockfiles or generated code | Exclude; count them in the header; honor `.prreviewignore` |
| Returned dict/payload keys changed, filed as Value | Shape row with a key diff; label the caller edge with what it loses |
| Adding a summary, "why", or diff excerpt | The reader has git; the page is diagrams, rows, and ⚠ lines only |
| Giving the subagent intent or your graph | Before/after source + callers only |
| Doubts phrased as confirmed bugs, or >3 per item | ≤3, ranked, ≤10 words, stated as doubts |
| Narrating the report in chat | Link + one count line |
