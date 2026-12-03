# 训练、评估与监控手册

所有命令在项目根目录运行。新机器先完成[环境准备与实机自检](../README.md#在-apple-silicon-mac-上开始)。下文的训练命令供启动实验时使用，每次选用新的运行目录。输入选择、已有模型表现和正式验收目标见[视觉强化学习研究方案](../research/visual-rl/README.md)。

## 从零训练八神

新机器先按[安装与实机自检](../README.md#在-apple-silicon-mac-上开始)准备 ROM、模拟器和本机开局。确认生成了 `local/openings-level8.toml` 与 `local/bouts-level8.toml` 后，在仓库根目录运行以下命令。使用新的输出目录，PPO 会随机初始化权重；197 是随机种子。示例给 5 万决策步的初次预算，可按需要调整 `--steps`。

```bash
uv run --locked python -m koflab.train --bout-outcome-reward \
  --seed 197 --workers 4 --practice-workers 2 --rollout 32 --torch-threads 2 \
  --steps 50000 --checkpoint-every 10000 --out runs/iori-fresh
```

- **目标和对手。** LEVEL 8，ADVANCED 普通八神。两个后台模拟器各从 8 个训练首战中随机抽取开局，胜利后自然晋级；另外两个模拟器打乱顺序，轮练 23 个单场开局。四个模拟器共同更新一个模型，让八神既能遇见后期对手，也练习连续作战。
- **观察和探索。** 每次选招，把三个时刻的画面信息合成一张 84×84 图，提取 1,024 个特征，拼上自己的 3 个气量数值，再给 66 个操作打分。PPO 熵系数 0.01 鼓励训练时尝试不同操作。
- **奖励。** 上述命令每次操作给 `(对手掉血 − 自己掉血) / 103`，分出单场胜负时，赢额外加 1，输或双 KO 额外减 1。转场回血跳过伤害结算。`--bout-outcome-reward` 只用于训练环境，续训会从新版检查点继承这个设置；省略该选项从零启动时沿用默认的原始伤害差奖励。
- **考试和选模。** 每约 1 万步及训练结束时，在同样 4 个独立首战确定性评估。先看通关次数，再看各局击败人数和中位数。程序以通关率、平均击败人数依次选出 `best.zip`。训练按每批 128 步结算。

训练开始后，在第二个终端每 5 分钟查看状态；`validation-*.csv` 里有每局实际击败人数（`defeated`）。TensorBoard 的 `practice/*` 显示各场训练胜率，`eval/*` 显示独立考试成绩。

```bash
uv run --locked python -m koflab.status runs/iori-fresh --watch --interval 300
```

需要实时曲线时另开终端运行 `uv run --locked tensorboard --logdir runs/iori-fresh --host 127.0.0.1`。已生成 `best.zip` 后，可分别复查从头打的成绩、固定对手胜负和换画面时出招是否变化。每次评估使用新的输出目录。

```bash
uv run --locked python -m koflab.evaluate --split validation --seed 197 --model runs/iori-fresh/best.zip --out runs/iori-eval-route
uv run --locked python -m koflab.evaluate --split practice --seed 197 --model runs/iori-fresh/best.zip --out runs/iori-eval-practice
PYTHONPATH=. uv run --locked python benchmarks/vision-head-1024/probe.py runs/iori-fresh/best.zip
```

### 在 64 GiB M5 Max 上使用 GPU

本机推荐 **48 个活跃模拟器（31 个整局、17 个单对手练习）、8 个 Torch CPU 线程、每环境每批 16 步**。MAME 在 CPU 执行，MPS 使用 Apple GPU 选招和更新权重。开启开局预加载后，每个活跃环境最多另有一个待用 MAME。三个训练种子复测的持续吞吐中位数为 328.6 决策/秒。每批 768 个决策，下列预算为 65 批，每 13 批保存并验证。[持续测速、开局等价验证与内存边界](../benchmarks/m5max-limit/README.md)

```bash
uv run --locked python -m koflab.train --device mps --prefetch-openings --bout-outcome-reward \
  --workers 48 --practice-workers 17 --rollout 16 --torch-threads 8 \
  --steps 49920 --checkpoint-every 9984 --seed 197 --out runs/iori-m5max-prefetch-197
```

续训时同样传 `--device mps --prefetch-openings --torch-threads 8`，并行数和采样长度由检查点继承。`run.json` 记录实际 PPO 设备。`progress.csv` 及 TensorBoard 的 `system/mps_driver_mib`、`system/mps_tensor_mib` 分别记录 Metal 驱动与活跃张量内存。[此前按需重开的 CPU / GPU 对照](../benchmarks/m5max-mps/README.md)

## 开局划分与正式实验

`prepare_openings` 在独立模拟器中从零投币，用 P1 摇杆选 ADVANCED 普通八神、京、真吾，并固定八神首发。分别改变投币和选人时机。服务菜单设为 LEVEL 8，保存机台设置并重新开机后才投币。16 个难度 8 的首战分为 8 个训练、4 个验证、4 个测试开局。训练集挑选了 8 个不同的首战对手，验证和保留测试沿用预先指定的时序。16 个开局的参考画面摘要在独立冷启动中逐一复现。每个开局保存本机存档 SHA-256，并核对两秒中立输入的 13 张原始画面摘要。来源、存档摘要和实测轨迹都检查重复。测试开局的验收只操作中立输入。ROM 和存档留在本机。[开局配方和参考摘要](../configs/cold-boots-level8.json)

整局训练环境从 `local/openings-level8.toml` 的训练集抽样。独立验证环境逐一运行全部验证开局。只有开局全部符合一命通关评估资格且均已裁决，才参与本次运行的 `best.zip` 选择。先比确认的通关率，同率再比平均击败人数。两个指标持平时保留最早的候选。预先固定种子、输入接口、动作表、难度和预算。以下命令展示一次种子实验，`--steps` 是所有 worker 合计的决策步，按整批 PPO rollout 取整。

```bash
uv run --locked python -m koflab.train --workers 8 --practice-workers 4 --rollout 64 --torch-threads 4 --steps 32768 --seed 97 --out runs/formal-97
uv run --locked python -m koflab.evaluate --split validation --model runs/formal-97/best.zip --out runs/validation-97
uv run --locked python -m koflab.evaluate --split validation --constant-command right_aoihana_A --out runs/constant-validation
```

示例每批采集 8 × 64 = 512 个决策，minibatch 为 64，初始学习率为 0.0003。新启动难度 8 正式视觉训练默认 2 个环境（整局和单对手各 1 个），每环境每批 256 个决策，使用 1 个 Torch 线程。短训练默认 1 个整局环境。正式运行默认每隔 8,192 个决策在更新边界保存并验证，结束时也保存。实际超参数随检查点来源而变，可查该次运行的 `run.json`。[训练入口与参数](../koflab/train.py)

比较同一方案时可预先使用 97、197、297 等独立训练种子，给每个种子相同预算，保留全部结果。验证和测试报告记录每局最常请求的动作、占比及实际用过的动作数。对手的 `bouts` 和 `wins` 按实际交手统计，分母随策略能走多远而变化。

新建视觉模型时，CNN 从每张合成图提取 1,024 个特征，再拼接 3 个己方气槽数值，供策略选招和估算局势。两条网络的隐藏层均在 tanh 前按当前观测的均方根限制输入幅度。续训沿用存档中的宽度和激活函数，两项配置分别记入 `run.json` 的 `ppo.image_features_dim` 与 `ppo.head_activation`。[换图验证与复现命令](../benchmarks/vision-head-1024/README.md)

新建视觉模型的 PPO 熵系数为 0.01，用于在训练时鼓励探索。续训继承检查点的熵系数，实际值可在 `run.json` 的 `ppo.ent_coef` 中查看。

### 同一个模型如何练整局和指定对手

运行 `uv run --locked python -m koflab.prepare_bouts`，从一份独立首战冷启动，连续重放已验证的 23 胜路线。本机生成 23 份开场存档，逐份校验对手、难度、体力、气珠、气槽、MAX 与中立输入画面。练习来源和存档与正式训练、验证、测试三组首战分开。PPO 每次从选中的存档自己出招。

`--workers 8 --practice-workers 4` 把四个环境用于整局，另四个用于单个对手。练习存档分给各练习环境，每个环境打乱顺序、用完自己的一轮再重排。两类环境更新同一个模型，单对手对局在分出胜负时结束。这个比例分配的是决策样本，实际游戏帧占比单独记录。用 `--practice-workers 0` 跑只练整局的对照。预先固定 `--game-frames` 可以比较相同的原生帧目标，在首次达到目标的一批 PPO 更新并验证后结束。`--steps` 仍是决策预算，两者先到先生效，均按整批结算。

每支三人队算一场。换整支队伍时八神恢复满血并清空气量；同一队内换对手会出现不同读数。大蛇是独立的一场，练习起点实测为 103 满血、0 气珠、气槽 0、MAX 关闭。单对手练习让新模型及早碰到后期对手；整局训练提供模型自己打出的队内局面，并训练从第一队到结局连续获胜。[实机转场示例和三种子对照](../benchmarks/mixed-level8/README.md)

练习诊断、验证选模分别执行。TensorBoard 的 `practice/*` 记录单对手胜率、完成局数和采样量，`route/last100_mean_defeated` 只统计整局训练，`eval/*` 来自独立验证。续训自动继承检查点的环境总数与练习环境数。

```bash
uv run --locked python -m koflab.evaluate --split practice --model runs/formal-97/best.zip --out runs/practice-97
uv run --locked python -m koflab.evaluate --split validation --model runs/formal-97/best.zip --out runs/validate-route-97
```

### 验证集与保留测试集

方案和每个种子的检查点冻结后再运行保留测试。例中使用种子 97 已选出的检查点。

```bash
uv run --locked python -m koflab.evaluate --split test --model runs/formal-97/best.zip --out runs/test-97
```

逐个开局报告通关、击败数、首败对手和截断原因。通关率的分子是确认通关数，分母是合格尝试数。有未决合格局或分母为零时记为 `null`。同一确定性模型反复读取同一个开局只算一个结果。四个合格开局全部完成时，一局胜负就会使通关率改变 25 个百分点。报告各训练种子的成绩和离散程度，同时列出原生游戏帧、决策数和墙钟时间。实验设计参考 [SB3 的独立评估建议](https://stable-baselines3.readthedocs.io/en/master/guide/rl_tips.html) 和 [Agarwal 等对少量训练样本下 RL 评估的研究](https://proceedings.neurips.cc/paper_files/paper/2021/hash/f514cec81cb148559cf475e7426eed5e-Abstract.html)。

## 短训练与基线命令

默认短训练（`--smoke`）只用难度 8 训练集的首份开局。模型独立评估默认使用难度 8 验证集。需要复查早期多开局实验时，用 `python -m koflab.prepare_openings --level 4` 重建历史划分，并显式指定 `--manifest local/openings.toml`。

默认接口为 `--interface vision --task route --vision-profile motion84-v1`。可用 `--vision-profile gray160-v1` 复现灰度对照。模型评估自动识别检查点的接口和视觉配置。早期 112×84 视觉检查点沿用 `legacy112-v1`。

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
| 策略是否在进步 | TensorBoard 的 `arcade/last100_*`、`actions/*` 和 `eval/*` | 混合模式下，整局窗口取最近最多 100 次已结束的整局挑战，分母见 `last100_episodes`。截断和待裁决也计入分母。动作占比按当批策略请求计算，视觉版另在每局记录耗气拦截和实际发送的指令。路线训练看 `route/last100_mean_defeated`，独立验证看 `eval/mean_defeated`；单回合对照看 `eval/win_rate` |
| 训练慢在哪里 | `perf/*`、`system/*` | 每批采样耗时、采样游戏帧/秒、PPO 更新耗时和当批观测到的平均重置耗时。进程树 RSS 是父进程、工作进程和 MAME 的 RSS 合计，共享页可能重复计数。同时记录主机可用内存、输出卷剩余空间。状态命令按本段实测速率估算剩余时间，长验证和转场会令估计波动 |
| 哪个模型打了这局 | `run.json`、`episodes.csv`、`summary.json` | 配置、代码版本、依赖锁、开局清单、ROM 哈希；训练另存 PPO 实参，加载模型评估时记录检查点 SHA-256。每完成一个评估开局就写一行 CSV，结束后按对手汇总胜负、结束原因和平均回报 |
| 为什么退出 | `error.log`、`worker-N.mame.log`、`validation.mame.log`、`evaluation.mame.log` | 先看主进程异常栈，再看出错进程的 `worker-N.error.log` 和对应 MAME 的诊断输出。正常结束、捕获到的中断和失败分别记录为 `completed`、`interrupted`、`failed` |

每个 PPO 更新在 CSV 里对应一行。TensorBoard 的横轴是策略决策步，比较不同动作时长的实验可用 CSV 中的实际游戏帧对齐。检查点完整写入后才替换目标文件，事件日志保存其 SHA-256。训练遇到非有限观测、动作、奖励或关键损失会报错退出。发生中断后可从本版的完整检查点续训，命令见下文「中断恢复与对局复核」。旧运行目录仍可读取原有 CSV 和 TensorBoard 曲线。

验证集的 `eval/clear_rate` 和 `eval/mean_defeated` 是选模指标。若 `status --watch` 出现 `validation_action_concentration`，表示各验证局「最常请求动作的占比」平均至少 95%。先查逐局指令、击败数与逐对手成绩，再与固定指令策略比较。最新合格成绩低于本段最佳时会显示 `validation_below_best`。开局不合格或有待裁决时，先检查 `validation-<步数>.csv` 和 `reviews/`。一次波动适合作为复查线索。验证回合逐局落盘，中途退出也能复核已完成的对局。

需要干预时，在另一个终端运行下列命令。训练会完成当前 PPO 更新，保存检查点后退出。若已在验证，则保留该更新的检查点及已完成的验证行。看到 `stopped_after_checkpoint` 后，用状态中 `checkpoint` 对应的文件续训。默认继承学习率，需要调整时在续训命令上显式加 `--learning-rate 0.00015`；新目录记录参数与父检查点哈希。进程崩溃后从最近完整检查点恢复，未保存的采样需重新收集。

```bash
uv run --locked python -m koflab.status runs/formal-97 --request-stop
```

### 中断恢复与对局复核

```bash
uv run --locked python -m koflab.train --workers 8 --torch-threads 4 --seed 97 --resume runs/formal-97/ppo-32768.zip --steps 8192 --out runs/formal-97-resumed
```

本版检查点带有训练接口、动作表、来源清单、工作进程数和种子。续训恢复 PPO 权重、优化器、更新计数和累计决策数，另开目录记录父检查点哈希和本段游戏帧。`--steps` 表示要增加的决策数。恢复时重新开局，随机种子由原种子与父检查点步数推导。每个目录的 `best.zip` 按本段验证结果选择。比较跨段候选时使用同一验证集。历史发布的视觉模型仍可用评估命令加载。

无法识别胜利后的转场或出现异常换人时，训练及评估将裁决帧、转场采样帧和末帧保存到运行目录的 `reviews/`，并把路径写入该局记录。超时平局和双 KO 各自保留原因。最终战后的预算截断也会留存截图。

## 连续街机挑战

街霸参考项目可以从 12 个关卡存档并行采样。本项目的 23 个单对手练习开场也支持并行采样。验证一命通关时，从独立首战启动同一个模拟器进程，一路自然晋级。比较后期表现时同时看交手次数、胜场和从首战的通关率。[街霸项目固定版本](https://github.com/LYiHub/pub-street-fighter-ai/tree/64bbf617640d5e55e1aee37d0d6ae1b411a51663)

固定回归开局从普通八神对电脑不知火舞的第一场战斗开始，队伍、难度和开局状态由存档 SHA-256 固定。这份存档的游戏难度为 LEVEL 4。路线模式启动时核对八神的角色编号以及 BIOS 的 P1/P2 参赛状态，只向 P1 发送战斗方向和按钮。每次挑战只在开始加载一次存档。

```bash
uv run --locked python -m koflab.evaluate --manifest configs/openings.toml --interface state --task route --policy script --out runs/route-script
uv run --locked python -m koflab.train --manifest configs/openings.toml --interface state --task route --smoke --steps 4096 --seed 97 --out runs/route-ppo
uv run --locked python -m koflab.evaluate --manifest configs/openings.toml --task route --model runs/route-ppo/ppo-4096.zip --out runs/route-eval
```

每次挑战的 `episodes.csv` 和训练的 `worker-*.monitor.csv` 记录难度、击败人数、最后对手、实际游戏帧、策略决策数和结束原因。`bouts_json` 按顺序记录每场对手编号、已核对的角色名字、起止帧、双方剩余体力和胜负。评估汇总按对手统计八神首败次数。多开局验证先比较一命通关率，相同时比较平均击败人数。单一回归存档只用于确定性复测和短训练。

回合胜利后松开按键等待游戏转场，到第一帧可操作时恢复决策；转场计入游戏帧，策略不消耗决策步，回合回血也不计奖励。八神被 KO（含双 KO）或超时判负均失去本次挑战资格。超时平局标为待核实。每次尝试最多 120,000 游戏帧，普通转场等待上限为 12,000 帧，大蛇胜利后最多等待 24,000 帧确认结局，两者均受总预算约束。超过预算、换人或无法识别转场会单独记录截断原因。区分游戏内终局与外部预算截断，关系到价值函数在该步是否继续估值。[Gymnasium 时间限制说明](https://gymnasium.farama.org/tutorials/gymnasium_basics/handling_time_limits/)

实机固定脚本在第 1,734 帧击倒不知火舞，2,777 帧进入 King 战，2,802 帧命中 King，3,680 帧被 King 击倒。原地不动会在 1,570 帧被不知火舞击倒，持续蹲防会在 3,155 帧超时判负。另用蹲重脚脚本验证了打赢 3 名对手后自然进入下一队，第 9,740 帧继续作战，第 11,820 帧双 KO。难度取 ROM 英文设置菜单的 DIFFICULTY 选项，从 BIOS 的 `GAME_DIP` 读出。`PLAYER_MODE` 的两个字节用于核对单人参赛。[Neo Geo 开发手册](https://www.neogeodev.org/NG.pdf#page=50)

### 旧数值单回合对照（`--task round --interface state`）

- 单回合为一个 episode。动作是 16 个离散的屏幕相对按键组合，每次最多持续 4 个游戏帧，允许在终局帧提前结束。每一步奖励为对手掉血减去己方掉血。
- PPO 使用 CPU 和 MLP，输入最近四次决策时的双方血量、位置、高度、朝向、游戏时钟、气量、对手身份和双方动作等数值。精确编码见 [env.py](../koflab/env.py)。同一观测历史和动作映射用于训练和评估。
- KO 和游戏内时间到为 `terminated`，外部 8,000 游戏帧预算耗尽为 `truncated`。自然裁决优先。同归于尽沿用桥接层的待裁决标记。
- `--steps` 指所有工作进程合计的策略决策数。PPO 会完成整批 rollout。比较策略时同时记录真实模拟器帧数、决策数和墙钟时间。多进程使用 `--workers 2` 或 `--workers 4`，各自拥有独立 MAME 进程和临时目录。

## 一命通关与最终画面验收

裁判在首战检查普通八神、单人参赛、满血、开场时钟、普通场地、已击败队伍标志和回合编号。每场战斗按 KO 或时间到裁决，转场后核对八神仍在场。实测第六队到暴走莉安娜的剧情用了 5,299 帧，觉醒队到大蛇用了 5,599 帧。

八神在大蛇场地（编号 7）击败大蛇（角色编号 30）后，环境松开按键并继续运行游戏。对战结束后，每 24 帧从原始画面匹配片尾字幕的 `PRODUCER` 和 `T·NISHIYAMA` 两行字形，允许字幕纵向滚动。首战起步且满足这些条件时，Gym 返回 `terminated=True`、`winner=p1` 和 `reason=one_life_clear`。从中途存档看到同一字幕记为 `partial_route_ending`。超过帧预算或无法确认字幕时，该局保留为截断。

逐局记录含 `route_from_start`、`route_clear`、`boss_victory_frame`、`ending_frame` 和截图路径。大蛇战的体力取自胜负裁决帧。汇总给出合格尝试数、确认成功数和待核实数。合格尝试均已裁决时，`clear_rate` 等于成功数除以合格尝试数；存在未决尝试或无合格尝试时为 `null`。

```bash
uv run --locked python -m koflab.evaluate --policy ending-replay --out runs/verify-ending-ko
uv run --locked python -m koflab.evaluate --policy ending-clock-replay --out runs/verify-ending-clock
```

难度 4 的同一首战有 KO、超时两种大蛇胜局。难度 8 另用独立机台配置生成首战。固定输入搜索可以逐场试错，验收从首战只加载一次存档，逐场比对裁决和字幕。完整输入、帧数和画面见[难度 4 记录](../benchmarks/ending-level4/README.md)和[难度 8 记录](../benchmarks/ending-level8/README.md)。
