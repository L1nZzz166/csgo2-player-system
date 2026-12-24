# -*- coding: utf-8 -*-
"""真实赛程（2026-12-17 ~ 12-19）新增选手头像构建脚本。

来源：
  * prosettings.net 公开选手头像（与 tools/build_media.py 同源）
  * ZOWIE eXTREMESLAND 2026 官方赛事阵容海报（csgo.com.hk 赛事前瞻，裁切人脸）
  * Liquipedia 选手页照片（CC-BY-SA，裁切人脸）

输出：
  * frontend/public/media/players/<昵称小写>.webp（300x300，供 /media/players/ 静态服务）
"""

from pathlib import Path

from PIL import Image

ROOT = Path(r"E:/csgo赛事观赛系统")
SRC = Path(r"E:/vmware-csgo/media_probe/schedule_avatars")
OUT = ROOT / "frontend" / "public" / "media" / "players"

# 昵称 -> prosettings 缓存文件名（不含扩展名）
PROSETTINGS = {
    "Efire": "efire",
    "ICY": "icy",
    "INS": "ins",
    "L1haNg": "l1hang",
    "MiQ": "miq",
    "ROUX": "roux",
    "Vexite": "vexite",
    "XigN": "xign",
    "Zero": "zero",
    "adeX": "adex",
    "aliStair": "alistair",
    "asap": "asap",
    "cool4st": "cool4st",
    "erkaSt": "erkast",
    "fury5k": "fury5k",
    "neaLaN": "nealan",
    "nettik": "nettik",
    "sk0R": "sk0r",
    "tikuak": "tikuak",
    "xerolte": "xerolte",
    "yAmi": "yami",
}

# 昵称 -> (海报文件, 人脸中心 x, 人脸中心 y, 裁切边长) —— 820x500 官方阵容海报
POSTERS = {
    "Aceari": ("roster_20.png", 262, 215, 135),
    "HenX": ("roster_20.png", 402, 208, 140),
    "anotherrr": ("roster_20.png", 553, 210, 140),
    "stratefly": ("roster_21.png", 540, 104, 118),
    "tasman": ("roster_21.png", 410, 205, 135),
    "Pump": ("roster_21.png", 552, 210, 140),
}

# 昵称 -> (照片文件, 人脸中心 x, 人脸中心 y, 裁切边长)
LIQUIPEDIA = {
    "PokemoN": ("PokemoN.jpg", 272, 190, 330),
    "Rate": ("Rate.jpg", 288, 172, 280),
    "Shadiy": ("Shadiy.jpg", 405, 120, 230),
}


def crop_cutout(path):
    """prosettings 透明底半身像：沿用 build_media.py 的头部裁切策略（400x400 原图）。"""
    im = Image.open(path).convert("RGBA")
    a = im.getchannel("A")
    mask = a.point(lambda v: 255 if v > 20 else 0)
    bbox = mask.getbbox() or (0, 0, im.width, im.height)
    top = bbox[1]
    h = bbox[3] - bbox[1]
    head_h = max(1, int(h * 0.26))
    hm = mask.crop((bbox[0], top, bbox[2], top + head_h))
    hb = hm.getbbox() or (0, 0, bbox[2] - bbox[0], head_h)
    cx = bbox[0] + (hb[0] + hb[2]) // 2
    hw = hb[2] - hb[0]
    side = int(max(hw * 1.75, 150))
    side = min(side, min(im.width, im.height))
    x0 = max(0, min(im.width - side, cx - side // 2))
    y0 = max(0, min(im.height - side, top - 6))
    return im.crop((x0, y0, x0 + side, y0 + side))


def crop_square(path, cx, cy, side, fill_bg=False):
    im = Image.open(path).convert("RGBA")
    x0 = max(0, min(im.width - side, cx - side // 2))
    y0 = max(0, min(im.height - side, cy - side // 2))
    box = im.crop((x0, y0, x0 + side, y0 + side))
    if fill_bg:
        # 不透明照片补成正方形时按原尺寸裁切后无需补边；仅边界不足时用深色填充
        canvas = Image.new("RGBA", (side, side), (18, 22, 32, 255))
        canvas.alpha_composite(box, (0, 0))
        box = canvas
    return box


def save_avatar(nick, im):
    out = OUT / f"{nick.lower()}.webp"
    im.resize((300, 300), Image.LANCZOS).save(out, "WEBP", quality=86, method=6)
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    done = []
    for nick, stem in PROSETTINGS.items():
        src = next((SRC / "prosettings").glob(f"{stem}.*"))
        done.append((nick, save_avatar(nick, crop_cutout(src))))
    for nick, (fname, cx, cy, side) in POSTERS.items():
        done.append((nick, save_avatar(nick, crop_square(SRC / "posters" / fname, cx, cy, side))))
    for nick, (fname, cx, cy, side) in LIQUIPEDIA.items():
        done.append((nick, save_avatar(nick, crop_square(SRC / "liquipedia" / fname, cx, cy, side))))
    for nick, out in done:
        print(f"{nick:12s} -> {out.name} ({out.stat().st_size} B)")
    print("built", len(done), "avatars")


if __name__ == "__main__":
    main()
