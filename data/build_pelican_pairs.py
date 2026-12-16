#!/usr/bin/env python3
"""把 194 条 Pelican 作品代码渲染成截图，生成截图↔代码 ShareGPT 配对。

产出:
  data/pelican/images/*.png     截图
  data/pelican/sharegpt_pelican.json  带身份 system 的配对
  注册数据集: ella_pelican
"""
import os, json, glob, re
from playwright.sync_api import sync_playwright

BASE = "/workspace/html-lm-workshop/data"
PEL = f"{BASE}/pelican"
IMG = f"{PEL}/images"
os.makedirs(IMG, exist_ok=True)

SYSTEM = ("你是 Ella-v1，由点星科技开发的人工智能助手，主要开发者是 small-star-wei。"
          "你的底层基于千问3 Qwen3-VL-4B 多模态大模型，擅长编写 HTML/CSS/SVG 代码。")

def wrap_html(raw, track):
    """SVG 包成完整 HTML 以便渲染；HTML 原样。"""
    if track == "classic_svg":
        return f"<!doctype html><html><head><meta charset='utf-8'><style>body{{margin:0;background:#fff;display:flex;align-items:center;justify-content:center;height:100vh}}svg{{max-width:100%;max-height:100%}}</style></head><body>{raw}</body></html>"
    return raw

def main():
    m = json.load(open(f"{PEL}/manifest.json", encoding="utf-8"))
    items = [x for x in m["items"] if x["ok"]]
    pairs, fail = [], []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=["--no-sandbox","--disable-gpu"])
        page = browser.new_page(viewport={"width":1024,"height":768}, device_scale_factor=1)
        for i, it in enumerate(items, 1):
            fp = os.path.join(PEL, "raw", it["file"])
            try:
                raw = open(fp, encoding="utf-8", errors="replace").read()
                html = wrap_html(raw, it["track"])
                page.set_content(html, wait_until="load", timeout=15000)
                page.wait_for_timeout(600)  # 等动画跑几帧
                shot = f"{IMG}/{it['track']}_{it['id']}.png"
                page.screenshot(path=shot, full_page=False)
                code = raw  # 训练目标是原始代码（SVG 或 HTML）
                pairs.append({
                    "conversations": [
                        {"from":"system","value":SYSTEM},
                        {"from":"human","value":"<image>\n请根据这张图，生成对应的 HTML/SVG 代码，还原画面结构与样式。"},
                        {"from":"gpt","value":code},
                    ],
                    "images": [os.path.relpath(shot, BASE)],
                })
            except Exception as e:
                fail.append((it["id"], str(e)[:60]))
            if i % 25 == 0:
                print(f"渲染进度 {i}/{len(items)}", flush=True)
        browser.close()
    json.dump(pairs, open(f"{PEL}/sharegpt_pelican.json","w",encoding="utf-8"), ensure_ascii=False, indent=1)
    # 注册数据集
    info_p=f"{BASE}/dataset_info.json"; info=json.load(open(info_p))
    tags={"role_tag":"from","content_tag":"value","user_tag":"human","assistant_tag":"gpt","system_tag":"system"}
    info["ella_pelican"]={"file_name":"pelican/sharegpt_pelican.json","formatting":"sharegpt",
        "columns":{"messages":"conversations","images":"images"},"tags":tags}
    json.dump(info, open(info_p,"w",encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"\n完成: 配对 {len(pairs)} 条, 失败 {len(fail)}", flush=True)
    if fail: print("失败样例:", fail[:5], flush=True)
    print("已注册数据集 ella_pelican", flush=True)

if __name__=="__main__":
    main()
