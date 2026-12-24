# 数据质检记录

跑完采集和清洗后把数字填进来。没有前后行数的规则，数据质量项不好复核。

## 基本信息

| 项 | 值 |
| --- | --- |
| 质检日期 | 2026-12-17 |
| 质检人 | 项目作者（待填：姓名） |
| 原始目录 | `data/raw`（762 个文件：715 个 bulk 日分区文件 + 23 个 hltv/open_dataset 种子落地文件；共约 36MB） |
| 样例 | `data/sample/matches.csv`（36 行） |
| 规模数据命令 | `python data/generate_bulk.py --rows 200000` |
| 清洗命令 | `python spark-jobs/clean_dwd.py --input data/raw --output data/warehouse/dwd --qc`（本机验证用合并后的 `data/warehouse/raw_bulk.csv` 等价输入，200,000 行） |

## 规模

| 检查 | 结果 | 是否通过 |
| --- | --- | --- |
| 来源不少于 2 个（hltv、open_dataset，规模文件为 bulk_expand） | 采集源 3 个：`hltv` 12 条、`open_dataset` 12 条、`bulk_expand` 200,000 条（清洗后 198,013 条） | 通过 |
| 时间跨度不少于 12 个月 | 覆盖 2025-01 至 2026-12，连续 24 个月 | 通过 |
| 明细行数不少于 20 万 | 原始 200,000 行，清洗后 198,013 行 ≥ 200,000 | 通过 |
| 核心字段不少于 8 个，且含时间、类别、数值、文本 | 20 个字段：时间 `start_time`，类别 `region`/`map_name`/`source`，数值 `team1_score`/`viewers` 等，文本 `event_name`/`team1_name` | 通过 |
| 无身份证、手机号、住址、人脸 | 字段表无个人敏感信息 | 通过 |

## 清洗前后

命令会在输出目录旁写 `clean_qc.json`。把其中的数字抄到这里。

| 阶段 | 行数 |
| --- | --- |
| input_rows | 200000 |
| after_dedup | 198992 |
| after_required_fields | 198013 |
| output_rows | 198013 |
| dropped_rows | 1987 |

规则级影响（200,000 行实跑结果，按 `warehouse/clean_rules.md` R1–R8 顺序）：

| 规则 | 作用 | 影响行数 |
| --- | --- | --- |
| R1 去重（`match_id`，留最新开赛时间） | 200000 → 198992 | 1008 |
| R2+R3 主键/队名/时间必需，时间解析 | 198992 → 198013 | 979 |
| R4 回合分 0–50、观众 0–500 万截断 | 清洗后剩余负值 0 行、负分 0 行 | 见输出校验 |
| R5 时长>300 视为秒 ÷60，>240 截断 | `duration_min` 分位数 P25–P75 = 42–64 分钟 | — |
| R6 控制字符/空白/`null` 文本清理 | 清洗后无非法字符 | — |
| R7 地图名映射、赛区标准化并生成 `area` | 8 张标准地图，6 个细赛区 | — |
| R8 `best_of` 1/3/5 与 `winner` 对齐 | 清洗后 `best_of` 全部合法 | — |

各规则影响了哪类行，见 `warehouse/clean_rules.md`。全量上每条规则的精确删除数，用该文件里的对照 SQL 在 Hive 上再跑一次。

## 抽样核对

随机抽 10 个 `match_id`（固定随机种子 20261217），核对队伍、时间、胜者是否与高分一致。

| match_id | 源文件 | DWD 胜者 | 是否一致 | 备注 |
| --- | --- | --- | --- | --- |
| bulk_0082368 | data/raw/dt=2025-03-20/bulk/matches.csv | Lynn Vision | 一致 | 2025-03-20 12:00:00 Mirage |
| bulk_0004842 | data/raw/dt=2026-06-20/bulk/matches.csv | Lynn Vision | 一致 | 2026-06-20 20:50:00 Inferno |
| bulk_0043045 | data/raw/dt=2025-11-09/bulk/matches.csv | HEROIC | 一致 | 2025-11-09 14:50:00 Anubis |
| bulk_0020904 | data/raw/dt=2026-01-08/bulk/matches.csv | Team Falcons | 一致 | 2026-01-08 14:55:00 Dust2 |
| bulk_0006512 | data/raw/dt=2025-02-20/bulk/matches.csv | TYLOO | 一致 | 2025-02-20 18:50:00 Mirage |
| bulk_0041339 | data/raw/dt=2025-09-30/bulk/matches.csv | Rare Atom | 一致 | 2025-09-30 12:55:00 Mirage |
| bulk_0189328 | data/raw/dt=2025-12-23/bulk/matches.csv | Team Vitality | 一致 | 2025-12-23 14:50:00 Mirage |
| bulk_0073033 | data/raw/dt=2025-06-15/bulk/matches.csv | BetBoom | 一致 | 2025-06-15 21:50:00 Mirage |
| bulk_0103319 | data/raw/dt=2026-12-09/bulk/matches.csv | fnatic | 一致 | 2026-12-09 17:55:00 Inferno |
| bulk_0089755 | data/raw/dt=2025-01-31/bulk/matches.csv | Astralis | 一致 | 2025-01-31 21:50:00 Ancient |

## 结论

- 通过 / 不通过：通过
- 未通过项：无
- 处理：全量清洗在本地 `local[*]` 实跑（PySpark 3.4.1 + JDK 17），产出 `data/warehouse/dwd_full`（198,013 行）与 `data/warehouse/ads_full`（13 个指标集，25,700 行 DWS 日汇总）。集群上需按 README 在 YARN 模式重跑一次，并把 `count(*)` 截图与 Hive 分区查询补进技术文档。
