#!/bin/sh
# Extract files from the pinned Git object, including on an already customised checkout.
set -eu
cd "$(dirname "$0")/.."
# A translated uv executable otherwise selects Intel Python on Apple Silicon.
if [ "$(uname -s)" = Darwin ] && [ "$(sysctl -n hw.optional.arm64 2>/dev/null)" = 1 ]; then
    uv sync --locked --python "cpython-$(cat .python-version)-macos-aarch64-none"
else
    uv sync --locked
fi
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
if [ -n "${KOF97_STATES:-}" ]; then
    uv run --locked python - <<'PYTHON'
from pathlib import Path
import os
from tempfile import TemporaryDirectory
from koflab.runtime import ROOT, STATE_DIR, sha256

target = Path(os.environ["KOF97_STATES"]).resolve()
target.mkdir(parents=True, exist_ok=True)
for line in (ROOT / "local/bridge/states.sha256").read_text().splitlines():
    digest, name = line.split()
    dest = target / name
    if not dest.exists():
        with TemporaryDirectory(dir=target) as scratch:
            temp = Path(scratch) / name
            temp.write_bytes((STATE_DIR / name).read_bytes())
            if sha256(temp) != digest:
                raise SystemExit(f"Invalid source state: {name}")
            try:
                os.link(temp, dest)
            except FileExistsError:
                pass
    if sha256(dest) != digest:
        raise SystemExit(f"Existing state differs: {dest}")
PYTHON
fi
