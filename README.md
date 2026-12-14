# pr-review

An [Agent Skill](https://agentskills.io) that turns a Git diff into a
single HTML review report. Trace which paths changed, which callers
may break and which tests became easier to pass.

For example, a retry loop can turn an exception into a silent `None`.
The flowchart shows the removed exception path and the new return.
A numbered ⚠ links the change to a question for the reviewer.

![Retry loop and pagination review](tests/diff-with-bug/example-report.png)

[Install](#install) · [Run a review](#run-a-review) · [Read the report](#read-the-report) · [Generate diagrams](skills/pr-review/references/diagrams.md)

## Install

Requires Git, Python 3.12+ and Perl. Install the entire skill directory, including `scope.py`.

| Agent | Install | Run |
|---|---|---|
| Claude Code | `claude plugin marketplace add snehalvartak/pr-review`<br>`claude plugin install pr-review@pr-review` | `/pr-review:pr-review` |
| Cursor, OpenCode | `npx skills add snehalvartak/pr-review -a cursor -a opencode` | ask "review my diff with pr-review" |
| pi | `pi install git:github.com/snehalvartak/pr-review` | `/skill:pr-review` |

Without an installer, copy `skills/pr-review/` into any skills directory
your agent reads: `.agents/skills/` works for Cursor, OpenCode, and pi.

## Run a review

Open a repository in your agent. Try **“Use pr-review to review my
working tree.”** In Claude Code, run `/pr-review:pr-review`. For another
scope, append the argument or include it in your request.

| Goal | Argument | What gets compared |
|---|---|---|
| Check local edits before committing | Omit | HEAD against staged, unstaged and untracked changes combined |
| Review commits on this branch | `branch` | Common ancestor with the default branch against HEAD |
| Review a feature against a specific base | `origin/main...HEAD` | Common ancestor of the two refs against HEAD |
| Compare two exact versions | `v1.0..v1.1` | Trees at the two endpoints |

Branch and range reviews omit uncommitted edits. Use refs available
locally. For a repository without commits, the default starts from an
empty tree.

The agent returns a report link and counts. With an artifact tool, look
for a private artifact. Otherwise, find the local report with
`git rev-parse --git-path pr-review/report.html`. A later local run replaces that file.

### Portable local reports

The Python renderer assembles HTML from the agent's review items. It
reads the shared styles itself so the agent can skip loading the HTML
template. The first diagram run with `--fetch` downloads Mermaid 11.17.2
from jsDelivr, checks SHA-256 and caches it in `~/.cache/pr-review/`.
Only the library is requested. Review data stays out of that request.
Subsequent runs can work offline. Share the resulting HTML only with
people allowed to see the code.

For an air-gapped machine, supply the [pinned browser bundle](https://cdn.jsdelivr.net/npm/mermaid@11.17.2/dist/mermaid.min.js)
with `--mermaid /path/to/mermaid.min.js` instead of `--fetch`. Without a
verified bundle, the report shows source alongside the findings.
An invalid diagram falls back independently. See [step 7](skills/pr-review/SKILL.md#7-publish)
for the input example. Artifact mode retains its host renderer.

### Exclude paths

Add a
`.prreviewignore` at the repo root, one glob per line:

```
migrations/**
/docs/api/
```

Git interprets patterns as in a root .gitignore. For example, `private/`
matches at any depth and `/private/` only at the root. The helper filters
both snapshots, including tracked paths. It writes included content to Git's
object store using a temporary index. Use a commit range for sparse checkouts.

## Read the report

In a local report, search by function name or path. Select **Concerns
only** to keep items with numbered questions. The item count and
navigation chips follow both filters. **Reset** restores the full list.
Coverage totals always describe the original review. Printing includes
all items, even when a filter is active.

1. **Check coverage.** A PARTIAL report lists untouched files as skipped
   and attempted but incomplete files as unverified. Ignored paths can
   include unchanged files. Excluded changes, such as lockfiles, are
   outside the analyzed total.
2. **Follow the arrows.** For the old path, follow ordinary and dashed
   edges. For the new path, follow ordinary and thick edges. Green marks
   additions, dashed red marks removals and amber marks edits. Line
   numbers refer to the new source. Removed steps have no line number.
3. **Investigate ⚠ markers.** Each is a question to verify against the
   source. A complete review can still miss bugs. Agents without workers
   check changes in a separate pass. Other agents use up to four workers.

### Report sections

- **Flow**: a delta flowchart per function whose branches, loops,
  returns, raises, or calls changed. Surviving nodes carry line numbers.
- **Interaction**: a delta sequence diagram when the change crosses a
  component boundary (client ↔ handler, producer ↔ consumer) or depends
  on ordering.
- **Calls**: changed functions, their callers, and wiring (routes,
  middleware, flags, DI), grouped into one lane per module, with broken
  contracts and removed registrations marked.
- **Value changes**: one `old → new` row per function whose flow is the
  same but an expression, constant, or signature changed.
- **Shape changes**: a key diff (`+items −results ~total: int→str`) when a
  returned object, API payload, schema, or type changes fields.
- **Tests**: one row per weakened assertion, skip, or changed expectation
  (regenerated snapshots included).
- **No flow change**: one line per remaining file; moved code shows once
  as `(moved)`. Lockfiles and generated files are excluded and counted.
- **⚠ doubts**: up to three independent questions per item, each
  limited to ten words.

Large diffs get full diagrams for the 8 riskiest items; the rest are rows.

## Examples and references

- [Diagram guide](skills/pr-review/references/diagrams.md) with three rendered Mermaid examples
- [Report template](skills/pr-review/template.html) for the complete HTML layout
- [Test fixtures](tests/README.md) with setup commands and expected results

Download and open these sample reports in a browser. They illustrate
the diagrams and predate the coverage header.
[`diff-with-bug`](tests/diff-with-bug/example-report.html),
[`wiring-and-tests`](tests/wiring-and-tests/example-report.html).

See [`skills/pr-review/SKILL.md`](skills/pr-review/SKILL.md)
for the full process, and
[`docs/2026-08-09-guided-review-design.md`](docs/2026-08-09-guided-review-design.md)
for the design rationale.

## Contributing

Bug reports, feature requests, and pull requests are welcome — see
[`CONTRIBUTING.md`](CONTRIBUTING.md) for how to report issues and submit
changes.
