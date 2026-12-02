import os
import sys
from pathlib import Path
from zipfile import ZipFile

from capstone import CS_ARCH_M68K, CS_MODE_BIG_ENDIAN, CS_MODE_M68K_000, Cs

with ZipFile(Path(os.getenv("KOF97_ROMS", Path.home() / "Downloads")) / "kof97.zip") as z:
    candidates = [
        entry for entry in z.infolist() if entry.CRC == 0x7DB81AD9 and entry.file_size == 0x100000
    ]
    if len(candidates) != 1:
        raise ValueError("Expected the KOF97 P1 program with CRC 7db81ad9")
    raw = z.read(candidates[0])
code = bytearray(len(raw))
code[::2] = raw[1::2]
code[1::2] = raw[::2]


def dis(start, n=96):
    for i in Cs(CS_ARCH_M68K, CS_MODE_BIG_ENDIAN | CS_MODE_M68K_000).disasm(
        code[start : start + n], start
    ):
        print(f"{i.address:06x}: {i.mnemonic:11} {i.op_str}")


if __name__ == "__main__":
    for s in sys.argv[1:]:
        a, _, b = s.partition(":")
        dis(int(a, 16), int(b, 16) if b else 96)
