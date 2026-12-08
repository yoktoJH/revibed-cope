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
        - Red cross = fired while still moving (inaccurate)

- **Key overlay**
    - Shows the keys the player is currently pressing (WASD, space, crouch, etc.)
    - Weapon-switch keys (1/2/3/4, Z/X/C/V) stay lit briefly, like in-game
    - Uses the standard/default key layout

> 📖 Full English setup and graph-reading guide: **[USAGE.md](USAGE.md)**
>
> Shot markers require an extra parse of the `weapon_fire` / `player_hurt` events, so
> parsing takes a little longer than before. The hit-detection window, colors, and
> which weapons are shown can be adjusted in `src/config.py`.

---

## 🚀 Usage

The controls below are the defaults. You can change them in `config.py`; keep the
cfg file in sync with any changes.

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

### 3. Configure the console log

1. Launch CS2 with this launch option:

   ```
   -condebug
   ```

   This makes the game write a `console.log` file while running.

2. Set the path in `src/config.py`, for example:

   ```python
   CONSOLE_LOG_PATH = r"D:\\SteamLibrary\\steamapps\\common\\Counter-Strike Global Offensive\\game\\csgo\\console.log"
   ```

3. Add the following to your cfg file (enables `F9` play/pause for the demo):

   ```config
   alias "demopause" "demo_pause;bind F9 demoresume"
   alias "demoresume" "demo_resume;bind F9 demopause"
   bind "F9" "demoresume"
   ```

   After opening the demo, press `F9` to pause. You must use `F9`, otherwise the
   overlay cannot stay in sync.

### 4. Run the program

```bash
python main.py
```

Wait for parsing to finish, then choose which POV to watch (the first parse may take
a few minutes):
![demo-select](README.assets/image.png)

### 5. Jump to a specific point in time ⭐

The console will now say it is **waiting for a seek**.
In-game, click the progress bar / next round / a kill to jump to where you want to watch.

* If the console reports a seek and the **index is close to the tick**, it worked.
* If the **tick is not 0 but the index is 0**, it hit a bug — just seek again nearby.
  ![jump](README.assets/image-1.png)

### 6. Sync playback

Keep the game focused and press `F9`; the **demo and the overlays now play together**.

### 7. Seek again

To jump to another point in time:

1. Press `F9` to pause
2. Seek in-game
3. Wait for the message, then press `F9` to resume

### 8. Controls

Default controls:

1. `F9`: play/pause the demo
2. `F6`: show/hide the mouse overlay
3. `F7`: show/hide the keys overlay
4. `F8`: show/hide the velocity overlay

All of these can be customized.

---

## ⚠️ Notes

* **Long-playback drift**
  I tested a 30-minute demo and the accumulated drift was almost negligible.
  If you feel it has drifted too far, repeat **step 7** to re-sync.

* **Occasional stuck keys**
  The root cause is not fully identified yet; restarting the program usually fixes it.

* **Mouse trail jitter**
  Not fixed yet; may later be improved by resetting based on the time interval.

---

## ✍️ Custom parameters

You can customize parameters in `config.py`; it has comments for each one. Common ones:

* `SCREEN_WIDTH` / `SCREEN_HEIGHT`: resolution used by the overlay. Set `None` to
  auto-detect the primary screen (note: if Windows display scaling is not 100%, the
  auto value may differ from the game's render resolution; set it manually in that case).
* `VERBOSE`: set to `True` to print per-tick sync info; only for debugging drift.
  Keep `False` for normal viewing.
* `DELAY_TICK_THRESHOLD`: allowed tick lag; beyond it, the overlay skips ticks to catch up.
* `SHOT_HIT_WINDOW_TICKS`: how many ticks after a shot a `player_hurt` still counts as a hit.
* `SHOT_HIT_COLOR` / `SHOT_ACCURATE_COLOR` / `VELOCITY_INACCURATE_COLOR`: shot marker colors.

---

## 🤝 Contributing and use

You are free to modify, remix, and use this project in videos.
A credit/source mention in your video is appreciated~

If this project helps you, consider giving it a ⭐ star.
