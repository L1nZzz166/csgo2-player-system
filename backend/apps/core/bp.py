# -*- coding: utf-8 -*-
"""BP 模拟器：按历史地图战绩推演 BO1 / BO3 / BO5 的禁用与选用。

数据来自本地 SQLite 中已结束比赛的 map_name 与比分（约 355 场）。
对每支战队每张图估计平滑胜率，结合整体胜率与现役阵容均评得到该图实力分，
双方实力差经 Sigmoid 映射为单图胜率；禁用阶段选「己方胜算最低」的剩余地图，
选用阶段选「己方胜算最高」的剩余地图，最后剩下的 1 张为决胜图。

8 张图池下的流程（与主流赛事一致的 7 步 + 决胜图）：
- BO1：主客队交替禁用 7 张（主队先禁、多禁 1 张），剩下 1 张直接比赛；
- BO3：禁 2 → 选用 2 → 禁 2 → 主队再禁 1 → 剩余 1 张决胜；
- BO5：禁 2 → 选用 4 → 主队再禁 1 → 剩余 1 张决胜。
"""

import math
from collections import defaultdict
from datetime import datetime

from django.utils import timezone

from apps.core.maps import MAPS
from apps.core.models import Match, Player, Team

PRIOR_MAP = 4.0
PRIOR_OVERALL = 6.0
MAP_WEIGHT = 0.60
OVERALL_WEIGHT = 0.25
RATING_WEIGHT = 0.15
LOGIT_K = 0.075
PROB_MIN, PROB_MAX = 0.12, 0.88

FORMAT_CHOICES = ("bo1", "bo3", "bo5")
FORMAT_LABELS = {"bo1": "BO1", "bo3": "BO3", "bo5": "BO5"}
NEED = {"bo1": 1, "bo3": 2, "bo5": 3}
REGION_LABELS = {"EU": "欧洲", "AM": "美洲", "AS": "亚洲", "ALL": "全球"}

PLANS = {
    # (动作, 执行方 1/2)；剩余 1 张作为决胜图
    "bo1": [("ban", 1), ("ban", 2), ("ban", 1), ("ban", 2), ("ban", 1), ("ban", 2), ("ban", 1)],
    "bo3": [("ban", 1), ("ban", 2), ("pick", 1), ("pick", 2), ("ban", 1), ("ban", 2), ("ban", 1)],
    "bo5": [("ban", 1), ("ban", 2), ("pick", 1), ("pick", 2), ("pick", 1), ("pick", 2), ("ban", 1)],
}

MAP_NAMES = [item["name"] for item in MAPS]
MAP_INDEX = {item["name"]: index for index, item in enumerate(MAPS)}


def _clamp(value, low, high):
    return max(low, min(high, value))


def _sigmoid(value):
    return 1.0 / (1.0 + math.exp(-value))


def _brief(meta):
    return {
        "slug": meta["slug"],
        "name": meta["name"],
        "label": meta["label"],
        "name_cn": meta["name_cn"],
        "icon": meta["icon"],
        "accent": meta.get("accent", "#00d4c8"),
    }


def _collect():
    """一次扫描已结束比赛：整体战绩 + 逐图战绩 + 样本时间范围。"""
    overall = defaultdict(lambda: [0, 0])
    per_map = defaultdict(lambda: [0, 0])
    total = 0
    first = None
    last = None
    map_total = defaultdict(int)
    rows = Match.objects.filter(status="finished").values_list(
        "team1_id", "team2_id", "map_name", "score1", "score2", "start_time"
    )
    for team1_id, team2_id, map_name, score1, score2, start_time in rows:
        total += 1
        if first is None or start_time < first:
            first = start_time
        if last is None or start_time > last:
            last = start_time
        team1_won = score1 > score2
        overall[team1_id][0] += 1
        overall[team2_id][0] += 1
        if score1 == score2:
            continue
        if team1_won:
            overall[team1_id][1] += 1
        else:
            overall[team2_id][1] += 1
        if map_name in MAP_INDEX:
            map_total[map_name] += 1
            per_map[(team1_id, map_name)][0] += 1
            per_map[(team2_id, map_name)][0] += 1
            if team1_won:
                per_map[(team1_id, map_name)][1] += 1
            else:
                per_map[(team2_id, map_name)][1] += 1
    return overall, per_map, map_total, total, first, last


def _recent_rate(team_id, finished_rows_by_team, window=10):
    rows = finished_rows_by_team.get(team_id, [])
    if not rows:
        return None
    wins = 0
    for won in rows[:window]:
        if won:
            wins += 1
    return round(wins / len(rows[:window]) * 100, 1)


def _profile(team, overall, rating_map, recent_map):
    played, wins = overall.get(team.id, [0, 0])
    return {
        "id": team.id,
        "name": team.name,
        "short_name": team.short_name,
        "logo_url": team.logo_url,
        "region": team.region,
        "region_label": REGION_LABELS.get(team.region, team.region),
        "country": team.country,
        "ranking_points": team.ranking_points,
        "avg_rating": round(rating_map.get(team.id, 1.0), 2),
        "played": played,
        "wins": wins,
        "losses": played - wins,
        "win_rate": round(wins / played * 100, 1) if played else 0.0,
        "recent_win_rate": recent_map.get(team.id),
    }


def _strength(team_id, map_name, overall, per_map, rating_map):
    played, wins = per_map.get((team_id, map_name), [0, 0])
    own_rate = (wins + PRIOR_MAP * 0.5) / (played + PRIOR_MAP)
    o_played, o_wins = overall.get(team_id, [0, 0])
    overall_rate = (o_wins + PRIOR_OVERALL * 0.5) / (o_played + PRIOR_OVERALL)
    rating_factor = _clamp((rating_map.get(team_id, 1.0) - 0.90) / 0.40, 0.0, 1.0)
    score = 100.0 * (MAP_WEIGHT * own_rate + OVERALL_WEIGHT * overall_rate + RATING_WEIGHT * rating_factor)
    return round(score, 2), round(own_rate * 100, 1)


def _map_prob(strength1, strength2):
    return _clamp(_sigmoid(LOGIT_K * (strength1 - strength2)), PROB_MIN, PROB_MAX)


def _team_map_stats(team_id, map_name, overall, per_map):
    played, wins = per_map.get((team_id, map_name), [0, 0])
    total_played = overall.get(team_id, [0, 0])[0]
    return {
        "played": played,
        "wins": wins,
        "losses": played - wins,
        "win_rate": round(wins / played * 100, 1) if played else None,
        "usage": round(played / total_played * 100, 1) if total_played else 0.0,
    }


def _series_distribution(probs, need):
    """按逐图胜率做动态规划，返回各终局比分概率（先到 need 胜即结束）。"""
    states = {(0, 0): 1.0}
    for prob in probs:
        nxt = defaultdict(float)
        for (win1, win2), chance in states.items():
            if win1 == need or win2 == need:
                nxt[(win1, win2)] += chance
                continue
            nxt[(win1 + 1, win2)] += chance * prob
            nxt[(win1, win2 + 1)] += chance * (1.0 - prob)
        states = nxt
    rows = []
    for (win1, win2), chance in states.items():
        rows.append(
            {
                "score": "%d:%d" % (win1, win2),
                "prob": round(chance * 100, 1),
                "winner": "team1" if win1 > win2 else "team2",
            }
        )
    rows.sort(key=lambda row: (-row["prob"], -int(row["score"].split(":")[0])))
    win1_rate = round(sum(row["prob"] for row in rows if row["winner"] == "team1"), 1)
    return rows, win1_rate


def simulate(team1_id, team2_id, series_format="bo3"):
    """返回两队的 BP 推演结果；队伍不存在或相同返回 None。调用方保证 format 已校验。"""
    t1 = Team.objects.filter(pk=team1_id).first()
    t2 = Team.objects.filter(pk=team2_id).first()
    if t1 is None or t2 is None or t1.id == t2.id:
        return None
    fmt = series_format if series_format in PLANS else "bo3"
    need = NEED[fmt]

    overall, per_map, map_total, total, first, last = _collect()

    rating_sum = defaultdict(float)
    rating_cnt = defaultdict(int)
    for team_id, rating in Player.objects.filter(status="active").values_list("team_id", "rating"):
        if team_id:
            rating_sum[team_id] += float(rating)
            rating_cnt[team_id] += 1
    rating_map = {
        team_id: rating_sum[team_id] / rating_cnt[team_id]
        for team_id in rating_sum
        if rating_cnt[team_id]
    }

    recent_rows = defaultdict(list)
    for team1_id_, team2_id_, score1, score2 in Match.objects.filter(status="finished").order_by(
        "-start_time", "-id"
    ).values_list("team1_id", "team2_id", "score1", "score2"):
        recent_rows[team1_id_].append(score1 > score2)
        recent_rows[team2_id_].append(score2 > score1)
    recent_map = {team_id: _recent_rate(team_id, recent_rows) for team_id in recent_rows}

    team1 = _profile(t1, overall, rating_map, recent_map)
    team2 = _profile(t2, overall, rating_map, recent_map)
    teams = {1: team1, 2: team2}

    # 全部 8 张图的基础数据与预测
    pool = {}
    for meta in MAPS:
        name = meta["name"]
        strength1, rate1 = _strength(t1.id, name, overall, per_map, rating_map)
        strength2, rate2 = _strength(t2.id, name, overall, per_map, rating_map)
        prob1 = _map_prob(strength1, strength2)
        pool[name] = {
            "meta": meta,
            "strength1": strength1,
            "strength2": strength2,
            "own_rate1": rate1,
            "own_rate2": rate2,
            "prob1": prob1,
            "team1": _team_map_stats(t1.id, name, overall, per_map),
            "team2": _team_map_stats(t2.id, name, overall, per_map),
        }

    def prob_for(team_slot, name):
        p1 = pool[name]["prob1"]
        return p1 if team_slot == 1 else 1.0 - p1

    def strength_of(team_slot, name):
        return pool[name]["strength1" if team_slot == 1 else "strength2"]

    def pick_map(action, team_slot):
        if action == "pick":
            # 选己方胜算最高的图，胜算相同时按固定图序取靠前的
            return sorted(
                available,
                key=lambda name: (-round(prob_for(team_slot, name), 4), MAP_INDEX[name]),
            )[0]
        # 禁用：选己方胜算最低的图；并列时优先禁对手实力更高的图
        return sorted(
            available,
            key=lambda name: (
                round(prob_for(team_slot, name), 4),
                -strength_of(3 - team_slot, name),
                MAP_INDEX[name],
            ),
        )[0]

    available = list(MAP_NAMES)
    steps = []
    status = {}
    played = []

    for order, (action, slot) in enumerate(PLANS[fmt], start=1):
        name = pick_map(action, slot)
        available.remove(name)
        team = teams[slot]
        opponent = teams[3 - slot]
        p_own = prob_for(slot, name)
        meta = pool[name]["meta"]
        row = pool[name]
        if action == "pick":
            reason = "%s 选用 %s：己方在该图的预测胜率为 %.1f%%，是剩余地图中最高的一张" % (
                team["short_name"],
                meta["name"],
                p_own * 100,
            )
            label = "选用"
        else:
            opp_rate = row["own_rate2"] if slot == 1 else row["own_rate1"]
            if p_own < 0.42:
                reason = "%s 禁用 %s：己方在该图的预测胜率仅 %.1f%%，优先拆掉最不擅长的图" % (
                    team["short_name"],
                    meta["name"],
                    p_own * 100,
                )
            elif opp_rate >= 58:
                reason = "%s 禁用 %s：对手在这张图的胜率估计 %.0f%%，先手拆掉对方强图" % (
                    team["short_name"],
                    meta["name"],
                    opp_rate,
                )
            else:
                reason = "%s 禁用 %s：该图双方预测胜率 %.1f%% : %.1f%%，对己方略亏" % (
                    team["short_name"],
                    meta["name"],
                    p_own * 100,
                    (1 - p_own) * 100,
                )
            label = "禁用"
        step = {
            "order": order,
            "action": action,
            "action_label": label,
            "team_id": team["id"],
            "team_short_name": team["short_name"],
            "team_name": team["name"],
            "team_logo_url": team["logo_url"],
            "map": _brief(meta),
            "win_prob": round(p_own * 100, 1),
            "opponent_win_prob": round((1 - p_own) * 100, 1),
            "reason": reason,
        }
        steps.append(step)
        status[name] = {
            "action": action,
            "action_label": label,
            "team_id": team["id"],
            "team_short_name": team["short_name"],
            "step": order,
            "win_prob": step["win_prob"],
        }
        if action == "pick":
            played.append(name)

    # 最后剩下的 1 张为决胜图
    decider = available[0]
    available.remove(decider)
    prob1_decider = pool[decider]["prob1"]
    meta = pool[decider]["meta"]
    steps.append(
        {
            "order": len(steps) + 1,
            "action": "decider",
            "action_label": "决胜图",
            "team_id": None,
            "team_short_name": "",
            "team_name": "",
            "team_logo_url": "",
            "map": _brief(meta),
            "win_prob": round(prob1_decider * 100, 1),
            "opponent_win_prob": round((1 - prob1_decider) * 100, 1),
            "reason": "剩余地图 %s 为决胜图：%s 预测胜率 %.1f%%，%s %.1f%%"
            % (
                meta["name"],
                t1.short_name,
                prob1_decider * 100,
                t2.short_name,
                (1 - prob1_decider) * 100,
            ),
        }
    )
    status[decider] = {
        "action": "decider",
        "action_label": "决胜图",
        "team_id": None,
        "team_short_name": "",
        "step": len(steps),
        "win_prob": round(prob1_decider * 100, 1),
    }
    played.append(decider)

    # 系列赛逐图顺序 = 选用图（按选取顺序）+ 决胜图
    map_results = []
    for index, name in enumerate(played, start=1):
        row = pool[name]
        p1 = row["prob1"]
        is_decider = name == decider
        pick_team = None
        if not is_decider:
            for step in steps:
                if step["action"] == "pick" and step["map"]["name"] == name:
                    pick_team = step
                    break
        winner = "team1" if p1 >= 0.5 else "team2"
        map_results.append(
            {
                **_brief(row["meta"]),
                "order": index,
                "role": "decider" if is_decider else "pick",
                "role_label": "决胜图" if is_decider else "选用图",
                "picked_by_short_name": pick_team["team_short_name"] if pick_team else "",
                "picked_by_team_id": pick_team["team_id"] if pick_team else None,
                "win_prob1": round(p1 * 100, 1),
                "win_prob2": round((1 - p1) * 100, 1),
                "predicted_winner": winner,
                "predicted_winner_short_name": t1.short_name if winner == "team1" else t2.short_name,
                "team1": row["team1"],
                "team2": row["team2"],
            }
        )

    probs = [pool[name]["prob1"] for name in played]
    distribution, win_rate1 = _series_distribution(probs, need)
    win_rate2 = round(100.0 - win_rate1, 1)
    top = distribution[0]
    predicted_winner = "team1" if top["winner"] == "team1" else "team2"

    maps_rows = []
    for meta in MAPS:
        name = meta["name"]
        row = pool[name]
        st = status.get(name, {})
        maps_rows.append(
            {
                **_brief(meta),
                "status": st.get("action", "unused"),
                "status_label": st.get("action_label", "未使用"),
                "step": st.get("step"),
                "team_id": st.get("team_id"),
                "team_short_name": st.get("team_short_name", ""),
                "win_prob1": round(row["prob1"] * 100, 1),
                "win_prob2": round((1 - row["prob1"]) * 100, 1),
                "strength1": row["strength1"],
                "strength2": row["strength2"],
                "team1": row["team1"],
                "team2": row["team2"],
                "sample_played": map_total.get(name, 0),
            }
        )

    generated_at = timezone.localtime(timezone.now()).replace(microsecond=0).isoformat()
    method = (
        "对 36 支战队逐图统计已结束比赛胜负（贝叶斯平滑先验 4 场）：地图实力分 = 该图平滑胜率 60% + 整体平滑胜率 25% + "
        "现役阵容平均 Rating 15%，双方实力差分值经 Sigmoid 映射为单图胜率（限制在 12%~88%）。"
        "禁用阶段选己方胜算最低的剩余地图；选用阶段选己方胜算最高的剩余地图。"
        "8 张图池下 BO3 / BO5 由主队多禁用 1 张，最后剩下的 1 张作为决胜图；"
        "系列赛胜率与比分分布按逐图胜率做动态规划精确计算（BO1 先到 1、BO3 先到 2、BO5 先到 3）。"
    )
    note = (
        "地图样本取自演示库已结束比赛的 map_name 与比分，未区分进攻 / 防守方；禁用与选用按确定性策略推演，不含临场战术与选边。"
        "结果仅用于课程演示，不代表真实赛事结论。"
    )
    return {
        "team1": team1,
        "team2": team2,
        "format": fmt,
        "format_label": FORMAT_LABELS[fmt],
        "best_of": need * 2 - 1 if fmt != "bo1" else 1,
        "win_rate1": win_rate1,
        "win_rate2": win_rate2,
        "predicted_score": top["score"],
        "predicted_winner": team1 if predicted_winner == "team1" else team2,
        "predicted_winner_side": predicted_winner,
        "score_distribution": distribution,
        "steps": steps,
        "maps": maps_rows,
        "map_results": map_results,
        "sample": {
            "matches": total,
            "start_date": timezone.localtime(first).strftime("%Y-%m-%d") if first else "",
            "end_date": timezone.localtime(last).strftime("%Y-%m-%d") if last else "",
            "maps": len(MAP_NAMES),
        },
        "method": method,
        "note": note,
        "generated_at": generated_at,
    }
