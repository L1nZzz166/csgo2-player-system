"""采集公共能力：配置、日志、间隔、重试、断点与 URL 去重。"""

from __future__ import annotations

import json
import logging
import sys
import time
from copy import deepcopy
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

DEFAULT_CONFIG = {
    "request": {
        "interval_seconds": 1.2,
        "retry": 3,
        "timeout_seconds": 20,
        "max_concurrency": 1,
    },
    "headers": {
        "User-Agent": "CSGOCourseBot/1.0 (educational; contact: course-local)",
        "Accept": "text/html,application/json;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Cookie": "",
    },
    "sources": {
        "hltv": {
            "enabled": True,
            "base_url": "https://www.hltv.org/results",
            "match_url_prefix": "https://www.hltv.org",
            "page_size": 100,
            "max_pages": 3,
        },
        "open_dataset": {
            "enabled": True,
            "download_url": "",
            "max_pages": 1,
        },
    },
    "output": {"raw_root": "data/raw", "formats": ["json", "csv"]},
    "checkpoint": {"dir": "crawler/state"},
    "log": {"dir": "crawler/logs"},
}


def project_root() -> Path:
    return ROOT


def abs_from_root(value: str | Path) -> Path:
    path = Path(value)
    if path.is_absolute():
        return path
    return ROOT / path


def load_config(path: str | Path | None = None) -> dict:
    """读取 YAML。未安装 PyYAML 时退回内置默认值，离线自测仍可运行。"""
    cfg = deepcopy(DEFAULT_CONFIG)
    cfg_path = Path(path) if path else ROOT / "crawler" / "config.yaml"
    data = None
    if cfg_path.exists():
        try:
            import yaml
        except ImportError:
            yaml = None
        if yaml is not None:
            with cfg_path.open(encoding="utf-8") as handle:
                data = yaml.safe_load(handle) or {}
    if isinstance(data, dict):
        _deep_update(cfg, data)
    req = cfg["request"]
    # 课程底线：单站间隔不低于 1 秒，失败至少重试 3 次，并发不超过 3。
    req["interval_seconds"] = max(1.0, float(req.get("interval_seconds", 1.2)))
    req["retry"] = max(3, int(req.get("retry", 3)))
    req["timeout_seconds"] = max(5, int(req.get("timeout_seconds", 20)))
    req["max_concurrency"] = min(3, max(1, int(req.get("max_concurrency", 1))))
    return cfg


def _deep_update(base: dict, extra: dict) -> None:
    for key, value in extra.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            _deep_update(base[key], value)
        else:
            base[key] = value


def setup_logger(name: str, log_dir: str | Path) -> logging.Logger:
    folder = abs_from_root(log_dir)
    folder.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    logger.propagate = False
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    day = datetime.now().strftime("%Y-%m-%d")
    file_handler = logging.FileHandler(folder / f"crawl_{day}.log", encoding="utf-8")
    file_handler.setFormatter(formatter)
    stream_handler = logging.StreamHandler(sys.stdout)
    stream_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    logger.addHandler(stream_handler)
    return logger


def request_headers(cfg: dict) -> dict:
    headers = {}
    for key, value in (cfg.get("headers") or {}).items():
        if value is None or str(value).strip() == "":
            continue
        headers[key] = str(value)
    return headers


def http_get(url: str, cfg: dict, logger: logging.Logger):
    """GET，失败重试。无论成功失败，两次请求之间至少间隔 interval_seconds。"""
    import requests

    interval = float(cfg["request"]["interval_seconds"])
    retry = int(cfg["request"]["retry"])
    timeout = int(cfg["request"]["timeout_seconds"])
    headers = request_headers(cfg)
    last_error = None
    for attempt in range(1, retry + 1):
        try:
            response = requests.get(url, headers=headers, timeout=timeout)
            if response.status_code in (403, 429, 503) or response.status_code >= 500:
                raise RuntimeError(f"HTTP {response.status_code}")
            response.raise_for_status()
            time.sleep(interval)
            return response
        except Exception as exc:  # 网络、超时、状态码都进入重试
            last_error = exc
            logger.warning("请求失败 %s 第 %s/%s 次: %s", url, attempt, retry, exc)
            time.sleep(interval * attempt)
    raise RuntimeError(f"重试 {retry} 次后仍失败: {url} ({last_error})")


def load_json(path: Path, default):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return default


def save_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def load_seen(path: Path) -> set[str]:
    if not path.exists():
        return set()
    return {line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()}


def remember(path: Path, seen: set[str], key: str) -> bool:
    """URL / 去重键落盘。已存在返回 False，新键追加后返回 True。"""
    if not key or key in seen:
        return False
    seen.add(key)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(key + "\n")
    return True


def robots_disallows(text: str, path: str) -> bool:
    """只解析 User-agent: * 段。最长前缀优先，Allow 可覆盖 Disallow。"""
    groups = []
    current = None
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.strip().lower()
        value = value.strip()
        if key == "user-agent":
            current = {"agents": [value.lower()], "allow": [], "disallow": []}
            groups.append(current)
        elif current is None:
            continue
        elif key == "allow":
            current["allow"].append(value)
        elif key == "disallow":
            current["disallow"].append(value)
    best_len = -1
    blocked = False
    for group in groups:
        if "*" not in group["agents"]:
            continue
        for rule in group["allow"] + group["disallow"]:
            if not rule or not path.startswith(rule):
                continue
            if len(rule) <= best_len:
                continue
            best_len = len(rule)
            blocked = rule in group["disallow"]
    return blocked


def dedup_key(record: dict) -> str:
    """在线比赛页用规范化 URL；种子记录用来源页加 match_id，避免伪造数字比赛页。"""
    url = str(record.get("source_url") or "").strip()
    match_id = str(record.get("match_id") or "").strip()
    if "/matches/" in url:
        return url.split("?")[0]
    if url and match_id:
        return f"{url}#{match_id}"
    return match_id or url
