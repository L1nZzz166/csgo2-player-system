# -*- coding: utf-8 -*-
"""胜负猜测：基于历史已结束比赛的轻量预测模型。

数据来源为本地 SQLite 中的 Match / Team / Player（2025-01 ~ 2026-12，约 375 场，
其中已结束 355 场）。模型输出两队交手胜率、预测大比分与可解释因子。
"""

import math
from datetime import timedelta

from django.db.models import Q
from django.utils import timezone

from apps.core.models import Match, Player, Team

REGION_LABELS = {"EU": "欧洲", "AM": "美洲", "AS": "亚洲", "ALL": "全球"}

WEIGHTS = {
    "overall": 0.35,
    "recent": 0.30,
    "rating": 0.20,
    "ranking": 0.15,
}

RECENT_WINDOW = 10


def _clamp(value, low=0.0, high=1.0):
    return max(low, min(high, value))


def _finished_for(team_id):
    return (
        Match.objects.filter(status="finished")
        .filter(Q(team1_id=team_id) | Q(team2_id=team_id))
        .select_related("team1", "team2", "event")
        .order_by("-start_time", "-id")
    )


def _won(match, team_id):
    if match.team1_id == team_id:
        return match.score1 > match.score2
    return match.score2 > match.score1


def _team_summary(team, max_points):
    matches = list(_finished_for(team.id))
    total = len(matches)
    wins = sum(1 for row in matches if _won(row, team.id))
    recent = matches[:RECENT_WINDOW]
    recent_wins = sum(1 for row in recent if _won(row, team.id))

    players = list(Player.objects.filter(team=team).only("id", "nickname", "rating", "role", "mvp_count", "avatar_url"))
    ratings = [float(p.rating) for p in players]
    avg_rating = round(sum(ratings) / len(ratings), 2) if ratings else 1.0

    overall_rate = (wins / total) if total else 0.5
    recent_rate = (recent_wins / len(recent)) if recent else overall_rate
    rating_factor = _clamp((avg_rating - 0.95) / 0.35)
    ranking_factor = _clamp(float(team.ranking_points) / max_points) if max_points else 0.0

    strength = (
        WEIGHTS["overall"] * overall_rate
        + WEIGHTS["recent"] * recent_rate
        + WEIGHTS["rating"] * rating_factor
        + WEIGHTS["ranking"] * ranking_factor
    )

    recent_list = []
    for row in matches[:5]:
        opponent = row.team2 if row.team1_id == team.id else row.team1
        mine, theirs = (row.score1, row.score2) if row.team1_id == team.id else (row.score2, row.score1)
        recent_list.append(
            {
                "id": row.id,
                "date": row.start_time.strftime("%Y-%m-%d"),
                "opponent_id": opponent.id,
                "opponent_name": opponent.name,
                "opponent_short_name": opponent.short_name,
                "score": "%d:%d" % (mine, theirs),
                "result": "W" if mine > theirs else "L",
                "map_name": row.map_name,
                "event_name": row.event.name,
            }
        )

    top_players = sorted(players, key=lambda p: (-float(p.rating), p.id))[:3]
    return {
        "id": team.id,
        "name": team.name,
        "short_name": team.short_name,
        "region": team.region,
        "region_label": REGION_LABELS.get(team.region, team.region),
        "country": team.country,
        "ranking_points": team.ranking_points,
        "logo_url": team.logo_url,
        "played": total,
        "wins": wins,
        "losses": total - wins,
        "overall_win_rate": round(overall_rate * 100, 1),
        "recent": {
            "window": len(recent),
            "wins": recent_wins,
            "losses": len(recent) - recent_wins,
            "win_rate": round(recent_rate * 100, 1),
            "matches": recent_list,
        },
        "avg_rating": avg_rating,
        "rating_factor": round(rating_factor, 4),
        "ranking_factor": round(ranking_factor, 4),
        "strength": round(strength, 4),
        "key_players": [
            {
                "id": p.id,
                "nickname": p.nickname,
                "role": p.role,
                "rating": float(p.rating),
                "mvp_count": p.mvp_count,
                "avatar_url": p.avatar_url,
            }
            for p in top_players
        ],
        "_strength_raw": strength,
        "_overall_raw": overall_rate,
        "_recent_raw": recent_rate,
    }


def _h2h(team1, team2, limit=5):
    rows = list(
        Match.objects.filter(status="finished")
        .filter(
            (Q(team1_id=team1.id) & Q(team2_id=team2.id))
            | (Q(team1_id=team2.id) & Q(team2_id=team1.id))
        )
        .select_related("team1", "team2", "event")
        .order_by("-start_time", "-id")
    )
    if not rows:
        return {"total": 0, "team1_wins": 0, "team2_wins": 0, "team1_rate": None, "matches": []}

    t1_wins = 0
    t2_wins = 0
    recent = []
    for row in rows:
        if _won(row, team1.id):
            t1_wins += 1
        else:
            t2_wins += 1
        if len(recent) < limit:
            recent.append(
                {
                    "id": row.id,
                    "date": row.start_time.strftime("%Y-%m-%d"),
                    "event_name": row.event.name,
                    "team1_name": row.team1.short_name,
                    "team2_name": row.team2.short_name,
                    "score1": row.score1,
                    "score2": row.score2,
                    "winner_id": team1.id if _won(row, team1.id) else team2.id,
                    "map_name": row.map_name,
                    "format": row.format.upper(),
                }
            )
    return {
        "total": len(rows),
        "team1_wins": t1_wins,
        "team2_wins": t2_wins,
        "team1_rate": round(t1_wins / len(rows) * 100, 1),
        "matches": recent,
    }


def _factor_rows(t1, t2, h2h):
    def better(a, b):
        if a > b:
            return "team1"
        if b > a:
            return "team2"
        return "draw"

    rows = [
        {
            "key": "overall",
            "label": "历史胜率",
            "team1": t1["overall_win_rate"],
            "team2": t2["overall_win_rate"],
            "display1": "%s%%（%d/%d）" % (t1["overall_win_rate"], t1["wins"], t1["played"]),
            "display2": "%s%%（%d/%d）" % (t2["overall_win_rate"], t2["wins"], t2["played"]),
            "unit": "%",
            "weight": 0.35,
            "better": better(t1["overall_win_rate"], t2["overall_win_rate"]),
        },
        {
            "key": "recent",
            "label": "近 10 场状态",
            "team1": t1["recent"]["win_rate"],
            "team2": t2["recent"]["win_rate"],
            "display1": "%s%%（%d/%d）" % (t1["recent"]["win_rate"], t1["recent"]["wins"], t1["recent"]["window"]),
            "display2": "%s%%（%d/%d）" % (t2["recent"]["win_rate"], t2["recent"]["wins"], t2["recent"]["window"]),
            "unit": "%",
            "weight": 0.30,
            "better": better(t1["recent"]["win_rate"], t2["recent"]["win_rate"]),
        },
        {
            "key": "rating",
            "label": "阵容平均 Rating",
            "team1": t1["avg_rating"],
            "team2": t2["avg_rating"],
            "display1": "%.2f" % t1["avg_rating"],
            "display2": "%.2f" % t2["avg_rating"],
            "unit": "",
            "weight": 0.20,
            "better": better(t1["avg_rating"], t2["avg_rating"]),
        },
        {
            "key": "ranking",
            "label": "战队积分",
            "team1": t1["ranking_points"],
            "team2": t2["ranking_points"],
            "display1": "%d 分" % t1["ranking_points"],
            "display2": "%d 分" % t2["ranking_points"],
            "unit": "分",
            "weight": 0.15,
            "better": better(t1["ranking_points"], t2["ranking_points"]),
        },
    ]
    if h2h["total"]:
        rows.append(
            {
                "key": "h2h",
                "label": "历史交手胜率",
                "team1": h2h["team1_rate"],
                "team2": round(100 - h2h["team1_rate"], 1),
                "display1": "%s%%（%d 胜）" % (h2h["team1_rate"], h2h["team1_wins"]),
                "display2": "%s%%（%d 胜）" % (round(100 - h2h["team1_rate"], 1), h2h["team2_wins"]),
                "unit": "%",
                "weight": None,
                "better": better(h2h["team1_wins"], h2h["team2_wins"]),
            }
        )
    return rows


def predict(team1_id, team2_id, now=None):
    """返回两队的预测胜率、比分与可解释因子；调用方保证参数已校验。"""
    t1 = Team.objects.filter(pk=team1_id).first()
    t2 = Team.objects.filter(pk=team2_id).first()
    if t1 is None or t2 is None or t1.id == t2.id:
        return None

    max_points = float(Team.objects.order_by("-ranking_points").values_list("ranking_points", flat=True).first() or 1)
    s1 = _team_summary(t1, max_points)
    s2 = _team_summary(t2, max_points)
    h2h = _h2h(t1, t2)

    p_strength = 1.0 / (1.0 + math.exp(-7.0 * (s1["_strength_raw"] - s2["_strength_raw"])))
    if h2h["total"]:
        weight = min(0.35, 0.10 + 0.04 * h2h["total"])
        p_h2h = (h2h["team1_wins"] + 1.2) / (h2h["total"] + 2.4)
        prob = (1.0 - weight) * p_strength + weight * p_h2h
        h2h_weight = round(weight, 2)
    else:
        prob = p_strength
        h2h_weight = 0.0
    prob = _clamp(prob, 0.08, 0.92)
    rate1 = round(prob * 100, 1)
    rate2 = round(100.0 - rate1, 1)

    if prob >= 0.5:
        score = "2:0" if prob >= 0.67 else "2:1"
        winner = t1
    else:
        score = "0:2" if prob <= 0.33 else "1:2"
        winner = t2
    gap = abs(prob - 0.5)
    confidence = "较高" if gap >= 0.18 else ("中等" if gap >= 0.08 else "势均力敌")

    finished = Match.objects.filter(status="finished")
    agg = list(
        finished.order_by("start_time").values_list("start_time", flat=True)
    )
    start_date = agg[0].strftime("%Y-%m-%d") if agg else ""
    end_date = agg[-1].strftime("%Y-%m-%d") if agg else ""

    for row in (s1, s2):
        for key in ("_strength_raw", "_overall_raw", "_recent_raw"):
            row.pop(key, None)

    factors = _factor_rows(s1, s2, h2h)
    explanation = (
        "综合 %d 场已结束比赛（%s ~ %s）：%s 历史胜率 %s%%、近 10 场 %s%%，阵容平均 Rating %.2f；"
        "%s 历史胜率 %s%%、近 10 场 %s%%。"
        % (
            len(agg),
            start_date,
            end_date,
            t1.short_name,
            s1["overall_win_rate"],
            s1["recent"]["win_rate"],
            s1["avg_rating"],
            t2.short_name,
            s2["overall_win_rate"],
            s2["recent"]["win_rate"],
        )
    )
    if h2h["total"]:
        explanation += "双方近 %d 次交手 %s 取得 %d 胜，交手数据按样本量以 %d%% 权重修正。" % (
            h2h["total"],
            t1.short_name if h2h["team1_wins"] >= h2h["team2_wins"] else t2.short_name,
            max(h2h["team1_wins"], h2h["team2_wins"]),
            round(h2h_weight * 100),
        )
    else:
        explanation += "双方近年没有交手记录，预测仅基于整体实力与近期状态。"

    return {
        "team1": s1,
        "team2": s2,
        "win_rate1": rate1,
        "win_rate2": rate2,
        "predicted_winner": {
            "id": winner.id,
            "name": winner.name,
            "short_name": winner.short_name,
            "logo_url": winner.logo_url,
        },
        "predicted_score": score,
        "confidence": confidence,
        "h2h": h2h,
        "h2h_weight": h2h_weight,
        "factors": factors,
        "explanation": explanation,
        "sample": {
            "matches": len(agg),
            "start_date": start_date,
            "end_date": end_date,
            "window": RECENT_WINDOW,
        },
        "method": (
            "逻辑回归（Logistic）风格评分：历史胜率 35% + 近 10 场状态 30% + 阵容平均 Rating 20% "
            "+ 战队积分 15%；有历史交手时按样本量加权修正（10% ~ 35%），最终输出 BO3 胜率与比分。"
        ),
        "note": "预测基于课程数据集 2025-01 ~ 2026-12 的已结束比赛，仅供观赛娱乐参考，不构成任何投注建议。",
        "generated_at": timezone.localtime(now or timezone.now()).strftime("%Y-%m-%d %H:%M"),
    }
