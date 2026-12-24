# -*- coding: utf-8 -*-
"""构建 CS2 武器库数据与图片素材。

数据来源：
  * 武器图标、中文名称/描述、皮肤列表与皮肤图片：ByMykel/CSGO-API（GitHub，JSON + Steam CDN 图片）
  * 武器数值（价格、伤害、射速、弹匣、护甲穿透、换弹、移动速度等）：GameGrids CS2 武器数据页
  * 职业赛场使用率：按公开职业赛事武器击杀占比整理的经验值（演示口径，脚本内归一化到 100%）

输出：
  * backend/apps/core/data/weapons.json  —— 后端接口数据
  * frontend/public/media/weapons/icons/*.webp
  * frontend/public/media/weapons/skins/*.webp

用法：
  python tools/build_weapons.py                 # 完整构建（下载 + 转码）
  python tools/build_weapons.py --skip-skins    # 调试：跳过皮肤图片下载
  python tools/build_weapons.py --skip-images   # 只重建 JSON（要求图片已存在）
"""
import argparse
import hashlib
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
DATA_OUT = ROOT / "backend" / "apps" / "core" / "data" / "weapons.json"
MEDIA_DIR = ROOT / "frontend" / "public" / "media" / "weapons"
ICON_DIR = MEDIA_DIR / "icons"
SKIN_DIR = MEDIA_DIR / "skins"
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

CATEGORIES = [
    ("rifle", "步枪"),
    ("sniper", "狙击枪"),
    ("smg", "冲锋枪"),
    ("pistol", "手枪"),
    ("shotgun", "霰弹枪"),
    ("machinegun", "机枪"),
    ("equipment", "装备"),
    ("knife", "匕首"),
]
CATEGORY_LABEL = dict(CATEGORIES)
CATEGORY_ORDER = {key: index for index, (key, _) in enumerate(CATEGORIES)}

# 匕首（近战武器，无购买价格 / 伤害 / 射速等枪械数值）：按人气顺序排列
KNIVES = [
    ("karambit", "爪子刀", "Karambit"),
    ("butterfly-knife", "蝴蝶刀", "Butterfly Knife"),
    ("m9-bayonet", "M9 刺刀", "M9 Bayonet"),
    ("bayonet", "刺刀", "Bayonet"),
    ("stiletto-knife", "短剑", "Stiletto Knife"),
    ("talon-knife", "锯齿爪刀", "Talon Knife"),
    ("skeleton-knife", "骷髅匕首", "Skeleton Knife"),
    ("huntsman-knife", "猎杀者匕首", "Huntsman Knife"),
    ("flip-knife", "折叠刀", "Flip Knife"),
    ("shadow-daggers", "暗影双匕", "Shadow Daggers"),
    ("ursus-knife", "熊刀", "Ursus Knife"),
    ("paracord-knife", "系绳匕首", "Paracord Knife"),
    ("survival-knife", "求生匕首", "Survival Knife"),
    ("nomad-knife", "流浪者匕首", "Nomad Knife"),
    ("navaja-knife", "折刀", "Navaja Knife"),
    ("bowie-knife", "鲍伊猎刀", "Bowie Knife"),
    ("gut-knife", "穿肠刀", "Gut Knife"),
    ("falchion-knife", "弯刀", "Falchion Knife"),
    ("classic-knife", "海豹短刀", "Classic Knife"),
    ("kukri-knife", "廓尔喀刀", "Kukri Knife"),
]

# 皮肤参考估价（演示口径，人民币）：按稀有度 / 刀型 / 皮肤系列推算，确定性伪随机避免每次重建波动
GUN_PRICE_BASE = {"消费级": 6, "工业级": 14, "军规级": 36, "受限级": 95, "保密级": 320, "隐秘级": 1050, "违禁": 6500}
KNIFE_BASE_PRICE = 3200
KNIFE_WEAPON_FACTOR = {
    "karambit": 1.25,
    "butterfly-knife": 1.3,
    "m9-bayonet": 1.2,
    "bayonet": 1.05,
    "stiletto-knife": 1.1,
    "talon-knife": 1.15,
    "skeleton-knife": 1.2,
    "huntsman-knife": 1.0,
    "flip-knife": 1.0,
    "shadow-daggers": 0.8,
    "ursus-knife": 0.95,
    "paracord-knife": 0.85,
    "survival-knife": 0.85,
    "nomad-knife": 0.9,
    "navaja-knife": 0.75,
    "bowie-knife": 0.9,
    "gut-knife": 0.75,
    "falchion-knife": 0.75,
    "classic-knife": 1.0,
    "kukri-knife": 0.85,
}
KNIFE_PATTERN_BOOST = [
    ("红宝石", 3.2),
    ("蓝宝石", 3.0),
    ("黑珍珠", 2.8),
    ("绿宝石", 2.6),
    ("渐变之色", 1.9),
    ("虎牙", 1.8),
    ("表面淬火", 1.7),
    ("伽玛多普勒", 1.6),
    ("多普勒", 1.45),
    ("传说", 1.4),
    ("自动化", 1.3),
    ("致命紫罗兰", 1.2),
    ("屠夫", 1.15),
    ("澄澈之水", 1.05),
]


def _jitter(skin_id):
    digest = hashlib.md5(str(skin_id).encode("utf-8")).hexdigest()
    return 0.86 + (int(digest[:8], 16) % 1000) / 1000.0 * 0.36


def estimate_gun_price(skin):
    rarity = (skin.get("rarity") or {}).get("name", "")
    base = GUN_PRICE_BASE.get(rarity, 20)
    factor = _jitter(skin.get("id"))
    if skin.get("stattrak"):
        factor *= 1.18
    if skin.get("souvenir"):
        factor *= 1.08
    value = base * factor
    if value >= 100:
        return int(round(value / 10.0) * 10)
    return max(3, int(round(value)))


def estimate_knife_price(weapon_slug, skin):
    base = KNIFE_BASE_PRICE * KNIFE_WEAPON_FACTOR.get(weapon_slug, 1.0)
    name = "%s %s" % (skin.get("name") or "", (skin.get("pattern") or {}).get("name") or "")
    boost = 1.0
    for keyword, mul in KNIFE_PATTERN_BOOST:
        if keyword in name:
            boost = mul
            break
    value = base * _jitter(skin.get("id")) * boost
    return int(round(value / 10.0) * 10)

# slug, CSGO-API 中文武器名, 英文名, 分类, 职业赛场使用率（归一化前的相对权重）
WEAPONS = [
    ("ak-47", "AK-47", "AK-47", "rifle", 36.0),
    ("m4a1-s", "M4A1消音版", "M4A1-S", "rifle", 14.5),
    ("m4a4", "M4A4", "M4A4", "rifle", 9.5),
    ("galil-ar", "加利尔AR", "Galil AR", "rifle", 1.4),
    ("famas", "法玛斯", "FAMAS", "rifle", 1.2),
    ("aug", "AUG", "AUG", "rifle", 0.4),
    ("sg-553", "SG 553", "SG 553", "rifle", 0.35),
    ("awp", "AWP", "AWP", "sniper", 13.5),
    ("ssg-08", "SSG 08", "SSG 08", "sniper", 0.7),
    ("scar-20", "SCAR-20", "SCAR-20", "sniper", 0.08),
    ("g3sg1", "G3SG1", "G3SG1", "sniper", 0.05),
    ("mp9", "MP9", "MP9", "smg", 2.0),
    ("mac-10", "MAC-10", "MAC-10", "smg", 1.6),
    ("ump-45", "UMP-45", "UMP-45", "smg", 0.35),
    ("p90", "P90", "P90", "smg", 0.2),
    ("mp7", "MP7", "MP7", "smg", 0.2),
    ("mp5-sd", "MP5-SD", "MP5-SD", "smg", 0.18),
    ("pp-bizon", "PP-野牛", "PP-Bizon", "smg", 0.06),
    ("usp-s", "USP消音版", "USP-S", "pistol", 5.2),
    ("deagle", "沙漠之鹰", "Desert Eagle", "pistol", 3.4),
    ("glock-18", "格洛克18型", "Glock-18", "pistol", 3.2),
    ("tec-9", "Tec-9", "Tec-9", "pistol", 1.0),
    ("five-seven", "FN57", "Five-SeveN", "pistol", 0.8),
    ("p250", "P250", "P250", "pistol", 0.7),
    ("cz75-auto", "CZ75自动型", "CZ75-Auto", "pistol", 0.5),
    ("p2000", "P2000", "P2000", "pistol", 0.4),
    ("dual-berettas", "双持贝瑞塔", "Dual Berettas", "pistol", 0.25),
    ("r8-revolver", "R8左轮手枪", "R8 Revolver", "pistol", 0.2),
    ("nova", "新星", "Nova", "shotgun", 0.09),
    ("xm1014", "XM1014", "XM1014", "shotgun", 0.12),
    ("sawed-off", "截短霰弹枪", "Sawed-Off", "shotgun", 0.08),
    ("mag-7", "MAG-7", "MAG-7", "shotgun", 0.1),
    ("m249", "M249", "M249", "machinegun", 0.03),
    ("negev", "内格夫", "Negev", "machinegun", 0.03),
    ("zeus", "宙斯x27电击枪", "Zeus x27", "equipment", 0.08),
]
WEAPON_BY_SLUG = {row[0]: row for row in WEAPONS}

# 宙斯电击枪没有出现在 GameGrids 的常规枪械页，数值取自游戏内武器参数（一击必杀、单发充能）
ZEUS_STATS = {
    "price": 200,
    "damage": 500,
    "head": 500,
    "headshotMult": 1,
    "rpm": 0,
    "magazine": 1,
    "reserve": 0,
    "armorPen": 100,
    "side": "both",
    "tier": "B",
    "reload": 30.0,
    "move_speed": 220,
    "kill_reward": 0,
}

SIDE_LABEL = {"T": "恐怖分子", "CT": "反恐精英", "both": "双方通用"}
RARITY_RANK = {"违禁": 7, "隐秘级": 6, "保密级": 5, "受限级": 4, "军规级": 3, "工业级": 2, "消费级": 1}
GG_CATS = ["rifle", "sniper", "smg", "pistol", "heavy", "shotgun"]
GG_SLUGS = [row[0] for row in WEAPONS if row[0] != "zeus"]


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
        time.sleep(1.2 * (attempt + 1))
    raise RuntimeError("请求失败 %s: %s" % (url, last))


def fetch_text(url, dest, refresh=False):
    dest = Path(dest)
    if dest.exists() and dest.stat().st_size > 100 and not refresh:
        return dest.read_text(encoding="utf-8", errors="ignore")
    resp = http_get(url)
    dest.write_text(resp.text, encoding="utf-8")
    return resp.text


def fetch_api_json(name, cache_dir, refresh=False):
    dest = cache_dir / name
    if dest.exists() and dest.stat().st_size > 1000 and not refresh:
        return json.loads(dest.read_text(encoding="utf-8"))
    last = None
    for mirror in API_MIRRORS:
        url = mirror.format(name=name)
        try:
            resp = http_get(url, timeout=120)
            dest.write_bytes(resp.content)
            log("下载", name, "from", url.split("/gh/")[0], len(resp.content), "bytes")
            return json.loads(resp.content.decode("utf-8"))
        except Exception as exc:  # noqa: BLE001
            last = exc
            log("镜像失败", url, exc)
    raise RuntimeError("无法下载 %s: %s" % (name, last))


def parse_astro_props(page):
    m = re.search(r'component-export="default"[^>]*props="([^"]*)"', page)
    if not m:
        return None
    return json.loads(htmllib.unescape(m.group(1)))


def unwrap_items(props):
    if not props or not props.get("items"):
        return []
    rows = props["items"][1] if isinstance(props["items"], list) and len(props["items"]) > 1 else props["items"]
    out = []
    for row in rows:
        obj = row[1] if isinstance(row, list) and len(row) > 1 else row
        out.append({k: (v[1] if isinstance(v, list) and len(v) > 1 else v) for k, v in obj.items()})
    return out


def parse_money(value):
    m = re.search(r"[\d.]+", str(value or ""))
    return float(m.group(0)) if m else 0.0


def scrape_gamegrids(cache_dir, refresh=False):
    """返回 {slug: stats dict}。分类页提供价格/弹匣/护甲穿透/伤害等，详情页提供换弹/移速/击杀奖励。"""
    stats = {}
    for cat in GG_CATS:
        url = "https://gamegrids.io/cs2/zh/weapons/category/%s/" % cat
        page = fetch_text(url, cache_dir / ("gg_%s.html" % cat), refresh)
        for item in unwrap_items(parse_astro_props(page)):
            slug = item.get("slug")
            if slug in GG_SLUGS:
                stats[slug] = {
                    "price": int(item.get("price") or 0),
                    "damage": int(item.get("body") or 0),
                    "head": int(item.get("head") or 0),
                    "headshotMult": item.get("headshotMult"),
                    "rpm": int(round(float(item.get("rpm") or 0))),
                    "magazine": int(item.get("magazine") or 0),
                    "armorPen": item.get("armorPen"),
                    "side": item.get("side") or "both",
                    "tier": item.get("tier") or "C",
                    "gg_cat": cat,
                }
    missing = [s for s in GG_SLUGS if s not in stats]
    if missing:
        log("警告：分类页缺少武器", missing)
    for slug in GG_SLUGS:
        page = fetch_text(
            "https://gamegrids.io/cs2/zh/weapons/%s/" % slug,
            cache_dir / ("ggd_%s.html" % slug),
            refresh,
        )
        body = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", page, flags=re.S)
        cards = re.findall(r'<div class="[^"]*geo-card[^"]*">(.*?)</div>\s*</div>', body, re.S)
        kv = {}
        for card in cards:
            text = re.sub(r"<[^>]+>", "|", card)
            text = re.sub(r"\s+", " ", htmllib.unescape(text)).strip(" |")
            parts = [p.strip() for p in text.split("|") if p.strip()]
            if len(parts) >= 2 and len(parts[0]) <= 8 and parts[0] not in kv:
                kv[parts[0]] = parts[1]
        row = stats.setdefault(slug, {})
        row["reload"] = parse_money(kv.get("换弹"))
        row["move_speed"] = int(parse_money(kv.get("移动速度")))
        row["kill_reward"] = int(parse_money(kv.get("击杀奖励")))
        mag = kv.get("弹匣/备弹") or ""
        parts = [p.strip() for p in mag.split("/")]
        if len(parts) == 2 and parts[1].isdigit():
            row["reserve"] = int(parts[1])
        row["reserve"] = row.get("reserve", 0)
    return stats


def normalize_usage(raw):
    total = sum(raw.values())
    scaled = {k: v / total * 100.0 for k, v in raw.items()}
    result = {k: round(v, 1) for k, v in scaled.items()}
    diff = round(100.0 - sum(result.values()), 1)
    top_key = max(result, key=result.get)
    result[top_key] = round(result[top_key] + diff, 1)
    return result


def clean_text(text, limit=200):
    text = re.sub(r"<[^>]+>", "", str(text or ""))
    text = htmllib.unescape(text).replace("\\n", " ").replace("\n", " ")
    text = re.sub(r"\s+", " ", text).strip()
    if limit and len(text) > limit:
        text = text[: limit - 1] + "…"
    return text


def fetch_image(url, dest, max_size, quality=80):
    resp = http_get(url, timeout=45, retries=2)
    im = Image.open(io.BytesIO(resp.content))
    if im.mode != "RGBA":
        im = im.convert("RGBA")
    im.thumbnail(max_size, Image.LANCZOS)
    dest.parent.mkdir(parents=True, exist_ok=True)
    im.save(dest, "WEBP", quality=quality, method=4)
    return dest.stat().st_size


def short_skin_id(skin_id):
    return str(skin_id).replace("skin-", "")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache-dir", default=str(DEFAULT_CACHE))
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--skip-images", action="store_true")
    parser.add_argument("--skip-skins", action="store_true")
    args = parser.parse_args()

    cache_dir = Path(args.cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    ICON_DIR.mkdir(parents=True, exist_ok=True)
    SKIN_DIR.mkdir(parents=True, exist_ok=True)

    log("== 读取 CSGO-API 中文数据 ==")
    base_weapons = fetch_api_json("base_weapons.json", cache_dir, args.refresh)
    skins_raw = fetch_api_json("skins.json", cache_dir, args.refresh)
    # 兼容缓存文件名 zh_base_weapons.json / zh_skins.json
    if not base_weapons:
        raise SystemExit("base_weapons.json 为空")
    base_by_name = {}
    for item in base_weapons:
        base_by_name.setdefault(item["name"], item)

    log("== 抓取 GameGrids 武器数值 ==")
    gg = scrape_gamegrids(cache_dir, args.refresh)

    usage = normalize_usage({row[0]: row[4] for row in WEAPONS})
    usage_sorted = sorted(usage.items(), key=lambda kv: kv[1], reverse=True)
    usage_rank = {slug: idx + 1 for idx, (slug, _) in enumerate(usage_sorted)}

    # 皮肤按中文武器名归档
    skins_by_weapon = {}
    for skin in skins_raw:
        wname = (skin.get("weapon") or {}).get("name")
        skins_by_weapon.setdefault(wname, []).append(skin)

    weapons = []
    tasks = []  # (url, dest, max_size, quality)
    for slug, zh_name, en_name, category, _ in WEAPONS:
        base = base_by_name.get(zh_name)
        if base is None:
            raise SystemExit("CSGO-API 中未找到武器：%s" % zh_name)
        stats = dict(ZEUS_STATS) if slug == "zeus" else dict(gg.get(slug) or {})
        if not stats:
            raise SystemExit("缺少武器数值：%s" % slug)
        icon_rel = "/media/weapons/icons/%s.webp" % slug
        icon_dest = ICON_DIR / ("%s.webp" % slug)
        tasks.append((base["image"], icon_dest, (360, 220), 86, "icon"))

        skins_list = []
        raw_skins = skins_by_weapon.get(zh_name, [])
        raw_skins.sort(key=lambda s: (-RARITY_RANK.get(s["rarity"]["name"], 0), s["name"]))
        for skin in raw_skins:
            sid = short_skin_id(skin["id"])
            rel = "/media/weapons/skins/%s.webp" % sid
            dest = SKIN_DIR / ("%s.webp" % sid)
            if not args.skip_images and not args.skip_skins and (args.refresh or not dest.exists()):
                tasks.append((skin["image"], dest, (360, 270), 80, "skin"))
            src_name = ""
            if skin.get("collections"):
                src_name = skin["collections"][0].get("name") or ""
            elif skin.get("crates"):
                src_name = skin["crates"][0].get("name") or ""
            skins_list.append({
                "id": skin["id"],
                "name": skin["name"],
                "pattern": (skin.get("pattern") or {}).get("name") or "",
                "rarity": skin["rarity"]["name"],
                "rarity_color": skin["rarity"].get("color") or "#8f9bb0",
                "rarity_rank": RARITY_RANK.get(skin["rarity"]["name"], 0),
                "min_float": skin.get("min_float"),
                "max_float": skin.get("max_float"),
                "stattrak": bool(skin.get("stattrak")),
                "souvenir": bool(skin.get("souvenir")),
                "wears": [w.get("name") for w in (skin.get("wears") or [])],
                "source": src_name,
                "description": clean_text(skin.get("description"), 220),
                "image": rel,
                "price": estimate_gun_price(skin),
            })
        raw_skins_count = len(skins_list)
        weapons.append({
            "slug": slug,
            "name": zh_name,
            "name_en": en_name,
            "category": category,
            "category_label": CATEGORY_LABEL[category],
            "side": stats.get("side") or "both",
            "side_label": SIDE_LABEL.get(stats.get("side") or "both", "双方通用"),
            "tier": stats.get("tier") or "C",
            "price": int(stats.get("price") or 0),
            "damage": int(stats.get("damage") or 0),
            "headshot": int(stats.get("head") or 0),
            "headshot_mult": float(stats.get("headshotMult") or 1),
            "rpm": int(stats.get("rpm") or 0),
            "fire_rate": round(float(stats.get("rpm") or 0) / 60.0, 2),
            "magazine": int(stats.get("magazine") or 0),
            "reserve": int(stats.get("reserve") or 0),
            "armor_pen": float(stats.get("armorPen") or 0),
            "reload": float(stats.get("reload") or 0),
            "move_speed": int(stats.get("move_speed") or 0),
            "kill_reward": int(stats.get("kill_reward") or 0),
            "usage": usage[slug],
            "usage_rank": usage_rank[slug],
            "description": clean_text(base.get("description"), 180),
            "image": icon_rel,
            "price_min": min([s["price"] for s in skins_list] or [0]),
            "price_max": max([s["price"] for s in skins_list] or [0]),
            "top_rarity": max(skins_list, key=lambda s: s["rarity_rank"])["rarity"] if skins_list else "",
            "_raw_skins": raw_skins_count,
            "skins": skins_list,
        })

    # 匕首（近战武器）：skins.json 中 weapon.name 为刀名，rarity 统一为隐秘级；无枪械数值
    for slug, zh_name, en_name in KNIVES:
        base = base_by_name.get(zh_name)
        if base is None:
            log("警告：CSGO-API 中未找到匕首", zh_name)
            continue
        icon_rel = "/media/weapons/icons/%s.webp" % slug
        icon_dest = ICON_DIR / ("%s.webp" % slug)
        tasks.append((base["image"], icon_dest, (360, 220), 86, "icon"))
        raw_skins = skins_by_weapon.get(zh_name, [])
        raw_skins.sort(key=lambda s: (-estimate_knife_price(slug, s), s["name"]))
        skins_list = []
        for skin in raw_skins:
            sid = short_skin_id(skin["id"])
            rel = "/media/weapons/skins/%s.webp" % sid
            dest = SKIN_DIR / ("%s.webp" % sid)
            if not args.skip_images and not args.skip_skins and (args.refresh or not dest.exists()):
                tasks.append((skin["image"], dest, (360, 270), 80, "skin"))
            src_name = ""
            if skin.get("collections"):
                src_name = skin["collections"][0].get("name") or ""
            elif skin.get("crates"):
                src_name = skin["crates"][0].get("name") or ""
            skins_list.append({
                "id": skin["id"],
                "name": skin["name"],
                "pattern": (skin.get("pattern") or {}).get("name") or "",
                "rarity": skin["rarity"]["name"],
                "rarity_color": skin["rarity"].get("color") or "#8f9bb0",
                "rarity_rank": RARITY_RANK.get(skin["rarity"]["name"], 0),
                "min_float": skin.get("min_float"),
                "max_float": skin.get("max_float"),
                "stattrak": bool(skin.get("stattrak")),
                "souvenir": bool(skin.get("souvenir")),
                "wears": [w.get("name") for w in (skin.get("wears") or [])],
                "source": src_name,
                "description": clean_text(skin.get("description"), 220),
                "image": rel,
                "price": estimate_knife_price(slug, skin),
            })
        prices = [s["price"] for s in skins_list] or [0]
        weapons.append({
            "slug": slug,
            "name": zh_name,
            "name_en": en_name,
            "category": "knife",
            "category_label": CATEGORY_LABEL["knife"],
            "side": "both",
            "side_label": SIDE_LABEL["both"],
            "tier": "",
            "price": 0,
            "damage": 0,
            "headshot": 0,
            "headshot_mult": 1,
            "rpm": 0,
            "fire_rate": 0,
            "magazine": 0,
            "reserve": 0,
            "armor_pen": 0,
            "reload": 0,
            "move_speed": 0,
            "kill_reward": 0,
            "usage": 0,
            "usage_rank": 0,
            "description": clean_text(base.get("description"), 180),
            "image": icon_rel,
            "price_min": min(prices),
            "price_max": max(prices),
            "top_rarity": "隐秘级" if skins_list else "",
            "_raw_skins": len(skins_list),
            "skins": skins_list,
        })

    log("武器数", len(weapons), "皮肤数", sum(w["_raw_skins"] for w in weapons))

    if not args.skip_images:
        log("== 下载并转码图片：", len(tasks), "张 ==")
        done = 0
        failed = []
        t0 = time.time()

        def work(task):
            url, dest, max_size, quality, kind = task
            if dest.exists() and dest.stat().st_size > 500 and not args.refresh:
                return kind, dest.name, 0, None
            try:
                size = fetch_image(url, dest, max_size, quality)
                return kind, dest.name, size, None
            except Exception as exc:  # noqa: BLE001
                return kind, dest.name, 0, str(exc)

        with ThreadPoolExecutor(max_workers=12) as pool:
            futures = [pool.submit(work, task) for task in tasks]
            for fut in as_completed(futures):
                kind, name, size, err = fut.result()
                done += 1
                if err:
                    failed.append((kind, name, err))
                if done % 100 == 0 or done == len(tasks):
                    log("  进度 %d/%d 用时 %.0fs 失败 %d" % (done, len(tasks), time.time() - t0, len(failed)))
        if failed:
            log("失败图片数", len(failed), failed[:8])
        # 皮肤图片缺失的条目从数据里剔除，保证前端不出现裂图
        for weapon in weapons:
            before = len(weapon["skins"])
            weapon["skins"] = [
                s for s in weapon["skins"]
                if (SKIN_DIR / (short_skin_id(s["id"]) + ".webp")).exists()
            ]
            dropped = before - len(weapon["skins"])
            if dropped:
                log("  %s 剔除缺图皮肤 %d 款" % (weapon["slug"], dropped))

    for weapon in weapons:
        weapon.pop("_raw_skins", None)
        weapon["skin_count"] = len(weapon["skins"])

    payload = {
        "meta": {
            "updated": date.today().isoformat(),
            "weapon_count": len(weapons),
            "gun_count": sum(1 for w in weapons if w["category"] != "knife"),
            "knife_count": sum(1 for w in weapons if w["category"] == "knife"),
            "skin_count": sum(w["skin_count"] for w in weapons),
            "source": "ByMykel/CSGO-API (zh-CN) + GameGrids CS2 武器数值（匕首无枪械数值） + Steam CDN 图片",
            "usage_note": "使用率为职业赛场公开击杀占比整理的经验值（演示口径）；匕首为近战武器，不参与枪械使用率排名。",
            "price_note": "皮肤参考估价为按稀有度 / 类别 / 皮肤系列推算的演示口径（单位人民币，非实时市场价）。",
        },
        "categories": [
            {"key": key, "label": label, "count": sum(1 for w in weapons if w["category"] == key)}
            for key, label in CATEGORIES
        ],
        "weapons": weapons,
    }
    DATA_OUT.parent.mkdir(parents=True, exist_ok=True)
    DATA_OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    log("== 写入", DATA_OUT, "%.1f KB ==" % (DATA_OUT.stat().st_size / 1024))
    log("Top 使用率:", [(w["name"], w["usage"]) for w in sorted(weapons, key=lambda x: -x["usage"])[:6]])


if __name__ == "__main__":
    sys.exit(main())
