import time

import keyboard

from .config import (
    MOUSE_TOGGLE_KEY,
    KEY_TOGGLE_KEY,
    VELOCITY_TOGGLE_KEY,
    MOUSE_CENTER_KEY,
    PLAYER_NEXT_KEY,
    PLAYER_AUTO_KEY,
)
from .state import (
    mouse_show_flag,
    key_show_flag,
    velocity_show_flag,
    mouse_offset_flag,
    player_selection,
)

POLL_INTERVAL = 0.01  # Idle poll interval, avoids busy-waiting a full CPU core
DEBOUNCE_INTERVAL = 0.2


def _toggle(flag, key: str, name: str) -> None:
    if flag.is_set():
        flag.clear()
        action = "hide"
    else:
        flag.set()
        action = "show"
    print(f"[keys] {key} pressed, {action} {name}")
    time.sleep(DEBOUNCE_INTERVAL)


def listen_keyboard():
    """Listen for keys that show/hide the overlays.

    Demo playback itself is controlled from CS2 (Shift+F2 demo bar, space,
    demo_gototick, demo_timescale, ...), so this only toggles the overlay.
    """
    mouse_show_flag.set()
    key_show_flag.set()
    velocity_show_flag.set()

    while True:
        if keyboard.is_pressed(MOUSE_TOGGLE_KEY):
            _toggle(mouse_show_flag, MOUSE_TOGGLE_KEY, "mouse overlay")
        elif keyboard.is_pressed(KEY_TOGGLE_KEY):
            _toggle(key_show_flag, KEY_TOGGLE_KEY, "keys overlay")
        elif keyboard.is_pressed(VELOCITY_TOGGLE_KEY):
            _toggle(velocity_show_flag, VELOCITY_TOGGLE_KEY, "velocity overlay")
        elif keyboard.is_pressed(MOUSE_CENTER_KEY):
            mouse_offset_flag.set()
            print(f"[keys] {MOUSE_CENTER_KEY} pressed, re-centering mouse overlay")
            time.sleep(DEBOUNCE_INTERVAL)
        elif keyboard.is_pressed(PLAYER_NEXT_KEY):
            player = player_selection.cycle(1)
            if player:
                print(f"[keys] {PLAYER_NEXT_KEY} pressed, showing {player['name']} (manual)")
            else:
                print(f"[keys] {PLAYER_NEXT_KEY} pressed, players are still loading")
            time.sleep(DEBOUNCE_INTERVAL)
        elif keyboard.is_pressed(PLAYER_AUTO_KEY):
            auto = player_selection.toggle_auto()
            state = "on" if auto else "off"
            print(f"[keys] {PLAYER_AUTO_KEY} pressed, auto-follow {state}")
            time.sleep(DEBOUNCE_INTERVAL)
        else:
            time.sleep(POLL_INTERVAL)
