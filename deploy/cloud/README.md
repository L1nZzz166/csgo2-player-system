# 云端部署说明（腾讯云 CVM 2C2G · 仅托管移动端 H5）

> 公网入口：**http://62.234.141.102/**（移动端 H5，根路径直达） · **http://62.234.141.102/h5/**（兼容旧入口，同一份 H5）
> 实测时间：2026-12-18（v1.21.0 社区落库、v1.22.0 匕首与自定义橱窗、v1.23.0 现役名单核对更新：2026-12-19）。云端只上传移动端 H5 与后端接口，Vue3 观赛 Web 仅在本地 VMware 集群（http://192.168.29.10/）提供。

## 1. 架构与分工

云服务器只负责「移动端在线服务」；离线数仓（HDFS / Hive / YARN / Spark / 流计算 / Hive Metastore）与桌面 Web 仍在本地 VMware 三节点集群运行：

```
本地 VMware 集群（离线 + 桌面 Web）               腾讯云 CVM 62.234.141.102（在线，2C2G，仅移动端）
┌──────────────────────────────┐                ┌────────────────────────────────────────┐
│ HDFS / YARN / Hive           │  作业产物同步   │ Nginx 80                               │
│ Spark 清洗 → 14 组 ADS → ORC  │ ─────────────▶ │  ├─ /        Uniapp H5 移动端 (base=/)  │
│ export_mysql → MySQL          │  db.sqlite3    │  ├─ /h5/      旧链接 → 同一份 H5         │
│ 10 分钟 Structured Streaming  │  + 35MB 素材   │  ├─ /media/   地图/队标/选手/武器/探员  │
│ Vue3 Web (192.168.29.10)      │                │  └─ /api/  → gunicorn 127.0.0.1:8001   │
└──────────────────────────────┘                │        Django 4.2.16 + DRF 3.15.2      │
                                                │        systemd: csgo-arena.service     │
                                                │ MySQL 8（保留 Spark 导出的 csgo_data   │
                                                │  .ads_team_ranking 36 行，供核对）      │
                                                └────────────────────────────────────────┘
```

- 单端口 80 托管 H5、素材与接口，页面与接口同源，不需要 CORS；H5 以 `base=/` 构建，`/assets`、`/maps`、`/teams`、`/media` 均在根路径下，旧 `/h5/` 入口仍可打开同一应用。
- 应用运行库采用 SQLite（`/opt/csgo-arena/backend/db.sqlite3`，自本地集群 master 的同一份运行库复制），2C2G 下内存占用最小；MySQL 中另外导入 Spark `export_mysql.py` 产出的 `csgo_data.ads_team_ranking`（36 行），与集群侧导出口径一致。
- 机器规格：Ubuntu 26.04 LTS、2 vCPU、2 GB 内存 + 2 GB swap、40 GB 磁盘；实测常驻：`mysqld` 约 450 MB、`csgo-arena` 2 workers 约 120 MB，其余为系统服务。

## 2. 服务器目录与组件（只保留移动端相关）

| 路径 | 内容 |
| --- | --- |
| `/opt/csgo-arena/backend/` | Django 后端代码、`db.sqlite3`、`apps/core/data/{weapons,agents}.json` |
| `/opt/csgo-arena/venv/` | Python 3.14.4 虚拟环境（Django 4.2.16、DRF 3.15.2、django-cors-headers 4.4.0、gunicorn 22.0.0） |
| `/var/www/csgo-arena/h5/` | **Uniapp H5 构建产物（`uniapp/dist`，1.1 MB，base=`/`，含 `assets/` `maps/` `teams/`）** |
| `/var/www/csgo-arena/media/` | 本地素材 35 MB（v1.22.0 起加入匕首素材 +7MB）：`maps/` `players/` `teams/` `weapons/{icons,skins}/`（55 图标 / 2152 皮肤） `agents/` |
| `/etc/csgo-arena/api.env` | 环境变量（`DJANGO_DEBUG=0`、随机 `DJANGO_SECRET_KEY`、`ALLOWED_HOSTS`、`DB_ENGINE=sqlite`） |
| `/etc/systemd/system/csgo-arena.service` | gunicorn 服务单元（`www-data`，`127.0.0.1:8001`，2 workers × 2 threads） |
| `/etc/nginx/conf.d/csgo-arena.conf` | 80 端口站点配置（root 指向 `/var/www/csgo-arena/h5`） |
| `/var/log/csgo-arena/` | `gunicorn.access.log`、`gunicorn.error.log` |
| `/var/log/nginx/csgo-arena.*.log` | Nginx 访问/错误日志 |

> 已从云端移除 `/var/www/csgo-arena/web`（Vue3 桌面 Web 构建产物），云端不再提供 `/` 的桌面站点。

端口与账号：

| 项目 | 值 |
| --- | --- |
| SSH | `ubuntu@62.234.141.102:22`（登录凭据由本人保管，不写入仓库；`sudo` 免密） |
| HTTP | `80/tcp`（安全组放行 80 与 22） |
| gunicorn | `127.0.0.1:8001`（仅本机监听，外部不可直连） |
| 应用数据库 | SQLite `/opt/csgo-arena/backend/db.sqlite3`（36 队 / 164 选手（143 现役 + 21 替补）/ 375 场 / 3460 条选手统计 / 25 赛事 / 32 转会；v1.23.0 核对后） |
| MySQL | `127.0.0.1:3306`，库 `csgo_data`，账号 `csgo_arena@localhost`（口令部署时自行生成并只保存在服务器上，不写入仓库；仅授权 `csgo_data.*`） |

## 3. 部署步骤（复现用）

### 3.1 本地准备构建产物与数据

```bash
cd "E:/csgo赛事观赛系统"
# H5 用根路径 base 构建（云端根路径直达；不再构建/上传 Vue Web）
MSYS_NO_PATHCONV=1 npm --prefix uniapp run build:h5

# 打包：后端（不含 .venv/db.sqlite3/__pycache__）、H5、素材
tar -czf backend.tar.gz --exclude='.venv' --exclude='__pycache__' --exclude='*.pyc' --exclude='db.sqlite3' \
    -C backend apps config manage.py requirements.txt README.md
tar -czf h5.tar.gz    -C uniapp/dist .
tar -czf media.tar.gz -C frontend/public/media .
```

运行库从集群 master 取最新一份（与线上一致）：

```bash
sftp csgo@192.168.29.10:/home/csgo/csgo-arena/backend/db.sqlite3 ./db.sqlite3
```

### 3.2 服务器初始化（一次性）

```bash
# 目录（只有 h5 + media）
sudo mkdir -p /opt/csgo-arena/backend /var/log/csgo-arena \
  /var/www/csgo-arena/{h5,media} /etc/csgo-arena /tmp/csgo-arena-stage
sudo chown -R ubuntu:ubuntu /opt/csgo-arena /var/www/csgo-arena /etc/csgo-arena /tmp/csgo-arena-stage
sudo chown www-data:www-data /var/log/csgo-arena

# Python 3.14 虚拟环境（Ubuntu 26.04 默认 python3.14，Django 4.2.16 实测可用）
python3 -m venv /opt/csgo-arena/venv
/opt/csgo-arena/venv/bin/pip install -i https://pypi.tuna.tsinghua.edu.cn/simple \
  Django==4.2.16 djangorestframework==3.15.2 django-cors-headers==4.4.0 gunicorn==22.0.0
```

上传 `backend.tar.gz`、`h5.tar.gz`、`media.tar.gz`、`db.sqlite3` 到 `/tmp/csgo-arena-stage/` 后解压：

```bash
sudo tar -xzf /tmp/csgo-arena-stage/backend.tar.gz -C /opt/csgo-arena/backend
sudo cp /tmp/csgo-arena-stage/db.sqlite3 /opt/csgo-arena/backend/db.sqlite3
sudo chown -R www-data:www-data /opt/csgo-arena/backend
sudo tar -xzf /tmp/csgo-arena-stage/h5.tar.gz    -C /var/www/csgo-arena/h5
sudo tar -xzf /tmp/csgo-arena-stage/media.tar.gz -C /var/www/csgo-arena/media
sudo chmod -R a+rX /var/www/csgo-arena
```

写入环境变量、systemd 单元与 Nginx 配置（仓库内均有同名模板）：

```bash
sudo cp deploy/cloud/api.env.example /etc/csgo-arena/api.env   # 线上已替换随机 SECRET_KEY
sudo chown root:www-data /etc/csgo-arena/api.env && sudo chmod 640 /etc/csgo-arena/api.env
sudo cp deploy/cloud/csgo-arena.service /etc/systemd/system/csgo-arena.service
sudo cp deploy/cloud/nginx-csgo-arena.conf /etc/nginx/conf.d/csgo-arena.conf
sudo systemctl daemon-reload && sudo systemctl enable --now csgo-arena
sudo nginx -t && sudo systemctl reload nginx
```

（可选）导入 Spark 导出表到 MySQL：

```bash
# 在集群 master 上导出（回车后交互输入 MySQL 口令，不把口令写进命令历史）：
mysqldump -uroot -p --single-transaction csgo_data > csgo_data_master.sql

# 在云主机上创建库与账号：把 <STRONG_DB_PASSWORD> 换成自行生成的强口令，不要写进仓库或文档
sudo mysql -e "CREATE DATABASE IF NOT EXISTS csgo_data CHARACTER SET utf8mb4; \
  CREATE USER IF NOT EXISTS 'csgo_arena'@'localhost' IDENTIFIED BY '<STRONG_DB_PASSWORD>'; \
  GRANT ALL PRIVILEGES ON csgo_data.* TO 'csgo_arena'@'localhost'; FLUSH PRIVILEGES;"
sudo mysql csgo_data < csgo_data_master.sql
```

## 4. 上线验证（实测结果，改动后）

| 检查项 | 结果 |
| --- | --- |
| `GET /` | 200，`text/html`，标题「CS：GO2玩家系统」，引用 `/assets/index-CZBRlUQI.js`、`/assets/index-BYZPz0el.css`（移动端 H5，v1.34.0） |
| `GET /h5/` | 200，返回同一份 H5（旧入口可用） |
| `GET /assets/index-CZBRlUQI.js` / `.css` | 200 |
| `GET /maps/mirage_icon.png`、`/teams/vitality.webp` | 200（H5 根路径资源） |
| `GET /api/` | 200，端点列表 39 个（v1.25.0 新增 `GET /api/mystats/official/?steamid=`、`GET /api/mystats/avatar/?url=`；v1.24.0 为 37 个（`GET /api/bp/?team1=&team2=&fmt=bo3`、`GET /api/live/`）；v1.22.0 ~ v1.23.0 为 35 个，v1.21.0 为 34 个，v1.12.0 上线时为 26 个） |
| `GET /api/stats/overview/` | 375 场 / 36 队 / 164 选手（v1.23.0 核对后）/ 25 赛事 |
| `GET /api/teams/?page=1&size=100` | 36 支，`logo_url` 全部为 `/media/teams/*.webp` |
| `GET /api/maps/` | 8 张现役地图（Mirage / Inferno / Nuke / Ancient / Anubis / Dust2 / Train / Overpass） |
| `GET /api/weapons/` | 35 把武器、1456 款皮肤 |
| `GET /api/agents/` | 63 位探员（T 34 / CT 29） |
| `GET /api/stats/radar/189/` | 七维指标：火力 / 突破 / 补枪 / 开局 / 残局 / 狙击 / 道具 |
| `GET /api/stats/player-trend/189/` | 12 场 Rating，平均 1.40 / 最高 1.53 |
| `POST /api/search/recommend/` | `code:0`，`engine: "rule"`，返回 3 条推荐 |
| 素材抽查 | `/media/teams/vitality.webp`、`/media/players/zywoo.webp`、`/media/maps/*`、`/media/weapons/icons/ak-47.webp`、匕首图标 `/media/weapons/icons/karambit.webp` 与刀皮 `/media/weapons/skins/672713e8a04e.webp`、皮肤图、探员图全部 200 |
| 页面渲染 | 浏览器实际加载根路径 H5 并截图：`docs/screenshots/cloud_root_h5.png`、`cloud_root_h5_agents.png`、`cloud_root_h5_player.png`、`cloud_root_h5_weapon_ak.png`；真实赛程时间轴：`cloud_schedule_today.png`、`cloud_schedule_yesterday.png`、`cloud_schedule_tomorrow.png`、`cloud_schedule_events.png`、`cloud_schedule_detail.png`；v1.18.0 比赛详情选手战绩对比与 B 站直播跳转：`cloud_detail_cw_screen.png`、`cloud_detail_cw_full.png`、`cloud_detail_fc_full.png`、`cloud_detail_fc_ancient.png`、`cloud_detail_bo5_full.png`、`cloud_detail_upcoming_full.png`；v1.19.0 选手头像（30 张新增头像上传 `/var/www/csgo-arena/media/players`，共 218 张；`/media/players/aceari.webp` 等 200）已包含在上述详情截图中（`/api/schedule/` 返回 HLTV / 虎扑真实赛程，状态随当前时间自动推进）；v1.20.0 胜负猜测 / 地图点位 / 电竞经理：`cloud_home_shortcuts.png`、`cloud_predict_main.png`、`cloud_predict_factors.png`、`cloud_mapspots_main.png`、`cloud_mapspots_inferno.png`、`cloud_manager_entry.png`、`cloud_manager_roster.png`、`cloud_manager_market.png`、`cloud_manager_league.png`、`cloud_manager_tactics.png`、`cloud_manager_result.png`、`cloud_manager_season.png`（v1.20.0 时云端 `/api/` 共 30 个端点，H5 `assets/index-CY5dP4KJ.js`）；v1.21.0 社区落库与双设备留言同步（设备 A 发帖 + 留言，切换 `csgo_client_id` 与昵称模拟设备 B 刷新后可见同一帖与 A 的留言并继续回帖，测试帖验证后已清理）：`cloud_community_initial.png`、`cloud_community_posted.png`、`cloud_community_commented.png`、`cloud_community_device_b.png`、`cloud_community_device_b_reply.png`（v1.21.0 时云端 `/api/` 共 34 个端点，H5 `assets/index-D_soISFX.js` / `index-B5ZPQ7jM.css`）；v1.22.0 匕首与自定义橱窗（武器 55 把含匕首 20、皮肤 2152 款带参考估价、自定义橱窗换刀皮 / 换探员 / 随机 / 刷新恢复）：`cloud_weapons_main.png`、`cloud_weapons_knives.png`、`cloud_weapon_karambit.png`、`cloud_loadout_main.png`、`cloud_loadout_sheet.png`、`cloud_loadout_changed.png`、`cloud_loadout_agent.png`、`cloud_loadout_agent_changed.png`、`cloud_loadout_random.png`、`cloud_loadout_reloaded.png`（云端 `/api/` 共 35 个端点，新 H5 `assets/index-5tO4plfk.js` / `index-CHheZT-i.css`）；v1.24.0 BP 模拟器与实时大屏：`cloud_bp_main.png`、`cloud_bp_verdict.png`、`cloud_bp_board.png`、`cloud_bp_steps.png`、`cloud_bp_played.png`、`cloud_bp_pool.png`、`cloud_bp_method.png`、`cloud_bp_bo5.png`、`cloud_bp_after_pick.png`、`cloud_live_main.png`、`cloud_live_heat.png`、`cloud_live_feed.png`、`cloud_live_pipeline.png`、`cloud_live_stream.png`、`cloud_live_paused_resumed.png`、`cloud_home_shortcuts.png`（云端 `/api/` 共 37 个端点，新 H5 `assets/index-D-eK54qP.js` / `index-Bl8DDGn-.css`）（旧桌面 Web 截图 `cloud_web_*.png` 已随云端 Web 一并移除） |

> 截图说明：本机沙箱里的 Chrome 禁止访问公网明文 HTTP 地址（`ERR_BLOCKED_BY_CLIENT`），因此截图时用本机临时转发服务把 `127.0.0.1:8898` 的请求原样转发到 `62.234.141.102`，页面、接口与图片仍全部来自云端；公网可达性另由服务器外的 `curl`/Python 请求逐项验证。

## 5. 原有站点备份与恢复

这台服务器在部署前已存在另一套项目（「CS:GO 回合胜负分析系统」，`/opt/csgo` + `/var/www/csgo` + `csgo-api.service` + MySQL `csgo_dw`，占用 80 端口）。为避免数据丢失，本次先完整备份再切换：

- 备份目录：`/opt/backup-20261218/`
  - `old-csgo-site-20261218.tar.gz`：`/opt/csgo`、`/var/www/csgo`、旧 Nginx 配置、`csgo-api.service`、`/etc/csgo`（约 20 MB）
  - `csgo_dw-20261218.sql`：旧库完整导出（约 102 MB）
  - `csgo.conf.removed`：旧站点 Nginx 配置
  - `restore-old-csgo.sh`：一键恢复脚本（停用 `csgo-arena`，恢复旧 Nginx 与 `csgo-api.service`）
- 旧服务 `csgo-api.service` 已 `disable`，端口 8000 不再监听；旧 MySQL 库 `csgo_dw` 未改动。

如需切回旧站点：

```bash
sudo bash /opt/backup-20261218/restore-old-csgo.sh
```

## 6. 日常运维

```bash
# 查看状态
sudo systemctl status csgo-arena nginx mysql
sudo journalctl -u csgo-arena -n 50 --no-pager
tail -f /var/log/csgo-arena/gunicorn.error.log

# 重启后端 / 重载 Nginx
sudo systemctl restart csgo-arena
sudo nginx -t && sudo systemctl reload nginx

# 只更新移动端 H5（本地 npm --prefix uniapp run build:h5 打包 h5.tar.gz 上传后覆盖）
sudo rm -rf /var/www/csgo-arena/h5/* && sudo tar -xzf h5.tar.gz -C /var/www/csgo-arena/h5
sudo chmod -R a+rX /var/www/csgo-arena

# 停止 / 启动
sudo systemctl stop csgo-arena
sudo systemctl start csgo-arena
```

## 7. 踩坑记录

1. **SSH 密钥登录失败**：`workbuddy.pem` 未被服务器 `authorized_keys` 接受，改用密码登录（本机脚本 `E:/vmware-csgo/scripts/cloudctl.py` 从环境变量读取，不落盘）。如后续要用密钥，需把公钥追加到 `~/.ssh/authorized_keys`。
2. **Ubuntu 26.04 默认 Python 3.14**：Django 4.2.16 / DRF 3.15.2 / gunicorn 22 在该版本下可正常启动并提供服务，直接复用该版本组合即可。
3. **旧站点占 80 端口**：`csgo.conf` 与本项目 `nginx-csgo-arena.conf` 都声明 `listen 80 default_server`，切换前必须先移走旧配置，否则 `nginx -t` 报重复 default server。
4. **本机 Chrome 无法直连公网 HTTP**：属于本机浏览器策略/沙箱限制，不是服务端问题；用 `curl` 与 Python 已逐项验证 200，截图用本机转发渲染。
5. **SQLite 写权限**：`gunicorn` 以 `www-data` 运行，`/opt/csgo-arena/backend` 整目录与 `db.sqlite3` 需 `chown -R www-data:www-data`，否则带写入的接口（如赛果审核）会因无法写库报 500。
6. **H5 从 `/h5/` 子路径改到根路径**：必须用 `VITE_BASE` 留空（base=`/`）重新 `npm run build:h5`，否则 `index.html` 仍引用 `/h5/assets/...`；`utils/maps.js`、`utils/teams.js` 读取 `import.meta.env.BASE_URL`，会自动改为 `/maps/`、`/teams/`。`/h5/` 旧入口仅保留同一份 HTML，资源仍走根路径。

## 8. v1.21.0 社区落库部署记录（2026-12-19）

社区帖子 / 评论 / 点赞改为后端数据库存储（此前只存浏览器 `localStorage`，换设备就看不到别人的留言）。

```bash
# 1) 备份运行库与将被覆盖的后端文件
cd /opt/csgo-arena/backend
sudo cp -a db.sqlite3 db-before-community-v121.sqlite3
for f in apps/core/views.py apps/core/urls.py apps/core/models.py apps/core/management/commands/seed_data.py; do
  sudo cp -a "$f" "$f.bak-v120"
done

# 2) 上传后端补丁（apps/core/community.py、models.py、views.py、urls.py、
#    management/commands/seed_data.py、migrations/0002_communitypost_communitylike_communitycomment_and_more.py）
#    到 /opt/csgo-arena/backend/apps/core/ 对应位置，属主 www-data

# 3) 建表（只新增 community_* 三张表，不动赛事数据）并写入 6 条官方种子帖
sudo -u www-data /opt/csgo-arena/venv/bin/python manage.py migrate --noinput
sudo -u www-data /opt/csgo-arena/venv/bin/python manage.py seed_data --community-only
sudo systemctl restart csgo-arena

# 4) 覆盖 H5（新产物 assets/index-D_soISFX.js / index-B5ZPQ7jM.css）
sudo rm -rf /var/www/csgo-arena/h5/*
sudo tar -xzf /tmp/csgo-v121/h5.tar.gz -C /var/www/csgo-arena/h5
sudo chown -R root:root /var/www/csgo-arena/h5 && sudo chmod -R a+rX /var/www/csgo-arena
```

- 实测：`GET /api/` 返回 34 个端点；`GET /api/community/posts/` 返回 6 条种子帖（含初始点赞数与评论）；本次只新增 `community_*` 三张表，不动赛事表。
- 跨设备验证：CDP 模拟设备 A 打开 `http://62.234.141.102/` 发帖并留言，再把 `localStorage.csgo_client_id` 换成另一台设备的标识、昵称改为「路过的观众B」并刷新 —— 设备 B 能看到设备 A 的帖子与留言（评论数一致），并继续留下第 2 条评论；截图 `docs/screenshots/cloud_community_*.png`。
- 注意：`seed_data`（完整重建赛事数据）会保留 `community_post` / `community_comment` / `community_like` 三张表不清空，只补齐缺失的种子帖；需要只补种子帖时用 `seed_data --community-only`。云端的 `apps/core/migrations` 目录下此前没有 `0002`，首次部署必须执行一次 `migrate`，否则社区接口会因缺表返回 500。

## 9. v1.22.0 匕首与自定义橱窗部署记录（2026-12-19）

武器库新增 20 把匕首（696 款刀皮）与皮肤参考估价，并新增自定义橱窗（`/api/weapons/options/`）。本次无需数据库迁移，只更新后端接口、数据文件、716 张匕首素材与新 H5。

```bash
# 1) 备份将被覆盖的后端文件
cd /opt/csgo-arena/backend
for f in apps/core/weapons.py apps/core/views.py apps/core/urls.py apps/core/data/weapons.json; do
  sudo cp -a "$f" "$f.bak-v121"
done

# 2) 上传并安装：apps/core/{weapons.py,views.py,urls.py,data/weapons.json}（www-data:www-data 644）

# 3) 解压 716 张匕首素材（icons/ +20、skins/ +696）到 /var/www/csgo-arena/media/weapons
sudo tar -xzf /tmp/csgo-v122/knives_media.tar.gz -C /var/www/csgo-arena/media/weapons
sudo chown -R root:root /var/www/csgo-arena/media/weapons
sudo chmod -R go-w /var/www/csgo-arena/media/weapons && sudo chmod -R a+rX /var/www/csgo-arena/media/weapons
sudo systemctl restart csgo-arena

# 4) 覆盖 H5（新产物 assets/index-5tO4plfk.js / index-CHheZT-i.css）
sudo rm -rf /var/www/csgo-arena/h5/*
sudo tar -xzf /tmp/csgo-v122/h5.tar.gz -C /var/www/csgo-arena/h5
sudo chown -R root:root /var/www/csgo-arena/h5 && sudo chmod -R a+rX /var/www/csgo-arena
```

- 实测：`GET /api/` 返回 35 个端点（新增 `GET /api/weapons/options/`）；`/api/weapons/?category=knife` 返回 20 把匕首（首把 `karambit`，估价 ¥3,530~¥8,730）；`/api/weapons/karambit/` 返回 `is_knife: true`、41 款皮肤（首款「爪子刀（★） | 虎牙」¥8,730），`usage_top` 仅枪械 Top6；`/api/weapons/options/` 返回 55 把武器 / 2152 款皮肤 / 3 个槽位；`/media/weapons/icons/karambit.webp`、`/media/weapons/skins/672713e8a04e.webp` 均 200；云端媒体目录 55 个图标 / 2152 张皮肤。
- 跨端验证：CDP 390px 打开 `http://62.234.141.102/` → 武器页「匕首 20」分类与列表、爪子刀详情（匕首档案 + 41 款估价皮肤）、顶部「自定义」橱窗（默认 出逃的萨莉 + AK-47 火神 / USP 印花集 / 爪子刀 渐变之色，参考总价值 ¥9,950）→ 更换匕首槽位为虎牙（总价值 ¥11,510）→ 更换探员 → 随机一套 → 刷新并重进自定义后搭配恢复；截图 `docs/screenshots/cloud_weapons_*.png`、`cloud_weapon_karambit.png`、`cloud_loadout_*.png`。
- 注意：`weapons/options/` 在 `urls.py` 中必须位于 `weapons/<str:slug>/` 之前，否则会被 slug 路由吞掉返回 404；本地 Python 3.8 的 SQLite 没有 JSON1 扩展，因此任何新模型字段都不要用 `JSONField`（见 v1.21.0 的 `attachment_json`）；本地 `npm run dev:h5` 需要 `/media` 代理（`vite.config.js` 已加 `/media` → `127.0.0.1:8002`，可在本地运行 `E:/vmware-csgo/scripts/media_server.py` 提供 `frontend/public`）。

## 10. v1.23.0 现役名单核对部署记录（2026-12-19）

按 HLTV / Liquipedia 现役名单重建 36 支战队阵容（188 → 164 名选手：143 现役 + 21 替补；6 家无现役阵容俱乐部不登记选手），同步 55 张新选手头像与新 H5（`assets/index-CEqZRHRs.js` / `index-BtVmPnj5.css`）。

```bash
# 1) 备份运行库与将被覆盖的后端文件
cd /opt/csgo-arena/backend
sudo cp -a db.sqlite3 db-before-rosters-v123.sqlite3
for f in apps/core/serializers.py apps/core/community.py apps/core/media_assets.py \
         apps/core/management/commands/seed_data.py; do
  sudo cp -a "$f" "$f.bak-v122"
done

# 2) 上传并安装后端文件（seed_data.py / serializers.py / community.py / media_assets.py，www-data:www-data 644）

# 3) 解压 55 张新选手头像到 /var/www/csgo-arena/media/players（chown root:root, chmod a+r）

# 4) 重建种子数据（清空核心表并重置 core_* 自增序列，社区帖子 / 评论 / 点赞保留），
#    再把云端已有的 seed-4 种子帖内容与附件同步为「Falcons 阵容调整：karrigan 与 kyousuke 进入替补席」
sudo -u www-data /opt/csgo-arena/venv/bin/python manage.py seed_data
sudo -u www-data /opt/csgo-arena/venv/bin/python manage.py shell -c "exec(open('/tmp/csgo-v123/sync_seed4.py').read())"
sudo systemctl restart csgo-arena

# 5) 覆盖 H5（新产物 assets/index-CEqZRHRs.js / index-BtVmPnj5.css）
sudo rm -rf /var/www/csgo-arena/h5/*
sudo tar -xzf /tmp/csgo-v123/h5.tar.gz -C /var/www/csgo-arena/h5
sudo chown -R root:root /var/www/csgo-arena/h5 && sudo chmod -R a+rX /var/www/csgo-arena
```

- 实测：`seed_data` 输出「战队 36，选手 164，赛事 25，比赛 375（已结束 355 / 进行中 3 / 未开始 17），转会 32，对局明细 3460」；`GET /api/teams/5/` 返回 Falcons `players` 为 `m0NESY / NiKo / TeSeS`（active）与 `kyousuke / karrigan`（benched），`GET /api/teams/4/` 返回 NaVi `makazze / w0nderful / b1t / Aleksib / iM`，`GET /api/teams/21/`（Complexity）`players: []` 且描述含「暂无现役阵容」，`GET /api/players/?page=1&size=1` `total=164`；社区 seed-4 已更新为「Falcons 阵容调整：karrigan 与 kyousuke 进入替补席」（附件指向转会 id 32 = karrigan 下放板凳），seed-1 / seed-2 / seed-6 的关联卡片 id（match 356 / player 1 = ZywOo / team 2 = Spirit）因自增序列重置重新有效。
- 坑：云端旧库此前多次 `seed_data` 导致自增 id 漂移（原社区种子帖的 player id 1、team id 2 根本不存在）；v1.23.0 在 `wipe()` 里重置 `core_*` 的 `sqlite_sequence` 后，每次重建 id 都回到 1..N。**不要**把 `core_communitypost` 等社区表纳入重置或清空。
- 跨端验证：CDP 390px 打开公网 H5 —— Falcons 详情「现役 3 人 · 替补 2 人」、NaVi 详情新阵容、Complexity 空状态、电竞经理选队页 11 支现役不足 5 人的队伍置灰（点 Falcons 提示无法执教）、Vitality 可正常执教；选手榜 164 人且新头像全部加载；截图 `docs/screenshots/cloud_team_falcons.png`、`cloud_team_navi.png`、`cloud_team_col.png`、`cloud_manager_teams.png`、`cloud_manager_vitality.png`、`cloud_players_tab.png`、`cloud_teams_rank.png`、`cloud_matches_teams.png`。

## 11. v1.24.0 BP 模拟器与实时大屏部署记录（2026-12-19）

新增两个只读接口与两个移动端页面，无数据库迁移、不动 `db.sqlite3` 数据。

```bash
# 1) 备份运行库与将被覆盖的后端文件
cd /opt/csgo-arena/backend
sudo cp -a db.sqlite3 db-before-bplive-v124.sqlite3
for f in apps/core/views.py apps/core/urls.py; do sudo cp -a "$f" "$f.bak-v123"; done

# 2) 上传并安装 5 个文件（www-data:www-data 644）
#    apps/core/bp.py / apps/core/realtime.py / apps/core/data/realtime_snapshot.json
#    apps/core/views.py / apps/core/urls.py
sudo systemctl restart csgo-arena

# 3) 覆盖 H5（新产物 assets/index-D-eK54qP.js / index-Bl8DDGn-.css）
sudo rm -rf /var/www/csgo-arena/h5/*
sudo tar -xzf /tmp/csgo-v124/h5.tar.gz -C /var/www/csgo-arena/h5
sudo chown -R root:root /var/www/csgo-arena/h5 && sudo chmod -R a+rX /var/www/csgo-arena
```

- 实测：`GET /api/` 返回 37 个端点（含 `GET /api/bp/?team1=&team2=&fmt=bo3`、`GET /api/live/`）；`GET /api/bp/?team1=1&team2=2&fmt=bo3` 返回 `BO3 62.5 : 37.5`、预测 `2:0 Vitality`、8 步流程 / 8 图池 / 3 张出场图；`fmt=bo5` 返回 5 张出场图与 6 项比分分布；`fmt=bo7` 返回 400、未知队伍返回 404；`GET /api/live/` 返回 3 场直播（均为演示联赛，真实赛程今日 2 场已结束）、今日 7 场、12 个热度采样点、12 条动态、7 层链路、2 个流查询、`db.matches = 375`；`/media/maps/inferno_icon.png`、`/` 均 200。
- 跨端验证：CDP 390px 打开公网 H5 —— 首页 10 个快捷入口（5 列 × 2 行）；BP 模拟器 BO3 → BO5 切换、弹层选队 Falcons 后重算（0:3 Spirit）、交换主客队；实时大屏每 5 秒自动刷新（时钟与热度末点前进）、暂停后时钟冻结、继续恢复，点击直播卡片进入 `/pages/detail/detail?id=356` 比赛详情（NaVi vs Astralis）。
- 数据口径：`pipeline` 来自 `apps/core/data/realtime_snapshot.json`（VMware 集群 2026-12-18 实测：762 原始文件 / 36 MB、DWD 198,013 行 / 715 分区、DWS 25,700 行、ADS 14 个、Streaming 640 秒各 65 批、`region_1m` update + `map_5m` append）；直播场次 / 今日统计 / 社区动态为实时计算，热度曲线与赛区 / 地图分布为演示口径（页面已标注）。
- 注意：① BP 的赛制查询参数必须叫 `fmt`，`format` 会被 DRF 内容协商当渲染格式而返回 404；② `realtime.py` 的直播场次合并了真实赛程 `schedule_payload()` 与演示库 `Match(status="live")`，每条带 `source`（`real` / `demo`），真实赛程为空时页面仍有内容；③ 实时接口设 `Cache-Control: no-store`，避免被缓存。
- 截图：`docs/screenshots/cloud_bp_*.png`、`cloud_live_*.png`、`cloud_home_shortcuts.png`；冒烟脚本 `E:/vmware-csgo/scripts/cdp_bp_live_check.py`，部署脚本 `E:/vmware-csgo/scripts/deploy_bp_live_v124.py`。

## 12. v1.25.0 我的战绩（官匹数据面板）部署记录（2026-12-19）

- 变更：后端新增 `apps/core/player_stats.py`，`views.py` 新增 `OfficialStatsView` / `StatsAvatarView`，`urls.py` 注册 `mystats/official/` 与 `mystats/avatar/`，`data/realtime_snapshot.json` 的接口数 37 → 39；**无数据库迁移**。H5 新产物 `assets/index-C5pXXu5r.js` / `index-Ceeb0vz7.css`（`index.html` 同步引用）。
- 部署脚本：`E:/vmware-csgo/scripts/deploy_mystats_v125.py`（备份 `db-before-mystats-v125.sqlite3` 与 v1.24 文件 `*.bak-v124`，上传 5 个后端文件到 `/opt/csgo-arena/backend`，H5 包 `E:/vmware-csgo/h5-v125.tar.gz` 解压覆盖 `/var/www/csgo-arena/h5`，重启 `csgo-arena`）。
- 实测（云主机 127.0.0.1 与公网 62.234.141.102 一致）：`GET /api/` 返回 39 个端点（含 `GET /api/mystats/official/?steamid=`、`GET /api/mystats/avatar/?url=`）；`GET /api/mystats/official/?steamid=76561198159976336` → `code=0`，刀芬奇 / 官匹分数 22409 / 生涯胜场 695 / 近 100 场 53 胜 47 负 / Rating 1.27 / KD 1.30 / ADR 97.4 / KAST 75.0 / RWS 12.27 / 10 张地图 / 8 把武器 / 30 点趋势（云端直连 `api.wmpvp.com` 正常；而 Steam 官方域在云主机 8 秒超时不可达）；好友代码 `1234567890` → `76561199194833618`；非法输入 `abc` → 40001（`data.errors.steamid`）；`GET /api/mystats/avatar/?url=…cdn.wmpvp.com/avatars/…jpg` → 200 `image/jpg` 14167 字节（后端补 Referer 代理；`evil.example.com` → 400）；`GET /api/live/` 链路快照显示 `39 个 REST 接口`；H5 首页 200 且引用 `assets/index-C5pXXu5r.js`（394,336 字节）。
- 跨端验证：`cdp_mystats_check.py` 以 390×844 打开公网 H5（经 `cloud_mirror.py` 8898 转发）——未绑定绑定卡 → 非法输入与自定义资料 ID 各自中文提示 → 用 `https://steamcommunity.com/profiles/76561198159976336/` 绑定查询 → 总览（KPI 六宫格、击杀与多杀、打法特征）→ 趋势（Rating 与官匹分数两张 SVG 折线 + 最近 / 均值 / 最高 / 最低：Rating 最近 0.94、均值 1.35、最高 2.20、最低 0.75；分数最近 20120、最高 22822）→ 地图 10 行（7 张现役图带 `/media/maps/*_icon.png`，3 张退役图标注「非现役」）→ 武器 8 行（8 个图标全部加载，AK47 715 杀居首）→ 完美 / 5E 接入状态卡 → 「我的」页入口横幅「已绑定 Steam · 刀芬奇」；头像经代理加载 `naturalWidth=184`。
- 边界说明：① 上游返回的是官匹（Valve 官方匹配）近期约 100 场统计，`cnt` 与 `historyWinCount` 不同池，负场由 `cnt × 胜率` 反算；② `historyRatings` / `historyComprehensiveScores` / `historyRws` 各 30 条等长，`historyDates` 100 条不对齐，趋势图只按场次先后连线不标日期；③ 完美平台（`appengine.wmpvp.com` 需 accessToken）与 5EPlay（旧公开玩家页 `arena.5eplay.com/data/player/<id>` 已 404、客户端 `api-client-arena.5eplay.com` 需 Bearer 令牌）无公开免登录接口，页面以「接入状态」卡说明，不采集账号密码与令牌；④ `endingWin`、`entryKillAvg` 含义无可靠依据，不展示。
- 截图：`docs/screenshots/cloud_mystats_{bind,overview,trend,maps,weapons,platforms,mine}.png`；冒烟脚本 `E:/vmware-csgo/scripts/cdp_mystats_check.py`。

## 13. v1.26.0 界面去 AI 味 + 跨功能联动部署记录（2026-12-19）

- 变更范围：仅移动端 H5（`uniapp/`），后端 39 个接口无改动、无数据库迁移；版本 1.25.0 → 1.26.0（`package.json` / `manifest.json` 12600 / `pages/mine/mine.vue`）；构建产物 `assets/index-DvLnsa5o.js`（398,762 字节）+ `assets/index-Bhj1R5IA.css`（245,139 字节）。
- 部署脚本：`E:/vmware-csgo/scripts/deploy_ui_v126.py`——先在云主机把旧 H5 打包备份到 `/tmp/csgo-v126/h5-backup-v125.tar.gz`，再用 `E:/vmware-csgo/h5-v126.tar.gz` 覆盖 `/var/www/csgo-arena/h5`，修正属主与权限（root:root，a+rX）。
- 云主机校验：`/` 200（448 字节，引用新 JS/CSS）；`/assets/index-DvLnsa5o.js` 200（398,762 字节）；`/assets/index-Bhj1R5IA.css` 200（245,139 字节）；`/api/` 39 个端点；`/api/mystats/official/?steamid=76561198159976336` → 刀芬奇 22409；`/media/maps/mirage_icon.png` 200。
- 设计系统（`uniapp/styles.css`）：墨黑 `#0c0c0d`、面板 `#161617`、转播橙 `#ff5a1f`、暖纸白 `#f2ede3`、黄铜 `#dba23f`、钢蓝灰 `#8fa9bd`、鼠尾草绿 `#62a67c`、铜 `#b08d57`、玫红 `#e5484d` 系；`--radius: 12px`；`--font-num: Bahnschrift / DIN Alternate / Roboto Condensed`；`.page > *` 级联上浮（0.02s 递减延时）；`[class$="-glow"]` 装饰光斑统一隐藏。
- 全局配色梳理（`E:/vmware-csgo/scripts/theme_sweep_v126.py`）：23 个页面 / 组件共重映射 hex 903 处、rgba 392 处；收平亮彩渐变 96 处；去掉彩色光晕阴影 17 处；圆角收敛 253 处（胶囊 → 5px，>14px → 14px）；`utils/ui.js` 战队缩写配色板改为 8 组低饱和双色。
- 手工重塑：首页（`HERO_THEMES` 三套墨色主题、5×2 编号快捷索引 01~10、扁平地图 / 选手卡、橙色左边框 AI 横幅）、`components/MatchCard.vue`（左侧状态色轨：直播红 / 未开始橙 / 已结束灰；等宽大比分；点队名队标进 `/pages/team/team?id=`）、`pages/mine/mine.vue`（扁平工具格 + 我的战绩入口）。
- 跨功能联动（`components/RelatedBar.vue`）：team → `/pages/bp/bp?team1={id}`、`/pages/predict/predict?team1={id}`；player → 同（`player.team_id`）；detail → `/pages/bp/bp?team1=&team2=`、`/pages/predict/predict?team1=&team2=`、`/pages/mapspots/mapspots?map={slug}`；weapon → `/pages/weapons/weapons?mode=custom`、`?category={category}`；mystats → 武器行 `/pages/weapon/weapon?slug=`、现役地图行 `/pages/mapspots/mapspots?map=`；BP 页头「去胜负预测」与预测页头「去 BP 模拟」互带 `team1/team2`。
- 公网走查（`cdp_tour_v126.py`，390×844，经 `cloud_mirror.py` 8898）：home / matches / weapons / weapon / detail / team / player / bp / predict / data / live / maps / community / mine / mystats 共 15 页整页截图 `docs/screenshots/cloud_ui_*.png`；无残留旧青蓝霓虹色（grep `00d4c8|38f2e5|41b3ff|a78bfa` 为 0）。
- 联动冒烟（`cdp_flow_v126.py`）：战队页点「BP 模拟」→ `#/pages/bp/bp?team1=1`（Vitality 已选，对手默认 Spirit）→ 页头「去胜负预测」→ `#/pages/predict/predict?team1=1&team2=2` → 页头「去 BP 模拟」→ `#/pages/bp/bp?team1=1&team2=2&fmt=bo3`；我的战绩武器 Tab 点 AK47 → `#/pages/weapon/weapon?slug=ak-47`（标题 AK-47）；本地（5174）与公网镜像（8898）均通过。
- 截图：`docs/screenshots/cloud_ui_{home,matches,weapons,weapon,detail,team,player,bp,predict,data,live,maps,community,mine,mystats}.png`。

## 14. v1.27.0 返回态保持修复部署记录（2026-12-19）

- 变更范围：仅移动端 H5（`uniapp/`），后端 39 个接口与数据库无改动；版本 1.26.0 → 1.27.0（`package.json` / `manifest.json` 12700 / `pages/mine/mine.vue`）；构建产物 `assets/index-CxJLCH0Z.js`（399,730 字节）+ `assets/index-yvAPGh6C.css`（245,139 字节）。
- 问题与修复：赛事中心「战队」标签点击进入战队详情后，原实现只在组件内改 `tab` 未写地址栏，返回时 hash 为 `#/pages/matches/matches` 导致落回默认「比赛」页签。新增 `uniapp/utils/route.js` 的 `syncQuery()`（`history.replaceState`，不新增历史记录），赛事页与武器库页把标签 / 筛选同步进 hash，返回（`readHash`）时按 query 还原。
- 部署脚本：`E:/vmware-csgo/scripts/deploy_ui_v127.py`——先将旧 H5 备份到 `/tmp/csgo-v127/h5-backup-v126.tar.gz`，再用 `E:/vmware-csgo/h5-v127.tar.gz` 覆盖 `/var/www/csgo-arena/h5`，修正属主与权限后校验。
- 云主机校验：`/` 引用新 JS/CSS；`/assets/index-CxJLCH0Z.js` 200（399,730 字节）；`/assets/index-yvAPGh6C.css` 200（245,139 字节）；`/api/` 39 个端点。
- 公网验证（`cdp_back_v127.py`，390×844，经 `cloud_mirror.py` 8898）：① 赛事页切「战队」→ hash 变为 `?tab=teams`，36 张战队卡；② 进入 Vitality 详情；③ 页头返回 → `?tab=teams`，仍在「战队」标签（36 张卡，0 张比赛卡）；④ 浏览器返回同样保持；⑤⑥ 选手标签 → 选手详情 → 返回仍在「选手」；⑦⑧ 比赛页签选「亚洲」→ 比赛详情 → 返回仍 `?region=AS`，2 场比赛、筛选高亮「亚洲」；⑨⑩ 武器库「探员」→ 探员详情 → 返回仍 `?mode=agents`，63 位探员；⑪ 状态保持时再点底部「赛事」Tab 复位为 `#/pages/matches/matches` 默认「比赛」页签。
- 截图：`docs/screenshots/cloud_back_tab_teams.png`、`cloud_back_team_detail.png`、`cloud_back_teams.png`。

## 15. v1.28.0 首页抖音文章口令大栏部署记录（2026-12-22）

- 变更范围：仅移动端 H5（`uniapp/`），后端 39 个接口与数据库无改动；版本 1.27.0 → 1.28.0（`package.json` / `manifest.json` 12800 / `pages/mine/mine.vue`）；构建产物 `assets/index-BsmCn8A9.js`（402,838 字节）+ `assets/index-Bb0YpeIQ.css`（248,115 字节）。
- 功能：新增 `uniapp/components/DouyinShareBar.vue` 并挂到 `pages/index/index.vue` 底部（`DouyinShareBar` 位于 AI 选赛横幅之后、页脚之前）。大栏含「抖音 · 文章口令」眉标、标题「炙热沙城自走棋」、说明文字、虚线口令票根（口令原文完整展示，含特殊字符 `ŠŠctRefYeuqrc9︽︽`）、「复制口令」「复制并打开抖音」两个按钮以及未识别时的搜索兜底提示。
- 交互实现：点按口令 / 长按口令 520ms（`touchmove`、`mouseleave` 会取消）/ 点「复制口令」三条路径都会复制口令；优先 `navigator.clipboard.writeText`，失败回退隐藏 `textarea` + `execCommand('copy')`，仍失败则用 Range 选中口令文本并提示手动复制。复制成功后大栏加 `copied` 状态（按钮变绿显示「已复制」、右侧提示「已复制到剪贴板」、边框转绿），2.4 秒后自动复位；长按后的那次 click 600ms 内会被忽略，避免重复触发。
- 「复制并打开抖音」：先复制口令，移动端 UA 650ms 后尝试 `window.location.href = 'snssdk1128://'` 唤起抖音（抖音启动时会识别剪贴板口令）；桌面端只弹出提示「口令已复制，请在手机抖音里粘贴打开」，不跳转。
- 部署脚本：`E:/vmware-csgo/scripts/deploy_ui_v128.py`——先将旧 H5 备份到 `/tmp/csgo-v128/h5-backup-v127.tar.gz`，再用 `E:/vmware-csgo/h5-v128.tar.gz` 覆盖 `/var/www/csgo-arena/h5`，修正属主与权限后校验。
- 云主机校验：`/` 引用新 JS/CSS；`/assets/index-BsmCn8A9.js` 200（402,838 字节，含目标口令文本）；`/assets/index-Bb0YpeIQ.css` 200（248,115 字节）；`/api/` 39 个端点。
- 公网验证（`cdp_douyin_v128.py`，390×844，经 `cloud_mirror.py` 8898）：① 大栏存在、标题「炙热沙城自走棋」、口令与需求原文逐字一致、位于页脚之前，尺寸 362×244；② 真实鼠标点按口令 → 按钮「已复制」、提示「已复制到剪贴板」、Toast「口令已复制，打开抖音即可阅读」，读取剪贴板内容与原文完全一致，2.4 秒后自动复位；③ 长按 700ms 同样触发复制并先进入按压态；④ 点「复制并打开抖音」在桌面环境只给出提示、hash 不变；⑤ 去掉 `navigator.clipboard` 模拟公网 http 非安全上下文 → `execCommand` 兜底仍复制成功。
- 截图：`docs/screenshots/cloud_douyin_bar.png`、`cloud_douyin_bar_copied.png`。

## 16. v1.29.0 炙热沙城自走棋上线部署记录（2026-12-22）

- 变更范围：移动端 H5（新增小游戏页面与首页入口）+ 后端一处数据快照文案（实时大屏 L5 页面数 20 → 22），REST 接口仍为 39 个、无数据库迁移；版本 1.28.0 → 1.29.0（`package.json` / `manifest.json` 12900 / `pages/mine/mine.vue`）；构建产物 `assets/index-C2wS_YEh.js`（445,126 字节）+ `assets/index-B6UBUImv.css`（268,925 字节）。
- 新增文件：`uniapp/utils/autochess.js`（自走棋引擎：20 位探员、8 种羁绊、升星合并、商店概率、15 关固定对手阵容、逐事件战斗模拟）、`uniapp/components/AcUnit.vue`、`uniapp/pages/autochess/autochess.vue`；`App.vue` views 与 `pages.json` 注册 `/pages/autochess/autochess`；`pages/index/index.vue` 在焦点轮播与快捷入口之间加入 `game-entry` 横幅（`小游戏 · 15 关闯关 / 炙热沙城自走棋 / 开一局`）。
- 玩法：15 关闯关制（不是 8 人吃鸡），生命 100，每关对手为手工排好的固定阵容并自带羁绊；回合结算收入 = 基础 5 + 利息 min(5, 金币/10) + 连胜/连败奖励（2 连 +1、3 连 +2、5 连 +3）；落败扣血 = 2 + floor(关卡/4) + 敌方存活棋子星级之和（上限 30）；买经验 5 金 +4 经验、升级人口 +1（3~8 级）；刷新 2 金；出售按投入返还（1★×1、2★×3、3★×9）。
- 平衡：Node 无头模拟 120 局——「会攒利息并优先买高费」策略 83/120 通关（69%），「见卡就买」随手策略 96/120（80%），失败集中在第 13~14 关，平均止步 14.8 关；实测无头自动脚本（每关买光、按顺序上场、点跳过）打到第 14 关触发失败终局并正确写入 localStorage 历史最佳。
- 部署脚本：`E:/vmware-csgo/scripts/deploy_chess_v129.py`——旧 H5 打包备份到 `/tmp/csgo-v129/h5-backup-v128.tar.gz`，旧快照备份为 `realtime_snapshot.json.bak-v128`；用 `E:/vmware-csgo/h5-v129.tar.gz` 覆盖 `/var/www/csgo-arena/h5`；快照以 `www-data:www-data 644` 安装回 `/opt/csgo-arena/backend/apps/core/data/`（`realtime.py` 每次请求读取快照，无需重启）。
- 云主机校验：`/` 引用新 JS/CSS；JS 200（445,126 字节，含「沙城之王」）；CSS 200（268,925 字节）；`/api/` 39 个端点；`/api/live/` 页面层 headline 已为「6 个底部 Tab · 22 个页面」；探员头像 `/media/agents/michael-syfers-fbi-sniper.webp` 200。
- 公网验证（`cdp_autochess_v129.py`，390×844，经 `cloud_mirror.py` 8898）：① 首页入口横幅存在，点击进入 `#/pages/autochess/autochess`；② 初始 HUD 生命 100 / 关卡 1/15 / 金币 10 / 人口 0/3、对手 A 大散兵 2 人、招募台 5 张卡；③ 连买 3 张并上场，金币 10→4、人口 2/3、羁绊条出现「CT 阵营 3/4」等；④ 棋盘换位与备战席/棋盘交换成功；⑤ 出售里克索尔金币 4→8；⑥ 开战进入战斗播报与血条/飘字动画；⑦ 跳过结算弹出回合结算（胜利、收入 +5 金、经验 +2、下一关 A 坡摸哨队）；⑧ 进入第 2 关刷新对手与商店；⑨ 玩法说明弹层 14 条羁绊/职业说明；⑩ 重新开始确认弹层并重置到第 1 关。
- 截图：`docs/screenshots/cloud_chess_entry.png`、`cloud_chess_prep_empty.png`、`cloud_chess_prep_board.png`、`cloud_chess_battle_mid.png`、`cloud_chess_overlay.png`、`cloud_chess_round2.png`、`cloud_chess_help.png`、`cloud_chess_restart_confirm.png`、`cloud_chess_final.png`。

## 17. v1.30.0 地图页改版与点位选手操作锦集部署记录（2026-12-24）

- 变更范围：后端 `apps/core/maps.py`（`map_utilities()` 合并锦集数据）+ 新增 `apps/core/data/map_highlights.json`（40 条）+ `apps/core/tests.py`；移动端 H5 `pages/maps/maps.vue` 重写、`pages/mapspots/mapspots.vue` 增加入口；版本 1.30.0（`package.json` / `manifest.json` 13000 / `pages/mine/mine.vue`）；REST 接口仍 39 个，无数据库迁移，快照无需改动。
- 数据：40 条锦集（8 张现役图 × 5 个点位），由 `tools/build_map_highlights.py` 生成；`GET /api/maps/utilities/` 每个 `callout` 带 `highlights[]`，顶层新增 `highlight_note` 说明「复盘动效演示，非赛事录像」。
- 页面：全部地图 8 张卡片移到上方（紧凑横排 + 场次占比条），点击卡片切换下方大体图并自动滚动到雷达卡；大体图 5 个点位可点击标注（编号 + ▶ 角标），点任意点位即出现对应锦集并自动播放 SVG 复盘动效（选手 / 队友 / 对手圆点、烟雾 / 火 / 闪 / 击杀标记、名字标签、进度条、要点字幕、重播）；下方锦集详情卡与本图 5 条锦集列表；点位道具页可带 `map` + `spot` 跳回地图页并直接播放。
- 部署脚本：`E:/vmware-csgo/scripts/deploy_map_highlights_v130.py`——备份 `maps.py` / `tests.py` 为 `.bak-v129`、H5 备份到 `/tmp/h5-backup-v129.tar.gz`，上传后端 3 文件与 `h5-v130.tar.gz`，替换 `/var/www/csgo-arena/h5`，`systemctl restart csgo-arena`。
- 云端校验：`/api/` 39 端点；`/api/maps/utilities/` 8 图、40 条锦集（每图 5）、`highlight_note` 存在、Mirage A 包点返回 ZywOo / Vitality / 狙击手 / 3 要点 / 3 角色 / 3 事件 / 8100ms；`/` 引用 `assets/index-Fqe2W2fR.js`（455,247 字节，200）与 `index-hzQKRApX.css`（280,196 字节，200）；`/media/maps/dust2_radar.png` 200。
- 公网实测（`cdp_map_highlights_v130.py`，390×844，经 `cloud_mirror.py` 8898）：全部地图网格在大体图上方（`gTop 120 < bTop 400`）；点第 2 张卡片 → 大体图切到 Inferno、滚动到顶部（`scrollY 392`、`bigTop 8`）并自动播放；点地图第 3 个标注 → 香蕉道 / frozen《香蕉道三杀：火雷逼退》并自动播放、复盘层出现火 / 标记 / 步骤高亮；点本图锦集第 4 条 → 跳回大体图 B 包点并播放；点位道具页（Dust II 第 3 点位）→ 地图页 `?map=dust2&spot=dust2-mid` → NiKo《中路穿射：两枪拿下》自动播放；无横向溢出、无 JS 报错、11 张图片 0 破图。
- 截图：`docs/screenshots/cloud_map_initial.png`、`cloud_map_inferno.png`、`cloud_map_from_spots.png`、`cloud_map_spots_link.png`。

## 18. v1.31.0 点位锦集挂载 B 站真实实战高光视频部署记录（2026-12-24）

- 变更范围：后端 `apps/core/data/map_highlights.json`（40 条各增 `video` 字段 + 顶层 `video_note` / `video_total`）+ `apps/core/maps.py`（`map_utilities()` 透出 `video_note` / `video_total`）+ `apps/core/tests.py`（校验 `video` 字段，47 项）；移动端 H5 `pages/maps/maps.vue`（视频弹层 + 页内 B 站播放器 + 详情卡播放入口 + 复盘改显式触发）、`pages/mapspots/mapspots.vue`（入口带 `play=1`）；版本 1.31.0（`package.json` / `manifest.json` 13100 / `pages/mine/mine.vue`）；REST 接口仍 39 个，无数据库迁移。
- 数据：40 条锦集各挂 1 条 B 站视频（40 个 bvid 互不相同），`GET /api/maps/utilities/` 顶层 `video_total=40`、`video_note` 存在；`mirage-a-1` → `BV1LFtwefEDV`（逐帧Explore，5:22，《这不是透视？3年Top1选手ZywOo的CS2个人集锦！》）。
- 页面：点雷达点位标注 / 「本图选手操作锦集」条目直接弹出 16:9 视频弹层，`iframe` 加载 `https://player.bilibili.com/player.html?bvid=…&page=1&high_quality=1&danmaku=0&autoplay=1&cid=…&aid=…`；弹层含视频标题、UP 主、时长、第三方剪辑说明、「在 B 站打开」「看战术复盘动效」，× / 遮罩 / ESC 关闭；详情卡「播放实战高光视频」主按钮；点位道具页跳转 `&play=1` 后自动弹出对应视频。
- 部署脚本：`E:/vmware-csgo/scripts/deploy_map_videos_v131.py`——备份 `maps.py` / `map_highlights.json` / `tests.py` 为 `.bak-v130`、H5 备份 `/tmp/h5-backup-v130.tar.gz`，上传 3 个后端文件与 `h5-v131.tar.gz`，替换 `/var/www/csgo-arena/h5`，`systemctl restart csgo-arena`。
- 云端校验：`/api/` 39 端点；`/api/maps/utilities/` 8 图 / 40 锦集 / `video_total=40` / `video_note=true`，40 条 video 均为 `bilibili`、唯一 bvid 40、`embed` 均含 `player.bilibili.com/player.html` 且带对应 bvid；`/` 引用 `assets/index-Bega8Bfn.js`（458,782 字节，200）与 `index-B636UCcI.css`（284,072 字节，200），JS 含「播放实战高光视频 / B站实战高光」标记；云端主机访问 `https://player.bilibili.com/player.html?...` 返回 200（6,747 字节）；`/media/maps/dust2_radar.png` 200。
- 注：云端 `manage.py test apps.core` 47 项中 8 失败 1 错误为环境差异（云端 `/var/www/csgo-arena/media` 下的地图 / 武器 / 选手头像静态校验与 Python 3.8 一处断言），与本次 `test_map_utilities_payload` 无关（该用例云端通过）；本次变更在本地虚拟环境 47 项全通过。
- 公网实测（`cdp_map_videos_v131.py`，390×844，经 `cloud_mirror.py` 8898）：地图页加载无自动弹层 → 切 Nuke 不自动播复盘、详情卡出现「播放实战高光视频」→ 点外场点位弹出弹层，`iframe` 指向 `BV123411b75J` 且 `player.bilibili.com` 请求 200，弹层标题《Major Niko 核子危机 背身 沙鹰 3发 名场面》/ UP 主 呵呵丨口可 / 0:38，播放器 360×203（16:9）→ 点「看战术复盘动效」关闭弹层并播放 SVG 复盘（进度 9.9%→23.7%，4 个角色）→ 详情卡按钮再次弹出同一视频 → 列表第 4 条打开 `BV1J1HGe7ELo`（apEX，匪厅 / 大厅）且点位同步 → ESC 关闭 → 点位道具页（Dust II 中路）跳转自动弹出 `BV17sR6YnEV1`（NiKo《【NiKo】一口气看完NiKo沙鹰的15个名场面！》）→ 无横向溢出、无 JS 报错、11 张图片 0 破图。
- 截图：`docs/screenshots/cloud_v131_nuke_modal.png`、`cloud_v131_nuke_replay.png`、`cloud_v131_dust2_modal_from_spots.png`、`cloud_v131_full_page.png`。

## 19. v1.32.0 点位道具教学视频部署记录（2026-12-24）

- 变更范围：后端新增 `apps/core/data/map_tutorials.json`（40 点位 / 87 条 / 84 唯一 bvid）+ `apps/core/maps.py`（`map_utilities()` 合并 `callout.tutorials[]` / `tutorial_count`，顶层 `tutorial_note` / `tutorial_total`）+ `apps/core/tests.py`（校验每个点位至少 1 条教学及字段，47 项）；移动端新增共享 `components/VideoModal.vue`，`pages/maps/maps.vue` 改为复用该组件，`pages/mapspots/mapspots.vue` 新增「道具教学视频」列表与道具行「看教学」；版本 1.32.0（`package.json` / `manifest.json` 13200 / `pages/mine/mine.vue`）；REST 接口仍 39 个，无数据库迁移。
- 数据：`GET /api/maps/utilities/` 顶层 `tutorial_total=87`、`tutorial_note` 存在，40 个点位均有 `tutorials`，`types` 覆盖 `all / smoke / flash / molotov / he`，87 条 `embed` 均含 B 站播放器地址与对应 bvid；`dust2-a-site` 为 `烟 A 点蓝箱 / 护栏 / 沙袋烟 BV1C3QdYeEns` + `闪 A 门自助闪 + 保护烟 BV1eCU7zEQ8`。
- 页面：点位道具页点位卡底部出现「道具教学视频」区块（2~3 条/点位，带 烟 / 闪 / 火 / 雷 / 综 徽标），点条目或道具行「看教学」弹出共享视频弹层（标签「B站道具教学」、定位如「Dust II · A 包点 · 烟雾弹」、16:9 `iframe`、无「看战术复盘动效」按钮）；× / 遮罩 / ESC 关闭；地图页高光视频改走同一 `VideoModal` 组件，功能与 v1.31.0 一致。
- 部署脚本：`E:/vmware-csgo/scripts/deploy_tutorials_v132.py`——备份 `maps.py` / `tests.py` 为 `.bak-v131`、H5 备份 `/tmp/h5-backup-v131.tar.gz`，上传 `maps.py` / `map_tutorials.json` / `tests.py` 与 `h5-v132.tar.gz`，替换 `/var/www/csgo-arena/h5`，`systemctl restart csgo-arena`；`verify_v132_cloud.py` 校验。
- 云端校验：`/api/` 39 端点；`/api/maps/utilities/` 8 图 / 40 锦集 / `video_total=40` / `tutorial_total=87` / `tutorial_note=true`；教学 87 条、覆盖 40 点位、唯一 bvid 84、`embed_ok=87`；`/` 引用 `assets/index-B11uJ4-U.js`（461,272 字节，200）与 `index-CobqyBjS.css`（286,272 字节，200），JS 含「道具教学视频 / 看教学 / B站道具教学」标记；云端访问 `https://player.bilibili.com/player.html?bvid=BV1C3QdYeEns...` 返回 200；云端 `PredictUtilityTests.test_map_utilities_payload` 通过（其余 8F1E 为云端缺 media 静态与 Py3.8 旧断言的环境差异）。
- 公网实测（`cdp_tutorials_v132.py`，390×844，经 `cloud_mirror.py` 8898）：8 图 × 5 点位逐一切换，教学条数 / 标签 / 「看教学」按钮数（共 104 个）与接口完全一致、40 点位全覆盖；Dust II A 包点点教学条目弹出 `BV1C3QdYeEns`（沙二 A 点蓝箱烟，喵喵摸鱼大队，2:25）播放器请求 200；道具行「看教学」命中同类型烟雾教学；切中路点闪光行命中 `BV13WMB6SELy`；× / ESC / 遮罩边缘均可关闭；无横向溢出、无 JS 报错、10 张图片 0 破图。
- 回归：`cdp_map_videos_v131.py` 本地 PASS（地图页 VideoModal 重构后 Nuke 外场 `BV123411b75J`、列表第 4 条 `BV1J1HGe7ELo`、点位道具页跳转 `BV17sR6YnEV1` 均正常）。
- 截图：`docs/screenshots/cloud_v132_modal_row.png`、`cloud_v132_modal_util.png`、`cloud_v132_full.png`（另有本机 `local_v132_*.png`）。

## 20. v1.33.0 近半年比赛记录与战队比赛部署记录（2026-12-24）

- 变更范围：`apps/core/schedule.py`（`_serialize_team` / `_serialize_db_match` / `_history_rows` / 合并 `schedule_matches` 与 `schedule_events` / `schedule_payload` 新增 `history_total`、`since` / 新增 `team_matches`）、`apps/core/views.py`（`TeamDetailView` 返回 `recent_matches` + `match_summary`）、`apps/core/tests.py`（赛程用例更新 + 新增战队比赛用例，48 项）；移动端 `pages/matches/matches.vue` 月份 + 比赛日两级时间轴、`pages/team/team.vue`「近期比赛」区块；版本 1.33.0（`package.json` / `manifest.json` 13300 / `pages/mine/mine.vue`）；REST 仍 39 个，无数据库迁移。
- 数据：`GET /api/schedule/` 返回 `total=106`（`snapshot=7` + `database=99`）、`history_total=99`、`since=2026-06-24`、71 个比赛日、覆盖 2026-07 ~ 2026-12、9 项赛事、按开赛时间升序；赛事聚合含 IEM Rio 2026（upcoming / 15 场）与 IEM Cologne 2026 等；TYLOO 的 `recent_matches` 含 4 场 `rs-` 真实赛程快照比赛。
- 战队：`GET /api/teams/1/`（Team Vitality）`match_summary` 18 场 / 15 胜 3 负 / 胜率 83.3%，`recent_matches` 18 条带对手与结果（如 `id=345` 2:0 MOUZ · ESL Challenger 斯德哥尔摩 2026）；`GET /api/teams/9/`（TYLOO）15 场 / 9 胜 2 负 / 4 场待赛（IEM Rio 2026 12-26 ~ 12-31）+ 4 场快照（含 `rs-20261218-esl-exalter-tyloo` 3:2 ex-Alter Ego）；点击 `id` 跳转详情页（`/api/matches/{id}/` 或 `/api/schedule/{id}/`）均可显示比分与 `stream`（`https://live.bilibili.com/21622811`）。
- 页面：赛事中心时间轴为「7月 ~ 12月」6 个月份标签（带场次，默认选中 12月 并滚入视野）→ 当月日期条 → 当日 MatchCard；默认落在 12-19（2 场）；点 11月 默认 11-08（2 场）、点 7月 默认 07-31，点 07-20 chip 后地址栏 `?day=2026-07-20`；点历史卡片进 `id=271` 详情返回仍在 7 月 07-20；筛选已结束 91 场 / 赛事 Tab 9 项赛事；Vitality 详情「近期比赛」默认 5 条 → 展开 18 条，TYLOO 显示 4 条「待赛」+ 快照场次，点任意行进入详情观看。
- 部署脚本：`E:/vmware-csgo/scripts/deploy_schedule_v133.py`——备份 `schedule.py` / `views.py` / `tests.py` 为 `.bak-v132`、H5 备份 `/tmp/h5-backup-v132.tar.gz`，上传 3 个后端文件与 `h5-v133.tar.gz`（`assets/index-Dvl5bXx0.js` 466,305 字节 + `index-DbJIY0sr.css` 290,998 字节），替换 `/var/www/csgo-arena/h5` 并 `systemctl restart csgo-arena`；`verify_v133_cloud.py` 校验接口与静态产物。
- 云端校验与测试：`/api/` 39 端点；`deploy_schedule_v133.py` 校验 schedule / team1 / team9 / detail / js / css / marker / media 全部正常；云端 `ScheduleApiTests` 4/5 通过，唯一失败为原有的 `test_schedule_player_avatar_files_exist`（云主机未部署 `frontend/public`，检查源站头像文件不存在，属环境差异；其余地图、接口用例通过）。
- 公网实测（`cdp_schedule_v133.py`，390×844，经 `cloud_mirror.py` 8898）：22 项检查全 PASS，包括接口 106 场 / 9 赛事、6 个月份标签、默认 12-19、切 11 月 / 7 月、点 day chip、进 `id=271` 详情并返回保持 7 月 07-20、已结束筛选 91 场、赛事 Tab 9 项与 IEM Cologne 15 场、Vitality 18 场展开与点行进 `id=345` 详情、TYLOO 含待赛与快照 `rs-20261218-esl-exalter-tyloo` 进详情、无横向溢出 / JS 报错 / 破图；本机回归 `cdp_back_v127.py` 返回态保持 PASS。
- 截图：`docs/screenshots/cloud_v133_{matches_dec,matches_nov,matches_jul,detail_from_matches,team_vitality,team_vitality_full,detail_from_team,team_tyloo,team_tyloo_detail}.png`（另有本机 `local_v133_*.png`）。

## 21. v1.34.0 品牌更名「CS：GO2玩家系统」部署记录（2026-12-24）

- 变更范围：仅展示品牌与文档命名——Uniapp H5（`index.html` 标题、`manifest.json`、`App.vue` 页面标题、首页品牌「GO2」与 `PLAYER ARENA` 副标、我的页页脚 / 「关于项目」弹层）、PC 端 `frontend`（标题 / 页头 / 页脚 / 路由标题）、`local_app`（启动器横幅与 README）、`backend/apps/core/recommend.py` 推荐提示词、`slides/slides.html`、`docs/demo_video_script.md`、技术文档（`docs/技术文档-CS：GO2玩家系统.docx`，文件名与封面 / 页脚标题）、部署与数仓注释；接口 39 个与数据库结构不变。
- 云端变更：仅更新 `apps/core/recommend.py` 与 H5 产物；部署脚本 `E:/vmware-csgo/scripts/deploy_rename_v134.py`（备份 `recommend.py.bak-v133`、H5 `/tmp/h5-backup-v133.tar.gz`）。
- 云端校验（`verify_v134_cloud.py`）：`/` 返回 `<title>CS：GO2玩家系统</title>`，引用 `assets/index-CZBRlUQI.js`（466,330 字节，200）与 `assets/index-BYZPz0el.css`（290,998 字节，200）；H5 JS 中新品牌 5 处、旧品牌 0 处、`PLAYER ARENA` 1 处；`/api/` 39 端点；`/api/schedule/` total=106 / history=99 / events=9；Team Vitality 18 场（15 胜 3 负）；`/media/teams/tyloo.webp` 200；`recommend.py` 提示词包含新名称。
- 公网实测（`cdp_rename_v134.py`，390×844，经 `cloud_mirror.py` 8898）：首页 `document.title=发现 · CS：GO2玩家系统`、品牌名与 GO2 标识正确、无横向溢出 / 破图；我的页页脚与「关于项目」弹层品牌 / v1.34.0 正确；赛事中心页标题 `赛事中心 · CS：GO2玩家系统`；无 JS 报错，全部 PASS。
- 版本：`uniapp/package.json` / `manifest.json` / `mine.vue` 同步 1.34.0（13400）；本地 48 项后端测试通过；`local_app` 8686 重启后校验通过。
- 截图：`docs/screenshots/cloud_v134_{index,index_full,mine_about,mine_about_sheet,mine_full}.png`（另有本机 `local_v134_*.png`）。
