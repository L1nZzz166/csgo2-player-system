"""生成课程规模的比赛明细。

默认 200000 行，写到 data/raw/dt=YYYY-MM-DD/bulk/matches.csv。
source 固定为 bulk_expand：用样例战队、地图和赛事名称做可复现扩充，
每行的日期、对阵和比分都按种子重新抽样，不是把同一行复制 20 万次。
它不代替爬虫。爬虫来源见 crawler/ 与 data/dicts/data_dictionary.md。

  python data/generate_bulk.py --samples-only
  python data/generate_bulk.py --rows 200000 --seed 2026
  python data/generate_bulk.py --rows 1000 --dirty-ratio 0.05
"""

from __future__ import annotations

import argparse
import csv
import random
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COLUMNS = [
    "match_id",
    "series_id",
    "event_name",
    "event_tier",
    "stage",
    "region",
    "team1_name",
    "team2_name",
    "team1_score",
    "team2_score",
    "winner",
    "map_name",
    "map_no",
    "best_of",
    "start_time",
    "duration_min",
    "viewers",
    "stars",
    "source",
    "source_url",
]
MAPS = ["Mirage", "Inferno", "Nuke", "Ancient", "Anubis", "Dust2", "Train", "Overpass"]
EVENTS = [
    "IEM Katowice",
    "BLAST Premier",
    "ESL Pro League",
    "IEM Cologne",
    "BLAST World Final",
    "PGL Wallachia",
    "Thunderpick World",
    "Shanghai Major",
]
STAGES = ["group", "swiss", "playoff", "playoff", "grand_final"]
FALLBACK_TEAMS = [
    {"team_name": "Natus Vincere", "region": "EU"},
    {"team_name": "FaZe Clan", "region": "EU"},
    {"team_name": "Team Spirit", "region": "CIS"},
    {"team_name": "Team Liquid", "region": "NA"},
    {"team_name": "FURIA", "region": "SA"},
    {"team_name": "TYLOO", "region": "CN"},
    {"team_name": "The MongolZ", "region": "APAC"},
    {"team_name": "G2 Esports", "region": "EU"},
]


def load_teams() -> list[dict]:
    path = ROOT / "data" / "sample" / "teams.csv"
    if not path.exists():
        return list(FALLBACK_TEAMS)
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def score_pair(rng: random.Random) -> tuple[int, int]:
    if rng.random() < 0.18:
        return 16, rng.choice([12, 13, 14])
    return 13, rng.randint(3, 11)


def apply_dirty(row: dict, rng: random.Random, ratio: float) -> dict:
    if ratio <= 0 or rng.random() > ratio:
        return row
    kind = rng.randrange(8)
    if kind == 0:
        row["_dup"] = True
    elif kind == 1:
        row["team1_name"] = ""
    elif kind == 2:
        if rng.random() < 0.5:
            row["start_time"] = row["start_time"].replace("-", "/")[:16]
        else:
            row["start_time"] = str(int(datetime.strptime(row["start_time"], "%Y-%m-%d %H:%M:%S").timestamp()))
    elif kind == 3:
        row["viewers"] = -abs(int(row["viewers"]))
    elif kind == 4:
        row["duration_min"] = int(row["duration_min"]) * 60
    elif kind == 5:
        row["map_name"] = "  de_" + str(row["map_name"]).lower() + " \x01"
        row["region"] = " europe "
    elif kind == 6:
        row["best_of"] = 2
    else:
        row["winner"] = "Unknown"
        row["team1_score"] = -1
    return row


def build_rows(teams, rows, seed, start, end, dirty_ratio) -> dict[str, list[dict]]:
    rng = random.Random(seed)
    span = max(1, (end - start).days)
    buckets: dict[str, list[dict]] = defaultdict(list)
    produced = 0
    series_no = 0
    while produced < rows:
        day = start + timedelta(days=rng.randrange(span + 1))
        team1, team2 = rng.sample(teams, 2)
        best_of = rng.choice([1, 3, 3, 3, 5])
        map_count = 1 if best_of == 1 else rng.randint(2, best_of)
        series_id = f"bulk_s{series_no:07d}"
        series_no += 1
        hour = rng.randint(10, 21)
        tier_roll = rng.random()
        tier = "S" if tier_roll < 0.25 else "A" if tier_roll < 0.7 else "B"
        stars = 5 if tier == "S" else 3 if tier == "A" else 2
        for map_no in range(1, map_count + 1):
            if produced >= rows:
                break
            left, right = score_pair(rng)
            if rng.random() < 0.5:
                left, right = right, left
            winner = team1["team_name"] if left > right else team2["team_name"]
            minute = (map_no - 1) * 55
            start_dt = datetime(day.year, day.month, day.day, hour, 0, 0) + timedelta(minutes=minute)
            record = {
                "match_id": f"bulk_{produced:07d}",
                "series_id": series_id,
                "event_name": f"{rng.choice(EVENTS)} {day.year}",
                "event_tier": tier,
                "stage": rng.choice(STAGES),
                "region": team1["region"],
                "team1_name": team1["team_name"],
                "team2_name": team2["team_name"],
                "team1_score": left,
                "team2_score": right,
                "winner": winner,
                "map_name": rng.choice(MAPS),
                "map_no": map_no,
                "best_of": best_of,
                "start_time": start_dt.strftime("%Y-%m-%d %H:%M:%S"),
                "duration_min": rng.randint(32, 75),
                "viewers": rng.randint(8000, 280000),
                "stars": stars,
                "source": "bulk_expand",
                "source_url": "local://data/generate_bulk.py",
            }
            record = apply_dirty(record, rng, dirty_ratio)
            duplicate = bool(record.pop("_dup", False))
            key = start_dt.strftime("%Y-%m-%d")
            buckets[key].append(record)
            produced += 1
            if duplicate and produced < rows:
                buckets[key].append(dict(record))
                produced += 1
        if series_no % 20000 == 0:
            print(f"[generate_bulk] rows={produced}", flush=True)
    return buckets


def write_buckets(buckets: dict[str, list[dict]], output: Path) -> int:
    total = 0
    for day, records in buckets.items():
        folder = output / f"dt={day}" / "bulk"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / "matches.csv"
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=COLUMNS, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(records)
        total += len(records)
    return total


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="生成 CS 比赛明细规模数据")
    parser.add_argument("--rows", type=int, default=200000)
    parser.add_argument("--output", default="data/raw")
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--start", default="2025-01-01")
    parser.add_argument("--end", default="2026-12-16")
    parser.add_argument("--dirty-ratio", type=float, default=0.04, help="故意写入脏数据的比例，供清洗规则验证")
    parser.add_argument("--samples-only", action="store_true", help="只检查样例文件是否存在，不生成规模数据")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    sample_matches = ROOT / "data" / "sample" / "matches.csv"
    if args.samples_only:
        missing = [name for name in ("matches.csv", "teams.csv", "players.csv") if not (ROOT / "data" / "sample" / name).exists()]
        if missing:
            print("缺少样例文件: " + ", ".join(missing))
            return 1
        print(f"[generate_bulk] 样例已在 data/sample ，比赛文件 {sample_matches}")
        return 0
    if args.rows < 1:
        print("--rows 至少为 1")
        return 1
    output = Path(args.output)
    if not output.is_absolute():
        output = ROOT / output
    teams = load_teams()
    start = date.fromisoformat(args.start)
    end = date.fromisoformat(args.end)
    if end < start:
        print("--end 早于 --start")
        return 1
    started = datetime.now()
    buckets = build_rows(teams, args.rows, args.seed, start, end, args.dirty_ratio)
    total = write_buckets(buckets, output)
    elapsed = (datetime.now() - started).total_seconds()
    print(f"[generate_bulk] rows={total} days={len(buckets)} output={output} elapsed={elapsed:.2f}s seed={args.seed}")
    return 0 if total >= args.rows else 1


if __name__ == "__main__":
    sys.exit(main())
