import sys
import os
import threading
from PyQt5.QtWidgets import QApplication

import src.config

from src.overlay import OverlayManager
from src.key_listener import listen_keyboard
from src.log_watcher import tail_console_log
from src.demo_player import play_demo
from src.config import PAUSE_KEY, SLOWMO_KEY, NORMALSPEED_KEY, FASTMO_KEY

# Priority: CLI argument > DEMO_PATH environment variable > src/config.py DEMO_PATH > fallback below
# Optional fallback demo path. Leave empty to rely on the CLI/env/config value.
DEFAULT_DEMO_PATH = r""


def resolve_demo_path(argv) -> str:
    """Resolve the demo path and normalize it (avoids duplicate separators in Windows paths)."""
    candidates = [
        argv[1] if len(argv) > 1 else "",
        os.environ.get("DEMO_PATH", ""),
        src.config.DEMO_PATH,
        DEFAULT_DEMO_PATH,
    ]
    for candidate in candidates:
        if candidate and candidate.strip():
            return os.path.normpath(candidate.strip().strip('"'))
    return ""


def update_cfg(cfg_path: str = "game_config.cfg") -> None:
    """
    Update the CS2 game config file.
    Automatically binds the pause, fast-forward and slow-motion keys.
    """
    lines = [
        f'alias "demopause" "demo_pause; bind {PAUSE_KEY} demoresume"',
        f'alias "demoresume" "demo_resume; bind {PAUSE_KEY} demopause"',
        f'bind "{PAUSE_KEY}" "demoresume"',
        "",
        'alias "slowmo" "host_timescale 0.5"',
        'alias "normalspeed" "host_timescale 1.0"',
        'alias "fastmo" "host_timescale 2.0"',
        f'bind "{SLOWMO_KEY}" "slowmo"',
        f'bind "{FASTMO_KEY}" "fastmo"',
        f'bind "{NORMALSPEED_KEY}" "normalspeed"',
    ]

    content = "\n".join(lines) + "\n"
    with open(cfg_path, "w", encoding="utf-8") as f:
        f.write(content)

    print(f"[OK] Config file written: {os.path.abspath(cfg_path)}")


if __name__ == "__main__":
    update_cfg()

    demo_path = resolve_demo_path(sys.argv)
    if demo_path:
        src.config.DEMO_PATH = demo_path
        if not os.path.exists(demo_path):
            print(f"[Warning] Demo file does not exist: {demo_path}")
    else:
        print("[Warning] No demo path given. Start with `python main.py <demo path>`")

    app = QApplication(sys.argv[:1])

    overlay = OverlayManager()
    overlay.show()

    threading.Thread(target=listen_keyboard, args=(), daemon=True).start()
    threading.Thread(
        target=tail_console_log,
        args=(),
        daemon=True,
    ).start()
    threading.Thread(
        target=play_demo,
        args=(overlay,),
        daemon=True,
    ).start()

    sys.exit(app.exec_())
