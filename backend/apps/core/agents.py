# -*- coding: utf-8 -*-
"""CS2 探员（Agents）数据：读取 data/agents.json（由 tools/build_agents.py 生成）。

数据来源：ByMykel/CSGO-API zh-CN agents.json（名称、中文描述、稀有度、阵营、组织、收藏品、头像）。
探员按阵营分为 T（恐怖分子，34 位）与 CT（反恐精英，29 位）。
"""
import json
from functools import lru_cache
from pathlib import Path

DATA_FILE = Path(__file__).resolve().parent / "data" / "agents.json"

FACTION_CHOICES = ("T", "CT")
RARITY_CHOICES = ("大师", "非凡", "卓越", "高级")
SORT_CHOICES = ("default", "rarity", "name", "faction")


@lru_cache(maxsize=1)
def _dataset():
    with DATA_FILE.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def _summary(agent):
    return {key: value for key, value in agent.items() if key != "description"}


def factions():
    dataset = _dataset()
    items = [{"key": "", "label": "全部", "count": len(dataset["agents"])}]
    items.extend(dict(item) for item in dataset["factions"])
    return items


def list_agents(faction="", rarity="", keyword="", sort="default"):
    dataset = _dataset()
    rows = list(dataset["agents"])
    if faction:
        rows = [a for a in rows if a["faction"] == faction]
    if rarity:
        rows = [a for a in rows if a["rarity"] == rarity]
    kw = (keyword or "").strip().lower()
    if kw:
        rows = [
            a
            for a in rows
            if kw in a["name"].lower()
            or kw in a["name_en"].lower()
            or kw in a["group"].lower()
            or kw in a["group_en"].lower()
            or kw in a["slug"]
        ]
    if sort == "name":
        rows = sorted(rows, key=lambda a: (a["name"], a["name_en"]))
    elif sort == "faction":
        rows = sorted(rows, key=lambda a: (0 if a["faction"] == "T" else 1, -a["rarity_rank"], a["id"]))
    elif sort == "rarity":
        rows = sorted(rows, key=lambda a: (-a["rarity_rank"], a["faction"], a["id"]))
    # default 保持数据文件顺序：稀有度从高到低，再按阵营与编号
    meta = dataset["meta"]
    return {
        "total": len(rows),
        "all_total": len(dataset["agents"]),
        "updated": meta.get("updated", ""),
        "source": meta.get("source", ""),
        "t_count": meta.get("t_count", 0),
        "ct_count": meta.get("ct_count", 0),
        "factions": factions(),
        "rarities": [dict(item) for item in dataset["rarities"]],
        "list": [_summary(a) for a in rows],
    }


def get_agent(slug):
    dataset = _dataset()
    agent = next((a for a in dataset["agents"] if a["slug"] == slug), None)
    if agent is None:
        return None
    info = next((dict(f) for f in dataset["factions"] if f["key"] == agent["faction"]), {})
    pool = [a for a in dataset["agents"] if a["faction"] == agent["faction"] and a["slug"] != slug]
    pool.sort(key=lambda a: (0 if a["rarity"] == agent["rarity"] else 1, -a["rarity_rank"], a["id"]))
    # 优先展示同阵营不同组织的探员，避免整屏都是同一角色的换色款
    picked = []
    seen_groups = set()
    for candidate in pool:
        if candidate["group"] not in seen_groups:
            picked.append(candidate)
            seen_groups.add(candidate["group"])
        if len(picked) >= 6:
            break
    for candidate in pool:
        if len(picked) >= 6:
            break
        if candidate not in picked:
            picked.append(candidate)
    detail = dict(agent)
    detail["faction_info"] = info
    detail["related"] = [_summary(a) for a in picked]
    detail["total"] = len(dataset["agents"])
    return detail
