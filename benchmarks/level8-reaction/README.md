# 八神反应限速实战 · LEVEL 8

普通八神、ADVANCED、一枚币，在固定机台时钟下从不知火舞打到大蛇，23 场全部 KO，片尾 **390,500 分**。第 14、19 场均打出屏显 10 连。大蛇战最后一次扣血发生在第 86,135 帧，八神还剩 11 血，以 MAX 八稚女收尾。[完整原声录像](https://github.com/acmerfight/kof97-training-lab/releases/download/level8-iori-human-reaction-v1/reaction-full.mp4) · [实战精选](https://github.com/acmerfight/kof97-training-lab/releases/download/level8-iori-human-reaction-v1/reaction-highlights.mp4) · [可复现程序和数据](https://github.com/acmerfight/kof97-training-lab/releases/download/level8-iori-human-reaction-v1/reaction-replay.zip)

精选按录像时间依次为 00:00 第 5 场 MAX 抓取、00:05 10 连、00:10 观察翻滚后的反击、00:13 大蛇终战收尾、00:29 正式结算。时间与原始游戏帧的对应关系见[剪辑清单](highlights.json)。

| 同口径的整局实测 | 原综合实战 | 反应限速实战 |
| --- | ---: | ---: |
| 连续 KO | 23 | 23 |
| 片尾总分 | 541,700 | 390,500 |
| 招式分 | 134,700 | 140,700 |
| 满血奖励场次 | 12 | 0 |
| 最长 RUSH | 11 | 10 |
| 至少 8 连的次数 | 11 | 17 |
| 普通 / MAX 八稚女命中 | 12 / 5 | 19 / 4 |
| 同类攻击最长连续段数 | 16 | 3 |
| 与上一段同类的次数 / 全部攻击段 | 81 / 363 | 65 / 516 |
| 没有扣血、RUSH 或招式分反馈的攻击段 | 162 / 363 | 283 / 516 |
| 命中时观察到的招式类别 | 17 | 15 |

连续段数按八神的实际动作逐场计数。一次连续的葵花动画算一段。走动、防御和空等均不能洗掉上一段招式。无反馈攻击包括可能的压防，脱手波也可能在另一个动作期间命中。表中实机招式的归属有这两个限制。[逐场统计](summary.json) · [原综合实战版](../level8-strategy-fusion/README.md)

第 14、19 场的十连都由蹲轻拳接梦弹、再取消进普通八稚女。两次收招后对手分别剩 51 血和 3 血。大蛇战中暗勾手把体力从 38 打到 29，葵花三次扣血打到 15，琴月阴落空，随后 MAX 八稚女抓住大蛇。第 86,110 帧大蛇体力恰好为 0，第 86,135 帧再受一击变为有符号 −3，游戏才判 KO。

17 次至少八连和 4 次 MAX 命中都是完整通关录像中的表现。最高连段、满血奖励与总分低于原综合实战。重复攻击减少了，无反馈攻击却从 44.6% 上升到 54.8%。新版的招式分由 134,700 升到 140,700，但原版的 12 次满血奖励就值 120,000 分。这两条路线分别保留。

## 八神何时可以出手

游戏约每秒 59.19 帧。每场开头 14 帧松开按键，每次重新选招、判断朝向、确认对手翻滚或起跳时，使用 14 帧前的观察。实测全局 1,371 次决策，反馈下限 236.5 毫秒。一次已决定的连招按预先约定的节奏输入，每个方向或按键段至少持续两帧，期间锁定朝向。Woods 等人的简单视觉按键实验中，第一组 1,469 名受试者的平均反应时为 231 毫秒。这是选取延迟的参照，一场真人对战还涉及识招、预判、手法误差。[实验原文](https://pubmed.ncbi.nlm.nih.gov/25859198/) · [反馈与出招实现](controller.lua) · [逐次决策记录](decisions.csv)

控制器用模拟器内存取双方位置与动作、血量、气珠、MAX 与 RUSH，然后延迟供策略使用。距离和动作编号精确到游戏内部数值。裁判可即时结束一场。每场打法以及个别按时间切换的战术都在同一个开局离线试过，正式冷启动验证全程只操作 P1，无中途读档。成绩适用于公布的机台配置和开局。仓库另行记录了视觉模型和不同时钟的实验。[战术参数](plans.lua) · [按键时长](motions.lua) · [开局与时钟](../ai-clock-study/README.md)

## 同一局面取消反击会怎样

第 17 场，第 15 帧观察到红丸翻滚，第 29 帧开始反击。第 38 帧八神的站立重拳（C）命中。用同一个开局重打，直到决定反击前的按键完全相同。在命中时刻对照，两边八神都是 37 血。保留反击时对手为 90 血，将这次输入换成中立后为 103 血。这组对照检验该次反击对伤害的贡献。全局 41 次按翻滚提示选择普通反击，另有 5 次选择耗气反击。触发次数只统计决策。这一局没有出现由重攻击挥空分支触发的新决策。[双路线帧号与体力](punish.json)

## 另一台机器复现

准备 Python 3.10+、MAME 0.289，以及同一目录中的 kof97.zip 和 neogeo.zip。克隆仓库或解压轻量包，从根目录运行。默认后台运行，加 `--watch` 原速观看，加 `--trace decisions-local.csv` 可保留本次的决策记录。

~~~sh
python3 benchmarks/level8-reaction/play.py --roms "/path/to/roms"
python3 benchmarks/level8-reaction/check.py --roms "/path/to/roms"
python3 benchmarks/level8-score-finale/replay.py --route benchmarks/level8-reaction --roms "/path/to/roms" --audit reaction-audit
python3 benchmarks/level8-reaction/style.py reaction-audit/combat.csv
~~~

第一条现场运行控制器，核验 23 场胜负、片尾 390500 分和整局决策记录。第二条在 90 个不同时点各改一次翻滚与朝向提示，验证 180 组按键扰动，再分别保留与取消上述反击。第三条独立回放按键，核验每场结束帧、双方体力、计分事件、连段与必杀命中。第四条从新采集的游戏动作重算 23 场的重复段数和无反馈攻击。每次审计指定一个新目录。[模拟器与 ROM 摘要](../level8-score-finale/environment.json)
