# CS2 Demo Visualizer — Usage Guide

This is an English guide for this fork of
[Gtupxx/CS2DemoVisualize](https://github.com/Gtupxx/CS2DemoVisualize).
It covers installation, playback sync, the on-screen overlays, and in
particular the **shot markers** that were added to the velocity graph.

The tool parses a CS2 `.dem` file offline and draws transparent overlays on top
of the official CS2 demo playback:

- Mouse movement trail
- Pressed-keys overlay
- Velocity graph with weapon accuracy cutoff and per-shot markers

> It does **not** modify the game or read its memory. It polls CS2's network
> console (`-netconport`) for the current demo tick, then replays the parsed
> data at that tick. Because the tick comes from the game, the overlay follows
> CS2's **normal replay controls** — pause, seek, speed, round/kill navigation —
> with no manual sync.

---

## 1. Requirements

- Windows (the paths and the `keyboard` hook are Windows-oriented)
- Python 3.10+ (3.11/3.12 recommended)
- CS2 installed through Steam
- A demo file (`.dem`) you want to review
- CS2 started in **Windowed** or **Fullscreen Windowed** mode (true fullscreen
  will hide the overlay)

Install the Python dependencies:

```bash
pip install -r requirements.txt
```

`requirements.txt` lists the packages the tool imports: `PyQt5`, `demoparser2`,
`numpy`, `pandas` and `keyboard` (the overlay/hotkey dependencies). The offline
exporter (`export_stats.py`) only needs `demoparser2`, `numpy` and `pandas`.

> **demoparser2 0.42.2+ is required.** Demos recorded by recent CS2 builds
> (e.g. patch 14201 / `csgo_v2000950`) cannot be parsed by 0.42.1 or older; the
> parse fails with `DemoParser.Exception: EntityNotFound` on the very first
> `parse_ticks` call.

---

## 2. Enable CS2's network console

The overlay reads the current demo tick from CS2 over its network console, so
CS2 has to expose one. Add these launch options in Steam:

```
-insecure -netconport 2121
```

`-insecure` is required for the network console and keeps demo playback away
from VAC-secured servers. On Windows you may additionally need `-tools` (with
the CS2 Workshop Tools installed) for the port to open.

The port must match `NETCON_PORT` in `src/config.py` (default `2121`). No
`console.log`, no `-condebug`, and no keybind/`autoexec` setup is needed.

---

## 3. How synchronization works

You control playback entirely with CS2's normal demo controls (the demo bar,
`demo_togglepause`, `demo_gototick`, `demo_timescale`, round/kill navigation,
or the `demoui` panel). The tool polls the current tick over netcon and draws
the parsed data for that exact tick, so pausing, seeking and changing speed are
always in sync automatically.

> The tick reported by CS2 is the demo **file tick**, which is the same value
> `demoparser2` produces, so there is no offset or drift.

---

## 4. Run it

Start the tool and point it at a demo:

```bash
python main.py "D:\demos\your_match.dem"
```

You can also set the demo path with the `DEMO_PATH` environment variable, or by
editing `DEMO_PATH` in `src/config.py`. Precedence is:

1. command-line argument
2. `DEMO_PATH` environment variable
3. `src/config.py`
4. a hard-coded default in `main.py`

You can also start it with **no path at all**:

```bash
python main.py
```

The tool connects to CS2, asks which demo is being replayed (`demo_info`), finds
that file inside your Steam libraries (including `game/csgo/replays`) and parses
it. The overlay therefore appears a little later (parsing takes time and playback
keeps going), but you never have to pass the demo file again. It prints
`[Demo] CS2 is replaying: ...` and `[Demo] Found demo file: ...` while doing this.

On startup the tool parses **every player** in the demo (this can take a minute
or two) and then decides how to choose which player to show:

- **Auto-follow (GSI):** if a Game State Integration config for the tool is
  installed, the overlay follows whoever you spectate in CS2. It prints
  `[GSI] Found GSI config: ...` on startup.
- **Manual:** if no GSI config is found, it prints a notice and uses manual
  switching — press `F9` to cycle players (see section 4.1 to enable auto-follow).

A small label at the top of the screen shows the tracked player and whether it is
`[GSI auto]` or `[manual]`. It also prints
`Parsing shot events (weapon_fire / player_hurt)...` while it extracts the shots.

If you stop the demo and open a **different** demo in CS2, the tool notices the
change (`[Demo] CS2 switched to '...'`), re-parses the new file and follows it.
The overlay pauses briefly while the new demo is parsed, then resumes at the
current playback position.

### 4.1 Auto-follow the spectated player (GSI)

While watching a demo you can freely switch POV in CS2; with GSI the overlay
switches with you. Setup (one time):

```bash
python main.py --install-gsi
```

This writes `gamestate_integration_cs2overlay.cfg` into CS2's `game/csgo/cfg`
folder and points it at `127.0.0.1:47321`. **Restart CS2** so it picks the config
up. On the next run the tool prints `[GSI] Found GSI config` and auto-follows the
spectated player. GSI is Valve's official, local integration — no memory reading
or injection. The tick still comes from netcon.

If the automatic install cannot find CS2's `cfg` folder (unusual Steam library),
drop the file manually into
`...\Counter-Strike Global Offensive\game\csgo\cfg\`:

```
"CS2 Demo Visualizer Overlay"
{
    "uri"        "http://127.0.0.1:47321/"
    "timeout"    "5.0"
    "buffer"     "0.1"
    "throttle"   "0.1"
    "heartbeat"  "5.0"
    "data"
    {
        "player_id"     "1"
        "player_state"  "1"
        "allplayers_id" "1"
    }
}
```

If port `47321` is taken, change it in both the cfg and `GSI_PORT` in
`src/config.py`.

---

## 5. Start playback

1. Launch CS2 with `-insecure -netconport 2121`.
2. In CS2, open the same demo (`playdemo ...` or the Watch menu).
3. The tool connects to netcon automatically. Once connected it prints
   `[Ready] Use CS2's normal demo controls; the overlay follows automatically.`
4. Play, pause, seek and change speed with CS2's normal controls — the overlay
   follows the tick on its own. Seeking and respawns simply reset the trails.
5. To review a different POV, switch player in CS2. With GSI the overlay follows
   automatically; without it press `F9` to cycle (and `F11` to toggle auto).

If the tool starts before CS2, it waits and retries until the port is available.

### 5.1 When the overlay is visible

The overlay is only drawn while CS2 is the **focused** window *and* a demo is
being replayed:

- The foreground window is polled every `FOCUS_POLL_INTERVAL_MS` (200 ms) using
  `GetForegroundWindow` plus the process image name. That is read-only Win32
  usage — **no administrator rights, driver or hooking** are involved.
- Switching to another window clears the overlay right away; going back to CS2
  draws it again. The overlay window is never activated
  (`WindowDoesNotAcceptFocus`), so clicking or dragging a panel cannot steal
  focus from the game.
- Nothing is drawn before a demo has been parsed, and the overlay hides again
  as soon as CS2 stops reporting a playback tick — i.e. when the demo is
  closed, playback ends and the demo unloads, or the game exits
  (`DRAW_ONLY_WHILE_DEMO_PLAYING`). Closing a demo therefore cleans the screen
  immediately, even while the tool keeps running.
- A **paused** demo still reports its tick, so pausing to read the graph keeps
  the overlay visible. The tick timeout is `DEMO_ACTIVE_TIMEOUT` (2 s), short
  enough to hide promptly and long enough that one dropped netcon query does not
  make the overlay flicker.
- If the focus check cannot work (non-Windows, or the foreground process cannot
  be identified — e.g. CS2 runs elevated while the tool does not), the tool
  falls back to "draw only while a demo is being replayed" instead of drawing
  over everything. Set `FOCUS_ONLY_WHEN_CS2_FOCUSED = False` to disable the
  focus check entirely.
- The gate is never a lock-in: `F3` (`OVERLAY_FORCE_KEY`) forces the overlay on
  regardless of focus or demo state, and all overlay hotkeys stay available
  while it is hidden. Pressing `F3` again returns to the automatic behavior.

---

## 6. Controls

Demo playback is controlled from CS2 (demo bar / `Shift+F2`, space,
`demo_togglepause`, `demo_gototick`, `demo_timescale`, ...). The tool only owns
these overlay keys:

| Key | Action |
| --- | --- |
| `F6`  | Show / hide the mouse overlay |
| `F7`  | Show / hide the keys overlay |
| `F8`  | Show / hide the velocity graph |
| `F5`  | Re-center the mouse overlay |
| `F9`  | Switch to the next demo player (turns auto-follow off) |
| `F11` | Toggle auto-follow (GSI) on / off |
| `F3`  | Toggle manual override: keep the overlay visible even when CS2 is not focused |

Every hotkey is handled by a global listener that is independent of the focus
check, so all of them keep working while the overlay is hidden. `F3` is the
manual override for the visibility gate itself (see § 5.1); press it again to go
back to the automatic focus behavior.

Where the F-keys come from: `F10` is CS2's default bind for the exit dialog and
`F12` is Steam's default screenshot key, so neither is used. `F2` is left alone
because `Shift+F2` opens CS2's demo player (`demoui`) and the global listener
cannot tell a bare `F2` from `Shift+F2`. `F3` and `F4` are unbound in CS2 and
have no default Shift combinations, so they are safe (`F4` is kept free).

You can drag the keys panel and the velocity graph with the mouse. All keys and
colors are configurable in `src/config.py`.

---

## 7. Reading the velocity graph

The graph shows the last `VELOCITY_TRAIL_DURATION` seconds (default 2 s) of the
spectated player's **horizontal speed**, drawn left to right, with the current
moment at the right edge.

```
 status + speed                                          (top-left)
   |                                         .
   |                                    .-'   <- speed line
   | - - - - - - - - - - - - - - - - - - - -  <- weapon accuracy cutoff (dashed)
   |              o   o        x
   +--------------------------------------------
        shots are plotted at their tick / speed
```

**Speed line**
- Cyan while speed is under the weapon's accuracy cutoff.
- Red while speed is over it (i.e. a shot taken now would be inaccurate).

**Dashed cutoff line**
- The highest speed at which the current weapon is still accurate
  (roughly 34% of max movement speed).
- The label shows the weapon and its value, e.g. `M4A4 accuracy: 76.5`.
- The line moves when you switch weapons, and disappears for weapons without a
  known threshold.

**Status text (top-left)**
- `ACCURATE  <speed> u/s` when you are under the cutoff.
- `MOVING  <speed> u/s` when you are over it.

**Shot markers**

| Marker | Meaning |
| --- | --- |
| White filled circle | Accurate shot that **missed** |
| Green filled circle | Accurate shot that **hit** an enemy |
| Green cross (`x`)   | Inaccurate shot (fired while moving) that still **hit** |
| Red cross (`x`)     | Inaccurate shot that **missed** |

A marker's vertical position is the speed at the moment that bullet was fired,
and its horizontal position is the tick it was fired on, so you can see exactly
whether a shot left before or after the player crossed the cutoff line.

---

## 8. How shot markers are computed

- Shots come from the `weapon_fire` game event.
- Hits come from `player_hurt` events caused by the spectated player.
- A shot is considered a **hit** if a matching `player_hurt` occurs within
  `SHOT_HIT_WINDOW_TICKS` ticks after the shot (default `2`). This tolerates the
  one-tick offset between the client fire event and the server damage event.
- Speed and weapon are sampled from the player's state on the shot's tick.
- A shot is **accurate** when `speed <= WEAPON_ACCURACY_VELOCITY[weapon]`.

Only weapons present in `WEAPON_ACCURACY_VELOCITY` get markers. Grenades, the
knife and guns missing from that table are skipped, since there is no threshold
to compare against. The table lives in `src/definitions.py`; `src/config.py`
re-exports it for the overlay.

### Adding a weapon

Add an entry to `WEAPON_ACCURACY_VELOCITY` in `src/definitions.py` using the
exact `active_weapon_name` string, for example:

```python
# src/definitions.py
WEAPON_ACCURACY_VELOCITY = {
    ...
    "MAG-7": 76.5,
}
```

---

## 9. Configuration reference (`src/config.py`)

| Setting | Purpose |
| --- | --- |
| `DEMO_PATH` | Default demo path |
| `NETCON_HOST` / `NETCON_PORT` | CS2 network console address (must match `-netconport`) |
| `NETCON_TIMEOUT` | Per-query socket timeout (seconds) |
| `NETCON_POLL_INTERVAL` | How often the tick is polled (seconds) |
| `NETCON_RECONNECT_INTERVAL` | Retry delay while waiting for CS2 |
| `DEMO_DETECT_INTERVAL` | Poll interval while waiting for CS2 to report the demo being replayed |
| `GSI_ENABLED` | Start the Game State Integration listener (auto-follow) |
| `GSI_HOST` / `GSI_PORT` | Local address the GSI config posts to (must match the cfg) |
| `GSI_CONFIG_NAME` | Filename used by `--install-gsi` |
| `GSI_STALE_SECONDS` | GSI data older than this falls back to manual switching |
| `FOCUS_ONLY_WHEN_CS2_FOCUSED` | Only draw while CS2 is the foreground window (`False` = always draw) |
| `DRAW_ONLY_WHILE_DEMO_PLAYING` | Only draw while a parsed demo is still being replayed by CS2 (also the fallback gate) |
| `DEMO_ACTIVE_TIMEOUT` | How long a missing playback tick is tolerated before the overlay hides (seconds) |
| `FOCUS_POLL_INTERVAL_MS` | How often the foreground window is checked (milliseconds) |
| `CS2_PROCESS_NAMES` / `CS2_WINDOW_TITLES` | How CS2 is recognized as the focused application |
| `PLAYER_NEXT_KEY` / `PLAYER_AUTO_KEY` | Cycle player / toggle auto-follow hotkeys |
| `SCREEN_WIDTH` / `SCREEN_HEIGHT` | Overlay resolution; `None` = auto |
| `KEY_LAYOUT_SCALE`, `MOUSE_LAYOUT_SCALE`, `VELOCITY_LAYOUT_SCALE` | Overlay scales |
| `MOUSE_YAW_SCALE`, `MOUSE_PITCH_SCALE` | Mouse-trail sensitivity |
| `MOUSE_TRAIL_DURATION`, `VELOCITY_TRAIL_DURATION` | Trail / graph time window (seconds) |
| `KEY_HOLD_DURATION` | How long a weapon-switch key stays lit |
| `MOUSE_CENTER_KEY`, `MOUSE_TOGGLE_KEY`, `KEY_TOGGLE_KEY`, `VELOCITY_TOGGLE_KEY` | Overlay hotkeys |
| `OVERLAY_FORCE_KEY` | Manual override that keeps the overlay on regardless of CS2 focus |
| `SHOT_HIT_WINDOW_TICKS` | Overlay tick window used to match a shot to a hit |
| `MAX_CATCHUP_TICKS` | Tick jump above which trails reset (seek/respawn) |
| `VERBOSE` | Print per-poll debug info (leave `False`) |
| `VELOCITY_ACCURACY_COLOR` | Cutoff line color |
| `SHOT_HIT_COLOR`, `SHOT_ACCURATE_COLOR`, `VELOCITY_INACCURATE_COLOR` | Shot marker colors (hit / accurate-miss / inaccurate-miss) |
| `KEY_PRESSED_COLOR`, `KEY_RELEASED_COLOR`, `MOUSE_PRESSED_COLOR`, `MOUSE_RELEASED_COLOR`, `VELOCITY_BKG_COLOR`, `VELOCITY_ATTACK_COLOR`, `VELOCITY_NORMAL_COLOR` | Other overlay colors |

`TICKRATE` and `WEAPON_ACCURACY_VELOCITY` are defined in `src/definitions.py` and
re-exported by `src/config.py`; edit `src/definitions.py` to change them. The
offline exporter has its own hit window (`HIT_WINDOW_TICKS`) there as well.

---

## 10. Troubleshooting

- **`DemoParser.Exception: EntityNotFound` while parsing** — your `demoparser2`
  is too old for this demo. Upgrade with `pip install -U "demoparser2>=0.42.2"`.
  This affects demos from newer CS2 builds even when only `tick` is requested.
- **Overlay is invisible** — make sure CS2 is in Windowed or Fullscreen
  Windowed, not exclusive fullscreen.
- **Overlay never appears even with CS2 open** — it is only drawn while CS2 is
  the focused window *and* a demo is loaded in it (the terminal shows when
  parsing finishes, and `[Ready] Use CS2's normal demo controls...` when the
  tick is being followed). If it disappears the moment you close a demo, that is
  the intended behaviour. If you renamed the CS2 executable, add the file name
  to `CS2_PROCESS_NAMES`; if CS2 is started as administrator while the tool is
  not, the process name cannot be read and the window title from
  `CS2_WINDOW_TITLES` is used instead. Set `FOCUS_ONLY_WHEN_CS2_FOCUSED = False`
  (or `DRAW_ONLY_WHILE_DEMO_PLAYING = False`) to rule a gate out, and press
  `F3` for the manual override.
- **Stuck on "waiting for CS2" / nothing follows** — the network console is not
  reachable. Confirm CS2 was started with `-insecure -netconport 2121`, that the
  port matches `NETCON_PORT`, and (on Windows) try adding `-tools`. Another
  program may be using the port.
- **Auto-detected demo is "not on disk yet"** — the demo you are watching is not
  inside a standard Steam library (custom `playdemo` path), so it cannot be
  found. Pass the path explicitly: `python main.py "D:\path\to\demo.dem"`.
- **Overlay shows the wrong player/data** — the demo being parsed
  (`DEMO_PATH`) differs from the one playing in CS2. Point the tool at the same
  file; a mismatch is also warned about in the terminal.
- **Auto-follow does not switch players** — the tool did not find a GSI config
  for `GSI_PORT`, so it is in manual mode (it prints this on startup). Run
  `python main.py --install-gsi`, then **restart CS2**. Check that port `47321`
  is not blocked/used by another program, and that only one `gamestate_integration_*.cfg`
  points at that port. Press `F11` to make sure auto-follow is toggled on.
- **GSI config found but player still does not follow** — GSI only reports a
  spectated target while CS2 is actively spectating; in free-cam it keeps the
  last valid player. `GSI_STALE_SECONDS` controls how long a stale payload is
  trusted.
- **No shot markers** — check the terminal. If it says there are no
  `weapon_fire` events, the demo may be too old, or the selected player did not
  shoot. If the weapon is not in `WEAPON_ACCURACY_VELOCITY`, its shots are
  skipped.
- **A hit is marked as a miss (or vice versa)** — increase
  `SHOT_HIT_WINDOW_TICKS` (overlay, in `src/config.py`) or `HIT_WINDOW_TICKS`
  (exporter, in `src/definitions.py`) slightly, e.g. to `3`, for high-ping demos.
- **Slow startup** — the demo is parsed twice: once for per-tick state and once
  for the shot/hit events. This is normal.
- **Keys stick** — known upstream issue; restart the tool.
- **Resolution/scale is off** — Windows display scaling that is not 100% can
  make the auto-detected resolution differ from the game's; set `SCREEN_WIDTH`
  and `SCREEN_HEIGHT` manually.

---

## 11. Notes on this fork

This fork is based on
[Gtupxx/CS2DemoVisualize](https://github.com/Gtupxx/CS2DemoVisualize) and adds:

- Per-shot points on the velocity graph, with accurate / inaccurate and hit /
  miss classification (green circle/cross = hit, white circle = accurate miss,
  red cross = inaccurate miss)
- `ACCURATE` / `MOVING` status text and accuracy-based line coloring
- Netcon-based sync: the overlay follows CS2's normal replay controls by polling
  the demo tick, replacing the old `console.log`-based sync
- All demo players are parsed at once; the overlay switches between them on the
  fly. With a Game State Integration config it auto-follows the player you
  spectate in CS2 (`--install-gsi`), and it falls back to manual `F9`/`F11`
  switching otherwise
- Focus-aware visibility: the overlay is only drawn while CS2 is the foreground
  window and actually replaying a demo; closing the demo hides it again
  (`src/focus.py`, `src/state.py` `demo_playback`)
- An offline stats exporter (`export_stats.py`, `src/stats.py`)

The mouse trail, keys overlay and velocity graph themselves come from the
upstream project. See [README.md](README.md) for the project overview.

---

## 12. Exporting stats without the overlay

`export_stats.py` parses a demo offline and exports movement/shooting stats.
It does not import PyQt and does not need CS2 running.

```bash
# all players, JSON to stdout
python export_stats.py "D:\demos\match.dem"

# one player, CSV file
python export_stats.py "D:\demos\match.dem" --player s1mple --format csv --out s1mple.csv

# every weapon with a cutoff + per-shot detail
python export_stats.py "D:\demos\match.dem" --weapons all --shots-out shots.csv
```

The definitions follow <https://pirateswap.com/data-jeff>:

| Concept | Rule |
| --- | --- |
| Speed | Horizontal speed from the position change between ticks (64 tick). |
| Standing still | Speed <= `STANDING_SPEED` (5 u/s) on the shot tick. |
| Accurate | Speed <= 34% of weapon top speed (the cutoff line), or crouched. |
| Running / inaccurate | Above the cutoff and not crouched. |
| Hit | The player deals damage within `HIT_WINDOW_TICKS` ticks of the shot. |
| Burst | Shots while the fire key stays held; tap = 1, burst = 2-4, spray = 5+. |
| First bullet | First shot of each burst; labelled hold / counter-strafe / jiggle / run-and-gun. |
| Time standing still | Consecutive time at <= 5 u/s immediately before the shot (0 ms = only the shot tick). |

Per-player output includes: shot and hit counts/rates, standing / accurate-moving
/ running split, running ("lucky") hit rate, first-bullet class and strategy
splits, held-still-0.5 s share, standing-time median/p25/p75, tap/burst/spray
counts and hit rates, and kills by burst type.

CLI options:

- `--player` — SteamID or name substring, repeatable (default: all players).
- `--weapons accuracy|all` — `accuracy` is the article's rifle + Deagle set
  (`ACCURACY_WEAPONS`); `all` uses every weapon in `WEAPON_ACCURACY_VELOCITY`.
- `--format json|csv` — output format (default `json`).
- `--out FILE` — write to a file instead of stdout.
- `--shots-out FILE` — also write a per-shot/burst CSV (tick, weapon, speed,
  cutoff, class, hit, burst id/length/class).
- `--indent N` — JSON indentation (default `2`).

Definitions live in `src/definitions.py` (Qt-free) and the analysis in
`src/stats.py`.
