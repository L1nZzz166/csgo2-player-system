# 部署架构

单机伪分布式即可。数据库和集群管理端口只留在内网，公网只开 Nginx 的 80（或 443）。

```mermaid
flowchart TB
  user["浏览器 / 手机 H5"] --> nginx["Nginx :80"]
  nginx -->|"/"| web["Vue3 :5173"]
  nginx -->|"/h5/"| h5["Uniapp H5 :5174"]
  nginx -->|"/api/"| api["Django :8000"]
  api --> mysql["MySQL :3306 仅本机"]
  api --> ads["ADS 榜单 / 统计结果"]

  subgraph cluster["同一台虚拟机"]
    crawler["Python 采集"] --> raw["data/raw 与 HDFS"]
    raw --> hive["Hive Metastore :9083"]
    hive --> hdfs["HDFS NameNode :9000 / UI :9870"]
    spark["Spark on YARN"] --> hive
    yarn["YARN :8088"] --- spark
    producer["producer :9999 仅本机"] --> stream["Structured Streaming"]
    stream --> hdfs
  end

  spark --> ads
  hive --> ads
```

| 组件 | 端口 | 谁能访问 |
| --- | --- | --- |
| Nginx | 80 | 公网 |
| Vue3 | 5173 | 本机，经 Nginx |
| Uniapp H5 | 5174 | 本机，经 Nginx `/h5/` |
| Django | 8000 | 本机，经 `/api/` |
| MySQL | 3306 | 仅本机 |
| HDFS RPC / UI | 9000 / 9870 | 内网 |
| YARN | 8088 | 内网 |
| Hive Metastore | 9083 | 内网 |
| Spark 流 socket | 9999 | 仅本机 |
| Spark UI | 4040 | 内网 |

启动顺序见 `start-all.sh`：先 HDFS/YARN，再 Hive Metastore，再 Django，最后两个前端。流式作业不随一键脚本常驻，按 `streaming/README.md` 单独开，避免占着 9999。
