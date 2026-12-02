# 八神实战选招与一命通关

MAME 0.289，街机 LEVEL 8，ADVANCED，普通八神首发。下列三份回放从同一配方冷启动，一枚币连胜 23 场。每份的按键、逐场 KO 和片尾结算独立保存。录像保留街机原速与声音。

| 想看什么 | 实机录像 | 片尾总分 |
| --- | --- | ---: |
| 百合折逆向、轻攻击接八稚女、MAX 和大蛇终战 | [精选](https://github.com/acmerfight/kof97-training-lab/releases/download/level8-iori-exhibition-v1/exhibition-highlights.mp4) · [首战到结算完整录像](https://github.com/acmerfight/kof97-training-lab/releases/download/level8-iori-exhibition-v1/exhibition-full.mp4) | 526,500 |
| 本项目目前的最高分，满血击倒大蛇 | [终战及结算](https://github.com/acmerfight/kof97-training-lab/releases/download/level8-iori-exhibition-v1/score-boss.mp4) | 535,700 |
| MAX 八稚女抓住大蛇 | [完整终战](https://github.com/acmerfight/kof97-training-lab/releases/download/level8-iori-exhibition-v1/orochi-max.mp4) | 519,400 |

## 在画面上认出这些操作

- **King，第 2 场。** 爆气后的八稚女抓住 King。她的体力分九次从 53 降到 7，随后暗勾手收尾。旧检测要求 RUSH 大于零，抓取演出会漏记。新检测同时检查八神的抓取动作 0xAA–0xB1 与对手扣血，一次完整发动只计一次。
- **蔡宝奇，第 9 场。** 第 24,341 帧相距 92，距离档为 2。八神前探再蹲防，蔡宝奇滚到身后，八神用葵花打中他的翻滚收尾。把接下来 10 帧改为中立，此后按键照旧。50 帧后，原打法让对方从 48 血降到 44，对照仍为 48 血，八神两边都为 103 血。[逐帧对照的起点与终点](reads.json)
- **椎拳崇，第 13 场。** 百合折开始时，八神还在对手右侧 16 个坐标单位。随后八神在空中越过他，从左边把剩余 3 血打到 KO。[实机画面](kensou-crossup.png)
- **二阶堂红丸，第 17 场。** 站轻拳打中，接梦弹，再接八稚女。屏幕上的 RUSH 从 1 连到 10，八神在整套连段中保持 90 血。第 50,579 帧连击字节从 0x09 变成 0x10。[游戏显示的十连](benimaru-10-hits.png)
- **大蛇，单独的 MAX 终战。** 第一次 MAX 扑空，第二次抓住。大蛇体力依次为 37、32、28、23、19、15、11、7、3、0，仍未被判负。第 79,529 帧，八神用站重拳打至 −6，才出现 KO。八神剩 26 血。旧版的 45 组输入全部重测，第 11 组打出了这次 MAX。[抓取画面](orochi-max/capture.png) · [45 组记录](../level8-score-finale/boss-meter-trials.json)

## 怎样利用电脑的选招逻辑

68000 程序 0x02DDBC–0x02DDF8 根据四个阈值给横向距离分档。电脑还读取八神的动作，部分分支使用游戏的内部取数。同样的起手可以因距离或取数不同而得到不同反应。[反汇编和机台时钟对照](../ai-clock-study/README.md)

搜索在真实游戏局面中预演多种按键，根据距离档、双方高度、对手翻滚或受击动作决定是否接近、试探、压起身和用气。第 14 场有一次按对手下降高度尝试鬼烧，实际出现的是暗勾手，扣血发生在对手落地之后。把这 14 帧换成中立，50 帧后对方为 43 血，原输入下为 32 血，八神都是 95 血。应区分控制器想出的招与游戏实际接受的招。血量变化及对手受击动作同时出现时，只能据此确认此次输入改变了战果。

正式回放在首战载入一次独立开局，随后连续运行，只发送 P1 方向和攻击键。搜索时使用了读内存与存档预演。机台时间固定，目前没有随机开局胜率或对真人胜率。第 6 至 21 场使用的候选器源码保留了距离档、下降高度、翻滚和取消窗口的判断。只有选中参数启用了 read 的区段会进入这些分支。最后两场采用原项目的双候选搜索。试招器为保留搜索时的排序继续使用原始 RUSH 字节，正式统计与下表使用屏幕十进制。每段选中的控制参数和左右朝向的按键模板可供检查。[实际候选器](search/trial.lua) · [末两场候选器](../level8-score-finale/search/optimize.py) · [逐段参数](decisions.json) · [按键模板，每项为位掩码和持续帧数](moves.json)

## 23 场用相同口径比较

| 指标 | 旧计分路线 | 本次观赏路线 |
| --- | ---: | ---: |
| 正式总分 | 534,500 | 526,500 |
| PERFECT | 10 | 10 |
| 最长屏显 RUSH | 9 | 10 |
| 至少 2 连 / 至少 8 连 | 74 / 22 | 64 / 12 |
| 确认抓住并扣血的 MAX 八稚女 | 0 | 4 |
| 在动作期间观察到扣血的攻击类别 | 11 | 17 |
| 无扣血、连击或加分反馈的攻击段 | 115 / 296（38.9%） | 165 / 363（45.5%） |
| 连续使用同类攻击的段数 | 76 / 296 | 75 / 363 |

同一类攻击持续多个采样帧只算一段。无反馈段也可能包含压防，先前发出的飞行道具还可能在后续动作期间命中。RUSH 内存字节采用压缩十进制，0x10 在画面上显示 10 连。抓取期间的扣血次数另计。[攻击明细汇总](attack-profile.json) · [逐场统计](results.json) · [游戏发分记录](awards.csv)

另外试了一条专门收敛空挥的路线。第 14 场从同一开局出发，把远距离攻击换成先接近。全场攻击段从 44 降到 12，其中无反馈段从 37 降到 3，连续同类从 28 降到 1；代价是八神从剩 95 血变成剩 25 血。整条路线仍连续赢下 23 场，总分 487,400，最长 9 连，命中 5 次 MAX。要复现它，将回放命令的 --route 改为 benchmarks/level8-iori-exhibition/footwork。[少空挥版本的第 14 场完整录像](https://github.com/acmerfight/kof97-training-lab/releases/download/level8-iori-exhibition-v1/clean-round14.mp4) · [逐场记录](footwork/results.json)

535,700 分路线沿用旧版前 22 场和大蛇战前 720 帧。换招后，招式分比旧版高 1,000，最终计时分高 200。全程 10 场 PERFECT、最长 9 连，未发动 MAX。[结算截图](score-variant/total-score.png) · [逐场结果](score-variant/results.json)

## 在另一台机器复现

准备 Python 3.10 以上、MAME 0.289 和本机可用的 kof97.zip、neogeo.zip，将两个 ZIP 放在同一目录。从仓库根目录执行以下命令，换成自己的 ROM 路径。默认后台运行。加 --watch 可按原速观看，加 --mame 可指定模拟器。[参考环境与 ROM 摘要](../level8-score-finale/environment.json)

~~~sh
python3 benchmarks/level8-score-finale/replay.py --route benchmarks/level8-iori-exhibition --roms "/path/to/roms" --audit runs/exhibition-audit
python3 benchmarks/level8-score-finale/replay.py --route benchmarks/level8-iori-exhibition/score-variant --roms "/path/to/roms"
python3 benchmarks/level8-score-finale/replay.py --route benchmarks/level8-iori-exhibition/orochi-max --roms "/path/to/roms"
python3 benchmarks/level8-iori-exhibition/attack_profile.py runs/exhibition-audit
python3 benchmarks/level8-iori-exhibition/verify_reads.py --roms "/path/to/roms"
~~~

前三条命令应分别核验 23 胜及总分 526500、535700、519400。第四条重算攻击段，第五条分别播放原按键与中立对照，检查双方血量、位置、动作和距离档。
