#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
从 GitHub 优质开源 UI 项目采集 HTML 源码 + 浏览器截图，配对成「截图→HTML」训练样本。

这条管线补上 MCD 合成数据缺的「真实精致 UI」——液态玻璃、three.js、高级 CSS 效果。

用法:
    python data/collect_github_ui.py --list                 # 查看内置项目清单
    python data/collect_github_ui.py --all                  # 采集全部内置项目
    python data/collect_github_ui.py --project liquidglass  # 只采一个

依赖:
    pip install playwright && playwright install chromium
    （HTML 抓取用系统 curl，无需 requests）

输出:
    data/raw/github_ui/<项目名>/<页面名>.html
    data/raw/github_ui/<项目名>/<页面名>.png
"""
import os
import sys
import argparse
import subprocess
from pathlib import Path

OUT_DIR = Path(__file__).parent / "raw" / "github_ui"

# 内置优质项目清单（均已实测 raw 可达）
# 每个项目: 名称 -> (repo, 分支, [HTML 页面路径])
PROJECTS = {
    "liquidglass": {
        "repo": "gentpan/liquidglass",
        "branch": "main",
        "pages": ["index.html", "docs/index.html"],
        "desc": "液态玻璃：Web Components + 折射引擎，跨 Chrome/Safari/Firefox",
    },
    "creative-glass": {
        "repo": "hungduong-projects/LiquidGlassUI",
        "branch": "main",
        "pages": ["index.html", "skill/glass-ui/assets/liquid-glass-template.html"],
        "desc": "单文件液态玻璃：CSS glassmorphism + WebGL shader",
    },
    "creative-ui": {
        "repo": "YarooqH/creative-ui",
        "branch": "main",
        "pages": ["index.html", "gallery/index.html"],
        "desc": "精致 UI 片段 + Three.js 场景，纯 HTML/CSS/JS",
    },
    "viz-collection": {
        "repo": "hepengwei/visualization-collection",
        "branch": "master",
        "pages": ["index.html"],
        "desc": "上百个前端视觉效果：CSS 动效、Canvas、Three.js",
    },
}

RAW_BASE = "https://raw.githubusercontent.com/{repo}/{branch}/{path}"


def fetch_html(repo, branch, path):
    """从 raw.githubusercontent 拉取 HTML 源码（用 curl，兼容性更好）。"""
    url = RAW_BASE.format(repo=repo, branch=branch, path=path)
    try:
        r = subprocess.run(
            ["curl", "-sL", "-m", "25", "--retry", "2", "-A", "Mozilla/5.0",
             "-w", "\n__HTTP_CODE__%{http_code}", url],
            capture_output=True, text=True, timeout=70,
        )
        if "__HTTP_CODE__200" in r.stdout:
            return r.stdout.split("\n__HTTP_CODE__")[0]
        return None
    except Exception as e:
        print(f"    [警告] {type(e).__name__}: {str(e)[:80]}")
        return None


def screenshot(html_path: Path, png_path: Path, viewport=(1440, 900)):
    """用 Playwright/Chromium 渲染 HTML 并截图。"""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("    [跳过截图] 未安装 playwright")
        return False
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": viewport[0], "height": viewport[1]})
            page.goto(html_path.as_uri(), wait_until="networkidle", timeout=30000)
            page.screenshot(path=str(png_path), full_page=False)
            browser.close()
        return True
    except Exception as e:
        print(f"    [截图失败] {type(e).__name__}: {str(e)[:80]}")
        return False


def collect_project(name, cfg, do_shot=True):
    repo, branch = cfg["repo"], cfg["branch"]
    out = OUT_DIR / name
    out.mkdir(parents=True, exist_ok=True)
    print(f"\n[项目] {name} — {cfg['desc']}")
    count = 0
    for page in cfg["pages"]:
        html = fetch_html(repo, branch, page)
        if not html:
            print(f"    [跳过] {page} (raw 不可达)")
            continue
        pname = Path(page).name.replace(".html", "") or "index"
        # 用文件名避免重名
        pname = page.replace("/", "__").replace(".html", "")
        html_file = out / f"{pname}.html"
        html_file.write_text(html, encoding="utf-8")
        print(f"    [OK] {page} → {html_file.name} ({len(html)} 字符)")
        if do_shot:
            png_file = out / f"{pname}.png"
            if screenshot(html_file, png_file):
                print(f"    [截图] → {png_file.name}")
        count += 1
    return count


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--list", action="store_true", help="列出内置项目")
    parser.add_argument("--all", action="store_true", help="采集全部项目")
    parser.add_argument("--project", help="只采集指定项目")
    parser.add_argument("--no-shot", action="store_true", help="只抓 HTML 不截图")
    args = parser.parse_args()

    print("=" * 60)
    print("GitHub 优质 UI 项目采集器")
    print("=" * 60)

    if args.list:
        print("\n内置项目:")
        for name, cfg in PROJECTS.items():
            print(f"  {name:16s} {cfg['repo']}")
            print(f"                   {cfg['desc']}")
        return

    names = []
    if args.project:
        if args.project not in PROJECTS:
            print(f"[错误] 未知项目 {args.project}，用 --list 查看")
            return
        names = [args.project]
    elif args.all:
        names = list(PROJECTS.keys())
    else:
        print("请指定 --all 或 --project <名称>，或用 --list 查看项目")
        return

    total = 0
    for name in names:
        total += collect_project(name, PROJECTS[name], do_shot=not args.no_shot)

    print("\n" + "=" * 60)
    print(f"[完成] 采集 {total} 个页面 → {OUT_DIR}")
    print("下一步: python data/convert_to_sharegpt.py --source github_ui --out data/processed/ui_s2h.json")
    print("=" * 60)


if __name__ == "__main__":
    main()
