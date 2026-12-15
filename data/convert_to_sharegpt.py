#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
把各种来源的数据转换成 LLaMA-Factory 的 ShareGPT 格式。

用法:
    # 截图→HTML（ScreenBench）
    python data/convert_to_sharegpt.py --source screenbench --out data/processed/s2h.json

    # 截图→HTML（MCD）
    python data/convert_to_sharegpt.py --source mcd --out data/processed/s2h_mcd.json

    # 文字→HTML（自建指令 jsonl）
    python data/convert_to_sharegpt.py --source text --input my_prompts.jsonl --out data/processed/t2h.json

通用参数:
    --max-len 4096     过滤超长 HTML
    --limit N          只取前 N 条（调试用）
"""
import os
import sys
import json
import argparse
import random
from pathlib import Path

ROOT = Path(__file__).parent
PROMPTS = {
    "s2h": [
        "请把这张网页截图转换成 HTML 代码。",
        "根据截图还原这个网页，输出完整的 HTML 和 CSS。",
        "把这个设计图写成 HTML 页面，尽量还原布局和样式。",
        "You are an expert front-end developer. Convert this screenshot into HTML/CSS.",
        "Reproduce this webpage in HTML and CSS. Match the layout as closely as possible.",
    ],
    "t2h": [
        "请用 HTML 和 CSS 实现上述需求。",
        "Generate a complete HTML page for the above request.",
    ],
}


def clean_html(html: str) -> str:
    """基础清洗：去空白行、截断超长、包裹代码块。"""
    html = html.strip()
    # 去掉明显的 script（模型主要学结构+样式）
    # 保留完整 HTML，由训练配置 cutoff_len 控制
    return html


def make_s2h_example(img_path: Path, html_path: Path, prompt: str, root: Path) -> dict | None:
    """构造一个截图→HTML 的 ShareGPT 样本。"""
    try:
        html = html_path.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return None
    html = clean_html(html)
    if not html:
        return None
    # 图片路径用相对仓库根的路径（LLaMA-Factory 从项目根运行）
    try:
        img_rel = str(img_path.resolve().relative_to(root.resolve()))
    except ValueError:
        img_rel = str(img_path.resolve())
    return {
        "conversations": [
            {"from": "human", "value": f"<image>\n{prompt}"},
            {"from": "gpt", "value": f"```html\n{html}\n```"},
        ],
        "images": [img_rel],
    }


def convert_screenbench(args):
    raw = ROOT / "raw" / "screenbench"
    img_dir, html_dir = raw / "images", raw / "htmls"
    if not img_dir.exists():
        print(f"[错误] 找不到 {img_dir}，请先运行 prepare_screenbench.py")
        return []
    imgs = sorted([p for p in img_dir.iterdir() if p.suffix.lower() in (".png", ".jpg", ".jpeg")])
    data = []
    for img in imgs:
        stem = img.stem
        html = html_dir / f"{stem}.html"
        if not html.exists():
            continue
        prompt = random.choice(PROMPTS["s2h"])
        ex = make_s2h_example(img, html, prompt, ROOT.parent)
        if ex:
            data.append(ex)
        if args.limit and len(data) >= args.limit:
            break
    return data


def convert_mcd(args):
    raw = ROOT / "raw" / "mcd"
    if not raw.exists():
        print(f"[错误] 找不到 {raw}，请先运行 prepare_mcd.py")
        return []
    # MCD 内部结构：尝试常见的 图片-代码 配对模式
    images = {}
    for ext in ("*.png", "*.jpg", "*.jpeg"):
        for p in raw.rglob(ext):
            images[p.stem] = p
    data = []
    for p in raw.rglob("*.html"):
        stem = p.stem
        if stem in images:
            ex = make_s2h_example(images[stem], p, random.choice(PROMPTS["s2h"]), ROOT.parent)
            if ex:
                data.append(ex)
        if args.limit and len(data) >= args.limit:
            break
    if not data:
        print("[警告] 未自动找到配对，MCD 结构可能不同。")
        print("  请查看 data/raw/mcd/ 的实际目录结构，调整本函数的配对逻辑。")
    return data


def convert_text(args):
    """文字→HTML：从 jsonl 读取 {prompt, html} 或 {instruction, output}。"""
    inp = Path(args.input) if args.input else None
    if not inp or not inp.exists():
        print("[错误] 文字任务需要 --input 指向 jsonl 文件")
        print("  格式: 每行 {\"prompt\": \"需求\", \"html\": \"<html>...\"}")
        print("  可参考 examples/sample_conversations.json")
        return []
    data = []
    for line in inp.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        obj = json.loads(line)
        prompt = obj.get("prompt") or obj.get("instruction", "")
        html = obj.get("html") or obj.get("output", "")
        if not prompt or not html:
            continue
        data.append({
            "conversations": [
                {"from": "human", "value": prompt},
                {"from": "gpt", "value": f"```html\n{clean_html(html)}\n```"},
            ]
        })
        if args.limit and len(data) >= args.limit:
            break
    return data


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", choices=["screenbench", "mcd", "text"], required=True)
    parser.add_argument("--input", help="text 模式的输入 jsonl")
    parser.add_argument("--out", required=True, help="输出 json 路径")
    parser.add_argument("--max-len", type=int, default=4096)
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args()

    random.seed(42)
    print(f"[转换] source={args.source}")

    if args.source == "screenbench":
        data = convert_screenbench(args)
    elif args.source == "mcd":
        data = convert_mcd(args)
    else:
        data = convert_text(args)

    # 按 max-len 过滤（按字符粗估 token）
    before = len(data)
    data = [d for d in data if len(d["conversations"][1]["value"]) <= args.max_len * 4]
    if before != len(data):
        print(f"[过滤] 超长样本 {before - len(data)} 条已移除")

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[完成] {len(data)} 条样本 → {out}")
    print(f"  下步: 把 {out.name} 和 data/dataset_info.json 放到 LLaMA-Factory 的 data/ 目录")


if __name__ == "__main__":
    main()
