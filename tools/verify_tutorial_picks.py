# -*- coding: utf-8 -*-
"""校验 tutorial_picks.json 里选定的道具教学视频（B 站 wbi/view），输出 out_tutorial_verified.json。"""
import io
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bili_probe as B  # noqa

ROOT = Path(__file__).resolve().parent.parent
PICKS = ROOT / "tools" / "tutorial_picks.json"
OUT = ROOT / "tools" / "out_tutorial_verified.json"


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
    bvids = []
    for cid, items in picks.items():
        for it in items:
            if it["bvid"] not in bvids:
                bvids.append(it["bvid"])
    print("unique bvids", len(bvids), flush=True)
    for bv in bvids:
        qs = b._sign({"bvid": bv})
        raw = b._raw("https://api.bilibili.com/x/web-interface/wbi/view?" + qs,
                     referer="https://www.bilibili.com/video/" + bv)
        try:
            d = json.loads(raw)
        except Exception:
            d = {}
        if d.get("code") != 0:
            bad.append((bv, d.get("message") or raw[:60]))
            print("FAIL", bv, d.get("message") or raw[:60], flush=True)
            time.sleep(1.0)
            continue
        v = d["data"]
        dim = v.get("dimension") or {}
        verified[bv] = {
            "bvid": bv,
            "aid": v.get("aid"),
            "cid": v.get("cid"),
            "title": v.get("title"),
            "author": (v.get("owner") or {}).get("name"),
            "duration": v.get("duration"),
            "pubdate": v.get("pubdate"),
            "state": v.get("state"),
            "width": dim.get("width"),
            "height": dim.get("height"),
            "view": (v.get("stat") or {}).get("view"),
            "desc": (v.get("desc") or "")[:80],
        }
        print(f"OK {bv} {v.get('duration'):>5}s {dim.get('width')}x{dim.get('height')} "
              f"{(v.get('owner') or {}).get('name', '')[:12]:12s} {v.get('title', '')[:46]}", flush=True)
        time.sleep(0.6)
    io.open(OUT, "w", encoding="utf-8").write(json.dumps(verified, ensure_ascii=False, indent=1))
    print("verified", len(verified), "failed", len(bad), flush=True)
    for x in bad:
        print("  BAD", x, flush=True)


if __name__ == "__main__":
    main()
