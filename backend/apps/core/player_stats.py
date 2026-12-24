# -*- coding: utf-8 -*-
"""我的战绩：CS2 官方匹配（官匹）个人数据。

数据链路
--------
- 输入：SteamID64，或好友代码 / Steam 个人资料链接（后端与前端各自解析校验）；
- 上游：完美世界电竞公开的官匹数据中心接口
  ``POST https://api.wmpvp.com/api/csgo/home/official/detailStats``
  （请求体 toSteamId / mySteamId / accessToken=""，请求头 gameType=1,2 与秒级时间戳 t，
  三者缺一返回 statusCode 14 参数错误）。接口对查询目标不校验身份、无需登录凭据；
  返回的是 Valve 官方匹配（官匹）的近期统计（约 100 场），**不是**完美平台或
  5EPlay 的对局记录——地图池含 de_cache / de_cbble 等非现役竞技图、cnt 恒为 100
  都是官匹接口的形状；
- 完美平台 / 5EPlay：个人战绩只在各自客户端登录态下可见（完美平台走 appengine
  的 accessToken；5E 的旧版公开玩家页已下线返回 404，客户端接口需要 Bearer 令牌）。
  本系统不收集平台账号密码、不保存任何平台令牌，因此这两家在页面上只做接入说明。

字段口径（按 2026-12 实测响应校准）
----------------------------------
- winRate / headShotRatio / entryKillRatio / awpKillRatio / flashSuccessRatio 是 0~1 小数；
- kast 已经是百分数（75 表示 75%）；
- cnt 是近期统计场次（100），historyWinCount 是生涯累计胜场，两者不是同一个池子；
- historyRatings / historyRanks / historyComprehensiveScores / historyRws 等长（30），
  可按下标对齐；historyDates 有 100 条，只对应 cnt 的 100 场，不能与 30 条序列对齐，
  所以趋势序列不带日期标签。
"""

import json
import re
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

from django.utils import timezone

UPSTREAM_URL = "https://api.wmpvp.com/api/csgo/home/official/detailStats"
UPSTREAM_REFERER = "https://pvp.wanmei.com/"
STEAMID64_BASE = 76561197960265728  # 好友代码 + 该偏移 = SteamID64
CACHE_TTL = 600
AVATAR_CACHE_TTL = 3600
REQUEST_TIMEOUT = 10

SOURCE_LABEL = "官匹 · CS2 官方匹配"
SOURCE_NOTE = (
    "数据来自完美世界电竞公开的官匹数据中心接口（api.wmpvp.com），按 SteamID64 查询、无需登录；"
    "内容为 CS2 官方匹配近期约 100 场统计，不含完美平台 / 5EPlay 对局。"
)

_DATA_DIR = Path(__file__).resolve().parent / "data"
_WEAPONS_PATH = _DATA_DIR / "weapons.json"

# Valve 地图代号 → 本系统现役地图 slug（对应 /media/maps/<slug>_icon.png）
_MAP_SLUGS = {
    "de_mirage": "mirage",
    "de_inferno": "inferno",
    "de_nuke": "nuke",
    "de_ancient": "ancient",
    "de_anubis": "anubis",
    "de_dust2": "dust2",
    "de_overpass": "overpass",
    "de_train": "train",
}

# 官匹武器名与本系统武器库名称不一致的别名（其余按去符号小写后同名匹配）
_WEAPON_ALIASES = {
    "m4a1消音型": "m4a1-s",
    "mag7": "mag-7",
}

_AVATAR_HOST = "cdn.wmpvp.com"
_AVATAR_FILENAME = re.compile(r"^[A-Za-z0-9_.\-]{1,80}$")
_AVATAR_TYPES = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".gif": "image/gif",
}

_LOCK = threading.Lock()
_STATS_CACHE = {}
_AVATAR_CACHE = {}
_WEAPON_INDEX = None

_ERROR_TEXTS = {
    14: "查询参数不被接口接受，请稍后再试",
    90003: "官匹数据接口暂时不可用，请稍后再试",
}


class StatsFetchError(Exception):
    """官匹数据接口不可用（网络失败 / 业务码 / 非 JSON 响应）。"""


def _norm(text):
    return re.sub(r"[^0-9a-z\u4e00-\u9fff]", "", str(text or "").lower())


# ---------------------------------------------------------------------------
# SteamID64 解析
# ---------------------------------------------------------------------------
def parse_steam_id(raw):
    """把用户输入折成 SteamID64，返回 ``(steamid, error)`` 二者之一为 None。

    支持：17 位 SteamID64（以 7656119 开头）、个人资料链接里的 /profiles/<id>、
    好友代码（纯数字，<=10 位，+ 76561197960265728）。
    自定义资料 ID（/id/<name>）需要访问 Steam 社区解析，国内网络不可达，直接说明。
    """
    text = str(raw or "").strip()
    if not text:
        return None, "请输入 SteamID64、好友代码或 Steam 个人资料链接"
    if "steamcommunity.com/id/" in text.lower() and not re.search(r"/profiles/\d+", text):
        return None, "暂不支持自定义资料 ID（需要访问 Steam 社区解析），请改填 17 位 SteamID64、好友代码或个人资料链接"
    profiles = re.search(r"/profiles/(\d{17})", text)
    if profiles:
        return profiles.group(1), None
    full = re.search(r"(?<!\d)(7656119\d{10})(?!\d)", text)
    if full:
        return full.group(1), None
    digits = re.sub(r"[\s\-]", "", text)
    if digits.isdigit():
        if 1 <= len(digits) <= 10:
            steamid = int(digits) + STEAMID64_BASE
            if STEAMID64_BASE < steamid <= STEAMID64_BASE + 4294967295:
                return str(steamid), None
            return None, "好友代码超出范围，请核对后重试（好友代码最多 10 位数字）"
        if len(digits) == 17 and digits.startswith("7656119"):
            return digits, None
        return None, "SteamID64 应为 17 位、以 7656119 开头的数字；如果这是好友代码，请确认位数不超过 10 位"
    return None, "无法识别该内容，请填写 17 位 SteamID64、好友代码（10 位以内数字）或个人资料链接"


# ---------------------------------------------------------------------------
# 上游请求与缓存
# ---------------------------------------------------------------------------
def _post_stats(steamid, timeout=REQUEST_TIMEOUT):
    payload = json.dumps({"toSteamId": steamid, "mySteamId": steamid, "accessToken": ""}).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "User-Agent": "okhttp/4.11.0",
        "gameType": "1,2",
        "gameTypeStr": "1,2",
        "t": str(int(time.time())),
    }
    request = urllib.request.Request(UPSTREAM_URL, data=payload, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read()
    except (urllib.error.URLError, OSError, ValueError) as exc:
        raise StatsFetchError("官匹数据接口暂时无法访问，请稍后重试") from exc
    try:
        parsed = json.loads(body.decode("utf-8", "replace"))
    except ValueError as exc:
        raise StatsFetchError("官匹数据接口返回异常，请稍后重试") from exc
    if not isinstance(parsed, dict):
        raise StatsFetchError("官匹数据接口返回异常，请稍后重试")
    code = parsed.get("statusCode")
    if code != 0:
        message = _ERROR_TEXTS.get(code)
        if message is None:
            detail = str(parsed.get("errorMessage") or "").strip()
            message = "官匹数据接口返回异常（%s%s）" % (code, "：" + detail if detail else "")
        raise StatsFetchError(message)
    data = parsed.get("data")
    if not isinstance(data, dict):
        raise StatsFetchError("官匹数据接口没有返回数据")
    return data


def fetch_official_stats(steamid, force=False):
    """取某个 SteamID64 的官匹原始统计（带 10 分钟内存缓存）。"""
    now = time.time()
    if not force:
        with _LOCK:
            cached = _STATS_CACHE.get(steamid)
        if cached and now - cached[0] < CACHE_TTL:
            return cached[1]
    data = _post_stats(steamid)
    with _LOCK:
        _STATS_CACHE[steamid] = (now, data)
        if len(_STATS_CACHE) > 128:
            oldest = sorted(_STATS_CACHE.items(), key=lambda item: item[1][0])[:64]
            for key, _ in oldest:
                _STATS_CACHE.pop(key, None)
    return data


def get_official_stats(steamid, force=False):
    """取并折算官匹统计，返回给前端的数据结构。"""
    raw = fetch_official_stats(steamid, force=force)
    return build_official_stats(raw, steamid)


# ---------------------------------------------------------------------------
# 响应折算
# ---------------------------------------------------------------------------
def _number(value):
    if value is None or value == "" or isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _int(value):
    number = _number(value)
    return None if number is None else int(round(number))


def _round(value, digits=2):
    return None if value is None else round(value, digits)


def _percent_from_ratio(value):
    """0~1 小数 → 百分数（保留 1 位）。"""
    number = _number(value)
    return None if number is None else round(number * 100, 1)


def _percent_already(value):
    """本身就是百分数的字段（kast）。"""
    number = _number(value)
    return None if number is None else round(number, 1)


def _weapon_index():
    global _WEAPON_INDEX
    with _LOCK:
        if _WEAPON_INDEX is None:
            try:
                raw = json.loads(_WEAPONS_PATH.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                raw = {}
            index = {}
            for item in raw.get("weapons") or []:
                if not isinstance(item, dict):
                    continue
                for key in (item.get("name"), item.get("name_en"), item.get("slug")):
                    normalized = _norm(key)
                    if normalized:
                        index.setdefault(normalized, item)
            _WEAPON_INDEX = index
        return _WEAPON_INDEX


def _match_weapon(name):
    index = _weapon_index()
    normalized = _norm(name)
    target = _WEAPON_ALIASES.get(normalized) or normalized
    item = index.get(target) or index.get(_norm(target))
    if item is None:
        return None
    return {"slug": item.get("slug"), "icon": item.get("image"), "name": item.get("name")}


def _build_trend(raw):
    """近 30 场 Rating / 综合分 / RWS 序列（按等长下标对齐，不带日期）。"""
    ratings = raw.get("historyRatings") if isinstance(raw.get("historyRatings"), list) else []
    scores = raw.get("historyComprehensiveScores") if isinstance(raw.get("historyComprehensiveScores"), list) else []
    rws = raw.get("historyRws") if isinstance(raw.get("historyRws"), list) else []
    length = min(len(ratings), len(scores), len(rws))
    trend = []
    for i in range(length):
        rating = _number(ratings[i])
        score = _number(scores[i])
        rws_value = _number(rws[i])
        if rating is None and score is None and rws_value is None:
            continue
        trend.append(
            {
                "index": i + 1,
                "rating": _round(rating),
                "score": _int(score),
                "rws": _round(rws_value),
            }
        )
    return trend


def _build_maps(raw):
    maps = []
    for item in raw.get("hotMaps") or []:
        if not isinstance(item, dict):
            continue
        code = str(item.get("map") or "")
        name = str(item.get("mapName") or code)
        total = _int(item.get("totalMatch")) or 0
        wins = _int(item.get("winCount")) or 0
        kills = _int(item.get("totalKill")) or 0
        headshots = _int(item.get("headshotKillNum")) or 0
        rating_sum = _number(item.get("ratingSum"))
        adr_sum = _number(item.get("totalAdr"))
        slug = _MAP_SLUGS.get(code)
        maps.append(
            {
                "code": code,
                "name": name,
                "slug": slug,
                "icon": "/media/maps/%s_icon.png" % slug if slug else "",
                "matches": total,
                "wins": wins,
                "losses": max(0, total - wins),
                "win_rate": round(wins * 100.0 / total, 1) if total else None,
                "rating": _round(rating_sum / total) if (rating_sum is not None and total) else None,
                "adr": _round(adr_sum / total, 1) if (adr_sum is not None and total) else None,
                "hs_rate": round(headshots * 100.0 / kills, 1) if kills else None,
                "first_kills": _int(item.get("firstKillNum")),
                "mvp": _int(item.get("matchMvpNum")),
            }
        )
    maps.sort(key=lambda row: (-row["matches"], -(row["rating"] or 0)))
    return maps


def _build_weapons(raw, limit=8):
    rows = []
    for item in raw.get("hotWeapons") or []:
        if not isinstance(item, dict):
            continue
        name = str(item.get("weaponName") or "").strip()
        kills = _int(item.get("weaponKill"))
        if not name or not kills:
            continue
        headshots = _int(item.get("weaponHeadShot"))
        meta = _match_weapon(name) or {}
        rows.append(
            {
                "name": name,
                "slug": meta.get("slug") or "",
                "icon": meta.get("icon") or "",
                "kills": kills,
                "headshots": headshots,
                "hs_rate": round(headshots * 100.0 / kills, 1) if (headshots is not None and kills) else None,
                "matches": _int(item.get("totalMatch")),
            }
        )
    rows.sort(key=lambda row: -row["kills"])
    return rows[:limit]


def build_official_stats(raw, steamid=""):
    """把官匹接口原始响应折成前端可直接渲染的面板数据。"""
    raw = raw if isinstance(raw, dict) else {}
    matches = _int(raw.get("cnt")) or 0
    win_rate = _percent_from_ratio(raw.get("winRate"))
    wins = losses = None
    if matches and win_rate is not None:
        wins = int(round(matches * win_rate / 100.0))
        losses = matches - wins
    score = _int(raw.get("rank"))
    k3, k4, k5 = _int(raw.get("k3")), _int(raw.get("k4")), _int(raw.get("k5"))

    return {
        "platform": "official",
        "platform_label": SOURCE_LABEL,
        "source": "完美世界电竞 · 官匹数据中心（api.wmpvp.com）",
        "source_note": SOURCE_NOTE,
        "checked_at": timezone.localtime(timezone.now()).strftime("%Y-%m-%d %H:%M"),
        "steamid": str(raw.get("steamId") or steamid),
        "has_data": matches > 0,
        "profile": {
            "steamid": str(raw.get("steamId") or steamid),
            "nickname": str(raw.get("nickName") or "").strip(),
            "avatar": str(raw.get("avatar") or ""),
            "friend_code": str(raw.get("friendCode") or ""),
            "hours": _int(raw.get("hours")),
        },
        "score": {
            "rank": score,
            "career_wins": _int(raw.get("historyWinCount")),
        },
        "metrics": {
            "matches": matches,
            "wins": wins,
            "losses": losses,
            "win_rate": win_rate,
            "kd": _round(_number(raw.get("kd"))),
            "rating": _round(_number(raw.get("rating"))),
            "adr": _round(_number(raw.get("adr")), 1),
            "kast": _percent_already(raw.get("kast")),
            "rws": _round(_number(raw.get("rws"))),
            "hs_rate": _percent_from_ratio(raw.get("headShotRatio")),
            "entry_rate": _percent_from_ratio(raw.get("entryKillRatio")),
            "awp_rate": _percent_from_ratio(raw.get("awpKillRatio")),
            "flash_rate": _percent_from_ratio(raw.get("flashSuccessRatio")),
            "kills": _int(raw.get("kills")),
            "deaths": _int(raw.get("deaths")),
            "assists": _int(raw.get("assists")),
            # endingWin / entryKillAvg 两个字段含义没有可靠依据，不展示，避免误读
            "multi": {"k3": k3, "k4": k4, "k5": k5},
        },
        "trend": _build_trend(raw),
        "maps": _build_maps(raw),
        "weapons": _build_weapons(raw),
    }


# ---------------------------------------------------------------------------
# 头像代理（cdn.wmpvp.com 校验 Referer，浏览器直连会 403）
# ---------------------------------------------------------------------------
def validate_avatar_url(url):
    """只放行 cdn.wmpvp.com/avatars/ 下的图片文件，返回 ``(ok, error)``。"""
    text = str(url or "").strip()
    if not text:
        return False, "缺少头像地址"
    if not text.startswith("https://"):
        return False, "头像地址必须以 https:// 开头"
    rest = text[len("https://"):]
    host, _, path = rest.partition("/")
    if host.lower() != _AVATAR_HOST:
        return False, "只允许代理 cdn.wmpvp.com 的头像"
    path = "/" + path
    if not path.startswith("/avatars/"):
        return False, "只允许代理由 /avatars/ 下的头像文件"
    filename = path.rsplit("/", 1)[-1]
    if ".." in path or not _AVATAR_FILENAME.match(filename):
        return False, "头像文件名不合法"
    return True, None


def fetch_avatar(url, timeout=8):
    """代取头像字节，返回 ``(content, content_type)``，带 1 小时内存缓存。"""
    now = time.time()
    with _LOCK:
        cached = _AVATAR_CACHE.get(url)
    if cached and now - cached[0] < AVATAR_CACHE_TTL:
        return cached[1], cached[2]
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
            "Referer": UPSTREAM_REFERER,
            "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            content = response.read(2 * 1024 * 1024)
            content_type = (response.headers.get("Content-Type") or "").split(";")[0].strip().lower()
    except (urllib.error.URLError, OSError, ValueError) as exc:
        raise StatsFetchError("头像获取失败，请稍后重试") from exc
    if not content:
        raise StatsFetchError("头像内容为空")
    if not content_type.startswith("image/"):
        ext = Path(url).suffix.lower()
        content_type = _AVATAR_TYPES.get(ext, "image/jpeg")
    with _LOCK:
        _AVATAR_CACHE[url] = (now, content, content_type)
        if len(_AVATAR_CACHE) > 64:
            oldest = sorted(_AVATAR_CACHE.items(), key=lambda item: item[1][0])[:32]
            for key, _ in oldest:
                _AVATAR_CACHE.pop(key, None)
    return content, content_type
