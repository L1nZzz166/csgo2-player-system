# -*- coding: utf-8 -*-
"""把校验过的 B 站真实视频挂到 map_highlights.json 的 40 条点位锦集上。

依赖：tools/out_bili_verified.json（verify_bili_picks.py 产出）与 tools/bili_picks.json。
运行：python tools/build_map_videos.py
"""
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HL = ROOT / "backend" / "apps" / "core" / "data" / "map_highlights.json"
VERIFIED = ROOT / "tools" / "out_bili_verified.json"
PICKS = ROOT / "tools" / "bili_picks.json"

VIDEO_NOTE = ("每条点位锦集同时挂载一条 B 站真实实战高光视频（第三方 UP 主投稿剪辑，"
              "用于观看职业选手真实操作，非本点位复盘的对应录像）；点击点位即可在页内播放，"
              "也可跳转 B 站原页面观看。")


def fmt_dur(sec):
    sec = int(sec or 0)
    return f"{sec // 60}:{sec % 60:02d}"


def build_video(meta):
    bvid = meta["bvid"]
    cid = meta.get("cid")
    aid = meta.get("aid")
    q = [
        f"bvid={bvid}",
        f"page=1",
        "high_quality=1",
        "danmaku=0",
        "autoplay=1",
    ]
    if cid:
        q.append(f"cid={cid}")
    if aid:
        q.append(f"aid={aid}")
    return {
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
    payload = json.load(io.open(HL, encoding="utf-8"))
    verified = json.load(io.open(VERIFIED, encoding="utf-8"))
    picks = json.load(io.open(PICKS, encoding="utf-8"))
    missing = []
    count = 0
    for slug, spots in (payload.get("maps") or {}).items():
        for cid, hs in spots.items():
            for h in hs:
                hid = h["id"]
                bvid = picks.get(hid)
                meta = verified.get(hid)
                if not bvid or not meta or meta.get("bvid") != bvid:
                    missing.append(hid)
                    continue
                h["video"] = build_video(meta)
                count += 1
    payload["video_note"] = VIDEO_NOTE
    payload["video_total"] = count
    io.open(HL, "w", encoding="utf-8").write(json.dumps(payload, ensure_ascii=False, indent=1))
    print("injected", count, "missing", missing)
    first = payload["maps"]["mirage"]["mirage-a-site"][0]
    print(json.dumps(first["video"], ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
