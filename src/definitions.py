"""Shared, Qt-free constants and movement/shooting definitions.

The rules below follow the definitions published with the pirateswap.com
"CS2 Run & Gun" data analysis:

- A shot is **standing still** when horizontal speed is <= 5 u/s.
- The **accuracy window** is 34% of the weapon's top movement speed. At or
  below it a shot is accurate; above it the shot is "running"/inaccurate.
- A crouched shot counts as accurate even above the window (crouch-walking tops
  out at exactly 34%).
- Speed is horizontal speed measured from the position change between ticks.
- CS2 demos run at 64 tick.

Keeping these free of PyQt lets the offline exporter run on a headless machine
without Qt installed.
"""

TICKRATE = 64

# Movement / shot classification
STANDING_SPEED = 5.0            # u/s: at or below this the player is standing still
ACCURACY_FRACTION = 0.34        # fraction of weapon top speed that is still accurate
MAX_PLAUSIBLE_SPEED = 1000.0    # u/s: larger position jumps (teleports/respawns) are ignored
STANDING_WINDOW_SECONDS = 0.5   # window used for "held still" / counter-strafe checks
STANDING_WINDOW_TICKS = int(round(STANDING_WINDOW_SECONDS * TICKRATE))  # 32 ticks

# Event matching
HIT_WINDOW_TICKS = 2            # damage up to N ticks after a shot counts as its hit
KILL_SHOT_WINDOW_TICKS = 3      # last shot within N ticks before a death is the killing shot

# Weapons the pirateswap analysis logs (rifles + Deagle). Other weapons still
# have an accuracy cutoff, but snipers/SMGs/pistols behave differently, so the
# exporter defaults to this subset. Use --weapons all to include every weapon.
ACCURACY_WEAPONS = (
    "AK-47",
    "M4A4",
    "M4A1-S",
    "FAMAS",
    "Galil AR",
    "AUG",
    "SG 553",
    "Desert Eagle",
)

# Weapon accuracy cutoff (u/s) = 0.34 * top movement speed.
WEAPON_ACCURACY_VELOCITY = {
    "AK-47": 73.1,
    "AUG": 74.8,
    "AWP": 33,
    "FAMAS": 74.8,
    "G3SG1": 40.8,
    "Galil AR": 73.1,
    "M249": 66.3,
    "M4A4": 76.5,
    "SG 553": 71.4,
    "SCAR-20": 40.8,
    "SSG 08": 78.2,
    "XM1014": 73.1,
    "Negev": 51,
    "Sawed-Off": 71.4,
    "MP5-SD": 79.9,
    "UMP-45": 78.2,
    "PP-Bizon": 81.6,
    "MAC-10": 81.6,
    "P90": 78.2,
    "MP7": 74.8,
    "MP9": 81.6,
    "Nova": 74.8,
    "M4A1-S": 76.5,
    "Desert Eagle": 78.2,
    "Dual Berettas": 81.6,
    "Five-SeveN": 81.6,
    "Glock-18": 81.6,
    "Tec-9": 81.6,
    "P2000": 81.6,
    "P250": 81.6,
    "USP-S": 81.6,
    "CZ75-Auto": 81.6,
    "R8 Revolver": 180,
}
