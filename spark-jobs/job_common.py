"""离线作业共用的路径解析与 SparkSession。导入本模块不会加载 PySpark。"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def resolve_path(value: str, for_write: bool = False) -> str:
    # hdfs://、file://、s3a:// 等带协议的路径原样交给 Spark/Hadoop，不要用本地 Path 拼接。
    text = str(value)
    if "://" in text:
        return text
    path = Path(text)
    if path.is_absolute():
        return str(path)
    cwd_candidate = (Path.cwd() / path).resolve()
    root_candidate = (ROOT / path).resolve()
    if not for_write:
        if cwd_candidate.exists():
            return str(cwd_candidate)
        if root_candidate.exists():
            return str(root_candidate)
    if (Path.cwd() / "spark-jobs").exists() or (Path.cwd() / "README.md").exists():
        return str(cwd_candidate)
    return str(root_candidate)


def make_spark(app_name: str, master: str, enable_hive: bool = False):
    import os
    import sys

    # 避免环境里残留的 PYSPARK_PYTHON 指向不存在的解释器，导致 UDF 起不来。
    configured = os.environ.get("PYSPARK_PYTHON", "")
    if not configured or not Path(configured).exists():
        os.environ["PYSPARK_PYTHON"] = sys.executable
        os.environ["PYSPARK_DRIVER_PYTHON"] = sys.executable
    try:
        from pyspark.sql import SparkSession
    except ImportError:
        raise SystemExit("未安装 pyspark。请使用 Python 3.10 执行: pip install -r spark-jobs/requirements.txt")
    builder = SparkSession.builder.appName(app_name)
    # --master 为空时遵循 spark-submit 的 --master（yarn/local），不强行覆盖为 local[*]
    if master and str(master).strip():
        builder = builder.master(master)
    builder = (
        builder
        .config("spark.sql.shuffle.partitions", "8")
        .config("spark.sql.session.timeZone", "Asia/Shanghai")
        .config("spark.sql.sources.partitionOverwriteMode", "dynamic")
        .config("spark.pyspark.python", sys.executable)
        .config("spark.pyspark.driver.python", sys.executable)
    )
    # 本地验逻辑时不启 Hive，避免没有 metastore 就失败。yarn 或显式保存 Hive 表时再打开。
    if enable_hive or str(master).startswith("yarn"):
        builder = builder.enableHiveSupport()
    return builder.getOrCreate()


def read_table(spark, path: str):
    lower = path.lower()
    reader = spark.read
    if lower.endswith(".csv"):
        return reader.option("header", True).option("encoding", "UTF-8").csv(path)
    if lower.endswith(".json") or lower.endswith(".jsonl"):
        return reader.json(path)
    if lower.endswith(".parquet"):
        return reader.parquet(path)
    if "://" in path:
        # HDFS/S3 目录：无扩展名时按 Parquet 数据集读取（Spark 自动识别 dt= 分区列）
        return reader.parquet(path)
    target = Path(path)
    if target.is_dir():
        if any(target.rglob("*.parquet")):
            return reader.parquet(path)
        return (
            reader.option("header", True)
            .option("encoding", "UTF-8")
            .option("recursiveFileLookup", "true")
            .csv(path)
        )
    raise FileNotFoundError(f"找不到输入: {path}")


def write_table(df, path: str, file_format: str, partition_by: str | None = None) -> None:
    try:
        _spark_write(df, path, file_format, partition_by)
    except Exception as exc:
        text = str(exc)
        # 本机 Windows 没有 winutils 时，Spark 的文件提交会失败。CSV 改由驱动端写出，集群上仍走 Spark。
        if file_format == "csv" and ("HADOOP_HOME" in text or "winutils" in text.lower()):
            _python_csv(df, path, partition_by)
            return
        raise


def _spark_write(df, path: str, file_format: str, partition_by: str | None) -> None:
    writer = df.write.mode("overwrite")
    if file_format == "csv":
        writer = writer.option("header", True)
        if partition_by:
            writer.partitionBy(partition_by).csv(path)
        else:
            writer.csv(path)
        return
    if partition_by:
        writer.partitionBy(partition_by).parquet(path)
    else:
        writer.parquet(path)


def _python_csv(df, path: str, partition_by: str | None) -> None:
    import csv
    import shutil

    root = Path(path)
    if root.exists():
        if root.is_dir():
            shutil.rmtree(root)
        else:
            root.unlink()
    columns = list(df.columns)
    handles = {}
    writers = {}
    count = 0
    try:
        for row in df.toLocalIterator():
            data = row.asDict()
            if partition_by:
                folder = root / f"{partition_by}={data.get(partition_by)}"
                folder.mkdir(parents=True, exist_ok=True)
                target = folder / "part.csv"
                out_cols = [name for name in columns if name != partition_by]
            else:
                root.mkdir(parents=True, exist_ok=True)
                target = root / "part.csv"
                out_cols = columns
            key = str(target)
            if key not in writers:
                handle = target.open("w", encoding="utf-8", newline="")
                handles[key] = handle
                writer = csv.DictWriter(handle, fieldnames=out_cols, extrasaction="ignore")
                writer.writeheader()
                writers[key] = writer
            writers[key].writerow({name: data.get(name) for name in out_cols})
            count += 1
    finally:
        for handle in handles.values():
            handle.close()
    print(f"[write_table] 本机没有 winutils，已在驱动端写出 CSV {count} 行 -> {root}")
