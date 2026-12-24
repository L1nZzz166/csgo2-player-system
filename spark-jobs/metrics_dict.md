# 离线指标口径

统计对象默认是 DWD 的一张地图一行。`--dt` 有值时先做分区过滤。空的开赛时间不进聚合。

| 指标 | 类型 | 含义 | 公式 | 字段 | 过滤 / 分母 |
| --- | --- | --- | --- | --- | --- |
| map_cnt | 总量 | 地图场次 | `count(1)` | dwd_match_detail | 清洗后的全部明细 |
| series_cnt | 总量 | 系列赛场次 | `count(distinct series_id)` | series_id | 同一 BO3 的多张图只算一场系列赛 |
| total_duration_min | 总量 | 总时长 | `sum(duration_min)` | duration_min | 已换算成分钟 |
| viewer_exposure | 总量 | 观看人次暴露 | `sum(viewers)` | viewers | 各图峰值相加，不是去重观众 |
| area_ratio / region_ratio | 结构 | 赛区占比 | `赛区 map_cnt / 全部 map_cnt` | area, region | 分母是当前过滤条件下的地图场次 |
| map_ratio | 结构 | 地图占比 | `地图 map_cnt / 全部 map_cnt` | map_name | 同上 |
| month_map_cnt | 趋势 | 按月场次 | 按自然月 `count(1)` | start_time | 缺失月份补 0 |
| mom_rate | 趋势 | 环比 | `(本月 - 上月) / 上月` | month_map_cnt | 上月为 0 时结果为空，不除零 |
| yoy_rate | 趋势 | 同比 | `(本月 - 12 个月前) / 12 个月前` | month_map_cnt | 没有 12 个月前的数据时为空 |
| topn / bottomn | 排名 | 胜场榜和低胜率榜 | `row_number`，Top 按胜场、胜率；Bottom 按胜率升序 | team_name, win_cnt, win_rate | Bottom 要求 `map_cnt >= --min-maps`，默认 1，全量建议 10 |
| viewer_percentiles | 分布 | 观众分位数 | `percentile_approx(viewers, array(0.25,0.5,0.75,0.9,0.99), 100)` | viewers | 空观众不参与 |
| duration_percentiles | 分布 | 时长分位数 | `percentile_approx(duration_min, array(0.25,0.5,0.75,0.9), 100)` | duration_min | 单位已是分钟 |
| map_win_rate | 转化 | 某队在某地图的胜率 | `wins / maps` | team_name, map_name, winner | 分母是该队在该地图的对局数，不是全部比赛 |
| viewer_duration_corr | 关联 | 观众与时长的相关系数 | `corr(viewers, duration_min)` | viewers, duration_min | 两边都非空的行 |
| stars_viewer_corr | 关联 | 星级与观众的相关系数 | `corr(stars, viewers)` | stars, viewers | 同上 |
| retention_rate | 留存 | 战队次月留存 | `本月仍活跃的上月战队数 / 上月活跃战队数` | team_name, start_time | 分母是上月有比赛的战队数；自连接 |
| avg_days_to_next | 复赛间隔 | 同一战队相邻两场相隔天数 | `avg(datediff(lead(start_ts), start_ts))` | team_name, start_time | 窗口 `partition by team_name order by start_ts`；最后一场没有间隔 |
| excitement_avg | UDF | 热度均值 | `avg(excitement_score(viewers, stars, duration_min, abs(score_diff)))` | 四个入参 | 分差 3 以内乘 1.25，时长不少于 50 分钟乘 1.1，观众取 log1p |
| points | 展示分 | 排行接口用的积分 | `win_cnt * 3 + avg_viewers / 1000` | win_cnt, avg_viewers | 只用于排序展示，不是官方积分 |
| win_rate | 榜单 | 战队总胜率 | `win_cnt / map_cnt` | winner | 分母是该队打过的地图数；一场比赛两队各算一行 |

广播 join 用的是三行赛事级别权重（S=3, A=2, B=1），只参与 `weighted_viewer_exposure = sum(viewers * tier_w)`，不改变胜率分母。

实时指标不在本表：1 分钟窗口的 `event_cnt`、`avg_viewers` 按赛区，5 分钟窗口的 `event_cnt`、`peak_viewers` 按地图。迟到超过 2 分钟的事件不改写已关闭窗口。
