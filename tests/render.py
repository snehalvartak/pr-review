"""Run with python3 tests/render.py [path/to/mermaid.min.js]."""
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

skill = Path(__file__).resolve().parents[1] / "skills/pr-review"
guide = (skill / "references/diagrams.md").read_text()
graphs = re.findall(r'```mermaid\n(.*?)```', guide, re.S)
assert len(graphs) == 3
items = [[kind, "profile", "profile.py:1",
          "\n".join(line for line in graph.splitlines() if not line.strip().startswith("classDef")),
          [["L4", "Check name?"]]]
         for kind, graph in zip(["flow", "interaction", "calls"], graphs)]
items.insert(1, ["flow", "broken", "b.py:2", "a -->  [", []])
items.append(["value", "page", "p.py:1", "</code><script>alert(1)</script>", []])
review = dict(scope="review <local>", files=3, added=5, deleted=2, excluded=0,
              ignored=1, analyzed=2, skipped={"b.py": "budget"}, items=items)
with tempfile.TemporaryDirectory() as folder:
    data = Path(folder) / "in.json"
    out = Path(folder) / "report.html"
    cmd = [sys.executable, skill / "render.py", data, out, "--mermaid"]
    data.write_text(json.dumps(review))
    missing = Path(folder) / "missing"
    subprocess.run(cmd + [missing], check=True)
    page = out.read_text()
    assert "PARTIAL" in page and "<script>alert" not in page
    assert 'src="https:' not in page
    missing.write_text("bad")
    result = subprocess.run(cmd + [missing], check=True, capture_output=True)
    assert b"checksum mismatch" in result.stderr and out.read_text() == page
    data.write_text(json.dumps(dict(review, analyzed=3)))
    assert subprocess.run(cmd + [missing], capture_output=True).returncode
    assert out.read_text() == page
    if len(sys.argv) > 1:
        from playwright.sync_api import sync_playwright
        import shutil
        data.write_text(json.dumps(review))
        subprocess.run(cmd + [sys.argv[1]], check=True)
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
            tab = browser.new_page(offline=True)
            requests = []
            tab.on("request", lambda req: requests.append(req.url[:50]))
            tab.set_content(out.read_text())
            tab.wait_for_selector(".graph svg", timeout=5000)
            tab.wait_for_function("document.querySelectorAll('.graph svg').length === 3", timeout=5000)
            assert tab.locator(".graph strong").count() == 1
            assert not any(url.startswith("http") for url in requests)
            search = tab.get_by_role("searchbox")
            search.fill("p.py")
            assert tab.locator("section:visible").count() == 1
            tab.get_by_role("checkbox").check()
            assert tab.locator("output").inner_text() == "0 of 5 items"
            tab.get_by_text("Reset", exact=True).click()
            tab.get_by_role("checkbox").check()
            assert tab.locator(".chip:visible").count() == 3
            tab.locator(".chip:visible").last.click()
            assert tab.locator("section:target h2").inner_text().startswith("Calls")
            tab.get_by_text("Reset", exact=True).click()
            assert tab.locator("section:visible").count() == 5
            browser.close()
