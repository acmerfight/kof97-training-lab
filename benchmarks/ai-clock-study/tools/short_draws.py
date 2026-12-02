import os

from run_cases import original, run

for name, value in [("observe", ""), ("draw0", "0"), ("draw255", "255")]:
    os.environ.update(TRACE_DRAW="1", FORCE_DRAW=value)
    run((name, original.path().resolve(), "idle"))
