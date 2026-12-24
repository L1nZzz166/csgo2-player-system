"""HLTV 赛果采集。

优先请求 https://www.hltv.org/results ，支持分页、失败重试、断点续传和 URL 去重。
若 robots 不允许、网络失败或页面解析不到比赛，则使用 seeds/hltv_public_seed.json，
并在日志里写明兜底原因。种子不是完整历史库，规模数据请用 data/generate_bulk.py。

示例：
  python crawler/spiders/hltv_matches.py --self-test
  python crawler/spiders/hltv_matches.py --offline
  python crawler/spiders/hltv_matches.py --max-pages 3
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from datetime import datetime
from html import unescape
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import common
from pipelines.save_raw import save_records

SEED_PATH = common.project_root() / "crawler" / "seeds" / "hltv_public_seed.json"
FIXTURE_PATH = common.project_root() / "crawler" / "seeds" / "hltv_sample_page.html"


def parse_results_html(html: str) -> list[dict]:
    """从结果页 HTML 抽出系列赛比分。地图级明细在结果列表里通常没有，地图名记为 Series。"""
    records = []
    seen = set()
    for match in re.finditer(r'href="(/matches/\d+/[^"#]+)"', html, flags=re.I):
        path = unescape(match.group(1))
        if path in seen:
            continue
        seen.add(path)
        window = html[match.start() : match.start() + 3000]
        prefix = html[max(0, match.start() - 600) : match.start() + 200]
        teams = []
        for name in re.findall(r'class="team(?:-name)?"[^>]*>([^<]+)', window, flags=re.I):
            cleaned = unescape(name).strip()
            if cleaned and cleaned.lower() not in {"tbd", "n/a"}:
                teams.append(cleaned)
        if len(teams) < 2:
            continue
        scores = [int(item) for item in re.findall(r'class="score-(?:won|lost)"[^>]*>\s*(\d+)\s*<', window, flags=re.I)]
        if len(scores) >= 2:
            score1, score2 = scores[0], scores[1]
            if score1 > score2:
                winner = teams[0]
            elif score2 > score1:
                winner = teams[1]
            else:
                winner = ""
        else:
            score1 = score2 = ""
            winner = ""
        unix = re.search(r'data-zonedgrouping-entry-unix="(\d{10})"', prefix)
        if unix:
            start_time = datetime.fromtimestamp(int(unix.group(1))).strftime("%Y-%m-%d %H:%M:%S")
        else:
            start_time = ""
        event_name = ""
        event_match = re.search(r'class="event-name"[^>]*>([^<]+)', window, flags=re.I)
        if event_match:
            event_name = unescape(event_match.group(1)).strip()
        best_of = "3"
        best_match = re.search(r"\bbo([135])\b", window, flags=re.I)
        if best_match:
            best_of = best_match.group(1)
        stars = ""
        stars_match = re.search(r'data-stars="(\d)"', window)
        if stars_match:
            stars = stars_match.group(1)
        match_id = re.search(r"/matches/(\d+)/", path).group(1)
        records.append(
            {
                "match_id": f"hltv_{match_id}",
                "series_id": f"hltv_{match_id}",
                "event_name": event_name,
                "event_tier": "S" if stars == "5" else "A",
                "stage": "",
                "region": "",
                "team1_name": teams[0],
                "team2_name": teams[1],
                "team1_score": score1,
                "team2_score": score2,
                "winner": winner,
                "map_name": "Series",
                "map_no": "1",
                "best_of": best_of,
                "start_time": start_time,
                "duration_min": "",
                "viewers": "",
                "stars": stars,
                "source": "hltv",
                "source_url": "https://www.hltv.org" + path,
            }
        )
    return records


def load_seed() -> list[dict]:
    payload = json.loads(SEED_PATH.read_text(encoding="utf-8"))
    return list(payload.get("matches") or [])


def run_self_test() -> int:
    html = FIXTURE_PATH.read_text(encoding="utf-8")
    rows = parse_results_html(html)
    if len(rows) < 2:
        print(f"self-test failed, parsed {len(rows)} rows")
        return 1
    first = rows[0]
    if first["team1_name"] != "Natus Vincere" or str(first["team1_score"]) != "2":
        print("self-test failed, unexpected first row", first)
        return 1
    if "2381901" not in first["source_url"]:
        print("self-test failed, url missing", first["source_url"])
        return 1
    print(f"self-test ok, parsed {len(rows)} matches from fixture")
    return 0


def _state_paths(cfg: dict) -> tuple[Path, Path]:
    folder = common.abs_from_root(cfg["checkpoint"]["dir"])
    folder.mkdir(parents=True, exist_ok=True)
    return folder / "hltv_checkpoint.json", folder / "seen_hltv.txt"


def save_new_rows(rows: list[dict], seen_path: Path, seen: set[str], raw_root: Path, logger) -> tuple[int, int]:
    fresh = []
    skipped = 0
    for row in rows:
        key = common.dedup_key(row)
        if common.remember(seen_path, seen, key):
            fresh.append(row)
        else:
            skipped += 1
    saved = save_records(fresh, "hltv", raw_root)
    logger.info("本批新增 %s 条，去重跳过 %s 条，文件 %s", saved["rows"], skipped, saved["files"])
    return saved["rows"], skipped


def use_seed(reason: str, seen_path: Path, seen: set[str], raw_root: Path, logger) -> int:
    logger.warning("使用公开种子兜底，原因: %s ；说明见 %s", reason, SEED_PATH)
    saved, skipped = save_new_rows(load_seed(), seen_path, seen, raw_root, logger)
    logger.info("种子落盘 saved=%s skipped_dup=%s", saved, skipped)
    return saved


def crawl(cfg: dict, args, logger) -> int:
    source_cfg = cfg["sources"]["hltv"]
    raw_root = common.abs_from_root(cfg["output"]["raw_root"])
    checkpoint_path, seen_path = _state_paths(cfg)
    if args.reset_checkpoint:
        checkpoint_path.unlink(missing_ok=True)
        seen_path.unlink(missing_ok=True)
        logger.info("已清空 HLTV 断点与去重文件")
    checkpoint = common.load_json(checkpoint_path, {"next_offset": 0, "pages_done": 0})
    seen = common.load_seen(seen_path)
    started = time.perf_counter()
    saved = 0
    failed = 0
    skipped = 0
    fallback = False

    logger.info(
        "HLTV 采集开始 间隔=%.1fs 重试=%s 并发上限=%s 断点offset=%s",
        cfg["request"]["interval_seconds"],
        cfg["request"]["retry"],
        cfg["request"]["max_concurrency"],
        checkpoint.get("next_offset", 0),
    )

    if args.offline or not source_cfg.get("enabled", True):
        saved = use_seed("指定 --offline 或配置关闭在线源", seen_path, seen, raw_root, logger)
        fallback = True
    else:
        base = str(source_cfg["base_url"]).split("?")[0]
        parsed = urlparse(base)
        robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
        blocked = False
        try:
            robots = common.http_get(robots_url, cfg, logger)
            blocked = common.robots_disallows(robots.text, parsed.path or "/")
            logger.info("已读取 robots.txt disallow_results=%s", blocked)
        except Exception as exc:
            logger.warning("robots.txt 不可读，继续尝试结果页: %s", exc)
        if blocked:
            saved = use_seed("robots.txt 不允许抓取结果路径", seen_path, seen, raw_root, logger)
            fallback = True
        else:
            page_size = int(source_cfg.get("page_size") or 100)
            max_pages = int(args.max_pages or source_cfg.get("max_pages") or 3)
            offset = int(checkpoint.get("next_offset") or 0)
            pages = 0
            parsed_total = 0
            while pages < max_pages:
                url = f"{base}?offset={offset}"
                try:
                    response = common.http_get(url, cfg, logger)
                except Exception as exc:
                    failed += 1
                    logger.error("分页失败，停止后续翻页 offset=%s error=%s", offset, exc)
                    break
                rows = parse_results_html(response.text)
                parsed_total += len(rows)
                logger.info("offset=%s 解析到 %s 条", offset, len(rows))
                if not rows:
                    logger.info("空页，翻页结束")
                    checkpoint["next_offset"] = offset
                    common.save_json(checkpoint_path, checkpoint)
                    break
                batch_saved, batch_skipped = save_new_rows(rows, seen_path, seen, raw_root, logger)
                saved += batch_saved
                skipped += batch_skipped
                offset += page_size
                pages += 1
                checkpoint["next_offset"] = offset
                checkpoint["pages_done"] = int(checkpoint.get("pages_done") or 0) + 1
                checkpoint["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                common.save_json(checkpoint_path, checkpoint)
            if parsed_total == 0:
                failed += 1
                saved = use_seed("在线页面没有解析到比赛（网络拦截或页面改版）", seen_path, seen, raw_root, logger)
                fallback = True

    elapsed = time.perf_counter() - started
    logger.info(
        "采集结束 source=hltv saved=%s failed=%s skipped_dup=%s elapsed=%.2fs fallback=%s",
        saved,
        failed,
        skipped,
        elapsed,
        fallback,
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="采集 HLTV 赛果并落到 data/raw")
    parser.add_argument("--config", default="", help="配置文件路径，默认 crawler/config.yaml")
    parser.add_argument("--offline", action="store_true", help="不访问外网，使用公开种子")
    parser.add_argument("--self-test", action="store_true", help="只用本地 HTML 夹具验证解析")
    parser.add_argument("--max-pages", type=int, default=0, help="最多翻页数，0 表示走配置")
    parser.add_argument("--reset-checkpoint", action="store_true", help="清空断点与去重记录后重跑")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    if args.self_test:
        return run_self_test()
    cfg = common.load_config(args.config or None)
    logger = common.setup_logger("hltv", cfg["log"]["dir"])
    try:
        return crawl(cfg, args, logger)
    except Exception as exc:
        logger.exception("采集异常: %s", exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
