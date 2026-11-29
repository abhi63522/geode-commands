# harvest

A robot that finds commands and flags for the Linux sheet. It starts 5 real distros on GitHub, installs the tools in `packages.txt`,
runs `--help` on every command in `commands.txt`, and writes `data/commands.json`, `data/search.json` and `HARVEST.md`.
Add a command = add one line to `commands.txt` (and its package to `packages.txt` if needed), commit, wait 5-10 min.
