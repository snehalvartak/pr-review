"""Build a portable local review from compact agent output."""
import argparse
import base64
import hashlib
from html import escape
import json
from pathlib import Path
import re
import sys
from tempfile import NamedTemporaryFile
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent
VERSION = "11.17.2"
DIGEST = "581ed7d74bd9048d0e3a91363927d72ef22942d7722546b27f7cc29e35390eb8"
CACHE = Path.home() / ".cache" / "pr-review" / f"mermaid-{VERSION}.js"
TEMPLATE = (HERE / "template.html").read_text(encoding="utf8")
GRAPHS = {"flow": "flowchart TD", "calls": "flowchart LR", "interaction": "sequenceDiagram"}
ROWS = {"value", "shape", "tests", "rest", "more", "wiring"}


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(data)
    Path(tmp.name).replace(path)


def library(path, fetch):
    if fetch and not path.exists():
        url = f"https://cdn.jsdelivr.net/npm/mermaid@{VERSION}/dist/mermaid.min.js"
        with urlopen(url, timeout=20) as response:
            data = response.read(10_000_000)
        if hashlib.sha256(data).hexdigest() != DIGEST:
            raise ValueError("Mermaid download checksum mismatch")
        write(path, data)
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != DIGEST:
        raise ValueError("Mermaid checksum mismatch")
    return base64.b64encode(data).decode("ascii")


def diagram(kind, source):
    header = GRAPHS[kind]
    styles = TEMPLATE.split(header + "\n", 1)[1].split("{{", 1)[0]
    body = source.strip().removeprefix(header).strip()
    if not body or "%%" in body or re.search(
            r"(?im)(?:^|;)\s*(?:click\b|links?\b|---|classDef\b)", body):
        return '<p class="warnc">Unsupported diagram. Check source.</p><pre>' + escape(body) + '</pre>'
    return '<div class="graph"><pre>' + escape(header + "\n" + styles + body) + '</pre></div>'


def build(review, bundle=""):
    def number(key):
        n = review[key]
        if type(n) is not int or n < 0:
            raise ValueError(f"Invalid {key}")
        return n

    title = escape(review["scope"])
    skipped = review.get("skipped", {})
    unverified = review.get("unverified", {})
    if skipped.keys() & unverified.keys():
        raise ValueError("Duplicate incomplete file")
    analyzed = number("analyzed")
    files = number("files")
    if analyzed + len(skipped) + len(unverified) != files:
        raise ValueError("Coverage does not sum to files")
    status = "PARTIAL" if skipped or unverified else "Complete"
    coverage = (f"{status} · {analyzed}/{files} analyzed · {len(skipped)} skipped · "
                f"{len(unverified)} unverified · {number('ignored')} ignored paths")
    reasons = "".join(f'<div class="warnc">{state} · {escape(p)} · {escape(r)}</div>'
                      for state, group in [("Skipped", skipped), ("Unverified", unverified)]
                      for p, r in group.items())
    sections, chips = [], []
    count = flows = wiring = values = tests = 0
    if not review["items"] and analyzed:
        raise ValueError("Missing review items")
    for i, item in enumerate(review["items"]):
        kind, name, loc, body, doubts = item
        if kind not in GRAPHS and kind not in ROWS:
            raise ValueError(f"Unknown item kind {kind}")
        if not isinstance(doubts, list):
            raise ValueError("Expected list of concerns")
        flows += kind in ("flow", "interaction", "more")
        wiring += kind == "wiring"
        values += kind in ("value", "shape")
        tests += kind == "tests"
        count += len(doubts)
        label = escape(name)
        badge = f' <span class="warnc">⚠ {len(doubts)}</span>' if doubts else ""
        chips.append(f'<a class="chip" href="#item-{i}">{label}{badge}</a>')
        content = diagram(kind, body) if kind in GRAPHS else f'<code>{escape(body)}</code>'
        issues = "".join(f'<li><b>⚠{j}</b><span class="loc">{escape(line)}</span>'
                         f'<span>{escape(text)}</span></li>'
                         for j, (line, text) in enumerate(doubts, 1))
        hot = "hot" if doubts else ""
        sections.append(f'<section id="item-{i}" class="{hot}"><h2>{kind.title()} · '
                        f'<code>{label}</code><span class="loc">{escape(loc)}</span>{badge}</h2>'
                        f'{content}<ol class="doubts">{issues}</ol></section>')
    if flows - sum(x[0] == "more" for x in review["items"]) > 8:
        raise ValueError("Use more rows after eight diagrams")
    summary = (f"{flows} flows · {wiring} wiring · {values} value/shape · {tests} tests · ⚠ {count}")
    stats = f"{files} files · +{number('added')} −{number('deleted')} · {summary} · {number('excluded')} excluded"
    css = TEMPLATE.split("<style>", 1)[1].split("</style>", 1)[0]
    legend = TEMPLATE.split('<div class="legend">', 1)[1].split('</div>', 1)[0]
    runtime = (HERE / "report.js").read_text(encoding="utf8")
    script = ""
    if bundle:
        license_text = escape((HERE / "MERMAID-LICENSE.txt").read_text(encoding="utf8"))
        script = (f'<template>{license_text}</template>'
                  f'<script src="data:text/javascript;base64,{bundle}"></script>')
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline' data:; style-src 'unsafe-inline'; img-src data:">
<title>{title}</title><style>{css}
main,section,.top {{min-width:0;overflow-wrap:anywhere}} pre {{white-space:pre-wrap}}
.controls {{position:sticky;top:0;z-index:2;background:var(--bg);display:flex;
  align-items:center;flex-wrap:wrap;gap:8px 14px;padding:10px 0;border-bottom:1px solid var(--line)}}
.controls input[type=search],button {{background:var(--panel);color:var(--ink);font:inherit;
  border:1px solid var(--line);padding:6px 10px;border-radius:6px;max-width:100%}}
.controls a {{color:inherit;margin-left:auto}} button {{cursor:pointer}}
.controls output {{color:var(--mute)}} [hidden] {{display:none!important}}
section,#overview {{scroll-margin-top:90px}} section:target {{outline:2px solid var(--mod)}}
@media(max-width:650px) {{.controls {{position:static}} section {{scroll-margin-top:8px}}}}
@media print {{.controls,.chips {{display:none}} section[hidden] {{display:grid!important}}}}
</style><main><div class="top"><h1>{title}</h1><div class="meta">{stats}</div>
<div class="meta">{coverage}</div>{reasons}<div class="legend">{legend}</div>
<nav class="chips">{''.join(chips)}</nav></div>{''.join(sections)}</main>
{script}<script>{runtime}</script></html>""", summary + " · " + coverage


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("review", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--mermaid", type=Path, default=CACHE)
    parser.add_argument("--fetch", action="store_true", help="Cache pinned Mermaid if missing")
    args = parser.parse_args()
    review = json.loads(args.review.read_text(encoding="utf8"))
    bundle = ""
    if any(item[0] in GRAPHS for item in review["items"]):
        try:
            bundle = library(args.mermaid, args.fetch)
        except (OSError, ValueError) as exc:
            print(f"Diagram source only ({exc}). Use --fetch or supply --mermaid.", file=sys.stderr)
    page, summary = build(review, bundle)
    write(args.output, page.encode())
    print(summary)


if __name__ == "__main__":
    if sys.version_info < (3, 12):
        sys.exit("pr-review requires Python 3.12 or newer")
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError) as exc:
        sys.exit(f"Cannot build report: {exc}")
