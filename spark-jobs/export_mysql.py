"""把 ADS 结果导出成 CSV，并在提供 JDBC 参数时写入 MySQL。

密码只从环境变量或命令行读取，脚本里不写默认口令。
本地只导 CSV：
  python spark-jobs/export_mysql.py --input data/warehouse/ads --output data/warehouse/export --dataset team_ranking
集群写入 MySQL：
  spark-submit --master yarn --deploy-mode client \
    --packages com.mysql:mysql-connector-j:8.4.0 \
    spark-jobs/export_mysql.py \
    --input hdfs:///user/csgo/ads --output hdfs:///user/csgo/export \
    --jdbc-url "jdbc:mysql://127.0.0.1:3306/csgo?useSSL=false&characterEncoding=utf8" \
    --jdbc-table ads_team_ranking
  用户名 MYSQL_USER，密码 MYSQL_PASSWORD。
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import job_common


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="导出 ADS 结果到 CSV 或 MySQL")
    parser.add_argument("--input", default="data/warehouse/ads")
    parser.add_argument("--output", default="data/warehouse/export")
    parser.add_argument("--dt", default="", help="若结果里有 dt 列，只导出这一天")
    parser.add_argument("--dataset", default="team_ranking", help="ads 子目录；all 表示每个子目录各导一份")
    parser.add_argument("--master", default="", help="留空时遵循 spark-submit --master；本地直接运行默认 local[*]")
    parser.add_argument("--jdbc-url", default="", help="为空则只写 CSV")
    parser.add_argument("--jdbc-table", default="ads_team_ranking")
    parser.add_argument("--jdbc-user", default=os.environ.get("MYSQL_USER", ""))
    parser.add_argument("--jdbc-password", default=os.environ.get("MYSQL_PASSWORD", ""))
    return parser


def resolve_dataset(root, name):
    if name == "all":
        return root
    if isinstance(root, str):
        base = root.rstrip("/")
        if base.endswith("/" + name):
            return base
        return f"{base}/{name}"
    nested = root / name
    if nested.exists():
        return nested
    return root


def path_name(path) -> str:
    return str(path).rstrip("/").rsplit("/", 1)[-1]


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    from pyspark.sql import functions as F

    spark = job_common.make_spark("csgo_export_mysql", args.master)
    spark.sparkContext.setLogLevel("WARN")
    source_ref = job_common.resolve_path(args.input)
    target_ref = job_common.resolve_path(args.output, for_write=True)
    source = source_ref if "://" in source_ref else Path(source_ref)
    target = target_ref if "://" in target_ref else Path(target_ref)
    dataset = resolve_dataset(source, args.dataset)
    print(f"[export] input={dataset} output={target} dt={args.dt or 'ALL'}")

    def target_of(name: str):
        if isinstance(target, Path):
            return str(target / name)
        return f"{str(target).rstrip('/')}/{name}"

    def export_one(path, name: str) -> None:
        frame = job_common.read_table(spark, str(path))
        if args.dt and "dt" in frame.columns:
            frame = frame.filter(F.col("dt") == args.dt)
        out = target_of(name)
        frame.coalesce(1).write.mode("overwrite").option("header", True).csv(out)
        print(f"[export] csv -> {out}")
        if args.jdbc_url and name == args.dataset:
            if not args.jdbc_user:
                raise SystemExit("写 MySQL 时请设置 --jdbc-user 或环境变量 MYSQL_USER")
            properties = {
                "user": args.jdbc_user,
                "password": args.jdbc_password,
                "driver": "com.mysql.cj.jdbc.Driver",
            }
            frame.write.mode("overwrite").option("truncate", "true").jdbc(
                args.jdbc_url, args.jdbc_table, properties=properties
            )
            print(f"[export] jdbc -> {args.jdbc_table}")

    if args.dataset == "all":
        if isinstance(dataset, Path):
            children = [item for item in dataset.iterdir() if item.is_dir()]
            if not children:
                export_one(dataset, dataset.name)
            for child in children:
                export_one(child, child.name)
        else:
            # HDFS / 远端目录无法用 pathlib 遍历，改为直接导出整个目录
            export_one(dataset, path_name(dataset))
    else:
        export_one(dataset, path_name(dataset) if str(dataset) != str(source) else args.dataset)

    spark.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
