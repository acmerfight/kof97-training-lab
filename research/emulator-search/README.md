# 用模拟器搜索《拳皇 97》最高难度一命通关路线

我们用模拟器搜索找到了一条《拳皇 97》最高难度一命通关路线，并通过固定按键回放复现了 **23 连胜**。在 MAME 0.289 的指定开局，普通八神从首战不知火舞打到大蛇，一枚币，片尾 **573,100 分**。下文和历史回放按每击败一人计一胜；在游戏里，这 23 胜分属六支普通队、暴走莉安娜、觉醒三人队和大蛇，共 9 场队战或单挑。[28 秒大蛇战原声录像](https://github.com/acmerfight/kof97-training-lab/releases/download/level8-orochi-eleven-v1/orochi-eleven.mp4) · [23 次交手记录](../../benchmarks/level8-strategy-fusion/orochi-eleven/results.json)

## 背景与问题

项目的长期目标是让八神看画面打电脑。要评价一个学习中的模型，首先得知道环境能否让普通八神从首战自然晋级到结局，裁判又能否正确记录整条路线。模拟器搜索给出了一场结局已知、可以重复检查的比赛。找到第一条通关路线后，我们又用同一个开局研究怎样保住体力、提高得分，以及能否在大蛇战中打出可核实的连击。[早期难度 8 通关与字幕验收](../../benchmarks/ending-level8/README.md) · [高分路线演进记录](https://github.com/acmerfight/kof97-training-lab/blob/4cc3f10/benchmarks/level8-strategy-fusion/combo-572200/README.md)

## 电脑会变招，回放为什么能重现？

固定的是**八神的操作**。对手仍由游戏控制，会根据距离、对方动作和游戏内部的伪随机数选招。如果开局的内部状态、模拟器时序和每一帧的按键都重现，原先发生的随机选择也可以重现。这让我们能反复比较同一局面下两种操作的后果。

项目对一条早期通关路线做过对照。八神的按键完全相同，只把开机时间推迟一秒，第十场电脑就换了招，第十一场八神落败，两次独立冷启动都得到这个结果。在测试的晚一小时和晚一天条件下，原轨迹又能重现。这个实验给出了固定按键的适用范围。573,100 分对应一个指定开局，要知道其他开局的胜率，得另做评估。[通俗解释](why-replays-work.md) · [时钟实验与原始观测](../../benchmarks/ai-clock-study/README.md)

## 从分支搜索到整局验收

| 阶段 | 具体做法 | 可核对的材料 |
|---|---|---|
| 建立开局 | 在街机服务菜单确认难度从 8 再加一级会回到 1，调回 8 后保存。固定机台时钟，重新开机、投币，选 ADVANCED 普通八神首发。 | [服务菜单画面与开局配方](../../benchmarks/ending-level8/README.md) |
| 搜索路线 | 保存当前局面，让不同的 P1 按键序列从同一刻开始试打。早期按胜负、双方剩余血量挑选候选，必要时只向前试一小段，保留少数有希望的局面继续搜索。优化高分时，有些候选打法还利用距离、对手动作和命中反馈。 | [早期评分与搜索代码](../../benchmarks/ending-level4/README.md) · [高分路线分支搜索记录](https://github.com/acmerfight/kof97-training-lab/blob/c17882c/benchmarks/level8-strategy-fusion/README.md) |
| 改进大蛇战 | 沿用 572,200 分版的前 22 场。参考玩家的版边葵花追击，调整出招时机，使每轮第二击后落下的大蛇恰好被下一轮接住。逐击记录给出了成功时序，最后这一段的失败候选总数未完整归档。 | [打法、按键与逐击血量](../../benchmarks/level8-strategy-fusion/README.md) |
| 独立验收 | 从冷启动重建首战，然后连续播放整局 P1 按键。每场在预期帧核对对手、双方体力、难度和分数。另采集游戏原生计分事件、逐帧连击数与气量，复核决赛。 | [按键表](../../benchmarks/level8-strategy-fusion/orochi-eleven/inputs.csv) · [整局裁决](../../benchmarks/level8-score-finale/replay.lua) · [决赛断言](../../benchmarks/level8-strategy-fusion/orochi-eleven/verify_final.py) |

搜索能根据读到的局面挑选后续分支。定稿的产物是“哪一帧按什么键”的表，这种执行方式叫**开环控制**。例如大蛇若晚起跳，表里的葵花仍会在原定帧发出。

## 效果与证据

- **整局战果**　难度 8，普通八神一命连胜 23 场。第 74,385 帧 KO 大蛇，八神剩余 103/103 体力。最终结算为 573,100 分。[逐场校验点与片尾总分](../../benchmarks/level8-strategy-fusion/orochi-eleven/checks.csv)
- **决赛连击**　五轮轻葵花各两击，接鬼烧打到第 11 击。游戏连击计数归零后，八神才消耗第一颗气爆气，再花第二颗气发动 MAX 八稚女，第九次扣血完成 KO。视频约第 5 秒开始浮空连，第 16 秒进入收尾。[逐击数据](../../benchmarks/level8-strategy-fusion/orochi-eleven/orochi.json) · [游戏显示 11 连的画面](../../benchmarks/level8-strategy-fusion/orochi-eleven/rush-eleven.jpg)
- **结局画面**　早期难度 8 路线用大蛇胜利画面和制作人字幕验收通关。上面这条高分路线逐场对照战果、原生计分和片尾总分。两条路线各自保留了对应的帧号和证据。[早期字幕记录](../../benchmarks/ending-level8/results.json) · [高分路线原生计分事件](../../benchmarks/level8-strategy-fusion/orochi-eleven/awards.csv)

## 从头复现

准备 Python 3.10 或更新版本、MAME 0.289 和自己的 `kof97.zip`、`neogeo.zip`。在仓库根目录执行以下命令，把 ROM 目录换成本机路径，每次选择新的审计输出目录。MAME 未加入 PATH 时，在第一条命令加上 `--mame "/实际路径/mame"`。

```sh
python3 benchmarks/level8-score-finale/replay.py --roms "/path/to/roms" --audit runs/verify-level8-route
python3 benchmarks/level8-strategy-fusion/orochi-eleven/verify_final.py runs/verify-level8-route
```

第一条应报告 `PASS Level 8, 23 wins, TOTAL SCORE 573100` 和 23 场统计通过。第二条应确认 11 连、两次耗气、MAX 九次扣血和 KO。2026-12-03 本机从冷启动重新执行了这两步，整局和决赛的校验均通过。[运行环境记录](../../benchmarks/level8-score-finale/environment.json)

## 与下一阶段强化学习的关系

这项研究交付了一条能稳定复验的路线，可用于检查游戏版本、按键执行、跨场晋级和胜负记录。视觉强化学习要检验八神能否在对手改变动作时看出变化，并选出合适的应对。

这条回放还可生成 23 个单对手开场，供 PPO 练习指定对手。PPO 用在线对战训练，根据画面和八神自己的气量选择动作，双方体力供奖励与裁判使用。现有正式实验方案在难度 8 上使用 8 个训练、4 个验证、4 个保留测试开局，报告模型的通关率、击败人数和动作集中度。难度 8 固定回放的 23 胜只计入本研究的验收成绩。[视觉强化学习研究方案](../visual-rl/README.md) · [正式训练与独立评估方案](../../docs/training.md)
