# 地图与选手照片素材说明

本次为玩家系统补齐了**真实、可对应**的地图与选手照片，所有文件已随项目本地化，运行时不依赖外网。

## 1. 地图（8 张现役 CS2 地图）

| 项目 | 说明 |
| --- | --- |
| 地图范围 | Mirage、Inferno、Nuke、Ancient、Anubis、Dust2（展示名 Dust II）、Train、Overpass |
| 素材内容 | 每张地图 1 张官方图标（五边形地图徽章）+ 1 张官方雷达俯视图 |
| 来源 | Valve CS2 游戏资源，取自开源镜像仓库 `MurkyYT/cs2-map-icons`（官方 depot 提取，README 声明资源版权归 Valve 所有，仅课程演示使用） |
| 本地路径 | `frontend/public/media/maps/<slug>_icon.png`、`<slug>_radar.png`；H5 缩小版在 `uniapp/static/maps/`（图标 128px PNG，雷达 512px WebP） |
| 对应关系 | 地图名 `Mirage/Inferno/Nuke/Ancient/Anubis/Dust2/Train/Overpass` 与图标/雷达文件名逐一对应，`Dust2` 对应官方 `de_dust2`，界面显示 `Dust II` |

展示位置：
- **地图图池页** `/maps`：顶部大图显示当前选中地图的官方雷达 + 图标 + 中文名 + 场次/占比/热度排名；点击下方 8 张卡片切换。
- **首页 / 数据分析**：嵌入「地图图池」面板（官方雷达 + 图标 + 场次）。
- **比赛卡片**：每场比赛显示该场地图的官方图标与地图名，点击进入对应地图。
- **移动端 H5**：总览/检索的比赛行显示地图图标；详情页展示地图图标、中文名与官方雷达图。
- **接口**：`GET /api/maps/?` 返回 8 张地图的名称、中英文名、`icon`、`radar`、`match_count`、`ratio`、`note`。

## 2. 选手照片（当前 164 名在队选手 / 共 274 张）

| 项目 | 说明 |
| --- | --- |
| 覆盖范围 | v1.23.0（2026-12-19 按 HLTV / Liquipedia 现役名单核对）后：30 支有现役阵容的战队共 143 名现役 + 21 名替补 = 164 人；另有 6 家俱乐部（3DMAX / ENCE / COL / C9 / ATOX / Passion UA）当前无现役 CS2 阵容不登记选手；`/media/players/` 共 274 张 WebP（含已离队 / 历史选手头像） |
| 照片来源 | 建库首批来自 ProSettings.net 公开选手页（400×400 透明底半身/全身照）；v1.23.0 新增 55 张：HLTV `img-cdn.hltv.org/playerbodyshot` 46 张（400×417 透明底 PNG，经云端服务器下载）、ProSettings 4 张（deko / s1zzi / Jerry / gtw）、Liquipedia 选手页活动照片 4 张（DarkMeister / DANK1NG / Martinez / V$m，CC-BY-SA，人工框选人脸裁切）、Trash 暂无公开照片用深色字母徽标占位 |
| 处理方式 | Pillow 读取透明通道，以头部区域（实体顶端 26% 宽度）自动确定人脸中心并裁切为 300×300 圆形头像，转 WebP（约 10–20KB/张，共约 3.0MB） |
| 本地路径 | `frontend/public/media/players/<slug>.webp` |
| 对应关系 | `backend/apps/core/media_assets.py` 中 `PLAYER_AVATARS`：昵称 → `/media/players/<slug>.webp` 一一对应，共 280 条（含历史昵称与别名：`fEAR→fear.webp`、`matys→matys.webp`、`jackasmo→jackasmo.webp`、`Alkaren→alkarenn.webp`、`Westmelon`、`v$m→vsm.webp`、`Jerry`）；种子数据 `avatar_url` 直接写入该路径，不再使用 `ui-avatars.com` 字母头像 |
| 昵称别名处理 | `ZywOo→zywoo`、`apEX→apex`、`NiKo→niko`、`m0NESY→m0nesy`、`device→dev1ce`、`kRaSnaL→krasnal`、`huNter-→hunter`、`bLitz→blitz`、`SL1M→sl1m3` 等，映射表见 `media_assets.py` |
| 使用声明 | 选手肖像版权归原摄影方/选手/俱乐部所有；此处仅按公开页面用于课程作业演示，不用于商业分发，正式公开上线请替换为授权素材 |

展示位置：首页 MVP/转会/搜索下拉、选手列表与选手详情（详情页放大为 112px 圆形实照）、战队详情阵容、PK 页、移动端可继续复用同一 `avatar_url`。

## 3. 数据与代码改动

- `seed_data.py`：36 支战队均配置 5 人真实名单（如 SAW：MUTiRiS/arrozdoce/ewjerkz/story/Ag1l；RA：Kaze/Summer/Somebody/Attacker/advent；Aurora：woxic/XANTARES/Wicadia/jottAAA/MAJ3R 等）；`create_players` 遇到缺名单直接报错，不再生成虚构球员；`verify` 校验所有选手头像为本地 `/media/players/` 路径、地图名均在 8 张现役地图内。
- `backend/apps/core/maps.py` + `MapListView`：新增 `GET /api/maps/`，一次返回 8 张地图的官方素材路径与使用场次/占比。
- `frontend/src/utils/maps.js`、`MapPool.vue`、`MapsView.vue`：前端地图元数据、图池组件与 `/maps` 页面；导航栏新增「地图」；`MatchCard` 增加地图图标标签；首页与数据分析嵌入地图图池。
- `uniapp/utils/maps.js` 与三个页面：比赛行显示地图图标；详情页展示地图图标与雷达图。
- 符号链接/路径：`/media/...` 由 Nginx 从 `/opt/www/web/media` 直接提供；Vite 开发时由 `frontend/public/media` 提供；H5 的地图图标/雷达在 `/h5/maps/`（构建时由 `uniapp/static` 复制）。

## 4. 复现脚本

- `tools/build_media.py`：从 ProSettings 选手 sitemap 与 `MurkyYT/cs2-map-icons` 重新拉取、裁切选手头像并生成 `media_assets.py`（建库首批 188 张头像成功 188、失败 0；8 张地图图标+雷达全部生成）。
- `tools/build_roster_avatars.py`（v1.23.0）：为核对后的新名单补齐 55 张头像——HLTV bodyshot 沿用「透明通道头部 26% 自动定中心」裁切、ProSettings 同法裁切、Liquipedia 活动照片按人工框选坐标裁成 300×300、Trash 生成深色圆形字母徽标；输出仍为 300×300 RGBA WebP。
- 本次素材抓取时的中间元数据保存在构建环境，不随仓库提交；脚本可直接复用。

## 5. 战队真实队标（v1.9.0）

| 项目 | 说明 |
| --- | --- |
| 覆盖范围 | 36 支战队全部替换为真实队标，不再使用 ui-avatars 字母头像 |
| 来源 | HLTV 公开战队页 `profile-team-logo-container` 中的队标资源（24 支为 PNG，12 支为官方 SVG，如 Vitality、Spirit、MOUZ、NaVi、Falcons、G2、FURIA、MongolZ、TYLOO、Astralis、FaZe、paiN、Liquid、Lynn Vision、NIP、HEROIC、SAW、3DMAX、MIBR、ENCE、Complexity、Virtus.pro、BIG、Rare Atom、BetBoom、Aurora、Cloud9、Imperial、M80、fnatic、ATOX、B8、PARIVISION、Wildcard、Passion UA、9z） |
| 处理方式 | PNG 直接读取透明通道并裁剪空边；SVG 用 Chrome 无头浏览器栅格化后裁剪；统一等比缩放到 144px 并居中放入 160×160 透明画布，输出 WebP（单张约 2–12KB，36 张共约 280KB） |
| 本地路径 | Web：`frontend/public/media/teams/<slug>.webp`；H5：`uniapp/static/teams/<slug>.webp`（构建后位于 `/h5/teams/`） |
| 对应关系 | `backend/apps/core/media_assets.py` 中 `TEAM_LOGOS`（战队简称 → slug）与 `team_logo_url()`；`uniapp/utils/teams.js` 维护全称/简称/别名 → slug 映射，供 `TeamLogo.vue` 使用 |
| 后端数据 | `Team.logo_url` 已由种子脚本与线上 MySQL 更新为 `/media/teams/<slug>.webp`；Web 端 `TeamLogo.vue` 改为浅色圆角底衬 + `object-fit: contain`，保证深色队标可见 |
| 使用声明 | 战队队标与商标版权归各俱乐部所有；此处仅按公开页面用于课程作业演示，不用于商业分发，正式公开上线请替换为授权素材 |

展示位置：移动端「赛事 → 战队」卡片、「比赛」卡片与详情页比分卡、发现页积分榜领跑、数据总览积分榜、战队排行与战队详情、选手榜/推荐/搜索，以及 Web 端战队榜、赛程卡、战队详情、赛事页、选手雷达页等。

## 6. CS2 武器库与皮肤（v1.10.0）

| 项目 | 说明 |
| --- | --- |
| 数据来源 | `ByMykel/CSGO-API`（GitHub 开源 CS2 数据 API，MIT 许可；使用其 `public/api/zh-CN/base_weapons.json` 与 `skins.json`，中文武器名/描述、皮肤中文名、稀有度、磨损区间、StatTrak / 纪念品标记、收藏品/武器箱来源；图片为 API 指向的 Steam CDN 经济物品图） |
| 数值来源 | GameGrids `gamegrids.io/cs2/zh/weapons/` 分类页与武器详情页：价格、基础伤害、爆头伤害、爆头倍率、射速 RPM、弹匣/备弹、护甲穿透、换弹时间、移动速度、击杀奖励、等级；宙斯 x27 电击枪（一击必杀、单发充能）按游戏内武器参数单独补充 |
| 收录范围 | 55 把武器（v1.22.0）：枪械 35 把——步枪 7（AK-47、M4A1消音版、M4A4、加利尔AR、法玛斯、AUG、SG 553）、狙击枪 4（AWP、SSG 08、SCAR-20、G3SG1）、冲锋枪 7（MP9、MAC-10、UMP-45、P90、MP7、MP5-SD、PP-野牛）、手枪 10（USP消音版、沙漠之鹰、格洛克18型、Tec-9、FN57、P250、CZ75自动型、P2000、双持贝瑞塔、R8左轮手枪）、霰弹枪 4（新星、XM1014、截短霰弹枪、MAG-7）、机枪 2（M249、内格夫）、装备 1（宙斯x27电击枪）；匕首 20 把（爪子刀、蝴蝶刀、M9 刺刀、刺刀、短剑、锯齿爪刀、骷髅匕首、猎杀者匕首、折叠刀、暗影双匕、熊刀、系绳匕首、求生匕首、流浪者匕首、折刀、鲍伊猎刀、穿肠刀、弯刀、海豹短刀、廓尔喀刀，无购买价格与枪械数值） |
| 皮肤范围 | 全部 2152 款皮肤：枪械皮肤 1456 款（AK-47 61 款、格洛克18型 59 款、P250 58 款、MAC-10 57 款……宙斯x27 7 款）+ 匕首皮肤 696 款（爪子刀 41、蝴蝶刀 41、M9 刺刀 41、刺刀 41、猎杀者匕首 41、折叠刀 41、暗影双匕 41、弯刀 41、鲍伊猎刀 41、穿肠刀 41、短剑 31、锯齿爪刀 31、骷髅匕首 31、熊刀 31、系绳匕首 31、求生匕首 31、流浪者匕首 31、折刀 31、海豹短刀 19、廓尔喀刀 19；稀有度均为隐秘级），名称与图片一一对应 |
| 本地路径 | 武器图标：`frontend/public/media/weapons/icons/<slug>.webp`（55 张：35 枪械 + 20 匕首，约 0.6MB）；皮肤图：`frontend/public/media/weapons/skins/<skin-id>.webp`（2152 张：1456 枪皮 + 696 刀皮，约 29MB，360×270 透明 WebP）；部署后 Nginx 从 `/media/weapons/` 提供，H5 同源引用 |
| 数据文件 | `backend/apps/core/data/weapons.json`（约 1.8MB，由 `tools/build_weapons.py` 生成，后端 `apps/core/weapons.py` 读取并裁剪为接口响应） |
| 皮肤参考估价（v1.22.0） | 所有皮肤带 `price`（人民币，演示口径，非实时市场价）：枪皮按稀有度基数（消费级 6 / 工业级 14 / 军规级 36 / 受限级 95 / 保密级 320 / 隐秘级 1050 / 违禁 6500）× 0.86~1.22 确定性系数，StatTrak ×1.18、纪念品 ×1.08；刀皮基础 3200 × 刀型系数（爪子刀 1.25、蝴蝶刀 1.3、M9 刺刀 1.2 … 弯刀 / 穿肠刀 / 折刀 0.75）× 皮肤系列倍率（红宝石 3.2、蓝宝石 3.0、黑珍珠 2.8、绿宝石 2.6、渐变之色 1.9、虎牙 1.8、表面淬火 1.7、伽玛多普勒 1.6、多普勒 1.45 …）× 0.86~1.22；`>=100` 取整到 10 元，重建数据结果稳定 |
| 使用率口径 | 无公开逐武器实时使用率接口，`usage` 字段为按职业赛场公开击杀占比整理的经验值（AK-47 36.5%、M4A1消音版 14.7%、AWP 13.7% 等，脚本内归一化到 100%），仅用于课程演示；接口 `usage_note` 与页面注释均有说明 |
| 使用声明 | 武器与皮肤图像、名称版权归 Valve 及原设计者所有，数据与图片来自公开仓库 `ByMykel/CSGO-API`，仅用于课程作业演示，不用于商业分发 |

展示位置：移动端底部「武器」Tab（`#/pages/weapons/weapons`，顶部「武器 / 探员 / 自定义」三段）与武器详情页（`#/pages/weapon/weapon?slug=ak-47` 或 `?slug=karambit`）：分类筛选（含匕首 20）、排序下拉、枪械价格/射速/爆头/使用率对比行（匕首为皮肤数 / 估价起 / 估价顶）；详情页主视觉、4 项核心数值（匕首为皮肤 / 稀有度 / 估价 +「匕首档案」）、使用率环图与 Top6 条形榜（仅枪械）、6 项数值条 + 6 项属性格、同类武器、稀有度筛选的皮肤双列网格（带参考估价）与皮肤详情弹层；「自定义」为个人橱窗（探员立绘 + 主武器 / 副武器 / 匕首皮肤 + 参考总价值，搭配存档 `localStorage.csgo_loadout_v1`）。

## 7. 武器库构建脚本（tools/build_weapons.py）

- `tools/build_weapons.py`：从 jsDelivr / gh-proxy 镜像拉取 CSGO-API 中文 `base_weapons.json` 与 `skins.json`，抓取 GameGrids 6 个分类页 + 34 个详情页解析数值，并发下载 Steam CDN 图片并转码 WebP，输出 `weapons.json` 与两套图片目录。v1.22.0 扩充匕首后：751 个图片任务全部成功（0 失败），新增 20 个匕首图标（`icons/`）与 696 张刀皮（`skins/`）共 716 张，累计 55 个武器图标 + 2152 张皮肤；本次用时约 94 秒（GameGrids 抓取约 70 秒 + 图片下载 23 秒）。
- 用法：`python tools/build_weapons.py`（首次/重建）；`--skip-images` 只重建 JSON；`--cache-dir` 指定源文件缓存目录（默认系统临时目录下 `csgo_weapons_src`）。

## 8. CS2 探员（Agents，v1.11.0）

| 项目 | 说明 |
| --- | --- |
| 数据来源 | `ByMykel/CSGO-API` 的 `public/api/zh-CN/agents.json`（中文探员名、中文背景故事、稀有度、所属阵营 `team`、所属组织、收藏品系列与头像），图片为 API 指向的 Steam CDN 探员立绘 |
| 收录范围 | 63 位探员，按阵营拆分：**T 阵营（恐怖分子）34 位**、**CT 阵营（反恐精英）29 位**；稀有度 4 档：大师 16、非凡 15、卓越 16、高级 16；系列为“裂网大行动”“激流大行动”“狂牙大行动”探员 |
| 本地路径 | `frontend/public/media/agents/<slug>.webp`（63 张，420×315 透明 WebP，共约 1.3MB）；部署后由 Nginx `/media/agents/` 提供 |
| 数据文件 | `backend/apps/core/data/agents.json`（约 56KB，由 `tools/build_agents.py` 生成，后端 `apps/core/agents.py` 读取） |
| 字段处理 | 名称按 `|` 拆分为探员名（如“残酷的达里尔爵士（迈阿密）”）与所属组织（“专业人士”）；英文名由 `market_hash_name` 同步拆分；`team.id = terrorists` 归为 T 阵营，`counter-terrorists` 归为 CT 阵营 |
| 使用声明 | 探员立绘、名称与背景故事版权归 Valve 所有，数据与图片来自公开仓库 `ByMykel/CSGO-API`，仅用于课程作业演示 |

展示位置：移动端底部「武器」Tab 顶部「武器 / 探员」分段切换进入探员页（`#/pages/weapons/weapons?mode=agents`）：阵营三卡（全部 63 / T 阵营 34 / CT 阵营 29）、稀有度筛选、双列探员卡片（阵营角标 T 橙色 / CT 蓝色 + 稀有度 + 组织）；点进探员详情页（`#/pages/agent/agent?slug=...`）展示阵营色主视觉、阵营说明、探员档案（所属组织 / 稀有度 / 所属系列 / 阵营 / 英文名 / 编号）、背景故事与同阵营探员推荐。

## 9. 探员构建脚本（tools/build_agents.py）

- 从 jsDelivr / gh-proxy 镜像读取 CSGO-API 中文 `agents.json`，解析阵营、稀有度与组织，并发下载 63 张头像并转码为 420×315 WebP，生成 `agents.json`。本次执行结果：63 张头像全部成功（0 失败，约 2.4 秒）。
- 用法：`python tools/build_agents.py`（`--skip-images` 只重建 JSON，`--refresh` 强制重新下载）。

## 10. 赛程选手战绩与直播链接（v1.18.0）

| 项目 | 说明 |
| --- | --- |
| 数据文件 | `backend/apps/core/data/real_match_stats.json`（由 `tools/build_schedule_stats.py` 生成，`python tools/build_schedule_stats.py` 可重建） |
| 战绩来源 | HLTV 比赛记分板（K-D、ADR、KAST）、虎扑电竞 / 腾讯新闻战报（逐图 K/D/A）、ggscore / Subtick（12-17 NEXVOID vs TYLOO 逐图 K/D/A）；抓取时间 2026-12-18 23:10（北京时间） |
| 覆盖场次 | 12-17 ESL 挑战者联赛 S52 NEXVOID 0:2 TYLOO；12-18 极限之地 CW 0:1 TYLOO、FlyQuest 0:1 TYLOO、FlyQuest 2:0 CW；ESL BO5 决赛 ex-Alter Ego 2:2 TYLOO（前 4 图数据，图五 Inferno 进行中，逐图明细暂只含 Anubis）；12-19 Lynn Vision vs 100RA、BC.Game vs 6yuBoJlbl 仅首发阵容（HLTV / 赛事官方名单） |
| 计算口径 | 「全场」为各图按回合数加权：击杀/死亡/助攻累加，ADR 与 KAST 按回合数加权平均；HLTV 不提供助攻时 `a` 为 `null`，页面只显示击杀 / 死亡 |
| 直播链接 | 哔哩哔哩 CSGO 官方赛事直播间 `https://live.bilibili.com/21622811`（房间标题「2026极限之地CS亚洲公开赛」，主播账号「CSGO官方赛事」，抓取时在线 2 万+）；`real_schedule.json` 每场 `stream` 字段可单独配置链接 |
| 说明 | 战绩为静态快照，页面底部标注数据来源与更新时间；选手口径与 HLTV 记分板一致（不含教练），仅课程作业演示使用 |

## 11. 赛程选手头像（v1.19.0）

| 项目 | 说明 |
| --- | --- |
| 生成脚本 | `tools/build_schedule_avatars.py`（缓存目录 `E:/vmware-csgo/media_probe/schedule_avatars/`，输出 `frontend/public/media/players/<昵称小写>.webp`，300×300 WebP quality 86） |
| 数量 | 真实赛程 45 名选手中 **44 名有真实照片**，新增 30 张（`/media/players/` 188 → 218）；`Bloody`（ex-Alter Ego / 巴基斯坦选手 Zain Talha）暂无公开可核实照片，接口返回 `null`，页面用「BL」姓名首字母徽标兜底，不伪造照片 |
| prosettings.net | 21 名选手公开头像（Efire、ICY、INS、L1haNg、MiQ、ROUX、Vexite、XigN、Zero、adeX、aliStair、asap、cool4st、erkaSt、fury5k、neaLaN、nettik、sk0R、tikuak、xerolte、yAmi），沿用 `build_media.py` 的人脸裁切逻辑（原图 400×400 透明底） |
| ZOWIE 极限之地 2026 官方阵容海报 | 100RA（`image-20.png`：Aceari、HenX、anotherrr）与 6yuBoJlbl（`image-21.png`：stratefly、tasman、Pump），来源 csgo.com.hk《十二強齊聚上海！ZOWIE eXTREMESLAND 2026 極限之地亞洲公開賽總決賽參賽陣容前瞻》（2026-12-13），按海报坐标裁切人脸 |
| Liquipedia | PokemoN（`File:PokemoN.png`）、Rate（`File:Rate_ihc.jpg`）、Shadiy（`File:Shadiy_at_La_Coupe_2023.jpeg`），CC-BY-SA，裁切人脸 |
| 口径 | 昵称与 `real_match_stats.json` / HLTV 记分板一致；仅为课程作业展示使用，素材版权归原权利人所有 |

## 12. 胜负猜测与地图点位数据（v1.20.0）

| 项目 | 说明 |
| --- | --- |
| 胜负猜测 | 训练/统计样本为本地 SQLite `backend/db.sqlite3` 中的 375 场已结束比赛（2025-01 ~ 2026-12，355 场已结束 + 20 场进行中/未开始不计入），由课程数据集 `seed_data` 导入；模型实现见 `backend/apps/core/predict.py`，不使用外部预测服务 |
| 预测口径 | 逻辑回归（Logistic）式线性评分：历史胜率 35% + 近 10 场状态 30% + 阵容均评 Rating 20% + 战队积分 15%；有历史交手时按交手次数取 10%~35% 权重以交手胜率修正；页面与接口均标注「仅供观赛娱乐参考，不构成投注建议」 |
| 地图点位 | `backend/apps/core/data/map_utilities.json`：8 张现役地图（Mirage / Inferno / Nuke / Ancient / Anubis / Dust II / Train / Overpass），每图 5 个点位（A 包点、B 包点、中路、连接等），共 40 个点位、114 条道具 |
| 坐标口径 | 点位 `x`、`y` 为雷达俯视图 768×768 的归一化坐标（0~1），结合 `frontend/public/media/maps/*_radar.png` 核对了 A/B 包点与主要通道位置 |
| 道具内容 | 参考 CS2 社区常用打法整理（烟雾弹 / 闪光弹 / 燃烧弹 / 高爆手雷，标注 T / CT 阵营），仅作战术科普，不代表职业比赛固定战术；不涉及图片素材 |
| 电竞经理 | 阵容、选手 Rating/角色、战队积分全部来自本地数据库（36 队 / 164 人：143 现役 + 21 替补，v1.23.0 起只取现役选手、现役不足 5 人的队伍不可执教），模拟算法与比赛结果由前端基于真实数据实时计算，不使用真实选手照片之外的额外素材；进度只保存在本机浏览器 `localStorage` |

## 13. 我的战绩官匹数据（v1.25.0）

| 项目 | 说明 |
| --- | --- |
| 官匹数据源 | 完美世界电竞公开的官匹数据中心接口 `POST https://api.wmpvp.com/api/csgo/home/official/detailStats`（免登录、按 SteamID64 查询；请求头 `gameType: 1,2` 与秒级 `t` 缺一返回 statusCode 14），返回 CS2 官方匹配近期约 100 场统计；**不是**完美平台 / 5EPlay 的平台对局记录 |
| 字段口径 | 比率字段 `winRate` / `headShotRatio` / `entryKillRatio` / `awpKillRatio` / `flashSuccessRatio` 为 0~1 小数，`kast` 已是百分数（75 表示 75%）；`cnt`（近期场次 100）与 `historyWinCount`（生涯胜场）不同池；趋势取 `historyRatings` / `historyComprehensiveScores` / `historyRws` 等长的 30 条按下标对齐，`historyDates` 100 条不对齐不参与 |
| 头像 | 官匹接口返回 `cdn.wmpvp.com/avatars/*.jpg`，该域校验 Referer（浏览器直连带本站 Referer 会 403），由后端 `GET /api/mystats/avatar/` 补 `Referer: https://pvp.wanmei.com/` 代理并内存缓存 1 小时；白名单仅 `cdn.wmpvp.com/avatars/` 图片文件，不落地保存 |
| 图标复用 | 地图用 `frontend/public/media/maps/<slug>_icon.png`（8 张现役图）；退役图（de_cache / de_cbble / de_fachwerk 等）只显示文字占位并标「非现役」；武器图标按名称匹配 `backend/apps/core/data/weapons.json`（官匹名「M4A1消音型」→ `m4a1-s`，实测 26 个官匹武器名全部命中：AK47→ak-47、弯刀→falchion-knife、SSG08→ssg-08、宙斯X27电击枪→zeus 等） |
| 未接入平台 | 完美平台（`appengine.wmpvp.com` 接口需客户端登录态 accessToken，观将台搜索也需登录；公开 `api.wmpvp.com` 仅官匹统计）与 5EPlay（旧版 `arena.5eplay.com/data/player/<id>` 已 404，`api/data/player/*` 返回空壳，客户端 `api-client-arena.5eplay.com` 需登录）均无公开免登录个人战绩接口；本系统不采集平台账号密码或令牌，页面如实说明 |
| 安全与隐私 | 绑定信息（SteamID64 / 昵称 / 头像地址）只存本机 `localStorage`（`csgo_mystats_binding_v1`）；后端 10 分钟内存缓存官匹原始统计、1 小时缓存头像；头像代理限制目标域名与路径前缀防 SSRF；官匹数据经 HTTPS 直连上游，不经第三方代理 |

## 14. 地图点位实战高光视频（B 站，v1.31.0）

| 项目 | 说明 |
| --- | --- |
| 来源 | 哔哩哔哩（bilibili.com）公开视频，40 条点位锦集各挂 1 条真实选手实战 / 高光剪辑，40 个 bvid 互不相同 |
| 检索与校验 | `tools/bili_probe.py`（WBI 签名搜索 + `wbi/view` 详情）、`tools/bili_combo.py` / `bili_extra.py` 按选手 + 地图定向检索、`tools/pick_bili.py` / `pick_combo.py` 粗筛、`tools/bili_picks.json` 人工定稿、`tools/verify_bili_picks.py` 逐条校验在线 / 横屏 / 标题 / UP 主 / 时长 / cid、`tools/build_map_videos.py` 写入 `map_highlights.json` 的 `video` 字段 |
| 播放方式 | 不下载、不转存视频；页面内嵌官方播放器 `https://player.bilibili.com/player.html?bvid=<bvid>&page=1&high_quality=1&danmaku=0&autoplay=1&cid=<cid>&aid=<aid>`（16:9 iframe），并保留「在 B 站打开」外链。视频流由 B 站域名提供，离线 / 无公网时弹层会提示无法加载，可改用「看战术复盘动效」 |
| 内容口径 | 视频是第三方 UP 主投稿的选手实战 / 高光剪辑，用于「看到真实职业选手的操作」，与本站文字复盘（示意推演）的具体回合并非一一对应；弹层与页脚均标注「第三方实战剪辑，非本段复盘对应录像」。版权归原 UP 主与 B 站所有，仅作课程项目演示与外链引用 |
| 覆盖选手 | ZywOo、ropz、NiKo、donk、m0NESY、w0nderful、mezii、frozen、jL、sh1ro、b1t、apEX、torzsi、Jimpphat、Spinx、XANTARES、Techno、woxic、kyousuke、iM、yuurih、bLitz、device、broky、Twistzz、FalleN、flameZ、Jame（28 人 / 40 条） |
| 示例 | mirage A 包点 ZywOo → `BV1LFtwefEDV`（逐帧Explore《这不是透视？3年Top1选手ZywOo的CS2个人集锦！》5:22）；nuke 外场 NiKo → `BV123411b75J`（《Major Niko 核子危机 背身 沙鹰 3发 名场面》0:38）；dust2 中路 NiKo → `BV17sR6YnEV1`（米垃圾的KOKO《【NiKo】一口气看完NiKo沙鹰的15个名场面！》3:24）；anubis 中路 kyousuke → `BV1b9CEzcEzb`（《kyousuke 阿努比斯 格洛克五杀 ACE 名场面！》1:17）；train A 点 device → `BV13K4y197pA`（《2019柏林major device火车3滴血3枪3个头名场面》2:22）；overpass 银行 Jame → `BV1DY411Z7VG`（《Jame time！！！(major名场面)》1:00） |
| 全量清单 | 以 `backend/apps/core/data/map_highlights.json` 各锦集的 `video` 字段为准（`GET /api/maps/utilities/` 原样返回），校验快照见 `tools/out_bili_verified.json` |

## 15. 点位道具教学视频（B 站，v1.32.0）

| 项目 | 说明 |
| --- | --- |
| 来源 | 哔哩哔哩（bilibili.com）公开的道具 / 点位教学投稿，8 张现役地图 × 5 个点位全覆盖，共 87 条（84 个唯一 bvid，少量通用教学在同一地图两个点位复用） |
| 检索与校验 | `tools/find_tutorials.py` 按 40 个点位定向检索（每点位多组关键词，WBI 签名搜索）、`tools/pick_tutorials.py` 粗筛、`tools/tutorial_picks.json` 人工定稿（`type`: 烟 / 闪 / 火 / 雷 / 综合 + 中文短标题）、`tools/verify_tutorial_picks.py` 逐条 `wbi/view` 校验在线 / 标题 / UP 主 / 时长 / cid、`tools/build_map_tutorials.py` 写入 `backend/apps/core/data/map_tutorials.json` |
| 播放方式 | 与实战高光一致：不下载、不转存，页内 16:9 `iframe` 加载 B 站官方播放器 `https://player.bilibili.com/player.html?bvid=…&page=1&high_quality=1&danmaku=0&autoplay=1&cid=…&aid=…`，并提供「在 B 站打开」外链；点位道具页每个道具行按 `type`（或 `all`）匹配教学，点「看教学」直接弹出对应视频 |
| 覆盖示例 | Dust II A 包点：烟 `BV1C3QdYeEns`（A 点蓝箱 / 直角护栏 / 沙袋烟，喵喵摸鱼大队）＋ 闪 `BV1eCU7z2EQ8`（A 门自助闪 + 保护烟，大川CS）；Dust II 中路：烟 `BV16fniz3EvS`、闪 `BV13WMB6SELy`、火 `BV1h142197i6`；Mirage A 包点：`BV1kznjzpEEn`、`BV128XhYMEAX`；Inferno 香蕉道：`BV1Rwad6cEWS`、`BV1ebqJYLEvk`；Nuke 外场：`BV1YQSEBPEgT`、`BV1G58i6eEC6`；Ancient 中路：`BV1zbExzPEjQ`、`BV12nbN6NEJ4`；Anubis 中路：`BV1fJ4m1W7ZT`、`BV16qLo6MEdb`、`BV14wgfzpEHa`；Train 外场：`BV18Nd8Y7EPz`、`BV1byypBoE8i`；Overpass 下水道：`BV1Dot5zmEpa`、`BV1H8FqztE2c`、`BV1Hu4y1p74Y` |
| 内容口径 | 教学为第三方 UP 主个人整理的道具扔法 / 选位演示，部分为竖屏短视频（页内 16:9 播放器内居中显示）；与本站文字说明、选手高光相互独立，不代表职业比赛固定战术；版权归原 UP 主与 B 站所有，仅作课程项目演示与外链引用 |
| 全量清单 | `backend/apps/core/data/map_tutorials.json`（`callouts` 按点位 id 分组，每条含 `type` / `label` / `bvid` / `embed` 等；`GET /api/maps/utilities/` 原样返回在各 `callout.tutorials`），校验快照见 `tools/out_tutorial_verified.json` |

## 16. 近半年比赛记录与战队比赛（v1.33.0）

| 项目 | 说明 |
| --- | --- |
| 真实赛程快照 | 2026-12-17 ~ 12-19 的 ESL 挑战者联赛 S52 亚太区总决赛、ZOWIE 极限之地亚洲公开赛 2026 共 7 场，逐条来自 HLTV / 虎扑（`backend/apps/core/data/real_schedule.json`），在赛程接口中标记 `source: snapshot` |
| 近半年比赛记录 | 站内赛事库（`core_match` 表，由 `seed_data` 生成的 375 场 / 25 项赛事；近半年命中 2026-07 ~ 2026-12 的 IEM Cologne 2026、完美世界亚洲邀请赛 2026、ESL Pro League S24、Thunderpick 世界赛 2026、ESL Challenger 斯德哥尔摩 2026、BLAST Premier 总决赛 2026、IEM Rio 2026，共 99 场）按 `[当前时间 - 183 天, 当前时间 + 10 天]` 窗口并入 `GET /api/schedule/`，标记 `source: database`；与快照同一天的比赛以快照为准不重复计入 |
| 状态与比分 | 站内赛事库比赛的状态 / 终局比分由 `match_state.effective_state()` 按开赛时间与赛制时长推定（未开始 / 进行中 / 已结束）；快照比赛沿用原有推进逻辑 |
| 战队比赛 | `schedule.team_matches(team)` 从合并后的近半年赛程中筛出该队作为 `team1` 或 `team2` 的场次，计算 `team_side` / `opponent` / `team_score` / `opponent_score` / `result`（胜 / 负 / 平 / 未开始 / 直播中）与近半年 `match_summary`；战队详情接口直接内嵌 `recent_matches` 与 `match_summary`，前端「近期比赛」默认 5 条、可展开全部 |
| 观看跳转 | 点击任一场进入比赛详情页：站内赛事库比赛走 `/api/matches/{id}/`，快照比赛走 `/api/schedule/{id}/`；详情页 `stream` 为哔哩哔哩 CSGO 官方赛事直播间 `https://live.bilibili.com/21622811`（观看 / 回看入口） |
| 口径说明 | 近半年历史场次（站内赛事库）为课程项目演示数据（球队 / 赛事 / 赛制 / 队标为真实 CS2 对象，比分与日程由生成脚本产生），赛事中心页脚与接口 `source` 字段均并列标注「站内赛事库 + HLTV / 虎扑」，不冒充逐条抓取的真实历史赛果 |

## 17. 项目更名（v1.34.0）

| 项目 | 说明 |
| --- | --- |
| 名称 | v1.34.0 起项目统一更名为「CS：GO2玩家系统」：定位为面向 CS2 玩家的一站式系统（赛事观赛、玩家战绩、武器探员、社区与内置小游戏），原有七层数据链路、39 个接口与数据库结构保持不变 |
| 前端品牌 | Uniapp H5：`uniapp/index.html` 标题、`manifest.json` 名称与描述、`App.vue` 页面标题、首页品牌名与「GO2」标识、我的页页脚与关于页；PC 端 `frontend`：`index.html` 标题、页头品牌、页脚与路由标题 |
| 本机与文档 | `local_app/server.py` 启动横幅与 `local_app/README.md`；技术文档 `docs/技术文档-CS：GO2玩家系统.docx`（文件名、封面标题与页脚）；`slides/slides.html` 封面与页脚；`docs/demo_video_script.md` 讲稿；部署配置与数仓 SQL 注释 |
| 兼容性 | 目录名、接口路径、数据库文件、云端目录 `/opt/csgo-arena` 与 `/var/www/csgo-arena`、systemd 服务名 `csgo-arena` 均不变；本次仅变更展示名称、文档标题与文件名 |
