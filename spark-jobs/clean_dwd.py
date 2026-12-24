"""把比赛明细清洗成 DWD，并写成 Parquet（可用 --format csv 在无 winutils 的 Windows 上验证）。

规则与 warehouse/etl_ods_to_dwd.sql 的 R1-R8 一致。
集群示例：
  spark-submit --master yarn --deploy-mode client \
    --num-executors 2 --executor-memory 2g --executor-cores 2 \
    spark-jobs/clean_dwd.py --input hdfs:///user/csgo/landing/match --output hdfs:///user/csgo/dwd --dt 2026-11-01
本地示例：
  python spark-jobs/clean_dwd.py --input data/sample/matches.csv --output data/warehouse/dwd --format csv --qc
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import job_common


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="清洗比赛明细并写入 DWD")
    parser.add_argument("--input", default="data/sample/matches.csv", help="CSV/JSON/Parquet 文件或目录")
    parser.add_argument("--output", default="data/warehouse/dwd_match_detail", help="输出目录")
    parser.add_argument("--dt", default="", help="只处理该分区，格式 YYYY-MM-DD；空表示全部")
    parser.add_argument("--master", default="", help="留空时遵循 spark-submit --master；本地直接运行默认 local[*]")
    parser.add_argument("--format", choices=["parquet", "csv"], default="parquet")
    parser.add_argument("--qc", action="store_true", help="打印各规则阶段行数，并写 clean_qc.json")
    return parser


def clean(spark, df, dt: str):
    from pyspark.sql import Window
    from pyspark.sql import functions as F

    def blank_to_null(column):
        # R6 控制字符、连续空白；字面量 null 视为空
        text = F.trim(F.regexp_replace(F.regexp_replace(F.col(column).cast("string"), r"[\x00-\x1f]", ""), r"\s+", " "))
        return F.when(text.isNull() | (F.length(text) == 0) | (F.lower(text) == F.lit("null")), F.lit(None)).otherwise(text)

    for name in list(df.columns):
        df = df.withColumn(name, blank_to_null(name))

    # R1 以 match_id 去重，保留开赛时间最新的一条。空主键不参与后续。
    keyed = df.filter(F.col("match_id").isNotNull())
    order_col = F.col("start_time")
    window = Window.partitionBy("match_id").orderBy(order_col.desc_nulls_last())
    dedup = keyed.withColumn("_rn", F.row_number().over(window)).filter(F.col("_rn") == 1).drop("_rn")

    raw_time = F.col("start_time")
    parsed = F.coalesce(
        F.to_timestamp(raw_time, "yyyy-MM-dd HH:mm:ss"),
        F.to_timestamp(raw_time, "yyyy/MM/dd HH:mm:ss"),
        F.to_timestamp(raw_time, "yyyy-MM-dd HH:mm"),
        F.to_timestamp(raw_time, "yyyy/MM/dd HH:mm"),
        F.to_timestamp(raw_time, "yyyy-MM-dd"),
        F.when(raw_time.rlike(r"^\d{10}$"), F.to_timestamp(raw_time.cast("long"))),
    )
    dedup = dedup.withColumn("_ts", parsed)

    # R2 + R3
    required = dedup.filter(
        F.col("team1_name").isNotNull() & F.col("team2_name").isNotNull() & F.col("_ts").isNotNull()
    )

    def number_of(column):
        return F.regexp_extract(F.col(column), r"-?\d+", 0).cast("int")

    score1 = number_of("team1_score")
    score2 = number_of("team2_score")
    score1 = F.when(score1.isNull(), F.lit(None)).when(score1 < 0, F.lit(0)).when(score1 > 50, F.lit(50)).otherwise(score1)
    score2 = F.when(score2.isNull(), F.lit(None)).when(score2 < 0, F.lit(0)).when(score2 > 50, F.lit(50)).otherwise(score2)
    viewers = number_of("viewers")
    viewers = F.when(viewers.isNull(), F.lit(None)).when(viewers < 0, F.lit(0)).when(viewers > 5000000, F.lit(5000000)).otherwise(viewers)
    duration = number_of("duration_min")
    # R5 大于 300 视为秒
    duration = F.when(duration.isNull(), F.lit(None)).when(duration < 0, F.lit(0)).when(duration > 300, F.round(duration / 60).cast("int")).otherwise(duration)
    duration = F.when(duration > 240, F.lit(240)).otherwise(duration)
    stars = number_of("stars")
    stars = F.when(stars.isNull(), F.lit(0)).when(stars < 0, F.lit(0)).when(stars > 5, F.lit(5)).otherwise(stars)
    map_no = number_of("map_no")
    map_no = F.when(map_no.isNull() | (map_no < 1), F.lit(1)).otherwise(map_no)
    best_of = number_of("best_of")
    best_of = F.when(best_of.isin(1, 3, 5), best_of).otherwise(F.lit(3))

    region_key = F.lower(F.col("region"))
    region = (
        F.when(region_key.isin("eu", "europe", "欧洲"), F.lit("EU"))
        .when(region_key.isin("na", "north america", "北美"), F.lit("NA"))
        .when(region_key.isin("sa", "south america", "南美"), F.lit("SA"))
        .when(region_key.isin("cn", "china", "中国"), F.lit("CN"))
        .when(region_key.isin("cis", "独联体"), F.lit("CIS"))
        .when(region_key.isin("apac", "asia pacific"), F.lit("APAC"))
        .when(region_key.isin("as", "asia", "亚洲"), F.lit("AS"))
        .when(region_key.isin("am", "americas", "美洲"), F.lit("AM"))
        .otherwise(F.lit("UNK"))
    )
    area = (
        F.when(region.isin("EU", "CIS"), F.lit("EU"))
        .when(region.isin("NA", "SA", "AM"), F.lit("AM"))
        .when(region.isin("CN", "APAC", "AS"), F.lit("AS"))
        .otherwise(F.lit("UNK"))
    )
    # R7 去掉 de_ 前缀和分隔符后再映射地图池
    map_key = F.regexp_replace(F.regexp_replace(F.lower(F.coalesce(F.col("map_name"), F.lit(""))), r"^de[_\- ]*", ""), r"[ _\-]", "")
    map_key = F.regexp_replace(map_key, "dustii", "dust2")
    map_name = (
        F.when(map_key.isin("", "series"), F.lit("Series"))
        .when(map_key == "mirage", F.lit("Mirage"))
        .when(map_key == "inferno", F.lit("Inferno"))
        .when(map_key == "nuke", F.lit("Nuke"))
        .when(map_key == "ancient", F.lit("Ancient"))
        .when(map_key == "anubis", F.lit("Anubis"))
        .when(map_key == "dust2", F.lit("Dust2"))
        .when(map_key == "train", F.lit("Train"))
        .when(map_key == "overpass", F.lit("Overpass"))
        .otherwise(F.col("map_name"))
    )
    tier = F.when(F.upper(F.col("event_tier")).isin("S", "A", "B"), F.upper(F.col("event_tier"))).otherwise(F.lit("B"))
    stage = F.lower(F.coalesce(F.col("stage"), F.lit("unknown")))
    # R8 胜者必须是参赛两队之一；写错时按高分回填
    winner = (
        F.when((F.col("winner") == F.col("team1_name")) | (F.col("winner") == F.col("team2_name")), F.col("winner"))
        .when(score1.isNotNull() & score2.isNotNull() & (score1 > score2), F.col("team1_name"))
        .when(score1.isNotNull() & score2.isNotNull() & (score2 > score1), F.col("team2_name"))
        .otherwise(F.lit(None))
    )

    cleaned = required.select(
        F.col("match_id"),
        F.col("series_id"),
        F.coalesce(F.col("event_name"), F.lit("Unknown Event")).alias("event_name"),
        tier.alias("event_tier"),
        stage.alias("stage"),
        region.alias("region"),
        area.alias("area"),
        F.col("team1_name"),
        F.col("team2_name"),
        score1.alias("team1_score"),
        score2.alias("team2_score"),
        winner.alias("winner"),
        map_name.alias("map_name"),
        map_no.alias("map_no"),
        best_of.alias("best_of"),
        F.date_format(F.col("_ts"), "yyyy-MM-dd HH:mm:ss").alias("start_time"),
        duration.cast("int").alias("duration_min"),
        viewers.cast("int").alias("viewers"),
        stars.cast("int").alias("stars"),
        F.coalesce(F.col("source"), F.lit("unknown")).alias("source"),
        F.col("source_url"),
        F.date_format(F.col("_ts"), "yyyy-MM-dd").alias("dt"),
    )
    # R8 无法判定胜者的行删除
    cleaned = cleaned.filter(F.col("winner").isNotNull())
    if dt:
        cleaned = cleaned.filter(F.col("dt") == dt)
    return df, dedup, required, cleaned


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    spark = job_common.make_spark("csgo_clean_dwd", args.master)
    spark.sparkContext.setLogLevel("WARN")
    source = job_common.resolve_path(args.input)
    target = job_common.resolve_path(args.output, for_write=True)
    print(f"[clean_dwd] master={args.master} input={source} output={target} dt={args.dt or 'ALL'} format={args.format}")
    frame = job_common.read_table(spark, source)
    original, dedup, required, cleaned = clean(spark, frame, args.dt)
    if args.qc:
        stats = {
            "input_rows": original.count(),
            "after_dedup": dedup.count(),
            "after_required_fields": required.count(),
            "output_rows": cleaned.count(),
        }
        stats["dropped_rows"] = stats["input_rows"] - stats["output_rows"]
        print("[clean_qc] " + json.dumps(stats, ensure_ascii=False))
        if "://" not in str(target):
            qc_path = Path(target).parent / "clean_qc.json"
            qc_path.parent.mkdir(parents=True, exist_ok=True)
            qc_path.write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    job_common.write_table(cleaned, target, args.format, partition_by="dt")
    print(f"[clean_dwd] write done -> {target}")
    spark.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
