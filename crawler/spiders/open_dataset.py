"""第二数据源：公开数据集或 Liquipedia 整理种子。

与 HLTV 爬虫分开配置、分开去重、分开落盘到 source=open_dataset。
download_url 为空，或下载失败时，读取 seeds/liquipedia_open_seed.json。
该种子的赛事对阵与 HLTV 种子不同，避免两源复制同一批行。

示例：
  python crawler/spiders/open_dataset.py --offline
  python crawler/spiders/open_dataset.py --self-test
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import common
from pipelines.save_raw import columns, save_records

SEED_PATH = common.project_root() / "crawler" / "seeds" / "liquipedia_open_seed.json"

ALIASES = {
    "id": "match_id",
    "matchid": "match_id",
    "series": "series_id",
    "seriesid": "series_id",
    "event": "event_name",
    "tournament": "event_name",
    "tier": "event_tier",
    "team1": "team1_name",
    "team_1": "team1_name",
    "team2": "team2_name",
    "team_2": "team2_name",
    "score1": "team1_score",
    "score2": "team2_score",
    "map": "map_name",
    "bo": "best_of",
    "begin_at": "start_time",
    "start": "start_time",
    "duration": "duration_min",
    "peak_viewers": "viewers",
    "url": "source_url",
}


def load_seed() -> list[dict]:
    payload = json.loads(SEED_PATH.read_text(encoding="utf-8"))
    return list(payload.get("matches") or [])


def normalize_row(raw: dict, fallback_url: str) -> dict:
    folded = {}
    for key, value in raw.items():
        if key is None:
            continue
        name = str(key).strip().lstrip("\ufeff")
        folded[ALIASES.get(name.lower(), name)] = "" if value is None else str(value).strip()
    row = {column: folded.get(column, "") for column in columns()}
    if not row["match_id"]:
        raw_key = "|".join([row["event_name"], row["team1_name"], row["team2_name"], row["start_time"], row["map_name"]])
        row["match_id"] = "open_" + format(abs(hash(raw_key)), "x")
    if not row["series_id"]:
        row["series_id"] = row["match_id"]
    if not row["source"]:
        row["source"] = "open_dataset"
    if not row["source_url"]:
        row["source_url"] = fallback_url
    if not row["map_name"]:
        row["map_name"] = "Series"
    return row


def parse_download(text: str, url: str) -> list[dict]:
    stripped = text.lstrip()
    if stripped.startswith("{") or stripped.startswith("["):
        payload = json.loads(text)
        if isinstance(payload, dict):
            rows = payload.get("matches") or payload.get("data") or []
        else:
            rows = payload
        if not isinstance(rows, list):
            raise ValueError("JSON 公开数据不是记录数组")
        return [normalize_row(item, url) for item in rows if isinstance(item, dict)]
    reader = csv.DictReader(io.StringIO(text))
    return [normalize_row(item, url) for item in reader]


def _state_paths(cfg: dict) -> tuple[Path, Path]:
    folder = common.abs_from_root(cfg["checkpoint"]["dir"])
    folder.mkdir(parents=True, exist_ok=True)
    return folder / "open_checkpoint.json", folder / "seen_open_dataset.txt"


def save_new_rows(rows, seen_path, seen, raw_root, logger) -> tuple[int, int]:
    fresh = []
    skipped = 0
    for row in rows:
        if common.remember(seen_path, seen, common.dedup_key(row)):
            fresh.append(row)
        else:
            skipped += 1
    saved = save_records(fresh, "open_dataset", raw_root)
    logger.info("本批新增 %s 条，去重跳过 %s 条，文件 %s", saved["rows"], skipped, saved["files"])
    return saved["rows"], skipped


def run_self_test() -> int:
    rows = load_seed()
    if len(rows) < 2:
        print("self-test failed, seed empty")
        return 1
    sample = normalize_row({"team1": "MOUZ", "team2": "BIG", "event": "BLAST", "start_time": "2025-01-23 17:00:00"}, "https://liquipedia.net/counterstrike/BLAST/Premier")
    if sample["team1_name"] != "MOUZ" or sample["source"] != "open_dataset":
        print("self-test failed", sample)
        return 1
    ids = {row["match_id"] for row in rows}
    if len(ids) != len(rows):
        print("self-test failed, duplicated seed match_id")
        return 1
    print(f"self-test ok, seed rows={len(rows)}")
    return 0


def crawl(cfg: dict, args, logger) -> int:
    source_cfg = cfg["sources"]["open_dataset"]
    raw_root = common.abs_from_root(cfg["output"]["raw_root"])
    checkpoint_path, seen_path = _state_paths(cfg)
    if args.reset_checkpoint:
        checkpoint_path.unlink(missing_ok=True)
        seen_path.unlink(missing_ok=True)
    checkpoint = common.load_json(checkpoint_path, {"next_page": 0})
    seen = common.load_seen(seen_path)
    started = time.perf_counter()
    saved = 0
    failed = 0
    skipped = 0
    fallback = False
    download_url = str(source_cfg.get("download_url") or "").strip()
    logger.info(
        "公开数据源开始 间隔=%.1fs 重试=%s url=%s",
        cfg["request"]["interval_seconds"],
        cfg["request"]["retry"],
        download_url or "(未配置，准备使用本地种子)",
    )

    if args.offline or not download_url or not source_cfg.get("enabled", True):
        reason = "指定 --offline" if args.offline else "未配置 download_url 或来源关闭"
        logger.warning("使用 Liquipedia 公开种子，原因: %s ；文件 %s", reason, SEED_PATH)
        saved, skipped = save_new_rows(load_seed(), seen_path, seen, raw_root, logger)
        fallback = True
    else:
        max_pages = int(args.max_pages or source_cfg.get("max_pages") or 1)
        page = int(checkpoint.get("next_page") or 0)
        pages = 0
        while pages < max_pages:
            url = download_url.replace("{page}", str(page))
            try:
                response = common.http_get(url, cfg, logger)
                rows = parse_download(response.text, url)
            except Exception as exc:
                failed += 1
                logger.error("下载或解析失败 page=%s error=%s", page, exc)
                break
            if not rows:
                logger.info("空数据，停止翻页 page=%s", page)
                break
            batch_saved, batch_skipped = save_new_rows(rows, seen_path, seen, raw_root, logger)
            saved += batch_saved
            skipped += batch_skipped
            page += 1
            pages += 1
            checkpoint["next_page"] = page
            checkpoint["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            common.save_json(checkpoint_path, checkpoint)
            if "{page}" not in download_url:
                break
        if saved == 0:
            failed += 1
            logger.warning("下载没有新增记录，改用本地公开种子 %s", SEED_PATH)
            seed_saved, seed_skipped = save_new_rows(load_seed(), seen_path, seen, raw_root, logger)
            saved += seed_saved
            skipped += seed_skipped
            fallback = True

    elapsed = time.perf_counter() - started
    logger.info(
        "采集结束 source=open_dataset saved=%s failed=%s skipped_dup=%s elapsed=%.2fs fallback=%s",
        saved,
        failed,
        skipped,
        elapsed,
        fallback,
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="下载或装载第二公开数据源")
    parser.add_argument("--config", default="")
    parser.add_argument("--offline", action="store_true", help="不访问外网，使用 Liquipedia 种子")
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--max-pages", type=int, default=0)
    parser.add_argument("--reset-checkpoint", action="store_true")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    if args.self_test:
        return run_self_test()
    cfg = common.load_config(args.config or None)
    logger = common.setup_logger("open_dataset", cfg["log"]["dir"])
    try:
        return crawl(cfg, args, logger)
    except Exception as exc:
        logger.exception("采集异常: %s", exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
