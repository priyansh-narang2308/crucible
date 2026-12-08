// Crucible Live Lab, static edition: runs the hidden tests in the visitor's browser with Pyodide.
(function () {
  const PYODIDE = "https://cdn.jsdelivr.net/pyodide/v0.26.4/full/";
  let ready = null;
  let busy = false;

  function status(html, kind) {
    const el = document.getElementById("lab-engine-status");
    if (!el) return;
    el.className = "card " + (kind === "ok" ? "result-card ok" : kind === "bad" ? "result-card bad" : "lab-loading");
    el.style.padding = "12px 16px";
    el.innerHTML = html;
  }

  function loadScript(src) {
    return new Promise((resolve, reject) => {
      const s = document.createElement("script");
      s.src = src; s.onload = resolve; s.onerror = () => reject(new Error("could not load " + src));
      document.head.appendChild(s);
    });
  }

  async function boot() {
    const t0 = performance.now();
    status('<div class="spinner"></div>Loading Python (Pyodide) in your browser...');
    await loadScript(PYODIDE + "pyodide.js");
    const py = await loadPyodide({ indexURL: PYODIDE });
    status('<div class="spinner"></div>Installing pytest and Jinja2...');
    await py.loadPackage(["micropip", "jinja2"]);
    await py.runPythonAsync("import micropip\nawait micropip.install(['pytest==8.3.3'])");
    status('<div class="spinner"></div>Loading pallets/click and the task files...');
    const [bundle, engine] = await Promise.all([
      fetch("lab/bundle.json").then(r => r.text()),
      fetch("lab/lab_browser.py").then(r => r.text()),
    ]);
    py.FS.mkdirTree("/crucible");
    py.FS.writeFile("/crucible/bundle.json", bundle);
    py.FS.writeFile("/crucible/lab_browser.py", engine);
    py.runPython("import sys; sys.path.insert(0, '/crucible'); import lab_browser");
    const secs = ((performance.now() - t0) / 1000).toFixed(1);
    status(`<span class="badge badge-pass">READY</span>&nbsp; Python 3.12 (Pyodide ${py.version}) and pytest 8.3.3 are running in your browser (loaded in ${secs} s). Choose an implementation below.`, "ok");
    return py;
  }

  function engine() {
    if (!ready) ready = boot().catch(e => {
      status(`Could not start the in-browser Python runtime: ${e.message}. Try reloading the page.`, "bad");
      ready = null;
      throw e;
    });
    return ready;
  }

  function out(html) {
    const el = document.getElementById("lab-result");
    el.innerHTML = html;
    return el;
  }

  function loading(msg) {
    out(`<div class="card lab-loading"><div class="spinner"></div><span id="lab-progress">${msg}</span></div>`)
      .scrollIntoView({ behavior: "smooth", block: "start" });
  }

  const tick = () => new Promise(r => setTimeout(r, 30));

  async function run(task, variant) {
    if (busy) return;
    busy = true;
    try {
      loading(`Copying Click, applying <code>${variant}</code> and running the hidden tests...`);
      const py = await engine();
      await tick();
      const fn = py.globals.get("lab_browser").run_html;
      out(fn(task, variant));
    } catch (e) {
      out(`<div class="card result-card bad">Run failed: ${e.message}</div>`);
    } finally { busy = false; }
  }

  async function gauntlet(task) {
    if (busy) return;
    busy = true;
    try {
      loading(`Preparing the full run for ${task}...`);
      const py = await engine();
      const lb = py.globals.get("lab_browser");
      const info = lb.task_info(task).toJs({ dict_converter: Object.fromEntries });
      const variants = ["reference", "base", ...info.twins.map(t => t.id)];
      const runs = {};
      const t0 = performance.now();
      for (let i = 0; i < variants.length; i++) {
        const v = variants[i];
        const p = document.getElementById("lab-progress");
        if (p) p.innerHTML = `Run ${i + 1} of ${variants.length}: <code>${v}</code>`;
        await tick();
        const r = lb.run(task, v);
        runs[v] = r.toJs({ dict_converter: Object.fromEntries });
        r.destroy();
      }
      const secs = (performance.now() - t0) / 1000;
      out(lb.gauntlet_html(task, JSON.stringify(runs), secs));
    } catch (e) {
      out(`<div class="card result-card bad">Run failed: ${e.message}</div>`);
    } finally { busy = false; }
  }

  window.crucibleLab = { run, gauntlet };
  document.addEventListener("DOMContentLoaded", () => {
    if (document.getElementById("lab-engine-status")) engine();
  });
})();
