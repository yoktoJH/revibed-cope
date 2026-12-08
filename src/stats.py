"""Offline movement/shooting statistics for CS2 demos.

Parses a ``.dem`` with demoparser2 and derives the metrics described on
pirateswap.com's "CS2 Run & Gun" page (``/data-jeff``):

- speed is horizontal speed from the per-tick position change at 64 tick;
- standing still = speed <= 5 u/s;
- the accuracy window = 34% of the weapon's top movement speed
  (``WEAPON_ACCURACY_VELOCITY``), and a crouched shot counts as accurate;
- shots are grouped into bursts using the recorded fire key, then classified
  as tap (1) / burst (2-4) / spray (5+);
- the first bullet of each burst gets a strategy label:
  hold / counter-strafe / jiggle / run-and-gun.

This module intentionally does not import PyQt, so it can run headless.
"""

import math

import numpy as np
import pandas as pd
from demoparser2 import DemoParser

from .buttons import KEY_MAPPING
from .definitions import (
    ACCURACY_WEAPONS,
    HIT_WINDOW_TICKS,
    KILL_SHOT_WINDOW_TICKS,
    MAX_PLAUSIBLE_SPEED,
    STANDING_SPEED,
    STANDING_WINDOW_TICKS,
    TICKRATE,
    WEAPON_ACCURACY_VELOCITY,
)

BUTTON_STATE_PROPS = (
    "usercmd_buttonstate_1",
    "usercmd_buttonstate_2",
    "usercmd_buttonstate_3",
)
IN_ATTACK = KEY_MAPPING["IN_ATTACK"]

TICK_PROPS = [
    "tick",
    "steamid",
    "name",
    "X",
    "Y",
    "Z",
    "ducking",
    "is_walking",
    "is_alive",
    "active_weapon_name",
    *BUTTON_STATE_PROPS,
]
GAME_EVENTS = ["weapon_fire", "player_hurt", "player_death"]


# --------------------------------------------------------------------------
# small helpers


def _norm_sid(value):
    """Normalize a steamid (int/str/NaN) to a plain string."""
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


def _ensure_buttons(df):
    """Build the pawn button bitmask from the usercmd button states if needed."""
    if "buttons" in df.columns:
        return df
    buttons = np.zeros(len(df), dtype=np.uint64)
    for shift, col in zip((0, 32, 64), BUTTON_STATE_PROPS):
        if col in df.columns:
            values = df[col].to_numpy(dtype=np.uint64, na_value=0)
            buttons |= values << np.uint64(shift)
    df = df.copy()
    df["buttons"] = buttons
    return df


def _sample(ticks, values, tick):
    """Value at or before ``tick`` (numpy arrays)."""
    idx = int(np.searchsorted(ticks, tick, side="right") - 1)
    if idx < 0 or idx >= len(values):
        return None
    return values[idx]


def _sample_speed(speed_ticks, speed_vals, tick, max_back=8):
    """Nearest non-NaN speed at or before ``tick`` (skips teleport outliers)."""
    idx = int(np.searchsorted(speed_ticks, tick, side="right") - 1)
    steps = 0
    while idx >= 0 and steps <= max_back:
        value = speed_vals[idx]
        if math.isfinite(value):
            return float(value)
        idx -= 1
        steps += 1
    return None


def _speed_series(g):
    """Horizontal speed (u/s) per tick, from the position change between ticks.

    Returns (ticks, speeds) where ``ticks[i]`` is the later tick of the interval
    the speed belongs to.
    """
    t = g["tick"].to_numpy(dtype=np.int64)
    x = pd.to_numeric(g["X"], errors="coerce").to_numpy(dtype=float)
    y = pd.to_numeric(g["Y"], errors="coerce").to_numpy(dtype=float)

    if "is_alive" in g.columns:
        alive = g["is_alive"].fillna(False).to_numpy(dtype=bool)
    else:
        alive = np.ones(len(g), dtype=bool)

    valid = alive & np.isfinite(x) & np.isfinite(y)
    tv = t[valid]
    xv = x[valid]
    yv = y[valid]
    if len(tv) < 2:
        return np.empty(0, dtype=np.int64), np.empty(0, dtype=float)

    dt = np.diff(tv).astype(float)
    dt[dt <= 0] = 1.0
    speeds = np.hypot(np.diff(xv), np.diff(yv)) / dt * TICKRATE
    # Ignore teleports / respawn jumps so they can't classify a shot.
    speeds[speeds > MAX_PLAUSIBLE_SPEED] = np.nan
    return tv[1:], speeds


def _classify_shot(speed, cutoff, crouched):
    if speed <= STANDING_SPEED:
        return "standing"
    if crouched or speed <= cutoff:
        return "accurate_moving"
    return "running"


def _window_speeds(speed_ticks, speed_vals, tick):
    lo = int(np.searchsorted(speed_ticks, tick - STANDING_WINDOW_TICKS, side="left"))
    hi = int(np.searchsorted(speed_ticks, tick, side="right"))
    return speed_vals[lo:hi]


def _standing_ms(speed_ticks, speed_vals, tick):
    """Consecutive time at <= 5 u/s immediately before the shot (ms).

    Only the shot's own tick yields 0 ms, matching the source definition.
    """
    idx = int(np.searchsorted(speed_ticks, tick, side="right") - 1)
    count = 0
    prev_tick = tick
    while idx >= 0:
        t = int(speed_ticks[idx])
        if speed_vals[idx] <= STANDING_SPEED and (prev_tick - t) <= 1:
            count += 1
            prev_tick = t
            idx -= 1
        else:
            break
    if count > 0:
        count -= 1
    return count * 1000.0 / TICKRATE


def _same_burst(t_arr, attack, t1, t2):
    """Whether two shots belong to the same burst (fire key held in between)."""
    span = t2 - t1 - 1
    if span <= 0:
        return True
    lo = int(np.searchsorted(t_arr, t1, side="right"))
    hi = int(np.searchsorted(t_arr, t2, side="left"))
    rows = hi - lo
    if rows < max(1, int(span * 0.8)):
        return False
    return bool(np.all(attack[lo:hi]))


def _match_hits(shot_ticks, hurt_ticks, window):
    used = [False] * len(hurt_ticks)
    hits = [False] * len(shot_ticks)
    j = 0
    for i, t in enumerate(shot_ticks):
        while j < len(hurt_ticks) and hurt_ticks[j] < t:
            j += 1
        k = j
        while k < len(hurt_ticks) and hurt_ticks[k] <= t + window:
            if not used[k]:
                used[k] = True
                hits[i] = True
                break
            k += 1
    return hits


def _pct(num, den):
    return round(100.0 * num / den, 2) if den else 0.0


def _burst_class(length):
    if length <= 1:
        return "tap"
    if length <= 4:
        return "burst"
    return "spray"


# --------------------------------------------------------------------------
# per-player analysis


def _analyze_player(g, fires, hurts, deaths, weapons_mode, include_shots):
    g = g.sort_values("tick").reset_index(drop=True)
    t_arr = g["tick"].to_numpy(dtype=np.int64)

    if "ducking" in g.columns:
        duck = g["ducking"].fillna(False).to_numpy(dtype=bool)
    else:
        duck = np.zeros(len(g), dtype=bool)
    weapons = g["active_weapon_name"].to_numpy(dtype=object)
    attack = (g["buttons"].to_numpy(dtype=np.uint64) & np.uint64(IN_ATTACK)) != 0

    speed_ticks, speed_vals = _speed_series(g)

    # ---- build shot list -------------------------------------------------
    shots = []
    for _, fire in fires.sort_values("tick").iterrows():
        tick = int(fire["tick"])
        weapon = _sample(t_arr, weapons, tick)
        if weapon is None or (isinstance(weapon, float) and math.isnan(weapon)):
            continue
        weapon = str(weapon)
        cutoff = WEAPON_ACCURACY_VELOCITY.get(weapon)
        if cutoff is None:
            continue
        if weapons_mode == "accuracy" and weapon not in ACCURACY_WEAPONS:
            continue

        speed = _sample_speed(speed_ticks, speed_vals, tick)
        if speed is None:
            speed = 0.0
        crouched = bool(_sample(t_arr, duck, tick) or False)

        shots.append(
            {
                "tick": tick,
                "weapon": weapon,
                "speed": float(speed),
                "cutoff": float(cutoff),
                "crouched": crouched,
                "class": _classify_shot(float(speed), float(cutoff), crouched),
            }
        )

    shot_ticks = [s["tick"] for s in shots]

    # ---- hits ------------------------------------------------------------
    hurt_ticks = [int(t) for t in hurts.sort_values("tick")["tick"].tolist()] if len(hurts) else []
    hit_flags = _match_hits(shot_ticks, hurt_ticks, HIT_WINDOW_TICKS)
    for s, hit in zip(shots, hit_flags):
        s["hit"] = bool(hit)

    # ---- bursts ----------------------------------------------------------
    burst_of = []  # burst index per shot
    burst_index = -1
    for i, s in enumerate(shots):
        if i == 0 or not _same_burst(t_arr, attack, shots[i - 1]["tick"], s["tick"]):
            burst_index += 1
        burst_of.append(burst_index)

    burst_lengths = {}
    for b in burst_of:
        burst_lengths[b] = burst_lengths.get(b, 0) + 1
    for s, b in zip(shots, burst_of):
        s["burst"] = b
        s["burst_length"] = burst_lengths[b]
        s["burst_class"] = _burst_class(burst_lengths[b])

    first_of_burst = [i for i, b in enumerate(burst_of) if i == 0 or burst_of[i - 1] != b]

    # ---- shot-level aggregates ------------------------------------------
    n_shots = len(shots)
    n_hits = sum(1 for s in shots if s["hit"])
    n_running = sum(1 for s in shots if s["class"] == "running")
    running_hits = sum(1 for s in shots if s["class"] == "running" and s["hit"])
    class_counts = {k: sum(1 for s in shots if s["class"] == k) for k in ("standing", "accurate_moving", "running")}

    summary = {
        "shots": n_shots,
        "hits": n_hits,
        "hit_rate_pct": _pct(n_hits, n_shots),
        "accurate_shots": n_shots - n_running,
        "accurate_hit_rate_pct": _pct(n_hits - running_hits, n_shots - n_running),
        "running_shots": n_running,
        "running_shot_rate_pct": _pct(n_running, n_shots),
        "running_hits": running_hits,
        "running_hit_rate_pct": _pct(running_hits, n_running),
        "standing_shots": class_counts["standing"],
        "standing_shot_rate_pct": _pct(class_counts["standing"], n_shots),
        "accurate_moving_shots": class_counts["accurate_moving"],
        "accurate_moving_rate_pct": _pct(class_counts["accurate_moving"], n_shots),
        "running_rate_shot_pct": _pct(class_counts["running"], n_shots),
    }

    # ---- first bullet of each burst -------------------------------------
    first = []
    for i in first_of_burst:
        s = shots[i]
        win = _window_speeds(speed_ticks, speed_vals, s["tick"])
        coverage = len(win) / float(STANDING_WINDOW_TICKS) if STANDING_WINDOW_TICKS else 0.0
        max_win = float(np.max(win)) if len(win) else s["speed"]
        held = coverage >= 0.9 and len(win) > 0 and bool(np.all(win <= STANDING_SPEED))

        run_and_gun = (not s["crouched"]) and s["speed"] > s["cutoff"]
        if run_and_gun:
            strategy = "run_and_gun"
        elif held:
            strategy = "hold"
        elif max_win > s["cutoff"]:
            strategy = "counter_strafe"
        else:
            strategy = "jiggle"

        ms = _standing_ms(speed_ticks, speed_vals, s["tick"])
        first.append(
            {
                "tick": s["tick"],
                "speed": s["speed"],
                "cutoff": s["cutoff"],
                "crouched": s["crouched"],
                "class": s["class"],
                "hit": s["hit"],
                "strategy": strategy,
                "held_still_500ms": held,
                "standing_ms": ms,
            }
        )

    n_first = len(first)
    first_class = {k: sum(1 for f in first if f["class"] == k) for k in ("standing", "accurate_moving", "running")}
    strat = {k: sum(1 for f in first if f["strategy"] == k) for k in ("hold", "counter_strafe", "jiggle", "run_and_gun")}
    held_count = sum(1 for f in first if f["held_still_500ms"])
    still_ms = [f["standing_ms"] for f in first if f["class"] == "standing"]
    if still_ms:
        ms_median = round(float(np.median(still_ms)), 1)
        ms_p25 = round(float(np.percentile(still_ms, 25)), 1)
        ms_p75 = round(float(np.percentile(still_ms, 75)), 1)
    else:
        ms_median = ms_p25 = ms_p75 = None

    summary.update(
        {
            "bursts": len(burst_lengths),
            "first_bullets": n_first,
            "first_standing": first_class["standing"],
            "first_standing_pct": _pct(first_class["standing"], n_first),
            "first_accurate_moving": first_class["accurate_moving"],
            "first_running": first_class["running"],
            "first_running_pct": _pct(first_class["running"], n_first),
            "held_still_500ms_pct": _pct(held_count, n_first),
            "standing_time_median_ms": ms_median,
            "standing_time_p25_ms": ms_p25,
            "standing_time_p75_ms": ms_p75,
            "strategy_hold": strat["hold"],
            "strategy_counter_strafe": strat["counter_strafe"],
            "strategy_jiggle": strat["jiggle"],
            "strategy_run_and_gun": strat["run_and_gun"],
            "strategy_hold_pct": _pct(strat["hold"], n_first),
            "strategy_counter_strafe_pct": _pct(strat["counter_strafe"], n_first),
            "strategy_jiggle_pct": _pct(strat["jiggle"], n_first),
            "strategy_run_and_gun_pct": _pct(strat["run_and_gun"], n_first),
        }
    )

    # ---- burst-class hit rates ------------------------------------------
    for cls in ("tap", "burst", "spray"):
        cls_shots = [s for s in shots if s["burst_class"] == cls]
        cls_hits = sum(1 for s in cls_shots if s["hit"])
        summary[f"{cls}_shots"] = len(cls_shots)
        summary[f"{cls}_shots_pct"] = _pct(len(cls_shots), n_shots)
        summary[f"{cls}_hit_rate_pct"] = _pct(cls_hits, len(cls_shots))
        summary[f"{cls}_bursts"] = len({s["burst"] for s in cls_shots})

    # ---- kills by burst class -------------------------------------------
    kills_by = {"tap": 0, "burst": 0, "spray": 0}
    kills_with_gun = 0
    if len(deaths) and shots:
        shot_ticks_arr = np.asarray(shot_ticks, dtype=np.int64)
        for _, death in deaths.sort_values("tick").iterrows():
            dt = int(death["tick"])
            j = int(np.searchsorted(shot_ticks_arr, dt, side="right") - 1)
            if j >= 0 and (dt - shot_ticks_arr[j]) <= KILL_SHOT_WINDOW_TICKS:
                kills_by[shots[j]["burst_class"]] += 1
                kills_with_gun += 1
    summary["kills_with_gun"] = kills_with_gun
    summary["kills_tap"] = kills_by["tap"]
    summary["kills_burst"] = kills_by["burst"]
    summary["kills_spray"] = kills_by["spray"]

    if include_shots:
        summary["_shots"] = shots
    return summary


# --------------------------------------------------------------------------
# demo-level driver


def _matches(selectors, steamid, name):
    if not selectors:
        return True
    sid = _norm_sid(steamid)
    nm = (name or "").lower()
    for sel in selectors:
        if _norm_sid(sel) == sid:
            return True
        if sel.lower() in nm:
            return True
    return False


def analyze_demo(demo_path, players=None, weapons="accuracy", include_shots=False):
    """Parse ``demo_path`` and return one summary dict per selected player."""
    parser = DemoParser(demo_path)

    print(f"Parsing ticks from {demo_path} ...")
    df = parser.parse_ticks(TICK_PROPS)
    df = _ensure_buttons(df)

    print("Parsing events (weapon_fire / player_hurt / player_death) ...")
    events = dict(parser.parse_events(GAME_EVENTS))
    fires = events.get("weapon_fire")
    hurts = events.get("player_hurt")
    deaths = events.get("player_death")

    empty = pd.DataFrame(columns=["tick"])

    results = []
    for steamid, g in df.groupby("steamid", sort=False):
        names = g["name"].dropna()
        name = str(names.iloc[0]) if len(names) else _norm_sid(steamid)
        if not _matches(players, steamid, name):
            continue

        sid = _norm_sid(steamid)
        if fires is not None and len(fires):
            p_fires = fires[fires["user_steamid"].map(_norm_sid) == sid]
        else:
            p_fires = empty

        if hurts is not None and len(hurts):
            dmg = pd.to_numeric(hurts.get("dmg_health", 0), errors="coerce").fillna(0) + pd.to_numeric(
                hurts.get("dmg_armor", 0), errors="coerce"
            ).fillna(0)
            attacker = hurts["attacker_steamid"].map(_norm_sid)
            p_hurts = hurts[(attacker == sid) & (dmg > 0)]
        else:
            p_hurts = empty

        if deaths is not None and len(deaths):
            p_deaths = deaths[deaths["attacker_steamid"].map(_norm_sid) == sid]
        else:
            p_deaths = empty

        summary = _analyze_player(g, p_fires, p_hurts, p_deaths, weapons, include_shots)
        summary = {"steamid": sid, "name": name, **summary}
        results.append(summary)
        print(f"  {name}: {summary['shots']} shots, {summary['hits']} hits")

    if not results:
        raise SystemExit("No players matched the selection.")
    return results
