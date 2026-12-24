"""Structured Streaming：事件时间、2 分钟水位、checkpoint、两个窗口聚合。

1 分钟滚动窗口按赛区计数，输出模式 update（窗口会持续修正）。
5 分钟滚动窗口按地图取峰值观众，因为设置了 watermark，关闭的窗口用 append 输出最终结果。
无 watermark 的聚合不能用 append。

文件流（本地最好先跑通）：
  python streaming/producer.py --source file --output streaming/inbox --rate 6 --seconds 20
  python streaming/stream_socket.py --source file --input streaming/inbox --output console --timeout 40

Socket（先开 producer，它会等两个连接）：
  python streaming/producer.py --source socket --port 9999 --seconds 600 --clients 2
  python streaming/stream_socket.py --source socket --host 127.0.0.1 --port 9999 \
    --checkpoint streaming/checkpoint --timeout 600

集群把 checkpoint 指到 HDFS：
  spark-submit --master yarn streaming/stream_socket.py \
    --checkpoint hdfs:///user/csgo/ck/match_stream --source socket
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "spark-jobs"))

import job_common


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="比赛事件 Structured Streaming")
    parser.add_argument("--input", default="streaming/inbox", help="file 模式的 JSON 目录")
    parser.add_argument("--output", default="console", help="console，或 append 结果的输出目录")
    parser.add_argument("--dt", default="", help="只保留该事件日期，YYYY-MM-DD")
    parser.add_argument("--source", choices=["socket", "file"], default="socket")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=9999)
    parser.add_argument("--checkpoint", default="streaming/checkpoint")
    parser.add_argument("--master", default="", help="留空时遵循 spark-submit --master；本地直接运行默认 local[*]")
    parser.add_argument("--timeout", type=int, default=0, help="运行秒数，0 表示一直运行到手动停止")
    return parser


def schema():
    from pyspark.sql.types import IntegerType, StringType, StructField, StructType

    return StructType(
        [
            StructField("match_id", StringType()),
            StructField("series_id", StringType()),
            StructField("event_time", StringType()),
            StructField("region", StringType()),
            StructField("area", StringType()),
            StructField("team1_name", StringType()),
            StructField("team2_name", StringType()),
            StructField("map_name", StringType()),
            StructField("viewers", IntegerType()),
            StructField("stars", IntegerType()),
            StructField("event_type", StringType()),
        ]
    )


def parse_frame(frame):
    from pyspark.sql import functions as F

    if "value" in frame.columns:
        frame = frame.select(F.from_json(F.col("value"), schema()).alias("event")).select("event.*")
    frame = frame.withColumn("event_ts", F.to_timestamp("event_time", "yyyy-MM-dd HH:mm:ss"))
    frame = frame.filter(F.col("event_ts").isNotNull())
    # 迟到超过 2 分钟的事件不再改写已经关闭的窗口
    return frame.withWatermark("event_ts", "2 minutes")


def start_query(frame, mode, checkpoint, name, output):
    writer = (
        frame.writeStream.outputMode(mode)
        .queryName(name)
        .option("checkpointLocation", str(checkpoint))
        .trigger(processingTime="10 seconds")
    )
    # update 模式写文件容易和水位语义冲突，更新中的 1 分钟窗口固定打到控制台。
    if output == "console" or mode == "update":
        return writer.format("console").option("truncate", "false").option("numRows", "20").start()
    path = str(Path(output) / name)
    return writer.format("parquet").option("path", path).start()


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    from pyspark.sql import functions as F

    spark = job_common.make_spark("csgo_match_stream", args.master)
    spark.sparkContext.setLogLevel("WARN")
    checkpoint_ref = job_common.resolve_path(args.checkpoint, for_write=True)
    if "://" in checkpoint_ref:
        # HDFS 等远端 checkpoint 保留 URI，不转成 Path（否则 hdfs:/// 会被压成 hdfs:/）
        checkpoint = checkpoint_ref.rstrip("/")
    else:
        checkpoint = Path(checkpoint_ref)
        checkpoint.mkdir(parents=True, exist_ok=True)

    def cp(name: str) -> str:
        return f"{checkpoint}/{name}" if isinstance(checkpoint, str) else str(checkpoint / name)

    if args.source == "socket":
        # 每个查询单独连接 socket，producer 需要 --clients 2
        raw_region = (
            spark.readStream.format("socket").option("host", args.host).option("port", str(args.port)).load()
        )
        raw_map = spark.readStream.format("socket").option("host", args.host).option("port", str(args.port)).load()
        region_events = parse_frame(raw_region)
        map_events = parse_frame(raw_map)
    else:
        folder = job_common.resolve_path(args.input)
        # 两个查询各自读取目录，checkpoint 分开记偏移，避免共用同一个流源。
        raw_region = spark.readStream.schema(schema()).option("maxFilesPerTrigger", 20).json(folder)
        raw_map = spark.readStream.schema(schema()).option("maxFilesPerTrigger", 20).json(folder)
        region_events = parse_frame(raw_region)
        map_events = parse_frame(raw_map)

    if args.dt:
        region_events = region_events.filter(F.to_date("event_ts") == args.dt)
        map_events = map_events.filter(F.to_date("event_ts") == args.dt)

    by_region = region_events.groupBy(F.window("event_ts", "1 minute"), "region").agg(
        F.count(F.lit(1)).alias("event_cnt"),
        F.avg("viewers").alias("avg_viewers"),
    )
    by_map = map_events.groupBy(F.window("event_ts", "5 minutes"), "map_name").agg(
        F.count(F.lit(1)).alias("event_cnt"),
        F.max("viewers").alias("peak_viewers"),
    )
    print(
        f"[stream] source={args.source} checkpoint={checkpoint} "
        f"windows=1min_region(update),5min_map(append) watermark=2min"
    )
    query_region = start_query(by_region, "update", cp("region_1m"), "region_1m", args.output)
    query_map = start_query(by_map, "append", cp("map_5m"), "map_5m", args.output)
    if args.timeout > 0:
        spark.streams.awaitAnyTermination(args.timeout)
        query_region.stop()
        query_map.stop()
    else:
        spark.streams.awaitAnyTermination()
    spark.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
