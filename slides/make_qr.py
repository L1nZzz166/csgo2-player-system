# -*- coding: utf-8 -*-
"""重新生成汇报首页二维码并写回 slides.html。

用法：
  python slides/make_qr.py --url "http://你的公网IP/"
  python slides/make_qr.py --url "http://你的公网IP/" --html slides/slides.html

需要先 pip install segno（本机 WorkBuddy Python 已自带）。二维码默认指向演示站点，
部署完成后把 --url 换成实际公网地址或代码仓库链接即可。
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main() -> int:
    parser = argparse.ArgumentParser(description="生成汇报首页二维码并内联进 slides.html")
    parser.add_argument("--url", required=True, help="二维码跳转地址，例如 http://1.2.3.4/")
    parser.add_argument("--html", default=str(ROOT / "slides.html"), help="要写回的 HTML 路径")
    args = parser.parse_args()
    try:
        import segno
    except ImportError:
        raise SystemExit("缺少 segno，请执行: pip install segno")
    svg = segno.make(args.url, error="m").svg_inline(scale=3, dark="#0b1220", light="#ffffff", border=2)
    # 让 SVG 在 HTML 中按容器等比缩放
    import re as _re
    match = _re.search(r'<svg width="(\d+)" height="(\d+)"', svg)
    if match and "viewBox" not in svg[:200]:
        svg = svg.replace(
            match.group(0),
            f'<svg width="{match.group(1)}" height="{match.group(2)}" viewBox="0 0 {match.group(1)} {match.group(2)}"',
            1,
        )
    html_path = Path(args.html)
    html = html_path.read_text(encoding="utf-8")
    pattern = re.compile(r'<div class="qrbox">.*?</div>', re.S)
    if not pattern.search(html):
        raise SystemExit("未在 HTML 中找到 <div class=\"qrbox\"> 容器")
    html = pattern.sub('<div class="qrbox">' + svg + '</div>', html, count=1)
    html_path.write_text(html, encoding="utf-8")
    (ROOT / "qr.svg").write_text(svg, encoding="utf-8")
    print(f"已更新 {html_path}，二维码指向 {args.url}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
