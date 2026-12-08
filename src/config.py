from PyQt5.QtCore import QRect
from PyQt5.QtGui import QColor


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

# Tick rate
TICKRATE = 64

######################### Fixed data #########################

# Weapon accuracy cutoff speed (u/s)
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
