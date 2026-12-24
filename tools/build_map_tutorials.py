# -*- coding: utf-8 -*-
"""把校验过的 B 站道具教学视频写入 map_tutorials.json（按点位分组）。

依赖：tools/tutorial_picks.json（点位 -> [{bvid, type, label}]）与 tools/out_tutorial_verified.json。
运行：python tools/build_map_tutorials.py
"""
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "backend" / "apps" / "core" / "data" / "map_tutorials.json"
PICKS = ROOT / "tools" / "tutorial_picks.json"
VERIFIED = ROOT / "tools" / "out_tutorial_verified.json"

NOTE = ("点位道具教学视频来自 B 站 UP 主的公开教学投稿（第三方内容），点击条目或道具行的「看教学」"
        "即可页内播放，用于对照学习道具站位与扔法；教学为 UP 主个人整理，与本站文字说明相互独立，"
        "不代表职业比赛固定战术。")
ALLOWED_TYPES = ("all", "smoke", "flash", "molotov", "he")


def fmt_dur(sec):
    sec = int(sec or 0)
    return f"{sec // 60}:{sec % 60:02d}"


def build_video(meta, ttype, label):
    bvid = meta["bvid"]
    cid = meta.get("cid")
    aid = meta.get("aid")
    q = [f"bvid={bvid}", "page=1", "high_quality=1", "danmaku=0", "autoplay=1"]
    if cid:
        q.append(f"cid={cid}")
    if aid:
        q.append(f"aid={aid}")
    return {
        "type": ttype,
        "label": label,
        "platform": "bilibili",
        "platform_name": "哔哩哔哩",
        "bvid": bvid,
        "cid": cid,
        "title": meta["title"],
        "author": meta["author"],
        "duration": int(meta["duration"] or 0),
        "duration_text": fmt_dur(meta["duration"]),
        "url": f"https://www.bilibili.com/video/{bvid}",
        "embed": "https://player.bilibili.com/player.html?" + "&".join(q),
    }


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    picks = json.load(io.open(PICKS, encoding="utf-8"))
    verified = json.load(io.open(VERIFIED, encoding="utf-8"))
    callouts = {}
    total = 0
    missing = []
    for cid, items in picks.items():
        rows = []
        for it in items:
            bv = it["bvid"]
            ttype = it.get("type") or "all"
            label = (it.get("label") or "").strip()
            if ttype not in ALLOWED_TYPES or not label:
                missing.append((cid, bv, "bad type/label"))
                continue
            meta = verified.get(bv)
            if not meta:
                missing.append((cid, bv, "not verified"))
                continue
            rows.append(build_video(meta, ttype, label))
            total += 1
        if rows:
            callouts[cid] = rows
    payload = {
        "note": NOTE,
        "total": total,
        "callout_count": len(callouts),
        "callouts": callouts,
    }
    io.open(OUT, "w", encoding="utf-8").write(json.dumps(payload, ensure_ascii=False, indent=1))
    print("saved", OUT, "tutorials", total, "callouts", len(callouts), "missing", missing)
    for cid, rows in list(callouts.items())[:2]:
        print(cid, [(r["type"], r["label"], r["bvid"], r["duration_text"]) for r in rows])


if __name__ == "__main__":
    main()
