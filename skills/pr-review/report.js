async function draw() {
  const engine = window.mermaid;
  if (engine) engine.initialize({
    startOnLoad: false, securityLevel: "strict", suppressErrorRendering: true,
    theme: matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "default"
  });
  for (const [i, block] of document.querySelectorAll(".graph pre").entries()) {
    try {
      if (!engine) throw new Error("Unavailable");
      const source = block.textContent;
      await engine.parse(source);
      const result = await engine.render("reviewGraph" + i, source);
      block.parentElement.innerHTML = result.svg;
    } catch {
      const note = document.createElement("strong");
      note.className = "warnc";
      note.textContent = engine ? "Invalid diagram · showing source" : "Mermaid unavailable · showing source";
      block.before(note);
    }
  }
}
draw();

function navigation() {
  const main = document.querySelector("main");
  const sections = Array.from(main.querySelectorAll("section"));
  const chips = main.querySelectorAll(".chip");
  const bar = document.createElement("div");
  bar.className = "controls";
  bar.innerHTML = `
    <input type="search" aria-label="Filter by name or path" placeholder="Filter by name or path">
    <label><input type="checkbox"> Concerns only</label>
    <output aria-live="polite"></output>
    <button type="button">Reset</button>
    <a href="#overview">Top ↑</a>`;
  main.querySelector(".top").id = "overview";
  main.prepend(bar);
  const [query, concerns] = bar.querySelectorAll("input");
  function filter() {
    let shown = 0;
    const term = query.value.trim().toLowerCase();
    sections.forEach((section, i) => {
      const match = section.querySelector("h2").textContent.toLowerCase().includes(term);
      const visible = match && (!concerns.checked || section.classList.contains("hot"));
      section.hidden = chips[i].hidden = !visible;
      if (visible) shown++;
    });
    bar.querySelector("output").textContent = shown + " of " + sections.length + " items";
  }
  function reset() {
    query.value = "";
    concerns.checked = false;
    filter();
  }
  bar.addEventListener("input", filter);
  bar.querySelector("button").addEventListener("click", reset);
  window.addEventListener("hashchange", () => {
    const target = document.getElementById(location.hash.slice(1));
    if (target?.hidden) {
      reset();
      target.scrollIntoView();
    }
  });
  filter();
}
navigation();
