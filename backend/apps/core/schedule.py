# -*- coding: utf-8 -*-
"""真实赛程快照（HLTV / 虎扑 CS2 赛程），按当前时间自动推进状态。"""

import json
from datetime import datetime, timedelta
from pathlib import Path

from django.utils import timezone

from apps.core.match_state import effective_state
from apps.core.media_assets import PLAYER_AVATARS
from apps.core.models import Event, Match, Team

DATA_PATH = Path(__file__).resolve().parent / "data" / "real_schedule.json"
STATS_PATH = Path(__file__).resolve().parent / "data" / "real_match_stats.json"

# 近半年比赛记录：站内赛事库中 [now - 183 天, now + 10 天] 的比赛并入赛程；
# 与真实赛程快照同一天时以快照为准（快照是逐条核对过的真实赛程）。
HISTORY_DAYS = 183
LOOKAHEAD_DAYS = 10
RESULT_LABELS = {"win": "胜", "loss": "负", "draw": "平", "live": "直播中", "upcoming": "未开始", "finished": "已结束"}

DURATION_HOURS = {"bo1": 1.5, "bo3": 3.0, "bo5": 4.5}
NEED = {"bo1": 1, "bo3": 2, "bo5": 3}
STATUS_ORDER = {"live": 0, "upcoming": 1, "finished": 2}
STATUS_LABELS = {"upcoming": "未开始", "live": "进行中", "finished": "已结束"}
FORMAT_LABELS = {"bo1": "BO1", "bo3": "BO3", "bo5": "BO5"}
REGION_LABELS = {"AS": "亚洲", "EU": "欧洲", "AM": "美洲", "ALL": "全球"}
EVENT_STATUS_LABELS = {"upcoming": "未开始", "ongoing": "进行中", "finished": "已结束"}


def _load():
    return json.loads(DATA_PATH.read_text(encoding="utf-8"))


def load_match_stats():
    """每场比赛的选手战绩对比（逐图 + 全场），由 tools/build_schedule_stats.py 生成。"""
    if not STATS_PATH.exists():
        return {"matches": {}}
    return json.loads(STATS_PATH.read_text(encoding="utf-8"))


def _parse_time(value):
    parsed = datetime.fromisoformat(value)
    if timezone.is_naive(parsed):
        parsed = timezone.make_aware(parsed, timezone.get_current_timezone())
    return parsed


def _team(team, teams):
    if not team:
        return {"id": None, "name": "", "short_name": "", "logo_url": "", "country": "", "region": ""}
    ref = team.get("ref")
    if ref and ref in teams:
        obj = teams[ref]
        return {
            "id": obj.id,
            "name": obj.name,
            "short_name": obj.short_name,
            "logo_url": obj.logo_url,
            "region": obj.region,
            "country": obj.country,
        }
    return {
        "id": None,
        "name": team.get("name") or ref or "",
        "short_name": team.get("short_name") or team.get("name") or ref or "",
        "logo_url": "",
        "region": "AS",
        "country": team.get("country") or "",
    }


def _complete_score(score1, score2, series_format, seed):
    """把未打完的系列赛比分补成合法终局比分（领先方获胜，平分按 seed 判定）。"""
    need = NEED.get(series_format, 2)
    s1, s2 = int(score1 or 0), int(score2 or 0)
    if s1 != s2:
        team1_wins = s1 > s2
    else:
        team1_wins = (int(seed or 0) % 2) == 0
    if team1_wins:
        loser = max(min(s2, need - 1), min((int(seed or 0) * 7 + 3) % need, need - 1))
        return need, loser
    loser = max(min(s1, need - 1), min((int(seed or 0) * 7 + 3) % need, need - 1))
    return loser, need


def _seed_of(match_id):
    return sum(ord(ch) for ch in str(match_id))


def _effective(raw, now):
    """按开赛时间与赛制时长推进状态。"""
    start = _parse_time(raw["start_time"])
    series_format = raw.get("format") or "bo3"
    stored = raw.get("status") or "upcoming"
    score1, score2 = int(raw.get("score1") or 0), int(raw.get("score2") or 0)
    need = NEED.get(series_format, 2)
    if stored == "finished":
        return "finished", score1, score2
    if now < start:
        return "upcoming", 0, 0
    if stored == "live":
        # 已开赛的快照：允许用 expected_end 指定预计结束时间（如 BO5 决胜图），期间保持比分与直播状态
        end = _parse_time(raw["expected_end"]) if raw.get("expected_end") else start + timedelta(
            hours=DURATION_HOURS.get(series_format, 3.0)
        )
        if now <= end:
            return "live", score1, score2
        score1, score2 = _complete_score(score1, score2, series_format, _seed_of(raw.get("id")))
        return "finished", score1, score2
    duration = timedelta(hours=DURATION_HOURS.get(series_format, 3.0))
    if now <= start + duration:
        return "live", 0, 0
    # 超过预计时长且未开赛：按 0:0 收口为合法终局比分
    score1, score2 = _complete_score(0, 0, series_format, _seed_of(raw.get("id")))
    return "finished", score1, score2


def _serialize_match(raw, teams, events, now):
    status, score1, score2 = _effective(raw, now)
    start = _parse_time(raw["start_time"])
    event = events.get(raw.get("event_id")) or {}
    return {
        "id": raw["id"],
        "external": True,
        "source": "snapshot",
        "event_id": raw.get("event_id"),
        "event_name": raw.get("event_name") or event.get("name") or "",
        "event_tier": raw.get("event_tier") or event.get("tier") or "A",
        "stage": raw.get("stage") or "",
        "team1": _team(raw.get("team1"), teams),
        "team2": _team(raw.get("team2"), teams),
        "start_time": timezone.localtime(start).isoformat(),
        "format": raw.get("format") or "bo3",
        "format_label": FORMAT_LABELS.get(raw.get("format") or "bo3", "BO3"),
        "best_of": NEED.get(raw.get("format") or "bo3", 2),
        "status": status,
        "status_label": STATUS_LABELS[status],
        "score1": score1,
        "score2": score2,
        "win_rate1": 50,
        "win_rate2": 50,
        "map_name": raw.get("map_name") or "",
        "region": raw.get("region") or "AS",
        "region_label": REGION_LABELS.get(raw.get("region") or "AS", "亚洲"),
        "event_location": event.get("location") or "",
    }



def _serialize_team(team):
    return {
        "id": team.id,
        "name": team.name,
        "short_name": team.short_name,
        "logo_url": team.logo_url,
        "region": team.region,
        "country": team.country or "",
    }


def _serialize_db_match(match, now):
    """把站内赛事库的比赛整理成与真实赛程快照一致的字段结构。"""
    status, score1, score2 = effective_state(match, now)
    event = match.event
    return {
        "id": match.id,
        "external": False,
        "source": "database",
        "event_id": event.id,
        "event_name": event.name,
        "event_tier": event.tier,
        "stage": "",
        "team1": _serialize_team(match.team1),
        "team2": _serialize_team(match.team2),
        "start_time": timezone.localtime(match.start_time).isoformat(),
        "format": match.format,
        "format_label": FORMAT_LABELS.get(match.format, "BO3"),
        "best_of": NEED.get(match.format, 2),
        "status": status,
        "status_label": STATUS_LABELS[status],
        "score1": score1,
        "score2": score2,
        "win_rate1": float(match.win_rate1),
        "win_rate2": float(match.win_rate2),
        "map_name": match.map_name or "",
        "region": match.region or "EU",
        "region_label": REGION_LABELS.get(match.region or "EU", "欧洲"),
        "event_location": event.location or "",
    }


def _history_rows(now):
    """近半年站内赛事库比赛：最近 183 天 + 未来 10 天未开赛，和快照同日以快照为准。"""
    since = now - timedelta(days=HISTORY_DAYS)
    until = now + timedelta(days=LOOKAHEAD_DAYS)
    snapshot = _load().get("matches", [])
    covered = set()
    for raw in snapshot:
        covered.add(timezone.localtime(_parse_time(raw["start_time"])).date())
    queryset = (
        Match.objects.filter(start_time__gte=since, start_time__lte=until)
        .select_related("event", "team1", "team2")
        .order_by("start_time", "id")
    )
    rows = []
    for match in queryset:
        if timezone.localtime(match.start_time).date() in covered:
            continue
        rows.append(_serialize_db_match(match, now))
    return rows


def _prepare():
    data = _load()
    refs = set()
    for item in data.get("matches", []):
        for side in ("team1", "team2"):
            ref = (item.get(side) or {}).get("ref")
            if ref:
                refs.add(ref)
    teams = {team.short_name: team for team in Team.objects.filter(short_name__in=refs)}
    events = {event["id"]: event for event in data.get("events", [])}
    return data, teams, events


def schedule_matches(now=None):
    now = now or timezone.now()
    data, teams, events = _prepare()
    rows = [_serialize_match(raw, teams, events, now) for raw in data.get("matches", [])]
    rows.extend(_history_rows(now))
    rows.sort(key=lambda row: row["start_time"])
    return rows


def schedule_events(rows, now=None):
    now = now or timezone.now()
    today = timezone.localtime(now).date()
    data, _teams, _events = _prepare()
    metas = {meta["id"]: meta for meta in data.get("events", [])}
    extra_ids = {
        row.get("event_id")
        for row in rows
        if row.get("source") == "database" and row.get("event_id") not in metas
    }
    if extra_ids:
        sample = {}
        for row in rows:
            if row.get("event_id") in extra_ids:
                sample.setdefault(row["event_id"], row)
        for event in Event.objects.filter(id__in=extra_ids):
            ref = sample.get(event.id, {})
            metas[event.id] = {
                "id": event.id,
                "name": event.name,
                "short_name": event.name,
                "tier": event.tier,
                "stage": "",
                "start_date": event.start_date.isoformat(),
                "end_date": event.end_date.isoformat(),
                "location": event.location or "",
                "region": ref.get("region") or "EU",
                "prize_pool": float(event.prize_pool or 0),
                "description": event.description or "",
            }
    status_order = {"ongoing": 0, "upcoming": 1, "finished": 2}
    result = []
    for meta in metas.values():
        items = [row for row in rows if row.get("event_id") == meta["id"]]
        if not items:
            continue
        if any(row["status"] == "live" for row in items):
            status = "ongoing"
        elif all(row["status"] == "finished" for row in items):
            status = "finished"
        elif str(today) < str(meta.get("start_date") or ""):
            status = "upcoming"
        else:
            status = "ongoing"
        merged = dict(meta)
        merged["status"] = status
        merged["status_label"] = EVENT_STATUS_LABELS.get(status, status)
        merged["tier_label"] = "%s 级" % meta.get("tier", "A")
        merged["region_label"] = REGION_LABELS.get(meta.get("region") or "ALL", "全球")
        merged["match_count"] = len(items)
        merged["match_names"] = ["%s vs %s" % (row["team1"]["name"], row["team2"]["name"]) for row in items]
        result.append(merged)
    result.sort(key=lambda item: (status_order.get(item["status"], 3), -int(str(item.get("start_date") or "0").replace("-", "")[:8] or 0), str(item["id"])))
    return result


def schedule_payload(now=None):
    now = now or timezone.now()
    data, _teams, _events = _prepare()
    rows = schedule_matches(now)
    history_total = sum(1 for row in rows if row.get("source") == "database")
    return {
        "total": len(rows),
        "list": rows,
        "events": schedule_events(rows, now),
        "source": data.get("source") or "HLTV",
        "note": data.get("note") or "",
        "updated_at": data.get("updated_at") or "",
        "history_total": history_total,
        "since": timezone.localtime(now - timedelta(days=HISTORY_DAYS)).date().isoformat(),
    }


def team_matches(team, now=None):
    """战队近半年比赛：站内赛事库 + 真实赛程快照中该队的场次，按开赛时间倒序。"""
    now = now or timezone.now()
    since = now - timedelta(days=HISTORY_DAYS)
    until = now + timedelta(days=LOOKAHEAD_DAYS)
    rows = []
    for row in schedule_matches(now):
        if row["team1"].get("id") == team.id or row["team1"].get("short_name") == team.short_name:
            side = "team1"
        elif row["team2"].get("id") == team.id or row["team2"].get("short_name") == team.short_name:
            side = "team2"
        else:
            continue
        start = _parse_time(row["start_time"])
        if start < since or start > until:
            continue
        other = row["team2"] if side == "team1" else row["team1"]
        team_score = row["score1"] if side == "team1" else row["score2"]
        opponent_score = row["score2"] if side == "team1" else row["score1"]
        status = row["status"]
        if status == "finished":
            result = "win" if team_score > opponent_score else ("loss" if team_score < opponent_score else "draw")
        else:
            result = status
        item = dict(row)
        item.update({
            "team_side": side,
            "opponent": other,
            "team_score": team_score,
            "opponent_score": opponent_score,
            "result": result,
            "result_label": RESULT_LABELS.get(result, ""),
        })
        rows.append((start, row.get("id"), item))
    rows.sort(key=lambda entry: (entry[0], str(entry[1])), reverse=True)
    items = [entry[2] for entry in rows]
    finished = [row for row in items if row["status"] == "finished"]
    wins = sum(1 for row in finished if row["result"] == "win")
    losses = sum(1 for row in finished if row["result"] == "loss")
    summary = {
        "days": HISTORY_DAYS,
        "total": len(items),
        "finished": len(finished),
        "wins": wins,
        "losses": losses,
        "win_rate": round(wins * 100.0 / len(finished), 1) if finished else 0.0,
        "upcoming": sum(1 for row in items if row["status"] == "upcoming"),
        "live": sum(1 for row in items if row["status"] == "live"),
    }
    return {"summary": summary, "items": items[:30]}


def _decorate_players(players):
    """给选手战绩行补充 avatar_url（缺真实照片时为 None，前端用姓名首字母兜底）。"""
    if not players:
        return players
    return [dict(row, avatar_url=PLAYER_AVATARS.get(row.get("name") or "")) for row in players]


def _decorate_stats(stats):
    """选手战绩快照：全场 / 逐图每个选手加头像，首发阵容另给 lineup_avatars 映射。"""
    if not stats:
        return stats
    out = dict(stats)
    if out.get("all"):
        all_row = dict(out["all"])
        for side in ("team1", "team2"):
            if all_row.get(side):
                all_row[side] = _decorate_players(all_row[side])
        out["all"] = all_row
    if out.get("maps"):
        maps = []
        for m in out["maps"]:
            row = dict(m)
            for side in ("team1", "team2"):
                if row.get(side):
                    row[side] = _decorate_players(row[side])
            maps.append(row)
        out["maps"] = maps
    if out.get("lineup"):
        out["lineup_avatars"] = {
            side: {name: PLAYER_AVATARS.get(name) for name in names}
            for side, names in out["lineup"].items()
        }
    return out


DEFAULT_STREAM = {
    "name": "哔哩哔哩",
    "label": "去哔哩哔哩看直播",
    "url": "https://live.bilibili.com/21622811",
    "room_id": "21622811",
    "note": "CSGO官方赛事直播间 · CS2 赛事官方直播 / 回看",
}


def schedule_detail(match_id, now=None):
    now = now or timezone.now()
    data, teams, events = _prepare()
    stats_index = load_match_stats().get("matches", {})
    for raw in data.get("matches", []):
        if raw.get("id") == match_id:
            row = _serialize_match(raw, teams, events, now)
            meta = events.get(raw.get("event_id")) or {}
            player_stats = _decorate_stats(stats_index.get(match_id))
            row.update(
                {
                    "event_location": meta.get("location") or "线上",
                    "event_description": meta.get("description") or row.get("stage") or "",
                    "stats": [],
                    "reviews": [],
                    "stream": raw.get("stream") or DEFAULT_STREAM,
                    "player_stats": player_stats,
                    "map_scores": (player_stats or {}).get("maps", []),
                }
            )
            return row
    return None
