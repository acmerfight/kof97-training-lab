# 训练工具验收

本次使用难度 4、普通八神单人连续街机模式。吞吐试验均用固定回归存档与种子 97。独立评估只读取难度 4 验证集。新工作目录先用 `uv run --locked python -m koflab.prepare_openings --level 4` 生成历史划分。机器配置、锁文件摘要、各次计时、模型自检和四个验证开局的结果均在[实测记录](results.json)。

## 复测

在两个版本各自的项目根目录使用相同的 MAME、ROM、存档、锁文件和机器。基线提交为 `24696ee`。将本目录的 `trace.py` 放在基线根目录可访问的位置，两个版本均用各自的 `PYTHONPATH=.` 运行。固定指令序列重复三次，每次从同一存档重启，前 16 个决策预热，之后 128 个决策计时。所有 144 个决策都参与逐步观测及裁决摘要。

```bash
PYTHONPATH=. uv run --locked python benchmarks/training-tools-2026-12-02/trace.py
uv run --locked python -m koflab.train --manifest configs/openings.toml --smoke --workers 2 --rollout 128 --steps 768 --seed 97 --out runs/audit-equivalence
```

从两个 PPO 检查点加载策略，按参数名称比较所有张量。记录中的权重摘要用排好序的参数名称和对应张量的连续原始字节计算。两个版本固定用一个 Torch 线程。768 步短跑各测一次，计时采用 `status.json` 的 `elapsed_s`，起点为运行目录建立，包含环境建立、首次重置、PPO 和最终保存。单进程固定回放则只计预热后的决策循环。

并行度比较每次共 2,048 步，固定每批 512 个决策、minibatch 64、每批更新 10 轮。每个配置运行一次。把下例的进程数、每进程步数、Torch 线程数替换为实测记录中的对应行，并使用新的输出目录。

```bash
uv run --locked python -m koflab.train --manifest configs/openings.toml --smoke --workers 8 --rollout 64 --torch-threads 4 --steps 2048 --seed 97 --out runs/audit-8x64
uv run --locked python -m koflab.evaluate --manifest local/openings.toml --split validation --model runs/audit-8x64/ppo-2048.zip --out runs/audit-validation
uv run --locked python -m koflab.status runs/audit-validation
```

## 控制与告警验收

- **策略退化信号。** 上述 2,048 步短跑的模型在四个独立验证开局共做出 969 个决策，每次都选左滚。三局超时判负，一局被 KO。终端显示 `validation_action_concentration`，逐开局记录的主动作占比均为 1.0。
- **请求停止与调参。** 给双环境、每环境 32 步、总目标 1,024 步的短跑发送 `--request-stop` 命令。首批更新完成后，训练在第 64 步写入检查点并退出。以相同种子、环境数和父检查点恢复，将学习率从 0.0003 调为 0.00015，增加 64 步。重新加载子检查点，确认累计 128 步、PPO 已完成的 epoch 从 10 增到 20，优化器中的实际学习率为 0.00015。
- **适用范围。** 时间来自本机的短程测试，会受系统负载和初始化成本影响。调整进程数还会改变每个环境的采样长度和对手覆盖。正式实验需要另行报告多种子、固定预算下的通关率与逐对手结果。
