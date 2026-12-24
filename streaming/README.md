# L4 实时计算

用 Structured Streaming 消费比赛事件。Socket 是课程要求的源；文件流用来在本机先把窗口、水位和 checkpoint 跑通。Kafka 若已安装，可以把 `--source` 换成自建 Kafka，但当前脚本不依赖 Kafka。

## 事件

每行一个 JSON，字段：`match_id`、`series_id`、`event_time`、`region`、`area`、`team1_name`、`team2_name`、`map_name`、`viewers`、`stars`、`event_type`。

`event_time` 是事件时间。生产者里大约每 15 条会晚 3 分钟（超过 2 分钟水位，窗口关闭后不再计入），每 7 条会晚 40 秒（乱序但仍会进入窗口）。

## 两个窗口

| 查询 | 窗口 | 聚合 | 输出 |
| --- | --- | --- | --- |
| region_1m | 1 分钟滚动，按赛区 | 事件数、平均观众 | update |
| map_5m | 5 分钟滚动，按地图 | 事件数、峰值观众 | append |

触发间隔 10 秒。checkpoint 默认在 `streaming/checkpoint/`，两个查询分开目录。集群上改成 `hdfs:///user/csgo/ck/match_stream`。作业停掉再启动时，Spark 从 checkpoint 恢复，不会把已经算过的文件或 socket 偏移再算一遍。

## 本机文件流

```bash
python streaming/producer.py --source file --output streaming/inbox --rate 6 --seconds 20
python streaming/stream_socket.py --source file --input streaming/inbox --output console --timeout 40
```

`--rate` 小于 5 会被抬到 5。默认 6 条/秒。

## Socket

先启动生产者，它会监听 `127.0.0.1:9999` 并等待 2 个连接。再启动流作业。Spark 的 socket 源是客户端，两条聚合各连一次。

```bash
python streaming/producer.py --source socket --port 9999 --rate 6 --seconds 600 --clients 2
python streaming/stream_socket.py --source socket --host 127.0.0.1 --port 9999 --timeout 600
```

验收要求稳定运行不少于 10 分钟，把 `--seconds` 和 `--timeout` 设为 600 以上。

## 集群

```bash
spark-submit --master yarn --deploy-mode client \
  --num-executors 2 --executor-memory 2g --executor-cores 2 \
  streaming/stream_socket.py \
  --source socket --checkpoint hdfs:///user/csgo/ck/match_stream
```

单作业不超过 2 个 executor、每个 2g 内存和 2 核，总核数不超过 8。

## 延迟从哪里来

一批数据要等触发间隔（这里是 10 秒）才会被处理。JSON 解析、按窗口 shuffle、以及控制台或 Parquet sink 写盘都会再加一点时间。水位设为 2 分钟，是为了等乱序；副作用是 append 的 5 分钟窗口要等窗口结束再加 2 分钟才输出最终行。这是正确性换来的延迟，不是把触发间隔调到 0 就能消掉的。
