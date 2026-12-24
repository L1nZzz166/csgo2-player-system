# CSGO 赛事数据中心 API

基础路径：`http://127.0.0.1:8000/api/`（线上经 Nginx 反代为 `/api/`）。

成功时 HTTP 状态为 200，响应体固定为：

```json
{"code": 0, "message": "ok", "data": {}}
```

失败时 HTTP 状态与业务码同时返回，`code` 不为 0。

| code | message | HTTP | 含义 |
| --- | --- | --- | --- |
| 40001 | 参数错误 | 400 | 缺字段、类型错误、分页或筛选非法 |
| 40301 | 无权限 | 403 | 审核通过/驳回缺少或错误的管理凭证 |
| 40401 | 资源不存在 | 404 | 比赛、战队、选手、赛事不存在 |
| 50001 | 服务异常 | 500 | 未处理异常 |

参数错误时 `data.errors` 为字段说明，`data.detail` 为可读摘要。404/403 的具体原因在 `data.detail`。

## 分页

列表接口使用 `page`、`size`：

- 默认 `page=1`、`size=20`
- `size` 必须为 1 到 100 的整数，超过 100 返回 40001
- `page` 小于 1、不是整数或超出范围返回 40001

```json
{
  "list": [],
  "total": 120,
  "page": 1,
  "size": 20,
  "pages": 6
}
```

## 枚举

- 赛区 `region`：`EU` 欧洲、`AM` 美洲、`AS` 亚洲、`ALL` 全球
- 比赛状态：`upcoming` / `live` / `finished`（由服务端按开赛时间与赛制时长自动推进：未来为未开始，开赛窗口内为进行中，超过 BO1 1.5h / BO3 3h / BO5 4.5h 后自动收口为已结束并补全合法终局比分；每个 `/api/` 请求前同步一次，也可执行 `manage.py sync_matches` 手动推进）
- 赛事状态：`upcoming` / `ongoing` / `finished`
- 赛制：`bo1` / `bo3` / `bo5`
- 转会：`join` / `leave` / `loan` / `benched`
- 选手状态：`active` / `benched` / `inactive` / `free_agent`

比赛的 `team1` 是当场积分较高的一方，`win_rate1 + win_rate2 = 100`。

## 比赛

### GET /api/matches/

筛选：`date`（`YYYY-MM-DD`）、`status`、`event_id`、`live_only`（true/false）、`region`。

`live_only=true` 等价于只看进行中；若同时传了其他 `status`，返回 40001。`event_id` 不存在返回 40401。

### GET /api/matches/{id}/

详情含双方、胜率、地图、对局明细 `stats`（kills / deaths / assists / adr / rating）与审核记录 `reviews`。

### POST /api/matches/review/

提交赛果审核。JSON：

| 字段 | 说明 |
| --- | --- |
| match_id | 必填，已开始的比赛 |
| score1 / score2 | 完整系列赛比分。BO1 为 1-0，BO3 胜方 2 分，BO5 胜方 3 分，不能打平 |
| reviewer | 2–64 字 |
| note | 选填，最多 500 字 |
| action | `submit`（默认，待审核）、`approve`、`reject` |

`submit` 只写入审核单，不改原比分。`approve` / `reject` 必须带请求头 `X-Admin-Token`（由环境变量 `REVIEW_ADMIN_TOKEN` 配置，演示默认 `CHANGE_ME_LONG_RANDOM_ADMIN_TOKEN`），否则 40301。通过后把比赛改为该比分并标记 `finished`。未开始的比赛不可提交。

```bash
curl -X POST http://127.0.0.1:8000/api/matches/review/ \
  -H "Content-Type: application/json" \
  -d "{\"match_id\": 1, \"score1\": 2, \"score2\": 1, \"reviewer\": \"demo\"}"
```

## 战队、选手、赛事、转会

### GET /api/teams/

`region`、`keyword`（也接受 `q`，匹配队名、简称、国家）。`logo_url` 返回本地真实队标 `/media/teams/<slug>.webp`（36 支战队全量覆盖，文件位于 `frontend/public/media/teams/`，H5 端镜像于 `uniapp/static/teams/`）。

### GET /api/teams/{id}/

含选手名单 `players`、阵容核心计算字段、近半年比赛 `recent_matches` 与 `match_summary`（v1.33.0）。

- `recent_matches`：该队近半年（`[当前时间 - 183 天, 当前时间 + 10 天]`）的站内赛事库比赛与真实赛程快照比赛，按开赛时间倒序，最多 30 条；每条在赛程列表字段（`id`、`event_name`、`team1`、`team2`、`start_time`、`format_label`、`status`、`status_label`、`score1`、`score2`、`map_name`、`source` 等）基础上新增 `team_side`（`team1` / `team2`）、`opponent`（对手 `id` / `name` / `short_name` / `logo_url`）、`team_score`、`opponent_score`、`result`（`win` / `loss` / `draw` / `live` / `upcoming`）、`result_label`（胜 / 负 / 平 / 直播中 / 未开始）
- `match_summary`：`days`（183）、`total`、`finished`、`wins`、`losses`、`win_rate`（百分比，保留 1 位小数）、`upcoming`、`live`
- 观看跳转：点击某场 `id` 进入比赛详情——站内赛事库比赛（整数 id）走 `GET /api/matches/{id}/`，真实赛程快照比赛（`rs-` 前缀）走 `GET /api/schedule/{id}/`；详情页 `stream` 提供哔哩哔哩直播 / 回看入口
- 无该队比赛时 `recent_matches: []`、`match_summary.total = 0`

### GET /api/players/

`keyword` 或 `q`（昵称、真实姓名）、`team_id`、`status`。

### GET /api/players/{id}/

含最近转会。

### GET /api/events/

`status`：`upcoming` / `ongoing` / `finished`。

### GET /api/events/{id}/

含该赛事全部比赛。

### GET /api/transfers/

可选 `player_id`、`team_id`、`transfer_type`。

## 统计

### GET /api/stats/overview/

比赛数、战队数、选手数、赛事数、进行中赛事、进行中/未开始/已结束比赛、转会数、奖金池合计。

### GET /api/stats/team-ranking/

按积分降序，可加 `region`。分页结果每项带 `rank`。

### GET /api/stats/mvp-ranking/

按 `mvp_count`、`rating` 降序，分页，带 `rank`。

### GET /api/stats/radar/{player_id}/

选手七维能力雷达（火力、突破、补枪、开局、残局、狙击、道具），可直接给 ECharts / 自绘 SVG。属性值由 Rating、KPR、ADR、KAST、存活率、MVP 次数与位置角色（AWPer / Rifler / Entry / IGL / Support）换算到 0–100，并带固定微小扰动，仅用于展示：

```json
{
  "player_id": 189,
  "nickname": "ZywOo",
  "role": "AWPer",
  "indicators": [
    {"name": "火力", "max": 100},
    {"name": "突破", "max": 100},
    {"name": "补枪", "max": 100},
    {"name": "开局", "max": 100},
    {"name": "残局", "max": 100},
    {"name": "狙击", "max": 100},
    {"name": "道具", "max": 100}
  ],
  "values": [83.5, 56.9, 52.5, 82.7, 94.7, 86.5, 51.8],
  "raw": {"rating": 1.38, "kpr": 0.82, "adr": 89.3, "kast": 77.2, "survival_rate": 40.9},
  "note": "七维属性由 Rating、KPR、ADR、KAST、存活率与位置角色换算（0-100），仅用于展示。"
}
```

选手不存在返回 40401。

### GET /api/stats/player-trend/{player_id}/

选手最近 12 场已结束比赛的 Rating 走势，用于移动端选手详情「Rating 趋势」折线图：

```json
{
  "player_id": 189,
  "nickname": "ZywOo",
  "count": 12,
  "avg_rating": 1.40,
  "best_rating": 1.53,
  "points": [
    {
      "match_id": 681,
      "start_time": "2026-09-12 08:26",
      "event_name": "ESL Pro League S24",
      "opponent": "The MongolZ",
      "map_name": "Anubis",
      "rating": 1.33,
      "adr": 92.2,
      "kills": 63,
      "deaths": 30,
      "assists": 12,
      "won": true
    }
  ]
}
```

选手不存在返回 40401；没有已结束比赛记录时 `points` 为空数组、`avg_rating` 为 `null`。

### GET /api/stats/trends/

2025-01 到 2026-12 共 24 个月，给 ECharts：

- `categories`：月份
- `match_count`：比赛数
- `team1_win`：主队（较高积分一方）取胜场次
- `team2_win`：客队取胜场次

### GET /api/stats/region-dist/

`teams` 与 `matches` 两组，每项为 `region`、`label`、`count`。四个赛区都会出现。

### GET /api/stats/map-dist/

`items`：`map_name`、`count`，按场次降序。

### GET /api/maps/

返回 CS2 现役 8 张地图的元数据、官方图标/雷达图路径与赛程使用场次。`data.total` 为总场次；`items` 每项包含：

| 字段 | 说明 |
| --- | --- |
| name | 内部地图名（Mirage / Inferno / Nuke / Ancient / Anubis / Dust2 / Train / Overpass） |
| label / name_cn | 界面显示名（Dust2 显示为 Dust II）与中文名 |
| slug | 静态资源 slug（mirage、inferno、nuke、ancient、anubis、dust2、train、overpass） |
| icon / radar | `/media/maps/<slug>_icon.png` 与 `/media/maps/<slug>_radar.png` |
| match_count / ratio | 该地图比赛场次与占比 |
| accent / note | 卡片主题色与地图简介 |

`GET /api/players/` 与详情中的 `avatar_url` 现返回本地真实选手照片 `/media/players/<slug>.webp`（当前 164 名在队选手一一对应，`/media/players/` 共 274 张，含历史选手），`GET /api/players/{id}/` 同理。

v1.23.0 起名单按 2026-12-19 HLTV 战队页（`player-status` STARTER / BENCHED）与 Liquipedia 战队页（Active / Inactive）核对：30 支战队有现役阵容（共 143 名现役 + 21 名替补），`GET /api/teams/{id}/` 的 `players` 现役（`active`）在前、替补（`benched`）在后；3DMAX / ENCE / COL / C9 / ATOX / Passion UA 六家俱乐部暂无现役 CS2 阵容，返回 `players: []` 并在 `description` 说明原因；`free_agent` 为 0。`GET /api/players/?status=active` 可按状态筛选。

### GET /api/weapons/

CS2 武器库列表（数据来自 ByMykel/CSGO-API 中文数据 + GameGrids CS2 数值，由 `tools/build_weapons.py` 生成 `backend/apps/core/data/weapons.json`）。查询参数：

| 参数 | 说明 |
| --- | --- |
| category | 选填：`rifle` / `sniper` / `smg` / `pistol` / `shotgun` / `machinegun` / `equipment` / `knife`（匕首），其它值返回 40001 |
| sort | 选填：`default`（按使用率）、`usage`、`price`、`price_desc`、`damage`、`rpm`、`magazine`、`armor_pen` |
| q / keyword | 选填，匹配中文名、英文名或 slug，最长 64 字 |

响应 `data`：`total`（当前筛选结果数）、`all_total`（55）、`gun_total`（35）、`knife_total`（20）、`skin_total`（2152）、`updated`、`usage_note`、`price_note`（皮肤估价口径说明）、`source`、`categories`（全部 + 8 个分类及数量，含 `knife` 匕首 20）、`top_usage`（枪械使用率 Top6，匕首不参与），`list` 每项为武器摘要（不含 `skins`；匕首的 `price` / 伤害 / 射速 / 弹匣等为 0，`tier` 为空，另带 `price_min` / `price_max` / `top_rarity`）：

```json
{
  "slug": "ak-47",
  "name": "AK-47",
  "name_en": "AK-47",
  "category": "rifle",
  "category_label": "步枪",
  "side": "T",
  "side_label": "恐怖分子",
  "tier": "S",
  "price": 2700,
  "damage": 36,
  "headshot": 144,
  "headshot_mult": 4.0,
  "rpm": 600,
  "fire_rate": 10.0,
  "magazine": 30,
  "reserve": 90,
  "armor_pen": 77.5,
  "reload": 2.4,
  "move_speed": 215,
  "kill_reward": 300,
  "usage": 36.5,
  "usage_rank": 1,
  "description": "强大又可靠，AK-47 是世上最流行的突击步枪之一……",
  "image": "/media/weapons/icons/ak-47.webp",
  "price_min": 13,
  "price_max": 1620,
  "top_rarity": "隐秘级",
  "skin_count": 61
}
```

### GET /api/weapons/{slug}/

单个武器详情，在摘要基础上增加：

| 字段 | 说明 |
| --- | --- |
| is_knife | 是否为匕首（近战武器，v1.22.0） |
| skins | 该武器的皮肤列表（`id`、`name`、`pattern`、`rarity`、`rarity_color`、`rarity_rank`、`min_float`、`max_float`、`stattrak`、`souvenir`、`wears`、`source`、`description`、`image`、`price`（皮肤参考估价，人民币，演示口径，v1.22.0）） |
| rarities | 该武器皮肤稀有度汇总（名称、数量、颜色、排序），用于筛选 |
| usage_top | 枪械使用率 Top6（不足 6 条时追加当前武器）；匕首不参与，返回与列表 `top_usage` 相同，每项 `slug`、`name`、`usage`、`rank` |
| usage_total | 参与使用率排名的枪械总数（35） |
| price_min / price_max | 该武器皮肤参考估价区间（人民币，v1.22.0） |
| price_note / source / updated | 皮肤估价口径说明 / 数据来源 / 数据更新时间 |
| related | 同分类其它武器摘要，最多 4 把（匕首为其它匕首） |

武器不存在返回 40401。`image` 与皮肤 `image` 均为本地静态资源（`/media/weapons/icons/*.webp`、`/media/weapons/skins/*.webp`），由 Nginx 的 `/media/` 直接提供。

**说明**：使用率为职业赛场公开击杀占比整理的经验值（演示口径），接口中的 `usage_note` 同步说明；匕首（`category=knife`）是近战武器，没有购买价格、伤害、射速、弹匣等数值，`price` / `usage` / `usage_rank` 均为 0，列表默认（`default`）排在枪械之后、`sort=price` 升序时也不可购买的匕首排在最后；皮肤「参考估价」为按稀有度 / 刀型 / 皮肤系列推算的演示口径（`price_note` 同步说明），不是 Steam 市场价格，皮肤仍包含磨损区间、StatTrak / 纪念品标记、获取来源与中文描述。

### GET /api/agents/

CS2 探员列表（数据来自 ByMykel/CSGO-API zh-CN `agents.json`，由 `tools/build_agents.py` 生成 `backend/apps/core/data/agents.json`）。查询参数：

| 参数 | 说明 |
| --- | --- |
| faction | 选填：`T`（恐怖分子，34 位）/ `CT`（反恐精英，29 位），其它值返回 40001 |
| rarity | 选填：`大师` / `非凡` / `卓越` / `高级` |
| sort | 选填：`default`（稀有度从高到低，同稀有度 T 在前）、`rarity`、`faction`（T 在前）、`name` |
| q / keyword | 选填，匹配中文名、英文名、所属组织、slug，最长 64 字 |

响应 `data`：`total`（筛选结果数）、`all_total`（63）、`t_count`（34）、`ct_count`（29）、`updated`、`source`、`factions`（全部 + T / CT 及数量与阵营说明）、`rarities`（4 档稀有度及数量、颜色），`list` 每项为探员摘要（不含 `description`）：

```json
{
  "id": "agent-4726",
  "slug": "sir-bloody-miami-darryl-the-professionals",
  "name": "残酷的达里尔爵士（迈阿密）",
  "name_en": "Sir Bloody Miami Darryl",
  "group": "专业人士",
  "group_en": "The Professionals",
  "faction": "T",
  "faction_label": "T 阵营",
  "faction_name": "恐怖分子",
  "rarity": "大师",
  "rarity_color": "#eb4b4b",
  "rarity_rank": 4,
  "collection": "“狂牙大行动”探员",
  "image": "/media/agents/sir-bloody-miami-darryl-the-professionals.webp"
}
```

### GET /api/agents/{slug}/

单个探员详情，在摘要基础上增加：

| 字段 | 说明 |
| --- | --- |
| description | 中文背景故事（来自 CSGO-API） |
| faction_info | 阵营信息：`key`、`label`、`name`（恐怖分子 / 反恐精英）、`name_en`、`desc`（进攻方 / 防守方说明）与人数 |
| related | 同阵营推荐探员，最多 6 位（优先同稀有度且不同组织） |
| total | 探员总数（63） |

探员不存在返回 40401。头像为本地静态资源 `/media/agents/<slug>.webp`（63 张，420px 透明 WebP）。

### GET /api/stats/realtime/

供前端约 30 秒刷新。含 `server_time`、`window_minutes`（180）、最近窗口场次、进行中场次、今日未开始场次，以及 `live_matches`、`recent_matches`。

## 搜索与 AI 推荐

### GET /api/search/?q=

必填 `q`，否则 40001。各自最多 8 条：

```json
{"keyword": "ZywOo", "players": [], "teams": [], "events": []}
```

### POST /api/search/recommend/

移动端“AI 推荐”页调用。JSON：

| 字段 | 说明 |
| --- | --- |
| region | 选填，`EU` / `AM` / `AS` / `ALL` |
| favorite_team | 选填，关注的战队名或关键词，最长 64 字（也接受 `keyword`） |

响应 `data`：

```json
{
  "engine": "llm",
  "model": "qwen-plus",
  "note": "由大模型结合近期积分与偏好生成",
  "items": [
    {"type": "team", "id": 1, "name": "Team Vitality", "short_name": "VIT", "region": "EU", "score": 186.0, "reason": "积分领先，欧洲赛区强队"}
  ]
}
```

- 配置了 `LLM_API_BASE`、`LLM_API_KEY`、`LLM_MODEL`（环境变量）时，服务端调用 OpenAI 兼容的 `/chat/completions`，`engine` 为 `llm`。
- 未配置、超时或模型返回不可解析时，自动退回规则推荐，`engine` 为 `rule`；规则为“积分 + 赛区匹配 40 分 + 关注战队命中 80 分”，最多返回 3 支队伍。
- 密钥只从环境变量读取，不出现在响应和代码中。

```bash
curl -X POST http://127.0.0.1:8000/api/search/recommend/ \
  -H "Content-Type: application/json" \
  -d "{\"region\": \"EU\", \"favorite_team\": \"Vitality\"}"
```

## CORS

允许来源：`http://localhost:5173`、`http://127.0.0.1:5173`（开发环境）；线上经 Nginx 同源访问。审核请求可带自定义头 `X-Admin-Token`。

## 真实赛程与选手战绩（v1.18.0）

### GET /api/schedule/

返回近半年赛程与比赛记录（v1.33.0 起）：由真实赛程快照（HLTV / 虎扑，2026-12-17 ~ 12-19 的 ESL 挑战者联赛 S52 亚太区总决赛与 ZOWIE 极限之地亚洲公开赛 2026，共 7 场，`source: "snapshot"`）与站内赛事库近半年比赛（`[当前时间 - 183 天, 当前时间 + 10 天]`，`source: "database"`；当前 99 场，覆盖 2026-07 ~ 2026-12 的 IEM Cologne 2026、完美世界亚洲邀请赛 2026、ESL Pro League S24、Thunderpick 世界赛 2026、ESL Challenger 斯德哥尔摩 2026、BLAST Premier 总决赛 2026、IEM Rio 2026）合并而成，当前共 **106 场 / 71 个比赛日 / 9 项赛事**；状态随当前时间自动推进（未开始 → 进行中 → 已结束）。快照覆盖日期的站内赛事库比赛不重复计入（以快照为准）。

- 可选参数：`status`（`upcoming` / `live` / `finished`）、`region`、`date`（`YYYY-MM-DD`）
- 响应 `data`：`total`、`list`（按开赛时间升序；字段与 `/api/matches/` 列表项一致，另含 `stage`、`external`、`source`、`event_location`；站内赛事库行 `id` 为整数、`external: false`，快照行 `id` 形如 `rs-...`、`external: true`、`win_rate1/2` 固定 50）、`events`（赛事聚合：`id`、`name`、`short_name`、`tier`、`tier_label`、`stage`、`start_date`、`end_date`、`location`、`region`、`region_label`、`description`、`status`、`status_label`、`match_count`，含快照赛事与近半年站内赛事，按 进行中 → 未开始 → 已结束 排序）、`source`、`note`、`updated_at`、`history_total`（站内赛事库近半年场次数）、`since`（近半年窗口起始日，`YYYY-MM-DD`）
- 已知战队（TYLOO、Lynn Vision）关联战队表并返回真实队标；其余新战队 `id` 为 `null`，前端用缩写徽标兜底
- 前端赛事中心使用「月份 + 比赛日」两级时间轴（7月 ~ 12月月份标签 → 当月日期条 → 当日比赛卡片），筛选与地址栏 `day` 参数会保持选中日期；战队详情 `recent_matches` 汇总该队比赛并支持点击进入详情观看（详见 `GET /api/teams/{id}/`）
- 快照字段说明：`status: "live"` 的比赛可带 `expected_end`（ISO 时间），表示超过常规赛制时长仍允许保持进行中（例如 BO5 决胜图）；超过 `expected_end` 后按快照大比分收口为合法终局

### GET /api/schedule/{id}/

单场真实赛程详情（`id` 形如 `rs-20261218-esl-exalter-tyloo`），含 `stats: []`、`reviews: []`、`event_location`，不存在返回 40401。v1.18.0 起新增：

| 字段 | 说明 |
| --- | --- |
| `stream` | 官方直播跳转：`name`（哔哩哔哩）、`label`（去哔哩哔哩看直播）、`url`（`https://live.bilibili.com/21622811`，B 站 CSGO 官方赛事直播间）、`room_id`、`note`（极限之地场次为「2026 极限之地亚洲公开赛官方直播」） |
| `map_scores` | 等同 `player_stats.maps`：逐图 `name`、`label`（中文图名）、`score1/score2`、`rounds`、`live`，以及有明细时的 `team1/team2` 选手数组 |
| `player_stats` | 选手战绩对比快照（由 `tools/build_schedule_stats.py` 生成 `real_match_stats.json`）：`source`、`updated_at`、`note`、`series_rounds`、`all`（`team1` / `team2` 各 5 名选手的 `name`、`avatar_url`、`k`、`d`、`a`、`adr`、`kast`，按击杀降序；`a`/`adr`/`kast` 无数据时为 `null`；`avatar_url` 为 `/media/players/<昵称小写>.webp`，无公开照片时为 `null`，前端用姓名首字母徽标兜底）、`maps`（逐图同结构 + 比分）、未开赛场次为 `lineup: {team1: [5 个昵称], team2: [...]}` 且无 `all`，另有 `lineup_avatars: {team1: {昵称: 头像 URL}, team2: {...}}`（v1.19.0） |

- 全场 `all` 由各图按回合数加权：K/D/A 累加，ADR 与 KAST 按回合数加权平均；BO5 决赛（`rs-20261218-esl-exalter-tyloo`）的 `all` 为前 4 图合计（HLTV 三图合并数据 + 第 4 图 Anubis 记分板），`maps` 列出 Mirage / Ancient / Cache / Anubis / Inferno（仅 Anubis 含逐图明细，Inferno 为 `live: true`）
- 快照中「更新于」为抓取时间（2026-12-18 23:10），页面会原样展示数据来源与更新时间
- 头像（v1.19.0）：赛程 45 名选手中 44 名有真实照片，`Bloody` 暂无公开照片返回 `null`（页面显示「BL」徽标）；头像文件由 `tools/build_schedule_avatars.py` 生成，`/media/players/` 共 218 张

## 胜负猜测与地图点位（v1.20.0）

### GET /api/predict/?team1=&team2=

基于 375 场已结束比赛（2025-01 ~ 2026-12）预测两队交手胜率与 BO3 比分。`team1`、`team2` 为战队 ID，必填且不能相同；缺参/非法返回 400（40001），战队不存在返回 404（40401）。

模型：逻辑回归（Logistic）式评分 = 历史胜率 × 35% + 近 10 场状态 × 30% + 阵容平均 Rating × 20% + 战队积分 × 15%；有历史交手时按交手次数取 10% ~ 35% 权重用交手胜率修正；输出概率限制在 8% ~ 92%。

响应 `data`：

| 字段 | 说明 |
| --- | --- |
| `team1` / `team2` | 两队档案：`id`、`name`、`short_name`、`region`、`region_label`、`country`、`ranking_points`、`logo_url`、`played`、`wins`、`losses`、`overall_win_rate`、`recent`（`window`、`wins`、`losses`、`win_rate`、`matches[]`：`id/date/opponent_id/opponent_name/opponent_short_name/score/result/map_name/event_name`）、`avg_rating`、`rating_factor`、`ranking_factor`、`strength`、`key_players[]`（`id/nickname/role/rating/mvp_count/avatar_url`） |
| `win_rate1` / `win_rate2` | 两队胜率（百分数，合计 100.0） |
| `predicted_winner` | 预测胜者：`id`、`name`、`short_name`、`logo_url` |
| `predicted_score` | 预测 BO3 比分：`2:0` / `2:1` / `1:2` / `0:2` |
| `confidence` | 置信度：`较高` / `中等` / `势均力敌` |
| `h2h` | 历史交手：`total`、`team1_wins`、`team2_wins`、`team1_rate`、`matches[]`（`id/date/event_name/team1_name/team2_name/score1/score2/winner_id/map_name/format`） |
| `h2h_weight` | 交手修正权重（0 ~ 0.35） |
| `factors[]` | 因子对比：`key`（`overall` / `recent` / `rating` / `ranking` / `h2h`）、`label`、`team1`、`team2`、`display1`、`display2`、`unit`、`weight`、`better`（`team1` / `team2` / `draw`） |
| `explanation` | 中文解释文本 |
| `sample` | 样本范围：`matches`（375）、`start_date`、`end_date`、`window`（10） |
| `method` / `note` / `generated_at` | 方法说明、娱乐参考声明、生成时间（`YYYY-MM-DD HH:MM`） |

### GET /api/maps/utilities/

返回 8 张现役地图的全部点位、对应道具、点位选手操作锦集、B 站实战高光视频与点位道具教学视频（数据文件 `backend/apps/core/data/map_utilities.json`、`map_highlights.json`、`map_tutorials.json`，由 `maps.map_utilities()` 组装）。响应 `data`：`total`（8）、`source`、`note`、`highlight_note`（复盘动效演示的口径说明）、`video_note`（B 站视频为第三方 UP 主实战剪辑、非本段复盘对应录像的说明）、`video_total`（挂载视频条数 40）、`tutorial_note`（B 站道具教学为第三方 UP 主公开投稿、仅供学习参考的说明）、`tutorial_total`（道具教学条数 87）、`items[]`。

每个地图 `item`：在原 `/api/maps/` 字段（`name`、`label`、`name_cn`、`slug`、`icon`、`radar`、`accent`、`note`、`match_count`、`ratio`）基础上增加：

| 字段 | 说明 |
| --- | --- |
| `callouts[]` | 点位列表（每图 5 个）：`id`（如 `mirage-a-site`）、`name`（中文点名）、`en`（英文点名）、`x` / `y`（雷达俯视图归一化坐标 0~1，x 向右、y 向下）、`summary`（点位说明）、`utilities[]`（道具列表）、`highlights[]`（该点位的选手操作锦集，v1.30.0）、`tutorials[]`（该点位的 B 站道具教学视频，v1.32.0）、`tutorial_count`（该点位教学条数） |
| `callout_count` | 点位数（40 个点位合计） |
| `utility_count` | 道具条数（114 条合计） |
| `highlight_count` | 该图选手操作锦集条数（每图 5 条，40 条合计） |
| `video_total` | 挂载的 B 站实战高光视频条数（顶层字段，40 条，与锦集一一对应） |
| `tutorial_total` | 挂载的 B 站道具教学视频条数（顶层字段，87 条，40 个点位全部覆盖） |

`utilities[]` 字段：`type`（`smoke` 烟雾弹 / `flash` 闪光弹 / `molotov` 燃烧弹 / `he` 高爆手雷）、`name`（道具名）、`side`（`T` / `CT`）、`desc`（用法说明）。数据为 CS2 社区常用打法整理，仅供战术科普。

`highlights[]`（v1.30.0）每条锦集字段：`id`、`player`（选手）、`team`（战队）、`role`（位置）、`title`、`tag`（残局 / 突破 / 回防 / 绕后 / 对狙 / 架枪 / 快攻等）、`weapon`、`situation`（局势说明）、`steps[]`（3 条要点，同时作为复盘字幕）、`duration`（复盘时长 ms，4200 + 1300 × 要点数）、`actors[]`（`side`: `star` 选手本人 / `mate` 队友 / `enemy` 对手、`label`、`path: [[t, dx, dy], ...]`：相对该点位 `x/y` 的归一化偏移轨迹，t 为 0~1 进度）、`events[]`（`t`、`type`: `smoke` / `flash` / `molotov` / `he` / `kill`、`x` / `y` 偏移、`text`；`kill` 额外带 `target` 指向被击倒的 `actors` 下标）。前端把点位坐标 + 偏移叠加到雷达俯视图上播放复盘动效；选手 / 战队为真实赛场身份，具体站位、道具与击杀轨迹为示意推演，**不是赛事录像**。

`video`（v1.31.0，每条锦集一条 B 站真实实战高光视频）：`platform`（`bilibili`）、`platform_name`（哔哩哔哩）、`bvid`（如 `BV1LFtwefEDV`）、`cid`、`title`（视频标题）、`author`（UP 主）、`duration`（秒）、`duration_text`（`m:ss`）、`url`（`https://www.bilibili.com/video/<bvid>` 原站链接）、`embed`（页内播放地址 `https://player.bilibili.com/player.html?bvid=…&page=1&high_quality=1&danmaku=0&autoplay=1&cid=…&aid=…`）。40 条 bvid 互不相同，均经 B 站 `view` 接口校验在线、横屏；前端点击地图点位 / 锦集条目即弹出 16:9 视频弹层加载 `embed`，并可跳转原站。视频为第三方 UP 主剪辑，不保证与本条复盘的回合一一对应。

`tutorials[]`（v1.32.0，点位道具教学视频）：每条含 `type`（`smoke` / `flash` / `molotov` / `he` / `all` 综合——前端按它匹配道具行显示「看教学」）、`label`（中文短标题）、`platform`（`bilibili`）、`platform_name`、`bvid`、`cid`、`title`（UP 主原视频标题）、`author`（UP 主）、`duration`（秒）、`duration_text`（`m:ss`）、`url`（原站链接）、`embed`（页内播放地址，格式同上）。40 个点位全覆盖、共 87 条、84 个唯一 bvid，均经 B 站 `view` 接口校验在线；前端点位道具页点位卡展示「道具教学视频」列表，点条目或道具行「看教学」即页内播放。教学为第三方 UP 主个人整理的演示视频，与本站文字说明相互独立，仅供学习参考。

- 相关页面：首页快捷入口「胜负猜测」「地图点位」「电竞经理」；地图图池页（上方 8 张地图卡片 + 下方大体图点位标注；点任意点位或锦集条目直接弹出 B 站实战高光视频弹层，可切「看战术复盘动效」）；点位道具页（点位卡「道具教学视频」列表 + 道具行「看教学」，按 `type` 匹配烟 / 闪 / 火 / 雷 / 综合教学，弹层标签「B站道具教学」；点位卡底部「看该点位的选手操作锦集」带 `map`、`spot`、`play=1` 跳回地图页并自动弹出该点位高光视频）。

## 匕首、皮肤参考估价与自定义橱窗（v1.22.0）

武器库新增 20 把**匕首（近战武器）**与 696 款刀皮，合计 55 把武器（35 枪械 + 20 匕首）、2152 款皮肤；全部皮肤带参考估价 `price`（人民币，演示口径，非实时市场价）。

- 匕首分类：`GET /api/weapons/?category=knife`（20 把），按人气顺序为 爪子刀、蝴蝶刀、M9 刺刀、刺刀、短剑、锯齿爪刀、骷髅匕首、猎杀者匕首、折叠刀、暗影双匕、熊刀、系绳匕首、求生匕首、流浪者匕首、折刀、鲍伊猎刀、穿肠刀、弯刀、海豹短刀、廓尔喀刀；数据来自 ByMykel/CSGO-API `base_weapons.json` 与 `skins.json`，由 `tools/build_weapons.py` 生成
- 排序规则：`default` / `usage` 匕首（`usage=0`）排在枪械之后并保持人气顺序；`sort=price` 升序时匕首（`price=0`，不可购买）排最后，枪械中 m249 最贵；`price_desc` 匕首同样排最后
- 估价规则（确定性伪随机，重建数据不波动）：枪皮 = 稀有度基数（消费级 6 / 工业级 14 / 军规级 36 / 受限级 95 / 保密级 320 / 隐秘级 1050 / 违禁 6500）× 0.86~1.22，StatTrak ×1.18、纪念品 ×1.08；刀皮 = 3200 × 刀型系数（爪子刀 1.25、蝴蝶刀 1.3、M9 刺刀 1.2 … 弯刀 / 穿肠刀 / 折刀 0.75）× 皮肤系列倍率（红宝石 3.2、蓝宝石 3.0、黑珍珠 2.8、绿宝石 2.6、渐变之色 1.9、虎牙 1.8、表面淬火 1.7、伽玛多普勒 1.6、多普勒 1.45 …）× 0.86~1.22；`>= 100` 取整到 10 元

### GET /api/weapons/options/

自定义橱窗选项：一次返回全部 55 把武器与 2152 款皮肤的精简字段及 3 个槽位定义，前端 `uniapp/components/LoadoutPanel.vue` 用它在本地完成探员 / 武器 / 皮肤搭配并保存到 `localStorage.csgo_loadout_v1`。无查询参数。响应 `data`：

| 字段 | 说明 |
| --- | --- |
| total_weapons / total_skins | 55 / 2152 |
| price_note / source / updated | 皮肤估价口径说明 / 数据来源 / 更新时间 |
| slots[] | 槽位定义：`key`、`label`、`hint`、`categories`；`primary`（主武器：步枪 / 狙击枪 / 冲锋枪 / 霰弹枪 / 机枪，24 把可选）、`secondary`（副武器：手枪，10 把）、`melee`（匕首：`knife`，20 把） |
| weapons[] | 每把武器：`slug`、`name`、`name_en`、`category`、`category_label`、`image`、`is_knife`、`price_min`、`price_max`、`skin_count`、`skins[]` |
| skins[] | 每款皮肤：`id`、`name`、`pattern`、`image`、`rarity`、`rarity_color`、`rarity_rank`、`price`（参考估价） |

- 路由顺序：`weapons/options/` 必须注册在 `weapons/<str:slug>/` 之前，否则会被当作武器 slug 返回 404
- 自定义橱窗能力：左侧探员立绘卡 + 右侧 3 个武器槽位（显示皮肤图 / 皮肤名 / 武器与稀有度标签），底部统计已选皮肤数、参考总价值（所选皮肤 `price` 之和）、稀有度档位，附当前配装清单；点击探员卡或槽位打开底部弹层（探员可按 T / CT 筛选；槽位先选武器再选皮肤，可再按稀有度筛选或选择「保持原皮」）；支持「随机」与「默认」；搭配保存于 `localStorage.csgo_loadout_v1`，刷新后自动恢复
- 界面实测截图：`docs/screenshots/cloud_weapons_main.png`、`cloud_weapons_knives.png`、`cloud_weapon_karambit.png`、`cloud_loadout_main.png`、`cloud_loadout_sheet.png`、`cloud_loadout_changed.png`、`cloud_loadout_agent.png`、`cloud_loadout_agent_changed.png`、`cloud_loadout_random.png`、`cloud_loadout_reloaded.png`

## 社区（v1.21.0）

社区帖子 / 评论 / 点赞自 v1.21.0 起落库（Django 模型 `CommunityPost` / `CommunityComment` / `CommunityLike`），不再只存浏览器 `localStorage`，任何设备、浏览器打开同一网址看到的都是同一份帖子与留言。

设备标识 `client_id` 由前端随机生成并保存在 `localStorage.csgo_client_id`（1~64 位字母 / 数字 / 下划线 / 短横线），用于标记「我的帖子 / 我的评论 / 已点赞」，无需注册登录；发帖、评论、点赞必填，缺少或格式非法返回 400（40001），列表查询可选。

### GET /api/community/posts/

参数：`category`（可选，`赛事` / `数据` / `地图` / `转会` / `闲聊`，或 `全部`）、`page`（默认 1）、`size`（默认 20，上限 100）、`client_id`（可选）。按发布时间倒序（最新在前）；若官方种子帖缺失会自动补齐 6 条。

响应 `data`：`total`、`page`、`size`、`category`、`list[]`，每帖字段：

| 字段 | 说明 |
| --- | --- |
| `id` | 帖子 ID（整数） |
| `author` / `level` | 作者昵称 / 头衔（新帖为「社区新锐」） |
| `category` / `title` / `content` | 分类 / 标题（4~60 字）/ 正文（8~500 字） |
| `createdAt` | 发布时间（ISO 8601，东八区） |
| `likeCount` / `likes` | 点赞总数（种子帖含初始点赞数） |
| `liked` | 当前 `client_id` 是否已点赞 |
| `own` | 是否当前 `client_id` 发布的帖子（前端显示「我的帖子」） |
| `attachment` | 关联卡片 `{type, id, title, sub}` 或 `null`（`match` / `player` / `team` / `map` / `transfer`） |
| `comments[]` | 评论列表：`id`、`author`、`text`、`createdAt`、`own`（是否当前设备发表），按时间正序 |
| `commentCount` | 评论条数 |

### POST /api/community/posts/

请求体 JSON：`client_id`、`author`（1~24 字）、`category`（五类之一）、`title`（4~60 字）、`content`（8~500 字）。成功返回 HTTP 201 与新建帖子（结构同上）。

### POST /api/community/posts/{id}/comments/

请求体 JSON：`client_id`、`author`、`text`（1~240 字）。成功返回 201：`{postId, comment: {id, author, text, createdAt, own}, commentCount}`；帖子不存在返回 404（40401）。

### POST /api/community/posts/{id}/like/

请求体 JSON：`client_id`。同一设备重复调用为切换（点赞 ↔ 取消），按 `(post, client_id)` 唯一约束去重。返回 `{postId, liked, likeCount}`。

- 前端：`uniapp/pages/community/community.vue` 改读上述接口，展开评论时自动刷新、发帖 / 评论 / 点赞带提交态，加载失败显示「重新加载」；旧版 `localStorage` 帖子与评论首次进入时自动迁移到后端；「我的」页帖子 / 点赞统计改读接口
- 数据保留：`manage.py seed_data` 重建赛事数据时不清空社区表，另有 `manage.py seed_data --community-only` 仅补齐官方种子帖（云端部署 v1.21.0 时使用）
- 界面实测截图：`docs/screenshots/cloud_community_initial.png`、`cloud_community_posted.png`、`cloud_community_commented.png`、`cloud_community_device_b.png`、`cloud_community_device_b_reply.png`

## BP 模拟器与实时大屏（v1.24.0）

### GET /api/bp/?team1=&team2=&fmt=bo3

按历史地图战绩推演两队的 BP（禁用与选用）与系列赛结果。`team1` / `team2` 为战队 ID（必填、不能相同）；`fmt` 为赛制：`bo1` / `bo3`（默认）/ `bo5`。注意：参数名用 `fmt`，因为 `format` 是 DRF 的内容协商保留参数（传 `?format=bo3` 会被当成渲染格式并返回 404）。

8 张现役图池的流程：BO1 主客队交替禁用 7 张、剩余 1 张直接比赛；BO3 禁 2 → 选用 2 → 禁 2 → 主队再禁 1，剩余 1 张决胜；BO5 禁 2 → 选用 4 → 主队再禁 1，剩余 1 张决胜。禁用阶段选「己方预测胜率最低」的剩余地图，选用阶段选「己方预测胜率最高」的剩余地图，并列时按固定图序打破。

模型：对已结束比赛逐图统计（贝叶斯平滑先验 4 场），地图实力分 = 该图平滑胜率 60% + 整体平滑胜率 25% + 现役阵容平均 Rating 15%；双方实力差经 Sigmoid 映射为单图胜率并限制在 12%~88%；系列赛胜率与比分分布用动态规划精确计算（BO1 先到 1、BO3 先到 2、BO5 先到 3）。

响应 `data` 字段：

| 字段 | 说明 |
| --- | --- |
| `team1` / `team2` | 战队档案：`id`、`name`、`short_name`、`logo_url`、`region_label`、`ranking_points`、`avg_rating`、`played`、`wins`、`win_rate`、`recent_win_rate` |
| `format` / `format_label` / `best_of` | 赛制（`bo1` / `bo3` / `bo5`）、展示名、系列赛胜场所需大分（1 / 3 / 5） |
| `win_rate1` / `win_rate2` | 系列赛胜率（两者之和为 100） |
| `predicted_score` / `predicted_winner` / `predicted_winner_side` | 最可能比分（如 `2:1`）、预测胜者档案、`team1` 或 `team2` |
| `score_distribution[]` | 各终局比分概率 `{score, prob, winner}`（BO1 2 项 / BO3 4 项 / BO5 6 项） |
| `steps[]` | 8 步流程：`order`、`action`（`ban` / `pick` / `decider`）、`action_label`、`team_id`、`team_short_name`、`team_name`、`team_logo_url`、`map{slug,name,label,name_cn,icon,accent}`、`win_prob`、`opponent_win_prob`、`reason` |
| `maps[]` | 8 张图池：`status`（`ban` / `pick` / `decider`）、`status_label`、`step`、`team_short_name`、`win_prob1/2`、`strength1/2`、`team1/team2{played,wins,losses,win_rate,usage}`、`sample_played` |
| `map_results[]` | 实际出场地图（BO1 1 张 / BO3 3 张 / BO5 5 张）：`order`、`role`（`pick` / `decider`）、`role_label`、`picked_by_short_name`、`win_prob1/2`、`predicted_winner`、`predicted_winner_short_name`、`team1/team2` 统计 |
| `sample` | 样本：`matches`、`start_date`、`end_date`、`maps` |
| `method` / `note` / `generated_at` | 模型说明、口径提示、生成时间 |

错误：缺 `team1` / `team2`、两队相同、`fmt` 非法返回 400（40001）；队伍不存在返回 404（40401）。无现役阵容的战队也可推演：现役均评按 1.00、地图胜率按平滑先验估计。

### GET /api/live/

实时大屏（直播数据中心），响应头 `Cache-Control: no-store`，前端每 5 秒轮询一次。

| 字段 | 说明 |
| --- | --- |
| `generated_at` / `refresh_ms` / `clock` | 生成时间、建议刷新间隔（5000 毫秒）、服务器 `date` / `time` / `weekday` |
| `live` | `count`、`real_live_count`、`demo_live_count`、`matches[]`（真实赛程与演示联赛进行中比赛，字段同赛程列表并附 `source` / `source_label` / `detail_id`）、`today{date,total,live,upcoming,finished,real_total,demo_total}` |
| `next[]` | 最近 3 场待开赛（含 `source`、`detail_id`） |
| `pulse` | 热度（演示口径）：`mode`（`live` / `warm` / `idle`）、`viewers_total`、`events_per_sec`、`events_per_minute`、`points[]`（12 个 5 秒采样点：`t` / `viewers` / `events`）、`regions[]`（EU / AM / AS 的事件数、平均观众与份额）、`maps[]`（8 张图的峰值观众与 5 分钟事件数）、`note` |
| `feed[]` | 实时动态：`kind`（`community` / `comment` / `match` / `upcoming` / `result` / `pulse`）、`text`、`time`、`when`、`tag`、`to` |
| `community` | 社区统计：`posts`、`comments`、`likes`、`today_posts`、`today_comments` |
| `db` | 数据库计数：`teams`、`players`、`active_players`、`benched_players`、`matches`、`finished_matches`、`stats`、`events`、`transfers` |
| `pipeline` | 集群快照：`collected_at`、`source`、`note`、`hosts[]`、`layers[]`（L1~L7：`code`、`name`、`tech`、`status`、`headline`、`metrics`）、`run`（时长 / 触发 / 批次 / 水位 / checkpoint）、`stream_queries[]`（`region_1m` update、`map_5m` append）、`ads_tables[]` |

- 直播场次与今日统计按当前时间实时推进；社区动态来自已落库的帖子与评论。
- 热度曲线 / 赛区分布 / 地图峰值为按当前直播场次与 5 秒采样生成的**演示口径**（事件结构与 `streaming/producer.py` 的 `viewer_tick` 一致），页面已标注说明；`pipeline` 为 VMware 三节点集群最近一次实测快照（`backend/apps/core/data/realtime_snapshot.json`）。
- 前端：`uniapp/pages/live/live.vue`（自动刷新倒计时 / 暂停 / 立即刷新 / 点击直播卡片进入详情）；接口封装 `getLiveCenter()`、`getBpSimulation(team1, team2, fmt)`；首页快捷入口 8 → 10 个（新增 BP 模拟 / 实时大屏）。
- 界面实测截图：`docs/screenshots/cloud_bp_main.png`、`cloud_bp_verdict.png`、`cloud_bp_board.png`、`cloud_bp_steps.png`、`cloud_bp_played.png`、`cloud_bp_pool.png`、`cloud_bp_method.png`、`cloud_bp_bo5.png`、`cloud_bp_after_pick.png`、`cloud_live_main.png`、`cloud_live_heat.png`、`cloud_live_feed.png`、`cloud_live_pipeline.png`、`cloud_live_stream.png`、`cloud_live_paused_resumed.png`、`cloud_home_shortcuts.png`

## 我的战绩（v1.25.0）

### GET /api/mystats/official/?steamid=

CS2 官方匹配（官匹）个人数据面板。`steamid` 支持 17 位 SteamID64、个人资料链接（`/profiles/<17位>`）与好友代码（纯数字 ≤10 位，`+ 76561197960265728` 换算为 SteamID64）；自定义资料 ID（`/id/<name>`）需访问 Steam 社区解析，返回 400 并提示改填。

上游：`POST https://api.wmpvp.com/api/csgo/home/official/detailStats`（请求头 `gameType: 1,2`、`gameTypeStr: 1,2`、秒级时间戳 `t`，请求体 `toSteamId` / `mySteamId` / `accessToken=""`），按 SteamID64 查询、无需登录凭据；返回的是 Valve 官方匹配近期约 100 场统计（**不是**完美平台 / 5EPlay 对局），服务端 10 分钟内存缓存，响应头 `Cache-Control: no-store`。

响应 `data` 字段：

| 字段 | 说明 |
| --- | --- |
| `platform` / `platform_label` / `source` / `source_note` / `checked_at` | 数据源标注（`official` / 官匹 · CS2 官方匹配 / 完美世界电竞 · 官匹数据中心）、口径说明、本次查询时间 |
| `steamid` / `has_data` | SteamID64；是否有官匹数据（`cnt > 0`；玩家关闭战绩展示时接口只返回昵称，`has_data=false`） |
| `profile` | `steamid`、`nickname`、`avatar`（`cdn.wmpvp.com` 原图，前端走头像代理）、`friend_code`、`hours` |
| `score` | `rank`（官匹分数 CS Rating，未定级为 0）、`career_wins`（生涯累计胜场 `historyWinCount`） |
| `metrics` | `matches`（`cnt`，近期约 100 场）、`wins` / `losses`（按场次 × 胜率反算）、`win_rate`、`kd`、`rating`、`adr`、`kast`（接口已是百分数，如 75 表示 75%）、`rws`、`hs_rate`、`entry_rate`、`awp_rate`、`flash_rate`（0~1 小数已换算为百分数）、`kills`、`deaths`、`assists`、`multi{k3,k4,k5}` |
| `trend[]` | 近 30 场等长序列按下标对齐：`index`、`rating`、`score`、`rws`（`historyDates` 有 100 条，与 30 条序列不对齐，不带日期） |
| `maps[]` | 按场次降序：`code`、`name`、`slug` / `icon`（8 张现役图对应 `/media/maps/<slug>_icon.png`，`de_cache` 等退役图 `icon` 为空）、`matches`、`wins`、`losses`、`win_rate`、`rating`（`ratingSum / totalMatch`）、`adr`、`hs_rate`、`first_kills`、`mvp` |
| `weapons[]` | 击杀 Top8：`name`、`slug` / `icon`（匹配 `data/weapons.json`，官匹名「M4A1消音型」→ 武器库 `m4a1-s`）、`kills`、`headshots`、`hs_rate`、`matches` |

错误：`steamid` 为空 / 无法识别 / 自定义 ID 返回 400（40001，`data.errors.steamid` 给出原因）；上游网络失败或业务码非 0 返回 500（50001）。口径细节见 `apps/core/player_stats.py` 顶部说明。实测（2026-12-19，本地与云端一致）：`steamid=76561198159976336` → 刀芬奇 / 22409 分 / 100 场（53 胜 47 负）/ Rating 1.27 / KD 1.30 / 10 图 / 8 武器 / 30 点趋势；好友代码 `1234567890` → `76561199194833618`。

### GET /api/mystats/avatar/?url=

头像代理：`cdn.wmpvp.com` 校验 Referer，浏览器直连带本站 Referer 会 403；后端补 `Referer: https://pvp.wanmei.com/` 转发并做 1 小时内存缓存（响应 `Cache-Control: public, max-age=3600`）。仅允许 `https://cdn.wmpvp.com/avatars/<文件名>`（文件名字符白名单、拒绝 `..`），其余地址返回 400（40001）；上游失败返回 500（50001）。

- 前端：`uniapp/pages/mystats/mystats.vue`（绑定表单 / 玩家卡 / 总览·趋势·地图·武器四标签 / 更换账号 / 解除绑定 / 刷新）、`uniapp/utils/mystats.js`（本地绑定 `csgo_mystats_binding_v1` 与输入解析）、`getOfficialStats()` / `statsAvatarUrl()`；「我的」页新增「我的战绩」入口横幅。测试：`MyStatsTests` 5 项（SteamID 解析、折算口径、接口与缓存、错误码、头像代理白名单与转发）。
- **完美平台 / 5EPlay**：个人战绩只在各自客户端登录态可见（完美平台 `appengine.wmpvp.com` 接口需 accessToken；5E 旧版公开玩家页 `arena.5eplay.com/data/player/<id>` 已下线返回 404，客户端接口 `api-client-arena.5eplay.com` 需 Bearer 令牌），本系统不收集平台账号密码与令牌，页面以「接入状态」卡片说明，不提供伪造数据。
- 界面实测截图：`docs/screenshots/cloud_mystats_bind.png`、`cloud_mystats_overview.png`、`cloud_mystats_trend.png`、`cloud_mystats_maps.png`、`cloud_mystats_weapons.png`、`cloud_mystats_platforms.png`、`cloud_mystats_mine.png`
