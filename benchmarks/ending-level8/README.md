# 难度 8 · 普通八神一命通关

这份固定按键路线从难度 8 的首战普通八神对不知火舞开始。每场按表向 P1 发送摇杆方向和按钮，赢后松开按键，由游戏推进。指令表中的重复次数统计发出的指令，实际命中以游戏画面为准。[逐场指令](inputs.json) · [逐场胜负、体力、帧数和校验和](results.json)

## 最后四场怎么过

| 对手 | 回放输入（每场开头另有一次待机） | 实际裁决 |
|---|---|---|
| 觉醒克里斯 | 向左重鬼烧 279 次 | 时间到，八神以 70 比 8 获胜 |
| 觉醒夏尔米 | 向右重琴月阴 161 次 | KO，八神剩 82 血 |
| 觉醒七枷社 | 向右重琴月阴 51 次 | KO，八神剩 54 血 |
| 大蛇 | 向左重葵花、向左重鬼烧交替 113 轮，再发一次向左重葵花 | 第 92,433 帧 KO，八神胜 |

最后一击时双方 HUD 都可能看起来空血。裁决帧的原始体力字节为八神 `0x00`、大蛇 `0xFF`。按有符号字节解读分别为 0 和 −1；八神仍在场，大蛇被击倒。整条路线有 3,987 个决策，23 场全胜，第 99,849 帧确认制作人字幕。[大蛇裁决画面](orochi-victory.png) · [片尾字幕](credits.png) · [实机原声录像](https://github.com/acmerfight/kof97-training-lab/releases/download/arcade-level8-one-life-v1/kof97-level8-iori-vs-orochi.mp4)

## 最高难度怎样确认

在独立 MVS 配置目录冷启动，进入街机服务菜单的 `SETTING UP THE SOFT DIP → SLOT1 K.O.F.’97 → DIFFICULTY`。从 LEVEL 4 调到 LEVEL 8，再增加一级会循环到 LEVEL 1。最后退回 LEVEL 8，保存街机设置并重新冷启动，用一枚币选择普通八神首发。下面三帧来自游戏菜单，顺序为 8、1、8。每次复验都从 BIOS 的难度字段核实实际开局为 8，连续对战期间每次决策还会复核难度。[服务菜单按键](settings.lua) · [开局制作](../../koflab/prepare_level8.py)

![服务菜单依次显示 LEVEL 8、LEVEL 1、LEVEL 8](service-menu.png)

## 搜索和连续验收

搜索从每场起点反复读档，实测候选按键的胜负与剩余体力。逐场胜出的按键被串成一条路线，从独立生成的首战存档在同一个 MAME 进程中连续复验。自动验收比对每场对手、胜负、双方体力和起止帧，并核对大蛇胜利画面与片尾字幕。独立冷启动时，未固定机台时钟的一份开局也能通过前 120 帧检查，但原始脚本在第 22 场发生偏离。复现配方固定 MAME 实时时钟，服务菜单启动为 2026-12-02 09:59:03，重新开机投币为 09:59:05；同时校验机台持久化配置的 SHA-256、首战原始画面、120 帧中立输入轨迹和连续复验的逐场结果。每份本地存档使用自己的文件哈希。模拟器版本、ROM 哈希和实际使用的存档哈希均记录在结果文件。[搜索日志（场次从 0 起）](search.log) · [评分与选招方法](../ending-level4/README.md) · [连续回放测试](../../tests/test_arcade.py)

## 从头复现

在已按项目说明安装 MAME 0.289、ROM 与锁定依赖的项目根目录运行。第二条命令使用新的输出目录，保存逐场 CSV、汇总和截图。

```sh
uv run --locked python -m koflab.prepare_level8
uv run --locked python -m koflab.evaluate --policy ending-level8-replay --out runs/level8-clear
uv run --locked pytest -q tests/test_arcade.py -k ending-level8-replay
```

若要重新搜索，使用上一步生成的难度 8 开局清单，新建工作目录保存候选进度和每场的中途存档。

```sh
mkdir -p runs
trial_dir=$(mktemp -d "$PWD/runs/level8-search.XXXXXX")
cp benchmarks/ending-level4/search/search.py benchmarks/ending-level4/search/probe.lua "$trial_dir/"
PYTHONPATH="$PWD" uv run --locked python "$trial_dir/search.py" --manifest "$PWD/local/level8.toml"
```
