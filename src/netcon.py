"""Talk to CS2's netcon (network console) port to read demo playback state.

CS2 must be launched with ``-insecure -netconport <port>`` (on Windows the
Workshop Tools may also need to be installed). We passively query the console
for the current *file tick* and never change playback speed or pause state, so
the overlay simply follows whatever the user does with CS2's normal replay
controls (pause, seek, speed, round/kill navigation, ...).

The tick reported by ``demo_marktick`` / ``demo_info`` is the demo file tick,
which is exactly the ``tick`` value produced by demoparser2, so there is no
offset or drift to manage.
"""

import re
import socket
import time

# demo_marktick: "Marked tick 39262"
MARK_TICK_RE = re.compile(r"Marked tick (\d+)")
# demo_info: "Currently playing 12500 of 160000 ticks (0:03:15 / 0:41:40)"
INFO_TICK_RE = re.compile(r"Currently playing (\d+) of (\d+) ticks")
# demo_info: "at 1.00x speed"
INFO_SPEED_RE = re.compile(r"at ([\d.]+)x speed")
# demo_info: "Demo contents for demo.dem:" (greedy so Windows drive letters like
# "C:\..." are not cut at the drive colon; "." won't cross newlines)
INFO_DEMO_RE = re.compile(r"Demo contents for (.+):")


class NetconClient:
    """Minimal blocking client for the CS2 netcon port."""

    def __init__(self, host: str = "127.0.0.1", port: int = 2121, timeout: float = 0.25):
        self.host = host
        self.port = int(port)
        self.timeout = timeout
        self._sock = None
        self._buffer = ""

    @property
    def connected(self) -> bool:
        return self._sock is not None

    def connect(self) -> bool:
        """Open the TCP connection. Safe to call repeatedly."""
        self.close()
        try:
            sock = socket.create_connection((self.host, self.port), timeout=self.timeout)
            sock.settimeout(self.timeout)
            self._sock = sock
            self._buffer = ""
            return True
        except OSError:
            self._sock = None
            return False

    def close(self) -> None:
        if self._sock is not None:
            try:
                self._sock.close()
            except OSError:
                pass
        self._sock = None
        self._buffer = ""

    # -- low level -------------------------------------------------------

    def _send(self, command: str) -> bool:
        if not self.connected and not self.connect():
            return False
        try:
            self._sock.sendall((command + "\n").encode("utf-8", errors="ignore"))
            return True
        except OSError:
            self.close()
            return False

    def _read_until(self, pattern, deadline: float):
        """Read until ``pattern`` matches the buffer or the deadline passes."""
        while True:
            match = pattern.search(self._buffer)
            if match:
                return match

            remaining = deadline - time.monotonic()
            if remaining <= 0 or self._sock is None:
                return None

            try:
                self._sock.settimeout(min(remaining, self.timeout))
                chunk = self._sock.recv(4096)
            except socket.timeout:
                return None
            except OSError:
                self.close()
                return None

            if not chunk:
                self.close()
                return None

            self._buffer += chunk.decode("utf-8", errors="ignore")
            if len(self._buffer) > 65536:
                self._buffer = self._buffer[-8192:]

    def _query(self, command: str, pattern, timeout=None):
        if not self.connected and not self.connect():
            return None
        # Discard stale output from a previous command before asking again.
        self._buffer = ""
        if not self._send(command):
            return None
        deadline = time.monotonic() + (self.timeout if timeout is None else timeout)
        # Keep the buffer: get_info() reads extra fields (speed, demo name) from it.
        return self._read_until(pattern, deadline)

    def command(self, command: str) -> None:
        """Fire a console command (no response is read)."""
        self._send(command)

    # -- high level ------------------------------------------------------

    def get_tick(self):
        """Return the current demo file tick, or None if no demo is playing."""
        match = self._query("demo_marktick", MARK_TICK_RE)
        if match:
            return int(match.group(1))

        # Fall back to demo_info on builds where demo_marktick is unavailable.
        info = self.get_info()
        return info["tick"] if info else None

    def get_info(self):
        """Return dict(tick, total, speed, demo) via demo_info, or None."""
        match = self._query("demo_info", INFO_TICK_RE)
        if not match:
            return None

        # Speed / demo name may arrive in the same chunk; try a tiny extra read.
        extra_deadline = time.monotonic() + min(self.timeout, 0.05)
        self._read_until(INFO_SPEED_RE, extra_deadline)

        speed = 1.0
        speed_match = INFO_SPEED_RE.search(self._buffer)
        if speed_match:
            try:
                speed = float(speed_match.group(1))
            except ValueError:
                pass

        demo = None
        demo_match = INFO_DEMO_RE.search(self._buffer)
        if demo_match:
            demo = demo_match.group(1).strip()

        self._buffer = ""
        return {
            "tick": int(match.group(1)),
            "total": int(match.group(2)),
            "speed": speed,
            "demo": demo,
        }
