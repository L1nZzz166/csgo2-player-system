# -*- coding: utf-8 -*-
"""CS2 现役地图图池：官方地图图标与雷达俯视图，路径对应前端 /media/maps/ 静态资源。"""
import json
from pathlib import Path

from django.db.models import Count

from apps.core.models import Match

MAPS = [
    {
        "name": "Mirage",
        "label": "Mirage",
        "name_cn": "荒漠迷城",
        "slug": "mirage",
        "icon": "/media/maps/mirage_icon.png",
        "radar": "/media/maps/mirage_radar.png",
        "accent": "#e0a43a",
        "note": "中路控制与 A 点爆弹的经典攻防图。",
    },
    {
        "name": "Inferno",
        "label": "Inferno",
        "name_cn": "炼狱小镇",
        "slug": "inferno",
        "icon": "/media/maps/inferno_icon.png",
        "radar": "/media/maps/inferno_radar.png",
        "accent": "#d95f4b",
        "note": "香蕉道与二楼争夺决定回合节奏。",
    },
    {
        "name": "Nuke",
        "label": "Nuke",
        "name_cn": "核子危机",
        "slug": "nuke",
        "icon": "/media/maps/nuke_icon.png",
        "radar": "/media/maps/nuke_radar.png",
        "accent": "#54c08a",
        "note": "上下双包点，外场与黄房转点速度极快。",
    },
    {
        "name": "Ancient",
        "label": "Ancient",
        "name_cn": "远古遗迹",
        "slug": "ancient",
        "icon": "/media/maps/ancient_icon.png",
        "radar": "/media/maps/ancient_radar.png",
        "accent": "#4fb3a3",
        "note": "遗迹通道狭窄，道具与中路争夺密集。",
    },
    {
        "name": "Anubis",
        "label": "Anubis",
        "name_cn": "阿努比斯",
        "slug": "anubis",
        "icon": "/media/maps/anubis_icon.png",
        "radar": "/media/maps/anubis_radar.png",
        "accent": "#c9a24a",
        "note": "水路与中路双线展开，回防路线多变。",
    },
    {
        "name": "Dust2",
        "label": "Dust II",
        "name_cn": "炙热沙城 II",
        "slug": "dust2",
        "icon": "/media/maps/dust2_icon.png",
        "radar": "/media/maps/dust2_radar.png",
        "accent": "#d4883c",
        "note": "A 大与中门对枪，长枪局节奏鲜明。",
    },
    {
        "name": "Train",
        "label": "Train",
        "name_cn": "列车停放站",
        "slug": "train",
        "icon": "/media/maps/train_icon.png",
        "radar": "/media/maps/train_radar.png",
        "accent": "#6f9fd8",
        "note": "室内外双包点，狙击与二楼协同要求高。",
    },
    {
        "name": "Overpass",
        "label": "Overpass",
        "name_cn": "死亡游乐园",
        "slug": "overpass",
        "icon": "/media/maps/overpass_icon.png",
        "radar": "/media/maps/overpass_radar.png",
        "accent": "#7bbf6a",
        "note": "A 大水与厕所、B 工地转点考验时间管理。",
    },
]

MAP_NAMES = [item["name"] for item in MAPS]


def map_list():
    counts = {
        row["map_name"]: row["count"]
        for row in Match.objects.values("map_name").annotate(count=Count("id"))
    }
    total = sum(counts.values())
    items = []
    for meta in MAPS:
        count = int(counts.get(meta["name"], 0))
        item = dict(meta)
        item["match_count"] = count
        item["ratio"] = round(count / total, 4) if total else 0.0
        items.append(item)
    return {"total": total, "items": items}


UTIL_PATH = Path(__file__).resolve().parent / "data" / "map_utilities.json"
HIGHLIGHT_PATH = Path(__file__).resolve().parent / "data" / "map_highlights.json"
TUTORIAL_PATH = Path(__file__).resolve().parent / "data" / "map_tutorials.json"


def map_utilities():
    """地图点位：8 张现役图 + 每个点位的烟雾 / 闪光 / 燃烧弹 / 手雷。

    每个点位同时带上：
    - highlights：选手操作锦集（选手 / 战队 / 标题 / 要点 / 相对点位坐标的复盘动效轨迹），
      每条另挂 B 站真实实战高光视频 video（bvid / 标题 / UP 主 / 时长 / 页内播放 embed / 原站链接）；
    - tutorials：道具教学视频（B 站 UP 主公开教学，按 type 对应 烟 / 闪 / 火 / 雷 / 综合），
      点击即页内播放；复盘动效与教学均为第三方 / 示意内容，不是赛事录像。
    """
    payload = json.loads(UTIL_PATH.read_text(encoding="utf-8"))
    highlight_payload = json.loads(HIGHLIGHT_PATH.read_text(encoding="utf-8"))
    highlight_maps = highlight_payload.get("maps") or {}
    tutorial_payload = json.loads(TUTORIAL_PATH.read_text(encoding="utf-8")) if TUTORIAL_PATH.exists() else {}
    tutorial_callouts = tutorial_payload.get("callouts") or {}
    source = payload.get("source", "")
    note = payload.get("note", "")
    items = []
    for meta in MAPS:
        extra = (payload.get("maps") or {}).get(meta["slug"]) or {}
        hl_extra = highlight_maps.get(meta["slug"]) or {}
        callouts = []
        for callout in extra.get("callouts") or []:
            enriched = dict(callout)
            enriched["highlights"] = hl_extra.get(callout.get("id")) or []
            enriched["tutorials"] = tutorial_callouts.get(callout.get("id")) or []
            enriched["tutorial_count"] = len(enriched["tutorials"])
            callouts.append(enriched)
        item = dict(meta)
        item["callouts"] = callouts
        item["callout_count"] = len(callouts)
        item["utility_count"] = sum(len(c.get("utilities") or []) for c in callouts)
        item["highlight_count"] = sum(len(c.get("highlights") or []) for c in callouts)
        item["tutorial_count"] = sum(c.get("tutorial_count") or 0 for c in callouts)
        items.append(item)
    return {
        "total": len(items),
        "source": source,
        "note": note,
        "highlight_note": highlight_payload.get("note", ""),
        "video_note": highlight_payload.get("video_note", ""),
        "video_total": highlight_payload.get("video_total", 0),
        "tutorial_note": tutorial_payload.get("note", ""),
        "tutorial_total": tutorial_payload.get("total", 0),
        "items": items,
    }
