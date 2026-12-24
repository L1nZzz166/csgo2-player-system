# -*- coding: utf-8 -*-
"""B 站真实视频检索 + 详情校验（WBI 签名，免登录）。

用法：
  python tools/bili_probe.py search "关键词" [--pages 2]
  python tools/bili_probe.py views BV1xx BV1yy ...
  python tools/bili_probe.py auto     # 批量按 选手 / 地图 搜，写 tools/out_bili_pool.json
"""
import argparse
import hashlib
import http.cookiejar
import io
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
POOL = ROOT / "tools" / "out_bili_pool.json"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"

MIXIN_KEY_ENC_TAB = [
    46, 47, 18, 2, 53, 8, 23, 32, 15, 50, 10, 31, 58, 3, 45, 35, 27, 43, 5, 49,
    33, 9, 42, 19, 29, 28, 14, 39, 12, 38, 41, 13, 37, 48, 7, 16, 24, 55, 40,
    61, 26, 17, 0, 1, 60, 51, 30, 4, 22, 25, 54, 21, 56, 59, 6, 63, 57, 62, 11,
    36, 20, 34, 44, 52,
]


def get_mixin_key(orig):
    return "".join(orig[i] for i in MIXIN_KEY_ENC_TAB)[:32]


class Bili:
    def __init__(self):
        self.cj = http.cookiejar.CookieJar()
        self.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.cj))
        self.op.addheaders = [("User-Agent", UA), ("Accept-Language", "zh-CN,zh;q=0.9")]
        self.mixin_key = None

    def _raw(self, url, referer="https://www.bilibili.com/", timeout=15, tries=3):
        last = None
        for i in range(tries):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": referer,
                                                           "Accept-Language": "zh-CN,zh;q=0.9"})
                return self.op.open(req, timeout=timeout).read().decode("utf-8", "replace")
            except Exception as e:  # noqa
                last = e
                time.sleep(1.2 + i * 1.5)
        return json.dumps({"code": -1, "message": str(last)})

    def init(self):
        if self.mixin_key:
            return
        self._raw("https://www.bilibili.com/")
        d = json.loads(self._raw("https://api.bilibili.com/x/web-interface/nav"))
        wbi = (d.get("data") or {}).get("wbi_img") or {}
        img = wbi.get("img_url", "").rsplit("/", 1)[-1].split(".")[0]
        sub = wbi.get("sub_url", "").rsplit("/", 1)[-1].split(".")[0]
        self.mixin_key = get_mixin_key(img + sub)
        time.sleep(0.4)

    def _sign(self, params):
        p = dict(params)
        p["wts"] = int(time.time())
        p = dict(sorted(p.items()))
        p = {k: "".join(ch for ch in str(v) if ch not in "!'()*") for k, v in p.items()}
        q = urllib.parse.urlencode(p)
        p["w_rid"] = hashlib.md5((q + self.mixin_key).encode()).hexdigest()
        return urllib.parse.urlencode(p)

    def search(self, keyword, page=1):
        self.init()
        # 注意：带 page_size 会触发风控（返回 v_voucher 无结果），用默认 20 条/页
        qs = self._sign({"search_type": "video", "keyword": keyword, "page": page})
        url = "https://api.bilibili.com/x/web-interface/wbi/search/type?" + qs
        d = json.loads(self._raw(url, referer="https://search.bilibili.com/all?keyword=" + urllib.parse.quote(keyword)))
        if d.get("code") != 0:
            return [], d.get("code")
        out = []
        for x in (d.get("data") or {}).get("result") or []:
            if not x.get("bvid"):
                continue
            out.append({
                "bvid": x.get("bvid"),
                "title": re.sub(r"<[^>]+>", "", x.get("title") or ""),
                "author": x.get("author"),
                "duration": parse_dur(x.get("duration")),
                "play": x.get("play") or 0,
                "pubdate": x.get("pubdate") or 0,
                "desc": (x.get("description") or "")[:110],
            })
        return out, 0

    def view(self, bvid):
        d = json.loads(self._raw("https://api.bilibili.com/x/web-interface/view?bvid=" + bvid))
        if d.get("code") != 0:
            return {"bvid": bvid, "error": d.get("message") or "fail"}
        v = d["data"]
        return {
            "bvid": bvid,
            "aid": v.get("aid"),
            "cid": v.get("cid"),
            "title": v.get("title"),
            "owner": (v.get("owner") or {}).get("name"),
            "duration": v.get("duration"),
            "pubdate": v.get("pubdate"),
            "desc": (v.get("desc") or "")[:120],
            "tname": v.get("tname"),
            "tname_v2": v.get("tname_v2"),
            "videos": v.get("videos"),
            "dimension": v.get("dimension"),
            "state": v.get("state"),
            "stat": {k: (v.get("stat") or {}).get(k) for k in ("view", "like", "favorite", "reply")},
        }


def parse_dur(s):
    try:
        sec = 0
        for p in str(s or "0:0").split(":"):
            sec = sec * 60 + int(p)
        return sec
    except Exception:
        return 0


MAP_CN = {"mirage": "荒漠迷城", "inferno": "炼狱小镇", "nuke": "核子危机", "ancient": "远古遗迹",
          "anubis": "阿努比斯", "dust2": "炙热沙城", "train": "列车停放站", "overpass": "死亡游乐园"}


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd")
    p1 = sub.add_parser("search")
    p1.add_argument("kw")
    p1.add_argument("--pages", type=int, default=1)
    p2 = sub.add_parser("views")
    p2.add_argument("bvids", nargs="+")
    sub.add_parser("auto")
    args = ap.parse_args()
    b = Bili()
    if args.cmd == "search":
        for pg in range(1, args.pages + 1):
            items, code = b.search(args.kw, pg)
            print(f"-- page {pg} code={code} count={len(items)}")
            for it in items:
                print(f"{it['bvid']}  {it['duration']:5d}s  {it['play']:>9d}  {(it['author'] or '')[:14]:14s}  {it['title']}")
            time.sleep(1.0)
    elif args.cmd == "views":
        for bv in args.bvids:
            v = b.view(bv)
            if "error" in v:
                print(bv, "ERR", v["error"])
            else:
                dim = v.get("dimension") or {}
                print(f"{bv}  {v['duration']}s  {dim.get('width')}x{dim.get('height')}  {v['title']} || {v['owner']} || {v['tname']} || view={v['stat']['view']} || {v['desc'][:50]}")
            time.sleep(0.4)
    elif args.cmd == "auto":
        data = json.load(io.open(ROOT / "backend/apps/core/data/map_highlights.json", encoding="utf-8"))
        players = []
        for slug, spots in data["maps"].items():
            for cid, hs in spots.items():
                for h in hs:
                    if h["player"] not in players:
                        players.append(h["player"])
        pool = {"players": {}, "maps": {}}
        for p in players:
            merged = {}
            for kw in [f"{p}集锦", f"{p}高光", f"{p}名场面"]:
                items, code = b.search(kw, 1)
                print("search", kw, "->", code, len(items))
                for it in items:
                    merged.setdefault(it["bvid"], it)
                time.sleep(2.0)
            pool["players"][p] = list(merged.values())
        for slug, cn in MAP_CN.items():
            merged = {}
            for kw in [f"{cn}集锦", f"CS2{cn}高光"]:
                items, code = b.search(kw, 1)
                print("search", kw, "->", code, len(items))
                for it in items:
                    merged.setdefault(it["bvid"], it)
                time.sleep(2.0)
            pool["maps"][slug] = list(merged.values())
        io.open(POOL, "w", encoding="utf-8").write(json.dumps(pool, ensure_ascii=False, indent=1))
        print("saved", POOL, "players", len(pool["players"]), "maps", len(pool["maps"]))


if __name__ == "__main__":
    main()
