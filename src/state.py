import time
import threading

mouse_show_flag = threading.Event()
key_show_flag = threading.Event()
velocity_show_flag = threading.Event()

mouse_offset_flag = threading.Event()

# Set once a demo has been parsed and the overlay has data to draw. Cleared
# again while a changed demo is re-parsed. The window stays hidden before that
# (see DRAW_ONLY_WHILE_DEMO_PLAYING in config.py).
demo_ready = threading.Event()

# Manual visibility override (OVERLAY_FORCE_KEY): draw even when the focus/demo
# gate would hide the overlay.
force_show_flag = threading.Event()


class DemoPlaybackState:
    """Tracks the last time CS2 answered with a demo playback tick.

    CS2 only reports a tick while a demo is loaded and replaying, so letting
    this go stale is how the overlay learns that the demo (or the game) was
    closed. A *paused* demo still answers, which is what we want while
    reviewing a round.
    """

    def __init__(self):
        self._lock = threading.Lock()
        self._last = 0.0

    def mark_active(self):
        with self._lock:
            self._last = time.monotonic()

    def active(self, stale_seconds):
        """True if a playback tick was seen within ``stale_seconds``."""
        with self._lock:
            if not self._last:
                return False
            return (time.monotonic() - self._last) <= stale_seconds


demo_playback = DemoPlaybackState()


class PlayerSelection:
    """Thread-safe holder of the demo player the overlay is currently showing.

    Demo playback reads this, while the hotkey listener writes to it. ``auto``
    means "follow the spectated player from GSI when possible"; pressing the
    manual-cycle key turns it off so GSI stops fighting the user.
    """

    def __init__(self):
        self._lock = threading.Lock()
        self._players = []      # [{"steamid": str, "name": str}, ...]
        self._index = 0
        self._auto = True
        self._mode = "manual"   # informational: "gsi" or "manual"

    def set_players(self, players):
        with self._lock:
            self._players = list(players)
            if self._index >= len(self._players):
                self._index = 0

    def cycle(self, step=1):
        """Switch to another player and disable auto-follow. Returns the player."""
        with self._lock:
            if not self._players:
                return None
            self._index = (self._index + step) % len(self._players)
            self._auto = False
            return dict(self._players[self._index])

    def select_steamid(self, steamid):
        """Point the manual selection at ``steamid`` (used to keep GSI in sync)."""
        with self._lock:
            for i, player in enumerate(self._players):
                if player["steamid"] == steamid:
                    self._index = i
                    return True
        return False

    def toggle_auto(self):
        with self._lock:
            self._auto = not self._auto
            return self._auto

    def set_mode(self, mode):
        with self._lock:
            self._mode = mode

    def snapshot(self):
        with self._lock:
            current = dict(self._players[self._index]) if self._players else None
            return {
                "players": [dict(p) for p in self._players],
                "index": self._index,
                "current": current,
                "auto": self._auto,
                "mode": self._mode,
            }


player_selection = PlayerSelection()
