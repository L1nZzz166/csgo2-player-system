# -*- coding: utf-8 -*-
"""生成真实赛程的选手战绩对比数据（backend/apps/core/data/real_match_stats.json）。

数据来源（2026-12-18 抓取）：
- HLTV 赛后/实时记分板（K-D、ADR、KAST）；
- 虎扑电竞 / 腾讯新闻战报（逐图 K-D-A）；
- ggscore / Subtick（ESL 挑战者联赛 S52 12-17 NEXVOID vs TYLOO 逐图 K-D-A）。
「全场」为各图按回合数加权汇总（K/D/A 累加，ADR/KAST 按回合数加权平均）。
BO5 决赛（ex-Alter Ego vs TYLOO）HLTV 仅提供前三图合并数据，再叠加第 4 图 Anubis 的记分板数据。
"""
import json
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "backend" / "apps" / "core" / "data" / "real_match_stats.json"
UPDATED_AT = "2026-12-18T23:10:00+08:00"


def p(name, k, d, adr=None, kast=None, a=None):
    return {"name": name, "k": k, "d": d, "a": a, "adr": adr, "kast": kast}


def map_row(name, label, score1, score2, team1=None, team2=None, live=False):
    row = {"name": name, "label": label, "score1": score1, "score2": score2, "live": live}
    if team1 and team2:
        row["rounds"] = score1 + score2
        row["team1"] = team1
        row["team2"] = team2
    return row


def aggregate(maps, side):
    rounds = sum(m["rounds"] for m in maps if m.get("team1") and m.get("team2"))
    by_name = {}
    for m in maps:
        if not m.get(side):
            continue
        for item in m[side]:
            acc = by_name.setdefault(
                item["name"],
                {"name": item["name"], "k": 0, "d": 0, "a": 0, "a_ok": True, "adr_w": 0.0, "kast_w": 0.0, "adr_ok": True, "kast_ok": True},
            )
            acc["k"] += item["k"]
            acc["d"] += item["d"]
            if item.get("a") is None:
                acc["a_ok"] = False
            else:
                acc["a"] += item["a"]
            if item.get("adr") is None:
                acc["adr_ok"] = False
            else:
                acc["adr_w"] += item["adr"] * m["rounds"]
            if item.get("kast") is None:
                acc["kast_ok"] = False
            else:
                acc["kast_w"] += item["kast"] * m["rounds"]
    rows = []
    for acc in by_name.values():
        rows.append(
            p(
                acc["name"],
                acc["k"],
                acc["d"],
                round(acc["adr_w"] / rounds, 1) if acc["adr_ok"] and rounds else None,
                round(acc["kast_w"] / rounds, 1) if acc["kast_ok"] and rounds else None,
                acc["a"] if acc["a_ok"] else None,
            )
        )
    rows.sort(key=lambda x: (-x["k"], x["d"]))
    return rows


def build_match(maps=None, series=None, lineup=None, source="", note=""):
    data = {"source": source, "updated_at": UPDATED_AT, "note": note}
    if maps is not None:
        data["maps"] = maps
        if series is not None:
            data["all"] = series
            data["series_rounds"] = sum(
                m["score1"] + m["score2"] for m in maps if m.get("score1") is not None and m.get("score2") is not None
            )
        else:
            data["all"] = {"team1": aggregate(maps, "team1"), "team2": aggregate(maps, "team2")}
            data["series_rounds"] = sum(m["rounds"] for m in maps if m.get("team1") and m.get("team2"))
        data["all"]["rounds"] = data["series_rounds"]
    if lineup is not None:
        data["lineup"] = lineup
    return data


def main():
    matches = {}

    # ---------- 12-17 ESL 挑战者联赛 S52 亚太区总决赛（BO3）：NEXVOID 0:2 TYLOO ----------
    matches["rs-20261217-esl-nexvoid-tyloo"] = build_match(
        maps=[
            map_row(
                "Ancient",
                "远古遗迹",
                11,
                13,
                team1=[
                    p("xerolte", 21, 17, 89.2, a=6),
                    p("MiQ", 17, 15, 77.1, a=10),
                    p("Zesta", 14, 15, 69.1, a=4),
                    p("erkaSt", 11, 15, 53.5, a=6),
                    p("rate", 10, 16, 54.0, a=4),
                ],
                team2=[
                    p("JamYoung", 22, 19, 111.2, a=5),
                    p("L1haNg", 16, 11, 70.9, a=3),
                    p("Jee", 13, 14, 54.0, a=3),
                    p("Mercury", 11, 13, 51.8, a=6),
                    p("Zero", 15, 16, 74.0, a=4),
                ],
            ),
            map_row(
                "Cache",
                "死城之谜",
                5,
                13,
                team1=[
                    p("MiQ", 13, 15, 78.9, a=5),
                    p("xerolte", 12, 14, 76.3, a=3),
                    p("Zesta", 12, 17, 67.9, a=1),
                    p("erkaSt", 8, 15, 48.9, a=3),
                    p("rate", 5, 14, 51.7, a=5),
                ],
                team2=[
                    p("JamYoung", 26, 12, 129.7, a=3),
                    p("Jee", 17, 9, 81.1, a=3),
                    p("L1haNg", 16, 8, 103.8, a=8),
                    p("Mercury", 9, 10, 63.7, a=5),
                    p("Zero", 7, 11, 54.5, a=6),
                ],
            ),
        ],
        source="HLTV / ggscore / Subtick",
        note="地图：Ancient 11-13、Cache 5-13；TYLOO 2:0 晋级。",
    )

    # ---------- 12-18 极限之地 A 组：Chinggis Warriors 0:1 TYLOO ----------
    matches["rs-20261218-extremesland-cw-tyloo"] = build_match(
        maps=[
            map_row(
                "Cache",
                "死城之谜",
                6,
                13,
                team1=[
                    p("cool4st", 13, 14, 67.2, 63.2, a=1),
                    p("fury5k", 12, 15, 63.3, 52.6, a=3),
                    p("ROUX", 10, 12, 64.7, 63.2, a=6),
                    p("tikuak", 10, 14, 50.5, 68.4, a=1),
                    p("sk0R", 5, 15, 49.1, 57.9, a=6),
                ],
                team2=[
                    p("L1haNg", 17, 10, 91.2, 78.9, a=4),
                    p("JamYoung", 16, 11, 92.8, 73.7, a=3),
                    p("Jee", 14, 9, 80.9, 78.9, a=4),
                    p("Mercury", 13, 10, 70.9, 89.5, a=3),
                    p("Zero", 9, 10, 40.1, 78.9, a=5),
                ],
            ),
        ],
        source="HLTV / 虎扑电竞",
        note="地图：Cache 6-13；TYLOO 下半场 7-0 逆转。",
    )

    # ---------- 12-18 极限之地 A 组胜者组：FlyQuest 0:1 TYLOO ----------
    matches["rs-20261218-extremesland-flyquest-tyloo"] = build_match(
        maps=[
            map_row(
                "Cache",
                "死城之谜",
                5,
                13,
                team1=[
                    p("jks", 17, 11, 107.9, 88.9),
                    p("nettik", 11, 11, 69.7, 66.7),
                    p("Vexite", 11, 14, 78.5, 61.1),
                    p("aliStair", 11, 15, 58.8, 72.2),
                    p("INS", 8, 14, 53.3, 72.2),
                ],
                team2=[
                    p("JamYoung", 21, 12, 120.8, 94.4),
                    p("Mercury", 16, 12, 86.6, 72.2),
                    p("Zero", 12, 12, 72.7, 72.2),
                    p("Jee", 10, 10, 45.7, 83.3),
                    p("L1haNg", 6, 13, 63.6, 83.3),
                ],
            ),
        ],
        source="HLTV / 虎扑电竞",
        note="地图：Cache 5-13；JamYoung 21 杀当选 MVP。",
    )

    # ---------- 12-18 极限之地 A 组生死战：FlyQuest 2:0 Chinggis Warriors ----------
    matches["rs-20261218-extremesland-flyquest-cw"] = build_match(
        maps=[
            map_row(
                "Ancient",
                "远古遗迹",
                13,
                9,
                team1=[
                    p("nettik", 23, 13, 85.2, 86.4),
                    p("jks", 18, 14, 96.4, 86.4),
                    p("Vexite", 17, 13, 86.3, 77.3),
                    p("aliStair", 17, 15, 71.3, 86.4),
                    p("INS", 14, 14, 80.9, 81.8),
                ],
                team2=[
                    p("cool4st", 21, 20, 94.1, 81.8),
                    p("sk0R", 14, 19, 66.9, 59.1),
                    p("fury5k", 12, 15, 63.5, 54.5),
                    p("ROUX", 12, 17, 59.7, 63.6),
                    p("tikuak", 10, 19, 46.3, 54.5),
                ],
            ),
            map_row(
                "Dust2",
                "炙热沙城 II",
                13,
                1,
                team1=[
                    p("nettik", 20, 7, 126.1, 92.9),
                    p("aliStair", 19, 3, 126.4, 100.0),
                    p("Vexite", 10, 8, 79.6, 64.3),
                    p("jks", 8, 5, 62.5, 92.9),
                    p("INS", 5, 8, 52.6, 92.9),
                ],
                team2=[
                    p("sk0R", 9, 13, 77.6, 71.4),
                    p("fury5k", 8, 11, 76.7, 71.4),
                    p("tikuak", 6, 13, 53.0, 71.4),
                    p("ROUX", 5, 12, 56.2, 42.9),
                    p("cool4st", 3, 13, 25.8, 42.9),
                ],
            ),
        ],
        source="HLTV / 虎扑电竞",
        note="地图：Ancient 13-9、Dust2 13-1；aliStair 两图 36 杀。",
    )

    # ---------- 12-18 ESL 挑战者联赛 S52 亚太区总决赛（BO5，进行中）ex-Alter Ego vs TYLOO ----------
    bo5_maps = [
        map_row("Mirage", "荒漠迷城", 13, 10),
        map_row("Ancient", "远古遗迹", 13, 9),
        map_row("Cache", "死城之谜", 11, 13),
        map_row(
            "Anubis",
            "阿努比斯",
            5,
            13,
            team1=[
                p("shadiy", 16, 13, 102.2, 66.7, a=2),
                p("Bloody", 13, 14, 74.6, 77.8, a=1),
                p("adeX", 7, 13, 50.8, 55.6, a=2),
                p("PokemoN", 7, 15, 55.3, 72.2, a=3),
                p("XigN", 6, 14, 44.2, 55.6, a=1),
            ],
            team2=[
                p("JamYoung", 18, 12, 105.9, 88.9, a=5),
                p("Zero", 15, 8, 85.6, 72.2, a=3),
                p("Mercury", 13, 8, 74.3, 72.2, a=3),
                p("Jee", 12, 11, 65.6, 77.8, a=1),
                p("L1haNg", 11, 10, 70.7, 61.1, a=3),
            ],
        ),
        map_row("Inferno", "炼狱小镇", None, None, live=True),
    ]
    bo5_series = {
        "team1": [
            p("shadiy", 67, 57, 84.3, 73.6),
            p("XigN", 64, 59, 73.5, 72.4),
            p("adeX", 57, 61, 74.1, 66.7),
            p("Bloody", 51, 65, 68.9, 64.4),
            p("PokemoN", 48, 64, 66.4, 69.0),
        ],
        "team2": [
            p("JamYoung", 70, 66, 85.3, 77.0),
            p("Mercury", 68, 56, 75.3, 70.1),
            p("L1haNg", 60, 55, 84.9, 71.3),
            p("Zero", 56, 54, 72.4, 74.7),
            p("Jee", 52, 58, 62.3, 65.5),
        ],
    }
    matches["rs-20261218-esl-exalter-tyloo"] = build_match(
        maps=bo5_maps,
        series=bo5_series,
        source="HLTV 实时记分板",
        note="已打 4 图：Mirage 13-10、Ancient 13-9、Cache 11-13、Anubis 5-13，大比分 2:2；图五 Inferno 进行中。全场数据为前 4 图合计，逐图明细暂只含已完赛的 Anubis。",
    )

    # ---------- 12-19 极限之地 B 组（未开始，仅首发阵容） ----------
    matches["rs-20261219-extremesland-lv-100ra"] = build_match(
        lineup={
            "team1": ["z4KR", "Westmelon", "Starry", "EmiliaQAQ", "C4LLM3SU3"],
            "team2": ["anotherrr", "Aceari", "HenX", "Efire", "yAmi"],
        },
        source="HLTV / 赛事官方名单",
        note="比赛尚未开始，暂无本场选手战绩；以下为双方首发阵容，开赛后自动更新对比数据。",
    )
    matches["rs-20261219-extremesland-bcgroup-6yubojlbl"] = build_match(
        lineup={
            "team1": ["s1mple", "Magisk", "mzinho", "Senzu", "asap"],
            "team2": ["ICY", "neaLaN", "Pump", "stratefly", "tasman"],
        },
        source="HLTV / 赛事官方名单",
        note="比赛尚未开始，暂无本场选手战绩；以下为双方首发阵容，开赛后自动更新对比数据。",
    )

    payload = {"updated_at": UPDATED_AT, "matches": matches}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for mid, item in matches.items():
        total = ""
        if "all" in item:
            total = " k1=%d k2=%d" % (
                sum(x["k"] for x in item["all"]["team1"]),
                sum(x["k"] for x in item["all"]["team2"]),
            )
        print(mid, "maps=%d" % len(item.get("maps", [])), "lineup=%s" % bool(item.get("lineup")), total)
    print("written", OUT)


if __name__ == "__main__":
    main()
