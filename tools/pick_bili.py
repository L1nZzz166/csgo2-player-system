# -*- coding: utf-8 -*-
"""对 out_bili_pool.json 里的候选做粗筛打分，打印每位选手 / 每张地图的 Top 候选，便于人工挑选。"""
import io
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
POOL = ROOT / "tools" / "out_bili_pool.json"

MAP_ALIASES = {
    "mirage": ["荒漠迷城", "迷城", "米垃圾", "mirage"],
    "inferno": ["炼狱小镇", "小镇", "inferno"],
    "nuke": ["核子危机", "核子", "nuke"],
    "ancient": ["远古遗迹", "遗迹", "ancient"],
    "anubis": ["阿努比斯", "anubis"],
    "dust2": ["炙热沙城", "沙二", "沙2", "沙漠二", "沙漠2", "dust2", "dust 2", "d2"],
    "train": ["列车停放站", "列车", "火车", "train"],
    "overpass": ["死亡游乐园", "游乐园", "overpass"],
}
GOOD = ["集锦", "高光", "名场面", "残局", "击杀", "操作", "精彩", "合集", "highlight", "top", "mvp", "ace", "五杀", "四杀", "三杀", "1v", "major"]
BAD = ["教学", "道具", "点位", "跑图", "设置", "灵敏度", "材质", "按键", "音乐盒", "舞蹈", "开箱", "皮肤", "饰品", "交易", "预测", "ai", "鬼畜", "恶搞", "整活", "直播", "录播", "回放", "解说版", "pov", "第一视角", "天梯", "练枪", "准星", "外挂", "作弊", "bug", "跳舞", "唱歌", "反应", "切片", "表情包", "弹幕"]


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    pool = json.load(io.open(POOL, encoding="utf-8"))

    def pr(items, key, must_any, top=8):
        rows = []
        for it in items:
            t = (it["title"] or "").lower()
            if not any(w.lower() in t for w in must_any):
                continue
            s = 0
            s += 2 * sum(1 for w in GOOD if w in t)
            s -= 3 * sum(1 for w in BAD if w in t)
            d = it.get("duration") or 0
            if 40 <= d <= 1500:
                s += 2
            elif d < 20 or d > 3000:
                s -= 4
            s += min(2, math.log10(max(1, it.get("play") or 1)) * 0.35)
            rows.append((s, it))
        rows.sort(key=lambda x: (-x[0], -(x[1].get("play") or 0)))
        seen = set()
        out = []
        for s, it in rows:
            if it["bvid"] in seen:
                continue
            seen.add(it["bvid"])
            out.append((s, it))
            if len(out) >= top:
                break
        return out

    print("================ 选手 ================")
    for p, items in pool["players"].items():
        rows = pr(items, p, [p], 6)
        print(f"\n## {p} (pool={len(items)})")
        for s, it in rows:
            print(f"  {s:5.1f} {it['bvid']} {it['duration']:5d}s play={it['play']:>8d} {it['author'][:12]:12s} | {it['title'][:58]}")

    print("\n================ 地图 ================")
    for slug, items in pool["maps"].items():
        rows = pr(items, slug, MAP_ALIASES.get(slug, [slug]), 8)
        print(f"\n## {slug} (pool={len(items)})")
        for s, it in rows:
            print(f"  {s:5.1f} {it['bvid']} {it['duration']:5d}s play={it['play']:>8d} {it['author'][:12]:12s} | {it['title'][:58]}")


if __name__ == "__main__":
    main()
