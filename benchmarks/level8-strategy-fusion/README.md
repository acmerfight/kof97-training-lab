# 541,700 分 · 八神综合实战

普通八神首发，ADVANCED 模式，LEVEL 8。从不知火舞到大蛇，一枚币连续 KO 23 人，12 次 PERFECT。整局最高 11 连，普通八稚女命中 12 次，MAX 八稚女命中 5 次。

[实战精选](https://github.com/acmerfight/kof97-training-lab/releases/download/level8-combo-541700-v1/combo-highlights.mp4) · [原声全程](https://github.com/acmerfight/kof97-training-lab/releases/download/level8-combo-541700-v1/combo-full.mp4) · [满血 MAX 终结大蛇](https://github.com/acmerfight/kof97-training-lab/releases/download/level8-combo-541700-v1/orochi-max.mp4)

同一开局另有一条 572,200 分优化路线。从第 14 场起调整输入后，多拿三场 PERFECT，整局仍打出 11 连。[对照数据与优化版回放方法](combo-572200/README.md)

## 看点与打法

第 17 场对红丸，八神从蹲轻脚起手，接蹲轻拳、梦弹、八稚女，屏显 11 连。八神赢下这一场时剩 90 血，下一场满血上场。从第 18 场到大蛇，连续六场满血获胜。[逐段战术和输入时序](combo/decisions.json) · [逐场结果](combo/results.json)

大蛇战第 76,585 帧，MAX 八稚女把大蛇从 3 血打到 0。第 76,606 帧抓取继续扣血，体力变为有符号 −3，游戏判 KO。八神仍是 103 满血。[实机画面](combo/orochi-max.png)

这场比赛的按键来自同一固定开局的逐段预演。搜索根据距离、对手动作和命中反馈，试近身打击、抓翻滚、对空和耗气连段，再从首战连续回放。最后七场共试了 2,234 个候选。片尾的 541,700 分由招式分 134,700、体力分 24,500、时间分 82,500、满血奖励 120,000 和连胜奖励 180,000 组成。[搜索计数](combo/search-counts.json) · [原生计分事件](combo/awards.csv) · [攻击段统计](combo/profile.json)

## 另一台机器复现

准备 Python 3.10+、MAME 0.289，以及放在同一目录的 kof97.zip 和 neogeo.zip。克隆仓库或解压轻量包，在根目录运行。默认无窗口，加 `--watch` 原速观看。[下载轻量回放包](https://github.com/acmerfight/kof97-training-lab/releases/download/level8-combo-541700-v1/combo-replay.zip) · [模拟器与 ROM 摘要](../level8-score-finale/environment.json)

~~~sh
python3 benchmarks/level8-score-finale/replay.py --roms "/path/to/roms"
~~~

预期得到 `PASS Level 8, 23 wins, TOTAL SCORE 541700`。要独立重算计分事件、各场 RUSH 和必杀命中，加 `--audit combo-audit` 并使用新目录。[逐帧按键](combo/inputs.csv) · [逐场校验值](combo/checks.csv)
