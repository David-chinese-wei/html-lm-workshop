#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
下载并准备 ScreenBench 数据集（截图 + HTML 配对，1000 对）。

用法:
    python data/prepare_screenbench.py

输出:
    data/raw/screenbench/images/0001.png ...
    data/raw/screenbench/htmls/0001.html ...

依赖:
    pip install huggingface_hub
"""
import os
import sys
import zipfile
from pathlib import Path

try:
    from huggingface_hub import hf_hub_download
except ImportError:
    print("请先安装: pip install huggingface_hub")
    sys.exit(1)

REPO_ID = "Leigest/ScreenCoder"   # ScreenBench 数据集所在 repo
OUT_DIR = Path(__file__).parent / "raw" / "screenbench"
CACHE_DIR = Path(__file__).parent / "cache"


def download_archives():
    """下载 image.zip 和 HTML.zip。"""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    paths = {}
    for fname in ["image.zip", "HTML.zip"]:
        print(f"[下载] {fname} ...")
        p = hf_hub_download(
            repo_id=REPO_ID,
            filename=fname,
            cache_dir=str(CACHE_DIR),
        )
        paths[fname] = p
        print(f"  -> {p} ({os.path.getsize(p)/1024/1024:.1f} MB)")
    return paths


def pair_and_extract(paths):
    """解压并按 stem 配对，统一编号。"""
    img_dir = OUT_DIR / "images"
    html_dir = OUT_DIR / "htmls"
    img_dir.mkdir(parents=True, exist_ok=True)
    html_dir.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(paths["image.zip"]) as iz, zipfile.ZipFile(paths["HTML.zip"]) as hz:
        # 建立 HTML 索引: (category, stem) -> member
        html_index = {}
        for n in hz.namelist():
            if n.endswith("/"):
                continue
            parts = Path(n).parts
            if len(parts) >= 2:
                key = (parts[0], Path(parts[-1]).stem)
                html_index[key] = n

        # 遍历图片，配对
        count = 0
        for n in iz.namelist():
            if n.endswith("/"):
                continue
            parts = Path(n).parts
            if len(parts) < 2:
                continue
            key = (parts[0], Path(parts[-1]).stem)
            if key in html_index:
                idx = f"{count:04d}"
                ext = Path(n).suffix or ".png"
                # 解压图片
                with iz.open(n) as src, open(img_dir / f"{idx}{ext}", "wb") as dst:
                    dst.write(src.read())
                # 解压 HTML
                with hz.open(html_index[key]) as src, open(html_dir / f"{idx}.html", "wb") as dst:
                    dst.write(src.read())
                count += 1

    print(f"[完成] 配对 {count} 对截图-HTML")
    print(f"  图片: {img_dir}")
    print(f"  HTML: {html_dir}")
    return count


def main():
    print("=" * 60)
    print("ScreenBench 数据集准备")
    print("=" * 60)
    paths = download_archives()
    n = pair_and_extract(paths)
    if n == 0:
        print("[错误] 没有配对成功，检查数据集结构是否变化")
        sys.exit(1)
    print("\n下一步: python data/convert_to_sharegpt.py --source screenbench")


if __name__ == "__main__":
    main()
