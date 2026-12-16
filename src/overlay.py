from PyQt5.QtCore import Qt, QTimer, QRect, QPointF
from PyQt5.QtGui import QPainter, QPen, QFont, QColor
from PyQt5.QtWidgets import QApplication, QWidget

from .config import *

from .focus import FocusMonitor
from .state import (
    mouse_show_flag,
    key_show_flag,
    velocity_show_flag,
    mouse_offset_flag,
    demo_ready,
    demo_playback,
    force_show_flag,
)

KEY_LAYOUT_WIDTH = 410
KEY_LAYOUT_HEIGHT = 320

VELOCITY_LAYOUT_WIDTH = 600
VELOCITY_LAYOUT_HEIGHT = 200
MAX_VELOCITY = 350


def is_nan(value) -> bool:
    """None / NaN check, works with numpy scalars."""
    return value is None or value != value


_screen_size = None


def get_screen_size():
    """Use the resolution from config if set; if None, read the primary screen resolution."""
    global _screen_size
    if _screen_size is None:
        if SCREEN_WIDTH and SCREEN_HEIGHT:
            _screen_size = (SCREEN_WIDTH, SCREEN_HEIGHT)
        else:
            screen = QApplication.primaryScreen()
            size = screen.size() if screen else None
            _screen_size = (size.width(), size.height()) if size else (1920, 1080)
    return _screen_size


class KeyOverlay:
    def __init__(self):
        self.current_keys = set()
        self.current_weapon = ""
        self.key_timers = {}
        self.current_tick = 0

        # Initial drag rectangle
        self.rect = QRect(
            300,
            200,
            int(KEY_LAYOUT_WIDTH * KEY_LAYOUT_SCALE),
            int(KEY_LAYOUT_HEIGHT * KEY_LAYOUT_SCALE),
        )
        self.dragging = False
        self.drag_offset = None

    def weapon_to_key(self, weapon_name: str) -> str:
        primary_weapons = WEAPON_NAME["primary"]
        secondary_weapons = WEAPON_NAME["secondary"]
        knives = WEAPON_NAME["knife"]
        utility = WEAPON_NAME["utility"]

        if weapon_name in primary_weapons:
            return "1"
        elif weapon_name in secondary_weapons:
            return "2"
        elif weapon_name in knives:
            return "3"
        elif weapon_name in utility:
            return UTILITY_WEAPON_MAP.get(weapon_name, "4")
        else:
            return "4"

    def updateKeys(self, pressed_keys: list, weapon: str, tick: int = 0):
        # Tick-based so the state freezes while the demo is paused.
        if tick:
            self.current_tick = int(tick)
        now = self.current_tick
        if is_nan(weapon):
            weapon = None

        if weapon != self.current_weapon:
            # When dead / spectator, weapon is None, so don't light up any weapon-switch key
            if weapon:
                key = self.weapon_to_key(weapon)
                if key in {"1", "2", "3", "4", "Z", "X", "C", "V"}:
                    self.key_timers[key] = now + int(KEY_HOLD_DURATION * TICKRATE)
            self.current_weapon = weapon

        instant_keys = {BUTTON_MAP.get(k, k) for k in pressed_keys if k in BUTTON_MAP}
        sustained_keys = {k for k, expire in self.key_timers.items() if expire >= now}
        self.current_keys = instant_keys | sustained_keys

    def reset(self):
        """Drop transient key state, e.g. when switching to another player."""
        self.current_keys = set()
        self.current_weapon = ""
        self.key_timers = {}

    def paint(self, painter: QPainter):
        painter.setFont(QFont("Arial", 12, QFont.Bold))
        for key, r in KEY_LAYOUT.items():
            # Offset the base key layout to the current rect position
            rect = QRect(
                r.x() + self.rect.x(),
                r.y() + self.rect.y(),
                r.width(),
                r.height(),
            )
            is_pressed = key in self.current_keys
            color = KEY_PRESSED_COLOR if is_pressed else KEY_RELEASED_COLOR
            painter.setBrush(color)
            painter.setPen(Qt.NoPen)
            painter.drawRoundedRect(rect, 8, 8)
            painter.setPen(Qt.white if is_pressed else Qt.black)
            painter.drawText(rect, Qt.AlignCenter, key)


class MouseOverlay:
    def __init__(self):
        self.trail_duration = MOUSE_TRAIL_DURATION
        self.yaw_scale = MOUSE_YAW_SCALE
        self.pitch_scale = MOUSE_PITCH_SCALE
        self.size_scale = MOUSE_LAYOUT_SCALE

        screen_width, screen_height = get_screen_size()

        self.width = screen_width * self.size_scale
        self.height = screen_height * self.size_scale

        # Define the drawing area, centered on the screen
        self.rect = QRect(
            int((screen_width - self.width) / 2),
            int((screen_height - self.height) / 2),
            int(self.width),
            int(self.height),
        )

        self.offset_yaw = 0
        self.offset_pitch = 0
        self.mouse_trail = []
        self.current_tick = 0

    def _trail_ticks(self):
        return max(1, int(self.trail_duration * TICKRATE))

    def _prune(self):
        cutoff = self.current_tick - self._trail_ticks()
        self.mouse_trail = [p for p in self.mouse_trail if p[3] >= cutoff]

    def reset(self):
        self.mouse_trail.clear()

    def update_trail(self, yaw, pitch, pressed_keys, tick: int = 0):
        if is_nan(yaw) or is_nan(pitch):
            return
        if tick:
            self.current_tick = int(tick)
        mouse_buttons = set()
        if "IN_ATTACK" in pressed_keys:
            mouse_buttons.add("M1")
        if "IN_ATTACK2" in pressed_keys:
            mouse_buttons.add("M2")
        self.mouse_trail.append((yaw, pitch, mouse_buttons, self.current_tick))
        self._prune()

    def adjust_offset_if_wrap(self, yaw, pitch):
        """
        Check whether the mouse point is close to the drawing-area border (within
        5%); if so, adjust the offset.
        """
        alpha = 0.05  # Border threshold ratio
        center_yaw = 0
        center_pitch = 0

        flag = False

        x = (0.5 - (yaw + self.offset_yaw) / 360) * self.width * self.yaw_scale
        y = (0.5 + (pitch + self.offset_pitch) / 180) * self.height * self.pitch_scale

        # print(x, y, yaw, pitch, self.offset_yaw, self.offset_pitch)
        # Left/right border
        if flag or x < self.width * alpha or x > self.width * (1 - alpha):
            flag = True

        # Top/bottom border
        if flag or y < self.height * alpha or y > self.height * (1 - alpha):
            flag = True

        if flag or mouse_offset_flag.is_set():
            # Bring the current point back to the screen center
            self.offset_yaw = center_yaw - yaw
            self.offset_pitch = center_pitch - pitch
            mouse_offset_flag.clear()
            return True
        return flag

    def paint(self, painter: QPainter):
        self._prune()
        coords = [(yaw, pitch, keys) for yaw, pitch, keys, _t in self.mouse_trail]

        for i in range(1, len(coords)):
            yaw1, pitch1, keys1 = coords[i - 1]
            yaw2, pitch2, keys2 = coords[i]

            if self.adjust_offset_if_wrap(yaw2, pitch2):
                self.mouse_trail.clear()
                coords = []
                break

            # Map to the centered-rectangle coordinates

            x1 = (
                0.5 - (yaw1 + self.offset_yaw) / 360
            ) * self.width * self.yaw_scale + self.rect.x()
            y1 = (
                0.5 + (pitch1 + self.offset_pitch) / 180
            ) * self.height * self.pitch_scale + self.rect.y()
            x2 = (
                0.5 - (yaw2 + self.offset_yaw) / 360
            ) * self.width * self.yaw_scale + self.rect.x()
            y2 = (
                0.5 + (pitch2 + self.offset_pitch) / 180
            ) * self.height * self.pitch_scale + self.rect.y()

            color = MOUSE_PRESSED_COLOR if "M1" in keys2 else MOUSE_RELEASED_COLOR
            pen = QPen(color)
            pen.setWidth(4)
            painter.setPen(pen)
            painter.drawLine(
                QPointF(float(x1), float(y1)), QPointF(float(x2), float(y2))
            )

        if coords:

            yaw, pitch, keys = coords[-1]

            x = (0.5 - (yaw + self.offset_yaw) / 360) * self.width * self.yaw_scale
            y = (
                (0.5 + (pitch + self.offset_pitch) / 180)
                * self.height
                * self.pitch_scale
            )

            x = self.rect.x() + x % self.rect.width()
            y = self.rect.y() + y % self.rect.height()

            brush_color = MOUSE_PRESSED_COLOR if "M1" in keys else MOUSE_RELEASED_COLOR
            painter.setBrush(brush_color)
            painter.setPen(Qt.NoPen)
            painter.drawEllipse(QPointF(float(x), float(y)), 6, 6)


class VelocityOverlay:
    """Velocity curve + weapon accuracy cutoff + shot markers.

    The horizontal axis is tick-based (window length = VELOCITY_TRAIL_DURATION
    seconds * TICKRATE), so shot markers land exactly on the tick they occurred
    on, unaffected by wall-clock jitter.
    """

    def __init__(self):
        screen_width, screen_height = get_screen_size()

        self.width = int(VELOCITY_LAYOUT_WIDTH * VELOCITY_LAYOUT_SCALE)
        self.height = int(VELOCITY_LAYOUT_HEIGHT * VELOCITY_LAYOUT_SCALE)
        self.rect = QRect(
            50, screen_height - self.height - 100, self.width, self.height
        )

        self.trail_duration = VELOCITY_TRAIL_DURATION
        self.max_velocity = MAX_VELOCITY
        # Each element: (tick, speed, pressed_keys)
        self.velocity_data = []
        # Shot points for the whole match: [{tick, speed, accurate, hit, weapon}, ...]
        self.shots = []
        self.current_tick = 0
        self.weapon = ""
        # Last weapon that has an accuracy cutoff. Kept while holding a weapon
        # without one (knife, grenade, ...) so the cutoff line does not vanish.
        self.accuracy_weapon = ""
        self.accuracy_limit = None

        self.dragging = False
        self.drag_offset = None

    def set_shots(self, shots):
        """Set the shot points for the whole match. Called once by demo_player after parsing."""
        self.shots = sorted(shots, key=lambda s: s["tick"])

    def reset(self):
        """Drop the buffered curve, e.g. after a seek or respawn gap."""
        self.velocity_data.clear()
        # Forget the last gun: after a seek/player switch that weapon may be
        # wrong, so don't keep drawing its cutoff line.
        self.accuracy_weapon = ""
        self.accuracy_limit = None

    def update_velocity(self, v, pressed_keys=set(), weapon_name="", tick=0):
        if is_nan(v):
            v = 0.0
        # When dead / spectator, weapon is NaN; keep an empty string so the cutoff isn't misjudged
        self.weapon = "" if is_nan(weapon_name) else weapon_name
        limit = WEAPON_ACCURACY_VELOCITY.get(self.weapon)
        if limit is not None:
            # Remember the last gun; non-gun weapons keep the previous cutoff line.
            self.accuracy_weapon = self.weapon
            self.accuracy_limit = limit
        self.current_tick = int(tick)

        self.velocity_data.append((self.current_tick, float(v), pressed_keys))

        window_ticks = self._window_ticks()
        window_start = self.current_tick - window_ticks
        self.velocity_data = [
            (t, s, keys)
            for t, s, keys in self.velocity_data
            if window_start <= t <= self.current_tick
        ]

    def _window_ticks(self):
        return max(1, int(self.trail_duration * TICKRATE))

    def _x(self, tick, window_start, window_ticks):
        frac = (tick - window_start) / window_ticks
        return self.rect.x() + frac * self.rect.width()

    def _y(self, speed):
        clamped = min(max(speed, 0.0), self.max_velocity)
        return (
            self.rect.y()
            + self.rect.height()
            - (clamped / self.max_velocity) * self.rect.height()
        )

    def paint(self, painter: QPainter):
        # Set a clip region so drawing never leaves the rectangle
        painter.save()
        painter.setClipRect(self.rect)

        # Background
        painter.fillRect(self.rect, VELOCITY_BKG_COLOR)
        if not self.velocity_data:
            painter.restore()
            return

        window_ticks = self._window_ticks()
        window_start = self.current_tick - window_ticks
        # Use the last gun's cutoff even while holding a knife/grenade, so the
        # accuracy line stays visible until the next gun.
        limit = self.accuracy_limit
        limit_weapon = self.accuracy_weapon

        # ---- Velocity line (red above the cutoff, cyan below) ----
        coords = [
            (
                self._x(t, window_start, window_ticks),
                self._y(s),
                s,
            )
            for t, s, keys in self.velocity_data
        ]
        for i in range(1, len(coords)):
            x1, y1, s1 = coords[i - 1]
            x2, y2, s2 = coords[i]
            inaccurate = limit is not None and s2 > limit
            pen = QPen(VELOCITY_ATTACK_COLOR if inaccurate else VELOCITY_NORMAL_COLOR)
            pen.setWidth(2)
            painter.setPen(pen)
            painter.drawLine(QPointF(x1, y1), QPointF(x2, y2))

        # ---- Weapon accuracy cutoff line (dashed) ----
        if limit is not None:
            y = self._y(limit)

            pen = QPen()
            pen.setStyle(Qt.DashLine)
            pen.setWidth(2)
            pen.setColor(VELOCITY_ACCURACY_COLOR)
            painter.setPen(pen)
            painter.drawLine(
                QPointF(self.rect.x(), y), QPointF(self.rect.x() + self.rect.width(), y)
            )

            painter.setPen(Qt.yellow)
            painter.setFont(QFont("Arial", 10, QFont.Bold))
            painter.drawText(
                self.rect.x() + 10, int(y) - 5, f"{limit_weapon} accuracy: {limit:.1f}"
            )

        # ---- Shot markers ----
        # accurate + hit: green filled circle / accurate + miss: white filled circle / inaccurate: red cross
        for shot in self.shots:
            tick = shot["tick"]
            if tick < window_start or tick > self.current_tick:
                continue

            x = self._x(tick, window_start, window_ticks)
            y = self._y(shot["speed"])

            if not shot.get("accurate", True):
                # Inaccurate (fired while moving): cross. Green if it still
                # connected, red if it missed.
                color = SHOT_HIT_COLOR if shot.get("hit") else VELOCITY_INACCURATE_COLOR
                pen = QPen(color)
                pen.setWidth(2)
                painter.setPen(pen)
                painter.setBrush(Qt.NoBrush)
                r = 5
                painter.drawLine(QPointF(x - r, y - r), QPointF(x + r, y + r))
                painter.drawLine(QPointF(x + r, y - r), QPointF(x - r, y + r))
            else:
                color = SHOT_HIT_COLOR if shot.get("hit") else SHOT_ACCURATE_COLOR
                painter.setBrush(color)
                painter.setPen(QPen(QColor(0, 0, 0, 180)))
                painter.drawEllipse(QPointF(x, y), 4, 4)

        # ---- Current speed / status text ----
        current_velocity = self.velocity_data[-1][1]
        if limit is not None:
            accurate_now = current_velocity <= limit
            status = "ACCURATE" if accurate_now else "MOVING"
            color = SHOT_HIT_COLOR if accurate_now else VELOCITY_ATTACK_COLOR
            label = f"{status}  {current_velocity:.1f} u/s"
        else:
            color = Qt.white
            label = f"{current_velocity:.1f} u/s"

        painter.setPen(color)
        painter.setFont(QFont("Arial", 12, QFont.Bold))
        painter.drawText(self.rect.x() + 10, self.rect.y() + 20, label)

        # Restore painter state and remove clipping
        painter.restore()


class PlayerOverlay:
    """Small always-on label showing which player is being tracked."""

    def __init__(self):
        self.width = 520
        self.height = 40
        # Anchored to the top-left corner of the screen (the other panels start
        # further in), so the label never sits over the middle of the view.
        self.rect = QRect(12, 12, self.width, self.height)
        self.name = ""
        self.mode = ""

    def set_player(self, name, mode):
        self.name = name or ""
        self.mode = mode or ""

    def paint(self, painter: QPainter):
        if not self.name:
            return
        painter.setBrush(PLAYER_LABEL_BKG_COLOR)
        painter.setPen(Qt.NoPen)
        painter.drawRoundedRect(self.rect, 10, 10)
        painter.setPen(Qt.white)
        painter.setFont(QFont("Arial", 12, QFont.Bold))
        mode = "GSI auto" if self.mode == "gsi" else "manual"
        painter.drawText(self.rect, Qt.AlignCenter, f"{self.name}  [{mode}]")


class OverlayManager(QWidget):
    def __init__(self):
        super().__init__()
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        # Never activate the overlay window: it must not pull focus away from
        # CS2, otherwise clicking/dragging it would hide the overlay (it is only
        # drawn while CS2 is focused) and the game would lose keyboard input.
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)

        flags = Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
        no_focus = getattr(Qt, "WindowDoesNotAcceptFocus", None)
        if no_focus is not None:
            flags |= no_focus
        self.setWindowFlags(flags)

        self.setGeometry(0, 0, *get_screen_size())
        self.setWindowTitle("CS2 Overlay Manager")

        self.key_overlay = KeyOverlay()
        self.mouse_overlay = MouseOverlay()
        self.velocity_overlay = VelocityOverlay()
        self.player_overlay = PlayerOverlay()

        self.dragging_overlay = None
        self.drag_offset = None

        self.focus_monitor = FocusMonitor(CS2_PROCESS_NAMES, CS2_WINDOW_TITLES)
        # None = unknown (check unavailable / no foreground window), so the
        # overlay keeps drawing and only hides when another window is known.
        self.cs2_focused = None
        if not self.focus_monitor.supported:
            print(
                "[Focus] Foreground-window detection is unavailable on this "
                "platform; the overlay will only be drawn once a demo has been "
                "loaded."
            )

        # The overlay was visible on the previous frame, so the first timer tick
        # still repaints (and clears the window if it must stay hidden).
        self._was_visible = True

        self.focus_timer = QTimer(self)
        self.focus_timer.timeout.connect(self.poll_focus)
        self.focus_timer.start(max(50, int(FOCUS_POLL_INTERVAL_MS)))

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(50)

    def closeEvent(self, event):
        self.timer.stop()
        self.focus_timer.stop()
        super().closeEvent(event)

    def poll_focus(self):
        """Refresh whether CS2 is the foreground window and repaint on change."""
        focused = self.focus_monitor.is_cs2_focused()
        if focused == self.cs2_focused:
            return
        self.cs2_focused = focused
        if VERBOSE:
            print(f"[Focus] CS2 focused: {focused}")
        self.update()

    def should_draw(self):
        """Whether the overlay may paint right now.

        Needs a demo that is both parsed and still being replayed by CS2, plus
        CS2 being the focused window (which doubles as the fallback when the
        focus check is not supported). While the focus state is unknown, keep
        drawing. The ``OVERLAY_FORCE_KEY`` manual override always wins.
        """
        # Manual override (OVERLAY_FORCE_KEY): the user asked for the overlay,
        # show it no matter what the focus check or the demo gate says.
        if force_show_flag.is_set():
            return True
        # Dragging always wins: the overlay must stay visible while the user
        # moves a panel, even if focus reporting is momentarily inconclusive.
        if self.dragging_overlay is not None:
            return True
        if DRAW_ONLY_WHILE_DEMO_PLAYING and not self.demo_is_live():
            return False
        if not FOCUS_ONLY_WHEN_CS2_FOCUSED:
            return True
        return self.cs2_focused is not False

    @staticmethod
    def demo_is_live():
        """True while a parsed demo is still being replayed by CS2.

        CS2 only answers the playback tick while a demo is loaded, so a closed
        demo (or a closed game) lets the tick go stale and the overlay hides.
        """
        if not demo_ready.is_set():
            return False
        return demo_playback.active(DEMO_ACTIVE_TIMEOUT)

    def refresh(self):
        """Repaint, including one last frame when the overlay just hid."""
        visible = self.should_draw()
        if visible or self._was_visible:
            self._was_visible = visible
            self.update()

    def mousePressEvent(self, event):
        pos = event.pos()
        # Check whether the click lands inside the keys or velocity overlay rectangle
        if self.key_overlay.rect.contains(pos):
            self.dragging_overlay = self.key_overlay
            self.drag_offset = pos - self.key_overlay.rect.topLeft()
        elif self.velocity_overlay.rect.contains(pos):
            self.dragging_overlay = self.velocity_overlay
            self.drag_offset = pos - self.velocity_overlay.rect.topLeft()

    def mouseMoveEvent(self, event):
        if self.dragging_overlay:
            new_pos = event.pos() - self.drag_offset
            self.dragging_overlay.rect.moveTopLeft(new_pos)

    def mouseReleaseEvent(self, event):
        self.dragging_overlay = None
        self.drag_offset = None

    def paintEvent(self, event):
        painter = QPainter(self)
        if not self.should_draw():
            self.clear_frame(painter)
            return
        # Draw order: velocity -> keys -> mouse -> player label
        if velocity_show_flag.is_set():
            self.velocity_overlay.paint(painter)
        if key_show_flag.is_set():
            self.key_overlay.paint(painter)
        if mouse_show_flag.is_set():
            self.mouse_overlay.paint(painter)
        self.player_overlay.paint(painter)

    @staticmethod
    def clear_frame(painter: QPainter):
        """Erase the last frame so nothing stays on screen while hidden."""
        painter.setCompositionMode(QPainter.CompositionMode_Source)
        painter.fillRect(painter.window(), Qt.transparent)
        painter.setCompositionMode(QPainter.CompositionMode_SourceOver)
