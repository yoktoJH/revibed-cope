from PyQt5.QtCore import QRect
from PyQt5.QtGui import QColor

# Qt-free shared constants / definitions (also used by the offline exporter).
from .definitions import TICKRATE, WEAPON_ACCURACY_VELOCITY


######################### Path configuration #########################
DEMO_PATH = r""

# CS2's network console. Launch the game with `-insecure -netconport 2121`
# (on Windows you may also need `-tools` with the Workshop Tools installed).
# The tick is read from here, so the overlay follows CS2's normal replay controls.
NETCON_HOST = "127.0.0.1"
NETCON_PORT = 2121
NETCON_TIMEOUT = 0.25            # Per-query socket timeout (seconds)
NETCON_POLL_INTERVAL = 0.05      # How often the playback tick is polled (seconds)
NETCON_RECONNECT_INTERVAL = 1.0  # Retry delay while waiting for CS2 (seconds)

# Demo auto-detection: when no demo path is given, ask CS2 (via netcon) which
# demo it is replaying and parse that file. Poll interval while waiting.
DEMO_DETECT_INTERVAL = 1.0      # Seconds between "what demo is playing?" polls

# Game State Integration (GSI). CS2 can POST JSON state to a local HTTP server
# described by a `gamestate_integration_*.cfg` in `game/csgo/cfg`. During demo /
# GOTV playback the payload tells us which player is being spectated, so the
# overlay can follow whoever you switch to in-game. If no config is found the
# overlay falls back to manual switching with PLAYER_NEXT_KEY.
GSI_ENABLED = True
GSI_HOST = "127.0.0.1"
GSI_PORT = 47321
GSI_CONFIG_NAME = "gamestate_integration_cs2overlay.cfg"
GSI_STALE_SECONDS = 15.0         # Ignore GSI data older than this (falls back to manual)


######################### Tunable parameters #########################

SCREEN_WIDTH = 2560             # Screen resolution (None = auto-detect primary screen)
SCREEN_HEIGHT = 1440

KEY_LAYOUT_SCALE = 1.0          # Keys overlay scale

MOUSE_YAW_SCALE = 1.0           # Mouse yaw sensitivity scale
MOUSE_PITCH_SCALE = 1.0         # Mouse pitch sensitivity scale
MOUSE_LAYOUT_SCALE = 0.5        # Mouse overlay scale

VELOCITY_LAYOUT_SCALE = 1.0     # Velocity overlay scale

MOUSE_TRAIL_DURATION = 0.5      # How long the mouse trail stays visible
VELOCITY_TRAIL_DURATION = 2.0   # How long the velocity trail stays visible

KEY_HOLD_DURATION = 0.1         # How long the weapon-switch key stays lit

# A tick jump larger than this (e.g. seeking, respawning) resets the trails
# instead of drawing a long line across the gap.
MAX_CATCHUP_TICKS = 256

VERBOSE = False                 # True = print per-poll debug info

######################### Control keys #########################

MOUSE_CENTER_KEY = 'F5'         # Re-center the mouse overlay
MOUSE_TOGGLE_KEY = 'F6'         # Show/hide mouse overlay
KEY_TOGGLE_KEY = 'F7'           # Show/hide keys overlay
VELOCITY_TOGGLE_KEY = 'F8'      # Show/hide velocity overlay
PLAYER_NEXT_KEY = 'F9'          # Switch to the next demo player (manual override)
PLAYER_AUTO_KEY = 'F11'         # Toggle auto-follow (GSI) on/off

######################### Component colors #########################

# QColor(R, G, B, A)  0-255, A optional = alpha (0 fully transparent, 255 opaque)
KEY_PRESSED_COLOR = QColor(0, 180, 0)           # Key pressed color
KEY_RELEASED_COLOR = QColor(150, 150, 150)  # Key released color

MOUSE_PRESSED_COLOR = QColor(0, 255, 0)     # Mouse button pressed color
MOUSE_RELEASED_COLOR = QColor(255, 0, 0)    # Mouse button released color

VELOCITY_BKG_COLOR = QColor(0, 0, 0, 100)            # Velocity overlay background
VELOCITY_ATTACK_COLOR = QColor(255, 0, 0)           # Velocity line color (above cutoff / inaccurate)
VELOCITY_NORMAL_COLOR = QColor(0, 200, 255)         # Velocity line color (below cutoff)
VELOCITY_ACCURACY_COLOR = QColor(255, 255, 0, 180)  # Accuracy cutoff line color

# Shot markers (points on the velocity graph)
SHOT_HIT_COLOR = QColor(0, 220, 90)                 # Accurate + hit: green filled circle
SHOT_ACCURATE_COLOR = QColor(255, 255, 255)         # Accurate + miss: white filled circle
VELOCITY_INACCURATE_COLOR = QColor(255, 60, 60)     # Inaccurate (fired while moving): red cross

# Player label (shows which player the overlay is currently tracking)
PLAYER_LABEL_BKG_COLOR = QColor(0, 0, 0, 150)

# Hit detection: match a fire event with a player_hurt within N ticks after it
SHOT_HIT_WINDOW_TICKS = 2


###################### Key and weapon configuration #########################

# Button mapping; only the key on the right is worth changing
BUTTON_MAP = {
    "IN_FORWARD": "W",
    "IN_BACK": "S",
    "IN_MOVELEFT": "A",
    "IN_MOVERIGHT": "D",
    "IN_JUMP": "SPACE",
    "IN_DUCK": "CTRL",
    "IN_SPEED": "SHIFT",
    "IN_ATTACK": "M1",
    "IN_ATTACK2": "M2",
    "IN_RELOAD": "R",
    "IN_USE": "E",
    "IN_INSPECT": "F",
}

UTILITY_WEAPON_MAP = {
        "Flashbang": "C",
        "Smoke Grenade": "X",
        "Molotov": "Z",
        "Incendiary Grenade": "Z",
        "High Explosive Grenade": "V",
        "Decoy Grenade": "4",
    }

# Key layout
KEYS = [
    ("1", 20, 10),
    ("2", 80, 10),
    ("3", 140, 10),
    ("4", 200, 10),
    ("Q", 40, 70),
    ("W", 100, 70),
    ("E", 160, 70),
    ("R", 220, 70),
    ("A", 60, 130),
    ("S", 120, 130),
    ("D", 180, 130),
    ("F", 240, 130),
    ("SHIFT", 10, 190, 70),
    ("Z", 90, 190, 50),
    ("X", 150, 190, 50),
    ("C", 210, 190, 50),
    ("V", 270, 190, 50),
    ("CTRL", 10, 250, 70),
    ("SPACE", 90, 250, 230),
    ("M1", 330, 10, 60),
    ("M2", 330, 70, 60),
    ("M3", 330, 130, 60),
]
KEY_LAYOUT = {
    item[0]: QRect(
        int(item[1] * KEY_LAYOUT_SCALE),
        int(item[2] * KEY_LAYOUT_SCALE),
        int((item[3] if len(item) == 4 else 50) * KEY_LAYOUT_SCALE),
        int(50 * KEY_LAYOUT_SCALE),
    )
    for item in KEYS
}

# TICKRATE and WEAPON_ACCURACY_VELOCITY are imported from .definitions above.

######################### Fixed data #########################

WEAPON_NAME = {
    "primary": [
        "AK-47",
        "AUG",
        "AWP",
        "FAMAS",
        "G3SG1",
        "Galil AR",
        "M249",
        "M4A4",
        "MAC-10",
        "P90",
        "MP5-SD",
        "UMP-45",
        "XM1014",
        "PP-Bizon",
        "MAG-7",
        "Negev",
        "Sawed-Off",
        "MP7",
        "MP9",
        "Nova",
        "SCAR-20",
        "SG 553",
        "SSG 08",
        "M4A1-S",
    ],
    "secondary": [
        "Desert Eagle",
        "Dual Berettas",
        "Five-SeveN",
        "Glock-18",
        "Tec-9",
        "P2000",
        "P250",
        "USP-S",
        "CZ75-Auto",
        "R8 Revolver",
    ],
    "knife": [
        "Knife",
        "knife",
        "knife_t",
        "Bayonet",
        "Classic Knife",
        "Flip Knife",
        "Gut Knife",
        "Karambit",
        "M9 Bayonet",
        "Huntsman Knife",
        "Falchion Knife",
        "Bowie Knife",
        "Butterfly Knife",
        "Shadow Daggers",
        "Paracord Knife",
        "Survival Knife",
        "Ursus Knife",
        "Navaja Knife",
        "Nomad Knife",
        "Stiletto Knife",
        "Talon Knife",
        "Skeleton Knife",
        "Kukri Knife",
    ],
    "utility": [
        "Zeus x27",
        "Flashbang",
        "High Explosive Grenade",
        "Smoke Grenade",
        "Molotov",
        "Decoy Grenade",
        "Incendiary Grenade",
        "C4 Explosive",
    ],
}
