import sys
import os
import threading
from PyQt5.QtWidgets import QApplication

import src.config

from src import gsi
from src.overlay import OverlayManager
from src.key_listener import listen_keyboard
from src.demo_player import play_demo
from src.state import player_selection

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
    argv = list(sys.argv)
    install_gsi = "--install-gsi" in argv
    if install_gsi:
        argv = [arg for arg in argv if arg != "--install-gsi"]

    demo_path = resolve_demo_path(argv)
    if demo_path:
        src.config.DEMO_PATH = demo_path
        if not os.path.exists(demo_path):
            print(f"[Warning] Demo file does not exist: {demo_path}")
    else:
        print(
            "[Demo] No demo path given; will detect the demo CS2 is replaying "
            "(start CS2 and open a demo)."
        )

    print(
        "[Hint] Start CS2 with `-insecure -netconport "
        f"{src.config.NETCON_PORT}` so the overlay can read the playback tick."
    )
    print(
        "[Overlay] Only drawn while CS2 is focused and replaying a demo; press "
        f"{src.config.OVERLAY_FORCE_KEY} to force it on regardless."
    )

    if src.config.GSI_ENABLED:
        listening = gsi.start(src.config.GSI_HOST, src.config.GSI_PORT)
        if install_gsi:
            written = gsi.write_gsi_config(
                src.config.GSI_HOST,
                src.config.GSI_PORT,
                src.config.GSI_CONFIG_NAME,
            )
            if written:
                print(f"[GSI] Installed GSI config: {written}")
                print("[GSI] Restart CS2 so it picks the config up.")
            else:
                print(
                    "[GSI] Could not find a writable CS2 `game/csgo/cfg` folder. "
                    "See USAGE.md to install the config manually."
                )

        config_path = gsi.find_gsi_config(src.config.GSI_PORT)
        if config_path and listening:
            player_selection.set_mode("gsi")
            print(f"[GSI] Found GSI config: {config_path}")
            print(
                "[GSI] Auto-following the spectated player "
                f"({src.config.PLAYER_NEXT_KEY} = next player, "
                f"{src.config.PLAYER_AUTO_KEY} = toggle auto)."
            )
        else:
            player_selection.set_mode("manual")
            if config_path and not listening:
                print(
                    f"[GSI] Found a config but could not listen on "
                    f"{src.config.GSI_HOST}:{src.config.GSI_PORT}; "
                    "using manual player switching."
                )
            else:
                print(
                    f"[GSI] No GSI config for port {src.config.GSI_PORT} was "
                    "found; using manual player switching."
                )
            print(
                f"[GSI] {src.config.PLAYER_NEXT_KEY} = next player, "
                f"{src.config.PLAYER_AUTO_KEY} = toggle auto-follow. "
                "Run `python main.py --install-gsi` (then restart CS2) to enable "
                "auto-follow. See USAGE.md."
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
