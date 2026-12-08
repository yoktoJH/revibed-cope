import sys
import os
import threading
from PyQt5.QtWidgets import QApplication

import src.config

from src.overlay import OverlayManager
from src.key_listener import listen_keyboard
from src.demo_player import play_demo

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


if __name__ == "__main__":
    demo_path = resolve_demo_path(sys.argv)
    if demo_path:
        src.config.DEMO_PATH = demo_path
        if not os.path.exists(demo_path):
            print(f"[Warning] Demo file does not exist: {demo_path}")
    else:
        print("[Warning] No demo path given. Start with `python main.py <demo path>`")

    print(
        "[Hint] Start CS2 with `-insecure -netconport "
        f"{src.config.NETCON_PORT}` so the overlay can read the playback tick."
    )

    app = QApplication(sys.argv[:1])

    overlay = OverlayManager()
    overlay.show()

    threading.Thread(target=listen_keyboard, args=(), daemon=True).start()
    threading.Thread(
        target=play_demo,
        args=(overlay,),
        daemon=True,
    ).start()

    sys.exit(app.exec_())
