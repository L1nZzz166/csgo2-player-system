# -*- coding: utf-8 -*-
"""构建 CS2 探员（Agents）数据与头像素材。

数据来源：
  * 名称、中文描述、稀有度、所属阵营 / 组织、收藏品与头像：ByMykel/CSGO-API（zh-CN agents.json + Steam CDN 图片）

输出：
  * backend/apps/core/data/agents.json
  * frontend/public/media/agents/<slug>.webp

用法：
  python tools/build_agents.py [--skip-images] [--refresh]
"""
import argparse
import io
import json
import os
import re
import sys
import time
import html as htmllib
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date
from pathlib import Path

import requests
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
DATA_OUT = ROOT / "backend" / "apps" / "core" / "data" / "agents.json"
MEDIA_DIR = ROOT / "frontend" / "public" / "media" / "agents"
DEFAULT_CACHE = Path(os.environ.get("TEMP", "/tmp")) / "csgo_weapons_src"

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
)
HEADERS = {"User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8"}

API_MIRRORS = [
    "https://fastly.jsdelivr.net/gh/ByMykel/CSGO-API@main/public/api/zh-CN/{name}",
    "https://gh-proxy.com/https://raw.githubusercontent.com/ByMykel/CSGO-API/main/public/api/zh-CN/{name}",
    "https://cdn.jsdelivr.net/gh/ByMykel/CSGO-API@main/public/api/zh-CN/{name}",
]

FACTION_META = {
    "T": {
        "label": "T 阵营",
        "name": "恐怖分子",
        "name_en": "Terrorists",
        "desc": "进攻方：在 A / B 包点安放 C4 并守住炸弹直到引爆，或清除全部反恐精英。",
    },
    "CT": {
        "label": "CT 阵营",
        "name": "反恐精英",
        "name_en": "Counter-Terrorists",
        "desc": "防守方：阻止恐怖分子安放 C4，或在炸弹引爆前完成拆除，或清除全部恐怖分子。",
    },
}
RARITY_RANK = {"大师": 4, "非凡": 3, "卓越": 2, "高级": 1}


def log(*args):
    print(*args, flush=True)


def http_get(url, timeout=40, retries=3):
    last = None
    for attempt in range(retries):
        try:
            resp = requests.get(url, headers=HEADERS, timeout=timeout)
            if resp.status_code == 200:
                return resp
            last = RuntimeError("HTTP %s" % resp.status_code)
        except Exception as exc:  # noqa: BLE001
            last = exc
        time.sleep(1.0 * (attempt + 1))
    raise RuntimeError("请求失败 %s: %s" % (url, last))


def fetch_agents_json(cache_dir, refresh=False):
    dest = cache_dir / "agents.json"
    if dest.exists() and dest.stat().st_size > 1000 and not refresh:
        return json.loads(dest.read_text(encoding="utf-8"))
    last = None
    for mirror in API_MIRRORS:
        url = mirror.format(name="agents.json")
        try:
            resp = http_get(url, timeout=60)
            dest.write_bytes(resp.content)
            log("下载 agents.json from", url.split("/gh/")[0], len(resp.content), "bytes")
            return json.loads(resp.content.decode("utf-8"))
        except Exception as exc:  # noqa: BLE001
            last = exc
            log("镜像失败", url, exc)
    raise RuntimeError("无法下载 agents.json: %s" % last)


def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", str(text or "").lower()).strip("-")


def clean_text(text, limit=260):
    text = re.sub(r"<[^>]+>", "", str(text or ""))
    text = htmllib.unescape(text).replace("\\n", " ").replace("\n", " ")
    text = re.sub(r"\s+", " ", text).strip()
    if limit and len(text) > limit:
        text = text[: limit - 1] + "…"
    return text


def split_name(full):
    parts = [p.strip() for p in str(full or "").split("|", 1)]
    if len(parts) == 2:
        return parts[0], parts[1]
    return parts[0], ""


def fetch_image(url, dest, max_size=(420, 520), quality=82):
    resp = http_get(url, timeout=45, retries=2)
    im = Image.open(io.BytesIO(resp.content))
    if im.mode != "RGBA":
        im = im.convert("RGBA")
    im.thumbnail(max_size, Image.LANCZOS)
    dest.parent.mkdir(parents=True, exist_ok=True)
    im.save(dest, "WEBP", quality=quality, method=4)
    return dest.stat().st_size


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache-dir", default=str(DEFAULT_CACHE))
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--skip-images", action="store_true")
    args = parser.parse_args()

    cache_dir = Path(args.cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    MEDIA_DIR.mkdir(parents=True, exist_ok=True)

    raw = fetch_agents_json(cache_dir, args.refresh)
    log("探员原始数据", len(raw))

    agents = []
    seen = {}
    tasks = []
    for item in raw:
        slug = slugify(item.get("market_hash_name") or item["id"]) or item["id"]
        if slug in seen:
            slug = "%s-%s" % (slug, item["id"])
        seen[slug] = True
        team = item.get("team") or {}
        faction = "CT" if team.get("id") == "counter-terrorists" or team.get("name") == "CT" else "T"
        fmeta = FACTION_META[faction]
        name, group = split_name(item.get("name"))
        name_en, group_en = split_name(item.get("market_hash_name"))
        rarity = item.get("rarity") or {}
        collections = item.get("collections") or []
        image_rel = "/media/agents/%s.webp" % slug
        dest = MEDIA_DIR / ("%s.webp" % slug)
        if not args.skip_images and (args.refresh or not dest.exists()):
            tasks.append((item["image"], dest))
        agents.append({
            "id": item["id"],
            "slug": slug,
            "name": name,
            "name_en": name_en or name,
            "group": group or "—",
            "group_en": group_en or "—",
            "faction": faction,
            "faction_label": fmeta["label"],
            "faction_name": fmeta["name"],
            "rarity": rarity.get("name") or "高级",
            "rarity_color": rarity.get("color") or "#4b69ff",
            "rarity_rank": RARITY_RANK.get(rarity.get("name") or "高级", 1),
            "collection": (collections[0].get("name") if collections else "") or "—",
            "description": clean_text(item.get("description"), 260),
            "image": image_rel,
        })

    if not args.skip_images:
        log("== 下载并转码探员头像：", len(tasks), "张 ==")
        failed = []
        done = 0
        t0 = time.time()

        def work(task):
            url, dest = task
            try:
                fetch_image(url, dest)
                return dest.name, None
            except Exception as exc:  # noqa: BLE001
                return dest.name, str(exc)

        with ThreadPoolExecutor(max_workers=8) as pool:
            for fut in as_completed([pool.submit(work, t) for t in tasks]):
                name, err = fut.result()
                done += 1
                if err:
                    failed.append((name, err))
        log("  完成 %d 张，失败 %d，用时 %.1fs" % (done, len(failed), time.time() - t0))
        if failed:
            log("  失败列表", failed[:8])
        agents = [a for a in agents if (MEDIA_DIR / (a["slug"] + ".webp")).exists()]

    agents.sort(key=lambda a: (-a["rarity_rank"], 0 if a["faction"] == "T" else 1, a["id"]))
    rarity_counts = {}
    for a in agents:
        key = a["rarity"]
        if key not in rarity_counts:
            rarity_counts[key] = {
                "name": key,
                "color": a["rarity_color"],
                "rank": a["rarity_rank"],
                "count": 0,
            }
        rarity_counts[key]["count"] += 1
    rarities = sorted(rarity_counts.values(), key=lambda r: -r["rank"])
    factions = []
    for key in ("T", "CT"):
        meta = FACTION_META[key]
        factions.append({
            "key": key,
            "label": meta["label"],
            "name": meta["name"],
            "name_en": meta["name_en"],
            "desc": meta["desc"],
            "count": sum(1 for a in agents if a["faction"] == key),
        })

    payload = {
        "meta": {
            "updated": date.today().isoformat(),
            "count": len(agents),
            "t_count": sum(1 for a in agents if a["faction"] == "T"),
            "ct_count": sum(1 for a in agents if a["faction"] == "CT"),
            "source": "ByMykel/CSGO-API (zh-CN agents) + Steam CDN",
        },
        "factions": factions,
        "rarities": rarities,
        "agents": agents,
    }
    DATA_OUT.parent.mkdir(parents=True, exist_ok=True)
    DATA_OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    log("== 写入", DATA_OUT, "%.1f KB ==" % (DATA_OUT.stat().st_size / 1024))
    log("T / CT:", payload["meta"]["t_count"], payload["meta"]["ct_count"], "稀有度:", [(r["name"], r["count"]) for r in rarities])


if __name__ == "__main__":
    sys.exit(main())
