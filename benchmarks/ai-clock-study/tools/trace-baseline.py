import os
import sys
from pathlib import Path

from koflab import evaluate, runtime

D = Path(__file__).resolve().parent
s = (runtime.ROOT / "koflab/route.lua").read_text()
s = s.replace(
    "local function press(mask)",
    'local log = assert(io.open(os.getenv("KOF_AI_LOG"), "w"))\nlocal held=0\nlocal function press(mask)\n    held=mask',
)
s = s.replace(
    "    local opponent_id =",
    """    log:write(string.format("%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d\\n",frame_number,held, memory:read_u8(0x108371),memory:read_u16(0x108372),memory:read_u16(0x108318),memory:read_i16(0x108320),p1,p2,phase,timer,memory:read_u16(0x108172),memory:read_u16(0x108118),memory:read_i16(0x108120)))
    local opponent_id =""",
)
(D / "route-log.lua").write_text(s)
orig = runtime.mame_command


def logged(opening, script, **kw):
    return orig(opening, D / "route-log.lua", **kw)


runtime.mame_command = logged
os.environ["KOF_AI_LOG"] = str(D / "baseline.csv")
sys.argv = ["eval", "--policy", "ending-level8-replay", "--out", str(D / "baseline-result")]
evaluate.main()
