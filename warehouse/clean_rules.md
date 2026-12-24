# 清洗规则

执行顺序就是下面的编号。Spark 作业 `spark-jobs/clean_dwd.py` 和 `warehouse/etl_ods_to_dwd.sql` 按同一顺序处理。行数用 `--qc` 或 Hive `count(*)` 填写，这里不预填。

| 编号 | 规则 | 影响 | 样例 |
| --- | --- | --- | --- |
| R1 | 按 `match_id` 去重，留开赛时间最新的一条 | 重复采集和 `bulk_expand` 里故意复制的行会被并掉，地图场次变少 | 同一 `match_id` 两行只留一行 |
| R2 | `match_id`、`team1_name`、`team2_name` 为空则删除 | 无法归属到对阵的行不进明细，后续胜率分母不会被空队名撑大 | `team1_name` 空白 |
| R3 | 时间统一成 `yyyy-MM-dd HH:mm:ss`，解析失败删除 | 斜杠日期、缺秒、10 位 unix 会改写；乱码时间整行丢弃，分区 `dt` 才可靠 | `2026/01/02 15:04`、`1730000000` |
| R4 | 回合分小于 0 记 0、大于 50 记 50；观众小于 0 记 0、大于 500 万记 500 万 | 负观众不会把总观看人次拉低，超大异常值不会主导分位数 | `viewers = -100` |
| R5 | 时长大于 300 视为秒，除以 60；结果大于 240 分钟再截断到 240；负值记 0 | 单位混用的总时长会从“几万分钟”回到一场图 30–70 分钟的量级 | `duration_min = 2700` 变成 45 |
| R6 | 去掉控制字符，连续空白压成一个空格，字面量 `null` 当空 | 地图名、队名的不可见字符不再拆成两个维度 | `de_mirage \x01` |
| R7 | 地图名去掉 `de_` 后映射到比赛地图池，空地图记 `Series`；赛区别名收成标准码，并生成 `area` | `de_mirage` 与 `Mirage` 合并；`europe` 进入 EU，前端的 EU/AM/AS 能对上 | `europe` → region=EU, area=EU |
| R8 | `best_of` 只留 1/3/5，其他改成 3；胜者必须是两队之一，否则按高分回填，仍无法判断则删除 | 胜率的分子不会算到不存在的队；平局且没有胜者的行不进榜 | `winner=Unknown` 且 13:9 会改成高分队伍 |

## 怎么数行数

本地：

```bash
python spark-jobs/clean_dwd.py --input data/sample/matches.csv --output data/warehouse/dwd --format csv --qc
```

规模数据把 `--input` 换成 `data/raw`。`--qc` 会打印 `input_rows`、`after_dedup`、`after_required_fields`、`output_rows`。

Hive：

```sql
SELECT COUNT(*) FROM csgo_dw.ods_match_raw;
SELECT COUNT(*) FROM csgo_dw.dwd_match_detail;
SELECT dt, COUNT(*) FROM csgo_dw.dwd_match_detail GROUP BY dt;
```

把结果抄进 `data/qc_report.md`。只写“已清洗”而没有这几行数字，规则视为未验证。

## 实测（2026-12-17，本地 local[*]）

输入为 `data/generate_bulk.py --rows 200000` 生成的 200,000 行（合并 715 个日分区 CSV 后执行）：

```json
{"input_rows": 200000, "after_dedup": 198992, "after_required_fields": 198013, "output_rows": 198013, "dropped_rows": 1987}
```

R1 去重删 1,008 行；R2+R3 队名/时间必需条件再删 979 行；R4–R8 未再删除行，仅做截断与标准化。完整抽样核对见 `data/qc_report.md`。
