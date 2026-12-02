# 《拳皇 97》八神的真人打法与最高难度实测

普通八神，ADVANCED，LEVEL 8，MAME 0.289。这里有两条固定机台时间的按键回放。根目录保存高分路线，benimaru 子目录保存第 17 场打出 11 连的路线。搜索期间会读取游戏内存并试走分支。正式验证从冷启动开始，首战之后连续发送 P1 按键，逐一核对 23 个 KO 与片尾正式总分。这个实验衡量固定街机条件下的表现，对变化机台时间的胜率和真人对战水平没有测量。

| 路线 | 一命战绩 | 总分 | 最长 RUSH | MAX 八稚女命中 | 录像 |
| --- | --- | ---: | ---: | ---: | --- |
| 高分 | 23 KO，11 PERFECT | 538,200 | 9 | 4 | [74 秒精选](https://github.com/acmerfight/kof97-training-lab/releases/download/level8-player-tactics-v1/highlights.mp4) · [首战到片尾](https://github.com/acmerfight/kof97-training-lab/releases/download/level8-player-tactics-v1/score-full.mp4) · [结算画面](total-score.png) |
| 红丸下段确认 | 23 KO，10 PERFECT | 524,100 | 11 | 4 | [原速 11 连](https://github.com/acmerfight/kof97-training-lab/releases/download/level8-player-tactics-v1/benimaru-11.mp4) · [23 场逐场记录](benimaru/results.json) |

## 真人玩家给了哪些线索

| 实战问题 | 原作者给出的打法 | 本项目的验证范围 |
| --- | --- | --- |
| 对手防守时，怎样创造机会 | m00nrun 记载百合折越过对手后，可用站轻拳或蹲轻拳起手，接梦弹、八稚女。百合折改变来招方向，后续轻攻击让玩家看清对手是否挨打。 | 第 13 场保留了百合折换边 KO。第 17 场另用蹲轻脚、蹲轻拳、梦弹和普通八稚女实测取消时机。两个回合各自独立。[m00nrun 的原版八神攻略](https://gamefaqs.gamespot.com/neo/562714-the-king-of-fighters-97/faqs/628) |
| 已经贴身时，为什么还需要投技 | Yosha 记录了屑风后接站重拳，以及跳重脚、近重拳接必杀或超杀。一种从投技取得后续机会，另一种要求跳攻先命中。 | 这些套路可作为下一次遇到贴身防守时的候选。本次没有逐段验证屑风后续。[Yosha 的街机版攻略](https://gamefaqs.gamespot.com/arcade/563188-the-king-of-fighters-97/faqs/613) |
| 下段试探打中后怎样续 | 咻咻拳皇游戏解说的教学题目是下轻脚、下轻拳、前轻拳接地波。可以把前三步单独练稳，再测不同收尾。 | 本次把相同的前三步接到八稚女，逐帧测试何时输入超杀。[下段接地波教学](https://www.youtube.com/watch?v=7Ecp37fh_Oo) |
| 如何观察高手的节奏 | 看抢十时可以记下每一轮的第一下轻攻击、对方挨打或挡住，以及八神随后停手、移动、继续进攻或交气。小跳教学可辅助辨认百合折的换边。 | 这两个视频供看动作和复盘使用。这里没有做选手逐帧标注，也没有把本回放的按键归给具体选手。[辉辉对老 K 抢十解说](https://www.youtube.com/watch?v=rMqHNgCh8do) · [小跳百合折教学](https://www.bilibili.com/video/BV1yP4y187Qg/) |

## 红丸的 11 连怎样成立

第 17 场，红丸向前翻滚。八神近身蹲轻脚（2B）、蹲轻拳（2A）、前轻拳（梦弹），再接普通八稚女。数字按角色面向记方向，2 为下，6 为前。按这套顺序输入仍可能只得到三连。实验固定翻滚位置、前三段及其间隔，只移动八稚女方向输入的开始时机。

| 从脚本开始输入梦弹起计 | 原生 RUSH 峰值 |
| --- | ---: |
| 第 6、7 帧 | 3 |
| 第 8、9 帧 | 11 |
| 第 10、12 帧 | 3 |
| 等梦弹造成伤害，再等 8 帧开始输入 | 3 |

在第 8 帧开始的样本里，前三击分别在局部第 17、39、59 帧令红丸体力从 103 降至 99、95、88。八稚女接上后，游戏从 RUSH 4 一直数到 11，八神维持 90 体力。执行器用前两击的扣血反馈来决定后续输入，在梦弹动作中已经开始摇超杀方向。这里的帧数只适用于这个局面和这组按键间隔。[七组时序对照及逐击记录](buffer-timing.csv) · [屏显 RUSH 11](benimaru-11.png)

在高分路线的大蛇终战，另取四个时点，每个时点测试 90 组起手、延迟和预输入参数。这 360 次试招都没有接成同样的 11 连。

## 高分录像改善了哪里

片尾 538,200 分，比项目此前最高分 535,700 高 2,500。普通八稚女命中 15 次，另有 4 次 MAX 八稚女抓住并扣血。全程 11 场 PERFECT，第 20 至 23 场连续满血取胜。和此前的 526,500 分观赏路线对比，第 14 场的攻击从 44 段降为 14 段，无反馈从 37 段降为 3 段，连续同类从 28 段降为 0，最长连段从 3 段升到 8 段。

整局仍有 146/362 段攻击没有记录到扣血、连击或加分反馈，连续同类 54 段。旧观赏路线分别是 165/363 和 75 段。无反馈可能包括压防，延迟命中的飞行道具也可能归到后续动作。按动作期间观察到扣血来统计，命中的招式类别为 16，旧路线为 17。高分路线最长 9 连，第 17 场的 11 连请看另一套按键。[逐场成绩](results.json) · [逐段动作](attack-profile.json) · [游戏发分记录](awards.csv)

## 在另一台机器复验

在仓库根目录，用 Python 3.10 以上与 MAME 0.289 执行。把命令里的目录改成本机存放 kof97.zip、neogeo.zip 的目录。默认后台运行，加 --watch 可以原速观看。[环境和 ROM 摘要](../level8-score-finale/environment.json)

~~~sh
python3 benchmarks/level8-score-finale/replay.py --route benchmarks/level8-player-tactics --roms "/path/to/roms"
python3 benchmarks/level8-score-finale/replay.py --route benchmarks/level8-player-tactics/benimaru --roms "/path/to/roms"
~~~

加 --audit 并给出一个新的目录，可以复核游戏发分、逐场连段和超杀。根目录的 checks.csv 将最后一次 KO 与片尾总分分别记录。回放输入只保存按键变化的帧。
