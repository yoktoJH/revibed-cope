# CS2 Demo Visualizer

This tool is modification of
[Gtupxx/CS2DemoVisualize](https://github.com/Gtupxx/CS2DemoVisualize), with added shot tracking similar to the tool used in [this recent video by HOUNGOUNGAGNE](https://www.youtube.com/watch?v=lOjRrB1JeLc). It also automatically syncs with viewed demo when using the default demo controls.


## 🚀 Usage

📖 Full setup and graph-reading guide: **[USAGE.md](USAGE.md)**

The overlay follows the player you spectate in CS2 via Game State Integration
(run `python main.py --install-gsi` once, then restart CS2). Without a GSI config
it falls back to manual player switching with `F9` (next player) and `F11`
(toggle auto-follow).

You can start it with no demo path (`python main.py`): it asks CS2 which demo is
being replayed, locates that file and parses it automatically.

The overlay only appears while CS2 is the focused window and a demo is being
replayed — it hides again when the demo is closed. Press `F3` to force it on
regardless. See [USAGE.md § 5.1](USAGE.md#51-when-the-overlay-is-visible).

## 🤝 Contributing and use

All of the changes in this repo were made by AI so I do not really care what you do with it.
You are free to modify, remix, and use this project however you like. 

If this project helps you, consider giving it and [the original](https://github.com/Gtupxx/CS2DemoVisualize) a ⭐ star.
