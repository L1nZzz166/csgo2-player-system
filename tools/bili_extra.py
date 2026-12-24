# -*- coding: utf-8 -*-
"""补充定向搜索：对候选不足的选手 / 地图组合再搜一轮，带重试与更长间隔。"""
import io
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bili_probe as B  # noqa

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "tools" / "out_bili_extra.json"

QUERIES = [
    "Techno4K", "Techno4K集锦", "yuurih集锦", "yuurih高光", "FURIA集锦",
    "apEX小蜜蜂", "apEX名场面", "apEX指挥", "NiKo沙二", "NiKo核子", "NiKo沙鹰",
    "m0NESY沙二", "m0NESY遗迹", "m0NESY残局", "donk沙二", "donk小镇", "sh1ro沙二",
    "FalleN游乐园", "Jame游乐园", "woxic残局", "bLitz集锦", "device集锦", "broky集锦",
    "mezii集锦", "frozen集锦", "torzsi集锦", "Spinx集锦", "XANTARES集锦", "Jimpphat集锦", "flameZ集锦",
]


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    b = B.Bili()
    out = {}
    for kw in QUERIES:
        got = []
        for attempt in range(3):
            items, code = b.search(kw, 1)
            if items:
                got = items
                break
            time.sleep(3.5 + attempt * 2)
        print(f"{kw:16s} -> {len(got)}")
        out[kw] = got
        time.sleep(2.6)
    io.open(OUT, "w", encoding="utf-8").write(json.dumps(out, ensure_ascii=False, indent=1))
    print("saved", OUT)


if __name__ == "__main__":
    main()
