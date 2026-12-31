# SPACE WAR

SPACE WAR is a single-player arcade shooter built with Python, Turtle graphics, and Pillow. Defend against waves of enemy ships, collect bonus supplies, advance through levels, and defeat a boss every seven levels.

## Features

- Mouse and keyboard controls
- Resizable game window
- Centered playfield with controls on the left and live game stats on the right
- Enemy waves that become faster and more numerous over time
- Three boss attack phases
- Health, ammo, score, level, and high-score tracking
- Ammo regeneration and collectible ammo, health, and score bonuses
- Power Shot, shield, and Triple Score power-ups
- Pause/resume flow with a three-second countdown
- Lobby Shop button with a placeholder screen for future coin purchases
- Separate player profiles for each entered name, including high scores and coins
- Player passwords of up to six digits, stored as salted PBKDF2 hashes
- Lobby leaderboard showing the top 10 player high scores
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

On the first launch, enter a name and create a password before the lobby opens.
The game remembers the last player and loads that profile automatically next
time. Use **SWITCH PLAYER** in the lobby to choose another profile; a password
is required to open an existing password-protected profile. Passwords must be
1-6 digits and are stored as salted hashes, not plaintext.

These are local game profiles, not server accounts. A short numeric password
and local storage cannot protect profile data from someone with access to the
computer or browser storage.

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
Pyodide and the Python packages after Google sign-in, so it can take a little
while. Browser mode uses a profile named after the signed-in Google account.
Its high score, coins, and upgrades are saved to Supabase, so they follow the
player across devices; desktop profiles are saved in `players.json`.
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

GitHub Pages lets browsers cache files for 10 minutes. To make a refresh load
the latest deploy, the build computes a version from the published files'
contents and adds it to every site file URL (`?v=...`). The version is shown at
the bottom of the sidebar and changes with every deploy that changes the site,
so you can tell whether a refresh picked up a new deploy.

Pyodide omits the standard-library `turtle` module, so the browser build
includes CPython 3.13's unmodified `turtle.py` source in `web/vendor/`.
Its original permissive license notice is retained in that file.

The GitHub Actions workflow builds and publishes the site on pushes to
`main`. Enable **Settings → Pages → Build and deployment → Source: GitHub
Actions** once in the repository settings. The public URL will be
`https://kfiry77.github.io/spacewar/`.

### Configure Google sign-in

1. In Supabase, open **Authentication > Sign In / Providers > Google** and
   copy the callback URL shown there.
2. In Google Cloud, create a **Web application** OAuth client. Use
   `https://kfiry77.github.io` as an authorized JavaScript origin and the
   Supabase callback URL as an authorized redirect URI. If the consent screen
   is still in Testing, add the Google account as a test user.
3. Enter the Google client ID and secret in the Supabase Google provider
   settings and enable the provider.
4. In Supabase **Authentication > URL Configuration**, set the Site URL to
   `https://kfiry77.github.io/spacewar/` and allow that exact redirect URL.
   To test locally, also allow `http://localhost:8000/` in Supabase and add
   `http://localhost:8000` to the Google client's authorized origins.

`web/auth.js` uses only the public Supabase project URL and publishable key.
Never put the Google client secret, a Supabase secret/service-role key, or a
database password in the web build. Sign-in gates the browser UI; the static
game files remain public on GitHub Pages.

### Configure cloud saves

Run [`supabase/player_saves.sql`](supabase/player_saves.sql) once in the
Supabase **SQL Editor**. It creates the `player_saves` table with Row Level
Security so each signed-in player can read and write only their own row.

The browser loads the player's row before the game starts. Saves are batched
and written about 1.5 seconds after the game changes. A pending save is also
sent when the tab is hidden and before the player signs out; closing the tab
within that short window can lose the last change. Players can edit their own
saved values from the browser, so these saves are not suitable for a trusted
public leaderboard.

To share the lobby leaderboard between players, also run
[`supabase/leaderboard.sql`](supabase/leaderboard.sql). It adds a read-only
`top_player_scores` function that returns only the top 10 display names and
high scores to signed-in players. The browser refreshes this list every 30
seconds; new scores appear the next time the leaderboard is opened. Because
players control their own saved scores, treat this board as a casual one.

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

The player starts with 1,000 HP and 20 ammo. Ammo capacity is 1,000, while its
HUD meter is full at 300. All HUD meters are horizontal and grouped on the
far-left side of the game; health fills at 3,000 HP but is not capped. Boss
fights display hits remaining, and blue charge meters show available Power
Shot, Shield, and Triple Score charges.

- Normal shots consume one ammo unit.
- Ammo regenerates by one unit every 3.5 seconds, up to 1,000.
- Destroying an enemy awards 100 points, or 300 points while Triple Score is active.
- Leveling up starts at 10 kills and increases by one each level, with the
  current tens digit added from each multiple of ten onward. For example, level
  20 requires 31 kills and level 21 requires 32.
- The HUD shows both kills toward the current level and total enemy ships
  destroyed during the run, including bosses and collected bonus ships, each
  counted once.
- Collecting a bonus ship counts as one total kill and two kills toward the
  next level.
- A boss appears at levels divisible by nine (9, 18, 27, and so on).
- Defeating a boss awards 3,000 points and advances two levels (for example,
  defeating the level 27 boss starts you at level 29).
- The boss moves faster each time it appears, up to a maximum speed.
- Bonus ships can provide health, 40 ammo, or extra score.
- A special coin ship appears at every level divisible by seven. Destroy it to
  double coin earnings for 15 seconds.
- Coins persist between games and are shown in the HUD and lobby. Earn 2 for a
  regular enemy, 3 for a bonus ship, 5 for a boss, 1 per level, and 4 extra on
  reaching a level divisible by ten.
- The ship, enemy, and boss projectiles can damage the player unless blocked by the shield.

### Power-ups

Power Shot charges are granted every five levels. Shield and Triple Score
charges are granted as levels increase.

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

