# 逐帧内存采集

用于核对内存字段和复查对局。默认视觉策略的输入定义见[项目总览](../README.md#八神的视觉策略)。

在已准备好的 MAME 0.289 环境中运行下列命令。街机样本从八神对不知火舞开始，采到击中 King；双人练习样本覆盖暗拂飞行道具命中、P2 自然攒气和爆气结束。采集器通过手柄操作游戏，每个模拟器帧结束时读一次，可用 `--frames N` 指定最后一帧（包含开局帧 0）。原有 216 维数值策略可通过 `--interface state` 运行。

```bash
uv run --locked python -m koflab.capture --scenario arcade --out runs/raw-arcade
uv run --locked python -m koflab.capture --scenario practice --out runs/raw-practice
```

结果在每个目录的 `frames.sqlite3` 中。表 `frames` 每帧一行。列 `game` 是已解码的 JSON，`machine` 是输入端口及主 CPU、音频 CPU 在该时刻公开的寄存器值。列 `p1_applied`、`p2_applied` 记录推进到本帧的外部按键，开局为 NULL。硬件手柄端口为低电平有效，BIOS 输入副本随游戏轮询更新，可能与同帧端口有一帧时差。CPU 对战的外部 P2 手柄可以全程空闲；其内部决策缓冲区的位置和语义待验证。

| 每帧原始数据 | 范围或格式 |
|---|---|
| 主 CPU 工作 RAM | `0x100000–0x10FFFF`，65,536 字节，按 CPU 地址递增排列，16 位游戏字段为大端 |
| 备份 RAM、当前调色板窗口、音频 RAM | 主 CPU `0xD00000–0xD0FFFF`、`0x400000–0x401FFF`，Z80 `0xF800–0xFFFF` |
| 机器状态 | `machine:buffer_save()` 的完整原始缓冲区，覆盖该游戏驱动注册到 MAME 存档系统的内部状态。ROM/BIOS 用运行元数据中的 SHA-256 标识。帧内瞬时状态和未注册的设备状态不在这份帧末快照的覆盖范围内 |
| 已解码的战斗数据 | 双方角色、动作、带符号体力、世界横坐标、跳跃高度、朝向标志、气珠、蓄气槽、MAX 标志、原始计数与推算剩余 tick，另有镜头、时钟、阶段、BIOS 手柄值和活动辅助对象 |

辅助对象含飞行道具和特效。`slot` 是工作 RAM 地址；`dx_per_frame/dy_per_frame` 是连续两帧同槽坐标的位移，首次出现为 NULL。同槽在相邻帧直接复用时，位移归属需要结合对象轨迹判断。攻击、受击、防御、推挤、可被投等矩形使用游戏碰撞坐标，边界含端点，Y 向下；`height` 单独表示角色跳跃高度。第 1 号槽内可疑攻击框标有 `possible_ghost`。特殊投技的帧内判定、装饰特效分类和电脑预选指令仍需单独验证。[KOF97 判定框布局来源](https://github.com/peon2/fbneo-training-mode/blob/bf3541e1d4f586f76f401617af4fa842447591de/hitboxes/kof-hitboxes.lua) · [MAME Neo Geo 地址映射](https://github.com/mamedev/mame/blob/mame0289/src/mame/snk/neogeo.cpp#L1710-L1737)

例如，查询 P2 第一次爆气的帧号：

```sql
SELECT min(frame) FROM frames WHERE json_extract(game, '$.p2.max_active') = 1;
```

原始字节在 `payload` 中按每 120 帧一个关键帧、其余帧异或差分加 zlib 无损压缩，每帧带 CRC32。SQLite 的 `metadata` 表和旁边的 `layout.json` 给出区域顺序与尺寸。可用以下代码恢复任意帧的任意区域：

```python
import sqlite3
from contextlib import closing
from koflab.capture import read_region

with closing(sqlite3.connect("runs/raw-practice/frames.sqlite3")) as db:
    ram = read_region(db, 39, "work_ram")
    print(ram[0x8439])  # P2 原始血量，实测为 90
```
