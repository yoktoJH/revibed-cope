import math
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
from .cs2_paths import find_demo_file
from .gsi import gsi_state
from .netcon import NetconClient
from .state import player_selection, demo_ready, demo_playback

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


def _clean_name(value, fallback):
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return fallback
    text = str(value).strip()
    return text or fallback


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


def _markers_from_events(fires, hurts, ticks, speeds, weapons, player_id, window_ticks):
    """Build shot markers for one player from already-parsed fire/hurt events."""
    if fires is None or fires.empty:
        return []

    player_fires = fires[fires["user_steamid"].map(_norm_steamid) == player_id]
    if player_fires.empty:
        return []

    # Ticks where this player dealt damage, used to classify a shot as a hit
    hit_ticks = []
    if hurts is not None and not hurts.empty:
        attacker = hurts["attacker_steamid"].map(_norm_steamid)
        hit_ticks = sorted(int(t) for t in hurts.loc[attacker == player_id, "tick"].tolist())

    used_hits = [False] * len(hit_ticks)
    markers = []

    for _, fire in player_fires.sort_values("tick").iterrows():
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

    return markers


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
    markers = _markers_from_events(
        fires, hurts, ticks, speeds, weapons, player_id, window_ticks
    )
    if not markers:
        print("[Info] This player has no shot events, no shot markers will be shown")
        return markers

    hits = sum(1 for m in markers if m["hit"])
    print(f"[Info] Parsed {len(markers)} shot points ({hits} hits)")
    return markers


def parse_all_shot_markers(parser, player_tables, window_ticks=None):
    """Parse shot events once, then build shot markers for every demo player."""
    window_ticks = SHOT_HIT_WINDOW_TICKS if window_ticks is None else window_ticks
    empty = {steamid: [] for steamid in player_tables}

    print("Parsing shot events (weapon_fire / player_hurt)...")
    try:
        events = dict(parser.parse_events(["weapon_fire", "player_hurt"]))
    except Exception as exc:  # noqa: BLE001 - a parse failure must not abort playback
        print(f"[Warning] Failed to parse shot events, no shot markers will be shown: {exc}")
        return empty

    fires = events.get("weapon_fire")
    hurts = events.get("player_hurt")
    if fires is None or fires.empty:
        print("[Info] No weapon_fire events found, no shot markers will be shown")
        return empty

    shots = {}
    total = 0
    for steamid, table in player_tables.items():
        data = table["data"]
        markers = _markers_from_events(
            fires,
            hurts,
            table["ticks"],
            data["velocity"],
            data["active_weapon_name"],
            steamid,
            window_ticks,
        )
        shots[steamid] = markers
        total += len(markers)

    print(f"[Info] Parsed {total} shot points across {len(player_tables)} players")
    return shots


def build_player_tables(df):
    """Split the all-players dataframe into per-player numpy tables.

    Returns ``(player_list, tables)`` where ``player_list`` is a list of
    ``{"steamid", "name"}`` dicts (in first-appearance order) and ``tables`` maps
    a normalized SteamID to ``{"ticks": ndarray, "data": {column: ndarray}}``.
    """
    df = df.copy()
    df["_sid"] = df["steamid"].map(_norm_steamid)
    df = df[df["_sid"] != ""]

    first_rows = df[["_sid", "name"]].drop_duplicates(subset=["_sid"]).reset_index(drop=True)
    player_list = [
        {"steamid": row["_sid"], "name": _clean_name(row["name"], row["_sid"])}
        for _, row in first_rows.iterrows()
    ]

    tables = {}
    for steamid, sub in df.groupby("_sid", sort=False):
        sub = sub.sort_values("tick")
        tables[str(steamid)] = {
            "ticks": sub["tick"].to_numpy(),
            "data": {name: sub[name].to_numpy() for name in PLAYBACK_COLUMNS},
        }
    return player_list, tables


def parse_pressed_keys(buttons_val):
    if buttons_val is None or (
        isinstance(buttons_val, float) and math.isnan(buttons_val)
    ):
        buttons_val = 0
    return extract_buttons(int(buttons_val))


def _render_tick(data, overlay_manager, idx):
    """Push one demo tick's state into the overlays."""
    tick = int(data["tick"][idx])
    pressed_keys = parse_pressed_keys(data["buttons"][idx])
    weapon = data["active_weapon_name"][idx]

    overlay_manager.key_overlay.updateKeys(pressed_keys, weapon, tick)
    overlay_manager.mouse_overlay.update_trail(
        data["yaw"][idx], data["pitch"][idx], pressed_keys, tick
    )
    overlay_manager.velocity_overlay.update_velocity(
        data["velocity"][idx], pressed_keys, weapon, tick
    )


def _reset_trails(overlay_manager):
    overlay_manager.mouse_overlay.reset()
    overlay_manager.velocity_overlay.reset()
    overlay_manager.key_overlay.reset()


def _index_for_tick(ticks, tick):
    idx = int(ticks.searchsorted(tick, side="right") - 1)
    if idx < 0:
        return 0
    if idx >= len(ticks):
        return len(ticks) - 1
    return idx


def _choose_player(player_tables):
    """Pick the player to show for this frame.

    Auto mode follows the GSI spectated player when available; otherwise the
    thread-safe manual selection (hotkey cycling) is used.
    """
    snap = player_selection.snapshot()
    current = snap["current"]
    if current is None:
        return None, "manual"

    if config.GSI_ENABLED and snap["auto"] and gsi_state.active(config.GSI_STALE_SECONDS):
        spectated = _norm_steamid(gsi_state.snapshot()["spectated"])
        if spectated in player_tables:
            player_selection.select_steamid(spectated)
            return spectated, "gsi"

    if current["steamid"] in player_tables:
        return current["steamid"], "manual"
    return None, "manual"


def _switch_player(overlay_manager, name, shots, mode):
    overlay_manager.velocity_overlay.set_shots(shots)
    overlay_manager.player_overlay.set_player(name, mode)
    print(f"[Player] Now showing {name} ({mode})")


def _demo_key(path):
    """Normalize a demo path to its file name so absolute/relative forms match."""
    text = str(path or "").strip().strip('"').replace("\\", "/").rstrip("/")
    return text.rsplit("/", 1)[-1].lower()


def follow_playback(netcon, player_tables, shots_by_player, overlay_manager):
    """Render the overlay at whatever tick CS2 is currently playing.

    The tick is polled from CS2 over netcon, so pausing, seeking and changing
    the playback speed with CS2's normal replay controls are followed for free.
    The tracked player is chosen from GSI (spectated) or the manual hotkey
    selection.

    Returns the demo path reported by CS2 when it changes (i.e. the user loaded
    a different demo); the caller is expected to re-parse and follow it.
    """
    names = {
        player["steamid"]: player["name"]
        for player in player_selection.snapshot()["players"]
    }
    parsed_key = _demo_key(getattr(config, "DEMO_PATH", "") or "")

    last_tick = None
    last_idx = None
    current_sid = None
    current_mode = None

    print("[Ready] Use CS2's normal demo controls; the overlay follows automatically.")

    while True:
        state = netcon.get_state()
        tick = state["tick"] if state else None
        if tick is None:
            # Demo finished/unloaded, game closed, or netcon is unreachable:
            # stop refreshing ``demo_playback`` so the overlay hides once the
            # staleness timeout passes.
            time.sleep(config.NETCON_POLL_INTERVAL)
            continue

        # CS2 answered with a tick: a demo is loaded and replaying (paused still
        # counts). This keeps the overlay on screen.
        demo_playback.mark_active()

        # If CS2 is now replaying a different demo, stop and let the caller
        # re-parse it. Otherwise the overlay would render old tables at the new
        # demo's ticks (completely wrong positions/players).
        playing = state.get("demo")
        if parsed_key and playing and _demo_key(playing) != parsed_key:
            print(f"[Demo] CS2 switched to '{playing}'.")
            return playing

        # Ignore tiny backward jitter from the console; treat larger jumps as seeks.
        if last_tick is not None and 0 <= (last_tick - tick) <= 2:
            time.sleep(config.NETCON_POLL_INTERVAL)
            continue

        steamid, mode = _choose_player(player_tables)
        if steamid is None:
            time.sleep(config.NETCON_POLL_INTERVAL)
            continue

        if steamid != current_sid:
            name = names.get(steamid, steamid)
            _switch_player(
                overlay_manager, name, shots_by_player.get(steamid, []), mode
            )
            current_sid = steamid
            current_mode = mode
            last_tick = None
            last_idx = None
        elif mode != current_mode:
            overlay_manager.player_overlay.set_player(
                names.get(steamid, steamid), mode
            )
            current_mode = mode

        table = player_tables[steamid]
        ticks = table["ticks"]
        data = table["data"]
        idx = _index_for_tick(ticks, tick)

        if VERBOSE and tick != last_tick:
            print(f"tick: {tick}")

        if (
            last_tick is None
            or tick < last_tick
            or (tick - last_tick) > config.MAX_CATCHUP_TICKS
        ):
            # First frame, player switch, seek, or respawn gap: start fresh.
            _reset_trails(overlay_manager)
            _render_tick(data, overlay_manager, idx)
        elif tick > last_tick and last_idx is not None:
            # Catch up every tick in between so the graph stays continuous.
            for i in range(last_idx + 1, idx + 1):
                _render_tick(data, overlay_manager, i)

        last_tick = tick
        last_idx = idx

        time.sleep(config.NETCON_POLL_INTERVAL)


def _connect_netcon():
    netcon = NetconClient(config.NETCON_HOST, config.NETCON_PORT, config.NETCON_TIMEOUT)
    print(f"Connecting to CS2 netcon at {config.NETCON_HOST}:{config.NETCON_PORT} ...")
    while not netcon.connect():
        print(
            "  ... waiting for CS2. Launch it with "
            f"`-insecure -netconport {config.NETCON_PORT}` and open a demo."
        )
        time.sleep(config.NETCON_RECONNECT_INTERVAL)
    print("[OK] Connected to CS2 netcon.")
    return netcon


def _wait_for_demo_path(netcon):
    """Ask CS2 which demo it is replaying and locate that file on disk.

    Lets the tool start with no demo path: the data appears a bit later (CS2's
    demo still has to be parsed), but the user does not have to pass the file.
    """
    print(
        "[Demo] No demo path set; waiting for CS2 to report the demo it is "
        "replaying (open a demo in CS2 to continue)..."
    )
    last_reported = None
    warned = False

    while True:
        reported = netcon.get_demo_path()

        if reported:
            if reported != last_reported:
                last_reported = reported
                warned = False
                print(f"[Demo] CS2 is replaying: {reported}")

            path = find_demo_file(reported)
            if path:
                print(f"[Demo] Found demo file: {path}")
                return path

            if not warned:
                print(
                    f"[Demo] '{reported}' is not on disk yet. Looking in CS2's "
                    "`game/csgo` and `replays` folders..."
                )
                warned = True

        time.sleep(config.DEMO_DETECT_INTERVAL)


def play_demo(overLay):
    """Parse the demo and follow playback, re-parsing when CS2 changes demos.

    Runs forever: if the user stops a demo and loads another one in CS2,
    ``follow_playback`` returns the newly reported demo, and we locate, parse and
    follow that instead of showing stale data from the previous demo.
    """
    netcon = None
    while True:
        # If no path is known, connect first and let CS2 tell us what it plays.
        if not config.DEMO_PATH:
            netcon = netcon or _connect_netcon()
            config.DEMO_PATH = _wait_for_demo_path(netcon)

        print(f"[Demo] Parsing {config.DEMO_PATH} ...")
        # The previous demo's data no longer matches what CS2 is replaying, so
        # keep the overlay hidden until this parse finishes.
        demo_ready.clear()
        df, parser = load_demo_dataframe()

        player_list, player_tables = build_player_tables(df)
        if not player_list:
            raise RuntimeError("No players found in the demo")
        player_selection.set_players(player_list)

        shots_by_player = parse_all_shot_markers(parser, player_tables)

        # Seed the overlays so the first frame shows the first player before playback.
        first = player_list[0]
        overLay.velocity_overlay.set_shots(shots_by_player.get(first["steamid"], []))
        overLay.player_overlay.set_player(
            first["name"], player_selection.snapshot()["mode"]
        )

        # The overlay now has data it can draw. It still stays hidden until CS2
        # is the focused window *and* still reports a playback tick (see
        # src/focus.py and DRAW_ONLY_WHILE_DEMO_PLAYING).
        demo_ready.set()

        netcon = netcon or _connect_netcon()
        reported = follow_playback(netcon, player_tables, shots_by_player, overLay)

        # CS2 switched demos: drop the old connection and re-detect/re-parse.
        netcon.close()
        netcon = None
        resolved = find_demo_file(reported)
        if resolved:
            print(f"[Demo] Reloading {resolved} ...")
            config.DEMO_PATH = resolved
        else:
            print(
                f"[Demo] '{reported}' is not on disk yet; waiting for it to "
                "appear..."
            )
            config.DEMO_PATH = ""
