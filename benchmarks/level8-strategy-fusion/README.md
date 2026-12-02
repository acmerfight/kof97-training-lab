# 八神的策略融合与 LEVEL 8 一命通关

主展示和后续挑战的基准是 541,700 分的综合实战版。第 17 场八神从蹲轻脚接出 11 连，最后六场连续满血，终战用 MAX 八稚女抓住大蛇收尾。549,100 分路线在后半程打得更快，整局少了多余攻击。两条路线都从 MAME 0.289 冷启动，用同一枚币、普通八神和 ADVANCED 模式连续 KO 23 名对手。

| 路线 | 片尾总分 | PERFECT | 最长 RUSH | 普通 / MAX 八稚女命中 | 原声录像 |
| --- | ---: | ---: | ---: | ---: | --- |
| 综合实战 | 541,700 | 12 | 11 | 12 / 5 | [精选](https://github.com/acmerfight/kof97-training-lab/releases/download/level8-strategy-fusion-v1/combo-highlights.mp4) · [满血 MAX 击倒大蛇](https://github.com/acmerfight/kof97-training-lab/releases/download/level8-strategy-fusion-v1/orochi-max.mp4) · [完整回放](https://github.com/acmerfight/kof97-training-lab/releases/download/level8-strategy-fusion-v1/combo-full.mp4) |
| 最高分 | 549,100 | 12 | 9 | 16 / 4 | [精选](https://github.com/acmerfight/kof97-training-lab/releases/download/level8-strategy-fusion-v1/score-highlights.mp4) · [完整回放](https://github.com/acmerfight/kof97-training-lab/releases/download/level8-strategy-fusion-v1/score-full.mp4) |

后续挑战先验收最高难度一命通关，再对照综合版的完整录像，看连段怎样起手、对不同对手是否有不同的应对、MAX 是否真正命中，以及两次交手之间有多少重复空挥。观赏性接近时，再用片尾分数取舍。

## 同一场里怎样换打法

搜索时保留实际街机状态，在同一局面试近身打击、拉开后发波、抓翻滚、对空和命中交气。一个区段内部可以用距离、对手动作和已有命中反馈选招；区段结束后可以换整套打法。最终两条路线使用短区段预演，只有八神保住目标体力的分支才可继续。前几层每次试 135 帧，随后试 230 帧；同一局面还会用部分候选直打到 KO。最多保留三个不同后继，给打得慢但仍可能赢的方案留机会。实际模拟验证了整局按键。

- **红丸的 11 连之后。** 上一版也能打出这串连段，但第 17 场结束只剩 72 血，第 18 场起手为 96 血。新版保留完全相同的 11 连，随后把现有的 90 血保到 KO，第 18 场以 103 满血起手，最终从第 18 场到大蛇连拿六次 PERFECT。综合路线后七场累计 2,234 个候选，包含不同搜索深度和不等长的分支。[选中的区段和按键策略](combo/decisions.json) · [搜索计数](combo/search-counts.json)
- **满血击倒大蛇。** 第 76,585 帧，MAX 抓取动作期间大蛇从 3 血掉到 0；第 76,606 帧再次扣血，原始体力字节变为 253，即有符号 −3，出现 KO。八神保持 103 血。综合路线的第 5 次 MAX 命中就是这一次，抓取段数和画面 RUSH 分开统计。[实机抓取画面](combo/orochi-max.png) · [全程原生结果](combo/results.json)
- **高分路线的第 19 场。** 前 18 场按键沿用 538,200 分旧版。旧路线第 19 场剩 73 血，新版在发波接近、下段接葵花和近身收尾间切换，剩 103 血，倒计时从 41 提高到 49。这一场的最长连段从 8 降到 3；保住体力连同随后四场的发挥使片尾总分上升。最后五场候选累计 2,165 个。[逐段参数](score/decisions.json) · [搜索计数](score/search-counts.json) · [逐场结果](score/results.json)

## 与上次用同一口径比较

| 指标 | 旧高分 | 新高分 | 旧 11 连 | 新 11 连 |
| --- | ---: | ---: | ---: | ---: |
| 总分 | 538,200 | **549,100** | 524,100 | **541,700** |
| 计入结算的招式分 | 141,300 | 137,900 | 139,600 | 134,700 |
| 满血奖励 | 110,000 | 120,000 | 100,000 | 120,000 |
| 体力分 / 时间分 | 24,100 / 82,800 | 24,600 / 86,600 | 23,400 / 81,100 | 24,500 / 82,500 |
| 至少 8 连的次数 | 13 | 14 | 12 | 11 |
| 命中时观察到的招式类别 | 16 | 17 | 17 | 17 |
| 无扣血、连击或加分反馈的攻击段 | 146/362 | 126/333 | 183/392 | 162/363 |
| 连续使用同类攻击的段数 | 54 | 43 | 77 | 81 |

四条路线的连胜奖都是 180,000 分。无反馈攻击可能包含压防，延迟命中的飞行道具也会影响招式归属。新 11 连版的总分、满血场次和 MAX 命中更多，连续同类攻击也多了四段。新高分版把无反馈和重复攻击同时减少。[高分版攻击统计](score/profile.json) · [综合版攻击统计](combo/profile.json) · [上一轮基准](../level8-player-tactics/README.md)

## 能否让八神临场自己选择

在固定机台时间下，试过两种自动切换方案。第一轮按距离和对手动作切换，锁定参数后五个独立对手局面为 0 胜。第二轮还观察最近的掉血情况后决定继续压制或拉开，六场中 2 胜，与固定葵花打平，具体赢的对手不同。两条通关路线都在定稿前使用过读内存、存档和分支预演，正式验收从首战开始只发送 P1 按键。[玩家一手资料、152 组局面对照与两轮留出测试](experiment/README.md)

## 在另一台机器复现

准备 Python 3.10 以上、MAME 0.289，以及本机的 kof97.zip 和 neogeo.zip。下载仓库，或下载下方轻量包并解压，在根目录执行。默认后台运行，加 --watch 原速观看，加 --audit 并指定新目录可以重新核对每笔发分与逐场统计。[回放包](https://github.com/acmerfight/kof97-training-lab/releases/download/level8-strategy-fusion-v1/fusion-replay.zip) · [模拟器与 ROM 摘要](../level8-score-finale/environment.json)

~~~sh
python3 benchmarks/level8-score-finale/replay.py --route benchmarks/level8-strategy-fusion/combo --roms "/path/to/roms"
python3 benchmarks/level8-score-finale/replay.py --route benchmarks/level8-strategy-fusion/score --roms "/path/to/roms"
python3 benchmarks/level8-strategy-fusion/experiment/retest.py --roms "/path/to/roms"
~~~

前两条应分别得到 23 胜及片尾总分 541700 和 549100。第三条独立生成六场开局，核对四种控制器的 24 个结果。
