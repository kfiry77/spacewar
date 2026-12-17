const statusElement = document.querySelector("#status");
const gameElement = document.querySelector("#game");
const gameDirectory = "/home/pyodide";

function setStatus(message) {
  statusElement.textContent = message;
}

async function fetchFile(path) {
  const response = await fetch(new URL(path, document.baseURI));
  if (!response.ok) {
    throw new Error(`Could not load ${path} (${response.status})`);
  }
  return response;
}

function openGamePage(html) {
  const frame = document.createElement("iframe");
  frame.title = "Space War game window";
  frame.setAttribute("sandbox", "allow-scripts");

  const channel = new MessageChannel();
  frame.addEventListener("load", () => {
    frame.contentWindow.postMessage(channel.port2, "*", [channel.port2]);
  }, { once: true });

  frame.srcdoc = String(html);
  gameElement.replaceChildren(frame);
  return channel.port1;
}

async function startGame() {
  setStatus("Loading Python runtime…");
  const pyodide = await loadPyodide();

  setStatus("Loading game libraries…");
  await pyodide.loadPackage(["micropip", "pillow"]);
  await pyodide.runPythonAsync(`
import micropip
await micropip.install("tkinter-web-backend==0.1.4")
`);

  setStatus("Preparing game files…");
  const [gameResponse, turtleResponse, assetListResponse] = await Promise.all([
    fetchFile("main.py"),
    fetchFile("vendor/turtle.py"),
    fetchFile("assets.json"),
  ]);
  const gameSource = await gameResponse.text();
  const turtleSource = await turtleResponse.text();
  const assetNames = await assetListResponse.json();

  pyodide.FS.mkdirTree(`${gameDirectory}/assets`);
  pyodide.FS.writeFile(`${gameDirectory}/main.py`, gameSource);
  pyodide.FS.writeFile(`${gameDirectory}/turtle.py`, turtleSource);

  await Promise.all(assetNames.map(async (assetName) => {
    const response = await fetchFile(`assets/${encodeURIComponent(assetName)}`);
    const bytes = new Uint8Array(await response.arrayBuffer());
    pyodide.FS.writeFile(`${gameDirectory}/assets/${assetName}`, bytes);
  }));

  pyodide.FS.chdir(gameDirectory);
  pyodide.globals.set("open_game_page", openGamePage);

  setStatus("Starting Space War…");
  await pyodide.runPythonAsync(`
import runpy
import sys
import tkinter_web.embed

sys.path.insert(0, "/home/pyodide")
tkinter_web.embed.setup(open_game_page)
runpy.run_path("main.py", run_name="__main__")
`);
  setStatus("Space War is ready. Click START GAME to play.");
}

startGame().catch((error) => {
  console.error(error);
  setStatus(`The game could not start: ${error.message}`);
});
