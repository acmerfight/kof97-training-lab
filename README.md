# 拳皇 97 · 八神强化学习实验室

目标是让普通八神在原版《拳皇 97》里看画面打电脑，从街机首战一路打到大蛇，一命通关。一次挑战只在起点载入存档，八神首发，只操作 P1。八神被 KO、双 KO 或超时判负就结束。只有从合格首战出发、击败大蛇并看到片尾字幕，裁判才记一次通关。

## 项目现状 · 2026-12-02

| 问题 | 实测结论 | 证据 |
|---|---|---|
| 最值得看哪一局？ | **综合实战版，541,700 分。** 一命 23 场全胜，红丸 11 连，5 次 MAX 八稚女命中，最后一次满血击倒大蛇。549,100 分路线供计分对照。 | [原声录像、按键与独立验收](benchmarks/level8-strategy-fusion/README.md) |
| 限制反应和重复招式后能否通关？ | **390,500 分，23 场全 KO。** 每次新判断至少延迟 14 帧，各场同类招式最多连续 3 段，大蛇战以 MAX 八稚女收尾。 | [实战精选、双路线验证与复现](benchmarks/level8-reaction/README.md) |
| 为什么同一套按键有时会输？ | 对原通关路线，开机时间只改一秒，第 10 场的一次取数随扫描线变化，导致对手选招分叉。在已测的加一小时和加一天条件下轨迹一致。 | [68000 局部反汇编与双向对照](benchmarks/ai-clock-study/README.md) |
| 最高难度能否一命通关？ | **固定按键已通关。** 难度 8，从八神对不知火舞的固定首战连续赢 23 场，第 92,433 帧 KO 大蛇，第 99,849 帧确认字幕。 | [机台设置、按键、录像与复验](benchmarks/ending-level8/README.md) |
| 视觉模型打到了哪里？ | **正式训练待启动。** 难度 4 的视觉输入短实验中，最佳单局击败 9 人，该模型在四个验证开局始终选同向重鬼烧。所有候选模型均未通关。 | [各视觉模型的逐种子结果](benchmarks/vision-input-2026-12-02/README.md) |
| 训练前能检查什么？ | 实机可复验 16 个开局、自然晋级、大蛇 KO 和超时两种胜法、字幕判定。短训练已验证检查点恢复、动作集中告警和主动停机。 | [难度 4 结局](benchmarks/ending-level4/README.md) · [训练工具验收](benchmarks/training-tools-2026-12-02/README.md) |

最高难度按键是通过逐场读档试招、按胜负和双方血量筛选出来的，最后从首战连续回放验收。它给裁判提供了一局知道正确结果的对照。视觉 PPO 自行与电脑交手收集训练数据，能否靠画面应对不同开局，要看模型在独立开局上的成绩。[全部实验、条件与结果](benchmarks/README.md)

## 复现主展示路线「综合实战」

准备 Python 3.10+、MAME 0.289 及自己的游戏和 Neo Geo BIOS，将两个 ZIP 放在同一目录。在项目根目录运行下列命令，或直接使用[轻量回放包](https://github.com/acmerfight/kof97-training-lab/releases/download/level8-strategy-fusion-v1/fusion-replay.zip)。默认无窗口，加 `--watch` 可以观看全程。

```sh
python3 benchmarks/level8-score-finale/replay.py --route benchmarks/level8-strategy-fusion/combo --roms "/path/to/roms"
```

预期末行是 `PASS Level 8, 23 wins, TOTAL SCORE 541700`。要理解电脑怎样选招，从[距离、动作和分支取数的实验](benchmarks/ai-clock-study/README.md)读起；要自己重算积分、重新搜索按键，见[终版策略与全部复现命令](benchmarks/level8-score-finale/README.md)。只想看实战，可下载[八神实战精选](https://github.com/acmerfight/kof97-training-lab/releases/download/level8-strategy-fusion-v1/combo-highlights.mp4)。

## 八神的视觉策略

| 环节 | 默认配置 |
|---|---|
| 观察 | 裁取中央 256×200，利用帧差突出运动，缩为 84×84。三个通道依次取原生游戏帧 `t−16` 的红色、`t−8` 的绿色、当前帧的蓝色。每场开始用首帧补足历史。额外输入只有八神自己的气珠数、按 8 个单位分档的气槽、MAX 状态。 |
| 模型与采样 | Gymnasium 对接 MAME，每个采样进程独立运行游戏。Stable-Baselines3 的 PPO 使用 NatureCNN 提取画面特征，与气量拼接后预测动作和价值。训练数据来自当前策略在线游玩。 |
| 操作 | 66 个离散选择，包括移动、普通技、按左右方向展开的出招指令。模型自己选方向，游戏判定命中。气量不足时请求耗气招式会执行 4 帧待机，日志记录拦截次数。 |
| 奖励与裁判 | 奖励按对手掉血减去八神掉血计算，跨场回血不计奖励。双方体力、时钟、身份与比赛阶段供裁判和日志使用。位置、判定框、电脑按键等均不作为额外数值输入。 |

**为什么先用这套画面？** 借鉴街霸项目后，在 KOF 难度 4 用 3 个训练种子、每种子 4 个验证开局对照。运动增强输入首战赢 7/12，累计击败 23 人。全屏 160×112 四帧灰度赢 6/12，累计击败 16 人。冻结画面、保留实时气量后，两者仍分别赢 6/12 和 5/12。因此选择运动增强作为起点，保留灰度和固定动作对照，继续检验模型是否利用画面。[KOF 对照实验与输入样图](benchmarks/vision-input-2026-12-02/README.md) · [街霸参考版本](https://github.com/LYiHub/pub-street-fighter-ai/tree/64bbf617640d5e55e1aee37d0d6ae1b411a51663) · [观测和出招实现](koflab/vision.py)

## 在 Apple Silicon Mac 上开始

准备 Git、uv、MAME 0.289，以及本机的 `kof97.zip` 和 `neogeo.zip`。默认从 `~/Downloads` 查找 ROM。安装脚本选用 ARM64 Python 3.12.11，按锁文件安装依赖，固定上游桥接版本并校验回归存档。已有克隆从第三行开始运行。[安装脚本](scripts/prepare.sh) · [上游环境与键位](https://gist.github.com/acmerfight/66ca6e056f6f7dccbf346179b6f9dc1d/2f4724691ede9d2f52eb45a2ac47459e65d0f28a)

```bash
git clone https://github.com/acmerfight/kof97-training-lab.git
cd kof97-training-lab
./scripts/prepare.sh
uv run --locked python -m koflab.prepare_openings
uv run --locked python -m koflab.doctor
```

自检应在第 **1,734 帧**击倒不知火舞，血量为 **56 / 0**，第 **2,777 帧**进入 King 战，第 **2,802 帧**将 King 体力降至 **97**。随后核验三个集合的开局轨迹。自定义路径可设置 `KOF97_MAME`、`KOF97_ROMS`、`KOF97_STATES` 和 `KOF97_UPSTREAM`。

### 复现最高难度通关

```bash
uv run --locked python -m koflab.prepare_level8
uv run --locked python -m koflab.evaluate --policy ending-level8-replay --out runs/level8-clear
```

使用新的输出目录。在 `episodes.csv` 中核对 `difficulty=8`、`defeated=23`、`reason=one_life_clear`，在 `summary.json` 中核对这一个合格开局的 `clear_rate=1.0`。难度 8 专用开局保存在 `local/level8.toml`。[逐场预期值与画面](benchmarks/ending-level8/results.json)

## 评估、训练与监控

正式实验目前配置为**难度 4**。训练、验证、保留测试分别使用 **8 / 4 / 4** 个从零投币生成的开局，共覆盖 11 名首战对手。用验证集先按一命通关率、再按平均击败人数选模型。合格尝试有待裁决时通关率记为 `null`。冻结方案和检查点后，再按预先约定的训练种子分别报告保留测试结果。后期对手样本量取决于策略能走多远，应同时报告实际交手数。若研究目标转为最高难度的泛化，还需为难度 8 单独准备并验证多开局划分。[开局配方](configs/cold-boots.json) · [训练、选模与测试命令](docs/training.md#开局划分与正式实验)

本机 M5 Max 可从 **8 个环境、每环境每批 64 步、4 个 Torch 线程**开始。固定开局 2,048 决策的短跑实测 **106.5 决策/秒，进程树 RSS 约 6.4 GiB**。16 环境测得 132.2 决策/秒，RSS 约 12.6 GiB，每段采样缩为 32 步。各配置只测一次。正式实验同时记录原生游戏帧、策略决策数、墙钟时间和验证成绩。[吞吐实测表与计时口径](benchmarks/README.md#本机吞吐怎么测)

### 查看训练进度和诊断失败

用实际运行目录替换下方示例。终端显示最近进展、阶段和检查点，TensorBoard 查看训练与验证曲线。

```bash
uv run --locked python -m koflab.status runs/formal-97 --watch --interval 5
# 在另一个终端运行
uv run --locked tensorboard --logdir runs --host 127.0.0.1
```

优先看独立验证的通关率、击败人数和最常用动作占比。一次 2,048 步短训练在四个验证开局的 969 次决策全部选择左滚，四局全败。遇到动作集中告警，先用同一开局复评固定动作，再决定是否停机调参。运行状态、错误日志、逐局记录、停止与续训命令见[训练操作手册](docs/training.md#查看训练进度和诊断失败)。

## 测试

```bash
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked pytest -q -m 'not arcade'
uv run --locked pytest -q -m arcade
```

2026-12-02 在 Apple Silicon 本机复核，Ruff 检查通过，pytest 共 **49 项通过**，其中 **17 项实机测试**覆盖难度 4 的两条结局路线和难度 8 从冷启动开局到字幕的完整回放。环境自检同时确认了 16 个难度 4 开局的轨迹互不重复。

GitHub Actions 在 Linux 上运行前 3 项。本机最后一项直接启动 MAME，覆盖自然转场、逐场胜负、最终 Boss 与结局字幕。原始 ROM、存档和运行目录保存在本机。[CI 定义](.github/workflows/ci.yml) · [实机验收断言](tests/test_arcade.py)

需要核对判定框、飞行道具或电脑内存时，使用独立的[逐帧采集与 SQLite 查询说明](docs/memory.md)。历史数值接口、旧模型和回放输入可从[实验索引](benchmarks/README.md)查找。
