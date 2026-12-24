from datetime import timedelta

from django.db.models import Count, Sum
from django.utils import timezone

from apps.core.models import Event, Match, MatchStat, Player, Team, Transfer


def overview():
    prize = Event.objects.aggregate(total=Sum("prize_pool"))["total"] or 0
    return {
        "match_count": Match.objects.count(),
        "team_count": Team.objects.count(),
        "player_count": Player.objects.count(),
        "event_count": Event.objects.count(),
        "ongoing_event_count": Event.objects.filter(status=Event.Status.ONGOING).count(),
        "upcoming_event_count": Event.objects.filter(status=Event.Status.UPCOMING).count(),
        "finished_event_count": Event.objects.filter(status=Event.Status.FINISHED).count(),
        "live_match_count": Match.objects.filter(status=Match.Status.LIVE).count(),
        "upcoming_match_count": Match.objects.filter(status=Match.Status.UPCOMING).count(),
        "finished_match_count": Match.objects.filter(status=Match.Status.FINISHED).count(),
        "transfer_count": Transfer.objects.count(),
        "total_prize_pool": float(prize),
    }


def _month_keys():
    keys = []
    year, month = 2025, 1
    while (year, month) <= (2026, 12):
        keys.append("%04d-%02d" % (year, month))
        month += 1
        if month == 13:
            month = 1
            year += 1
    return keys


def trends():
    categories = _month_keys()
    buckets = {
        key: {"match_count": 0, "team1_win": 0, "team2_win": 0} for key in categories
    }
    rows = Match.objects.values_list("start_time", "status", "score1", "score2")
    for start_time, status, score1, score2 in rows.iterator():
        key = timezone.localtime(start_time).strftime("%Y-%m")
        bucket = buckets.get(key)
        if bucket is None:
            continue
        bucket["match_count"] += 1
        if status == Match.Status.FINISHED:
            if score1 > score2:
                bucket["team1_win"] += 1
            elif score2 > score1:
                bucket["team2_win"] += 1
    return {
        "categories": categories,
        "match_count": [buckets[key]["match_count"] for key in categories],
        "team1_win": [buckets[key]["team1_win"] for key in categories],
        "team2_win": [buckets[key]["team2_win"] for key in categories],
        "note": "team1 为当场积分较高的一方，team2 为另一方",
    }


def region_dist():
    labels = dict(Team.Region.choices)
    order = [Team.Region.EU, Team.Region.AM, Team.Region.AS, Team.Region.ALL]
    team_counts = {
        row["region"]: row["count"]
        for row in Team.objects.values("region").annotate(count=Count("id"))
    }
    match_counts = {
        row["region"]: row["count"]
        for row in Match.objects.values("region").annotate(count=Count("id"))
    }

    def pack(counts):
        return [
            {"region": code, "label": labels.get(code, code), "count": counts.get(code, 0)}
            for code in order
        ]

    return {"teams": pack(team_counts), "matches": pack(match_counts)}


def map_dist():
    rows = Match.objects.values("map_name").annotate(count=Count("id")).order_by("-count", "map_name")
    return {"items": [{"map_name": row["map_name"], "count": row["count"]} for row in rows]}


def _scale(value, low, high):
    span = float(high) - float(low)
    if span == 0:
        return 0.0
    ratio = (float(value) - float(low)) / span
    if ratio < 0:
        ratio = 0
    if ratio > 1:
        ratio = 1
    return round(ratio * 100, 1)


def _clamp(value, low=10.0, high=99.0):
    return round(max(low, min(high, float(value))), 1)


def _jitter(player, index):
    """同一选手的固定微小扰动，避免各项指标完全线性重合。"""
    seed = sum(ord(ch) for ch in (player.nickname or ""))
    return ((player.id * 7 + index * 11 + seed) % 9) - 4


def radar(player):
    raw = {
        "rating": float(player.rating),
        "kpr": float(player.kpr),
        "adr": float(player.adr),
        "kast": float(player.kast),
        "survival_rate": float(player.survival_rate),
    }
    role = player.role or "Rifler"
    r = _scale(raw["rating"], 0.80, 1.40)
    k = _scale(raw["kpr"], 0.50, 0.90)
    a = _scale(raw["adr"], 60, 100)
    ka = _scale(raw["kast"], 64, 84)
    s = _scale(raw["survival_rate"], 26, 50)
    m = _scale(float(player.mvp_count or 0), 0, 55)

    entries = {"Entry": 14, "Rifler": 4, "AWPer": -22, "Support": -8, "IGL": -14}.get(role, 0)
    trades = {"Support": 14, "IGL": 10, "Rifler": 2, "Entry": -8, "AWPer": -25}.get(role, 0)
    openings = {"Entry": 14, "AWPer": 2, "Rifler": 0, "Support": -6, "IGL": -10}.get(role, 0)
    clutches = {"AWPer": 4, "Rifler": 2, "Entry": -4, "IGL": -2, "Support": 0}.get(role, 0)
    utilities = {"Support": 18, "IGL": 16, "Rifler": 2, "Entry": -6, "AWPer": -22}.get(role, 0)

    firepower = _clamp(0.55 * r + 0.25 * a + 0.20 * k + _jitter(player, 1), 20, 99)
    entry = _clamp(0.35 * r + 0.25 * k + 0.20 * a + 0.20 * s + entries + _jitter(player, 2), 15, 98)
    trade = _clamp(0.40 * ka + 0.25 * r + 0.20 * s + 0.15 * m + trades + _jitter(player, 3), 12, 97)
    opening = _clamp(0.35 * k + 0.25 * r + 0.15 * a + 0.25 * s + openings + _jitter(player, 4), 15, 98)
    clutch = _clamp(0.45 * r + 0.25 * m + 0.18 * s + 0.12 * ka + clutches + _jitter(player, 5), 15, 99)
    if role == "AWPer":
        sniping = _clamp(0.65 * r + 0.20 * a + 12 + _jitter(player, 6), 55, 99)
    else:
        sniping = _clamp(0.22 * r - 12 + _jitter(player, 6), 5, 48)
    utility = _clamp(0.35 * ka + 0.25 * s + 0.15 * r + 0.15 * k + 0.10 * m + utilities + _jitter(player, 7), 15, 98)

    return {
        "player_id": player.id,
        "nickname": player.nickname,
        "team_id": player.team_id,
        "team_name": player.team.name if player.team_id else None,
        "role": role,
        "indicators": [
            {"name": "火力", "max": 100},
            {"name": "突破", "max": 100},
            {"name": "补枪", "max": 100},
            {"name": "开局", "max": 100},
            {"name": "残局", "max": 100},
            {"name": "狙击", "max": 100},
            {"name": "道具", "max": 100},
        ],
        "values": [firepower, entry, trade, opening, clutch, sniping, utility],
        "raw": raw,
        "note": "七维属性由 Rating、KPR、ADR、KAST、存活率与位置角色换算（0-100），仅用于展示。",
    }


def player_trend(player_id):
    player = Player.objects.select_related("team").filter(pk=player_id).first()
    if player is None:
        return None
    rows = list(
        MatchStat.objects.filter(player_id=player.id, match__status=Match.Status.FINISHED)
        .select_related("match", "match__event", "match__team1", "match__team2")
        .order_by("-match__start_time", "-match_id")[:12]
    )
    rows.reverse()
    points = []
    for row in rows:
        match = row.match
        is_team1 = match.team1_id == player.team_id
        opponent = match.team2 if is_team1 else match.team1
        if is_team1:
            won = match.score1 > match.score2
        else:
            won = match.score2 > match.score1
        points.append(
            {
                "match_id": match.id,
                "start_time": timezone.localtime(match.start_time).strftime("%Y-%m-%d %H:%M"),
                "event_name": match.event.name if match.event_id else "",
                "opponent": opponent.name if opponent else "",
                "map_name": match.map_name,
                "rating": float(row.rating),
                "adr": float(row.adr),
                "kills": row.kills,
                "deaths": row.deaths,
                "assists": row.assists,
                "won": won,
            }
        )
    ratings = [item["rating"] for item in points]
    return {
        "player_id": player.id,
        "nickname": player.nickname,
        "count": len(points),
        "avg_rating": round(sum(ratings) / len(ratings), 2) if ratings else None,
        "best_rating": max(ratings) if ratings else None,
        "points": points,
    }


def realtime_context():
    now = timezone.now()
    window_minutes = 180
    window_start = now - timedelta(minutes=window_minutes)
    base = Match.objects.select_related("event", "team1", "team2")
    recent = base.filter(start_time__gte=window_start, start_time__lte=now).order_by("-start_time")
    live = base.filter(status=Match.Status.LIVE).order_by("-start_time")
    upcoming_today = base.filter(
        status=Match.Status.UPCOMING,
        start_time__date=timezone.localdate(),
    )
    return {
        "server_time": now.isoformat(),
        "window_minutes": window_minutes,
        "recent_window_count": recent.count(),
        "live_count": live.count(),
        "upcoming_today_count": upcoming_today.count(),
        "live_matches": live[:10],
        "recent_matches": recent[:10],
    }
