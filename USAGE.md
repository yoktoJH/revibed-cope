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

> It does **not** modify the game or read its memory. It only listens to CS2's
> `console.log` to know where the demo is, then replays the parsed data in step
> with playback.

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

`requirements.txt` lists only the packages the tool actually imports:
`PyQt5`, `demoparser2`, `numpy`, `pandas` and `keyboard`.

> **demoparser2 0.42.2+ is required.** Demos recorded by recent CS2 builds
> (e.g. patch 14201 / `csgo_v2000950`) cannot be parsed by 0.42.1 or older; the
> parse fails with `DemoParser.Exception: EntityNotFound` on the very first
> `parse_ticks` call.

---

## 2. Enable the CS2 console log

The overlay needs to know when you seek in the demo. CS2 reports this in its
console log.

1. In Steam, open CS2's launch options and add:

   ```
   -condebug
   ```

2. Launch CS2 once so the log file exists, then find it. It is usually at:

   ```
   ...\Counter-Strike Global Offensive\game\csgo\console.log
   ```

3. Put that path in `src/config.py`:

   ```python
   CONSOLE_LOG_PATH = r"D:\SteamLibrary\steamapps\common\Counter-Strike Global Offensive\game\csgo\console.log"
   ```

   Use a raw string (`r"..."`) with single backslashes.

---

## 3. Add the playback keybind

`main.py` writes `game_config.cfg` for you, but CS2 must actually load it. The
generated bindings are:

```cfg
alias "demopause"  "demo_pause; bind F9 demoresume"
alias "demoresume" "demo_resume; bind F9 demopause"
bind "F9" "demoresume"

alias "slowmo"      "host_timescale 0.5"
alias "normalspeed" "host_timescale 1.0"
alias "fastmo"      "host_timescale 2.0"
bind "[" "slowmo"
bind "\" "fastmo"
bind "]" "normalspeed"
```

Copy these into an `.cfg` that CS2 executes (for example your `autoexec.cfg`),
or `exec` the generated `game_config.cfg` from the CS2 console:

```
exec game_config
```

> Important: use the `F9` key to pause/resume. The tool hooks that key to keep
> the demo and the overlay in sync. Pausing with the mouse or another key will
> desync them.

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

On startup the tool parses the demo (this can take a minute or two), then asks
which player to follow:

```
=== Players ===
0: playerOne (7656119...)
1: playerTwo (7656119...)
Select a player number:
```

Enter the number of the POV you want to review. It then prints
`Parsing shot events (weapon_fire / player_hurt)...` while it extracts the shots.

---

## 5. Start playback and sync

1. In CS2, open the same demo (`playdemo ...` or the Watch menu).
2. Back in the tool's terminal, it waits for a seek:
   `[Waiting for a seek tick; no seek command detected yet...]`.
3. Seek anywhere in the demo (progress bar, next round, next kill). The tool
   prints `[log] Detected seek to tick: N` and then waits for `F9`.
4. Focus CS2 and press `F9` to start. The demo and the overlays now play
   together.

To seek again: press `F9` to pause, seek in CS2, wait for the jump message,
then press `F9` to resume.

---

## 6. Controls

| Key | Action |
| --- | --- |
| `F9`  | Play / pause (and sync) |
| `F6`  | Show / hide the mouse overlay |
| `F7`  | Show / hide the keys overlay |
| `F8`  | Show / hide the velocity graph |
| `F5`  | Re-center the mouse overlay |
| `[`   | 0.5x demo speed |
| `]`   | 1.0x demo speed |
| `\`   | 2.0x demo speed |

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
| Red cross (`x`)     | Shot fired while still moving (**inaccurate**) |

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

Only weapons present in `WEAPON_ACCURACY_VELOCITY` (in `src/config.py`) get
markers. Grenades, the knife and guns missing from that table are skipped, since
there is no threshold to compare against.

### Adding a weapon

Add an entry to `WEAPON_ACCURACY_VELOCITY` using the exact
`active_weapon_name` string, for example:

```python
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
| `CONSOLE_LOG_PATH` | Path to CS2's `console.log` |
| `SCREEN_WIDTH` / `SCREEN_HEIGHT` | Overlay resolution; `None` = auto |
| `VELOCITY_LAYOUT_SCALE` | Velocity graph size |
| `VELOCITY_TRAIL_DURATION` | Graph time window in seconds (default 2 s) |
| `VELOCITY_ACCURACY_COLOR` | Cutoff line color |
| `SHOT_HIT_COLOR` | Accurate + hit marker color |
| `SHOT_ACCURATE_COLOR` | Accurate + miss marker color |
| `VELOCITY_INACCURATE_COLOR` | Inaccurate (moving) marker color |
| `SHOT_HIT_WINDOW_TICKS` | Tick window used to match a shot to a hit |
| `TICKRATE` | Demo tick rate (CS2 demos are 64) |
| `VERBOSE` | Print per-tick debug info (slow; leave `False`) |
| `DELAY_TICK_THRESHOLD` | Max tick lag before the overlay skips ahead |

---

## 10. Troubleshooting

- **`DemoParser.Exception: EntityNotFound` while parsing** — your `demoparser2`
  is too old for this demo. Upgrade with `pip install -U "demoparser2>=0.42.2"`.
  This affects demos from newer CS2 builds even when only `tick` is requested.
- **Overlay is invisible** — make sure CS2 is in Windowed or Fullscreen
  Windowed, not exclusive fullscreen.
- **Graph is out of sync** — pause with `F9`, seek in CS2, wait for the jump
  message, then press `F9` again.
- **No shot markers** — check the terminal. If it says there are no
  `weapon_fire` events, the demo may be too old, or the selected player did not
  shoot. If the weapon is not in `WEAPON_ACCURACY_VELOCITY`, its shots are
  skipped.
- **A hit is marked as a miss (or vice versa)** — increase
  `SHOT_HIT_WINDOW_TICKS` slightly (e.g. to `3`) for high-ping demos.
- **Slow startup** — the demo is parsed twice: once for per-tick state and once
  for the shot/hit events. This is normal.
- **Keys stick** — known upstream issue; restart the tool.
- **Resolution/scale is off** — Windows display scaling that is not 100% can
  make the auto-detected resolution differ from the game's; set `SCREEN_WIDTH`
  and `SCREEN_HEIGHT` manually.

---

## 11. Notes on this fork

This fork adds the shot-marker layer to the upstream velocity overlay:

- Per-shot points plotted on the speed graph
- Accurate / inaccurate classification against the weapon cutoff
- Hit / miss classification via `player_hurt`
- `ACCURATE` / `MOVING` status text and accuracy-based line coloring

Everything else (mouse trail, keys overlay, playback sync) comes from
[Gtupxx/CS2DemoVisualize](https://github.com/Gtupxx/CS2DemoVisualize).
See [README.md](README.md) for the project overview.
