# 演示视频录制脚本（3–5 分钟）

考核要求：视频 3 至 5 分钟、本人讲解，覆盖 **采集、入库、离线指标、实时指标、可视化** 五个动作，文件不超过 200MB，命名 `学号-姓名-demo.mp4`（按学习通要求）。

## 录制前准备

1. 启动服务（Windows 本机）：`powershell -File deploy/start-all.ps1`；集群环境用 `bash deploy/start-all.sh`。
2. 浏览器准备三个标签页：
   - `http://127.0.0.1:8000/api/stats/overview/`（接口 JSON）
   - `http://127.0.0.1:5173/#/analytics`（可视化分析页）
   - `http://127.0.0.1:5174/`（移动端 H5 总览）
3. 终端准备两个窗口：采集目录与 Spark/流式命令目录。
4. 录屏软件（OBS / Windows 录屏）设置 1080p，麦克风测试正常。

## 分镜与讲解词

### 0:00–0:25 开场（约 25 秒）

- 画面：项目根目录 README 或汇报封面。
- 讲解：“老师好，我是 XX 班 XX，学号 XX。我的项目是 CS 赛事观赛大数据分析平台，业务对象是 CS 职业赛事的一张地图明细，完整走通采集、存储、离线、实时、服务、可视化、移动端七层。下面用五个动作演示。”

### 0:25–1:05 动作一：数据采集（约 40 秒）

- 终端执行：
  ```bash
  python crawler/spiders/hltv_matches.py --offline
  python crawler/spiders/open_dataset.py --offline
  tail -n 20 crawler/logs/crawl_2026-12-17.log
  ```
- 画面：`data/raw/dt=.../hltv`、`open_dataset`、`bulk` 目录。
- 讲解要点：两个独立来源 HLTV 与 Liquipedia；间隔 ≥1 秒、失败重试 3 次、URL 去重与断点续传；页面不可用时使用公开种子兜底并在日志写明原因；扩量脚本生成 200,000 行覆盖 24 个月，source 标记区分。

### 1:05–1:45 动作二：数仓入库与清洗（约 40 秒）

- 终端执行（无集群时展示本地清洗与已生成文件）：
  ```bash
  # 集群命令（展示即可，按现场环境决定是否执行）
  # hive -f warehouse/hive_ddl.sql
  # spark-submit --master yarn --deploy-mode client spark-jobs/clean_dwd.py --input hdfs:///user/csgo/landing/match --output hdfs:///user/csgo/dwd --qc
  cat data/warehouse/clean_qc.json
  ls data/warehouse/dwd_full
  ```
- 画面：`warehouse/hive_ddl.sql` 与 `warehouse/lineage.md`，`data/qc_report.md`。
- 讲解要点：ODS 外表 ORC、DWD 分区 Parquet 内表、DWS/ADS 内表 ORC、视图；R1–R8 八条清洗规则；200,000 行清洗后 198,013 行，抽样 10 条一致。

### 1:45–2:35 动作三：Spark 离线指标与优化（约 50 秒）

- 终端执行：
  ```bash
  # 有 PySpark 时（本机 Python 3.8 + pyspark 3.4）：
  # "C:\Program Files\python\python.exe" spark-jobs/agg_ads.py --input data/warehouse/dwd_full.csv --output data/warehouse/ads_demo --format csv --benchmark
  cat data/warehouse/ads_full/overview.csv
  head -5 data/warehouse/ads_full/topn.csv
  ```
- 画面：`spark-jobs/metrics_dict.md`、`spark-jobs/optimize_notes.md` 中的对比表（1.437s → 0.320s），explain 截图。
- 讲解要点：3 个 PySpark 作业、13 类指标、窗口函数（row_number/lag/lead）、UDF excitement_score、广播 Join 与缓存、分区裁剪；实测优化收益 77.7%。

### 2:35–3:05 动作四：实时指标（约 30 秒）

- 终端依次执行（可提前在后台跑好）：
  ```bash
  python streaming/producer.py --source file --output streaming/inbox --rate 6 --seconds 30
  python streaming/stream_socket.py --source file --input streaming/inbox --output console --timeout 45
  ```
- 画面：控制台出现 1 分钟赛区窗口（update）和 5 分钟地图窗口（append）输出；`streaming/checkpoint` 目录。
- 讲解要点：事件时间 + 2 分钟水位处理乱序与迟到；两个窗口独立 checkpoint；延迟来源是触发间隔、shuffle 与 sink。

### 3:05–4:05 动作五：可视化与移动端（约 60 秒）

- 画面切到浏览器：
  1. 打开 `http://127.0.0.1:8000/api/stats/overview/`，展示统一响应体 `{code, message, data}`。
  2. 打开 `http://127.0.0.1:5173/#/analytics`，依次点击赛区切换、点击扇区联动，指出 30 秒自动刷新的实时监控图。
  3. 打开 `http://127.0.0.1:5174/`，展示总览、检索列表、详情、AI 推荐页；在推荐页点击“生成推荐”，展示推荐理由与 engine 字段（未配置大模型时为 rule，配置后为 llm）。
  4. 切换到底部「武器」Tab：展示 35 把武器的分类筛选与排序下拉（价格/伤害/射速/使用率），点进 AK-47 看核心数值、使用率 Top6 与往下滑出的 61 款皮肤网格，再点开一款皮肤看弹层；再切到顶部「探员」模式，分别点「T 阵营 / CT 阵营」展示 63 位探员（T 34 / CT 29），点进一位探员查看阵营说明、档案与背景故事。
- 讲解要点：6 个 ECharts 图表全部来自接口；加载态/空态/错误态三态处理；移动端底部六 Tab（发现/赛事/武器/社区/数据总览/我的）与详情、地图、战队、选手、武器、探员、推荐等页面和后台接口一致；武器库与探员库均对接 ByMykel/CSGO-API 中文数据（武器数值取自 GameGrids，使用率为演示口径），图片全部本地化；社区支持本地发帖/点赞/评论；AI 推荐支持大模型与规则兜底。

### 4:05–4:30 收尾（约 25 秒）

- 画面：`slides/slides.html` 第 4 页优化对比与第 6 页问题定位。
- 讲解：“遇到的最大问题是 Windows 缺少 winutils 导致读取分区目录失败，我通过定位日志、对比方案，采用驱动端 CSV 兜底并在集群保持 Parquet，最终完成 20 万行清洗和指标验证。离线数仓在本地三节点虚拟机跑完后，移动端 H5 已部署到腾讯云 2C2G（http://62.234.141.102/ ），根路径直接打开，单端口 80 同时托管 H5、素材与 39 个接口。谢谢老师。”

## 检查清单

- [ ] 时长 3–5 分钟，声音清晰，能听清讲解
- [ ] 五个动作都有画面证据：采集日志、入库/清洗行数、离线指标、流式输出、可视化页面
- [ ] 视频中出现本人姓名与项目名称
- [ ] 导出为 mp4，大小不超过 200MB，命名符合学习通要求
- [ ] 现场演示前先用 `deploy/start-all.ps1` 把后端、Vue、H5 拉起
