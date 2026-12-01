# 拳皇 97 · 八神强化学习实验室

用 Python 控制普通八神，在原版 MAME 上训练、复测策略。长期指标是固定难度与队伍下，从街机路线起点连续挑战，记录首次被 KO 的位置和一命通关率。当前可运行的任务是单回合对战，并有一条真实模拟器测试覆盖击败不知火舞、自然转场及击中 King。

## 在 Apple Silicon Mac 上开始

准备 Git、原生 ARM64 的 uv、MAME 0.289，以及本地的 `kof97.zip` 和 `neogeo.zip`。默认在 `~/Downloads` 查找两个压缩包。已有上游环境的机器可直接复用。项目通过固定的 Gist 提交还原模拟器桥接代码和开局，四份存档在写入前校验 SHA-256。[上游安装与键位说明](https://gist.github.com/acmerfight/66ca6e056f6f7dccbf346179b6f9dc1d/2f4724691ede9d2f52eb45a2ac47459e65d0f28a)

```bash
git clone https://github.com/acmerfight/kof97-training-lab.git
cd kof97-training-lab
uv sync --locked
./scripts/prepare.sh
uv run --locked python -m koflab.doctor
```

已有项目目录时从 `uv sync` 开始。可用 `KOF97_MAME` 指定可执行文件、`KOF97_ROMS` 指定 ROM 目录、`KOF97_STATES` 指定开局目录。`KOF97_UPSTREAM` 可以指向已有的 Gist 克隆。默认还原目录为 `~/Library/Application Support/KOF97-MAME/sta/kof97/`。安装记录固定 Python 3.12.11。Linux x86-64 CI 使用 CPU 版 PyTorch 运行接口测试。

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

TensorBoard 默认位于 `http://127.0.0.1:6006`。先看实际游戏帧、游戏帧/秒和按局计算的胜率、截断率，再看回报、策略熵和 PPO 的近似 KL。`worker-*.monitor.csv` 保存每局胜负、对手、决策数、实际帧和最终体力。`progress.csv` 与 TensorBoard 保存训练曲线。`run.json` 记录代码提交、工作树状态、依赖锁摘要、ROM/存档哈希和运行参数。评估目录含 `episodes.csv` 与 `summary.json`，加 `--video` 可保存按决策采样的 15 fps 对局录像。

### 查看训练进度和诊断失败

每次训练和独立评估都有唯一的 run ID。以下命令读取最近一次写入的状态与事件，可以在训练进行中运行。用实际运行目录替换示例路径。

```bash
uv run --locked python -m koflab.status runs/smoke
tail -f runs/smoke/events.jsonl
```

| 想知道什么 | 看哪里 | 怎样读 |
|---|---|---|
| 任务还在推进吗 | `status.json` 和 `events.jsonl` | 查看 UTC 更新时间、决策数、真实游戏帧、已完成局数、最近检查点。每批采样写一条摘要，单批较长时每经过约 30 秒的采样进度写一次心跳。机器强杀、断电会留下最后一次快照，状态命令在同机核对 PID 和进程启动时间 |
| 策略是否在进步 | TensorBoard 的 `arcade/last100_*`、`actions/*` 和 `eval/*` | 窗口是最近最多 100 个已结束 episode，分母见 `last100_episodes`。截断和待裁决也计入分母。16 项动作占比按当批策略决策数计算。正式训练用独立验证集，总胜率和逐对手胜率标在实际检查点步数上 |
| 训练慢在哪里 | `perf/*`、`system/*` | 每批采样耗时、采样游戏帧/秒、PPO 更新耗时和当批观测到的平均重置耗时。进程树 RSS 是父进程、工作进程和 MAME 的 RSS 合计，共享页可能重复计数。磁盘剩余空间按输出目录所在卷统计 |
| 哪个模型打了这局 | `run.json`、`episodes.csv`、`summary.json` | 配置、代码版本、依赖锁、开局清单、ROM 哈希；训练另存 PPO 实参，加载模型评估时记录检查点 SHA-256。每完成一个评估开局就写一行 CSV，结束后按对手汇总胜负、结束原因和平均回报 |
| 为什么退出 | `error.log`、`worker-N.mame.log`、`validation.mame.log`、`evaluation.mame.log` | 先看主进程异常栈，再看出错进程的 `worker-N.error.log` 和对应 MAME 的诊断输出。正常结束、捕获到的中断和失败分别记录为 `completed`、`interrupted`、`failed` |

每个 PPO 更新在 CSV 里对应一行。TensorBoard 的横轴是策略决策步，比较不同动作时长的实验可用 CSV 中的实际游戏帧对齐。检查点完整写入后才替换目标文件，事件日志保存其 SHA-256。训练遇到非有限观测、动作、奖励或关键损失会报错退出。发生失败后，可用最近一次完整检查点复评。旧运行目录仍可读取原有 CSV 和 TensorBoard 曲线。

### 训练任务定义

- 单回合为一个 episode。动作是 16 个离散的屏幕相对按键组合，每次最多持续 4 个游戏帧，允许在终局帧提前结束。每一步奖励为对手掉血减去己方掉血。
- PPO 使用 CPU 和 MLP，输入最近四次决策时的双方血量、位置、高度、朝向、游戏时钟、气量、对手身份和双方动作等数值。精确编码见 [env.py](koflab/env.py)。同一观测历史和动作映射用于训练和评估。
- KO 和游戏内时间到为 `terminated`，外部 8,000 游戏帧预算耗尽为 `truncated`。自然裁决优先。同归于尽沿用桥接层的待裁决标记。
- `--steps` 指所有工作进程合计的策略决策数。PPO 会完成整批 rollout。比较策略时同时记录真实模拟器帧数、决策数和墙钟时间。多进程使用 `--workers 2` 或 `--workers 4`，各自拥有独立 MAME 进程和临时目录。

### 扩充开局和选择模型

随仓库提供的清单有一个确定性的八神对电脑开局，用于回归和短训练验收。要测泛化，另行采集独立来源的、双方满血的八神对电脑存档，固定游戏难度并记录队伍和对手。将清单复制到 `local/openings.toml`，参照 [开局清单](configs/openings.toml) 填写 `name/source/split/file/sha256`。用 `shasum -a 256 文件.sta` 计算摘要。`source` 标识采集时的原始整局，同一局衍生的所有存档共用该值。校验会拒绝来源或存档摘要跨集合重复。

```bash
uv run --locked python -m koflab.train --manifest local/openings.toml --workers 2 --seed 97 --out runs/ppo-97
uv run --locked python -m koflab.evaluate --manifest local/openings.toml --split test --model runs/ppo-97/best.zip --out runs/test-97 --video
```

正式训练从 `train` 集合抽样。在检查点处，独立环境逐一评估 `validation` 开局，以胜率选取 `best.zip`。冻结方案后在 `test` 上评估。相同开局的确定性重放用于回归。正式报告列出训练种子、每个对手的样本数、胜负平和截断。建议在相同预算下比较多个独立训练种子。

### 通关指标的边界

当前连续对战测试覆盖不知火舞到 King 的转场。报告全路线成绩前，还需覆盖从投币选队开始、各队间转场、最终通关画面，以及八神首次被击倒与续币的判定。单回合胜率与完整街机路线成绩分别记录。

## 测试

```bash
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked pytest -q -m 'not arcade'
uv run --locked pytest -q -m arcade
```

GitHub Actions 在每次推送和拉取请求上运行前三项。最后一项直接启动 MAME，验证真实 ROM、Gym 接口、获胜帧和自然转场。游戏数据、实验产物与模型保存在本机。
