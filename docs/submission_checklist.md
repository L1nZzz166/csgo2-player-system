# 提交前检查清单（对照考核试题表 4、表 5、表 7、表 8、表 9）

> 用法：逐项勾选。`[x]` 表示仓库内已有材料；`[ ]` 表示需要本人在集群 / 云服务器 / 录屏后补齐。

## 一、五类提交材料

| # | 材料 | 存放位置 | 状态 |
| --- | --- | --- | --- |
| 1 | 项目源码包（zip） | 根目录各层；`python tools/package_submission.py --student-id 24510206030229 --name 林志杰` 生成 | [x] 已生成 `submit/24510206030229-林志杰-source.zip` |
| 2 | 数据集与建库脚本 | `data/raw`（36MB）、`data/sample`、`warehouse/hive_ddl.sql`、`warehouse/clean_rules.md`、`data/qc_report.md` | [x] 已有；[ ] 集群重跑后补 `count(*)` 截图 |
| 3 | 技术文档 | `docs/技术文档-CS：GO2玩家系统.docx` | [x] 成稿，六部分约 8000 汉字；[x] 封面已填 2024级云计算应用02班 / 林志杰 / 24510206030229；[ ] 6.4 节本人总结与 AI 心得（待本人填写） |
| 4 | 汇报文件 | `submit/24510206030229-林志杰-汇报.pptx`（13 页学术风 PPT，封面含班级 / 姓名 / 学号 / 日期与公网二维码；源文件与 DESIGN 在 `ppt/csgo2-player-deck/`；旧 `slides/slides.html` 仅存档） | [x] 成稿（2026-12-31）：按表 5 顺序 7 个章节，含三张 H5 实拍、优化前后对比与 explain 摘录 |
| 5 | 演示视频 | `docs/demo_video_script.md` 提供 3–5 分钟分镜与讲解词 | [ ] 本人录制 mp4（≤200MB），命名 `学号-姓名` |

统一命名规则：学号-姓名。压缩包超过 200MB 时，把数据集或视频上传网盘，将链接与提取码写入 README 说明文件，压缩包内保留说明文件。

## 二、阶段与七层要求自查

| 考核要求 | 项目证据 | 状态 |
| --- | --- | --- |
| L1 两个独立来源、分页/重试≥3/断点续传/去重/异常日志 | `crawler/spiders/hltv_matches.py`、`open_dataset.py`、`crawler/logs/crawl_2026-12-17.log`、`crawler/state/`、`data/dicts/data_dictionary.md` | [x] |
| L1 原始数据按 `raw/dt=YYYY-MM-DD/来源` 留存 | `data/raw/` 762 个文件（715 日分区 bulk CSV + 23 个种子 JSON） | [x] |
| L1 规模 ≥20 万行、时间跨度 ≥12 个月 | 200,000 行；2025-01 至 2026-12 共 24 个月 | [x] |
| L1 数据来源说明（公开数据集名称/发布方/许可/地址/字段） | `data/dicts/data_dictionary.md`、`README.md`、技术文档 1.2/4.1 节 | [x] |
| L2 HDFS + Hive ODS/DWD/DWS/ADS ≥4 表、≥1 分区表、内外表各 ≥1、1 视图、ORC/Parquet | `warehouse/hive_ddl.sql`（6 对象）、`warehouse/lineage.md` | [x] |
| L2 清洗规则 ≥6 条且有前后行数对比 | `warehouse/clean_rules.md` R1–R8；`data/qc_report.md`（200,000 → 198,992 → 198,013） | [x] |
| L3 PySpark 作业 ≥3 个、指标 ≥8 个、窗口函数/UDF/缓存或广播/执行计划/优化对比 | `spark-jobs/clean_dwd.py`、`agg_ads.py`、`export_mysql.py`；`metrics_dict.md`；`optimize_notes.md`（1.437s → 0.320s，BroadcastHashJoin） | [x] 本地实测；[ ] 集群 YARN 复跑补 Application ID 与截图 |
| L4 流式 1 个作业、Socket/Kafka 源、≥2 窗口、checkpoint、watermark、update/append、≥5 条/秒、≥10 分钟 | `streaming/stream_socket.py`、`producer.py`、`README.md`（1m 赛区 update、5m 地图 append、2m 水位、10s trigger） | [x] 代码与文件流验证；[ ] 集群连续 10 分钟运行并截 Streaming 进度图 |
| L5 ≥5 REST 接口、统一响应体、≥4 错误码、分页 20/100、参数校验与全局异常 | `backend/` 39 个接口；`docs/api.md`；`manage.py test apps.core` 47 项通过 | [x] |
| L5 写入/审核接口 | `POST /api/matches/review/`，`X-Admin-Token` 权限校验 | [x] |
| L6 ≥5 ECharts 图表、数据来自接口、≥1 联动、1 个 30 秒刷新、三态处理 | `frontend/`（6 图，扇区联动，30s 定时器，StateBlock）；`docs/chart_list.md` | [x] |
| L7 Uniapp ≥3 页面且 H5 可运行、检索列表、AI 推荐、加载/空/错误态、375px | `uniapp/` 底部六 Tab（发现/赛事/武器/社区/数据总览/我的）+ 详情/地图/战队/选手/武器库/武器详情/探员库/探员详情/搜索/推荐等页面；赛事中心改为点击式赛程时间轴（顶部日期条按自然日期正序排列，点哪天只显示当天比赛，赛程数据改为真实赛程 `GET /api/schedule/`（HLTV / 虎扑快照，见 `docs/screenshots/cloud_schedule_today.png`、`cloud_schedule_yesterday.png`、`cloud_schedule_tomorrow.png`、`cloud_schedule_events.png`、`cloud_schedule_detail.png`）；`api/request.js` 调用 `POST /api/search/recommend/` 与 `/api/weapons/`、`/api/agents/`；`npm run build:h5` 通过；移动端 390px 截图见 `docs/screenshots/app/`（含 `weapons_top.png`、`weapon_ak_top.png`、`weapon_ak_skins.png`、`weapons_agents_all.png`、`weapons_agents_t.png`、`weapons_agents_ct.png`、`agent_t.png`）；社区 v1.21.0 起改为后端持久化（`GET/POST /api/community/posts/`、评论、点赞共 4 个接口，跨设备可见留言，双设备实测截图 `docs/screenshots/cloud_community_*.png`）；武器库 v1.22.0 新增匕首（55 把武器含 20 把匕首、2152 款皮肤带参考估价）与「自定义」橱窗（搭配探员 + 主武器 / 副武器 / 匕首皮肤，`GET /api/weapons/options/`，截图 `docs/screenshots/cloud_weapons_*.png`、`cloud_weapon_karambit.png`、`cloud_loadout_*.png`）；v1.23.0 按 HLTV / Liquipedia 现役名单核对 36 支战队阵容（30 队 143 现役 + 21 替补，6 家无现役阵容俱乐部标注说明，164 人），战队页区分现役 / 替补并有无阵容空状态，截图 `docs/screenshots/cloud_team_falcons.png`、`cloud_team_navi.png`、`cloud_team_col.png`、`cloud_manager_teams.png`；v1.24.0 新增 BP 模拟器（`GET /api/bp/?team1=&team2=&fmt=bo3`，8 图池 BO1/BO3/BO5 禁用选用推演 + 系列赛比分分布，截图 `docs/screenshots/cloud_bp_*.png`）与实时大屏（`GET /api/live/`，每 5 秒刷新，直播场次 / 演示热度曲线 / 社区动态 / 七层数据链路快照，截图 `docs/screenshots/cloud_live_*.png`、`cloud_home_shortcuts.png`）；v1.25.0 新增「我的战绩」（`GET /api/mystats/official/` 官匹个人数据面板 + `GET /api/mystats/avatar/` 头像代理，`uniapp/pages/mystats/mystats.vue`，截图 `docs/screenshots/cloud_mystats_*.png`；完美平台 / 5EPlay 个人战绩需各自客户端登录态，页面如实说明接入状态）；v1.26.0 全站界面重做（Broadcast Ink 墨黑 / 转播橙设计系统、去发光渐变与胶囊、页面切换与级联动效）并新增跨功能联动（`RelatedBar`：战队 / 选手 / 比赛 / 武器 / 我的战绩直达 BP 模拟、胜负预测、地图点位，BP 与预测互带对阵跳转，截图 `docs/screenshots/cloud_ui_*.png`）；v1.30.0 地图页改为上方 8 图卡片 + 下方大体图 5 点位标注 + 选手操作锦集复盘动效（`docs/screenshots/cloud_map_*.png`）；v1.31.0 每条点位锦集挂载 B 站真实实战高光视频（40 条互不相同，点地图点位 / 锦集条目直接页内播放，`docs/screenshots/cloud_v131_*.png`）；v1.32.0 点位道具页 40 个点位全覆盖挂载 B 站道具教学视频（87 条 / 84 唯一 bvid，点位卡「道具教学视频」列表 + 道具行「看教学」按 烟 / 闪 / 火 / 雷 / 综合 匹配，页内 B 站播放器，`docs/screenshots/cloud_v132_*.png`）；v1.33.0 赛事中心时间轴扩展为近半年 106 场比赛（7 场真实赛程快照 + 99 场站内赛事库，月份 + 比赛日两级选择，`docs/screenshots/cloud_v133_matches_*.png`），战队详情新增「近期比赛」区块（近半年胜 / 负与胜率 + 逐场对手 / 比分 / 观看入口，点击进入比赛详情页通过 B 站观看，`docs/screenshots/cloud_v133_team_*.png`） | [x] |
| L7 云服务器部署、公网可访问、启停脚本、README 含环境/命令/账号/端口、安全组、≥5 次版本记录 | 已部署腾讯云 2C2G（云端仅上传移动端 H5 + 后端）：**http://62.234.141.102/**（根路径直达 H5） / **/h5/**（兼容旧入口） / **/api/**（39 接口）；`deploy/cloud/`（Nginx + systemd + env 模板 + 复现说明）；`CHANGELOG.md` 版本记录（v1.0.0–v1.34.0）；`deploy/start-all.sh`、`stop-all.sh`、`architecture.md`、`env.example` | [x] 已上云，公网实测各项 200，截图 `docs/screenshots/cloud_root_h5*.png` |

## 三、加分项自查（每项 1 分，累计不超过 5 分，计入项目成果）

| 加分项 | 项目现状 | 待补 |
| --- | --- | --- |
| 项目已部署且公网可访问 | 腾讯云 CVM 62.234.141.102（2C2G）：云端仅托管移动端 H5，`http://62.234.141.102/` 根路径直达、`/h5/` 兼容、`/api/` 39 接口均公网可达，`deploy/cloud/README.md` 记录部署与验证 | [x] |
| 关键接口有自动化测试 | Django 47 项测试通过（覆盖参数、权限、异常、AI 推荐、武器库（含匕首与皮肤估价 / 自定义橱窗选项接口）、探员、比赛状态自动推进、真实赛程接口、社区落库与跨设备留言、BP 模拟与实时大屏、我的战绩（SteamID 解析 / 官匹统计折算 / 缓存 / 头像代理白名单））； | [x] |
| Spark 作业有可验证的性能优化（附火焰图或执行计划对比） | `optimize_notes.md` 有前后耗时与 explain 摘录 | [x] 本地；[ ] 可补集群执行计划截图 |
| 流式作业连续稳定运行 ≥30 分钟且延迟数据完整 | 代码支持 `--seconds 1800`，延迟说明见 `streaming/README.md` | [ ] 集群运行并保存进度截图与延迟统计 |
| 页面性能评分 ≥90 | 生产构建已完成（gzip 270KB / 35KB），可再优化分包 | [ ] Lighthouse 截图 |

## 四、预算分与低风险项自查（表 7、表 8）

| 风险点 | 现状与处理 |
| --- | --- |
| 数据来源不清 / 伪造 | 明确区分 hltv、open_dataset、bulk_expand；文档如实披露扩量数据统计特征局限 |
| 指标口径不清 | `spark-jobs/metrics_dict.md` 逐项写明含义、公式、字段、分母 |
| 硬编码密钥 / 绝对路径 | 密钥走环境变量 `deploy/env.example`；脚本用相对根目录解析 |
| 图表无编号 | 技术文档表 1-1 至表 5-4、图 3-1/3-2 均编号；报告图表有编号 |
| 技术文档字数不足 3000 | 正文约 8000 汉字（脚本统计 `[\u4e00-\u9fff]` ≥ 8000 量级），不含代码与截图 |
| 代码整段粘贴充字数 | 文档正文以设计、实施、验证叙述为主，仅保留少量可复现命令 |
| 引用未注明来源 | 文末“参考资料”列 7 条来源（考题、官方文档、数据站点、项目文档） |
| 学术规范（AI 使用说明） | 6.4 节保留本人填写区：工具、提示词、采纳/否决理由、人工修正、课程建议 |

## 五、现场答辩准备（表 9）

1. 现场可能抽查：提交一个 Spark 作业、查一张 Hive 表的分区、调一个接口看返回。
2. 必会口径：
   - `map_cnt` 一行 = 一张地图；`series_cnt` 用 `count(distinct series_id)`；
   - 胜率分母是该队地图场次；两队各记一行所以各队 map_cnt 之和约等于 DWD 行数 ×2；
   - TopN 用 `row_number`，BottomN 要求 `map_cnt >= --min-maps`；
   - 环比上月为 0 返回空；同比缺 12 个月前数据返回空；
   - 流式 1m 赛区窗口 update，5m 地图窗口 append，watermark 2 分钟；
   - 优化前后：1.437s → 0.320s，广播 event_tier + detail.cache + shuffle 8。
3. 能解释本地 `--format csv` 兜底的原因（Windows 无 winutils），以及集群仍用 Parquet/ORC。
