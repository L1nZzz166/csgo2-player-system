# CS：GO2玩家系统

围绕 CS 职业赛事的单张地图明细，打通采集、Hive 数仓、Spark 离线、Structured Streaming、Django 接口、Vue3 可视化和 Uniapp H5。业务对象是比赛，不是笼统的“大数据分析”。

> 当前版本 **v1.34.0**：全站品牌统一为「CS：GO2玩家系统」（面向 CS2 玩家的一站式系统：赛事观赛、玩家战绩、武器探员、社区与内置小游戏，底层仍为七层数据链路与 39 个接口）。

## 环境版本

| 组件 | 版本 |
| --- | --- |
| JDK | 8 或 11 |
| Hadoop | 3.3.x（HDFS + YARN） |
| Hive | 3.1.x，元数据用 MySQL |
| Spark | 3.5.x，Scala 2.12 |
| Python | 3.10 |
| Django | 4.x |
| Vue | 3 |
| Uniapp 页面 | Vue 3 风格 H5 |
| MySQL | 8.x |
| Node.js | 18 及以上 |

驱动端和集群上的 Python 都用 3.10。不要把 Spark 4 和 JDK 17 混在一起。单作业不超过 2 个 executor、每个 2g 内存和 2 核。

## 七层

| 层 | 目录 | 做什么 |
| --- | --- | --- |
| L1 采集 | `crawler/` | HLTV 结果页 + 公开数据源，分页、重试、断点、去重，落到 `data/raw/dt=日期/来源/` |
| L2 数仓 | `warehouse/` | 库 `csgo_dw`，ODS / DWD / DWS / ADS、分区表、内外表、视图 |
| L3 离线 | `spark-jobs/` | 清洗、13 类 / 20 余项指标、导出 CSV 或 MySQL |
| L4 实时 | `streaming/` | 事件时间、2 分钟水位、两个窗口、checkpoint |
| L5 接口 | `backend/` | Django，39 个 REST 接口，统一 `{code, message, data}`，AI 推荐支持大模型与规则兜底 |
| L6 可视化 | `frontend/` | Vue3 + ECharts，端口 5173 |
| L7 移动端与部署 | `uniapp/`、`deploy/` | H5 六 Tab 应用（发现 / 赛事 / 武器 / 社区 / 数据总览 / 我的）；Nginx 与启停脚本 |

血缘图在 `warehouse/lineage.md`，部署图在 `deploy/architecture.md`。

## 公网访问（已部署到腾讯云 2C2G，仅移动端 H5）

| 入口 | 地址 |
| --- | --- |
| 移动端 H5（六 Tab 应用） | **http://62.234.141.102/**（根路径直达；http://62.234.141.102/h5/ 为兼容旧入口） |
| REST API（39 个接口） | http://62.234.141.102/api/ |
| 观赛 Web（Vue3） | 仅在本地 VMware 集群 http://192.168.29.10/ 提供，不上传云服务器 |

- 服务器：腾讯云 CVM，Ubuntu 26.04，2 vCPU / 2 GB 内存 + 2 GB swap，只开放 22 与 80 端口；云端只部署移动端 H5 与后端接口：Nginx 单端口 80 以 `/var/www/csgo-arena/h5`（`base=/`）为根托管 H5，`/media/` 托管本地素材（38 MB），`/api/` 反代到 `gunicorn 127.0.0.1:8001`（Django 4.2.16 + DRF 3.15.2，systemd 服务 `csgo-arena.service`，2 workers × 2 threads）；桌面 Web 构建产物已从云端移除。
- 目录：`/opt/csgo-arena/backend`（代码 + `db.sqlite3`）、`/var/www/csgo-arena/{h5,media}`、`/etc/csgo-arena/api.env`、`/etc/nginx/conf.d/csgo-arena.conf`；MySQL 保留 `csgo_data.ads_team_ranking`（36 行，由集群 Spark `export_mysql.py` 导出）。
- 离线数仓与桌面 Web 仍跑在本地 VMware 三节点集群（HDFS / Hive / YARN / Spark / Streaming）；云服务器只承担移动端在线展示层，运行库与素材从集群侧同步。
- 云端配置模板、完整复现步骤、上线实测结果与踩坑记录见 [`deploy/cloud/README.md`](deploy/cloud/README.md)；公网移动端截图见 `docs/screenshots/cloud_root_h5.png`、`cloud_root_h5_agents.png`、`cloud_root_h5_player.png`、`cloud_root_h5_weapon_ak.png`；真实赛程截图见 `cloud_schedule_today.png`（今天 12-18）、`cloud_schedule_yesterday.png`（昨天 12-17）、`cloud_schedule_tomorrow.png`（明天 12-19）、`cloud_schedule_events.png`、`cloud_schedule_detail.png`；比赛详情选手战绩对比（带头像）与 B 站直播跳转见 `cloud_detail_cw_screen.png`、`cloud_detail_cw_full.png`、`cloud_detail_fc_full.png`、`cloud_detail_fc_ancient.png`、`cloud_detail_bo5_full.png`、`cloud_detail_upcoming_full.png`；v1.20.0 三个新功能见 `cloud_home_shortcuts.png`、`cloud_predict_main.png`、`cloud_predict_factors.png`、`cloud_mapspots_main.png`、`cloud_mapspots_inferno.png`、`cloud_manager_entry.png`、`cloud_manager_roster.png`、`cloud_manager_market.png`、`cloud_manager_league.png`、`cloud_manager_tactics.png`、`cloud_manager_result.png`、`cloud_manager_season.png`；v1.21.0 社区落库与跨设备留言同步（双设备实测）见 `cloud_community_initial.png`、`cloud_community_posted.png`、`cloud_community_commented.png`、`cloud_community_device_b.png`、`cloud_community_device_b_reply.png`；v1.22.0 匕首与自定义橱窗见 `cloud_weapons_main.png`、`cloud_weapons_knives.png`、`cloud_weapon_karambit.png`、`cloud_loadout_main.png`、`cloud_loadout_sheet.png`、`cloud_loadout_changed.png`、`cloud_loadout_agent.png`、`cloud_loadout_agent_changed.png`、`cloud_loadout_random.png`、`cloud_loadout_reloaded.png`；v1.23.0 现役名单核对见 `cloud_team_falcons.png`、`cloud_team_navi.png`、`cloud_team_col.png`、`cloud_manager_teams.png`、`cloud_manager_vitality.png`、`cloud_players_tab.png`、`cloud_teams_rank.png`、`cloud_matches_teams.png`；v1.24.0 BP 模拟器与实时大屏见 `cloud_bp_main.png`、`cloud_bp_verdict.png`、`cloud_bp_board.png`、`cloud_bp_steps.png`、`cloud_bp_played.png`、`cloud_bp_pool.png`、`cloud_bp_method.png`、`cloud_bp_bo5.png`、`cloud_bp_after_pick.png`、`cloud_live_main.png`、`cloud_live_heat.png`、`cloud_live_feed.png`、`cloud_live_pipeline.png`、`cloud_live_stream.png`、`cloud_live_paused_resumed.png`、`cloud_home_shortcuts.png`。
- 部署前服务器上原有另一套课程项目，已完整备份到 `/opt/backup-20261218/`（含 `old-csgo-site-20261218.tar.gz`、`csgo_dw-20261218.sql` 与一键恢复脚本 `restore-old-csgo.sh`），旧库 `csgo_dw` 未改动。
- 幻灯片封面二维码已指向公网地址 `http://62.234.141.102/`（打开即移动端 H5；`python slides/make_qr.py --url "http://62.234.141.102/"`）。

## 本机运行版（不依赖云端，双击即用）

不想连公网服务器时，双击 `local_app/start.bat`（或在该目录执行 `..\backend\.venv\Scripts\python.exe server.py`）即可在本机跑起整套系统：
启动器会拉起只监听 `127.0.0.1` 的 Django 后端，把已构建的 `uniapp/dist` 页面、`frontend/public/media` 素材与 `/api/` 反向代理统一挂到 **http://127.0.0.1:8686/**，页面所有请求只发往本机。

- 数据：读取本机 `backend/db.sqlite3`，文件缺失时首次启动会自动 `migrate` + `seed_data`
- 端口：后端从 8000 起、页面从 8686 起自动挑选空闲端口；关闭启动窗口或 `Ctrl+C` 会同时停掉后端
- 更新页面：重新 `cd uniapp && npm run build:h5` 后重启本机版即可；详细说明见 `local_app/README.md`

## 数据从哪来

1. `crawler/spiders/hltv_matches.py` 请求 `https://www.hltv.org/results`。间隔至少 1 秒，失败重试 3 次，先看 robots.txt。页面解析不到、被拦截或不允许抓取时，使用 `crawler/seeds/hltv_public_seed.json`，日志会写明原因。
2. `crawler/spiders/open_dataset.py` 是第二来源。`crawler/config.yaml` 里填了 `download_url` 就下载 CSV/JSON；否则使用 Liquipedia 公开页整理的 `crawler/seeds/liquipedia_open_seed.json`。两份种子的对阵不一样。
3. `data/sample/` 是 36 场比赛、36 支战队、40 名选手的字段样例，用来对接口和清洗。
4. `python data/generate_bulk.py --rows 200000` 按这些战队、地图和赛事名称生成 2025-01 到 2026-12 的明细，`source=bulk_expand`。它用来满足规模和时间跨度，不把生成结果说成逐条爬下来的页面。

字段说明在 `data/dicts/data_dictionary.md`。选手评分和战队排名是教学示意，不是某一天的官方榜。

真实视觉素材：8 张 CS2 现役地图的官方图标与雷达俯视图（`/media/maps/`），36 支战队的真实队标（`/media/teams/*.webp`），36 支战队在队选手真实照片（`/media/players/*.webp` 共 274 张，其中当前 143 名现役 + 21 名替补共 164 人一一对应，其余为历史选手头像），CS2 武器库 35 把枪械 + 20 把匕首的图标与 2152 款皮肤图片（`/media/weapons/`，数据来自 `ByMykel/CSGO-API` 中文数据 + GameGrids 数值，含皮肤参考估价），以及 63 位探员头像（`/media/agents/`，T 阵营 34 / CT 阵营 29，来自 `ByMykel/CSGO-API` 中文探员数据），全部随项目本地存放，来源与对应关系见 [`docs/media_sources.md`](docs/media_sources.md)。网页端导航新增「地图」页（`/maps`），比赛卡片、首页、数据分析、战队排行、战队详情与 Uniapp 页面均展示对应地图图标/雷达图、真实队标与真实选手头像；移动端新增「武器」Tab（含武器 / 探员 / 自定义三种模式）与武器库 / 武器详情 / 探员详情页。

战队阵容（v1.23.0）：36 支战队的现役与替补名单已按 2026-12-19 HLTV 战队页（STARTER / BENCHED）与 Liquipedia 战队页（Active / Inactive、真实姓名、国籍、指挥）交叉核对后重建——30 支有现役阵容的战队共 **143 名现役 + 21 名替补**（例如 Falcons 现役为 NiKo / TeSeS / m0NESY，karrigan 与 kyousuke 为替补；NaVi 现役为 b1t / Aleksib / iM / w0nderful / makazze；MOUZ 为 torzsi / xertioN / Spinx / xelex / PR；G2 为 huNter- / HeavyGod / MATYS / NertZ / r1nkle）；**3DMAX、ENCE、COL、C9、ATOX、Passion UA** 六家俱乐部当前暂无现役 CS2 阵容（HLTV 名单表为空、Liquipedia 仅剩 Former / Inactive），页面保留排名并显示「暂无现役阵容」说明，不再挂过时名单；原 188 人中的过时阵容与 4 名已退役 / 已加盟他队的「自由人」一并移除。核对脚本与新增头像生成见 `tools/build_roster_avatars.py`，头像来源补充进 [`docs/media_sources.md`](docs/media_sources.md)。

数据质检已在 200,000 行上实跑并记录在 `data/qc_report.md`：清洗后保留 198,013 行（去重删 1,008 行、必需字段过滤删 979 行），覆盖 2025-01 至 2026-12 共 24 个月、36 支战队、8 张地图；随机抽 10 条与源文件核对一致。离线指标结果在 `data/warehouse/ads_full/`，优化前后耗时见 `spark-jobs/optimize_notes.md`（groupBy 1.437s → 0.320s）。

## 演示账号

账号与数据库口令不再写入仓库：部署时复制 `deploy/env.example` 为 `.env`（或写入服务器环境变量文件），把其中占位符替换为自行生成的强随机口令后再启动。管理员 / 访客用户名见 `DJANGO_SUPERUSER` / `DJANGO_GUEST_USER`，口令分别由 `DJANGO_SUPERUSER_PASSWORD` / `DJANGO_GUEST_PASSWORD` 注入；MySQL 仅监听本机 3306，口令由 `MYSQL_PASSWORD` 注入。

## 端口

| 服务 | 端口 |
| --- | --- |
| Nginx | 80 |
| Vue3 | 5173 |
| Uniapp H5 | 5174 |
| Django | 8000 |
| MySQL | 3306，不对公网 |
| HDFS RPC / 页面 | 9000 / 9870 |
| YARN | 8088 |
| Hive Metastore | 9083 |
| 流式 socket | 9999，仅本机 |

## 启动

在项目根目录执行。集群上这三条就够把环境和一条离线作业拉起来：

```bash
bash deploy/start-all.sh
hive -f warehouse/hive_ddl.sql
spark-submit --master yarn --deploy-mode client --num-executors 2 --executor-memory 2g --executor-cores 2 spark-jobs/clean_dwd.py --input hdfs:///user/csgo/landing/match --output hdfs:///user/csgo/dwd --dt 2026-11-01
```

停服务：`bash deploy/stop-all.sh`。Windows 本机没有 Hadoop 时用 `powershell -File deploy/start-all.ps1`，它只拉起已经存在的后端、Vue 和 H5。

建完库后灌清洗和汇总：

```bash
hive -f warehouse/etl_ods_to_dwd.sql
spark-submit --master yarn --deploy-mode client --num-executors 2 --executor-memory 2g --executor-cores 2 spark-jobs/agg_ads.py --input hdfs:///user/csgo/dwd --output hdfs:///user/csgo/ads --save-hive --explain
```

依赖：

```bash
pip install -r crawler/requirements.txt
pip install -r spark-jobs/requirements.txt
```

前端和 H5 各自 `npm install`。H5 开发命令是 `npm run dev:h5`，地址 `http://127.0.0.1:5174`。

## 三节点 VM 集群（方式一，已搭好）

Windows 主机 VMware Workstation 里已搭好一主二从：`csgo-master 192.168.29.10`（5 GB）、`csgo-slave1 192.168.29.11`、`csgo-slave2 192.168.29.12`（各 3.5 GB），Ubuntu 22.04 + Hadoop 3.3.6 + Hive 3.1.3 + Spark 3.5.3 + MySQL 8 + Nginx + Django(gunicorn)。

| 入口 | 地址 |
| --- | --- |
| Web（Vue3） | http://192.168.29.10/ |
| 移动端 H5 | http://192.168.29.10/h5/ |
| REST API | http://192.168.29.10/api/ |
| HDFS UI / YARN UI | http://192.168.29.10:9870 / http://192.168.29.10:8088 |

- 登录：`ssh csgo@192.168.29.10`，系统账号、SSH 与 MySQL 口令均为搭建时自行设置，不写入仓库（见 `deploy/vm-cluster/README.md`）。
- 虚拟机重启后在 master 执行 `/home/csgo/start-cluster.sh` 拉起全部服务，`/home/csgo/stop-cluster.sh` 停止。
- 完整部署记录、实测命令/输出与踩坑说明见 [`deploy/vm-cluster/README.md`](deploy/vm-cluster/README.md)；页面截图见 `docs/screenshots/`（含地图图池 `vm_maps.png`、选手照片 `vm_players.png`、详情 `vm_player_zywoo.png`、H5 旧版 `vm_h5_home.png`、`vm_h5_detail.png`）。
- 新版移动端应用截图在 `docs/screenshots/app/`：底部导航与发现页 `discover_top.png`、赛事 `matches_top.png`、赛事-战队 `matches_teams.png`、赛事-选手榜与数据图 `matches_players_top.png`、武器库 `weapons_top.png`（排序下拉 `weapons_sort.png`）、武器详情 `weapon_ak_top.png`（完整长图 `weapon_ak_tall.png`、数值区 `weapon_ak_mid.png`）、AK-47 皮肤网格 `weapon_ak_skins.png` 与皮肤弹层 `weapon_ak_sheet.png`、探员列表 `weapons_agents_all.png`（T 阵营 `weapons_agents_t.png`、CT 阵营 `weapons_agents_ct.png`、长图 `weapons_agents_tall.png`）、探员详情 `agent_t.png` / `agent_ct.png`（长图 `agent_t_tall.png`）、社区 `community_top.png`、数据总览 `data_top.png`、我的 `mine_top.png`，以及详情 `detail.png`、地图 `maps.png`、选手详情（七维雷达 + Rating 趋势）`player.png`、战队 `team.png`、战队排行 `teams.png`、推荐 `recommend.png`、搜索 `search.png`、发帖弹层 `community_composer.png`、个人资料弹层 `mine_profile.png`。
- H5 部署在 `/h5/` 子路径时用 `VITE_BASE=/h5/ npm run build:h5`（Git Bash 需加 `MSYS_NO_PATHCONV=1`）。

## 本机没有集群时怎么验

下面这些不需要 HDFS。`--help` 也不需要安装 PySpark。

```bash
python crawler/spiders/hltv_matches.py --self-test
python crawler/spiders/hltv_matches.py --offline
python crawler/spiders/open_dataset.py --self-test
python crawler/spiders/open_dataset.py --offline
python data/generate_bulk.py --rows 200000
python spark-jobs/clean_dwd.py --help
python spark-jobs/agg_ads.py --help
python spark-jobs/export_mysql.py --help
python streaming/producer.py --help
python streaming/stream_socket.py --help
```

装了 PySpark 之后，可以用样例把三条离线作业跑完。Windows 上若写 Parquet 提示缺少 winutils，加上 `--format csv`，只用于看清洗和指标是否算得出来；交给集群时不要加这个参数。

```bash
python spark-jobs/clean_dwd.py --input data/sample/matches.csv --output data/warehouse/dwd_match_detail --format csv --qc
python spark-jobs/agg_ads.py --input data/sample/matches.csv --output data/warehouse/ads --format csv
python spark-jobs/export_mysql.py --input data/warehouse/ads --output data/warehouse/export --dataset team_ranking
```

实时链路见 `streaming/README.md`。文件流两条命令就能看到 1 分钟窗口和 5 分钟窗口。

移动端：

```bash
cd uniapp
npm install
npm run dev:h5
```

移动端 H5 采用接近原生 App 的信息架构：顶部品牌栏 + 搜索框 + 赛事轮播、快捷入口，底部固定六个 Tab（发现 / 赛事 / 武器 / 社区 / 数据总览 / 我的）。

- **发现**：焦点赛事轮播、**4×2 共 8 个快捷入口**（全部赛事、地图图池、战队排行、明星选手、AI 推荐、胜负猜测、地图点位、电竞经理）、焦点对决、地图图池、明星选手、社区热议、积分榜领跑与 AI 推荐横幅。
- **赛事**：顶部四个子标签「比赛 / 战队 / 选手 / 赛事」。**赛程数据为真实赛程**（`GET /api/schedule/`，HLTV / 虎扑 CS2 赛程快照：2026-12-17 ~ 12-19 的 ESL 挑战者联赛 S52 亚太区总决赛与 ZOWIE 极限之地亚洲公开赛 2026，含 NEXVOID 0:2 TYLOO、Chinggis Warriors 0:1 TYLOO、FlyQuest 0:1 TYLOO、ex-Alter Ego 3:1 TYLOO、FlyQuest 2:0 Chinggis Warriors，以及 12-19 Lynn Vision vs 100RA、BC.Game vs 6yuBoJlbl；新出现的战队暂无本地队标，用缩写徽标兜底，TYLOO / Lynn Vision 用真实队标；状态随当前时间自动推进，不会滞后）。比赛为**点击式赛程时间轴**：顶部横向可滑动的日期条（星期、`MM-DD`、今天/明天/昨天、当日场次，直播日带红点；按自然日期正序排列：最早有比赛日 → 最晚有比赛日，过去的比赛排在当前之前），点哪个日期下方只显示当天比赛；进入页面默认选中直播日并自动把该日期滚到中间，右上角「直播日」按钮可一键跳回；比赛状态按开赛时间与赛制时长自动推进（未开始 → 进行中 → 已结束，过期的进行中/未开始比赛会自动收口为已结束并补全合法终局比分），不会停留在数据生成当天；**比赛详情**在比分下提供「去哔哩哔哩看直播」按钮（跳转 B 站 CSGO 官方赛事直播间 `https://live.bilibili.com/21622811`），并展示**选手战绩对比**：双方各 5 名选手（**带头像**，新接入真实赛程的 30 名选手补齐真实照片，仅 Bloody 暂无公开照片用姓名首字母徽标兜底）左右逐位对比击杀 / 死亡 / 助攻（有数据时）/ ADR / KAST，可切换「全场」与各张已打地图（逐图比分条、全队击杀/死亡/净胜汇总），未开赛场次展示双方首发阵容；战绩快照由 `tools/build_schedule_stats.py` 生成 `backend/apps/core/data/real_match_stats.json`；当日面板显示日期节点、直播中数量与场次，卡片按直播 → 未开始 → 已结束、开赛时刻升序排列，卡片内只留开赛时刻；筛选「全部 / 直播中 / 未开始 / 已结束」、赛区、指定赛事时自动重排日期条并选中有效日期。战队按赛区展示 36 支战队真实队标、排名与积分；选手提供 MVP / Rating / ADR / KPR 四种榜单（Top 20 排行榜 + 真实选手照片），并配 Top 10 横向数据图与位置分布环形图；赛事子页可按状态查看 25 项赛事并一键筛选该赛事比赛。
- **武器**：CS2 武器库、探员库与自定义橱窗（顶部「武器 55 / 探员 63 / 自定义」分段切换）。武器模式收录 **55 把武器**（35 把枪械 + **20 把匕首**）与 **2152 款皮肤**（ByMykel/CSGO-API 中文数据 + GameGrids 数值，匕首无购买价格与枪械数值），支持 8 个分类（步枪 / 狙击枪 / 冲锋枪 / 手枪 / 霰弹枪 / 机枪 / 装备 / 匕首）与「默认 / 价格 / 伤害 / 射速 / 使用率」排序：枪械每行对比价格、射速、爆头伤害与职业赛场使用率，匕首按人气顺序排在枪械之后并显示皮肤数、参考估价起 / 顶；点进武器详情可看主视觉、4 项核心数值（匕首为皮肤数 / 稀有度 / 估价区间 +「匕首档案」）、使用率环图 + Top6 条形榜（仅枪械）、6 项数值条与 6 项属性格、同类武器，往下是稀有度可筛选的皮肤双列网格与皮肤估价，点击皮肤弹出详情；全部皮肤带按稀有度 / 刀型 / 皮肤系列推算的**参考估价**（人民币，演示口径）。探员模式按 T / CT 阵营分为「全部 63 / T 阵营 34（恐怖分子）/ CT 阵营 29（反恐精英）」三张切换卡，可按稀有度（大师 / 非凡 / 卓越 / 高级）筛选，双列卡片展示探员立绘、阵营角标、组织与稀有度；探员详情展示阵营色主视觉、阵营说明（进攻方 / 防守方）、探员档案、中文背景故事与同阵营探员推荐。**自定义（v1.22.0）**：类似游戏个人橱窗——左侧探员立绘卡 + 右侧主武器 / 副武器 / 匕首三件武器与皮肤，下方统计已选皮肤、参考总价值、稀有度档位，并附当前配装清单；点探员卡或任意槽位弹出底部弹层挑选（探员可按 T / CT 筛选；槽位先选武器再选皮肤，支持按稀有度筛选或「保持原皮」），支持一键随机搭配与恢复默认，搭配自动保存到浏览器 `localStorage.csgo_loadout_v1`。
- **社区**：话题标签、社区热榜、分类筛选、图文动态流；支持发帖、点赞、评论、分享，帖子 / 评论 / 点赞自 v1.21.0 起全部存后端数据库（`GET/POST /api/community/posts/` 等 4 个接口），**换设备或浏览器打开同一网址也能看到同一份帖子与留言**；以随机设备标识区分「我的帖子 / 我的评论 / 已点赞」，无需登录，旧版 `localStorage` 里的帖子与评论首次进入新版会自动迁移到后端。
- **数据总览**：赛季全景统计、月度趋势 SVG 图表（场次 / 胜负切换）、战队积分榜、选手 MVP 榜、地图出场分布、赛区分布与 AI 推荐入口。
- **我的**：个人资料卡、关注战队多选与主队、浏览记录、我的帖子/点赞、接口 Base URL 设置与关于项目。
- 二级页面：比赛详情（比分、赛前胜率、地图雷达、选手 KDA/Rating 表）、地图图库、战队详情（真实队标 + 阵容 + 核心选手；v1.23.0 起「战队阵容」区分现役与替补标签，无现役阵容的俱乐部显示空状态与核对说明）、选手详情（火力 / 突破 / 补枪 / 开局 / 残局 / 狙击 / 道具七维能力雷达 + 七项属性条 + 近 12 场 Rating 趋势折线图 + 转会记录）、武器详情、探员详情、战队排行、搜索、AI 推荐。
- **胜负猜测**（v1.20.0）：任选两支战队，基于 375 场已结束比赛输出胜率对比条、预测 BO3 比分与置信度（较高 / 中等 / 势均力敌）、5 项胜率因子对比（历史胜率 35%、近 10 场状态 30%、阵容均评 20%、战队积分 15%、历史交手修正 10%~35%）、双方近 5 场战绩、历史交手明细、关键选手与模型解释；支持一键交换主客队与快速换对手。
- **地图点位**（v1.20.0）：8 张现役地图全部列出，每图 5 个可点击点位（共 40 个点位、114 条道具）按归一化坐标钉在雷达俯视图上；点红点或下方点位标签，即显示该点位的烟雾弹 / 闪光弹 / 燃烧弹 / 高爆手雷清单（含 T / CT 阵营与用法说明），并带地图类型图例。
- **电竞经理**（v1.20.0）：36 支战队任选执教（按排名给 955~2880 万启动资金，目标联赛前 4/6 名；v1.23.0 起只取现役选手，现役不足 5 人的 11 支队伍置灰不可执教），管理 5 名首发 + 最多 2 名替补；每轮 2 次特训点可用于单人特训（花预算涨 Rating，有概率突破）、休息恢复体力或团队合练（全员 +0.01）；转会市场按身价签约、出售按 70% 回收；4 种战术（均衡默认 / 快攻凶压 / 控图运营 / 狙击核心）改变攻防与位置加成；8 队 7 轮单循环联赛逐轮模拟 BO3（逐图比分 + 首发 K/D/A、ADR、评分与 MVP），实时积分榜、赛季总结（排名、奖金、董事会评价）与下赛季循环；进度保存在浏览器 `localStorage`，可随时重新执教。
- **BP 模拟器**（v1.24.0）：任选两队与 BO1 / BO3 / BO5，按 8 张现役地图的历史战绩推演禁用与选用（BO1 交替禁 7 张；BO3 禁 2 → 选 2 → 禁 2 → 主队再禁 1；BO5 禁 2 → 选 4 → 主队再禁 1，剩余 1 张决胜），每一步给出决策方、预测胜率与理由；输出系列赛胜率、最可能比分（如 2:1）与完整比分分布，附逐图胜率（含双方该图历史战绩）与全图池实力对比。模型：地图平滑胜率 60% + 整体平滑胜率 25% + 现役阵容均评 15%，Sigmoid 映射单图胜率；接口 `GET /api/bp/?team1=&team2=&fmt=bo3`。
- **实时大屏**（v1.24.0）：每 5 秒自动刷新（可暂停 / 立即刷新）的直播数据中心：实时时钟、直播场次（真实赛程 + 演示联赛合并，可点进详情）、今日场次统计、最近 1 分钟演示热度曲线（12 个 5 秒采样点）与赛区事件分布 / 地图峰值、实时动态流（社区帖子 / 评论、直播赛况、热度脉冲）以及七层数据链路快照（HDFS / Hive / Spark 批处理 / Structured Streaming 两窗口 `region_1m` update + `map_5m` append 各 65 批 / Django / H5 / 云端）；接口 `GET /api/live/`。
- **我的战绩**（v1.25.0）：在「我的」页点「我的战绩」，绑定 Steam（17 位 SteamID64 / 好友代码 / 个人资料链接，只存本机）后查看**官匹**数据面板：官匹分数（CS Rating）与生涯胜场、近 100 场 Rating / K/D / ADR / KAST / RWS / 胜率、多杀（三 / 四 / 五杀）、爆头率 / 首杀率 / AWP 击杀占比 / 闪光成功率、近 30 场 Rating 与官匹分数走势、常用地图（场次 / 胜率 / Rating / ADR / 爆头率 / MVP，现役图配官方图标，退役图标注「非现役」）、击杀 Top8 武器（武器库图标 + 爆头率）；数据来自完美世界电竞公开的官匹数据中心接口（`GET /api/mystats/official/`，无需 Steam 密码，10 分钟缓存；头像经 `GET /api/mystats/avatar/` 代理，`cdn.wmpvp.com` 校验 Referer）。**完美平台 / 5EPlay** 的个人战绩只在各自客户端登录态下可见（完美平台接口要 accessToken；5E 旧版公开玩家页已下线返回 404、客户端接口要 Bearer 令牌），页面以「接入状态」卡片如实说明，不收集平台账号密码与令牌。
- **界面与联动**（v1.26.0）：全站改为「Broadcast Ink 转播墨印」设计语言——墨黑底 + 转播橙信号色 + 暖纸白文字，卡片扁平化、去发光渐变与玻璃质感，章节标题「/ 标题」、页头橙色短线、矩形标签、等宽数字（Bahnschrift / DIN 系）、底部导航顶部指示线，页面切换与进页元素级联上浮；跨功能联动：战队详情可一键带该队进「BP 模拟 / 胜负预测」，选手详情可带所属战队进 BP / 预测，比赛详情可把本场对阵带进 BP / 预测并跳到本场地图点位，武器详情可去「自定义橱窗 / 同类武器」，BP 模拟器与胜负猜测页头互相跳转并保留当前两队，我的战绩里武器 / 现役地图行可直接点进对应详情页；**状态保持**（v1.27.0）：赛事中心 / 武器库的标签与筛选会写回地址栏，进入战队、选手、比赛、探员、武器详情后返回（页头返回键或浏览器返回）仍停在离开前的视图，例如「赛事 → 战队 → 战队详情 → 返回」回到战队列表而不是默认比赛页签。
- **抖音文章口令大栏**（v1.28.0）：首页最底部（AI 选赛横幅下方）一块大栏，展示抖音文章「炙热沙城自走棋」及其分享口令；点按口令、长按口令或点「复制口令」都会把完整口令写入剪贴板（http 环境自动回退 `execCommand`，再失败会选中文本供手动复制），「复制并打开抖音」会先复制再尝试唤起抖音 App（`snssdk1128://`），复制成功后按钮变绿显示「已复制」并弹出提示；口令原样取自用户提供的抖音分享文案。
- **炙热沙城自走棋**（v1.29.0）：从首页轮播下方的「小游戏 · 15 关闯关」横幅进入的内置自走棋。20 位 CS2 真实探员当棋子（10 CT / 10 T，步枪手 / 突破手 / 狙击手 / 指挥 / 自由人 / 辅助六职业，1~5 费），每回合在招募台花金币买人、摆上 2×4 棋盘（上排前排、下排后排），凑职业与 CT / T 阵营羁绊，3 个同名同星自动升星（最高 3★），点「开战」后全自动对打；经济含基础收入、每 10 金 1 利息（上限 5）、连胜 / 连败奖励、2 金刷新招募台、5 金买 4 经验升人口（3 级起步、8 级封顶）。共 15 关固定对手（A 大散兵 → 沙城之王），生命 100，落败按敌方存活棋子星级扣血，撑过 15 关通关；战斗支持 ×4 加速与跳过结算，终局记录历史最佳到本机。引擎在 `uniapp/utils/autochess.js`，页面在 `pages/autochess/autochess.vue`。
- **地图点位锦集**（v1.30.0）：地图页（「更多 / 地图图池」）上方先列 8 张现役地图卡片（图标、中英文名、出场场次、本图锦集数、占比条），点击任意卡片即切换到下方「大体图」并自动滚到雷达卡；雷达俯视图上给每张图的 5 个点位都打了编号标注，**点哪个点位就出现该处的「选手操作锦集」**——以选手（ZywOo、donk、NiKo、m0NESY、sh1ro、ropz、frozen、w0nderful 等真实选手与战队）为视角的战术复盘动效：选手 / 队友 / 对手圆点按轨迹走位，画面叠加烟雾、燃烧弹、闪光、击杀标记，底部同步 3 步要点字幕、可拖动的进度条与播放 / 暂停 / 重播；下方详情卡展示选手、位置、武器、局势与要点，另有「本图选手操作锦集」5 条快捷列表。共 40 条（8 张图 × 5 个点位），数据在 `backend/apps/core/data/map_highlights.json`，随 `GET /api/maps/utilities/` 的每个 `callout.highlights` 返回；点位道具页也新增「看该点位的选手操作锦集」入口，点后带着地图与点位参数跳回地图页并直接播放。锦集为复盘动效演示（非赛事录像），页脚已注明。
- **点位锦集实战视频**（v1.31.0）：地图页每条点位锦集都挂载一条 **B 站真实实战高光视频**（40 条各不相同，选手对应：ZywOo、ropz、NiKo、donk、m0NESY、w0nderful、mezii、frozen、jL、sh1ro、b1t、apEX、torzsi、Jimpphat、Spinx、XANTARES、Techno、woxic、kyousuke、iM、yuurih、bLitz、device、broky、Twistzz、FalleN、flameZ、Jame，经 B 站接口逐条校验在线）；**点雷达图上的点位标注、或下方「本图选手操作锦集」任意条目**，直接弹出视频弹层并在页内播放 B 站播放器（16:9，自动播放），弹层同时给出视频标题、UP 主、时长与「在 B 站打开」「看战术复盘动效」，支持 × / 点遮罩 / ESC 关闭；详情卡新增橙色「播放实战高光视频」主按钮；原有的选手走位复盘动效保留为可选的「看战术复盘动效 / 播放复盘」，不再自动占用画面。点位道具页的「看该点位选手操作锦集」跳回地图页后自动弹出该点位视频。视频为第三方 UP 主实战剪辑，与文字复盘的具体回合并非一一对应，弹层与页脚均已注明。
- **点位道具教学视频**（v1.32.0）：点位道具页（「地图点位」）的每个点位卡新增「道具教学视频」区块——40 个点位全覆盖、共 **87 条 B 站道具教学视频**（84 个唯一 bvid，逐条校验在线），按 烟 / 闪 / 火 / 雷 / 综合 标注；点任意教学条目即在页内弹出 16:9 B 站播放器自动播放（含视频标题、UP 主、时长、「在 B 站打开」、× / 遮罩 / ESC 关闭），同时每个道具行在存在对应类型教学时多出「看教学」按钮（烟雾弹行 → 烟教学、闪光弹行 → 闪教学，依次类推）。地图页高光视频与点位道具教学共用同一套 `VideoModal` 组件；教学多为 UP 主实拍演示（如 Dust II A 点三颗烟、A 门自助闪、中路反清闪、小镇香蕉道火、Nuke 外场一线烟等），弹层与区块底部均注明「第三方 UP 主道具教学，仅供学习参考」。
- **近半年比赛记录与战队比赛**（v1.33.0）：赛事中心「比赛」时间轴由 7 场真实赛程扩展为 **近半年 106 场比赛记录**（2026-07 ~ 2026-12，71 个比赛日、9 项赛事：7 场真实赛程快照 + 99 场站内赛事库近半年比赛，快照覆盖日期以快照为准），改用「月份 + 比赛日」两级时间轴——先点 7月 ~ 12月（带场次统计、选中月份自动滚入视野），再点当月日期条只看当天；筛选、赛事标签与地址栏 `day` 都会保持，进入比赛详情再返回仍停在离开前的月份 / 日期。战队详情页新增「近期比赛」区块：汇总该队近半年场次、胜 / 负与胜率（如 Vitality 18 场 15 胜 3 负 83.3%），逐条列出日期、胜 / 负 / 待赛徽标、赛事名、对手队标与比分，默认展示 5 条并可「展开全部 N 场」；点任意一场即进入比赛详情页，通过「去哔哩哔哩看直播」观看 / 回看——站内赛事库比赛与 TYLOO 等队的真实赛程快照场次（`rs-` 前缀）都已打通，待赛场次（如 IEM Rio 2026）同样可点进详情预约观看。
- **更名「CS：GO2玩家系统」**（v1.34.0）：全站品牌统一——Uniapp H5 的页面标题 / manifest / 首页品牌名与「GO2」标识 / 我的页页脚与关于页，PC 端 `frontend` 的标题与页头页脚，本机运行版启动器横幅，技术文档（含文件名与封面标题）、汇报幻灯片、演示讲稿，以及部署与数仓注释中的系统名称全部更新；接口、数据库与数据结构保持不变。


接口地址在「我的 → 接口设置」修改（留空走当前站点同源 `/api/`）。后端还没起来时页面会显示失败和重试。推荐页请求 `POST /api/search/recommend/`：配置 `LLM_API_BASE`、`LLM_API_KEY`、`LLM_MODEL` 时服务端调用 OpenAI 兼容大模型（`engine=llm`），未配置或调用失败自动退回规则推荐（`engine=rule`），页面不用改。环境变量模板见 `deploy/env.example`。

## 接口约定

与 `frontend/src/api/http.js` 相同：成功码 `0` 或 `200`，体是 `{code, message, data}`。分页参数 `page`、`size`，默认 20，最大 100。赛区筛选用 `EU` / `AM` / `AS`，对应明细字段 `area`（CIS 归 EU，NA 与 SA 归 AM，CN 与 APAC 归 AS）。

| 方法 | 路径 | 作用 |
| --- | --- | --- |
| GET | `/api/stats/overview/` | 总览数字 |
| GET | `/api/matches/` | 比赛分页，`keyword`、`region` |
| GET | `/api/matches/{id}/` | 详情 |
| GET | `/api/teams/` | 战队分页 |
| GET | `/api/stats/team-ranking/` | 积分榜，字段含 `name`、`ranking_points` |
| GET | `/api/search/?q=` | 返回 `teams`、`players`、`events` |
| POST | `/api/search/recommend/` | AI 推荐：入参 `region`、`favorite_team`，返回 `engine`、`note`、`items` |
| GET | `/api/stats/trends/` | 月趋势 |
| GET | `/api/stats/region-dist/` | 赛区占比 |
| GET | `/api/stats/map-dist/` | 地图次数 |
| GET | `/api/maps/` | 8 张现役地图的名称、官方图标、雷达图、场次与占比 |
| GET | `/api/weapons/` | CS2 武器库：55 把武器（35 枪械 + 20 匕首）的价格、伤害、射速、弹匣、护甲穿透、使用率、图标、皮肤数与皮肤估价区间，支持 `category`（含 `knife`）、`sort`、`keyword` |
| GET | `/api/weapons/{slug}/` | 武器详情：完整数值（匕首为 `is_knife` + 估价区间）、使用率 Top6 与排名（仅枪械）、稀有度汇总、2152 款皮肤中的该武器皮肤（含参考估价）与同类武器 |
| GET | `/api/weapons/options/` | 自定义橱窗选项：55 把武器、2152 款皮肤精简字段与 3 个槽位定义（主武器 / 副武器 / 匕首） |
| GET | `/api/agents/` | CS2 探员列表：63 位探员，支持 `faction`（T / CT）、`rarity`、`sort`、`keyword`，返回阵营与稀有度统计 |
| GET | `/api/agents/{slug}/` | 探员详情：阵营说明、所属组织、所属系列、中文背景故事与同阵营推荐 |
| GET | `/api/stats/radar/{player_id}/` | 选手七维能力（火力/突破/补枪/开局/残局/狙击/道具） |
| GET | `/api/stats/player-trend/{player_id}/` | 选手最近 12 场 Rating 趋势，供选手详情折线图 |
| GET | `/api/stats/realtime/` | 最近窗口，给 30 秒刷新的图 |

移动端推荐会先请求 `POST /api/search/recommend/`。后端在该接口内完成大模型调用或规则兜底，移动端只展示 `items[].name` 与 `reason`；若接口整体不可用，前端才用搜索和积分榜做本地兜底。

检索的返回数据给前端 store 用时是 `{teams, players, events}`，外层仍包在 `data` 里。图表和口径见 `docs/chart_list.md`、`spark-jobs/metrics_dict.md`。

## 目录

```text
crawler/          采集配置、两个爬虫、落盘、种子、日志
warehouse/        Hive 建表、ODS 到 DWD、血缘、清洗说明
spark-jobs/       clean_dwd.py、agg_ads.py、export_mysql.py、指标口径
streaming/        生产者、流作业、checkpoint
backend/          Django 接口
frontend/         Vue3 可视化
uniapp/           H5 应用：六 Tab（发现、赛事、武器、社区、数据总览、我的）+ 比赛/地图/战队/选手/武器库/武器详情/探员详情/搜索/推荐等二级页
deploy/           启停脚本、Nginx、架构图；vm-cluster/（三节点虚拟机）；cloud/（腾讯云 80 端口部署配置与复现说明）
data/sample/      小样例
data/raw/         按日期落下的原始文件
data/dicts/       字段字典
docs/             图表清单、技术文档大纲、考试要求、素材来源说明
frontend/public/media/  真实地图图标/雷达图、36 支战队真实队标、274 张选手头像（当前在队 164 人）、武器（含匕首）图标 55 张 / 2152 张皮肤与 63 位探员头像（本地静态资源）
uniapp/static/maps/     H5 使用的地图图标与雷达图（static/teams 为 H5 队标镜像）、接口文档、演示视频脚本
docs/技术文档-CS：GO2玩家系统.docx   技术文档成稿（提交前改名为 学号-姓名）
slides/           单文件 HTML 汇报幻灯片（7 页，含二维码）与 make_qr.py
CHANGELOG.md      版本记录（v1.0.0–v1.34.0）
tools/            打包提交材料脚本；build_media.py（地图/头像/队标）；build_weapons.py（武器含匕首数据、皮肤参考估价与皮肤图片）；build_agents.py（探员数据与头像）
```

## 交付材料与提交前检查

| 考核材料 | 本次仓库内位置 | 提交前需本人补 |
| --- | --- | --- |
| 源码包 | 仓库根目录（crawler / warehouse / spark-jobs / streaming / backend / frontend / uniapp / deploy / data / docs） | `python tools/package_submission.py --student-id 学号 --name 姓名` 生成 zip |
| 数据集与建库脚本 | `data/raw`、`data/sample`、`data/qc_report.md`、`warehouse/hive_ddl.sql`、`warehouse/clean_rules.md` | 集群上重跑后补 Hive `count(*)` 截图 |
| 技术文档 | `docs/技术文档-CS：GO2玩家系统.docx`（六部分，正文约 8000 汉字） | 填写封面班级/姓名/学号、6.4 节本人总结与 AI 心得 |
| 汇报文件 | `slides/slides.html`（7 页，方向键翻页，可打印 PDF） | 填写封面信息、补 4 张真实截图与 AI 用量；二维码已更新为公网地址 `http://62.234.141.102/` |
| 演示视频 | `docs/demo_video_script.md`（分镜与讲解词） | 本人录制 3–5 分钟 mp4，命名 `学号-姓名` |

详细对照见 `docs/submission_checklist.md`、`CHANGELOG.md`。
