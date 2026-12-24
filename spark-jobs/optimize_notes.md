# 优化前后对比

先跑出真实耗时再填表。不要手写一个看起来更快的数字。

## 对比设置

同一份输入、同一个 `--dt`。优化前把 shuffle 分区调大并关掉广播，优化后使用脚本默认配置。

优化前：

```bash
spark-submit --master yarn --deploy-mode client \
  --num-executors 2 --executor-memory 2g --executor-cores 2 \
  --conf spark.sql.shuffle.partitions=200 \
  --conf spark.sql.autoBroadcastJoinThreshold=-1 \
  spark-jobs/agg_ads.py --input hdfs:///user/csgo/dwd --output hdfs:///user/csgo/ads_before --dt 2026-11-01
```

优化后：

```bash
spark-submit --master yarn --deploy-mode client \
  --num-executors 2 --executor-memory 2g --executor-cores 2 \
  --conf spark.sql.shuffle.partitions=8 \
  --conf spark.sql.autoBroadcastJoinThreshold=52428800 \
  spark-jobs/agg_ads.py --input hdfs:///user/csgo/dwd --output hdfs:///user/csgo/ads_after --dt 2026-11-01 --explain --benchmark
```

`--benchmark` 会在驱动端打印三行耗时：未缓存的 groupBy、cache 物化、缓存后的 groupBy。`--explain` 把 `ads_team_ranking` 的执行计划打到日志里，用来看广播 join 和分区裁剪是否生效。

本地没有 YARN 时，把 `--master` 换成命令里的默认 `local[*]`，输入改成 `data/sample/matches.csv` 或 `data/warehouse/dwd_match_detail`。本地数字只能证明脚本能跑，不能当作集群优化结论。

## 记录（本机 local[*] 实测，198,013 行清洗结果）

环境：Windows 11、Python 3.8.6、PySpark 3.4.1、OpenJDK 17、`local[*]`、无 winutils（CSV 写出）。
输入：`data/warehouse/dwd_full.csv`（198,013 行，20 列，由 `clean_dwd.py --qc` 在 200,000 行原始数据上清洗得到）。

| 轮次 | shuffle.partitions | 广播 | 缓存 | 分区裁剪 | 耗时（秒） | 应用 ID | 备注 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 优化前 | 200 | 关闭（`autoBroadcastJoinThreshold=-1`） | 无（每次 `groupBy("region").count()` 重新扫描） | 全量 | 1.437 | local-20261217（local[*]） | `--benchmark` 首段实测 |
| 优化后 | 8 | event_tier 三行小表 `F.broadcast`，explain 可见 `BroadcastHashJoin` | `detail.cache()`（物化 0.989 秒） | 集群用 `--dt` 分区裁剪，本次本地全量无 `--dt` | 0.320 | local-20261217（local[*]） | 同一份数据的缓存后 groupBy |

耗时差：groupBy 从 1.437 秒降到 0.320 秒，约降低 77.7%；缓存一次性物化成本 0.989 秒，在本作业中会被后续总量、趋势、分位数等多次复用摊薄。

主要手段：

- 分区裁剪：只读一个 `dt`，扫描量应接近当天分区。
- shuffle 分区从 200 降到 8：样例和单分区数据不再拆出大量小任务。
- `broadcast(event_tier 权重)`：三行维表不走 shuffle join。
- `detail.cache()`：总量、趋势、分位数共用一份明细。
- 热度 UDF 只加在需要热度的列上；去重、时间和地图标准化用内置函数，避免清洗阶段整行走 Python。
- 输出 Parquet/ORC，按 `dt` 分区，下一步作业可以继续裁剪。

执行计划里应能看到 `BroadcastHashJoin` 或 `BroadcastNestedLoopJoin`，以及带 `dt` 谓词的扫描。如果没有，先别填“已优化”。

实测 explain 摘录（2026-12-17，`agg_ads.py --explain`）：

```text
+- *(2) BroadcastHashJoin [event_tier#214], [event_tier#1657], LeftOuter, BuildRight, false
   +- FileScan csv [match_id#17,...,source_url#37]
```

集群提交前请在 YARN 上再跑一次，把这里的本地数据替换为 YARN Application ID 与前后耗时，并补 `jps`、YARN 页面截图。

## 资源上限

单作业 executor 不超过 2 个、每个 2g、2 核，总核数不超过 8，避免占满课程集群。
