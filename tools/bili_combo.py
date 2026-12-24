# -*- coding: utf-8 -*-
"""针对 40 条锦集做「选手+地图/点位」定向检索，输出 out_bili_combo.json。"""
import io
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bili_probe as B  # noqa

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "tools" / "out_bili_combo.json"

QUERIES = [
    # (highlight_id, [queries...])
    ("mirage-a-1", ["ZywOo荒漠迷城", "ZywOo残局"]),
    ("mirage-c-1", ["ropz荒漠迷城", "ropz绕后"]),
    ("mirage-m-1", ["NiKo荒漠迷城", "NiKo中路"]),
    ("mirage-b-1", ["donk荒漠迷城", "donk五杀"]),
    ("mirage-ba-1", ["m0NESY荒漠迷城", "m0NESY下水道"]),
    ("inferno-a-1", ["w0nderful炼狱小镇", "w0nderful残局"]),
    ("inferno-ap-1", ["mezii炼狱小镇", "mezii残局"]),
    ("inferno-ba-1", ["frozen炼狱小镇", "frozen残局"]),
    ("inferno-bs-1", ["donk炼狱小镇", "donk1v3"]),
    ("inferno-m-1", ["jL炼狱小镇", "jL残局"]),
    ("nuke-a-1", ["sh1ro核子危机", "sh1ro残局"]),
    ("nuke-o-1", ["NiKo核子危机", "NiKo三杀"]),
    ("nuke-r-1", ["b1t核子危机", "b1t五杀"]),
    ("nuke-l-1", ["apEX核子危机", "apEX突破"]),
    ("nuke-bs-1", ["torzsi核子危机", "torzsi狙击"]),
    ("ancient-a-1", ["m0NESY远古遗迹", "m0NESY残局"]),
    ("ancient-ah-1", ["Jimpphat远古遗迹", "Jimpphat长廊"]),
    ("ancient-m-1", ["Spinx远古遗迹", "Spinx中路"]),
    ("ancient-b-1", ["XANTARES远古遗迹", "XANTARES残局"]),
    ("ancient-tr-1", ["Techno远古遗迹", "TheMongolz遗迹"]),
    ("anubis-a-1", ["woxic阿努比斯", "woxic残局"]),
    ("anubis-m-1", ["kyousuke阿努比斯", "kyousuke五杀"]),
    ("anubis-w-1", ["iM阿努比斯", "iM残局"]),
    ("anubis-b-1", ["yuurih阿努比斯", "yuurih残局"]),
    ("anubis-bd-1", ["bLitz阿努比斯", "TheMongolz阿努比斯"]),
    ("dust2-a-1", ["donk炙热沙城", "donk沙二"]),
    ("dust2-l-1", ["ZywOo炙热沙城", "ZywOo沙二"]),
    ("dust2-m-1", ["NiKo沙二", "NiKo穿射"]),
    ("dust2-b-1", ["sh1ro沙二", "sh1ro炙热沙城"]),
    ("dust2-t-1", ["yuurih沙二", "yuurih炙热沙城"]),
    ("train-a-1", ["device列车", "device残局"]),
    ("train-out-1", ["broky列车", "broky对狙"]),
    ("train-ivy-1", ["Twistzz列车", "Twistzz残局"]),
    ("train-bh-1", ["torzsi列车", "torzsi残局"]),
    ("train-bs-1", ["FalleN列车", "FalleN残局"]),
    ("overpass-a-1", ["ropz游乐园", "ropz残局"]),
    ("overpass-to-1", ["flameZ游乐园", "flameZ残局"]),
    ("overpass-w-1", ["FalleN游乐园", "FalleN狙击"]),
    ("overpass-b-1", ["Jimpphat游乐园", "Jimpphat残局"]),
    ("overpass-bank-1", ["Jame游乐园", "Jame银行"]),
]


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    b = B.Bili()
    out = {}
    for hid, kws in QUERIES:
        merged = {}
        for kw in kws:
            items, code = b.search(kw, 1)
            print(f"{hid:15s} {kw:18s} -> {code} {len(items)}")
            for it in items:
                merged.setdefault(it["bvid"], it)
            time.sleep(2.0)
        out[hid] = list(merged.values())
    io.open(OUT, "w", encoding="utf-8").write(json.dumps(out, ensure_ascii=False, indent=1))
    print("saved", OUT)


if __name__ == "__main__":
    main()
