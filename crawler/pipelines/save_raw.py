"""按 data/raw/dt=YYYY-MM-DD/<source>/ 同时落盘 JSON 与 CSV。"""

from __future__ import annotations

import csv
import json
import re
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
COLUMNS_PATH = ROOT / "data" / "dicts" / "match_columns.json"

FALLBACK_COLUMNS = [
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


def columns() -> list[str]:
    if COLUMNS_PATH.exists():
        data = json.loads(COLUMNS_PATH.read_text(encoding="utf-8"))
        if isinstance(data, list) and data:
            return [str(item) for item in data]
    return list(FALLBACK_COLUMNS)


def record_dt(record: dict) -> str:
    text = str(record.get("start_time") or "").strip()
    matched = re.search(r"(\d{4})[-/](\d{2})[-/](\d{2})", text)
    if matched:
        return f"{matched.group(1)}-{matched.group(2)}-{matched.group(3)}"
    if re.fullmatch(r"\d{10}", text):
        return datetime.fromtimestamp(int(text)).strftime("%Y-%m-%d")
    return datetime.now().strftime("%Y-%m-%d")


def _normalize(record: dict, source: str) -> dict:
    cols = columns()
    row = {key: "" if record.get(key) is None else record.get(key) for key in cols}
    if not row.get("source"):
        row["source"] = source
    return row


def save_records(records: list[dict], source: str, raw_root: str | Path) -> dict:
    """把一批记录按开赛日期分目录写入。空批次不产生文件。"""
    if not records:
        return {"rows": 0, "files": []}
    root = Path(raw_root)
    if not root.is_absolute():
        root = ROOT / root
    grouped: dict[str, list[dict]] = {}
    for record in records:
        row = _normalize(record, source)
        grouped.setdefault(record_dt(row), []).append(row)

    stamp = datetime.now().strftime("%Y%m%dT%H%M%S%f")
    written = []
    total = 0
    cols = columns()
    for dt, rows in grouped.items():
        folder = root / f"dt={dt}" / source
        folder.mkdir(parents=True, exist_ok=True)
        csv_path = folder / f"part-{stamp}.csv"
        json_path = folder / f"part-{stamp}.json"
        with csv_path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=cols, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)
        json_path.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
        written.extend([str(csv_path), str(json_path)])
        total += len(rows)
    return {"rows": total, "files": written}
