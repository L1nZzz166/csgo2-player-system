# -*- coding: utf-8 -*-
"""CS2 武器库数据：读取 data/weapons.json（由 tools/build_weapons.py 生成）。

数据来源：ByMykel/CSGO-API（中文武器名、描述、皮肤、图片）+ GameGrids CS2 武器数值；
使用率为职业赛场公开击杀占比整理的经验值（演示口径）。
"""
import json
from functools import lru_cache
from pathlib import Path

DATA_FILE = Path(__file__).resolve().parent / "data" / "weapons.json"

SORT_CHOICES = ("default", "usage", "price", "price_desc", "damage", "rpm", "magazine", "armor_pen")
RARITY_ORDER = {"违禁": 7, "隐秘级": 6, "保密级": 5, "受限级": 4, "军规级": 3, "工业级": 2, "消费级": 1}


@lru_cache(maxsize=1)
def _dataset():
    with DATA_FILE.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def _summary(weapon):
    return {key: value for key, value in weapon.items() if key != "skins"}


def categories():
    dataset = _dataset()
    total = len(dataset["weapons"])
    items = [{"key": "", "label": "全部", "count": total}]
    items.extend(dict(item) for item in dataset["categories"])
    return items


def _sorted(rows, sort):
    if sort == "price":
        # 匕首不可购买（price=0），价格升序时排在最后
        return sorted(rows, key=lambda w: (w["price"] <= 0, w["price"], -w["usage"]))
    if sort == "price_desc":
        return sorted(rows, key=lambda w: (-w["price"], -w["usage"]))
    if sort == "damage":
        return sorted(rows, key=lambda w: (-w["damage"], -w["usage"]))
    if sort == "rpm":
        return sorted(rows, key=lambda w: (-w["rpm"], -w["usage"]))
    if sort == "magazine":
        return sorted(rows, key=lambda w: (-w["magazine"], -w["usage"]))
    if sort == "armor_pen":
        return sorted(rows, key=lambda w: (-w["armor_pen"], -w["usage"]))
    return sorted(rows, key=lambda w: -w["usage"])


def _usage_top(dataset, limit=6):
    guns = [w for w in dataset["weapons"] if w["category"] != "knife" and w["usage"] > 0]
    top = sorted(guns, key=lambda w: -w["usage"])[:limit]
    return [
        {"slug": w["slug"], "name": w["name"], "usage": w["usage"], "rank": w["usage_rank"]}
        for w in top
    ]


def weapon_list(category="", sort="default", keyword=""):
    dataset = _dataset()
    rows = list(dataset["weapons"])
    if category:
        rows = [w for w in rows if w["category"] == category]
    kw = (keyword or "").strip().lower()
    if kw:
        rows = [
            w
            for w in rows
            if kw in w["name"].lower() or kw in w["name_en"].lower() or kw in w["slug"]
        ]
    rows = _sorted(rows, sort)
    meta = dataset["meta"]
    weapons = dataset["weapons"]
    return {
        "total": len(rows),
        "all_total": len(weapons),
        "gun_total": meta.get("gun_count", sum(1 for w in weapons if w["category"] != "knife")),
        "knife_total": meta.get("knife_count", sum(1 for w in weapons if w["category"] == "knife")),
        "updated": meta.get("updated", ""),
        "usage_note": meta.get("usage_note", ""),
        "price_note": meta.get("price_note", ""),
        "source": meta.get("source", ""),
        "skin_total": meta.get("skin_count", 0),
        "categories": categories(),
        "list": [_summary(w) for w in rows],
        "top_usage": _usage_top(dataset),
    }


def _price_meta(dataset):
    meta = dataset["meta"]
    return {
        "price_note": meta.get("price_note", ""),
        "source": meta.get("source", ""),
        "updated": meta.get("updated", ""),
    }


def weapon_detail(slug):
    dataset = _dataset()
    weapon = next((w for w in dataset["weapons"] if w["slug"] == slug), None)
    if weapon is None:
        return None
    is_knife = weapon["category"] == "knife"
    usage_top = _usage_top(dataset)
    if not is_knife and all(item["slug"] != slug for item in usage_top):
        usage_top.append(
            {"slug": weapon["slug"], "name": weapon["name"], "usage": weapon["usage"], "rank": weapon["usage_rank"]}
        )
    rarities = []
    seen = {}
    for skin in weapon["skins"]:
        name = skin["rarity"]
        if name not in seen:
            seen[name] = {
                "name": name,
                "count": 0,
                "color": skin["rarity_color"],
                "rank": skin["rarity_rank"],
            }
            rarities.append(seen[name])
        seen[name]["count"] += 1
    rarities.sort(key=lambda item: -item["rank"])
    detail = _summary(weapon)
    detail.update(_price_meta(dataset))
    detail["is_knife"] = is_knife
    detail["skins"] = weapon["skins"]
    detail["skin_count"] = len(weapon["skins"])
    detail["rarities"] = rarities
    detail["usage_top"] = usage_top
    detail["usage_total"] = dataset["meta"].get("gun_count", sum(1 for w in dataset["weapons"] if w["category"] != "knife"))
    detail["related"] = [
        _summary(w)
        for w in dataset["weapons"]
        if w["category"] == weapon["category"] and w["slug"] != slug
    ][:4]
    return detail


def weapon_options():
    """自定义橱窗：全部武器（含匕首）与皮肤的精简信息，供前端本地搭配使用。"""
    dataset = _dataset()
    weapons = []
    total_skins = 0
    for weapon in dataset["weapons"]:
        skins = [
            {
                "id": skin["id"],
                "name": skin["name"],
                "pattern": skin["pattern"],
                "image": skin["image"],
                "rarity": skin["rarity"],
                "rarity_color": skin["rarity_color"],
                "rarity_rank": skin["rarity_rank"],
                "price": skin["price"],
            }
            for skin in weapon["skins"]
        ]
        total_skins += len(skins)
        weapons.append({
            "slug": weapon["slug"],
            "name": weapon["name"],
            "name_en": weapon["name_en"],
            "category": weapon["category"],
            "category_label": weapon["category_label"],
            "image": weapon["image"],
            "is_knife": weapon["category"] == "knife",
            "price_min": weapon.get("price_min", 0),
            "price_max": weapon.get("price_max", 0),
            "skin_count": len(skins),
            "skins": skins,
        })
    payload = _price_meta(dataset)
    payload.update({
        "total_weapons": len(weapons),
        "total_skins": total_skins,
        "slots": [
            {
                "key": "primary",
                "label": "主武器",
                "hint": "步枪 / 狙击枪 / 冲锋枪 / 霰弹枪 / 机枪",
                "categories": ["rifle", "sniper", "smg", "shotgun", "machinegun"],
            },
            {
                "key": "secondary",
                "label": "副武器",
                "hint": "手枪",
                "categories": ["pistol"],
            },
            {
                "key": "melee",
                "label": "匕首",
                "hint": "近战武器",
                "categories": ["knife"],
            },
        ],
        "weapons": weapons,
    })
    return payload


def weapon_slugs():
    return [w["slug"] for w in _dataset()["weapons"]]
