#!/bin/sh
# Extract files from the pinned Git object, including on an already customised checkout.
set -eu
cd "$(dirname "$0")/.."
revision=2f4724691ede9d2f52eb45a2ac47459e65d0f28a
mkdir -p local/bridge
upstream=${KOF97_UPSTREAM:-kof97-rl}
if [ ! -d "$upstream/.git" ]; then
    upstream=local/upstream
    if [ ! -d "$upstream/.git" ]; then
        git clone --no-checkout https://gist.github.com/66ca6e056f6f7dccbf346179b6f9dc1d.git "$upstream"
    fi
fi
for name in kof97.py step.lua restore_data.py states.sha256 rl-iori.sta.b64 rl-round.sta.b64 iori-practice.sta.b64 iori-extra.sta.b64 kof97.ini kof97-keyboard.cfg; do
    git -C "$upstream" show "$revision:$name" > "local/bridge/$name.tmp"
    mv "local/bridge/$name.tmp" "local/bridge/$name"
done
uv run --locked python local/bridge/restore_data.py
