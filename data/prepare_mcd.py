#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
下载并准备 MCD 多模态代码数据集（微软/北大/南科大, VisCodex）。

MCD 包含 59.8 万条样本，本脚本重点提取 HTML 子集（~20 万对 代码-截图）。

用法:
    python data/prepare_mcd.py --subset html     # HTML 子集（推荐）
    python data/prepare_mcd.py --subset all      # 全量 18GB
    python data/prepare_mcd.py --info            # 只查看可用源

说明:
    MCD 通过 HuggingFace / HyperAI 分发，下载源可能变化。
    脚本会尝试多个已知源，失败时打印手动下载指引。
"""
import os
import sys
import argparse
import subprocess
from pathlib import Path

OUT_DIR = Path(__file__).parent / "raw" / "mcd"

# 已知的可能下载源（按优先级）
SOURCES = [
    ("huggingface", "Multimodal-Coding-Dataset/MCD"),
    ("huggingface", "microsoft/MCD"),
    ("huggingface", "VisCodex/MCD"),
]


def try_huggingface(repo_id):
    """尝试从 HuggingFace 下载。"""
    try:
        from huggingface_hub import snapshot_download
    except ImportError:
        print("请先安装: pip install huggingface_hub")
        return False
    print(f"[尝试] HuggingFace repo: {repo_id}")
    try:
        path = snapshot_download(
            repo_id=repo_id,
            local_dir=str(OUT_DIR),
            resume_download=True,
        )
        print(f"  [成功] 下载到 {path}")
        return True
    except Exception as e:
        print(f"  [失败] {type(e).__name__}: {str(e)[:120]}")
        return False


def show_manual_instructions():
    print("\n" + "=" * 60)
    print("自动下载未成功，请手动下载 MCD：")
    print("=" * 60)
    print("方案 1 - HuggingFace:")
    print("  https://huggingface.co搜索 'MCD' 或 'VisCodex'")
    print("  pip install huggingface_hub")
    print("  hf download <repo_id> --local-dir data/raw/mcd")
    print("\n方案 2 - HyperAI（国内镜像，有种子加速）:")
    print("  https://cname.openbayes.net/cn/datasets/43193")
    print("  下载 MCD.zip (18GB) 后解压到 data/raw/mcd/")
    print("\n方案 3 - 学术 torrent:")
    print("  在 HyperAI 页面获取 MCD.torrent，用 BT 客户端下载")
    print("\n数据集论文: https://arxiv.org/abs/2508.09945")
    print("=" * 60)


def extract_html_subset():
    """从 MCD 中提取 HTML 子集（如果数据结构允许）。"""
    # MCD 常见结构: data/HTML/ 或 html/ 目录，含代码和截图
    candidates = list(OUT_DIR.rglob("*.html")) + list(OUT_DIR.rglob("*.htm"))
    print(f"[信息] 找到 {len(candidates)} 个 HTML 文件")
    # 实际提取逻辑依赖数据集内部结构，转换为 ShareGPT 时在 convert 脚本处理
    return len(candidates)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--subset", choices=["html", "all"], default="html")
    parser.add_argument("--info", action="store_true", help="只显示可用下载源")
    args = parser.parse_args()

    print("=" * 60)
    print("MCD 多模态代码数据集准备")
    print("=" * 60)

    if args.info:
        print("\n已知下载源:")
        for kind, repo in SOURCES:
            print(f"  {kind}: {repo}")
        show_manual_instructions()
        return

    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # 尝试各个源
    success = False
    for kind, repo in SOURCES:
        if try_huggingface(repo):
            success = True
            break

    if not success:
        show_manual_instructions()
        print("\n[提示] 起步阶段可先用 ScreenBench (1000 对) 跑通流程:")
        print("  python data/prepare_screenbench.py")
        return

    n = extract_html_subset()
    print(f"\n[完成] MCD 数据已下载到 {OUT_DIR}")
    print(f"下一步: python data/convert_to_sharegpt.py --source mcd")


if __name__ == "__main__":
    main()
