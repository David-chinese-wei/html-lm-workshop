#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
从已克隆的仓库中筛选「独立可渲染 HTML」，用 Chromium 截图，构建
「截图 ↔ HTML 源码」配对训练样本（ShareGPT 格式，供 LLaMA-Factory 使用）。

筛选规则：
  - 排除 React/Vue 打包产物（<div id="root"> + bundle JS）
  - 排除 node_modules / .git / 第三方库目录
  - 优先内联样式或独立 CSS 的完整页面

输出：
  - data/pairs/images/*.png          截图
  - data/pairs/html/*.html           HTML 源码
  - data/pairs/pairs.jsonl           配对记录（image_path, html_path）
  - data/sharegpt_s2h.json           LLaMA-Factory 格式（截图→HTML）

用法:
    python data/build_pairs.py --limit 200
    python data/build_pairs.py --repos YarooqH__creative-ui gentpan__liquidglass
"""
import os
import re
import json
import argparse
import base64
from pathlib import Path

os.environ.setdefault("NO_PROXY", "localhost,127.0.0.1")


def is_standalone_html(path: Path):
    """判断是否为可独立渲染的完整 HTML（非打包产物）。"""
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return False
    head = text[:4000].lower()
    if "<html" not in head and "<!doctype" not in head:
        return False
    # 排除打包产物：<div id="root"> + 外部 bundle
    if '<div id="root">' in head.replace("'", '"') and re.search(r'src="[^"]*\.js"', head):
        return False
    if "webpack" in head or "__next_data__" in head:
        return False
    # 需要视觉内容：内联样式 或 外链CSS 或 class 属性
    if not ("<style" in head or "stylesheet" in head or "class=" in head):
        return False
    return True


# 非 UI 设计用途的仓库（测试套件/规范文档/工具链）——HTML 多但无视觉设计价值
EXCLUDE_REPOS = {
    "web-platform-tests__wpt", "validator__validator", "w3c__csswg-drafts",
    "webpack__webpack", "microsoft__playwright", "swc-project__swc",
    "json-schema-org__json-schema-spec", "google__fonts", "whatwg__html",
    "mozilla__gecko", "chromium__chromium", "servo__servo", "apache__echarts",
    "openai__openai-cookbook", "grafana__grafana", "metabase__metabase",
    "opf__openproject", "google__material-design-icons",
}


def collect_html(repos_dir: Path, only_repos=None, exclude_repos=None):
    candidates = []
    exclude = set(exclude_repos or []) | EXCLUDE_REPOS
    for d in repos_dir.iterdir():
        if not d.is_dir():
            continue
        if only_repos and d.name not in only_repos:
            continue
        if d.name in exclude:
            continue
        for f in d.rglob("*.html"):
            if ".git" in f.parts or "node_modules" in f.parts:
                continue
            skip_dirs = {"dist", "build", ".next", "coverage", "vendor", "test", "tests", "fixtures"}
            if any(p in skip_dirs for p in f.parts):
                continue
            if is_standalone_html(f):
                candidates.append(f)
    return candidates


def render_and_pair(candidates, out_dir, limit, width, height, wait_ms):
    from playwright.sync_api import sync_playwright
    img_dir = out_dir / "images"
    html_dir = out_dir / "html"
    img_dir.mkdir(parents=True, exist_ok=True)
    html_dir.mkdir(parents=True, exist_ok=True)

    pairs = []
    sharegpt = []
    done = 0
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=["--no-sandbox", "--disable-gpu"])
        page = browser.new_page(viewport={"width": width, "height": height})
        for i, f in enumerate(candidates[:limit], 1):
            # 生成唯一ID
            uid = f"{f.parent.name[:20]}_{f.stem[:20]}_{i:04d}".replace("/", "_").replace(" ", "_")
            uid = re.sub(r"[^\w\-]", "_", uid)
            shot = img_dir / f"{uid}.png"
            html_out = html_dir / f"{uid}.html"
            try:
                page.goto("file://" + str(f.resolve()), wait_until="load", timeout=15000)
                page.wait_for_timeout(wait_ms)
                page.screenshot(path=str(shot), full_page=False)
                # 复制 HTML 源码
                html_out.write_text(f.read_text(encoding="utf-8", errors="ignore"), encoding="utf-8")
                pairs.append({"image": str(shot), "html": str(html_out), "source": str(f)})
                # ShareGPT 格式：图片以 base64 data URL 传入
                b64 = base64.b64encode(shot.read_bytes()).decode("ascii")
                img_url = f"data:image/png;base64,{b64}"
                html_code = html_out.read_text(encoding="utf-8", errors="ignore")[:20000]
                sharegpt.append({
                    "conversations": [
                        {"from": "human", "value": f"<image>\n请根据这张网页截图，生成对应的 HTML/CSS 代码。"},
                        {"from": "gpt", "value": html_code},
                    ],
                    "images": [img_url],
                })
                done += 1
                if done % 20 == 0:
                    print(f"  已配对 {done}/{min(limit, len(candidates))}", flush=True)
            except Exception as e:
                continue
        browser.close()

    # 写配对记录
    (out_dir / "pairs.jsonl").write_text(
        "\n".join(json.dumps(x, ensure_ascii=False) for x in pairs), encoding="utf-8"
    )
    (out_dir / "sharegpt_s2h.json").write_text(
        json.dumps(sharegpt, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\n[完成] 成功配对 {done} 个 → {out_dir}")
    print(f"  pairs.jsonl / sharegpt_s2h.json")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repos-dir", default="/workspace/training_repos")
    parser.add_argument("--out", default="/workspace/html-lm-workshop/data/pairs")
    parser.add_argument("--limit", type=int, default=200)
    parser.add_argument("--repos", nargs="*", help="只处理指定仓库目录名")
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--height", type=int, default=800)
    parser.add_argument("--wait", type=int, default=1000, help="截图前等待毫秒（动画加载）")
    args = parser.parse_args()

    repos_dir = Path(args.repos_dir)
    print(f"扫描 {repos_dir} ...", flush=True)
    candidates = collect_html(repos_dir, args.repos)
    print(f"找到 {len(candidates)} 个可独立渲染 HTML，将处理前 {min(args.limit, len(candidates))} 个", flush=True)
    render_and_pair(candidates, Path(args.out), args.limit, args.width, args.height, args.wait)


if __name__ == "__main__":
    main()
