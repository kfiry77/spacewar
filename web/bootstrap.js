import { authenticate } from "./auth.js";
import { createSaver, loadLeaderboard, loadSave } from "./saves.js";

const leaderboardRefreshMs = 30000;
const buildVersion = document.querySelector('meta[name="build-version"]')?.content;

const statusElement = document.querySelector("#status");
const gameElement = document.querySelector("#game");
const gameDirectory = "/home/pyodide";

if (buildVersion) {
  const versionElement = document.querySelector("#build-version");
  versionElement.textContent = `Version ${buildVersion}`;
  versionElement.hidden = false;
}

function setStatus(message) {
  statusElement.textContent = message;
}

// Each deploy gets a new version, so a refresh never reuses files cached from an older build.
function versionedUrl(path) {
  const url = new URL(path, document.baseURI);
  if (buildVersion) url.searchParams.set("v", buildVersion);
  return url;
}

async function fetchFile(path) {
  const response = await fetch(versionedUrl(path));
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

  frame.srcdoc = String(html).replace(
    "</head>",
    `<style>
      html.embedded body { width: 100%; height: 100%; padding: 0; overflow: hidden; }
      #desktop > .tkw-window.bare:first-child {
        top: 0 !important;
        left: 0 !important;
        box-shadow: none;
      }
    </style>
    <script>
      document.addEventListener("DOMContentLoaded", () => {
        const observer = new MutationObserver(() => {
          const app = window.tkweb?.apps.values().next().value;
          const root = app?.windows.get(".");
          if (root?.desc?.overrideredirect && (root.desc.x !== 0 || root.desc.y !== 0)) {
            window.tkweb.send({ t: "wm", app: app.id, win: ".", op: "move", x: 0, y: 0 });
          }
        });
        observer.observe(document.getElementById("desktop"), {
          attributes: true, childList: true, subtree: true,
        });
      });
    </script></head>`,
  );
  gameElement.replaceChildren(frame);
  return channel.port1;
}

async function startGame(playerName, savedProfile, saver, leaderboard) {
  setStatus("Loading Python runtime…");
  const { loadPyodide } = await import("https://cdn.jsdelivr.net/pyodide/v0.28.3/full/pyodide.mjs");
  const pyodide = await loadPyodide();

  setStatus("Loading game libraries…");
  await pyodide.loadPackage(["micropip", "pillow"]);
  pyodide.globals.set(
    "backend_wheel_url",
    new URL("vendor/tkinter_web_backend-0.1.4-py3-none-any.whl", document.baseURI).href,
  );
  await pyodide.runPythonAsync(`
import micropip
await micropip.install(backend_wheel_url)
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
  pyodide.globals.set("signed_in_player_name", playerName);
  pyodide.globals.set("signed_in_player_profile", JSON.stringify(savedProfile));
  pyodide.globals.set("save_signed_in_profile", saver.save);
  pyodide.globals.set("signed_in_leaderboard", JSON.stringify(leaderboard));

  setStatus("Starting Space War…");
  await pyodide.runPythonAsync(`
import runpy
import sys
import tkinter_web.embed

sys.path.insert(0, "/home/pyodide")
tkinter_web.embed.setup(open_game_page)
game = runpy.run_path(
    "main.py",
    init_globals={
        "web_player_name": signed_in_player_name,
        "web_player_profile": signed_in_player_profile,
        "web_save_profile": save_signed_in_profile,
        "web_leaderboard": signed_in_leaderboard,
    },
    run_name="__main__",
)
set_web_leaderboard = game["set_web_leaderboard"]
game_window = game["window"]
game_window.overrideredirect(True)
game_window.minsize(1, 1)
game_canvas = game["screen"].getcanvas()._canvas
game_canvas.configure(borderwidth=0, highlightthickness=0)
game_canvas.grid_configure(padx=0, pady=0)

def resize_game_window(width, height):
    game_window.geometry(f"{width}x{height}+0+0")
`);
  const resizeGameWindow = pyodide.globals.get("resize_game_window");
  const resizeObserver = new ResizeObserver(([entry]) => {
    const { width, height } = entry.contentRect;
    if (width > 0 && height > 0) {
      try {
        resizeGameWindow(Math.round(width), Math.round(height));
      } catch (error) {
        console.error(error);
        setStatus(`The game could not resize: ${error.message}`);
      }
    }
  });
  resizeObserver.observe(gameElement);
  setStatus("Space War is ready. Click START GAME to play.");
  return pyodide.globals.get("set_web_leaderboard");
}

async function fetchLeaderboard(client) {
  try {
    return await loadLeaderboard(client);
  } catch (error) {
    console.error("Could not load the shared leaderboard", error);
    return [];
  }
}

async function initialize() {
  const player = await authenticate();
  if (!player) return;

  document.querySelector("main").classList.remove("sign-in-screen");
  document.querySelector("#game-panel").hidden = false;
  document.querySelector("#game-intro").hidden = false;
  statusElement.hidden = false;

  setStatus("Loading your saved progress…");
  const [savedProfile, leaderboard] = await Promise.all([
    loadSave(player.client, player.userId),
    fetchLeaderboard(player.client),
  ]);
  const saver = createSaver(player.client, player.userId, player.name, setStatus);
  player.beforeSignOut = saver.flush;
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "hidden") saver.flush();
  });
  const setLeaderboard = await startGame(player.name, savedProfile, saver, leaderboard);
  // New scores appear the next time the player opens the lobby leaderboard.
  setInterval(async () => {
    if (document.visibilityState !== "visible") return;
    setLeaderboard(JSON.stringify(await fetchLeaderboard(player.client)));
  }, leaderboardRefreshMs);
}

initialize().catch((error) => {
  console.error(error);
  statusElement.hidden = false;
  setStatus(`The game could not start: ${error.message}`);
});
