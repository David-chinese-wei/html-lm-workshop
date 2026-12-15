#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
批量浅克隆训练数据候选仓库（走 cokecloud 本地代理）。

特性：
  - 走 127.0.0.1:17890 混合代理（cokecloud）
  - git clone --depth 1 浅克隆，控制体积
  - 单仓库超时 + 失败重试
  - 结果写入 CSV（成功/失败/大小/文件类型统计）
  - 只克隆有 HTML/CSS 视觉价值的仓库

用法:
    python data/clone_repos.py --batch ui_effects
    python data/clone_repos.py --repos gentpan/liquidglass Akegarasu/live2d
    python data/clone_repos.py --batch ui_effects --out-dir /workspace/training_repos
"""
import os
import csv
import sys
import argparse
import subprocess
from pathlib import Path

PROXY = os.environ.get("HTTPS_PROXY", "http://127.0.0.1:17890")

# 精选批次：液态玻璃 / HTML美化 / UI特效 / three.js —— 最贴合训练目标
BATCHES = {
    "ui_effects": [
        "nikdelvin/liquid-glass",
        "gentpan/liquidglass",
        "hungduong-projects/LiquidGlassUI",
        "YarooqH/creative-ui",
        "hepengwei/visualization-collection",
    ],
    "ui_components": [
        "saadeghi/daisyui",
        "magicuidesign/magicui",
        "chakra-ui/chakra-ui",
        "radix-ui/primitives",
        "shadcn-ui/ui",
    ],
    "threejs": [
        "mrdoob/three.js",
        "pmndrs/react-three-fiber",
        "playcanvas/engine",
    ],
}


def clone_repo(repo, out_dir, timeout=180, retries=2):
    """浅克隆单个仓库，返回 (成功, 消息, 目标路径)。"""
    name = repo.replace("/", "__")
    dest = out_dir / name
    if (dest / ".git").exists():
        return True, "已存在", dest
    url = f"https://github.com/{repo}.git"
    cmd = [
        "git", "-c", f"http.proxy={PROXY}", "-c", f"https.proxy={PROXY}",
        "clone", "--depth", "1", "--single-branch", url, str(dest),
    ]
    env = dict(os.environ)
    env["http_proxy"] = PROXY
    env["https_proxy"] = PROXY
    for attempt in range(retries + 1):
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=env)
            if r.returncode == 0:
                return True, "OK", dest
            msg = (r.stderr or "").strip().splitlines()
            msg = msg[-1] if msg else f"exit {r.returncode}"
        except subprocess.TimeoutExpired:
            msg = "超时"
        if attempt < retries:
            subprocess.run(["rm", "-rf", str(dest)], capture_output=True)
    return False, msg, dest


def count_visual_files(dest):
    """统计仓库里 HTML/CSS/截图相关文件数。"""
    if not dest.exists():
        return 0, 0
    html_css = 0
    images = 0
    for p in dest.rglob("*"):
        if ".git" in p.parts or "node_modules" in p.parts:
            continue
        if p.suffix.lower() in (".html", ".htm", ".css", ".astro", ".vue", ".svelte", ".jsx", ".tsx"):
            html_css += 1
        elif p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg"):
            images += 1
    return html_css, images


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--batch", choices=list(BATCHES.keys()))
    parser.add_argument("--repos", nargs="+", help="直接指定仓库列表")
    parser.add_argument("--out-dir", default="/workspace/training_repos")
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--report", default="/workspace/html-lm-workshop/data/clone_report.csv")
    args = parser.parse_args()

    if args.repos:
        repos = args.repos
    elif args.batch:
        repos = BATCHES[args.batch]
    else:
        parser.error("需要 --batch 或 --repos")

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    print(f"代理: {PROXY}")
    print(f"待克隆 {len(repos)} 个仓库 → {out_dir}\n", flush=True)

    results = []
    for i, repo in enumerate(repos, 1):
        print(f"[{i}/{len(repos)}] {repo} ...", end=" ", flush=True)
        ok, msg, dest = clone_repo(repo, out_dir, args.timeout)
        hc, im = count_visual_files(dest) if ok else (0, 0)
        size_mb = ""
        if ok and dest.exists():
            r = subprocess.run(["du", "-sm", str(dest)], capture_output=True, text=True)
            size_mb = r.stdout.split()[0] if r.stdout else ""
        status = "OK" if ok else "FAIL"
        print(f"{status} | HTML/CSS:{hc} 图:{im} | {size_mb}MB | {msg}", flush=True)
        results.append({
            "repo": repo, "status": status, "html_css_files": hc,
            "image_files": im, "size_mb": size_mb, "msg": msg, "path": str(dest),
        })

    # 写报告
    report = Path(args.report)
    report.parent.mkdir(parents=True, exist_ok=True)
    with open(report, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["repo", "status", "html_css_files", "image_files", "size_mb", "msg", "path"])
        w.writeheader()
        w.writerows(results)

    ok_n = sum(1 for r in results if r["status"] == "OK")
    print(f"\n[完成] 成功 {ok_n}/{len(results)} → {report}")


if __name__ == "__main__":
    main()
