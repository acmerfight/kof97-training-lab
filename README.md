# 拳皇 97 · 八神强化学习实验室

目标是让普通八神在原版《拳皇 97》里看画面打电脑，从街机首战一路打到大蛇，一命通关。一次挑战只在起点载入存档，八神首发，只操作 P1。八神被 KO、双 KO 或超时判负就结束。只有从合格首战出发、击败大蛇并看到片尾字幕，裁判才记一次通关。

## 两个研究方向

| 研究问题 | 当前进展 | 入口 |
|---|---|---|
| 模拟器搜索能否找出一条最高难度一命通关路线？ | **已在固定开局复现。** 普通八神用一枚币打完 9 场队战或单挑，连续击败 23 人，片尾 573,100 分。大蛇战无耗气 11 连，满血 KO。 | [研究报告、逐场证据与复现步骤](research/emulator-search/README.md) |
| 八神能否通过强化学习，看画面应对不同开局？ | 最高难度下，由模拟器搜索和模仿学习得到的录像模型在 5 个熟悉开局通关 4 次。验证选出的模型在 12 个全新开局通关 0 次，最远连赢 3 人。 | [12 月 3 日阶段报告](benchmarks/visual-rl-2026-12-03/README.md) · [从零训练八神](docs/training.md#从零训练八神) · [视觉强化学习研究方案](research/visual-rl/README.md) |

## 复现最高难度的 23 胜路线

只想看成果，可从原声录像第 5 秒看大蛇战浮空连。要自己验证，可用 MAME 0.289 和本机 ROM 从冷启动连续回放这 23 次交手，再用逐帧记录核对满血 KO。[28 秒决赛录像](https://github.com/acmerfight/kof97-training-lab/releases/download/level8-orochi-eleven-v1/orochi-eleven.mp4) · [从头复现与预期输出](research/emulator-search/README.md#从头复现)

## 八神的视觉策略

默认策略读取运动增强的 84×84 游戏画面和八神自己的气量，通过 PPO 从 66 个方向与出招指令中选择动作。双方血量用于奖励和裁判。难度 8 训练中，同一个模型既从首战打整局，也可以从指定对手开场练习。[模型、对照实验与评估方案](research/visual-rl/README.md)

## 在 Apple Silicon Mac 上开始

准备 Git、uv、MAME 0.289，以及本机的 `kof97.zip` 和 `neogeo.zip`。默认从 `~/Downloads` 查找 ROM。安装脚本选用 ARM64 Python 3.12.11，按锁文件安装依赖，固定上游桥接版本并校验回归存档。已有克隆从第三行开始运行。[安装脚本](scripts/prepare.sh) · [上游环境与键位](https://gist.github.com/acmerfight/66ca6e056f6f7dccbf346179b6f9dc1d/2f4724691ede9d2f52eb45a2ac47459e65d0f28a)

```bash
git clone https://github.com/acmerfight/kof97-training-lab.git
cd kof97-training-lab
./scripts/prepare.sh
uv run --locked python -m koflab.prepare_openings
uv run --locked python -m koflab.prepare_bouts
uv run --locked python -m koflab.doctor
```

自检应在第 **1,734 帧**击倒不知火舞，血量为 **56 / 0**，第 **2,777 帧**进入 King 战，第 **2,802 帧**将 King 体力降至 **97**。随后核验三个集合的开局轨迹。自定义路径可设置 `KOF97_MAME`、`KOF97_ROMS`、`KOF97_STATES` 和 `KOF97_UPSTREAM`。

## 评估、训练与监控

正式方案在最高难度 **LEVEL 8** 使用 8 个训练、4 个验证、4 个保留测试开局。另从一条已验证路线生成 23 个单对手练习开场。每支新队伍及大蛇都从满血、空槽开始，同一队内的后两人可能遇到残血或已有气量的八神。通关评估一律从首战连续打到结局。[首战验收](benchmarks/rl-openings-level8/results.json) · [单场读数与混合训练对照](benchmarks/mixed-level8/README.md)

先在验证集选模型，冻结方案后再评估保留集。M5 Max 的难度 8 训练支持 Metal GPU 和后台预加载开局。选并行数时同时查看预热后持续吞吐、含独立验证的总耗时和系统内存压力。[正式实验命令](docs/training.md#开局划分与正式实验) · [M5 Max 持续吞吐实测](benchmarks/m5max-limit/README.md)

### 查看训练进度和诊断失败

运行时用 `koflab.status` 查看采样、验证、检查点及告警，用 TensorBoard 跟踪原生帧吞吐、通关率、击败人数和动作集中度。每个运行目录保留配置与逐局日志。[实时监控、停止与恢复](docs/training.md#查看训练进度和诊断失败)

## 仓库导航

| 要找什么 | 位置 |
|---|---|
| 环境、游戏裁判与策略接口 | [Gymnasium 环境](koflab/env.py) · [连续转场与字幕判定](koflab/route.py) · [视觉输入与出招表](koflab/vision.py) |
| 运行训练、评估或查看状态 | [训练入口](koflab/train.py) · [评估入口](koflab/evaluate.py) · [状态工具](koflab/status.py) |
| 安装、开局与可重复运行 | [安装脚本](scripts/prepare.sh) · [锁定依赖](uv.lock) · [冷启动开局配方](configs/cold-boots-level8.json) |
| 研究成果与证据 | [模拟器搜索](research/emulator-search/README.md) · [视觉强化学习](research/visual-rl/README.md) · [原始实验索引](benchmarks/README.md) |
| 复查游戏内存字段 | [逐帧采集与 SQLite 查询](docs/memory.md) |

本机生成的桥接文件和开局清单在 `local/`，每次训练或评估的日志、模型和录像在运行时指定的 `runs/` 子目录。公开实验所需的输入和结果收录在 `benchmarks/`。

## 测试

```bash
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked pytest -q -m 'not arcade'
uv run --locked pytest -q -m arcade
```

套件共 63 项测试，其中 19 项使用真实 ROM 启动 MAME。难度 8 回归覆盖开局画面、实际难度读数及误载难度 4 存档的报错。高分路线另有整局验收，校验 23 场统计、573,100 总分和大蛇战 11 连。

GitHub Actions 在 Linux 上运行上面前三项。本机实机测试还覆盖自然晋级、大蛇 KO 与超时胜利、片尾字幕。[CI 定义](.github/workflows/ci.yml) · [实机验收断言](tests/test_arcade.py)
