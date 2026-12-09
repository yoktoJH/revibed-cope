"""Game State Integration (GSI) listener.

CS2 can POST a JSON snapshot of the game state to a local HTTP server when a
``gamestate_integration_*.cfg`` file in ``game/csgo/cfg`` points at it. During
demo / GOTV playback the payload's ``player`` block describes the entity being
spectated (``spectarget`` is the SteamID being watched, and the ``player``
SteamID is the spectated entity). That is how the overlay follows whoever you
switch to in CS2.

This module starts a tiny HTTP server on a background thread and keeps the
latest spectated SteamID in a thread-safe holder. It also helps locate the CS2
``cfg`` folder so the integration file can be detected (or installed with
``--install-gsi``).
"""

import json
import os
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

CONFIG_TEMPLATE = '''"CS2 Demo Visualizer Overlay"
{
    "uri"        "http://%(host)s:%(port)d/"
    "timeout"    "5.0"
    "buffer"     "0.1"
    "throttle"   "0.1"
    "heartbeat"  "5.0"
    "data"
    {
        "provider"               "1"
        "map"                    "1"
        "round"                  "1"
        "player_id"              "1"
        "player_state"           "1"
        "player_weapons"         "1"
        "allplayers_id"          "1"
        "allplayers_state"       "1"
        "allplayers_match_stats" "1"
        "allplayers_weapons"     "1"
        "allplayers_position"    "1"
    }
}
'''

CS2_FOLDER_NAMES = ("Counter-Strike Global Offensive", "Counter-Strike 2")


class GsiState:
    """Latest spectated player reported by CS2 (thread-safe)."""

    def __init__(self):
        self._lock = threading.Lock()
        self._spectated = ""
        self._name = ""
        self._players = {}       # steamid -> name
        self._last = 0.0
        self._count = 0

    def update(self, payload):
        player = payload.get("player") or {}
        spectated = str(player.get("spectarget") or "")
        name = str(player.get("name") or "")
        if not spectated:
            # Fall back to the ``player`` SteamID: during demo playback the
            # player block is the spectated entity, not the local user.
            spectated = str(player.get("steamid") or "")
        players = {}
        for steamid, player_data in (payload.get("allplayers") or {}).items():
            players[str(steamid)] = str((player_data or {}).get("name") or "")
        with self._lock:
            self._spectated = spectated
            self._name = name
            self._players = players
            self._last = time.monotonic()
            self._count += 1

    def snapshot(self):
        with self._lock:
            return {
                "spectated": self._spectated,
                "name": self._name,
                "players": dict(self._players),
                "last": self._last,
                "count": self._count,
            }

    def active(self, stale_seconds):
        """True if CS2 sent a payload recently enough to trust."""
        with self._lock:
            if self._count == 0:
                return False
            return (time.monotonic() - self._last) <= stale_seconds


gsi_state = GsiState()


class _Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", 0) or 0)
            body = self.rfile.read(length) if length else b"{}"
            payload = json.loads(body.decode("utf-8", errors="ignore") or "{}")
            gsi_state.update(payload)
        except Exception:  # noqa: BLE001 - a malformed payload must never crash the thread
            pass
        self.send_response(200)
        self.end_headers()

    def log_message(self, *args):  # silence the default request logging
        pass


_listener = None


def start(host, port):
    """Start the GSI HTTP listener on a daemon thread. Returns True on success."""
    global _listener
    if _listener is not None:
        return True
    try:
        httpd = ThreadingHTTPServer((host, int(port)), _Handler)
    except OSError as exc:
        print(f"[GSI] Could not listen on {host}:{port}: {exc}")
        return False
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    _listener = httpd
    return True


def _candidate_steam_roots():
    home = os.path.expanduser("~")
    roots = []
    if sys.platform.startswith("win"):
        for env in ("ProgramFiles(x86)", "ProgramFiles"):
            base = os.environ.get(env)
            if base:
                roots.append(os.path.join(base, "Steam"))
        roots += [r"C:\Program Files (x86)\Steam", r"C:\Steam"]
    elif sys.platform == "darwin":
        roots.append(os.path.join(home, "Library", "Application Support", "Steam"))
    else:
        roots += [
            os.path.join(home, ".steam", "steam"),
            os.path.join(home, ".steam", "root"),
            os.path.join(home, ".local", "share", "Steam"),
        ]
    return roots


def _steam_libraries(steam_root):
    libraries = [steam_root]
    vdf = os.path.join(steam_root, "steamapps", "libraryfolders.vdf")
    try:
        with open(vdf, encoding="utf-8", errors="ignore") as handle:
            text = handle.read()
    except OSError:
        return libraries
    for match in re.finditer(r'"path"\s*"([^"]+)"', text):
        libraries.append(match.group(1).replace("\\\\", "\\"))
    return libraries


def find_cs2_cfg_dirs():
    """Best-effort search for CS2's ``game/csgo/cfg`` folder(s)."""
    seen = []
    for root in _candidate_steam_roots():
        for library in _steam_libraries(root):
            for folder in CS2_FOLDER_NAMES:
                cfg = os.path.join(
                    library, "steamapps", "common", folder, "game", "csgo", "cfg"
                )
                if os.path.isdir(cfg) and cfg not in seen:
                    seen.append(cfg)
    return seen


def find_gsi_config(port):
    """Return the path of an installed GSI cfg that points at ``port``, if any."""
    needle = f":{int(port)}"
    for cfg_dir in find_cs2_cfg_dirs():
        try:
            names = os.listdir(cfg_dir)
        except OSError:
            continue
        for name in names:
            if not (name.startswith("gamestate_integration_") and name.endswith(".cfg")):
                continue
            path = os.path.join(cfg_dir, name)
            try:
                with open(path, encoding="utf-8", errors="ignore") as handle:
                    text = handle.read()
            except OSError:
                continue
            if needle in text:
                return path
    return None


def write_gsi_config(host, port, filename):
    """Install the GSI cfg into the first writable CS2 cfg folder.

    Returns the written path, or None if no CS2 folder was found/writable.
    """
    content = CONFIG_TEMPLATE % {"host": host, "port": int(port)}
    for cfg_dir in find_cs2_cfg_dirs():
        path = os.path.join(cfg_dir, filename)
        try:
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(content)
            return path
        except OSError:
            continue
    return None
