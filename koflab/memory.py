"""Decode KOF97 working RAM. Addresses below are offsets from main CPU 0x100000.

Collision layout follows the KOF97 profile in dammit/peon2's kof-hitboxes.lua.
Rectangles use the object's world X and downward-positive collision Y.
"""

import struct

WORK_SIZE = 0x10000
PLAYER_BASES = (0x8100, 0x8300)
OBJECT_LIST = 0xBF22  # KOF97 game-phase address + 0xE90


def u16(ram, addr):
    return struct.unpack_from(">H", ram, addr)[0]


def s16(ram, addr):
    return struct.unpack_from(">h", ram, addr)[0]


def box_type(code):
    if 1 <= code <= 9:
        return "hurt"
    if code in (10, 11, 56, 57):
        return "guard"
    if 12 <= code <= 55:
        return "attack"
    if 58 <= code <= 63:
        return "projectile_vulnerability"
    return "unknown"


def collision_boxes(ram, base, auxiliary):
    x, y = s16(ram, base + 0x18), s16(ram, base + 0x26)
    orientation = -1 if ram[base + 0x31] & 1 else 1
    slots = []
    for bit in range(4):
        if ram[base + 0x7C] & (1 << bit):
            offset = 0x90 + 5 * bit
            kind = box_type(ram[base + offset])
            # Viewer convention: attacks in slot 1 can be ghost boxes.
            slots.append((offset, kind, kind == "attack" and bit == 1))
    if not auxiliary:
        if ram[base + 0xA4] != 255:
            slots.append((0xA4, "push", False))
        if not (
            ram[base + 0xE3] & 32
            or ram[base + 0x1D4]
            or ram[base + 0x18D] >= 128
            or ram[base + 0x7E] & 3 == 1
        ):
            slots.append((0x18D, "throwable", False))
    result = []
    for offset, kind, ghost in slots:
        code, dx, dy, rx, ry = struct.unpack_from(">BbbBB", ram, base + offset)
        if not any((dx, dy, rx, ry)):
            continue
        cx, cy = x + orientation * dx, y + dy
        result.append(
            {
                "offset": offset,
                "id": code,
                "kind": kind,
                "possible_ghost": ghost,
                "rect": [cx - rx, cy - ry, cx + rx - 1, cy + ry - 1],
            }
        )
    return result


def fighter(ram, base):
    flags = ram[base + 0xE0]
    timer, drain = u16(ram, base + 0xEA), u16(ram, base + 0xEC)
    hp = ram[base + 0x139]
    return {
        "character": ram[base + 0x71],
        "animation": u16(ram, base + 0x72),
        "x": s16(ram, base + 0x18),
        "height": s16(ram, base + 0x20),
        "collision_y": s16(ram, base + 0x26),
        "facing_bit": ram[base + 0x31] & 1,
        "hp_raw": hp,
        "hp_signed": hp if hp < 128 else hp - 256,
        "stocks": ram[base + 0x1E3],
        "gauge": ram[base + 0xE8],
        "max_active": bool(flags & 16),
        "max_counter": timer,
        "max_drain": drain,
        "max_ticks": (timer + drain - 1) // drain if flags & 16 and drain else 0,
        "boxes": collision_boxes(ram, base, False),
    }


def decode(ram, previous_positions):
    if len(ram) != WORK_SIZE:
        raise ValueError("Expected exactly 64 KiB of KOF97 work RAM")
    seen = set(PLAYER_BASES)
    positions = {}
    objects = []
    for addr in range(OBJECT_LIST, WORK_SIZE - 1, 2):
        base = u16(ram, addr)
        if base == 0 or base in seen:
            break
        if base + 0xA8 >= WORK_SIZE or s16(ram, base + 6) < 0:
            break
        seen.add(base)
        x, y = s16(ram, base + 0x18), s16(ram, base + 0x26)
        last = previous_positions.get(base)
        positions[base] = (x, y)
        objects.append(
            {
                "slot": 0x100000 + base,
                "x": x,
                "collision_y": y,
                "dx_per_frame": x - last[0] if last else None,
                "dy_per_frame": y - last[1] if last else None,
                "boxes": collision_boxes(ram, base, True),
            }
        )
    phase, timer = ram[0xA83E], ram[0xA83A]
    return {
        "phase": phase,
        "timer_bcd": timer,
        "time_over": timer == 0 and phase & 63 == 0x23,
        "camera_x": s16(ram, 0xB0CA),
        "camera_y": s16(ram, 0xB0D2),
        "bios_p1_input": ram[0xFD96],
        "bios_p2_input": ram[0xFD9C],
        "p1": fighter(ram, PLAYER_BASES[0]),
        "p2": fighter(ram, PLAYER_BASES[1]),
        "objects": objects,
    }, positions
