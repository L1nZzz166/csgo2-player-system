# -*- coding: utf-8 -*-
"""校验 bili_picks.json 中每条锦集绑定的 B 站视频（WBI 签名 view 接口），结果写 out_bili_verified.json。"""
import io
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bili_probe as B  # noqa

ROOT = Path(__file__).resolve().parent.parent
PICKS = ROOT / "tools" / "bili_picks.json"
OUT = ROOT / "tools" / "out_bili_verified.json"


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    picks = json.load(io.open(PICKS, encoding="utf-8"))
    b = B.Bili()
    b.init()
    verified = {}
    bad = []
    for hid, bvid in picks.items():
        qs = b._sign({"bvid": bvid})
        raw = b._raw("https://api.bilibili.com/x/web-interface/wbi/view?" + qs,
                     referer="https://www.bilibili.com/video/" + bvid)
        try:
            d = json.loads(raw)
        except Exception:
            d = {}
        if d.get("code") != 0:
            bad.append((hid, bvid, d.get("message") or raw[:60]))
            print(f"FAIL {hid:15s} {bvid} {d.get('message') or raw[:60]}")
            time.sleep(1.2)
            continue
        v = d["data"]
        dim = v.get("dimension") or {}
        verified[hid] = {
            "bvid": bvid,
            "aid": v.get("aid"),
            "cid": v.get("cid"),
            "title": v.get("title"),
            "author": (v.get("owner") or {}).get("name"),
            "duration": v.get("duration"),
            "pubdate": v.get("pubdate"),
            "state": v.get("state"),
            "width": dim.get("width"),
            "height": dim.get("height"),
            "view": ((v.get("stat") or {}).get("view")),
            "desc": (v.get("desc") or "")[:80],
        }
        print(f"OK {hid:15s} {bvid} {v.get('duration'):>5}s {dim.get('width')}x{dim.get('height')} "
              f"{(v.get('owner') or {}).get('name', '')[:14]:14s} {v.get('title', '')[:46]}")
        time.sleep(0.7)
    io.open(OUT, "w", encoding="utf-8").write(json.dumps(verified, ensure_ascii=False, indent=1))
    print("verified", len(verified), "failed", len(bad))
    for x in bad:
        print("  BAD", x)


if __name__ == "__main__":
    main()
