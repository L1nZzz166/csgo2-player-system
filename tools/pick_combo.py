# -*- coding: utf-8 -*-
"""对 out_bili_combo.json 定向候选排序，打印每条锦集的 Top 候选。"""
import io
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import pick_bili as P  # noqa

MAP_ALIASES = P.MAP_ALIASES
GOOD = ["集锦", "高光", "名场面", "残局", "击杀", "操作", "精彩", "合集", "highlight", "top", "mvp", "ace", "五杀", "四杀", "三杀", "1v", "major", "封神", "逆天"]
BAD = ["教学", "道具", "点位", "跑图", "设置", "灵敏度", "材质", "按键", "音乐盒", "舞蹈", "开箱", "皮肤", "饰品", "交易", "预测", "鬼畜", "恶搞", "整活", "直播", "录播", "回放", "解说版", "练枪", "准星", "外挂", "作弊", "bug", "跳舞", "唱歌", "切片", "表情包", "弹幕", "采访", "转会", "新闻", "资讯", "排行", "盘点", "十大", "top20", "top10", "TOP10", "TOP20", "选手TOP", "年度选手"]


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    data = json.load(io.open(ROOT / "backend/apps/core/data/map_highlights.json", encoding="utf-8"))
    meta = {}
    for slug, spots in data["maps"].items():
        for cid, hs in spots.items():
            for h in hs:
                meta[h["id"]] = (h["player"], slug)
    combo = json.load(io.open(ROOT / "tools/out_bili_combo.json", encoding="utf-8"))
    for hid, items in combo.items():
        player, slug = meta[hid]
        rows = []
        for it in items:
            t = (it["title"] or "").lower()
            s = 0
            if player.lower() in t:
                s += 6
            if any(w.lower() in t for w in MAP_ALIASES.get(slug, [])):
                s += 5
            s += 2 * sum(1 for w in GOOD if w.lower() in t)
            s -= 3 * sum(1 for w in BAD if w.lower() in t)
            d = it.get("duration") or 0
            if 30 <= d <= 1200:
                s += 2
            elif d < 20 or d > 2400:
                s -= 4
            s += min(2, math.log10(max(1, it.get("play") or 1)) * 0.35)
            rows.append((s, it))
        rows.sort(key=lambda x: (-x[0], -(x[1].get("play") or 0)))
        print(f"\n## {hid}  {player}  ({slug})  pool={len(items)}")
        for s, it in rows[:5]:
            print(f"  {s:5.1f} {it['bvid']} {it['duration']:5d}s play={it['play']:>8d} {(it['author'] or '')[:12]:12s} | {it['title'][:62]}")


if __name__ == "__main__":
    main()
