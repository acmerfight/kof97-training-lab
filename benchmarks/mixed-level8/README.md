# 难度 8 单对手练习与整局 PPO 对照

## 一场队战和一次通关怎样区分

在这条普通八神 ADVANCED 路线上，前六场队战各打三人，接着单挑暴走莉安娜、打觉醒三人队，最后单挑大蛇，共 9 场、23 名次序固定的对手。练习编号按出场次序从 1 到 23 编排。我们从冷启动连续回放，在双方可以开打时截取存档，读取八神体力、气珠、未满一珠的气槽和 MAX 状态。9 场各自的第一名对手开打时，读数全部是 **103 满血、0 珠、气槽 0、MAX 关闭**。游戏内回合编号在新场回到 0，三人队内依次为 0、1、2。游戏自行完成恢复与清空。[23 个开场读数和画面指纹](../../configs/bouts-level8.json)

| 转场 | 实机读数 |
|---|---|
| 第二队内，从第二人打到第三人 | 击败第 5 人时八神剩 49 体力，第 6 人开打时恢复到 69，另有 9 单位气槽。 |
| 第二队结束，第三队上场 | 击败第 6 人时剩 56 体力，第 7 人开打时满血、0 珠、气槽 0。 |
| 觉醒队结束，大蛇上场 | 觉醒队第三人（第 22 人）开打时有 88 单位气槽。大蛇（第 23 人）另开一场，满血、0 珠、气槽 0。 |

开场值取自存档，击败时体力取自同一输入回放的结算记录。重建程序逐一校验开场读数、实机难度，以及随后 120 帧中立输入的画面摘要。[回放结算记录](../level8-strategy-fusion/orochi-eleven/results.json) · [重建与校验代码](../../koflab/prepare_bouts.py)

## 实验和结果

比较两种采样方式。只练整局时，4 个环境从 8 个正式训练首战中抽样，赢了继续、首次淘汰结束。混合训练时，2 个环境仍打整局，另 2 个在 23 个单人对手开场间轮换，每次到该对手胜负已分为止。四个环境的采样共同更新同一个 PPO。每个练习存档来自一条固定路线，只覆盖该对手的一种开场。整局采样可以遇到当前策略自己造成的队内体力和气量，也能检验它连续打赢各队的能力。回放按键仅用于生成开场，开打后全部动作由当前策略选择。

两组使用相同的三个种子、视觉输入、动作和 PPO 超参数。每次计划采集 24,000 个原生游戏帧，在达到预算的第一批更新后停止。4 个环境每批各采 32 个决策，动作时长和自然转场造成实际帧数差异。评估逐一使用相同的 4 个独立验证首战。

| 种子 | 只练整局 · 实际帧 | 混合 · 实际帧 | 只练整局 · 平均击败人数 | 混合 · 平均击败人数 |
|---|---:|---:|---:|---:|
| 97 | 24,073 | 25,097 | 0 | 0 |
| 197 | 24,996 | 24,997 | 0 | 0.50 |
| 297 | 24,258 | 24,885 | 0.75 | 0 |

两组各 12 次整局验证，均为 0 次通关。混合组每个种子的模型在各自四个验证开局中始终请求同一招。单独重载混合组成绩最好的种子 197，再固定只出「向左轻葵花」，四个首战的击败人数、结束帧、剩余体力和逐人裁决全部与模型一致。只练整局组的选招也高度集中。短预算验证了两种采样方式能运行，尚无证据表明对半分配能提高通关率。保留测试集留给冻结训练方案后的最终评估。[各次实际帧数、练习场次、检查点摘要及逐局验证结果](results.json)

另用固定指令「向右轻葵花」独立打完全部 23 个对手开场，8 胜、14 负、1 次双 KO。每个开场加载一次，顺序相邻的胜局也只算各自的练习成绩。[逐场结果](results.json)

## 复现

在已按仓库首页安装 MAME、ROM 和依赖的环境中运行。下面的训练只执行上述短预算对照，每次使用新的输出目录。

```bash
uv run --locked python -m koflab.prepare_openings
uv run --locked python -m koflab.prepare_bouts
for seed in 97 197 297; do
  for practice in 0 2; do
    uv run --locked python -m koflab.train --workers 4 --practice-workers "$practice" \
      --rollout 32 --torch-threads 2 --game-frames 24000 --seed "$seed" \
      --out "runs/level8-p$practice-s$seed"
  done
done
uv run --locked python -m koflab.evaluate --split practice --constant-command right_aoihana_A --out runs/level8-practice-control
uv run --locked python -m koflab.evaluate --split validation --model runs/level8-p2-s197/best.zip --out runs/level8-mixed197-reload
uv run --locked python -m koflab.evaluate --split validation --constant-command left_aoihana_A --out runs/level8-mixed197-fixed
```
