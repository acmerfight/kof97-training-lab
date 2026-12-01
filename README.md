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
