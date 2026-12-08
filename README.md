# CS2 Demo Visualizer 🖱️🎮

A visualization tool built on **PyQt5 and demoparser2** for playing back and analyzing **CS2 demo files**, giving you a clear view of player input and state.
It overlays the mouse trail, velocity curve and pressed keys, so you can review a match more intuitively.

- **Mouse overlay**
    - Draws the player's mouse movement path in real time during the demo
    - Adjustable scale and position offset
    - Motion-blur style trail effect

- **Velocity overlay**
    - Shows the velocity curve in the lower-left corner
    - The curve turns red above the weapon's accuracy speed, otherwise cyan
    - Shows the current speed and an `ACCURATE` / `MOVING` status
    - Draws a dashed reference line at the weapon accuracy cutoff (per-weapon speed limit)
    - **Shot markers**: every bullet is plotted on the velocity curve
        - White filled circle = accurate but missed
        - Green filled circle = accurate and hit
        - Green cross = inaccurate (fired while moving) but still hit
        - Red cross = inaccurate and missed

- **Key overlay**
    - Shows the keys the player is currently pressing (WASD, space, crouch, etc.)
    - Weapon-switch keys (1/2/3/4, Z/X/C/V) stay lit briefly, like in-game
    - Uses the standard/default key layout

- **Follows CS2's normal replay controls**
    - The current demo tick is polled from CS2's network console (`-netconport`)
    - Pause, seek, speed and round/kill navigation all stay in sync automatically —
      no `console.log` tailing, no `F9` seek dance, no drift

- **Offline stats export**
    - Parse a demo with no overlay and export moving/shooting stats per player
      (JSON/CSV); the exporter itself does not import Qt (only demoparser2,
      numpy, pandas)
    - Standing/moving/accurate/running split, hit rates, burst types and
      first-bullet strategies, using the pirateswap.com `/data-jeff` definitions

> 📖 Full setup and graph-reading guide: **[USAGE.md](USAGE.md)**
>
> Shot markers require an extra parse of the `weapon_fire` / `player_hurt` events, so
> parsing takes a little longer than before. Colors and the hit-detection window are
> in `src/config.py`; the weapons that get markers are set by
> `WEAPON_ACCURACY_VELOCITY` in `src/definitions.py`.

---

## 🚀 Usage

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

> `demoparser2` **0.42.2 or newer** is required to read demos recorded by recent
> CS2 builds. Older versions fail with `EntityNotFound` while parsing.

### 2. Prepare a demo

Download a CS2 demo, then set its path in any of the following ways (highest priority first):

1. Command-line argument: `python main.py "D:\demos\your_demo.dem"`
2. Environment variable: `set DEMO_PATH=D:\demos\your_demo.dem`
3. Edit `src/config.py`:

   ```python
   DEMO_PATH = r"D:\demos\your_demo.dem"
   ```

⚠️ With a raw string `r""`, use single backslashes directly
(`r"C:\Users\xxx\demo\x.dem"`). Do not write `r"C:\\Users\\..."`, or the path will
keep doubled separators.

### 3. Enable CS2's network console

Launch CS2 with these launch options (Steam → CS2 → Properties → Launch Options):

```
-insecure -netconport 2121
```

`-insecure` is required for the network console and keeps demo playback away from
VAC-secured servers. On Windows you may also need `-tools` (with the CS2 Workshop
Tools installed) for the port to open. The port must match `NETCON_PORT` in
`src/config.py`.

No `-condebug`, `console.log` path, or keybind/`autoexec` setup is required.

### 4. Run the program

```bash
python main.py
```

Wait for parsing to finish, then choose which POV to watch (the first parse may take
a few minutes):
![demo-select](README.assets/image.png)

### 5. Play

Open the same demo in CS2 (`playdemo ...` or the Watch menu). The tool connects to
netcon by itself and prints:

```
[Ready] Use CS2's normal demo controls; the overlay follows automatically.
```

Now play, pause, seek, loop and change speed with CS2's **normal replay controls**
(demo bar / `Shift+F2`, `demo_gototick`, `demo_timescale`, round/kill navigation).
The overlay always renders the tick the game is actually on; seeking or respawning
just resets the trails and the graph rebuilds.

### 6. Controls

Demo playback is controlled from CS2. The tool only owns these overlay keys
(defaults, configurable in `src/config.py`):

| Key | Action |
| --- | --- |
| `F6` | Show / hide the mouse overlay |
| `F7` | Show / hide the keys overlay |
| `F8` | Show / hide the velocity overlay |
| `F5` | Re-center the mouse overlay |

You can drag the keys panel and the velocity graph with the mouse.

---

## 📊 Offline stats export (no overlay)

Analyze a demo without launching the overlay or needing Qt:

```bash
python export_stats.py "D:\demos\match.dem"
python export_stats.py "D:\demos\match.dem" --player s1mple --format csv --out s1mple.csv
python export_stats.py "D:\demos\match.dem" --weapons all --shots-out shots.csv
```

Definitions follow <https://pirateswap.com/data-jeff>:

- **Speed** = horizontal speed from the per-tick position change (64 tick).
- **Standing still** = speed <= 5 u/s at the shot tick.
- **Accuracy window** = 34% of the weapon's top speed (`WEAPON_ACCURACY_VELOCITY`);
  a crouched shot counts as accurate.
- **Bursts** from the recorded fire key: tap (1) / burst (2-4) / spray (5+).
- **First-bullet strategy**: hold / counter-strafe / jiggle / run-and-gun.
- A shot is a **hit** when the player deals damage within `HIT_WINDOW_TICKS` ticks.

Options: `--player` (SteamID or name substring, repeatable; default all),
`--weapons accuracy|all` (default `accuracy` = the rifles + Deagle from the
article), `--format json|csv`, `--out`, and `--shots-out` for per-shot/burst
detail. Without `--out` the result is printed to stdout.

---

## ⚠️ Notes

* **Parsing is offline** — the `.dem` file is parsed locally; the tool never reads
  game memory or injects into CS2. It only queries the network console for the tick.
* **Demo mismatch** — if `DEMO_PATH` points at a different demo than the one playing
  in CS2, the tick will map to the wrong data. The terminal warns when it can detect
  the mismatch.
* **Occasional stuck keys** — a known upstream issue; restarting the tool usually
  fixes it.
* **Mouse trail jitter** — not fully fixed yet.

---

## ✍️ Custom parameters

You can customize parameters in `src/config.py`; it has comments for each one. Common ones:

* `NETCON_HOST` / `NETCON_PORT`: the network console address; `NETCON_PORT` must match
  the `-netconport` launch option.
* `NETCON_POLL_INTERVAL`: how often the tick is polled (lower = smoother, more console
  traffic).
* `SCREEN_WIDTH` / `SCREEN_HEIGHT`: resolution used by the overlay. Set `None` to
  auto-detect the primary screen (note: if Windows display scaling is not 100%, the
  auto value may differ from the game's render resolution; set it manually in that case).
* `MAX_CATCHUP_TICKS`: how large a tick jump counts as a seek/respawn (resets trails).
* `VERBOSE`: set to `True` to print per-poll tick info; keep `False` for normal viewing.
* `SHOT_HIT_WINDOW_TICKS`: how many ticks after a shot a `player_hurt` still counts as a hit (overlay).
* `SHOT_HIT_COLOR` / `SHOT_ACCURATE_COLOR` / `VELOCITY_INACCURATE_COLOR`: shot marker colors.
* `WEAPON_ACCURACY_VELOCITY` and `TICKRATE` live in `src/definitions.py` (shared with the
  exporter); `src/config.py` re-exports them.

---

## 🤝 Contributing and use

You are free to modify, remix, and use this project in videos.
A credit/source mention in your video is appreciated~

If this project helps you, consider giving it a ⭐ star.
