# SPACE WAR

SPACE WAR is a single-player arcade shooter built with Python, Turtle graphics, and Pillow. Defend against waves of enemy ships, collect bonus supplies, advance through levels, and defeat a boss every ten levels.

## Features

- Mouse and keyboard controls
- Resizable game window
- Enemy waves that become faster and more numerous over time
- Three boss attack phases
- Health, ammo, score, level, and high-score tracking
- Ammo regeneration and collectible ammo, health, and score bonuses
- Power Shot, shield, and Triple Score power-ups
- Pause/resume flow with a three-second countdown
- Local high-score persistence in `high_score.txt`
- Custom ship, enemy, laser, background, and particle graphics

## Requirements

- Python 3
- Pillow

Tkinter is also required because it provides the GUI framework used by Python's `turtle` module. It is included with the standard Python installers for Windows and many Linux distributions.

## Installation

Clone the repository and enter the project directory:

```bash
git clone https://github.com/kfiry77/spacewar.git
cd spacewar
```

Create and activate a virtual environment (recommended):

**Windows**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

**Linux/macOS**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install Pillow:

```bash
python -m pip install Pillow
```

## Run the Game

From the project directory:

```bash
python main.py
```

Click **START GAME** in the lobby to begin.

## Play in a Browser

The browser version runs the same Python game in Pyodide and displays its
Tkinter/turtle window with `tkinter-web-backend`. It is built as a static site
and can be hosted on GitHub Pages; no game server is required.

To build and test the site locally:

```bash
python scripts/build_web.py
python -m http.server 8000 --directory dist
```

Open `http://localhost:8000` in a modern browser. The first load downloads
Pyodide and the Python packages, so it can take a little while. Browser
high scores are saved in that browser's local storage; desktop high scores
continue to use `high_score.txt`.
The browser game fills the available page height, with controls and status in
the sidebar; it resizes with the browser window.

The build downloads and verifies the Tkinter web backend wheel and includes it
in the site, so browsers do not need to fetch it from PyPI. If your build
machine cannot reach PyPI, download the `tkinter_web_backend-0.1.4-py3-none-any.whl`
wheel on another network, then build with:

```bash
SPACEWAR_BACKEND_WHEEL=/path/to/tkinter_web_backend-0.1.4-py3-none-any.whl python scripts/build_web.py
```

After the updated site is deployed, the wheel can also be downloaded from its
`vendor/` directory. Pyodide and Pillow still load from their CDN.

Pyodide omits the standard-library `turtle` module, so the browser build
includes CPython 3.13's unmodified `turtle.py` source in `web/vendor/`.
Its original permissive license notice is retained in that file.

The GitHub Actions workflow builds and publishes the site on pushes to
`main`. Enable **Settings → Pages → Build and deployment → Source: GitHub
Actions** once in the repository settings. The public URL will be
`https://kfiry77.github.io/spacewar/`.

## Controls

| Action | Control |
|---|---|
| Move left | `A` |
| Move right | `D` |
| Move up | `W` |
| Move down | `S` |
| Normal shot | `Space` or left mouse button |
| Power Shot | `K` |
| Activate shield | `J` |
| Activate Triple Score | `H` |
| Pause/resume | Click the **PAUSE/RESUME** button |
| Return to lobby | Click the **LOBBY** button |

## Gameplay

The player starts with 1,000 HP and 30 ammo.

- Normal shots consume one ammo unit.
- Ammo regenerates by two units every three seconds, up to 1,000.
- Destroying an enemy awards 100 points, or 300 points while Triple Score is active.
- Every 1,750 points raises the level.
- A boss appears at levels divisible by ten.
- Defeating a boss awards 3,000 points.
- Bonus ships can provide health, ammo, or extra score.
- The ship, enemy, and boss projectiles can damage the player unless blocked by the shield.

### Power-ups

Power Shot, Shield, and Triple Score charges are granted as levels increase.

- **Power Shot (`K`)**: fires a wide horizontal volley.
- **Shield (`J`)**: blocks regular damage for 15 seconds. Boss attacks marked as shield-piercing can still deal damage.
- **Triple Score (`H`)**: triples enemy and bonus score rewards for 15 seconds.

## Project Files

```text
main.py                       Main game implementation
prepare_transparent_assets.py Generates transparent and recolored GIF assets
assets/                       Background and sprite assets
high_score.txt                Persisted high score
web/                          Static browser page and Pyodide bootstrap
web/vendor/turtle.py          CPython turtle module for Pyodide
scripts/build_web.py          Creates the static GitHub Pages site in dist/
.github/workflows/pages.yml   Builds and deploys the browser version
LICENSE                       MIT license
```

The generated GIF assets are already included, so `prepare_transparent_assets.py` does not need to be run to play the game.

## Asset Preparation

If you modify or replace the source JPEG assets, regenerate the transparent GIF sprites with:

```bash
python prepare_transparent_assets.py
```

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE).

