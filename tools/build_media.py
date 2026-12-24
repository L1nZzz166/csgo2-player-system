# -*- coding: utf-8 -*-
import json, re, os, io, time, urllib.request, concurrent.futures, hashlib
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(r'E:/csgo赛事观赛系统')
CACHE = Path(r'E:/vmware-csgo/media_probe')
PLAYERS = json.load(open(CACHE / 'prosettings_players.json', encoding='utf-8'))

# 最终 36 队 188 名选手昵称 -> prosettings slug（与 seed_data.py 保持一致）
SLUG_MAP = json.load(open(CACHE / 'player_slug_map.json', encoding='utf-8'))
SLUG_MAP['SL1M'] = 'sl1m3'
SLUG_MAP['device'] = 'dev1ce'
SLUG_MAP['huNter-'] = 'hunter'
SLUG_MAP['slaxz-'] = 'slaxz'
# 清理错误映射
for k, v in list(SLUG_MAP.items()):
    if v is None:
        raise SystemExit(f'missing slug for {k}')

OUT_PLAYERS = ROOT / 'frontend' / 'public' / 'media' / 'players'
OUT_MAPS = ROOT / 'frontend' / 'public' / 'media' / 'maps'
UNI_MAPS = ROOT / 'uniapp' / 'static' / 'maps'
for d in (OUT_PLAYERS, OUT_MAPS, UNI_MAPS):
    d.mkdir(parents=True, exist_ok=True)

UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36'

def fetch(url, timeout=40, retries=3):
    last = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': '*/*'})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as ex:
            last = ex
            time.sleep(1.5 * (attempt + 1))
    raise last

def process_player(nick, slug):
    out = OUT_PLAYERS / f'{slug}.webp'
    if out.exists() and out.stat().st_size > 2000:
        return nick, slug, 'cached'
    info = PLAYERS[slug]
    raw = fetch(info['image'])
    im = Image.open(io.BytesIO(raw)).convert('RGBA')
    # 统一放大到 400x400 画布（部分源图尺寸可能不同）
    if im.size != (400, 400):
        canvas = Image.new('RGBA', (400, 400), (0, 0, 0, 0))
        im.thumbnail((400, 400), Image.LANCZOS)
        canvas.alpha_composite(im, ((400 - im.width)//2, (400 - im.height)//2))
        im = canvas
    a = im.getchannel('A')
    mask = a.point(lambda v: 255 if v > 20 else 0)
    bbox = mask.getbbox() or (0, 0, 400, 400)
    top = bbox[1]; h = bbox[3] - bbox[1]
    head_h = max(1, int(h * 0.26))
    hm = mask.crop((bbox[0], top, bbox[2], top + head_h))
    hb = hm.getbbox() or (0, 0, bbox[2]-bbox[0], head_h)
    cx = bbox[0] + (hb[0] + hb[2]) // 2
    hw = hb[2] - hb[0]
    side = int(max(hw * 1.75, 150))
    side = min(side, 400)
    x0 = max(0, min(400 - side, cx - side // 2))
    y0 = max(0, min(400 - side, top - 6))
    face = im.crop((x0, y0, x0 + side, y0 + side)).resize((300, 300), Image.LANCZOS)
    face.save(out, 'WEBP', quality=86, method=6)
    return nick, slug, f'ok {out.stat().st_size}'

def build_maps():
    mapping = {
        'mirage': 'Mirage', 'inferno': 'Inferno', 'nuke': 'Nuke', 'ancient': 'Ancient',
        'anubis': 'Anubis', 'dust2': 'Dust2', 'train': 'Train', 'overpass': 'Overpass',
    }
    for slug, name in mapping.items():
        icon = Image.open(CACHE / 'maps' / f'{name}_icon.png').convert('RGBA').resize((256, 256), Image.LANCZOS)
        icon.save(OUT_MAPS / f'{slug}_icon.png', optimize=True)
        uni_icon = icon.resize((128, 128), Image.LANCZOS)
        uni_icon.save(UNI_MAPS / f'{slug}_icon.png', optimize=True)
        radar = Image.open(CACHE / 'maps' / f'{name}_radar.png').convert('RGBA').resize((768, 768), Image.LANCZOS)
        radar.save(OUT_MAPS / f'{slug}_radar.png', optimize=True)
    print('maps done')

def main():
    build_maps()
    tasks = sorted(set((n, s) for n, s in SLUG_MAP.items()))
    ok = fail = 0
    with concurrent.futures.ThreadPoolExecutor(8) as ex:
        futs = {ex.submit(process_player, n, s): (n, s) for n, s in tasks}
        for fut in concurrent.futures.as_completed(futs):
            n, s = futs[fut]
            try:
                _, _, msg = fut.result()
                ok += 1
                if not msg.startswith('ok') and not msg.startswith('cached'):
                    print('?', n, s, msg)
            except Exception as ex:
                fail += 1
                print('FAIL', n, s, repr(ex))
    print('players ok', ok, 'fail', fail)
    # 生成后端媒体映射模块
    lines = ['# -*- coding: utf-8 -*-', '"""选手头像映射：真实选手照片，来源 prosettings.net 公开头像（按昵称一一对应）。"""', '', 'PLAYER_AVATARS = {']
    for nick in sorted(SLUG_MAP):
        slug = SLUG_MAP[nick]
        lines.append(f'    {nick!r}: "/media/players/{slug}.webp",')
    lines.append('}')
    lines.append('')
    (ROOT / 'backend' / 'apps' / 'core' / 'media_assets.py').write_text('\n'.join(lines), encoding='utf-8')
    print('wrote media_assets.py', len(SLUG_MAP))

if __name__ == '__main__':
    main()
