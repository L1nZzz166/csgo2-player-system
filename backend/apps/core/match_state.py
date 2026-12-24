# -*- coding: utf-8 -*-
"""比赛状态随时间的自动推进。

赛程数据里的状态只记录「生成时」的快照，若一直静态存放，
昨天的进行中比赛到了今天还会显示进行中。这里按开赛时间与赛制时长
推定真实状态，并把变化（含完赛比分）落库，保证列表、筛选、统计口径一致。
"""

from datetime import timedelta

from django.utils import timezone

from apps.core.models import Match

# 各赛制预计占用时长（用于判定「进行中」窗口，超过即视为已结束）
DURATION_HOURS = {"bo1": 1.5, "bo3": 3.0, "bo5": 4.5}
# 获胜所需大分
NEED = {"bo1": 1, "bo3": 2, "bo5": 3}
STATUS_LABELS = {
    Match.Status.UPCOMING: "未开始",
    Match.Status.LIVE: "进行中",
    Match.Status.FINISHED: "已结束",
}


def _final_score(match):
    """把未完成的比分补成合法终局比分（确定性，不随刷新变化）。"""
    need = NEED.get(match.format, 2)
    score1 = int(match.score1)
    score2 = int(match.score2)
    if score1 != score2:
        team1_wins = score1 > score2
    else:
        team1_wins = float(match.win_rate1) >= float(match.win_rate2)
    fallback = (int(match.id or 0) * 7 + 3) % need  # 0 .. need-1，决定败方小分
    if team1_wins:
        loser = max(min(score2, need - 1), fallback)
        return need, loser
    loser = max(min(score1, need - 1), fallback)
    return loser, need


def effective_state(match, now=None):
    """返回 (status, score1, score2)。

    - 已结束的比赛保持不变；
    - 开赛时间在未来 → 未开始（0:0）；
    - 已在开赛时长窗口内 → 进行中（沿用已有部分比分）；
    - 超过时长窗口 → 已结束，并把比分补成合法终局比分。
    """
    now = now or timezone.now()
    if match.status == Match.Status.FINISHED:
        return Match.Status.FINISHED, int(match.score1), int(match.score2)
    if match.start_time > now:
        return Match.Status.UPCOMING, 0, 0
    duration = timedelta(hours=DURATION_HOURS.get(match.format, 3.0))
    if now <= match.start_time + duration:
        need = NEED.get(match.format, 2)
        score1, score2 = int(match.score1), int(match.score2)
        if max(score1, score2) >= need:
            # 记录为进行中但比分已决出胜负，直接按已结束处理
            return Match.Status.FINISHED, score1, score2
        if match.status == Match.Status.UPCOMING:
            return Match.Status.LIVE, 0, 0
        return Match.Status.LIVE, score1, score2
    score1, score2 = _final_score(match)
    return Match.Status.FINISHED, score1, score2


def sync_match_states(now=None):
    """推进所有未结束比赛的状态，返回发生变化的比赛列表。"""
    now = now or timezone.now()
    changed = []
    queryset = Match.objects.filter(
        status__in=[Match.Status.UPCOMING, Match.Status.LIVE]
    ).only("id", "status", "start_time", "format", "score1", "score2", "win_rate1", "win_rate2")
    for match in queryset.iterator():
        status, score1, score2 = effective_state(match, now)
        if status != match.status or score1 != match.score1 or score2 != match.score2:
            match.status = status
            match.score1 = score1
            match.score2 = score2
            changed.append(match)
    if changed:
        Match.objects.bulk_update(changed, ["status", "score1", "score2"], batch_size=200)
    return changed
