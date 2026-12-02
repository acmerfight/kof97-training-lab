# 拳皇 97 · 八神强化学习实验室

用 Python 控制普通八神，在原版 MAME 上训练、复测策略。长期指标是固定难度与队伍下，从街机路线起点连续挑战，记录首次被 KO 的位置和一命通关率。训练和评估默认使用连续街机挑战。八神赢下回合后在同一台模拟器继续打，首次被 KO 或超时判负就结束并记录对手。

**训练准备状态**　MAME 0.289 上已验证视觉策略接口、八神单人连续对战、独立开局、检查点恢复和动作集中度监控。正式训练使用难度 4 的 8 个训练开局，另有 4 个验证和 4 个保留测试开局。环境同时记录击败人数和一命通关。大蛇战胜利与结局字幕已通过原版 MAME 连续回放验收。[验收记录](benchmarks/ending-level4/results.json)

**2026-12-02 验收**　16 个开局共覆盖 11 名首战对手。双进程视觉 PPO 在回归存档上从 64 步恢复到 128 步，Adam 更新计数从 10 延续到 20。已发布的 4,096 步旧模型在四个独立验证开局分别击败 2、0、0、2 人，四局每一步都请求朝右轻葵花。固定出招对照的逐局记录与模型一致。测试集仅做环境和轨迹验收，正式训练待启动。[基础框架验收记录](benchmarks/foundation-2026-12-02/results.json)

**最高难度已通关。** MAME 0.289 的原版街机服务菜单设为 LEVEL 8，普通八神从首战对不知火舞起，用一套固定的 P1 按键连续击败 23 个对手，第 92,433 帧 KO 大蛇，第 99,849 帧确认片尾字幕。这套路线用于复现固定开局的一命通关。视觉 PPO 另用独立开局评估。[最高难度的指令、设置截图、录像与复验命令](benchmarks/ending-level8/README.md)

## 八神的视觉策略

训练和评估默认使用 `--interface vision --task route --vision-profile motion84-v1`。策略从中央 256×200 区域取样，用帧差突出运动，缩到 84×84，再用第 `t−16` 帧的红色、第 `t−8` 帧的绿色和当前帧的蓝色组成三通道输入。取样按 MAME 原生帧计数，包含当前帧。每场战斗开始时用首张画面补足历史。八神另有自己的气珠数、每 8 个单位分档的气槽和 MAX 灯。PPO 使用 NatureCNN 提取画面特征，再与三项气量拼接，预测动作和价值。

**选择依据**　在难度 4 的 KOF 实机短训练中，运动增强方案首战赢了 7/12，累计击败 23 人。全屏 160×112 四帧灰度对照首战赢了 6/12，累计击败 16 人。冻结画面、保留实时气量后，两组首战分别仍赢了 6/12 和 5/12。该结果支持把运动增强作为训练起点。一命通关率仍需由正式训练后的独立评估确定。[训练方案、对照设计和结果](benchmarks/vision-input-2026-12-02/README.md)

使用 `--vision-profile gray160-v1` 可切换到全屏灰度对照，固定采样 `t−12、t−8、t−4、t`。检查点记录视觉配置。评估和带训练契约检查点的续训自动沿用其配置，早期 112×84 视觉模型沿用 `legacy112-v1` 的指令片段末帧采样。旧数值接口可用 `--interface state` 复现。

街机裁判读取双方体力、时钟及阶段进行奖励、KO 和超时判定，读取角色、P1/P2 参赛状态与难度核对开局、连续转场及首败对手。这些字段只进入裁判和日志。视觉模式关闭了对双方坐标、朝向、动作编号、动作持续时间和 MAX 精确倒计时的内存读取。

策略有 66 个选择，包含摇杆方向、普通攻击、蹲攻击、投技、爆气，以及按左右方向展开的暗拂、鬼烧、葵花、屑风、琴月阴、八稚女和八酒杯等按键序列。方向由策略选择。序列按真实帧数输入，命中、距离和收招都交给游戏处理；回合裁决或预算耗尽立即停止当前指令。ADVANCED 下，爆气需要至少一颗气且未爆气，八稚女和八酒杯需要至少一颗气，游戏根据 MAX 状态决定版本。气量不足的请求执行 4 帧待机，并计入 `meter_blocks`。日志里的 `commands_executed` 是实际发送的指令次数，招式能否成立取决于游戏当前状态。[指令定义与视觉观测](koflab/vision.py)

复现下方历史灰度实验可运行

```bash
uv run --locked python -m koflab.train --interface vision --vision-profile legacy112-v1 --task route --smoke --steps 4096 --seed 97 --out runs/vision-route-4096
uv run --locked python -m koflab.evaluate --model runs/vision-route-4096/ppo-4096.zip --task route --video --out runs/vision-route-4096-eval
```

### 视觉版首轮实测 · 2026-12-02

难度 4，固定首战存档，种子 97。PPO 训练 4,096 个决策步，经历 47,312 个游戏帧，完成 12 次挑战，探索采样中单次最多击败 2 人。重新加载检查点，确定性复评一次，第 2,122 帧击倒不知火舞，第 3,165 帧进入 King 战，第 4,019 帧被 King 击倒，King 剩 15 点体力。

这次复评的 249 次决策全部选择朝右的轻葵花指令。独立从首战开始重复该指令，逐场结果和结束帧均一致。虽然换画面会改变模型输出的动作概率，这次战绩尚不足以说明它学会了根据对手选择招式。两版策略的动作空间和每个决策消耗的游戏帧不同。这次实验结束于 King 战。[完整记录](benchmarks/vision-route-level4-2026-12-02/results.json) · [模型下载](https://github.com/acmerfight/kof97-training-lab/releases/tag/vision-route-level4-4096-v1)

## 在 Apple Silicon Mac 上开始

准备 Git、uv、MAME 0.289，以及本地的 `kof97.zip` 和 `neogeo.zip`。默认在 `~/Downloads` 查找两个压缩包。已有上游环境的机器可直接复用。项目通过固定的 Gist 提交还原模拟器桥接代码和开局，四份存档在写入前校验 SHA-256。[上游安装与键位说明](https://gist.github.com/acmerfight/66ca6e056f6f7dccbf346179b6f9dc1d/2f4724691ede9d2f52eb45a2ac47459e65d0f28a)

```bash
git clone https://github.com/acmerfight/kof97-training-lab.git
cd kof97-training-lab
./scripts/prepare.sh
uv run --locked python -m koflab.prepare_openings
uv run --locked python -m koflab.doctor
```

已有项目目录时从 `./scripts/prepare.sh` 开始。该脚本在 Apple Silicon 上显式选取锁定版本的原生 ARM64 Python。可用 `KOF97_MAME` 指定可执行文件、`KOF97_ROMS` 指定 ROM 目录、`KOF97_STATES` 指定开局目录。覆盖开局目录时，准备脚本也会把已校验的回归存档安装到该目录。`KOF97_UPSTREAM` 可以指向已有的 Gist 克隆。默认还原目录为 `~/Library/Application Support/KOF97-MAME/sta/kof97/`。安装记录固定 Python 3.12.11。Linux x86-64 CI 使用 CPU 版 PyTorch 运行接口测试。

验收时，固定输入应在 **1,734 帧**击倒不知火舞，血量 **56/0**。同一模拟器进程继续到 **2,777 帧**进入下一战，**2,802 帧**击中 King，将其体力降至 **97**。

## 评估、训练与监控

在项目根目录运行。每次运行使用一个新的输出目录，方便保留检查点和对照记录。

```bash
uv run --locked python -m koflab.evaluate --policy script --out runs/script --video
uv run --locked python -m koflab.evaluate --policy random --seed 97 --out runs/random
uv run --locked python -m koflab.train --smoke --steps 1024 --seed 97 --out runs/smoke
uv run --locked python -m koflab.evaluate --model runs/smoke/ppo-1024.zip --out runs/reload
uv run --locked tensorboard --logdir runs --host 127.0.0.1
```

TensorBoard 默认位于 `http://127.0.0.1:6006`。先看实际游戏帧、游戏帧/秒和最近 100 次挑战的平均击败人数、截断率，再看回报、策略熵和 PPO 的近似 KL。`worker-*.monitor.csv` 保存每局胜负、对手、决策数、实际帧和最终体力。`progress.csv` 与 TensorBoard 保存训练曲线。`run.json` 记录代码提交、工作树状态、依赖锁摘要、ROM/存档哈希和运行参数。评估目录含 `episodes.csv` 与 `summary.json`，加 `--video` 可保存按决策采样的 15 fps 对局录像。

### 查看训练进度和诊断失败

每次训练和独立评估都有唯一的 run ID。以下命令读取最近一次写入的状态与事件，可以在训练进行中运行。用实际运行目录替换示例路径。

```bash
uv run --locked python -m koflab.status runs/smoke --watch --interval 5
tail -f runs/smoke/events.jsonl
```

| 想知道什么 | 看哪里 | 怎样读 |
|---|---|---|
| 任务还在推进吗 | `status.json` 和 `events.jsonl` | 查看 UTC 更新时间、决策数、真实游戏帧、已完成局数、最近检查点。可见采样、PPO 更新、写盘和验证阶段。采样和对局评估推进时约每 10 秒写心跳，验证还显示当前开局、游戏帧和已完成开局数。持续 90 秒无事件会显示 `no_recent_progress`，可用 `--stale-after` 调整。机器强杀、断电会留下最后一次快照，状态命令在同机核对 PID 和进程启动时间 |
| 策略是否在进步 | TensorBoard 的 `arcade/last100_*`、`actions/*` 和 `eval/*` | 窗口是最近最多 100 个已结束 episode，分母见 `last100_episodes`。截断和待裁决也计入分母。动作占比按当批策略请求计算，视觉版另在每局记录耗气拦截和实际发送的指令。路线训练看 `route/last100_mean_defeated`，独立验证看 `eval/mean_defeated`；单回合对照看 `eval/win_rate` |
| 训练慢在哪里 | `perf/*`、`system/*` | 每批采样耗时、采样游戏帧/秒、PPO 更新耗时和当批观测到的平均重置耗时。进程树 RSS 是父进程、工作进程和 MAME 的 RSS 合计，共享页可能重复计数。同时记录主机可用内存、输出卷剩余空间。状态命令按本段实测速率估算剩余时间，长验证和转场会令估计波动 |
| 哪个模型打了这局 | `run.json`、`episodes.csv`、`summary.json` | 配置、代码版本、依赖锁、开局清单、ROM 哈希；训练另存 PPO 实参，加载模型评估时记录检查点 SHA-256。每完成一个评估开局就写一行 CSV，结束后按对手汇总胜负、结束原因和平均回报 |
| 为什么退出 | `error.log`、`worker-N.mame.log`、`validation.mame.log`、`evaluation.mame.log` | 先看主进程异常栈，再看出错进程的 `worker-N.error.log` 和对应 MAME 的诊断输出。正常结束、捕获到的中断和失败分别记录为 `completed`、`interrupted`、`failed` |

每个 PPO 更新在 CSV 里对应一行。TensorBoard 的横轴是策略决策步，比较不同动作时长的实验可用 CSV 中的实际游戏帧对齐。检查点完整写入后才替换目标文件，事件日志保存其 SHA-256。训练遇到非有限观测、动作、奖励或关键损失会报错退出。发生中断后可从本版的完整检查点续训，命令见下节。旧运行目录仍可读取原有 CSV 和 TensorBoard 曲线。

验证集的 `eval/clear_rate` 和 `eval/mean_defeated` 是选模指标。若 `status --watch` 出现 `validation_action_concentration`，表示各验证局「最常请求动作的占比」平均至少 95%。先查逐局指令、击败数与逐对手成绩，再与固定指令策略比较。最新合格成绩低于本段最佳时会显示 `validation_below_best`。开局不合格或有待裁决时，先检查 `validation-<步数>.csv` 和 `reviews/`。一次波动适合作为复查线索。验证回合逐局落盘，中途退出也能复核已完成的对局。

需要干预时，在另一个终端运行下列命令。训练会完成当前 PPO 更新，保存检查点后退出。若已在验证，则保留该更新的检查点及已完成的验证行。看到 `stopped_after_checkpoint` 后，用状态中 `checkpoint` 对应的文件续训。默认继承学习率，需要调整时在续训命令上显式加 `--learning-rate 0.00015`；新目录记录参数与父检查点哈希。进程崩溃后从最近完整检查点恢复，未保存的采样需重新收集。

```bash
uv run --locked python -m koflab.status runs/formal-97 --request-stop
```

### 本机训练吞吐验收 · 2026-12-02

在 18 核、64 GiB 的 M5 Max 上，固定 128 次决策、1,288 个原生帧，三次重启的中位耗时从 1.262 秒降至 1.041 秒。每条出招指令由 MAME 按原生帧切换按键，桥接请求从 398 次降至 128 次。视觉处理从 188 毫秒降至 35 毫秒。逐步画面、气量、奖励、终止标志和累计帧的摘要相同。另以相同配置运行 768 个 PPO 决策，两版各走过 9,754 个游戏帧，36 个策略参数张量逐个相等。含建模、采样、更新和最终检查点的耗时从 16.654 秒降至 14.757 秒。

以下短跑以种子 97 从同一回归存档启动，每次共 2,048 个决策，四次 PPO 更新，每批固定 512 个样本。整段计时包括进程初始化与保存，使用本地 CPU。RSS 是每个 rollout 结束时采到的进程树合计最大值。每个配置测了一次，更换并行数会改变各环境走过的游戏帧数和时序长度。

| MAME 进程 | Torch 线程 | 每环境每批决策 | 整段决策/秒 | 游戏帧 | 进程树 RSS（GiB） |
|---:|---:|---:|---:|---:|---:|
| 4 | 2 | 128 | 76.2 | 25,551 | 3.3 |
| 8 | 1 | 64 | 91.2 | 23,842 | 6.4 |
| 8 | 2 | 64 | 101.5 | 23,842 | 6.4 |
| 8 | 4 | 64 | 106.5 | 23,842 | 6.4 |
| 16 | 2 | 32 | 132.2 | 19,943 | 12.6 |

本机首次正式实验建议从 **8 个环境、每环境 64 步、4 个 Torch 线程**开始。16 个环境在这次短跑的决策吞吐最高，但每段轨迹只有 32 步，2,048 次决策内未结束一局。8 环境每段轨迹更长，实测占用约一半。选择模型与超参数时，以相同预算多种子验证通关率、击败人数、逐对手覆盖，并报告游戏帧和耗时。这里的吞吐测试只能用于选运行配置。[实测数据与复测命令](benchmarks/training-tools-2026-12-02/README.md) · [SB3 训练与独立评估建议](https://stable-baselines3.readthedocs.io/en/master/guide/rl_tips.html) · [多种子 RL 评估研究](https://proceedings.neurips.cc/paper_files/paper/2021/hash/f514cec81cb148559cf475e7426eed5e-Abstract.html)

### 连续街机挑战

固定回归开局从普通八神对电脑不知火舞的第一场战斗开始，队伍、难度和开局状态由存档 SHA-256 固定。这份存档的游戏难度为 LEVEL 4。路线模式启动时核对八神的角色编号以及 BIOS 的 P1/P2 参赛状态，只向 P1 发送战斗方向和按钮。每次挑战只在开始加载一次存档。

```bash
uv run --locked python -m koflab.evaluate --task route --policy script --out runs/route-script
uv run --locked python -m koflab.train --interface state --task route --smoke --steps 4096 --seed 97 --out runs/route-ppo
uv run --locked python -m koflab.evaluate --task route --model runs/route-ppo/ppo-4096.zip --out runs/route-eval
```

每次挑战的 `episodes.csv` 和训练的 `worker-*.monitor.csv` 记录难度、击败人数、最后对手、实际游戏帧、策略决策数和结束原因。`bouts_json` 按顺序记录每场对手编号、已核对的角色名字、起止帧、双方剩余体力和胜负。评估汇总按对手统计八神首败次数。多开局验证先比较一命通关率，相同时比较平均击败人数。单一回归存档只用于确定性复测和短训练。

回合胜利后松开按键等待游戏转场，到第一帧可操作时恢复决策；转场计入游戏帧，策略不消耗决策步，回合回血也不计奖励。八神被 KO（含双 KO）或超时判负均失去本次挑战资格。超时平局标为待核实。每次尝试最多 120,000 游戏帧，普通转场等待上限为 12,000 帧，大蛇胜利后最多等待 24,000 帧确认结局，两者均受总预算约束。超过预算、换人或无法识别转场会单独记录截断原因。

实机固定脚本在第 1,734 帧击倒不知火舞，2,777 帧进入 King 战，2,802 帧命中 King，3,680 帧被 King 击倒。原地不动会在 1,570 帧被不知火舞击倒，持续蹲防会在 3,155 帧超时判负。另用蹲重脚脚本验证了打赢 3 名对手后自然进入下一队，第 9,740 帧继续作战，第 11,820 帧双 KO。难度取 ROM 英文设置菜单的 DIFFICULTY 选项，从 BIOS 的 `GAME_DIP` 读出。`PLAYER_MODE` 的两个字节用于核对单人参赛。[Neo Geo 开发手册](https://www.neogeodev.org/NG.pdf#page=50)

### 固定开局实测基线 · 2026-12-02

MAME 0.289，难度 4，普通八神从 `iori-mai` 开局连续打电脑。每一行来自一次从同一开局开始的挑战。种子 97 的 PPO 在这个开局完成了 4,096 个训练决策步（18,506 个游戏帧），随后重新加载检查点，以确定性动作复评一次。

| 策略 | 连续击败人数 | 首败对手 | 结束帧 | 结束原因 | 剩余体力（八神 / 对手） |
|---|---:|---|---:|---|---:|
| 内置固定脚本 | 1 | King | 3,680 | KO | 0 / 69 |
| 针对该开局调过的参考输入 | 7 | 东丈 | 22,757 | KO | 0 / 103 |
| PPO 检查点，4,096 步 | 0 | 不知火舞 | 3,146 | 超时判负 | 19 / 103 |

参考输入依次击败了不知火舞、King、神乐千鹤、拉尔夫、克拉克、莉安娜和特瑞。它使用原始 P1 按键组合，包含 PPO 的 16 项动作表以外的蹲重脚。该回放用于检查连续战斗、跨队转场和首次淘汰。单个回归开局的复评只衡量模型在这个开局的表现。这份早期记录使用当时的裁判，归档中的通关率保留为 `null`。

归档包含逐场起止帧、对手、胜负、双方体力，以及源代码版本、依赖、开局和模型的 SHA-256。回放输入每行给出起始帧、接下来施加的 P1 按键掩码及帧数。战斗指令遇到裁决会提前结束，转场行记录松开按键直到下一场可操作的实际时长。[机器可读的实测记录](benchmarks/arcade-level4-2026-12-02/results.json) · [P1 回放输入](benchmarks/arcade-level4-2026-12-02/reference-inputs.csv)

在已准备好的 MAME 环境中可用一条命令从头复验八场战斗。测试核对输入文件校验和、每场裁决和最终帧。

```bash
uv run --locked pytest -q tests/test_arcade.py::test_recorded_seven_win_route
```

### 旧数值单回合对照（`--task round --interface state`）

- 单回合为一个 episode。动作是 16 个离散的屏幕相对按键组合，每次最多持续 4 个游戏帧，允许在终局帧提前结束。每一步奖励为对手掉血减去己方掉血。
- PPO 使用 CPU 和 MLP，输入最近四次决策时的双方血量、位置、高度、朝向、游戏时钟、气量、对手身份和双方动作等数值。精确编码见 [env.py](koflab/env.py)。同一观测历史和动作映射用于训练和评估。
- KO 和游戏内时间到为 `terminated`，外部 8,000 游戏帧预算耗尽为 `truncated`。自然裁决优先。同归于尽沿用桥接层的待裁决标记。
- `--steps` 指所有工作进程合计的策略决策数。PPO 会完成整批 rollout。比较策略时同时记录真实模拟器帧数、决策数和墙钟时间。多进程使用 `--workers 2` 或 `--workers 4`，各自拥有独立 MAME 进程和临时目录。

### 开局划分与正式实验

`prepare_openings` 在独立模拟器中从零投币，用 P1 摇杆选 ADVANCED 普通八神、京、真吾，并固定八神首发。分别改变投币和选人时机。16 个难度 4 的首战分为 8 个训练、4 个验证、4 个测试开局。固定时序在另一批冷启动中逐一复现。每个开局保存本机存档 SHA-256，并核对两秒中立输入的 13 张原始画面摘要。来源、存档摘要和实测轨迹都检查重复。测试开局的验收只操作中立输入。ROM 和存档留在本机。[开局配方和参考摘要](configs/cold-boots.json)

正式训练默认从 `local/openings.toml` 的训练集抽样。独立验证环境逐一运行全部验证开局。只有开局全部符合一命通关评估资格且均已裁决，才参与本次运行的 `best.zip` 选择。先比确认的通关率，同率再比平均击败人数。两个指标持平时保留最早的候选。预先固定种子、输入接口、动作表、难度和预算，冻结方案后再给每个种子的检查点做一次相同测试。每个开局重放同一个确定性策略只计一次。报告每个种子的成绩、实际游戏帧、各对手对局数、胜场和截断原因。以下命令展示一次种子实验，`--steps` 是所有 worker 合计的决策步，按整批 PPO rollout 取整。

```bash
uv run --locked python -m koflab.train --workers 8 --rollout 64 --torch-threads 4 --steps 32768 --seed 97 --out runs/formal-97
uv run --locked python -m koflab.evaluate --split validation --model runs/formal-97/best.zip --out runs/validation-97
uv run --locked python -m koflab.evaluate --split validation --constant-command right_aoihana_A --out runs/constant-validation
# 冻结实验方案和检查点后再执行
uv run --locked python -m koflab.evaluate --split test --model runs/formal-97/best.zip --out runs/test-97
```

比较同一方案时可预先使用 97、197、297 等独立训练种子，给每个种子相同预算，保留全部结果。验证和测试报告记录每局最常请求的动作、占比及实际用过的动作数。对手的 `bouts` 和 `wins` 按实际交手统计，分母随策略能走多远而变化。视频以每秒 15 张决策末帧播放，真实战斗时长见游戏帧数。

### 中断恢复与对局复核

```bash
uv run --locked python -m koflab.train --workers 8 --torch-threads 4 --seed 97 --resume runs/formal-97/ppo-32768.zip --steps 8192 --out runs/formal-97-resumed
```

本版检查点带有训练接口、动作表、来源清单、工作进程数和种子。续训恢复 PPO 权重、优化器、更新计数和累计决策数，另开目录记录父检查点哈希和本段游戏帧。`--steps` 表示要增加的决策数。恢复时重新开局，随机种子由原种子与父检查点步数推导。每个目录的 `best.zip` 按本段验证结果选择；比较跨段候选时使用同一验证集。历史发布的视觉模型仍可用评估命令加载。

无法识别胜利后的转场或出现异常换人时，训练及评估将裁决帧、转场采样帧和末帧保存到运行目录的 `reviews/`，并把路径写入该局记录。超时平局和双 KO 各自保留原因。最终战后的预算截断也会留存截图。

### 与街霸参考项目的取舍

街霸项目用画面驱动共享的 NatureCNN/PPO，12 个关卡可各自从存档并行采样，并用从第一关自然推进的连续模式检验通关。这里保留共享视觉策略、独立模拟器和连续评估，按拳皇规则加入自己的气量与指令表。16 个开局都位于路线起点，主要检验首战变化和自然晋级。后期敌人的训练覆盖取决于策略能否抵达，可从逐对手对局数检查。这套基线的采样规模、超参数和首战数量属于本项目的实验选择。[街霸项目固定版本](https://github.com/LYiHub/pub-street-fighter-ai/tree/64bbf617640d5e55e1aee37d0d6ae1b411a51663) · [SB3 训练与评估建议](https://stable-baselines3.readthedocs.io/en/master/guide/rl_tips.html) · [Gymnasium 时间限制语义](https://gymnasium.farama.org/tutorials/gymnasium_basics/handling_time_limits/)

### 一命通关与最终画面验收

裁判在首战检查普通八神、单人参赛、满血、开场时钟、普通场地、已击败队伍标志和回合编号。每场战斗按 KO 或时间到裁决，转场后核对八神仍在场。实测第六队到暴走莉安娜的剧情用了 5,299 帧，觉醒队到大蛇用了 5,599 帧。

八神在大蛇场地（编号 7）击败大蛇（角色编号 30）后，环境松开按键并继续运行游戏。对战结束后，每 24 帧从原始画面匹配片尾字幕的 `PRODUCER` 和 `T·NISHIYAMA` 两行字形，允许字幕纵向滚动。首战起步且满足这些条件时，Gym 返回 `terminated=True`、`winner=p1` 和 `reason=one_life_clear`。从中途存档看到同一字幕记为 `partial_route_ending`。超过帧预算或无法确认字幕时，该局保留为截断。

逐局记录含 `route_from_start`、`route_clear`、`boss_victory_frame`、`ending_frame` 和截图路径。大蛇战的体力取自胜负裁决帧。汇总给出合格尝试数、确认成功数和待核实数。合格尝试均已裁决时，`clear_rate` 等于成功数除以合格尝试数；存在未决尝试或无合格尝试时为 `null`。

```bash
uv run --locked python -m koflab.evaluate --policy ending-replay --out runs/verify-ending-ko
uv run --locked python -m koflab.evaluate --policy ending-clock-replay --out runs/verify-ending-clock
```

两组固定 P1 输入用于验收裁判。搜索程序从每场的起始存档反复试招，用双方精确血量和胜负筛选候选打法。[读取的内存字段、评分公式与搜索日志](benchmarks/ending-level4/README.md) 记录了完整方法。正式复验每次只加载一次原始难度 4 的 `iori-mai` 首战存档，之后自然推进。两条回放在最后一战分别用 KO 和超时获胜。模型表现须用自己的检查点另外评估。[固定指令](benchmarks/ending-level4/inputs.json) · [逐场裁决](benchmarks/ending-level4/results.json) · [大蛇战裁决帧](benchmarks/ending-level4/orochi-ko.png) · [结局文字](benchmarks/ending-level4/epilogue.png) · [片尾字幕](benchmarks/ending-level4/credits.png)

| 难度 4 验收回放 | 连续击败 | 大蛇战裁决帧 | 八神 / 大蛇体力 | 确认字幕帧 |
|---|---:|---:|---:|---:|
| KO 获胜 | 23 | 94,194 | 77 / 0 | 101,610 |
| 超时获胜 | 23 | 95,380 | 39 / 31 | 103,012 |

## 测试

```bash
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked pytest -q -m 'not arcade'
uv run --locked pytest -q -m arcade
```

GitHub Actions 在每次推送和拉取请求上运行前三项。最后一项直接启动 MAME，验证真实 ROM、Gym 接口、获胜帧和自然转场。原始游戏数据与运行日志保存在本机，已发布的基线记录及检查点见对应实验条目。

## 逐帧内存采集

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
