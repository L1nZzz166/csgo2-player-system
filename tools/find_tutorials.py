# -*- coding: utf-8 -*-
"""B 站检索「点位道具教学」视频候选（按 40 个点位定向查询），输出 out_tutorial_pool.json。"""
import io
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bili_probe as B  # noqa

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "tools" / "out_tutorial_pool.json"

# callout_id -> 检索词（避免空格，规避 B 站搜索风控）
QUERIES = {
    # mirage
    "mirage-a-site": ["米垃圾A点烟", "荒漠迷城A点道具", "mirageA点爆弹"],
    "mirage-connector": ["米垃圾拱门烟", "荒漠迷城连接烟", "miragejungle烟"],
    "mirage-mid": ["米垃圾中路烟", "荒漠迷城中路道具", "miragevip烟"],
    "mirage-b-site": ["米垃圾B点烟", "荒漠迷城B点道具", "mirageB点爆弹"],
    "mirage-b-apps": ["米垃圾B小道", "荒漠迷城下水道烟", "mirageB公寓"],
    # inferno
    "inferno-a-site": ["小镇A点烟", "炼狱小镇A点道具", "infernoA点爆弹"],
    "inferno-apps": ["小镇二楼烟", "炼狱小镇二楼道具", "inferno二楼闪"],
    "inferno-banana": ["香蕉道火", "炼狱小镇香蕉道道具", "inferno香蕉道教学"],
    "inferno-b-site": ["小镇B点烟", "炼狱小镇B点道具", "infernoB点爆弹"],
    "inferno-mid": ["小镇连接烟", "炼狱小镇中路道具", "inferno连接闪"],
    # nuke
    "nuke-a-site": ["nukeA点烟", "核子危机A点道具", "核子危机正门烟"],
    "nuke-outside": ["nuke外场烟", "核子危机外场道具", "nuke一线烟"],
    "nuke-ramp": ["nuke黄房烟", "核子危机黄房道具", "nuke三楼烟"],
    "nuke-lobby": ["nuke匪厅烟", "核子危机铁门烟", "nuke大厅道具"],
    "nuke-b-site": ["nukeB点烟", "核子危机B点道具", "nukeB点爆弹"],
    # ancient
    "ancient-a-site": ["遗迹A点烟", "远古遗迹A点道具", "ancientA点爆弹"],
    "ancient-a-hall": ["遗迹长廊烟", "远古遗迹A厅道具", "ancientA厅闪"],
    "ancient-mid": ["遗迹中路烟", "远古遗迹中路道具", "ancient中路闪"],
    "ancient-b-site": ["遗迹B点烟", "远古遗迹B点道具", "ancientB点爆弹"],
    "ancient-t-ramp": ["遗迹匪口烟", "远古遗迹匪口道具", "ancient斜坡烟"],
    # anubis
    "anubis-a-site": ["阿努比斯A点烟", "阿努比斯A点道具", "anubisA点爆弹"],
    "anubis-mid": ["阿努比斯中路烟", "阿努比斯桥下道具", "anubis中路闪光"],
    "anubis-water": ["阿努比斯水下烟", "阿努比斯水道具", "anubis水下教学"],
    "anubis-b-site": ["阿努比斯B点烟", "阿努比斯B点道具", "anubisB点爆弹"],
    "anubis-b-door": ["阿努比斯B门", "阿努比斯B连接烟", "anubisB门道具"],
    # dust2
    "dust2-a-site": ["沙二A点烟", "沙二A点道具", "dust2A点爆弹"],
    "dust2-long": ["沙二A大烟", "沙二A大道具", "dust2A大过点烟"],
    "dust2-mid": ["沙二中门烟", "沙二中路道具", "dust2中门闪"],
    "dust2-b-site": ["沙二B点烟", "沙二B点道具", "dust2B点爆弹"],
    "dust2-tunnels": ["沙二B洞火", "沙二B洞道具", "dust2B洞烟"],
    # train
    "train-a-site": ["火车A点烟", "列车停放站A点道具", "trainA点爆弹"],
    "train-outside": ["火车外场烟", "列车停放站外场道具", "train绿通"],
    "train-ivy": ["火车绿通烟", "列车停放站绿通道具", "train绿通火"],
    "train-b-hall": ["火车B厅烟", "列车停放站B厅道具", "trainB厅闪"],
    "train-b-site": ["火车B点烟", "列车停放站B点道具", "trainB点爆弹"],
    # overpass
    "overpass-a-site": ["游乐园A点烟", "死亡游乐园A点道具", "overpassA点爆弹"],
    "overpass-toilets": ["游乐园厕所烟", "死亡游乐园厕所道具", "overpass厕所闪"],
    "overpass-water": ["游乐园下水道烟", "死亡游乐园下水道道具", "overpass水道闪"],
    "overpass-b-site": ["游乐园B点烟", "死亡游乐园B点道具", "overpassB点爆弹"],
    "overpass-bank": ["游乐园B工地", "死亡游乐园工地烟", "overpass银行道具"],
}


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    b = B.Bili()
    out = {}
    for cid, kws in QUERIES.items():
        merged = {}
        for kw in kws:
            got = []
            for attempt in range(2):
                items, code = b.search(kw, 1)
                if items:
                    got = items
                    break
                time.sleep(2.5 + attempt * 2)
            print(f"{cid:20s} {kw:16s} -> {len(got)}", flush=True)
            for it in got:
                merged.setdefault(it["bvid"], it)
            time.sleep(1.8)
        out[cid] = list(merged.values())
        io.open(OUT, "w", encoding="utf-8").write(json.dumps(out, ensure_ascii=False, indent=1))
    print("saved", OUT, "callouts", len(out))


if __name__ == "__main__":
    main()
