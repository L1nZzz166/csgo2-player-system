# 三节点 VM 集群部署记录（方式一 · 一主二从）

按考核「方式一」把计算与 Web 服务拆开：**本目录记录在 Windows 主机 VMware Workstation 中实际搭起的 1 主 2 从集群**。3 台 Ubuntu 22.04 虚拟机同时承担 Hadoop/Hive/Spark/MySQL 与 Web 层（Nginx + Django + Vue/H5 静态站），2 核 2G 云服务器只需要承担对外入口时，可直接复用 `nginx-csgo.conf`、`/opt/www/web`、`/opt/www/h5` 和后端代码。

## 1. 拓扑与账号

| 主机名 | IP（VMnet8 NAT） | 配置 | 运行组件 |
| --- | --- | --- | --- |
| csgo-master | 192.168.29.10 | 4 vCPU / 5 GB / 50 GB | NameNode、SecondaryNameNode、ResourceManager、Hive Metastore、MySQL 8、Nginx、Django(gunicorn) |
| csgo-slave1 | 192.168.29.11 | 4 vCPU / 3.5 GB / 50 GB | DataNode、NodeManager |
| csgo-slave2 | 192.168.29.12 | 4 vCPU / 3.5 GB / 50 GB | DataNode、NodeManager |

- 虚拟机文件：`E:\vmware-csgo\csgo-{master,slave1,slave2}\*.vmx`，克隆自同一份已安装 Ubuntu 22.04 的磁盘，克隆后重新生成 machine-id 与 SSH host key，分别用 netplan 配置静态 IP。
- 系统用户：`csgo`（sudo 免密；SSH 口令与 MySQL `root` / `csgo` 口令均为搭建时通过环境变量 `VM_PASSWORD` / `MYSQL_PASSWORD` 注入，不写入仓库；配置模板中为占位符 `CHANGE_ME_MYSQL_PASSWORD`）。MySQL 承载 Hive 元数据库 `hive_meta` 与业务库 `csgo_data`。
- 软件版本：OpenJDK 8、Hadoop 3.3.6、Hive 3.1.3、Spark 3.5.3、MySQL 8、Python 3.10、Nginx 1.18、Django 4.2.30 + DRF + gunicorn。
- 主机侧工具：`D:\新建文件夹 (2)\vmrun.exe`（VMware Workstation）。启动三台虚拟机：

```powershell
& "D:\新建文件夹 (2)\vmrun.exe" -T ws start "E:\vmware-csgo\csgo-master\csgo-master.vmx" nogui
& "D:\新建文件夹 (2)\vmrun.exe" -T ws start "E:\vmware-csgo\csgo-slave1\csgo-slave1.vmx" nogui
& "D:\新建文件夹 (2)\vmrun.exe" -T ws start "E:\vmware-csgo\csgo-slave2\csgo-slave2.vmx" nogui
```

- 虚拟机重启后，在 `csgo-master` 执行 `/home/csgo/start-cluster.sh` 可拉起 HDFS、YARN、Hive Metastore、gunicorn（MySQL、Nginx 由 systemd 自启）；`/home/csgo/stop-cluster.sh` 停止集群进程。

## 2. 验收地址

| 入口 | 地址 |
| --- | --- |
| Web（Vue3 + ECharts） | http://192.168.29.10/ |
| 移动端 H5（Uniapp 构建） | http://192.168.29.10/h5/ |
| REST API（Nginx 反代 gunicorn） | http://192.168.29.10/api/ |
| HDFS NameNode UI | http://192.168.29.10:9870 |
| YARN ResourceManager UI | http://192.168.29.10:8088 |
| MySQL（仅内网/实训网段使用） | 192.168.29.10:3306 |

页面实测截图见 `docs/screenshots/`（`vm_web_home.png`、`vm_web_analytics.png`、`vm_maps.png`、`vm_maps_dust2.png`、`vm_players.png`、`vm_player_zywoo.png`、`vm_h5_home.png`、`vm_h5_detail.png`，由 Windows 主机 Chrome 无头模式直接访问虚拟机页面生成）。vm v1.7.0 起已把 8 张官方地图雷达/图标与 188 位选手真实照片放入 `/opt/www/web/media/`，`/opt/www/h5/maps/` 放 H5 地图素材，并新增 `/api/maps/` 与 `/maps` 页面；素材来源见 `docs/media_sources.md`。

## 3. 初始搭建步骤（已执行）

1. **节点准备**：`scripts/bootstrap_node.py` 分别把 master/slave1/slave2 从 DHCP 改为静态 IP，写入 `/etc/hosts`、免密 sudo、重建 machine-id/SSH 密钥。
2. **基础环境**：`scripts/run_prepare.py` 三节点并行安装 python3、vim、curl、net-tools 等；`scripts/run_extract.py` 解压 JDK/Hadoop/Hive/Spark 到 `/opt/module/{jdk,hadoop-3.3.6,hive-3.1.3,spark-3.5.3}`。
3. **配置生成**：`scripts/gen_configs.py` 生成三节点 Hadoop 配置与 master 上的 Hive/Spark 配置（见 `configs/`），统一写入 `/opt/module/*/etc`、`/opt/module/hive-3.1.3/conf`、`/opt/module/spark-3.5.3/conf` 与 `/etc/profile.d/my_env.sh`。
   - `core-site.xml`：`fs.defaultFS=hdfs://csgo-master:9000`；`hdfs-site.xml`：`dfs.replication=2`、NameNode 512m / DataNode 384m；
   - `yarn-site.xml`：单节点 `resource.memory-mb=2560`、`cpu-vcores=4`、最小分配 256m、关闭虚拟内存检查；
   - `mapred-site.xml`：MR 跑 YARN；`capacity-scheduler.xml` 显式声明 `default` 队列；
   - `hive-site.xml`：MySQL 元数据 `jdbc:mysql://127.0.0.1:3306/hive_meta`，Metastore 线程 `thrift://csgo-master:9083`；
   - `spark-defaults.conf`：`spark.master yarn`、`driver.memory 768m`、`executor.memory 1g`、`executor.instances 2`、`shuffle.partitions 8`、Hive Metastore 3.1.3 路径。
4. **MySQL**：`scripts/setup_mysql.py` 安装/调优 MySQL 8（`innodb_buffer_pool_size=256M`、`performance_schema=OFF`、`skip-log-bin`），初始化 `hive_meta`、`csgo_dw`，并把 `mysql-connector-j-8.0.33.jar` 放入 Hive `lib/` 与 Spark `jars/`。为了让 YARN 节点上的 Spark executor 能写 MySQL，把 `mysqld.cnf` 的 `bind-address` 改为 `0.0.0.0`（`root@'%'` 已授权）。
5. **集群启动**：`hdfs namenode -format` → `start-dfs.sh` → `start-yarn.sh` → `schematool -dbType mysql -initSchema` → `hive --service metastore` 后台常驻（`/home/csgo/start-metastore.sh`）。
6. **SSH 免密**：master 生成 RSA 公钥，写入三节点 `authorized_keys`，`ssh csgo-slave1 hostname`、`ssh csgo-slave2 hostname` 均免密通过。

## 4. 数据处理链路实测（全部在真实集群执行）

| 步骤 | 提交方式 | 结果 |
| --- | --- | --- |
| 原始数据入 HDFS | `hdfs dfs -put` 合并后的 200,000 行 CSV 到 `/user/csgo/landing/match/matches.csv` | 单一文件，Hive 外表 `stg_match_csv` 可查 |
| 建数仓表 | `hive -f warehouse/hive_ddl.sql` | 建库 `csgo_dw`（location `/user/csgo/warehouse/csgo_dw.db`），含外表 `stg_match_csv`、内表 `ods_match_raw/dwd_match_detail/dws_team_day/ads_team_ranking`、视图 `view_match_live` |
| 离线清洗 DWD | `spark-submit --master yarn --deploy-mode client --num-executors 2 --executor-cores 1 --executor-memory 1g --driver-memory 768m spark-jobs/clean_dwd.py --input hdfs:///user/csgo/landing/match/matches.csv --output hdfs:///user/csgo/warehouse/csgo_dw.db/dwd_match_detail --qc` | YARN 应用 `csgo_clean_dwd` `FINISHED / SUCCEEDED`；DWD 为 Parquet 分区表，`hdfs dfs -ls` 715 个 `dt=` 分区，共 31.8 MB；`MSCK REPAIR TABLE dwd_match_detail` 后 Hive `count(*)=198013`、`count(distinct dt)=715` |
| 离线指标 ADS | `spark-submit --master yarn --deploy-mode client ... spark-jobs/agg_ads.py --input hdfs:///user/csgo/warehouse/csgo_dw.db/dwd_match_detail --output hdfs:///user/csgo/warehouse/ads --format parquet --min-maps 10` | YARN 应用 `csgo_agg_ads` `FINISHED / SUCCEEDED`，日志 `[agg_ads] map_cnt=198013 team_cnt=36 stat_date=2026-12-16`；HDFS 产出 14 个目录：overview、structure_region、structure_map、month_trend、distribution、distribution_region、conversion_map、relation、retention、rematch_gap、topn、bottomn、team_ranking、dws_team_day |
| ADS 注册到 Hive | `configs/register_ads.sql`：建 14 张 `EXTERNAL TABLE ... STORED AS PARQUET` 外表（`ads_overview`、`ads_topn`、`ads_team_ranking_src`、`ads_dws_team_day` 等） | `MSCK REPAIR TABLE ads_dws_team_day` 登记 716 行分区；`csgo_dw` 下共 20 张表/视图 |
| DWS 与排行榜入内表 | Hive SQL：`INSERT OVERWRITE TABLE ads_team_ranking SELECT * FROM ads_team_ranking_src`；`INSERT OVERWRITE TABLE dws_team_day PARTITION (dt) SELECT ... FROM ads_dws_team_day`（`hive.exec.max.dynamic.partitions=3000`） | ORC 内表 `ads_team_ranking` 36 行、`dws_team_day` 25,700 行 / 715 天 |
| 导出 HDFS CSV 与 MySQL | `spark-submit --master yarn ... --jars mysql-connector-j-8.0.33.jar spark-jobs/export_mysql.py --input hdfs:///user/csgo/warehouse/ads --output hdfs:///user/csgo/export --dataset team_ranking --jdbc-url "jdbc:mysql://192.168.29.10:3306/csgo_data?..." --jdbc-table ads_team_ranking --jdbc-user root --jdbc-password "$MYSQL_PASSWORD"` | `[export] csv -> hdfs:///user/csgo/export/team_ranking`、`[export] jdbc -> ads_team_ranking`；MySQL `csgo_data.ads_team_ranking` 36 行 |
| 实时 Structured Streaming | 生产者 `python3 streaming/producer.py --source socket --port 9999 --rate 6 --seconds 700 --clients 2`；作业 `spark-submit --master yarn --deploy-mode client --num-executors 2 --executor-cores 1 --executor-memory 768m --driver-memory 512m streaming/stream_socket.py --source socket --host 127.0.0.1 --port 9999 --checkpoint hdfs://csgo-master:9000/user/csgo/ck/match_stream --output console --timeout 640` | 见第 5 节；checkpoint 落在 HDFS `/user/csgo/ck/match_stream/{region_1m,map_5m}` |

排行榜前 5（Hive `ads_team_ranking` / MySQL 一致）：

| rank_no | team_name | map_cnt | win_cnt | win_rate | points |
| --- | --- | --- | --- | --- | --- |
| 1 | Team Vitality | 11192 | 5740 | 0.513 | 17364.1 |
| 2 | Wildcard | 11403 | 5722 | 0.502 | 17308.3 |
| 3 | FlyQuest | 11264 | 5684 | 0.505 | 17195.2 |
| 4 | Eternal Fire | 11255 | 5668 | 0.504 | 17147.0 |
| 5 | paiN Gaming | 11208 | 5638 | 0.503 | 17057.1 |

集群实测状态：`hdfs dfsadmin -report` 显示 `Live datanodes (2)`，Configured Capacity 45.87 GB、DFS Used 825.83 MB；`yarn node -list` 显示 `csgo-slave1`、`csgo-slave2` 两个节点 `RUNNING`。

## 5. 实时窗口运行结果

- 生产者日志确认两个 TCP 连接建立（`127.0.0.1:9999` client 1/2、2/2），按 6 条/秒持续发送；Spark 驱动运行 **640 秒**（约 10 分 40 秒），每 10 秒触发一次，`region_1m` 与 `map_5m` 各完成 **65 个批次**，日志无 ERROR/Exception，YARN 应用 `csgo_match_stream` 状态 `FINISHED / SUCCEEDED`。
- checkpoint 落在 HDFS：`/user/csgo/ck/match_stream/{region_1m,map_5m}` 下含 `offsets/`、`commits/`、`state/`、`metadata`，作业重启可从 checkpoint 恢复。
- **1 分钟赛区滚动窗口（update 输出，控制台）**示例（2026-12-17 10:50–10:51 UTC 批次）：

| window | region | event_cnt | avg_viewers |
| --- | --- | --- | --- |
| 10:50–10:51 | CIS | 5 | 62725.2 |
| 10:50–10:51 | CN | 7 | 63993.43 |
| 10:50–10:51 | NA | 6 | 64058.67 |
| 10:50–10:51 | APAC | 6 | 63739.0 |
| 10:50–10:51 | EU | 19 | 63602.0 |

- **5 分钟地图滚动窗口（append 输出，水位关闭窗口后只输出一次）** 示例（窗口结束 + 2 分钟水位后才触发，全 8 张地图）：

| window | map_name | event_cnt | peak_viewers |
| --- | --- | --- | --- |
| 10:40–10:45 | Ancient | 147 | 194675 |
| 10:40–10:45 | Anubis | 147 | 192620 |
| 10:40–10:45 | Dust2 | 148 | 199333 |
| 10:40–10:45 | Inferno | 149 | 198785 |
| 10:40–10:45 | Mirage | 148 | 196456 |
| 10:40–10:45 | Nuke | 149 | 196730 |
| 10:40–10:45 | Overpass | 148 | 197415 |
| 10:40–10:45 | Train | 148 | 198374 |
| 10:45–10:50 | Ancient | 224 | 199899 |
| 10:45–10:50 | Anubis | 223 | 199196 |
| 10:45–10:50 | Dust2 | 223 | 199077 |
| 10:45–10:50 | Inferno | 222 | 199881 |
| 10:45–10:50 | Mirage | 222 | 199744 |
| 10:45–10:50 | Nuke | 222 | 199762 |
| 10:45–10:50 | Overpass | 222 | 199607 |
| 10:45–10:50 | Train | 221 | 199470 |

迟到超过 2 分钟水位的事件被丢弃、不重写已关闭窗口；`map_5m` 未关闭的 10:50–10:55 窗口在作业停止时未输出（符合 append + watermark 语义）。

## 6. Web 层部署（master 单机，方式一入口）

1. Windows 主机构建：`frontend` 执行 `npm run build` 生成 `dist`；`uniapp` 执行 `VITE_BASE=/h5/ npm run build:h5` 生成 H5（Git Bash 需要 `MSYS_NO_PATHCONV=1`，否则 `/h5/` 会被转换成 Windows 路径）。
2. 上传并解压到 `csgo-master` 的 `/opt/www/web` 与 `/opt/www/h5`（属主 `www-data`）。`deploy/vm-cluster/nginx-csgo.conf` 放到 `/etc/nginx/sites-available/csgo` 并启用，监听 80：`/` 走 Vue SPA、`/h5/` 走 H5、`/api/` 反代 `127.0.0.1:8000`。
3. 后端：在 `/home/csgo/csgo-arena/backend` 建 venv，安装 `django 4.2.30 / djangorestframework / django-cors-headers / gunicorn / pymysql`；`manage.py migrate` + `manage.py seed_data` 生成 SQLite 演示库（战队 36、选手 188、赛事 25、比赛 375、对局明细 3580、转会 36）；`/home/csgo/run_backend.sh` 用 gunicorn 2 worker 绑定 `127.0.0.1:8000`。
4. 实测（从 Windows 主机访问）：
   - `GET http://192.168.29.10/` → 200，页面渲染首页赛程、战队排名、选手雷达；
   - `GET http://192.168.29.10/h5/` → 200，H5 总览显示地图场次 375、战队 36、进行中 3；
   - `GET /api/stats/overview/` → 200 `{"code":0,...}`；`GET /api/matches/?page=1&size=2` → 200；`GET /api/teams/?page=1&size=2` → 200；`GET /api/players/?page=1&size=2` → 200；
   - `POST /api/search/recommend/`（`{"region":"EU","favorite_team":"NAVI"}`）→ 200，`engine=rule`，返回 3 条（Team Vitality / Team Spirit / Natus Vincere，NAVI 命中关注战队加分）。

## 7. 与 2 核 2G 云服务器的关系

- 本 VM 集群完整保留 Hadoop/Hive/Spark/YARN/MySQL 与 Web 层，适合课程验收演示「一主二从」和提交 YARN 作业。
- 若只保留对外入口，云服务器 2C2G 只需：Nginx（`nginx-csgo.conf`）+ `/opt/www/web`、`/opt/www/h5` 静态文件 + gunicorn 2 worker（约 250 MB）+ MySQL（调小 buffer pool，可选 SQLite 则更省内存）。计算作业继续在本 VM 集群或课程虚拟机上跑，把结果通过 `export_mysql.py` 同步过去即可。
- 虚拟机默认只监听 VMware NAT 网段（192.168.29.0/24），主机和同一 NAT 网段可直连；公网演示时在云服务器上用 Nginx 反向代理到本机或按方式一拆分部署。

## 8. 踩坑记录（本次实际处理）

1. **HDFS 输出路径**：`job_common.resolve_path` 对 `hdfs://` 原样返回；`agg_ads.py`/`clean_dwd.py`/`export_mysql.py` 的目录/JSON 写入改为支持带协议路径（不写本地 json、不在 `Path.mkdir` 上失败）。
2. **`--master` 覆盖**：原脚本默认 `local[*]` 会覆盖 `spark-submit --master yarn`，改为默认空串，留空时遵循 `spark-submit` 的 master（`job_common.make_spark` 同样只在非空时设置）。
3. **Hive 表分区不可见**：Spark 直接写 Hive warehouse 目录后元数据没有分区，需 `MSCK REPAIR TABLE`。
4. **动态分区上限**：写 `dws_team_day` 715 个分区报 `too many dynamic partitions`，调大 `hive.exec.max.dynamic.partitions` / `pernode`。
5. **MySQL 连接**：JDBC 作业的 executor 在 slave 节点运行，MySQL 原只监听 `127.0.0.1` 导致 `Connection refused`，改 `mysqld.cnf` `bind-address=0.0.0.0` 且 JDBC 用 `192.168.29.10` 后成功。
6. **Hive 元数据锁**：一次 `drop table` 卡在 DataNucleus 约束校验（Hive CLI 读 socket 无响应），重启 Metastore 后恢复，后续避免无谓 DDL。
7. **Structured Streaming checkpoint**：`hdfs:///user/...` 经 Spark 选项路径解析会报 `Uri without authority: hdfs:/user/...`，改用 `hdfs://csgo-master:9000/user/...`；同时 `stream_socket.py` 保留 URI 不再经过 `Path`。
8. **H5 子路径**：Vite 默认 `base=/` 导致 `/h5/` 下 `/assets` 404，增加 `VITE_BASE` 支持并以 `/h5/` 重新构建。
9. **本机 2C2G 思路**：JVM 堆全部压到 256–768m，Spark executor 2×768m，YARN 单节点 2560m，未启动 HiveServer2；Web 层仅 2 个 gunicorn worker + Nginx。

## 9. 目录内容

```
deploy/vm-cluster/
├── README.md            # 本文件
├── nginx-csgo.conf      # Nginx 站点配置（Web + H5 + /api 反代）
├── register_ads.sql     # ADS 外部表注册 SQL（从 VM 导出）
├── configs/             # 生成的 master/slave1/slave2 配置与 hosts/profile
├── remote/              # 上传到 master /home/csgo/ 的运行脚本
│   ├── start-cluster.sh / stop-cluster.sh
│   ├── run_backend.sh / run_stream.sh
└── scripts/             # 主机侧自动化脚本（bootstrap/gen_configs/cluster_ops 等）
```
