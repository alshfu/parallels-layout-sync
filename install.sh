#!/bin/bash
# install.sh — build & install kbdsync on macOS (the host side).
#
# What it does:
#   1. compiles kbdsync (Swift) and dump_kbd (C) into ~/.local/kbdsync/
#   2. installs a LaunchAgent (~/Library/LaunchAgents/local.kbdsync.plist)
#   3. starts the agent
#
# Before running: create ~/.config/kbdsync/config.json (see config.example.json).
# After running: copy the generated keymaps to the VM — see README.md.
set -euo pipefail

cd "$(dirname "$0")"

BIN_DIR="$HOME/.local/kbdsync"
AGENT_PLIST="$HOME/Library/LaunchAgents/local.kbdsync.plist"
CONFIG="$HOME/.config/kbdsync/config.json"

for tool in swiftc clang; do
    command -v "$tool" >/dev/null || { echo "error: $tool not found — install Xcode Command Line Tools: xcode-select --install"; exit 1; }
done

if [ ! -f "$CONFIG" ]; then
    echo "error: $CONFIG missing."
    echo "       cp macos/config.example.json $CONFIG and edit it for your VM and layouts."
    exit 1
fi

mkdir -p "$BIN_DIR"
echo "== build =="
swiftc -O -o "$BIN_DIR/kbdsync" macos/kbdsync.swift
clang -framework Carbon -o "$BIN_DIR/dump_kbd" macos/dump_kbd.c
cp macos/gen_xkb.py "$BIN_DIR/"
chmod +x "$BIN_DIR/gen_xkb.py"

echo "== launch agent =="
sed "s|__HOME__|$HOME|g" macos/local.kbdsync.plist > "$AGENT_PLIST"
launchctl bootout "gui/$(id -u)/local.kbdsync" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$AGENT_PLIST"

echo
echo "Done. kbdsync is running (launchd label: local.kbdsync)."
echo
echo "Next: generate the exact layout clones and copy them into the VM:"
echo "  $BIN_DIR/dump_kbd \"RussianWin\" \"Swedish-Pro\" > /tmp/mac_layouts.json"
echo "  python3 $BIN_DIR/gen_xkb.py /tmp/mac_layouts.json \\"
echo "      --map RussianWin=mac_ruwin --map Swedish-Pro=mac_se --out /tmp/xkb_out"
echo "  tar czf - -C /tmp/xkb_out . | ssh user@<vm-ip> 'mkdir -p ~/.xkb && tar xzf - -C ~/.xkb'"
echo "(keymap/variant names must match \"keymap\" entries in $CONFIG)"
