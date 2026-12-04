// Runs app.py + pathfinder.py in the browser with Pyodide (Python compiled to WebAssembly),
// in a background thread so the page never freezes. The page sends {id, path, body} and
// gets back {id, code, data}, just like a reply from the Flask server.
const PYODIDE = "https://cdn.jsdelivr.net/pyodide/v0.27.7/full/";
const MAP = "central_baghdad_6000m.json";
importScripts(PYODIDE + "pyodide.js");

let status = "Starting Python in your browser…", failed = null, handle = null;

const ready = (async () => {
  try {
    const py = await loadPyodide({ indexURL: PYODIDE });
    status = "Loading the map of Baghdad…";
    const get = async (url, how) => {
      const r = await fetch(url);
      if (!r.ok) throw new Error(`${url}: ${r.status}`);
      return r[how]();
    };
    const [app, pathfinder, shim, map] = await Promise.all([
      get("../app.py", "text"), get("../pathfinder.py", "text"), get("browser_app.py", "text"), get(MAP, "text")]);
    py.FS.writeFile("/home/pyodide/app.py", app);
    py.FS.writeFile("/home/pyodide/pathfinder.py", pathfinder);
    py.FS.writeFile("/home/pyodide/browser_app.py", shim);
    py.runPython("import sys; sys.path.insert(0, '/home/pyodide')");
    status = "Building the graph…";
    const ba = py.pyimport("browser_app");
    ba.load(map);
    handle = (path, body) => ba.handle(path, body).toJs();
  } catch (err) {
    failed = `Could not load the map: ${err.message || err}`;
  }
})();

onmessage = async ({ data: { id, path, body } }) => {
  if (path === "/api/info" && !handle && !failed) {          // still starting: the page keeps asking
    postMessage({ id, code: 503, data: { loading: true, status } });
    return;
  }
  await ready;
  if (failed) { postMessage({ id, code: 500, data: { error: failed } }); return; }
  const [code, text] = handle(path, body ? JSON.stringify(body) : null);
  postMessage({ id, code, data: JSON.parse(text) });
};
