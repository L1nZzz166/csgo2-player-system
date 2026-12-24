# -*- coding: utf-8 -*-
"""对 out_tutorial_pool.json 的道具教学候选打分排序，打印每个点位 Top 候选供人工定稿。"""
import io
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
POOL = ROOT / "tools" / "out_tutorial_pool.json"

MAP_ALIASES = {
    "mirage": ["荒漠迷城", "米垃圾", "迷城", "mirage"],
    "inferno": ["炼狱小镇", "小镇", "inferno"],
    "nuke": ["核子危机", "核子", "nuke"],
    "ancient": ["远古遗迹", "遗迹", "ancient"],
    "anubis": ["阿努比斯", "anubis"],
    "dust2": ["炙热沙城", "沙二", "沙2", "dust2", "d2"],
    "train": ["列车停放站", "列车", "火车", "train"],
    "overpass": ["死亡游乐园", "游乐园", "overpass"],
}
CALLOUT_KEYS = {
    "mirage-a-site": ["a点", "a 点", "a包点", "a包"], "mirage-connector": ["拱门", "连接", "connector", "jungle", "跳台"],
    "mirage-mid": ["中路", "vip", "窗口", "mid"], "mirage-b-site": ["b点", "b 点", "b包点", "b包"], "mirage-b-apps": ["b小", "公寓", "下水道", "apps"],
    "inferno-a-site": ["a点", "a 点", "a包点", "a包"], "inferno-apps": ["二楼", "公寓", "apps"],
    "inferno-banana": ["香蕉道", "香蕉", "banana"], "inferno-b-site": ["b点", "b 点", "b包点", "b包"], "inferno-mid": ["连接", "中路", "传送", "mid"],
    "nuke-a-site": ["a点", "a 点", "a包点", "a包", "正门", "黄房"], "nuke-outside": ["外场", "outside"], "nuke-ramp": ["黄房", "三楼", "ramp"],
    "nuke-lobby": ["匪厅", "大厅", "铁门", "lobby"], "nuke-b-site": ["b点", "b 点", "b包点", "b包"],
    "ancient-a-site": ["a点", "a 点", "a包点", "a包"], "ancient-a-hall": ["长廊", "a厅", "hall"], "ancient-mid": ["中路", "桥下", "mid"],
    "ancient-b-site": ["b点", "b 点", "b包点", "b包"], "ancient-t-ramp": ["匪口", "斜坡", "ramp"],
    "anubis-a-site": ["a点", "a 点", "a包点", "a包"], "anubis-mid": ["中路", "桥", "mid"], "anubis-water": ["水下", "水", "water"],
    "anubis-b-site": ["b点", "b 点", "b包点", "b包"], "anubis-b-door": ["b门", "b 门", "连接", "door"],
    "dust2-a-site": ["a点", "a 点", "a包点", "a包"], "dust2-long": ["a大", "a 大", "long"], "dust2-mid": ["中门", "中路", "mid"],
    "dust2-b-site": ["b点", "b 点", "b包点", "b包"], "dust2-tunnels": ["b洞", "b 洞", "隧道"],
    "train-a-site": ["a点", "a 点", "a包点", "a包"], "train-outside": ["外场", "匪口", "outside"], "train-ivy": ["绿通", "ivy", "连接"],
    "train-b-hall": ["b厅", "b 厅", "hall"], "train-b-site": ["b点", "b 点", "b包点", "b包"],
    "overpass-a-site": ["a点", "a 点", "a包点", "a包"], "overpass-toilets": ["厕所", "toilet"], "overpass-water": ["下水道", "水道", "water"],
    "overpass-b-site": ["b点", "b 点", "b包点", "b包"], "overpass-bank": ["工地", "银行", "bank"],
}
GOOD = ["教学", "道具", "烟", "闪", "火", "雷", "扔", "投掷", "爆弹", "点位", "技巧", "必学", "学会", "封烟", "瞬爆", "单向", "燃烧", "手雷", "小心", "全套"]
BAD = ["集锦", "高光", "击杀", "残局", "名场面", "搞笑", "整活", "直播", "录播", "复盘", "皮肤", "开箱", "外挂", "身法", "报点", "英文", "国际服", "检测", "手持", "参数", "设置", "灵敏度", "职业选手", "major", "反杀", "五杀", "四杀", "三杀", "1v", "教学视频搬运", "音乐", "跳舞"]


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    pool = json.load(io.open(POOL, encoding="utf-8"))
    for cid, items in pool.items():
        slug = cid.split("-")[0]
        keys = CALLOUT_KEYS.get(cid, [])
        rows = []
        for it in items:
            t = (it["title"] or "").lower()
            s = 0
            if any(k.lower() in t for k in MAP_ALIASES.get(slug, [])):
                s += 3
            if any(k in t for k in keys):
                s += 5
            s += min(6, 2 * sum(1 for w in GOOD if w in t))
            s -= 3 * sum(1 for w in BAD if w.lower() in t)
            d = it.get("duration") or 0
            if 15 <= d <= 1200:
                s += 2
            elif d < 10 or d > 1800:
                s -= 4
            s += min(2, math.log10(max(1, it.get("play") or 1)) * 0.35)
            rows.append((s, it))
        rows.sort(key=lambda x: (-x[0], -(x[1].get("play") or 0)))
        print(f"\n## {cid}  pool={len(items)}")
        for s, it in rows[:6]:
            print(f"  {s:5.1f} {it['bvid']} {it['duration']:5d}s play={it['play']:>8d} {(it['author'] or '')[:12]:12s} | {it['title'][:60]}")


if __name__ == "__main__":
    main()
