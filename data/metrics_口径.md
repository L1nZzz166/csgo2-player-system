# 指标口径索引

离线指标的业务含义、公式、字段和分母都写在 [spark-jobs/metrics_dict.md](../spark-jobs/metrics_dict.md)。

质检时对照那张表，不要在前端再算一遍全量。实时窗口的口径在 [streaming/README.md](../streaming/README.md)：1 分钟赛区事件量用 update，5 分钟地图峰值用 append，水位 2 分钟。
