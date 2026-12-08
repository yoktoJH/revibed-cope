import time

import keyboard

from .config import (
    PAUSE_KEY,
    MOUSE_TOGGLE_KEY,
    KEY_TOGGLE_KEY,
    VELOCITY_TOGGLE_KEY,
    SLOWMO_KEY,
    NORMALSPEED_KEY,
    FASTMO_KEY,
    MOUSE_CENTER_KEY,
)
from .state import (
    pause_flag,
    mouse_show_flag,
    key_show_flag,
    velocity_show_flag,
    tick_rate_scale,
    mouse_offset_flag,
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


def _set_speed(scale: float) -> None:
    tick_rate_scale[0] = scale
    print(f"[keys] Playback speed set to {scale}x")
    time.sleep(DEBOUNCE_INTERVAL)


def listen_keyboard():
    """Listen for keys: play/pause and show/hide overlays."""
    mouse_show_flag.set()
    key_show_flag.set()
    velocity_show_flag.set()

    while True:
        if keyboard.is_pressed(PAUSE_KEY):
            if pause_flag.is_set():
                print(f"[keys] {PAUSE_KEY} pressed, resuming playback")
                pause_flag.clear()
            else:
                print(f"[keys] {PAUSE_KEY} pressed, pausing playback")
                pause_flag.set()
            time.sleep(DEBOUNCE_INTERVAL)
        elif keyboard.is_pressed(MOUSE_TOGGLE_KEY):
            _toggle(mouse_show_flag, MOUSE_TOGGLE_KEY, "mouse overlay")
        elif keyboard.is_pressed(KEY_TOGGLE_KEY):
            _toggle(key_show_flag, KEY_TOGGLE_KEY, "keys overlay")
        elif keyboard.is_pressed(VELOCITY_TOGGLE_KEY):
            _toggle(velocity_show_flag, VELOCITY_TOGGLE_KEY, "velocity overlay")
        elif keyboard.is_pressed(SLOWMO_KEY):
            _set_speed(0.5)
        elif keyboard.is_pressed(NORMALSPEED_KEY):
            _set_speed(1.0)
        elif keyboard.is_pressed(FASTMO_KEY):
            _set_speed(2.0)
        elif keyboard.is_pressed(MOUSE_CENTER_KEY):
            mouse_offset_flag.set()
            print(f"[keys] {MOUSE_CENTER_KEY} pressed, re-centering mouse overlay")
            time.sleep(DEBOUNCE_INTERVAL)
        else:
            time.sleep(POLL_INTERVAL)
