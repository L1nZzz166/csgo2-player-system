# -*- coding: utf-8 -*-
"""v1.23.0 现役名单头像构建：为 2026-12-19 核对后的新选手补齐头像。

来源：
  * HLTV 选手 bodyshot（img-cdn.hltv.org，经云端服务器下载，透明底半身像，头部裁切）
  * prosettings.net 公开头像（deko / s1zzi / jerry / gtw）
  * Liquipedia 选手页照片（CC-BY-SA，DarkMeister / DANK1NG / Martinez / V$m，手工框选人脸）
  * Trash 暂无公开照片：生成深色字母徽标占位

输出：frontend/public/media/players/<昵称小写>.webp（300x300 RGBA WebP）
"""

import json
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(r"E:/csgo赛事观赛系统")
SRC = Path(r"E:/vmware-csgo/avatar_src_v123")
OUT = ROOT / "frontend" / "public" / "media" / "players"

import sys

sys.path.insert(0, str(ROOT / "tools"))
from build_schedule_avatars import crop_cutout, crop_square  # noqa: E402

# 昵称 -> 源文件（prosettings 透明底头像）
PROSETTINGS = {
    "deko": SRC / "prosettings" / "deko",
    "s1zzi": SRC / "prosettings" / "s1zzi",
    "jerry": SRC / "prosettings" / "jerry",
    "gtw": SRC / "prosettings" / "gtw.png",
}

# 昵称 -> (Liquipedia 照片, 人脸中心 x, 人脸中心 y, 裁切边长)
LIQUIPEDIA = {
    "DarkMeister": ("darkmeister.jpg", 500, 235, 300),
    "DANK1NG": ("danking.jpg", 710, 410, 470),
    "Martinez": ("martinez.jpg", 520, 240, 330),
    "v$m": ("vsm-lp.jpg", 415, 275, 320),
}

MONOGRAM = {"Trash": "T"}


def file_stem(nick):
    stem = re.sub(r"[^a-z0-9_-]", "", nick.lower().replace("$", "s"))
    return stem or "player"


def save_avatar(nick, im):
    out = OUT / ("%s.webp" % file_stem(nick))
    im.resize((300, 300), Image.LANCZOS).save(out, "WEBP", quality=86, method=6)
    return out


def make_monogram(letter):
    size = 300
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)
    for y in range(size):
        t = y / float(size - 1)
        color = (int(18 + 14 * t), int(30 + 22 * t), int(46 + 30 * t), 255)
        draw.line([(0, y), (size, y)], fill=color)
    draw.ellipse([3, 3, size - 4, size - 4], outline=(0, 212, 200, 230), width=6)
    font = None
    for path in (r"C:/Windows/Fonts/arialbd.ttf", r"C:/Windows/Fonts/segoeuib.ttf"):
        try:
            font = ImageFont.truetype(path, 150)
            break
        except Exception:
            continue
    if font is None:
        font = ImageFont.load_default()
    box = draw.textbbox((0, 0), letter, font=font)
    w, h = box[2] - box[0], box[3] - box[1]
    draw.text(((size - w) / 2 - box[0], (size - h) / 2 - box[1]), letter, font=font, fill=(235, 246, 255, 255))
    # 裁成圆形
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, size - 1, size - 1], fill=255)
    im.putalpha(mask)
    return im


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    done = []

    plan = json.load(open(r"E:/vmware-csgo/hltv_avatar_plan_v123.json", encoding="utf-8"))
    for item in plan:
        src = SRC / "hltv_idx" / ("%03d.png" % item["i"])
        done.append((item["nick"], save_avatar(item["nick"], crop_cutout(src))))

    for nick, src in PROSETTINGS.items():
        done.append((nick, save_avatar(nick, crop_cutout(src))))

    for nick, (fname, cx, cy, side) in LIQUIPEDIA.items():
        done.append((nick, save_avatar(nick, crop_square(SRC / "liquipedia" / fname, cx, cy, side))))

    for nick, letter in MONOGRAM.items():
        done.append((nick, save_avatar(nick, make_monogram(letter))))

    for nick, out in done:
        print("%-14s -> %-18s %6d B" % (nick, out.name, out.stat().st_size))
    print("built", len(done), "avatars")


if __name__ == "__main__":
    main()
