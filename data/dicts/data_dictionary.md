# 数据字典

业务对象是 CS 职业赛事的单张地图比赛。一条明细回答：哪两支队伍、在什么赛事的哪张地图、什么时间、打成多少分、有多少人看。

## 来源

| source | 说明 | 地址 |
| --- | --- | --- |
| hltv | 采集脚本请求 HLTV 结果页。失败、被拦截或 robots 不允许时，使用 `crawler/seeds/hltv_public_seed.json` | https://www.hltv.org/results |
| open_dataset | 第二来源。配置了 `download_url` 就下载 CSV/JSON；否则使用 Liquipedia 公开页整理的种子 | https://liquipedia.net/counterstrike/Main_Page |
| sample_public | `data/sample/matches.csv` 的 36 行结构化样例，用来对字段和清洗，不代表经逐场核对的官方回合记录 | https://www.hltv.org/results |
| bulk_expand | `data/generate_bulk.py` 按样例战队、地图、赛事名称扩到 20 万行。日期、对阵、比分按种子重新抽样 | `local://data/generate_bulk.py` |

种子和样例里的比分用于把七层链路跑通。在线解析成功时，以页面上的队伍、比分和链接为准。选手 `rating`、`kd_ratio`、战队 `world_rank` 是教学示意，不是某一天的官方榜。

不采集身份证、手机号、住址或人脸。

## 比赛明细

ODS 全部是字符串。DWD 做完类型转换，并多出 `area` 和分区 `dt`。

| 字段 | DWD 类型 | 含义 | 取值 | 示例 |
| --- | --- | --- | --- | --- |
| match_id | STRING | 一张地图一条，主键 | 非空 | sample_0001 |
| series_id | STRING | 同一个 BO3/BO5 | 非空 | series_0001 |
| event_name | STRING | 赛事名 | 文本 | IEM Katowice 2025 |
| event_tier | STRING | 赛事级别 | S / A / B | S |
| stage | STRING | 阶段 | group / swiss / playoff / grand_final / unknown | playoff |
| region | STRING | 细赛区，按 team1 归属 | EU / NA / SA / CN / CIS / APAC / AS / AM / UNK | EU |
| area | STRING | 粗赛区，只在 DWD 及之后出现 | EU / AM / AS / UNK | EU |
| team1_name | STRING | 战队 1 | 非空 | Natus Vincere |
| team2_name | STRING | 战队 2 | 非空 | FaZe Clan |
| team1_score | INT | 战队 1 回合分 | 0–50 | 13 |
| team2_score | INT | 战队 2 回合分 | 0–50 | 7 |
| winner | STRING | 胜者，必须是两队之一 | 队名 | Natus Vincere |
| map_name | STRING | 地图 | Mirage 等；没有地图时为 Series | Mirage |
| map_no | INT | 系列赛中的第几张图 | >= 1 | 1 |
| best_of | INT | 赛制 | 1 / 3 / 5 | 3 |
| start_time | STRING | 开赛时间 | yyyy-MM-dd HH:mm:ss | 2025-01-18 18:00:00 |
| duration_min | INT | 时长，分钟 | 0–240 | 48 |
| viewers | INT | 该图峰值观众 | 0–5000000 | 186000 |
| stars | INT | 关注星级 | 0–5 | 5 |
| source | STRING | 来源编码 | 见上表 | sample_public |
| source_url | STRING | 来源页或本地生成标记 | URL | https://www.hltv.org/results |
| dt | STRING | 分区，开赛日期 | yyyy-MM-dd | 2025-01-18 |

`area` 跟前端筛选对齐：EU 与 CIS 归欧洲，NA / SA / AM 归美洲，CN / APAC / AS 归亚洲。细赛区仍留在 `region`，供分布和下钻。

## 战队 `data/sample/teams.csv`

| 字段 | 类型 | 含义 | 示例 |
| --- | --- | --- | --- |
| team_id | STRING | 战队 ID | t01 |
| team_name | STRING | 队名，与比赛表一致 | Natus Vincere |
| region | STRING | 细赛区 | EU |
| country | STRING | 俱乐部主要地区 | Ukraine |
| world_rank | INT | 教学排序，不是官方当日排名 | 1 |
| coach | STRING | 教练，未知留空 | |
| founded_year | INT | 公开资料中的成立年，近似值 | 2009 |
| status | STRING | active / inactive | active |

## 选手 `data/sample/players.csv`

| 字段 | 类型 | 含义 | 示例 |
| --- | --- | --- | --- |
| player_id | STRING | 选手 ID | p001 |
| nickname | STRING | 公开 ID | ZywOo |
| team_name | STRING | 教学快照所属战队 | Team Vitality |
| country | STRING | 公开国籍或地区 | France |
| role | STRING | AWPer / Rifler / IGL / Entry / Support / Lurker | AWPer |
| rating | DECIMAL | 教学示意，不是官方 Rating 快照 | 1.28 |
| kd_ratio | DECIMAL | 教学示意的击杀死亡比 | 1.30 |
| maps_played | INT | 教学示意的样本场次 | 92 |

阵容会随转会变化，这份名册只保证昵称是公开选手名。

## 实时事件

`streaming/producer.py` 每行一个 JSON：`match_id`、`series_id`、`event_time`、`region`、`area`、`team1_name`、`team2_name`、`map_name`、`viewers`、`stars`、`event_type`。`event_type` 取 `viewer_tick`、`round_end`、`map_start`。`event_time` 是事件时间。

## 指标口径

离线指标的公式、分母和过滤条件见 `spark-jobs/metrics_dict.md`。`data/metrics_口径.md` 只做索引。
