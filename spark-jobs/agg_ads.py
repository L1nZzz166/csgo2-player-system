"""从 DWD 计算 DWS / ADS 指标。

覆盖总量、结构占比、月趋势、同比环比、TopN/BottomN、percentile_approx、
地图胜率与相关系数、次月留存（自连接）、复赛间隔（窗口）和热度 UDF。
小表 event_tier 使用 broadcast join，明细 cache 后复用。

本地：
  python spark-jobs/agg_ads.py --input data/sample/matches.csv --output data/warehouse/ads --format csv --explain
集群：
  spark-submit --master yarn --deploy-mode client \
    --num-executors 2 --executor-memory 2g --executor-cores 2 \
    spark-jobs/agg_ads.py --input hdfs:///user/csgo/dwd --output hdfs:///user/csgo/ads --save-hive
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import job_common


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="聚合 DWS/ADS 指标")
    parser.add_argument("--input", default="data/warehouse/dwd_match_detail")
    parser.add_argument("--output", default="data/warehouse/ads")
    parser.add_argument("--dt", default="", help="分区裁剪，YYYY-MM-DD；空表示全部")
    parser.add_argument("--master", default="", help="留空时遵循 spark-submit --master；本地直接运行默认 local[*]")
    parser.add_argument("--format", choices=["parquet", "csv"], default="parquet")
    parser.add_argument("--topn", type=int, default=10)
    parser.add_argument("--min-maps", type=int, default=1, help="BottomN 最少地图数；全量建议 10")
    parser.add_argument("--explain", action="store_true")
    parser.add_argument("--benchmark", action="store_true", help="打印缓存前后 groupBy 耗时，不写入虚构数字")
    parser.add_argument("--save-hive", action="store_true", help="覆盖写入 csgo_dw.dws_team_day 与 ads_team_ranking")
    return parser


def excitement_score(viewers, stars, duration_min, score_diff):
    """比赛热度：观众取对数，星级加成，分差 3 以内或长局再加权。"""
    try:
        viewers = float(viewers or 0)
        stars = float(stars or 0)
        duration_min = float(duration_min or 0)
        score_diff = abs(float(0 if score_diff is None else score_diff))
    except (TypeError, ValueError):
        return 0.0
    close = 1.25 if score_diff <= 3 else 1.0
    long_map = 1.1 if duration_min >= 50 else 1.0
    return round((math.log1p(max(viewers, 0)) + stars) * close * long_map, 4)


def prepare(df, dt: str):
    from pyspark.sql import functions as F

    names = set(df.columns)
    integer_columns = [
        "team1_score",
        "team2_score",
        "map_no",
        "best_of",
        "duration_min",
        "viewers",
        "stars",
    ]
    for name in integer_columns:
        if name in names:
            df = df.withColumn(name, F.col(name).cast("int"))
    if "event_tier" in names:
        df = df.withColumn("event_tier", F.upper(F.col("event_tier")))
    start_type = dict(df.dtypes).get("start_time")
    if start_type == "timestamp":
        df = df.withColumn("start_ts", F.col("start_time"))
    else:
        df = df.withColumn("start_ts", F.to_timestamp("start_time", "yyyy-MM-dd HH:mm:ss"))
    if "dt" not in names:
        df = df.withColumn("dt", F.date_format("start_ts", "yyyy-MM-dd"))
    if "area" not in names:
        df = df.withColumn(
            "area",
            F.when(F.col("region").isin("EU", "CIS"), F.lit("EU"))
            .when(F.col("region").isin("NA", "SA", "AM"), F.lit("AM"))
            .when(F.col("region").isin("CN", "APAC", "AS"), F.lit("AS"))
            .otherwise(F.lit("UNK")),
        )
    df = df.filter(F.col("start_ts").isNotNull())
    if dt:
        df = df.filter(F.col("dt") == dt)
    return df


def team_long(df):
    from pyspark.sql import functions as F

    def side(index: int):
        own = f"team{index}_name"
        own_score = f"team{index}_score"
        other_score = "team2_score" if index == 1 else "team1_score"
        return df.select(
            F.col(own).alias("team_name"),
            "region",
            "area",
            "map_name",
            "match_id",
            "series_id",
            "start_ts",
            "dt",
            "viewers",
            "duration_min",
            "excitement",
            F.col(own_score).alias("rounds_for"),
            F.col(other_score).alias("rounds_against"),
            F.when(F.col("winner") == F.col(own), F.lit(1)).otherwise(F.lit(0)).alias("win"),
        )

    return side(1).unionByName(side(2)).filter(F.col("team_name").isNotNull())


def benchmark(spark, df) -> None:
    spark.conf.set("spark.sql.autoBroadcastJoinThreshold", "-1")
    spark.conf.set("spark.sql.shuffle.partitions", "200")
    started = time.perf_counter()
    df.groupBy("region").count().collect()
    plain = time.perf_counter() - started
    spark.conf.set("spark.sql.shuffle.partitions", "8")
    cached = df.cache()
    materialize_started = time.perf_counter()
    cached.count()
    materialize = time.perf_counter() - materialize_started
    cached_started = time.perf_counter()
    cached.groupBy("region").count().collect()
    cached_cost = time.perf_counter() - cached_started
    print(
        "[benchmark] groupBy_shuffle200_s={:.3f} cache_materialize_s={:.3f} groupBy_after_cache_s={:.3f}".format(
            plain, materialize, cached_cost
        )
    )
    spark.conf.set("spark.sql.autoBroadcastJoinThreshold", str(50 * 1024 * 1024))


def rows_of(df, limit: int = 500):
    return [row.asDict(recursive=True) for row in df.limit(limit).collect()]


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    from pyspark.sql import Window
    from pyspark.sql import functions as F
    from pyspark.sql.types import DoubleType

    spark = job_common.make_spark("csgo_agg_ads", args.master, enable_hive=args.save_hive)
    spark.sparkContext.setLogLevel("WARN")
    spark.udf.register("excitement_score", excitement_score, DoubleType())
    source = job_common.resolve_path(args.input)
    target_ref = job_common.resolve_path(args.output, for_write=True)
    is_remote = "://" in target_ref
    target = target_ref if is_remote else Path(target_ref)
    if not is_remote:
        target.mkdir(parents=True, exist_ok=True)
    print(f"[agg_ads] master={args.master} input={source} output={target} dt={args.dt or 'ALL'}")

    def out_path(name):
        return f"{str(target).rstrip('/')}/{name}" if is_remote else str(target / name)

    frame = prepare(job_common.read_table(spark, source), args.dt)
    if args.benchmark:
        benchmark(spark, frame)

    weights = spark.createDataFrame([("S", 3.0), ("A", 2.0), ("B", 1.0)], ["event_tier", "tier_w"])
    # 广播小表，避免赛事级别维表走 shuffle join
    detail = frame.join(F.broadcast(weights), "event_tier", "left")
    detail = detail.withColumn("tier_w", F.coalesce(F.col("tier_w"), F.lit(1.0)))
    detail = detail.withColumn(
        "excitement",
        F.expr("excitement_score(viewers, stars, duration_min, abs(team1_score - team2_score))"),
    )
    detail = detail.cache()
    total = detail.count()
    if total == 0:
        print("[agg_ads] 输入在过滤后为空，未写指标")
        spark.stop()
        return 0

    def dump(df, name, partition=None):
        out = df
        if args.format == "csv":
            # CSV 写不了 array。分位数先拼成字符串，Parquet 仍保留数组。
            for field in out.schema.fields:
                if field.dataType.typeName() == "array":
                    out = out.withColumn(field.name, F.concat_ws(",", F.col(field.name).cast("array<string>")))
        job_common.write_table(out, out_path(name), args.format, partition_by=partition)

    def dump_json(df, name, limit=500):
        payload = rows_of(df, limit)
        if is_remote:
            # HDFS/远端输出不写本地 json，结果以 Parquet / Hive 表为准
            return payload
        (target / f"{name}.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2, default=str),
            encoding="utf-8",
        )
        return payload

    teams = team_long(detail).cache()
    stat_date = args.dt or detail.agg(F.max("dt").alias("dt")).collect()[0]["dt"]

    # 1-3 总量
    team_cnt = teams.agg(F.countDistinct("team_name").alias("team_cnt")).collect()[0]["team_cnt"]
    overview = detail.agg(
        F.count(F.lit(1)).alias("map_cnt"),
        F.countDistinct("series_id").alias("series_cnt"),
        F.sum("duration_min").alias("total_duration_min"),
        F.sum("viewers").alias("viewer_exposure"),
        F.avg("excitement").alias("avg_excitement"),
        F.sum(F.col("viewers") * F.col("tier_w")).alias("weighted_viewer_exposure"),
    ).withColumn("team_cnt", F.lit(int(team_cnt)))
    dump(overview, "overview")
    dump_json(overview, "overview")

    # 4 结构占比
    by_area = (
        detail.groupBy("area", "region")
        .agg(F.count(F.lit(1)).alias("map_cnt"))
        .withColumn("ratio", F.col("map_cnt").cast("double") / F.lit(float(total)))
    )
    by_map = (
        detail.groupBy("map_name")
        .agg(F.count(F.lit(1)).alias("map_cnt"))
        .withColumn("ratio", F.col("map_cnt").cast("double") / F.lit(float(total)))
        .orderBy(F.desc("map_cnt"))
    )
    dump(by_area, "structure_region")
    dump(by_map, "structure_map")
    dump_json(by_area, "structure_region")
    dump_json(by_map, "structure_map")

    # 5-7 月趋势、环比、同比。缺失月份补 0 后再做 lag，避免跳月把环比算错。
    monthly = detail.withColumn("month_start", F.to_date(F.date_trunc("month", "start_ts")))
    bounds = monthly.agg(F.min("month_start").alias("lo"), F.max("month_start").alias("hi")).collect()[0]
    spine = spark.sql(
        "SELECT explode(sequence(to_date('{lo}'), to_date('{hi}'), interval 1 month)) AS month_start".format(
            lo=bounds["lo"], hi=bounds["hi"]
        )
    )
    month_cnt = monthly.groupBy("month_start").agg(
        F.count(F.lit(1)).alias("map_cnt"),
        F.countDistinct("series_id").alias("series_cnt"),
        F.sum("viewers").alias("viewer_sum"),
    )
    trend_window = Window.orderBy("month_start")
    trend = (
        spine.join(month_cnt, "month_start", "left")
        .fillna({"map_cnt": 0, "series_cnt": 0, "viewer_sum": 0})
        .withColumn("prev_month_cnt", F.lag("map_cnt", 1).over(trend_window))
        .withColumn("prev_year_cnt", F.lag("map_cnt", 12).over(trend_window))
        .withColumn(
            "mom_rate",
            F.when(F.col("prev_month_cnt") > 0, (F.col("map_cnt") - F.col("prev_month_cnt")) / F.col("prev_month_cnt")),
        )
        .withColumn(
            "yoy_rate",
            F.when(F.col("prev_year_cnt") > 0, (F.col("map_cnt") - F.col("prev_year_cnt")) / F.col("prev_year_cnt")),
        )
        .orderBy("month_start")
    )
    dump(trend, "month_trend")
    dump_json(trend, "month_trend", limit=200)

    # 8 分布：percentile_approx
    distribution = detail.agg(
        F.expr("percentile_approx(viewers, array(0.25, 0.5, 0.75, 0.9, 0.99), 100)").alias("viewer_percentiles"),
        F.expr("percentile_approx(duration_min, array(0.25, 0.5, 0.75, 0.9), 100)").alias("duration_percentiles"),
        F.count(F.lit(1)).alias("map_cnt"),
    )
    by_region_p50 = detail.groupBy("region").agg(
        F.expr("percentile_approx(viewers, 0.5, 100)").alias("viewer_p50"),
        F.count(F.lit(1)).alias("map_cnt"),
    )
    dump(distribution, "distribution")
    dump(by_region_p50, "distribution_region")
    dump_json(distribution, "distribution")
    dump_json(by_region_p50, "distribution_region")

    # 9 关联 / 转化。地图胜率分母是该队在该地图的对局数，不是全部比赛。
    conversion = (
        teams.groupBy("team_name", "map_name")
        .agg(F.count(F.lit(1)).alias("maps"), F.sum("win").alias("wins"))
        .withColumn("win_rate", F.col("wins").cast("double") / F.col("maps"))
    )
    relation = detail.agg(
        F.corr("viewers", "duration_min").alias("viewer_duration_corr"),
        F.corr("stars", "viewers").alias("stars_viewer_corr"),
    )
    dump(conversion, "conversion_map")
    dump(relation, "relation")
    dump_json(relation, "relation")

    # 10 次月留存：自连接。分母是上月有比赛的战队数。
    months = teams.select("team_name", F.to_date(F.date_trunc("month", "start_ts")).alias("month_date")).dropDuplicates(
        ["team_name", "month_date"]
    )
    active = months.groupBy("month_date").agg(F.countDistinct("team_name").alias("active_teams"))
    retained = (
        months.alias("cur")
        .join(
            months.alias("prev"),
            (F.col("cur.team_name") == F.col("prev.team_name"))
            & (F.col("cur.month_date") == F.add_months(F.col("prev.month_date"), 1)),
        )
        .groupBy(F.col("cur.month_date").alias("month_date"))
        .agg(F.countDistinct(F.col("cur.team_name")).alias("retained_teams"))
    )
    prev_active = active.select(
        F.add_months(F.col("month_date"), 1).alias("month_date"),
        F.col("active_teams").alias("prev_active_teams"),
    )
    retention = (
        prev_active.join(retained, "month_date", "left")
        .fillna({"retained_teams": 0})
        .withColumn(
            "retention_rate",
            F.when(F.col("prev_active_teams") > 0, F.col("retained_teams") / F.col("prev_active_teams")),
        )
        .orderBy("month_date")
    )
    dump(retention, "retention")
    dump_json(retention, "retention", limit=200)

    # 11 窗口：同一战队相邻两场的间隔天数
    gap_window = Window.partitionBy("team_name").orderBy("start_ts")
    gaps = (
        teams.select("team_name", "match_id", "start_ts")
        .dropDuplicates(["team_name", "match_id"])
        .withColumn("next_ts", F.lead("start_ts").over(gap_window))
        .withColumn("days_to_next", F.datediff(F.col("next_ts"), F.col("start_ts")))
        .filter(F.col("days_to_next").isNotNull())
    )
    gap_summary = gaps.groupBy("team_name").agg(
        F.avg("days_to_next").alias("avg_days_to_next"),
        F.count(F.lit(1)).alias("intervals"),
    )
    dump(gap_summary, "rematch_gap")

    team_stat = teams.groupBy("team_name").agg(
        F.first("region", ignorenulls=True).alias("region"),
        F.first("area", ignorenulls=True).alias("area"),
        F.count(F.lit(1)).alias("map_cnt"),
        F.sum("win").alias("win_cnt"),
        F.sum(F.when(F.col("win") == 0, 1).otherwise(0)).alias("lose_cnt"),
        F.sum("rounds_for").alias("rounds_for"),
        F.sum("rounds_against").alias("rounds_against"),
        F.avg("viewers").alias("avg_viewers"),
        F.sum("duration_min").alias("sum_duration_min"),
        F.avg("excitement").alias("excitement_avg"),
    )
    team_stat = team_stat.withColumn("win_rate", F.col("win_cnt").cast("double") / F.col("map_cnt"))
    team_stat = team_stat.withColumn(
        "points",
        F.round(F.col("win_cnt") * F.lit(3) + F.coalesce(F.col("avg_viewers"), F.lit(0)) / F.lit(1000.0), 2),
    )
    rank_window = Window.orderBy(F.desc("win_cnt"), F.desc("win_rate"), F.desc("points"))
    ranking = (
        team_stat.withColumn("rank_no", F.row_number().over(rank_window))
        .withColumn("stat_date", F.lit(stat_date))
        .select(
            "rank_no",
            "team_name",
            "region",
            "area",
            "map_cnt",
            "win_cnt",
            "win_rate",
            "avg_viewers",
            "excitement_avg",
            "points",
            "stat_date",
        )
    )
    topn = ranking.filter(F.col("rank_no") <= int(args.topn))
    bottom_window = Window.orderBy(F.asc("win_rate"), F.asc("win_cnt"))
    bottom = (
        team_stat.filter(F.col("map_cnt") >= int(args.min_maps))
        .withColumn("bottom_rank", F.row_number().over(bottom_window))
        .filter(F.col("bottom_rank") <= int(args.topn))
    )
    dump(topn, "topn")
    dump(bottom, "bottomn")
    dump(ranking, "team_ranking")
    dump_json(topn, "topn")
    dump_json(bottom, "bottomn")

    # DWS 仍按天，不把整个窗口压成一行
    dws = (
        teams.groupBy("team_name", "dt")
        .agg(
            F.min("region").alias("region"),
            F.min("area").alias("area"),
            F.count(F.lit(1)).alias("map_cnt"),
            F.sum("win").alias("win_cnt"),
            F.sum(F.when(F.col("win") == 0, 1).otherwise(0)).alias("lose_cnt"),
            F.sum("rounds_for").alias("rounds_for"),
            F.sum("rounds_against").alias("rounds_against"),
            F.avg("viewers").alias("avg_viewers"),
            F.sum("duration_min").alias("sum_duration_min"),
        )
        .select(
            "team_name",
            "region",
            "area",
            "map_cnt",
            "win_cnt",
            "lose_cnt",
            "rounds_for",
            "rounds_against",
            "avg_viewers",
            "sum_duration_min",
            "dt",
        )
    )
    dump(dws, "dws_team_day", partition="dt")

    if args.explain:
        print("===== explain ads_team_ranking =====")
        ranking.explain(True)

    if args.save_hive:
        spark.sql("CREATE DATABASE IF NOT EXISTS csgo_dw")
        dws.write.mode("overwrite").format("orc").partitionBy("dt").saveAsTable("csgo_dw.dws_team_day")
        ranking.write.mode("overwrite").format("orc").saveAsTable("csgo_dw.ads_team_ranking")
        print("[agg_ads] 已覆盖 Hive 表 csgo_dw.dws_team_day / csgo_dw.ads_team_ranking")

    print(f"[agg_ads] map_cnt={total} team_cnt={team_cnt} stat_date={stat_date}")
    spark.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
