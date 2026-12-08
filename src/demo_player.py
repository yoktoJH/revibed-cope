import math
import os
import time

import numpy as np
from demoparser2 import DemoParser

from . import config
from .config import (
    VERBOSE,
    WEAPON_ACCURACY_VELOCITY,
    SHOT_HIT_WINDOW_TICKS,
)
from .buttons import extract_buttons
from .netcon import NetconClient

# Each usercmd button-state field covers 32 button bits (_1: 0-31, _2: 32-63, _3: 64-95)
BUTTON_STATE_PROPS = (
    "usercmd_buttonstate_1",
    "usercmd_buttonstate_2",
    "usercmd_buttonstate_3",
)

# Columns read every tick in the playback loop. Converted to ndarray up front to
# avoid creating a pandas Series on every tick.
PLAYBACK_COLUMNS = (
    "tick",
    "buttons",
    "yaw",
    "pitch",
    "velocity",
    "active_weapon_name",
)


def ensure_buttons_column(df):
    """
    "buttons" relies on the pawn entity's button bits. Some newer demos (e.g.
    patch 14195+) no longer record that field, so rebuild the same bitmask from
    the usercmd button states.
    """
    extra_cols = [c for c in BUTTON_STATE_PROPS if c in df.columns]
    if "buttons" in df.columns:
        return df.drop(columns=extra_cols)

    buttons = np.zeros(len(df), dtype=np.uint64)
    for shift, col in zip((0, 32, 64), BUTTON_STATE_PROPS):
        if col in df.columns:
            values = df[col].to_numpy(dtype=np.uint64, na_value=0)
            buttons |= values << np.uint64(shift)

    df = df.drop(columns=extra_cols)
    df["buttons"] = buttons
    return df


def load_demo_dataframe():
    demo_path = config.DEMO_PATH
    if not demo_path:
        raise RuntimeError("DEMO path is not set, cannot play")

    parser = DemoParser(demo_path)
    print(f"Parsing demo: {demo_path} (this may take a while)...")

    props = [
        "tick",
        "steamid",
        "name",
        "buttons",
        "yaw",
        "pitch",
        "velocity",
        "active_weapon_name",
        *BUTTON_STATE_PROPS,
    ]
    try:
        df = parser.parse_ticks(props)
    except DemoParser.Exception as exc:
        raise RuntimeError(
            f"Failed to parse the demo ({exc}). This usually means the demo was "
            "recorded by a newer CS2 build than demoparser2 supports. Upgrade "
            "with `pip install -U \"demoparser2>=0.42.2\"` and try again."
        ) from exc
    df = ensure_buttons_column(df)

    print(f"Playing demo: {demo_path}")
    return df, parser


def _norm_steamid(value):
    """Normalize an int / str / NaN SteamID to a string so it can be compared with event fields."""
    if value is None:
        return ""
    if isinstance(value, float):
        if math.isnan(value):
            return ""
        if value.is_integer():
            return str(int(value))
    text = str(value).strip()
    if text.endswith(".0"):
        text = text[:-2]
    return text


def _sample_tick(ticks, speeds, weapons, tick):
    """Return the speed and weapon name from the nearest row at or before `tick`."""
    idx = int(ticks.searchsorted(tick, side="right") - 1)
    if idx < 0:
        idx = 0
    elif idx >= len(ticks):
        idx = len(ticks) - 1

    speed = speeds[idx]
    if speed != speed:  # NaN
        speed = 0.0
    return float(speed), weapons[idx]


def build_shot_markers(parser, selected_df, steamid, window_ticks=None):
    """Parse weapon_fire / player_hurt events into shot points for the velocity graph.

    Each shot point contains:
        tick     tick the shot was fired on
        speed    horizontal speed on that tick (u/s)
        accurate whether the speed is below the weapon's accuracy cutoff
        hit      whether that bullet hit an enemy
        weapon   weapon held at the time
    """
    window_ticks = SHOT_HIT_WINDOW_TICKS if window_ticks is None else window_ticks

    if selected_df.empty:
        return []

    ticks = selected_df["tick"].to_numpy()
    speeds = selected_df["velocity"].to_numpy()
    weapons = selected_df["active_weapon_name"].to_numpy()

    print("Parsing shot events (weapon_fire / player_hurt)...")
    try:
        events = dict(parser.parse_events(["weapon_fire", "player_hurt"]))
    except Exception as exc:  # noqa: BLE001 - a parse failure must not abort playback
        print(f"[Warning] Failed to parse shot events, no shot markers will be shown: {exc}")
        return []

    fires = events.get("weapon_fire")
    hurts = events.get("player_hurt")

    if fires is None or fires.empty:
        print("[Info] No weapon_fire events found, no shot markers will be shown")
        return []

    player_id = _norm_steamid(steamid)
    fires = fires[fires["user_steamid"].map(_norm_steamid) == player_id]
    if fires.empty:
        print("[Info] This player has no shot events, no shot markers will be shown")
        return []

    # Ticks where this player dealt damage, used to classify a shot as a hit
    hit_ticks = []
    if hurts is not None and not hurts.empty:
        attacker = hurts["attacker_steamid"].map(_norm_steamid)
        hit_ticks = sorted(int(t) for t in hurts.loc[attacker == player_id, "tick"].tolist())

    used_hits = [False] * len(hit_ticks)
    markers = []

    for _, fire in fires.sort_values("tick").iterrows():
        tick = int(fire["tick"])
        speed, weapon = _sample_tick(ticks, speeds, weapons, tick)

        # Only mark weapons that have an accuracy cutoff (guns); grenades/knives are skipped
        if weapon is None or weapon != weapon:
            continue
        weapon = str(weapon)
        limit = WEAPON_ACCURACY_VELOCITY.get(weapon)
        if limit is None:
            continue

        hit = False
        for j, hit_tick in enumerate(hit_ticks):
            if used_hits[j]:
                continue
            if hit_tick < tick:
                continue
            if hit_tick > tick + window_ticks:
                break
            used_hits[j] = True
            hit = True
            break

        markers.append(
            {
                "tick": tick,
                "speed": speed,
                "accurate": speed <= limit,
                "hit": hit,
                "weapon": weapon,
            }
        )

    hits = sum(1 for m in markers if m["hit"])
    print(f"[Info] Parsed {len(markers)} shot points ({hits} hits)")
    return markers


def select_player(df):
    players = df[["steamid", "name"]].drop_duplicates().reset_index(drop=True)

    print("\n=== Players ===")
    for idx, row in players.iterrows():
        print(f"{idx}: {row['name']} ({row['steamid']})")

    try:
        selected_idx = int(input("Select a player number: "))
        steamid = players.iloc[selected_idx]["steamid"]
        print(f"Selected: {players.iloc[selected_idx]['name']}\n")
    except Exception:
        print("Invalid input, defaulting to the first player\n")
        steamid = players.iloc[0]["steamid"]

    return df[df["steamid"] == steamid].reset_index(drop=True)


def parse_pressed_keys(buttons_val):
    if buttons_val is None or (
        isinstance(buttons_val, float) and math.isnan(buttons_val)
    ):
        buttons_val = 0
    return extract_buttons(int(buttons_val))


def _render_tick(data, overlays, idx):
    """Push one demo tick's state into the overlays."""
    key_overlay, mouse_overlay, velocity_overlay = overlays
    tick = int(data["tick"][idx])
    pressed_keys = parse_pressed_keys(data["buttons"][idx])
    weapon = data["active_weapon_name"][idx]

    key_overlay.updateKeys(pressed_keys, weapon, tick)
    mouse_overlay.update_trail(data["yaw"][idx], data["pitch"][idx], pressed_keys, tick)
    velocity_overlay.update_velocity(data["velocity"][idx], pressed_keys, weapon, tick)


def _reset_trails(overlays):
    _, mouse_overlay, velocity_overlay = overlays
    mouse_overlay.reset()
    velocity_overlay.reset()


def _index_for_tick(ticks, tick):
    idx = int(ticks.searchsorted(tick, side="right") - 1)
    if idx < 0:
        return 0
    if idx >= len(ticks):
        return len(ticks) - 1
    return idx


def follow_playback(netcon, data, ticks, overlays):
    """Render the overlay at whatever tick CS2 is currently playing.

    The tick is polled from CS2 over netcon, so pausing, seeking and changing
    the playback speed with CS2's normal replay controls are followed for free.
    """
    last_tick = None
    last_idx = None
    demo_warned = False

    print("[Ready] Use CS2's normal demo controls; the overlay follows automatically.")

    while True:
        # Check once which demo is loaded so we can warn about a mismatch.
        if last_tick is None:
            info = netcon.get_info()
            if info:
                expected = os.path.basename(getattr(config, "DEMO_PATH", "") or "")
                playing = os.path.basename(info.get("demo") or "")
                if expected and playing and playing != expected and not demo_warned:
                    print(
                        f"[Warning] CS2 is playing '{playing}' but DEMO_PATH is "
                        f"'{expected}'. Parsing a different demo shows wrong data."
                    )
                    demo_warned = True

        tick = netcon.get_tick()
        if tick is None:
            time.sleep(config.NETCON_POLL_INTERVAL)
            continue

        # Ignore tiny backward jitter from the console; treat larger jumps as seeks.
        if last_tick is not None and 0 <= (last_tick - tick) <= 2:
            time.sleep(config.NETCON_POLL_INTERVAL)
            continue

        if VERBOSE and tick != last_tick:
            print(f"tick: {tick}")

        idx = _index_for_tick(ticks, tick)

        if (
            last_tick is None
            or tick < last_tick
            or (tick - last_tick) > config.MAX_CATCHUP_TICKS
        ):
            # First frame, seek, or respawn gap: start the trails fresh.
            _reset_trails(overlays)
            _render_tick(data, overlays, idx)
        elif tick > last_tick and last_idx is not None:
            # Catch up every tick in between so the graph stays continuous.
            for i in range(last_idx + 1, idx + 1):
                _render_tick(data, overlays, i)

        last_tick = tick
        last_idx = idx

        time.sleep(config.NETCON_POLL_INTERVAL)


def play_demo(overLay):
    overlays = (
        overLay.key_overlay,
        overLay.mouse_overlay,
        overLay.velocity_overlay,
    )

    df, parser = load_demo_dataframe()
    df = select_player(df)

    # Parse all shot points for the match (including hit detection) and hand them to the velocity overlay
    steamid = df.iloc[0]["steamid"] if not df.empty else None
    shots = build_shot_markers(parser, df, steamid)
    overLay.velocity_overlay.set_shots(shots)

    # Array views for fast per-tick lookup.
    data = {name: df[name].to_numpy() for name in PLAYBACK_COLUMNS}
    ticks = df["tick"].to_numpy()

    netcon = NetconClient(config.NETCON_HOST, config.NETCON_PORT, config.NETCON_TIMEOUT)
    print(f"Connecting to CS2 netcon at {config.NETCON_HOST}:{config.NETCON_PORT} ...")
    while not netcon.connect():
        print(
            "  ... waiting for CS2. Launch it with "
            f"`-insecure -netconport {config.NETCON_PORT}` and open a demo."
        )
        time.sleep(config.NETCON_RECONNECT_INTERVAL)
    print("[OK] Connected to CS2 netcon.")

    follow_playback(netcon, data, ticks, overlays)
