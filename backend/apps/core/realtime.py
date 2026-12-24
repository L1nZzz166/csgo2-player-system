# -*- coding: utf-8 -*-
"""直播数据中心：直播场次 + 社区动态 + 演示热度曲线 + 数据链路快照。

- 直播场次 / 今日赛程：来自真实赛程快照，按当前时间自动推进 未开始 → 进行中 → 已结束；
- 社区动态：来自已落库的帖子、评论、点赞；
- 热度曲线 / 赛区分布 / 地图峰值：按当前直播场次与时间生成的演示口径（结构与
  streaming/producer.py 的 viewer_tick 事件一致，数值随 5 秒采样平滑变化）；
- 数据链路：读取 data/realtime_snapshot.json，为 VMware 三节点集群最近一次实测结果。
"""

import hashlib
import json
import math
from datetime import datetime, timedelta
from datetime import timezone as dt_timezone
from pathlib import Path

from django.utils import timezone

from apps.core.maps import MAPS
from apps.core.models import (
    CommunityComment,
    CommunityLike,
    CommunityPost,
    Event,
    Match,
    MatchStat,
    Player,
    Team,
    Transfer,
)
from apps.core.schedule import schedule_payload

SNAPSHOT_PATH = Path(__file__).resolve().parent / "data" / "realtime_snapshot.json"

REFRESH_MS = 5000
BUCKET_SECONDS = 5
POINTS = 12

WEEKDAYS = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]

REGION_SHARES = [
    ("EU", "欧洲", 0.44),
    ("AM", "美洲", 0.26),
    ("AS", "亚洲", 0.30),
]

# 地图热度权重（按 5 分钟窗口峰值观众的相对份额，映射 8 张现役图）
MAP_WEIGHTS = [
    ("Anubis", 0.17),
    ("Inferno", 0.15),
    ("Overpass", 0.14),
    ("Mirage", 0.13),
    ("Dust2", 0.12),
    ("Train", 0.10),
    ("Nuke", 0.10),
    ("Ancient", 0.09),
]
MAP_LOOKUP = {item["name"]: item for item in MAPS}


def _unit(text):
    return int(hashlib.md5(text.encode("utf-8")).hexdigest()[:8], 16) / 0xFFFFFFFF


def _jitter(text):
    """确定性抖动 [-1, 1]，同一时间桶内可复现。"""
    return _unit(text) * 2 - 1


def _iso(dt):
    return timezone.localtime(dt).replace(microsecond=0).isoformat()


def load_snapshot():
    """读取集群实测快照；文件缺失时返回最小可用结构。"""
    try:
        data = json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    data.setdefault("collected_at", "")
    data.setdefault("source", "本地演示数据")
    data.setdefault(
        "note", "未找到集群快照文件 apps/core/data/realtime_snapshot.json，数据链路仅展示实时生成部分。"
    )
    data.setdefault("hosts", [])
    data.setdefault("layers", [])
    data.setdefault("stream_queries", [])
    data.setdefault("ads_tables", [])
    data.setdefault(
        "run",
        {"duration_seconds": 0, "trigger_seconds": 10, "batches": 0, "status": "UNKNOWN"},
    )
    return data


def _ago(dt, now):
    seconds = int((now - dt).total_seconds())
    if seconds < 0:
        return _countdown(dt, now)
    if seconds < 60:
        return "刚刚"
    if seconds < 3600:
        return "%d 分钟前" % (seconds // 60)
    if seconds < 86400:
        return "%d 小时前" % (seconds // 3600)
    return "%d 天前" % (seconds // 86400)


def _countdown(dt, now):
    seconds = int((dt - now).total_seconds())
    if seconds <= 0:
        return "即将开始"
    if seconds < 60:
        return "%d 秒后开赛" % max(seconds, 1)
    if seconds < 3600:
        return "%d 分钟后开赛" % (seconds // 60)
    if seconds < 86400:
        return "%d 小时 %d 分钟后" % (seconds // 3600, (seconds % 3600) // 60)
    return "%d 天后" % (seconds // 86400)


def _since_start(dt, now):
    seconds = int((now - dt).total_seconds())
    if seconds < 60:
        return "刚刚开赛"
    if seconds < 3600:
        return "已开赛 %d 分钟" % (seconds // 60)
    return "已开赛 %d 小时 %d 分钟" % (seconds // 3600, (seconds % 3600) // 60)


def _pulse(now, focus_rows, mode):
    """生成最近 12 个 5 秒采样点的演示热度；mode: live / warm / idle。"""
    bucket = int(now.timestamp() // BUCKET_SECONDS)
    base = 0.0
    for row in focus_rows:
        base += 52000 + _unit("viewers-%s-%s" % (row["id"], row["start_time"][:10])) * 68000
    scale = {"live": 1.0, "warm": 0.28, "idle": 0.0}[mode]

    points = []
    for offset in range(POINTS - 1, -1, -1):
        b = bucket - offset
        seconds = b * BUCKET_SECONDS
        wave = (
            1
            + 0.12 * math.sin(seconds / 53.0)
            + 0.05 * math.sin(seconds / 17.0 + 1.1)
            + 0.035 * _jitter("wave-%d" % b)
        )
        ev = 6.4 * (1 + 0.15 * math.sin(seconds / 31.0 + 0.6) + 0.07 * _jitter("ev-%d" % b))
        viewers = int(base * scale * wave // 10 * 10) if scale else 0
        events = round(ev * (0.3 + 0.7 * scale), 1) if scale else 0.0
        moment = timezone.localtime(datetime.fromtimestamp(seconds, tz=dt_timezone.utc))
        points.append({"t": moment.strftime("%H:%M:%S"), "viewers": max(0, viewers), "events": events})

    current_viewers = points[-1]["viewers"]
    current_events = points[-1]["events"]
    minute_events = int(round(sum(point["events"] for point in points) * BUCKET_SECONDS))

    regions = []
    for region, label, share in REGION_SHARES:
        weight = share + 0.035 * _jitter("region-%s-%d" % (region, bucket))
        events = int(round(minute_events * weight)) if minute_events else 0
        avg = int(current_viewers * weight * 0.62 // 100 * 100) if current_viewers else 0
        regions.append(
            {
                "region": region,
                "label": label,
                "share": round(weight * 100, 1),
                "events": events,
                "avg_viewers": avg,
            }
        )

    top_weight = max(weight for _name, weight in MAP_WEIGHTS)
    maps = []
    for name, weight in MAP_WEIGHTS:
        w = weight * (1 + 0.08 * _jitter("map-%s-%d" % (name, bucket)))
        peak = (
            int(current_viewers * (w / top_weight) * 0.92 * (1 + 0.04 * _jitter("peak-%s-%d" % (name, bucket))) // 100 * 100)
            if current_viewers
            else 0
        )
        events = int(round(current_events * 300 * w * 1.1)) if current_viewers else 0
        meta = MAP_LOOKUP.get(name) or {}
        maps.append(
            {
                "slug": meta.get("slug", name.lower()),
                "name": name,
                "label": meta.get("label", name),
                "name_cn": meta.get("name_cn", ""),
                "icon": meta.get("icon", ""),
                "accent": meta.get("accent", "#00d4c8"),
                "peak_viewers": max(0, peak),
                "events": events,
            }
        )
    maps.sort(key=lambda row: -row["peak_viewers"])

    if mode == "live":
        note = "热度曲线按当前直播场次每 5 秒采样生成（演示口径），事件结构与集群 streaming/producer.py 的 viewer_tick 一致；窗口聚合口径见下方数据链路。"
    elif mode == "warm":
        note = "当前没有直播中的比赛，展示最近一场的赛前 / 回放热度（演示口径，按 28% 强度估算）。"
    else:
        note = "当前没有直播或临近开赛的比赛，热度暂歇。"

    return {
        "mode": mode,
        "viewers_total": current_viewers,
        "events_per_sec": current_events,
        "events_per_minute": minute_events,
        "window_seconds": POINTS * BUCKET_SECONDS,
        "bucket_seconds": BUCKET_SECONDS,
        "points": points,
        "regions": regions,
        "maps": maps,
        "note": note,
    }


def _db_row(match):
    """把演示库里的 Match 归一化成与真实赛程行相同的结构（带 source 标记）。"""
    return {
        "id": match.id,
        "source": "demo",
        "source_label": "演示联赛",
        "detail_id": match.id,
        "event_name": match.event.name if match.event_id else "CS2 演示联赛",
        "team1": {
            "id": match.team1_id,
            "name": match.team1.name,
            "short_name": match.team1.short_name,
            "logo_url": match.team1.logo_url,
        },
        "team2": {
            "id": match.team2_id,
            "name": match.team2.name,
            "short_name": match.team2.short_name,
            "logo_url": match.team2.logo_url,
        },
        "start_time": _iso(match.start_time),
        "format_label": match.get_format_display().upper(),
        "map_name": match.map_name or "",
        "score1": match.score1,
        "score2": match.score2,
        "status": match.status,
        "status_label": match.get_status_display(),
    }


def _real_row(row):
    item = dict(row)
    item["source"] = "real"
    item["source_label"] = "真实赛程"
    item["detail_id"] = row["id"]
    return item


def _feed(now, live_rows, upcoming_rows, finished_rows, pulse):
    items = []
    for post in CommunityPost.objects.order_by("-created_at", "-id")[:5]:
        items.append(
            {
                "id": "post-%d" % post.id,
                "kind": "community",
                "text": "%s 发布了帖子《%s》" % (post.author, post.title),
                "time": _iso(post.created_at),
                "when": _ago(post.created_at, now),
                "to": "/pages/community/community",
            }
        )
    for comment in CommunityComment.objects.select_related("post").order_by("-created_at", "-id")[:3]:
        items.append(
            {
                "id": "comment-%d" % comment.id,
                "kind": "comment",
                "text": "%s 评论了《%s》：%s" % (comment.author, comment.post.title[:18], comment.text[:36]),
                "time": _iso(comment.created_at),
                "when": _ago(comment.created_at, now),
                "to": "/pages/community/community",
            }
        )
    for row in live_rows:
        label = "%s %d:%d %s" % (
            row["team1"]["short_name"],
            row["score1"],
            row["score2"],
            row["team2"]["short_name"],
        )
        items.append(
            {
                "id": "live-%s-%s" % (row["source"], row["id"]),
                "kind": "match",
                "tag": row["source_label"],
                "text": "%s 正在直播 · %s%s" % (
                    label,
                    row["event_name"] or "CS2 赛事",
                    (" · " + row["map_name"]) if row.get("map_name") else "",
                ),
                "time": row["start_time"],
                "when": _since_start(datetime.fromisoformat(row["start_time"]), now),
                "to": "/pages/detail/detail?id=%s" % (row.get("detail_id") or row["id"]),
            }
        )
    for row in upcoming_rows[:2]:
        items.append(
            {
                "id": "upcoming-%s-%s" % (row["source"], row["id"]),
                "kind": "upcoming",
                "tag": row["source_label"],
                "text": "%s vs %s · %s 开赛（%s）" % (
                    row["team1"]["short_name"],
                    row["team2"]["short_name"],
                    row["start_time"][11:16],
                    row["format_label"],
                ),
                "time": _iso(now),
                "when": _countdown(datetime.fromisoformat(row["start_time"]), now),
                "to": "/pages/detail/detail?id=%s" % (row.get("detail_id") or row["id"]),
            }
        )
    for row in finished_rows[:2]:
        items.append(
            {
                "id": "result-%s-%s" % (row["source"], row["id"]),
                "kind": "result",
                "tag": row["source_label"],
                "text": "%s %d:%d %s 已结束 · %s" % (
                    row["team1"]["short_name"],
                    row["score1"],
                    row["score2"],
                    row["team2"]["short_name"],
                    row["event_name"] or "CS2 赛事",
                ),
                "time": row["start_time"],
                "when": _ago(datetime.fromisoformat(row["start_time"]), now),
                "to": "/pages/detail/detail?id=%s" % (row.get("detail_id") or row["id"]),
            }
        )
    if pulse["mode"] != "idle":
        items.append(
            {
                "id": "pulse-%d" % int(now.timestamp() // BUCKET_SECONDS),
                "kind": "pulse",
                "text": "实时热度 %s 人 · 事件速率 %.1f 条/秒（演示口径）"
                % ("{:,}".format(pulse["viewers_total"]), pulse["events_per_sec"]),
                "time": _iso(now),
                "when": "刚刚",
                "to": "",
            }
        )
    items.sort(key=lambda item: item["time"], reverse=True)
    return items[:12]


def live_center(now=None):
    now = now or timezone.now()
    local_now = timezone.localtime(now)
    payload = schedule_payload(now)
    real_rows = [_real_row(row) for row in payload["list"]]
    today_key = local_now.strftime("%Y-%m-%d")
    today_local = local_now.date()

    real_live = [row for row in real_rows if row["status"] == "live"]
    real_upcoming = [row for row in real_rows if row["status"] == "upcoming"]
    real_today = [row for row in real_rows if row["start_time"][:10] == today_key]

    base = Match.objects.select_related("event", "team1", "team2")
    demo_live = [_db_row(m) for m in base.filter(status="live").order_by("-start_time", "-id")[:6]]
    demo_upcoming = [
        _db_row(m)
        for m in base.filter(status="upcoming", start_time__gte=now).order_by("start_time", "id")[:6]
    ]
    demo_finished = [
        _db_row(m)
        for m in base.filter(
            status="finished", start_time__gte=now - timedelta(hours=3)
        ).order_by("-start_time", "-id")[:4]
    ]

    # 直播场次：真实赛程在前，演示联赛直播在后
    live_rows = real_live + demo_live
    upcoming_all = sorted(
        real_upcoming + demo_upcoming,
        key=lambda row: row["start_time"],
    )
    upcoming_rows = upcoming_all[:3]
    finished_rows = demo_finished + [
        row for row in real_rows if row["status"] == "finished" and row["start_time"][:10] == today_key
    ]
    finished_rows.sort(key=lambda row: row["start_time"], reverse=True)

    warm_row = None
    if not live_rows:
        soon = [
            row
            for row in upcoming_all
            if datetime.fromisoformat(row["start_time"]) <= now + timedelta(hours=6)
        ]
        if soon:
            warm_row = soon[0]
        else:
            recent = [
                row
                for row in finished_rows
                if datetime.fromisoformat(row["start_time"]) >= now - timedelta(hours=4)
            ]
            if recent:
                warm_row = recent[0]

    if live_rows:
        mode = "live"
        focus_rows = live_rows
    elif warm_row is not None:
        mode = "warm"
        focus_rows = [warm_row]
    else:
        mode = "idle"
        focus_rows = []

    pulse = _pulse(now, focus_rows, mode)
    feed = _feed(now, live_rows, upcoming_rows, finished_rows, pulse)

    demo_today = base.filter(start_time__date=today_local)
    today_real = {
        "total": len(real_today),
        "live": sum(1 for row in real_today if row["status"] == "live"),
        "upcoming": sum(1 for row in real_today if row["status"] == "upcoming"),
        "finished": sum(1 for row in real_today if row["status"] == "finished"),
    }
    today_demo = {
        "total": demo_today.count(),
        "live": demo_today.filter(status="live").count(),
        "upcoming": demo_today.filter(status="upcoming").count(),
        "finished": demo_today.filter(status="finished").count(),
    }

    community = {
        "posts": CommunityPost.objects.count(),
        "comments": CommunityComment.objects.count(),
        "likes": CommunityLike.objects.count(),
        "today_posts": CommunityPost.objects.filter(created_at__date=today_local).count(),
        "today_comments": CommunityComment.objects.filter(created_at__date=today_local).count(),
    }

    db = {
        "teams": Team.objects.count(),
        "players": Player.objects.count(),
        "active_players": Player.objects.filter(status="active").count(),
        "benched_players": Player.objects.filter(status="benched").count(),
        "matches": Match.objects.count(),
        "finished_matches": Match.objects.filter(status="finished").count(),
        "stats": MatchStat.objects.count(),
        "events": Event.objects.count(),
        "transfers": Transfer.objects.count(),
    }

    snapshot = load_snapshot()

    return {
        "generated_at": _iso(now),
        "refresh_ms": REFRESH_MS,
        "clock": {
            "date": today_key,
            "time": local_now.strftime("%H:%M:%S"),
            "weekday": WEEKDAYS[local_now.weekday()],
        },
        "live": {
            "count": len(live_rows),
            "matches": live_rows,
            "real_live_count": len(real_live),
            "demo_live_count": len(demo_live),
            "today": {
                "date": today_key,
                "total": today_real["total"] + today_demo["total"],
                "live": today_real["live"] + today_demo["live"],
                "upcoming": today_real["upcoming"] + today_demo["upcoming"],
                "finished": today_real["finished"] + today_demo["finished"],
                "real_total": today_real["total"],
                "demo_total": today_demo["total"],
            },
        },
        "next": upcoming_rows,
        "pulse": pulse,
        "feed": feed,
        "community": community,
        "db": db,
        "pipeline": snapshot,
    }
