"""移动端 AI 推荐。

优先调用 OpenAI 兼容的大模型接口（LLM_API_BASE / LLM_API_KEY / LLM_MODEL），
未配置、超时或返回格式不合法时退回本地规则推荐，接口返回里用 engine 字段标明实际引擎。
密钥只从环境变量读取，不写入代码或响应。
"""

from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request

from django.conf import settings
from rest_framework.exceptions import ValidationError

from apps.core.models import Team
from apps.core.params import parse_choice

logger = logging.getLogger("apps.core")

REGIONS = ("EU", "AM", "AS", "ALL")
MAX_FAVORITE_LENGTH = 64


def parse_payload(data) -> tuple[str | None, str]:
    if not isinstance(data, dict):
        raise ValidationError({"body": "请求体必须为 JSON 对象"})
    region = parse_choice(data.get("region"), "region", REGIONS)
    raw = data.get("favorite_team")
    if raw in (None, ""):
        raw = data.get("keyword")
    favorite = str(raw or "").strip()
    if len(favorite) > MAX_FAVORITE_LENGTH:
        raise ValidationError({"favorite_team": "关注战队或关键词过长"})
    return region, favorite


def candidate_teams(region: str | None, limit: int = 12) -> list[Team]:
    queryset = Team.objects.all().order_by("-ranking_points", "id")
    if region:
        queryset = queryset.filter(region=region)
    return list(queryset[:limit])


def rule_items(teams: list[Team], region: str | None, favorite: str) -> list[dict]:
    needle = favorite.lower()
    items = []
    for team in teams:
        score = float(team.ranking_points)
        reasons = [f"积分 {team.ranking_points}"]
        label = f"{team.name} {team.short_name}".lower()
        if needle and needle in label:
            score += 80
            reasons.append("命中关注战队")
        if region and team.region == region:
            score += 40
            reasons.append("赛区匹配")
        items.append(
            {
                "type": "team",
                "id": team.id,
                "name": team.name,
                "short_name": team.short_name,
                "region": team.region,
                "score": round(score, 1),
                "reason": "，".join(reasons),
            }
        )
    items.sort(key=lambda item: (-item["score"], item["id"]))
    return items[:3]


def _extract_json(text: str):
    text = (text or "").strip()
    if text.startswith("```"):
        lines = [line for line in text.splitlines() if not line.strip().startswith("```")]
        text = "\n".join(lines).strip()
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        return None
    try:
        return json.loads(text[start : end + 1])
    except (TypeError, ValueError):
        return None


def call_llm(teams: list[Team], region: str | None, favorite: str, timeout: float):
    """调用 OpenAI 兼容的 /chat/completions。未配置或失败返回 None。"""
    base = getattr(settings, "LLM_API_BASE", "")
    model = getattr(settings, "LLM_MODEL", "")
    key = getattr(settings, "LLM_API_KEY", "")
    if not base or not model:
        return None
    payload = {
        "model": model,
        "temperature": 0.3,
        "max_tokens": 500,
        "messages": [
            {
                "role": "system",
                "content": "你是 CS：GO2玩家系统助手的推荐模块。只输出 JSON，不要额外解释。",
            },
            {
                "role": "user",
                "content": (
                    "根据用户偏好从候选战队里推荐最多 3 支值得关注的队伍。\n"
                    f"用户偏好：赛区={region or '不限'}，关注战队/关键词={favorite or '无'}。\n"
                    "候选："
                    + json.dumps(
                        [
                            {
                                "id": team.id,
                                "name": team.name,
                                "short_name": team.short_name,
                                "region": team.region,
                                "ranking_points": team.ranking_points,
                            }
                            for team in teams
                        ],
                        ensure_ascii=False,
                    )
                    + "\n输出格式：{\"items\":[{\"id\":整数,\"reason\":\"不超过30字的中文理由\",\"score\":数字}],\"note\":\"一句话说明\"}"
                ),
            },
        ],
    }
    request = urllib.request.Request(
        f"{base}/chat/completions",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            **({"Authorization": f"Bearer {key}"} if key else {}),
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = json.loads(response.read().decode("utf-8"))
        content = body["choices"][0]["message"]["content"]
    except (urllib.error.URLError, TimeoutError, KeyError, IndexError, TypeError, ValueError) as exc:
        logger.warning("大模型推荐调用失败，退回规则推荐: %s", exc)
        return None
    return _extract_json(content)


def normalize_llm(parsed, teams: list[Team]):
    if not isinstance(parsed, dict):
        return None
    by_id = {team.id: team for team in teams}
    raw_items = parsed.get("items")
    if not isinstance(raw_items, list):
        return None
    items = []
    seen = set()
    for row in raw_items:
        if not isinstance(row, dict):
            continue
        try:
            team_id = int(row.get("id"))
        except (TypeError, ValueError):
            continue
        team = by_id.get(team_id)
        if team is None or team_id in seen:
            continue
        seen.add(team_id)
        try:
            score = round(float(row.get("score", team.ranking_points)), 1)
        except (TypeError, ValueError):
            score = float(team.ranking_points)
        reason = str(row.get("reason") or "").strip()[:120] or f"积分 {team.ranking_points}"
        items.append(
            {
                "type": "team",
                "id": team.id,
                "name": team.name,
                "short_name": team.short_name,
                "region": team.region,
                "score": score,
                "reason": reason,
            }
        )
        if len(items) >= 5:
            break
    if not items:
        return None
    items.sort(key=lambda item: (-item["score"], item["id"]))
    note = str(parsed.get("note") or "由大模型结合近期积分与偏好生成").strip()[:200]
    return {"engine": "llm", "model": settings.LLM_MODEL, "note": note, "items": items[:3]}


def build_recommendations(data) -> dict:
    region, favorite = parse_payload(data)
    teams = candidate_teams(region)
    if not teams:
        return {"engine": "rule", "note": "当前筛选条件下没有候选战队", "items": []}

    parsed = call_llm(teams, region, favorite, getattr(settings, "LLM_TIMEOUT", 12))
    normalized = normalize_llm(parsed, teams)
    if normalized is not None:
        return normalized

    return {
        "engine": "rule",
        "note": "未配置大模型或调用失败，使用积分与偏好规则生成推荐",
        "items": rule_items(teams, region, favorite),
    }
