# 八神对大蛇 · 无耗气 11 连

普通八神，ADVANCED，街机 LEVEL 8。固定机台时钟，从不知火舞到大蛇连续回放 P1 按键，一枚币 23 胜，片尾 **573,100 分**。决赛中，八神保住全部 103 点体力。下载视频后，从 **00:05** 看浮空连，从 **00:16** 看爆气收尾。[28 秒原声决赛](https://github.com/acmerfight/kof97-training-lab/releases/download/level8-orochi-eleven-v1/orochi-eleven.mp4) · [23 场逐场数据](orochi-eleven/results.json)

![左侧游戏计数显示 RUSH 11 HITS](orochi-eleven/rush-eleven.jpg)

| 视频时间 | 大蛇战实况 |
|---|---|
| 00:05.12 | 大蛇在左版边起跳，八神零气，用轻葵花截住大蛇。 |
| 00:10.46 | 五轮轻葵花一、二段连续命中，屏显 10 连。大蛇从 103 血降至 70 血，八神已攒到一颗气。 |
| 00:11.20 | 鬼烧接到第 11 击，大蛇剩 62 血。00:12.99，RUSH 计数归零。 |
| 00:16.30 | 八神花第一颗气爆气。大蛇这时有 46 血。两段梦弹分别打到 39 血和 32 血。 |
| 00:17.57–00:23.57 | 八神花第二颗气发动全场唯一一次超必杀 MAX 八稚女。第九次扣血从 2 到有符号 −1，游戏判 KO。 |

这套追击利用了大蛇的浮空高度。每次轻葵花打到第二段后停手，把下一轮第一段留到大蛇下落时。数次重拳起手随即取消，用来衔接下一轮。结尾换成鬼烧。研究时参考了玩家记录的版边葵花追击，具体时序和段数取自本次街机回放。[玩家实测攻略](https://gamefaqs.gamespot.com/arcade/563188-the-king-of-fighters-97/faqs/628) · [逐帧按键](orochi-eleven/inputs.csv) · [逐击体力与动作编号](orochi-eleven/orochi.json)

## 与上一条本地 6 连录像对照

| 指标 | 上一版 | 本次展示 |
|---|---:|---:|
| 大蛇战无耗气最长连击 | 6 | 11 |
| 大蛇战连续同招的次数 | 5 | 2 |
| 大蛇战无命中反馈的出招段数 | 11 | 6 |
| MAX 八稚女起手时大蛇体力 | 34 | 32 |
| 片尾总分 | 570,600 | 573,100 |

统计器按连续的同一招式族分段，比较相邻攻击段得到“连续同招”。攻击段内没有对手扣血、加分、RUSH 增长或 MAX 抓取反馈，就计入“无命中反馈”，其中包括为衔接浮空连而挥空取消的重拳。11 次命中的构成是 10 击葵花和 1 击鬼烧。[统计实现](orochi-eleven/verify_style.py) · [逐场校验](orochi-eleven/checks.csv) · [原生计分事件](orochi-eleven/awards.csv)

## 在另一台机器复现

准备 Python 3.10+、MAME 0.289，将自己的 `kof97.zip` 和 `neogeo.zip` 放在同一目录。克隆仓库后，从项目根目录执行下列命令，将 `/path/to/roms` 换成该目录。第一条从冷启动重建最高难度开局，全程无窗口；每次审计请指定一个新目录。[模拟器配置与输入摘要](../level8-score-finale/environment.json)

```sh
python3 benchmarks/level8-score-finale/replay.py --roms "/path/to/roms" --audit runs/audit-orochi-eleven
python3 benchmarks/level8-strategy-fusion/orochi-eleven/verify_final.py runs/audit-orochi-eleven
```

第一条核对 23 胜、总分及逐场战斗统计，输出 `PASS Level 8, 23 wins, TOTAL SCORE 573100`。第二条对同一份独立采集的逐帧数据核对 11 击的血量、气珠的两次消耗、唯一的超必杀、九次扣血、KO 帧与决赛出招统计。

只想看大蛇战时执行以下命令。脚本在后台快进前 22 场，然后原速播放决赛；加 `--headless` 也可在后台验证决赛。

```sh
python3 benchmarks/level8-strategy-fusion/orochi-eleven/watch_boss.py --roms "/path/to/roms"
```
