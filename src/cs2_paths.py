"""Locate CS2 install folders and demo files on disk.

Used by both the GSI config installer and the demo auto-detection: CS2 reports
the demo it is replaying (``demo_info`` -> "Demo contents for <path>:") but that
path is usually relative to ``game/csgo`` (e.g. ``replays/match730_....dem``), so
we have to search the real Steam libraries for it.
"""

import os
import re
import sys

CS2_FOLDER_NAMES = ("Counter-Strike Global Offensive", "Counter-Strike 2")


def steam_roots():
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


def steam_libraries(steam_root):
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


def find_cs2_game_dirs():
    """Return existing ``.../Counter-Strike Global Offensive/game/csgo`` dirs."""
    dirs = []
    for root in steam_roots():
        for library in steam_libraries(root):
            for folder in CS2_FOLDER_NAMES:
                game = os.path.join(
                    library, "steamapps", "common", folder, "game", "csgo"
                )
                if os.path.isdir(game) and game not in dirs:
                    dirs.append(game)
    return dirs


def find_cs2_cfg_dirs():
    """Return existing CS2 ``game/csgo/cfg`` dirs."""
    dirs = []
    for game in find_cs2_game_dirs():
        cfg = os.path.join(game, "cfg")
        if os.path.isdir(cfg):
            dirs.append(cfg)
    return dirs


def _normalize(reported):
    text = str(reported).strip().strip('"')
    # CS2 on Windows reports backslashes; normalize to the host separator.
    return text.replace("\\", os.sep).replace("/", os.sep)


def find_demo_file(reported):
    """Resolve a demo path reported by CS2 to an existing file, or None.

    Tries the reported path as-is (absolute or relative to the cwd) and then a
    few sensible spots inside each CS2 ``game/csgo`` folder (including
    ``replays``), with and without the ``.dem`` extension.
    """
    if not reported:
        return None

    norm = _normalize(reported)
    base = os.path.basename(norm)
    names = [norm]
    if base and base not in names:
        names.append(base)
    for name in list(names):
        if not name.lower().endswith(".dem"):
            names.append(name + ".dem")

    for name in names:
        if os.path.isfile(name):
            return os.path.abspath(name)

    base_names = [base] if base else []
    if base and not base.lower().endswith(".dem"):
        base_names.append(base + ".dem")

    for game in find_cs2_game_dirs():
        for name in names:
            candidate = os.path.join(game, name)
            if os.path.isfile(candidate):
                return os.path.abspath(candidate)
        for name in base_names:
            for candidate in (
                os.path.join(game, "replays", name),
                os.path.join(game, name),
            ):
                if os.path.isfile(candidate):
                    return os.path.abspath(candidate)

    return None
