# 表血缘

```mermaid
flowchart LR
  landing["stg_match_csv 外表 TEXT"] --> ods["ods_match_raw 外表 ORC"]
  raw["data/raw CSV/JSON"] --> landing
  ods --> dwd["dwd_match_detail 内表 Parquet 分区 dt"]
  dwd --> dws["dws_team_day 内表 ORC 分区 dt"]
  dwd --> view["view_match_live"]
  dwd --> ads["ads_team_ranking 内表 ORC"]
  dws --> ads
  ads --> mysql["MySQL ads_team_ranking"]
  mysql --> api["Django /api"]
```

Spark 路径与 Hive SQL 并行，规则相同：`clean_dwd.py` 写 DWD，`agg_ads.py` 写 DWS 和 ADS，`export_mysql.py` 把榜单导出。`--save-hive` 时后两个作业直接覆盖 Hive 表。

## 粒度与主键

| 表 | 层 | 粒度 | 主键 | 存储 |
| --- | --- | --- | --- | --- |
| stg_match_csv | 落地 | CSV 一行 | match_id | 外表 TEXT |
| ods_match_raw | ODS | 与落地相同，未清洗 | match_id | 外表 ORC |
| dwd_match_detail | DWD | 一张地图 | match_id | 内表 Parquet，分区 dt |
| dws_team_day | DWS | 一个战队一天 | team_name + dt | 内表 ORC，分区 dt |
| ads_team_ranking | ADS | 一个战队一条当前榜 | team_name | 内表 ORC |
| view_match_live | 视图 | 高关注比赛 | match_id | 视图，过滤 stars>=4 或 viewers>=50000 |

DWS 由 DWD 拆开：一场比赛给两队各记一行，再按战队和日期求和。所以 `map_cnt` 是地图场次，不是系列赛场次。系列赛场次在 ADS 的 `series_cnt` 里，用 `count(distinct series_id)`。

`view_match_live` 给直播看板用，读的是已经清洗的明细，不直接扫 ODS。
