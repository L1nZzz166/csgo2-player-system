# 可视化图表清单

图表回答一个问题，数据来自接口。口径与 `spark-jobs/metrics_dict.md` 一致。前端筛选的赛区是 EU / AM / AS，对应明细里的 `area`。

| 编号 | 名称 | 回答的问题 | 接口 | 口径 | 交互 |
| --- | --- | --- | --- | --- | --- |
| 图 1 | 赛区占比 | 比赛集中在欧洲、美洲还是亚洲 | `GET /api/stats/region-dist/` | 后端按 EU/AM/AS 计数；离线口径是 area 的 map_cnt / 全部 map_cnt | 点击扇区把全站赛区筛成该 area，排行和趋势一起变 |
| 图 2 | 月度场次趋势 | 近 12 个月比赛是变多还是变少 | `GET /api/stats/trends/` | month_map_cnt，缺失月为 0；可同时返回 mom_rate、yoy_rate | 选择时间区间，横轴只保留区间内月份 |
| 图 3 | 地图使用次数 | 哪张地图被打得最多 | `GET /api/stats/map-dist/` | 按 map_name 计数，Series 表示没有地图名的系列赛总分 | 点击柱子进入该地图的比赛列表 |
| 图 4 | 战队积分榜 | 谁排在积分榜前面 | `GET /api/stats/team-ranking/` | 后端字段 ranking_points；离线榜的 points = win_cnt*3 + avg_viewers/1000 | 切换“胜场 / 胜率 / 积分”，可带 region |
| 图 5 | 观众分位数 | 一场图的观众典型水平和头部有多高 | 离线结果 `ads/distribution`，接口可挂在统计服务上 | percentile_approx(viewers, 0.25/0.5/0.75/0.9/0.99) | 切换赛区后重算该赛区的 p50 |
| 图 6 | 实时热度 | 最近几分钟有多少事件、观众是否抬头 | `GET /api/stats/realtime/` | 1 分钟窗口 event_cnt 与 avg_viewers；水位 2 分钟 | 每 30 秒自动刷新，图上标出最近窗口的结束时间 |

接口外层都是 `{code, message, data}`，成功码 0 或 200。列表类另有分页字段 `page`、`size`、`total`，默认 20，上限 100。

空数据、加载中和接口失败要分成三种状态，不能把失败画成零。
