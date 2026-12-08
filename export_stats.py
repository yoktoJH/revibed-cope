"""Parse a CS2 demo and export movement/shooting statistics.

Examples:
    python export_stats.py match.dem
    python export_stats.py match.dem --player s1mple --format csv --out s1mple.csv
    python export_stats.py match.dem --weapons all --shots-out shots.csv

Definitions follow pirateswap.com/data-jeff: standing still <= 5 u/s, accuracy
window = 34% of the weapon top speed (crouched counts accurate), bursts from the
fire key (tap 1 / burst 2-4 / spray 5+), and first-bullet strategies
hold / counter-strafe / jiggle / run-and-gun.
"""

import argparse
import json
import os
import sys

import pandas as pd

from src.stats import analyze_demo


def _resolve_demo(arg):
    for candidate in (arg, os.environ.get("DEMO_PATH", "")):
        if candidate and str(candidate).strip():
            return os.path.normpath(str(candidate).strip().strip('"'))
    return ""


def _summary_columns(results):
    return [k for k in results[0].keys() if not k.startswith("_")]


def _shots_frame(results):
    rows = []
    for summary in results:
        for shot in summary.get("_shots", []):
            rows.append(
                {
                    "steamid": summary["steamid"],
                    "name": summary["name"],
                    **shot,
                }
            )
    return pd.DataFrame(rows)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Export CS2 movement/shooting stats from a demo.")
    ap.add_argument("demo", nargs="?", help="Path to the .dem file (or set DEMO_PATH)")
    ap.add_argument(
        "--player",
        action="append",
        default=[],
        help="SteamID or name substring to include (repeatable; default: all players)",
    )
    ap.add_argument(
        "--weapons",
        choices=["accuracy", "all"],
        default="accuracy",
        help="'accuracy' = the pirateswap rifle/Deagle set; 'all' = every weapon with a cutoff",
    )
    ap.add_argument("--format", choices=["json", "csv"], default="json")
    ap.add_argument("--out", help="Write the stats to this file (default: stdout)")
    ap.add_argument("--shots-out", help="Also write per-shot/burst detail CSV to this file")
    ap.add_argument("--indent", type=int, default=2, help="JSON indent (default 2)")
    args = ap.parse_args(argv)

    demo = _resolve_demo(args.demo)
    if not demo:
        ap.error("No demo given. Pass a path or set DEMO_PATH.")
    if not os.path.exists(demo):
        ap.error(f"Demo not found: {demo}")

    results = analyze_demo(
        demo,
        players=args.player or None,
        weapons=args.weapons,
        include_shots=bool(args.shots_out),
    )

    if args.shots_out:
        shots = _shots_frame(results)
        # Don't dump the raw shot rows into the summary output.
        clean = [{k: v for k, v in r.items() if not k.startswith("_")} for r in results]
        if not shots.empty:
            shots.to_csv(args.shots_out, index=False)
            print(f"Wrote {len(shots)} shots to {args.shots_out}")
    else:
        clean = results

    if args.format == "json":
        text = json.dumps(clean, indent=args.indent)
    else:
        frame = pd.DataFrame(clean, columns=_summary_columns(clean))
        text = frame.to_csv(index=False)

    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(text)
        print(f"Wrote stats to {args.out}")
    else:
        print(text)

    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
