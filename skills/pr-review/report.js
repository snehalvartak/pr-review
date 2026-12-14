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
