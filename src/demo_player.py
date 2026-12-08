import math
import time

import numpy as np
from demoparser2 import DemoParser

from . import config
from .config import (
    TICKRATE,
    DELAY_TICK_THRESHOLD,
    VERBOSE,
    WEAPON_ACCURACY_VELOCITY,
    SHOT_HIT_WINDOW_TICKS,
)
from .buttons import extract_buttons
from .state import pause_flag, skip_to_tick, skip_to_tick_lock, tick_rate_scale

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


def wait_for_initial_skip():
    if skip_to_tick[0] is not None:
        return
    print("[Waiting for a seek tick; no seek command detected yet...]")
    while skip_to_tick[0] is None:
        time.sleep(0.2)


def jump_to_tick(ticks, target_tick):
    idx = ticks.searchsorted(target_tick, side="left")
    if idx >= len(ticks):
        idx = len(ticks) - 1

    print(
        f"[Seek] Jumped to tick: {target_tick}, "
        f"index:{idx} (actual_tick={ticks[idx]}), waiting for F9 to start playback"
    )
    return idx


def sync_tick_time(base_time, base_tick, tick):
    now = time.time()
    if base_time is None:
        return now, 0.0
    target_time = base_time + (tick - base_tick) / (TICKRATE * tick_rate_scale[0])

    # ===== Single sleep (precise wait) =====
    sleep_time = target_time - now
    if sleep_time < 0:
        if VERBOSE:
            print(f"[DELAY] tick={tick} delay={-sleep_time * 1000:.2f}ms")
    else:
        if VERBOSE:
            print(f"[SYNC] base_tick={base_tick} tick={tick} sleep={sleep_time * 1000:.2f}ms")
        if sleep_time > 0 and not pause_flag.is_set():
            time.sleep(sleep_time)

    return base_time, -sleep_time


def parse_pressed_keys(buttons_val):
    if buttons_val is None or (
        isinstance(buttons_val, float) and math.isnan(buttons_val)
    ):
        buttons_val = 0
    return extract_buttons(int(buttons_val))


def update_overlays(overlays, data, idx):
    keyOverlay, mouseOverlay, velocityOverlay = overlays
    pressed_keys = parse_pressed_keys(data["buttons"][idx])
    weapon = data["active_weapon_name"][idx]

    keyOverlay.updateKeys(pressed_keys, weapon)
    mouseOverlay.update_trail(data["yaw"][idx], data["pitch"][idx], pressed_keys)
    velocityOverlay.update_velocity(
        data["velocity"][idx], pressed_keys, weapon, int(data["tick"][idx])
    )


def play_loop(df, start_idx, overlays, ticks):
    # Only do array indexing per tick; avoid costly operations like df.iloc / row["x"]
    data = {name: df[name].to_numpy() for name in PLAYBACK_COLUMNS}
    total = len(df)
    idx = start_idx
    base_time = time.time()
    base_tick = ticks[idx]

    pause_flag.set()

    while idx < total:
        tick = ticks[idx]
        if VERBOSE:
            print(f"tick: {tick} (index: {idx})")

        # Pause & seek handling
        while pause_flag.is_set():
            time.sleep(0.05)

            with skip_to_tick_lock:
                if skip_to_tick[0] is not None and skip_to_tick[0] != tick:
                    base_tick = skip_to_tick[0]
                    base_time = None
                    print(f"base_tick updated to {base_tick} due to skip")
                    idx = jump_to_tick(ticks, skip_to_tick[0])
                    tick = ticks[idx]
                    skip_to_tick[0] = None

        # Time sync
        base_time, delay = sync_tick_time(base_time, base_tick, tick)
        if delay >= DELAY_TICK_THRESHOLD / (TICKRATE * tick_rate_scale[0]):
            # Lag exceeds the tick threshold, skip the corresponding ticks to catch up
            idx += int(delay * TICKRATE * tick_rate_scale[0])
            if idx >= total:
                break

        # Parse inputs + update overlays
        update_overlays(overlays, data, idx)

        idx += 1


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

    ticks = df["tick"].values

    wait_for_initial_skip()

    with skip_to_tick_lock:
        start_idx = jump_to_tick(ticks, skip_to_tick[0])
        skip_to_tick[0] = None

    play_loop(df, start_idx, overlays, ticks)
