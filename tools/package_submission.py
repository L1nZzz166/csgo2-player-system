# -*- coding: utf-8 -*-
"""打包期末考核提交材料。

用法（在项目根目录）：
  python tools/package_submission.py --student-id 20260001 --name 张三
  python tools/package_submission.py            # 可省略学号姓名，用默认前缀「CS-GO2玩家系统」

产物位于 submit/：
  {学号}-{姓名}-source.zip      源码 + 数据 + 文档（已排除 node_modules / .venv / 重建产物）
  {学号}-{姓名}-技术文档.docx   复制 docs/技术文档-CS：GO2玩家系统.docx（如存在）
  {学号}-{姓名}-slides.html     复制 slides/slides.html（如存在）
"""
from __future__ import annotations

import argparse
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

INCLUDE = [
    "README.md",
    "CHANGELOG.md",
    ".gitignore",
    "crawler",
    "warehouse",
    "spark-jobs",
    "streaming",
    "backend",
    "frontend",
    "uniapp",
    "deploy",
    "data",
    "docs",
    "slides",
    "tools",
    "local_app",
    "submission_upload",
]

EXCLUDE_DIRS = {
    "node_modules",
    ".venv",
    "__pycache__",
    ".git",
    "dist",
    "unpackage",
    "run",
    "state",
    "checkpoint",
    "inbox",
    ".pytest_cache",
    ".idea",
    ".vscode",
    ".probe",
    ".probe_tour",
    ".workbuddy",
}

# 本地验证产生的大体积中间产物，可用脚本/命令重建，不打进压缩包
EXCLUDE_PATHS = {
    "data/warehouse/raw_bulk.csv",
    "data/warehouse/dwd_full",
    "data/warehouse/dwd_full.csv",
    "data/warehouse/dwd_check",
    "data/warehouse/dwd_match_detail",
    "data/warehouse/_test_tdoc.docx",
    "deploy/logs",
    "backend/db.sqlite3",
    "docs/_build_tech_doc.py",
    "local_app/backend.log",
}

EXCLUDE_SUFFIX = {".pyc", ".pyo", ".miora"}


def should_skip(rel: Path) -> bool:
    posix = rel.as_posix()
    for blocked in EXCLUDE_PATHS:
        if posix == blocked or posix.startswith(blocked.rstrip("/") + "/"):
            return True
    if any(part in EXCLUDE_DIRS for part in rel.parts):
        return True
    if rel.suffix.lower() in EXCLUDE_SUFFIX:
        return True
    if rel.name == ".DS_Store":
        return True
    # 只保留 data/raw 下的原始数据，跳过批量中间 CSV 以外的临时文件
    return False


def collect_files() -> list[Path]:
    files: list[Path] = []
    for name in INCLUDE:
        path = ROOT / name
        if not path.exists():
            continue
        if path.is_file():
            files.append(path)
            continue
        for child in sorted(path.rglob("*")):
            if child.is_file():
                files.append(child)
    return files


def build_zip(target: Path) -> tuple[int, int]:
    total = 0
    count = 0
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for file in collect_files():
            rel = file.relative_to(ROOT)
            if should_skip(rel):
                continue
            arcname = Path("csgo2-player-system") / rel
            zf.write(file, arcname.as_posix())
            count += 1
            total += file.stat().st_size
    return count, total


def main() -> int:
    parser = argparse.ArgumentParser(description="打包期末考核提交材料")
    parser.add_argument("--student-id", default="CS-GO2玩家系统", help="学号（默认 CS-GO2玩家系统）")
    parser.add_argument("--name", default="", help="姓名（可省略）")
    parser.add_argument("--output-dir", default=str(ROOT / "submit"), help="输出目录")
    args = parser.parse_args()

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    prefix = f"{args.student_id}-{args.name}" if args.name else args.student_id

    zip_path = out_dir / f"{prefix}-source.zip"
    count, total = build_zip(zip_path)
    size_mb = zip_path.stat().st_size / 1024 / 1024
    print(f"[zip] {zip_path} | {count} 个文件 | 原始 {total / 1024 / 1024:.1f} MB | 压缩后 {size_mb:.1f} MB")

    docx = ROOT / "docs" / "技术文档-CS：GO2玩家系统.docx"
    if docx.exists():
        docx_out = out_dir / f"{prefix}-技术文档.docx"
        shutil.copy2(docx, docx_out)
        print(f"[docx] {docx_out}")
    else:
        print("[warn] 未找到技术文档 docx，跳过复制")

    slides = ROOT / "slides" / "slides.html"
    if slides.exists():
        slides_out = out_dir / f"{prefix}-slides.html"
        shutil.copy2(slides, slides_out)
        print(f"[slides] {slides_out}")

    print("\n还需本人完成：")
    print("  1. 技术文档封面与 6.4 节本人总结/AI 心得、汇报封面个人信息与真实截图；")
    print("  2. 录制 3–5 分钟演示视频（脚本见 docs/demo_video_script.md），命名 学号-姓名-demo.mp4；")
    print("  3. 集群完成 YARN 提交与公网部署后，按 docs/submission_checklist.md 补齐截图和截图证据；")
    print("  4. 若 zip 超过 200MB，把数据集或视频上传网盘并把链接与提取码写入 README 说明文件。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
