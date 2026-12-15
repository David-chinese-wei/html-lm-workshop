#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""推理脚本：截图/文字 → HTML。

用法:
    # 截图→HTML
    python scripts/inference.py --mode s2h --model models/html-vl-7b-s2h \
        --image examples/sample.png --out output/page.html

    # 文字→HTML
    python scripts/inference.py --mode t2h --model models/html-vl-7b-t2h \
        --prompt "做一个蓝色登录页" --out output/page.html
"""
import re
import argparse
from pathlib import Path


def extract_html(text: str) -> str:
    """从模型输出里提取 HTML 代码块。"""
    # 匹配 ```html ... ``` 或 ``` ... ```
    m = re.search(r"```(?:html)?\s*\n?(.*?)```", text, re.DOTALL | re.IGNORECASE)
    if m:
        html = m.group(1).strip()
    else:
        html = text.strip()
    # 若模型输出了 <!DOCTYPE 或 <html，从那里开始
    for tag in ["<!DOCTYPE", "<!doctype", "<html"]:
        i = html.find(tag)
        if i > 0:
            html = html[i:]
            break
    return html


class HTMLGenerator:
    def __init__(self, model_path: str, load_4bit: bool = True):
        try:
            import torch
            from transformers import AutoModelForCausalLM, AutoProcessor, BitsAndBytesConfig
        except ImportError:
            raise RuntimeError("请先安装: pip install transformers torch bitsandbytes")

        kwargs = {"trust_remote_code": True}
        if load_4bit:
            kwargs["quantization_config"] = BitsAndBytesConfig(
                load_in_4bit=True,
                bnb_4bit_compute_dtype=torch.bfloat16,
            )
        else:
            kwargs["torch_dtype"] = torch.bfloat16

        print(f"[加载模型] {model_path} ...")
        self.model = AutoModelForCausalLM.from_pretrained(
            model_path, device_map="auto", **kwargs
        )
        try:
            self.processor = AutoProcessor.from_pretrained(model_path, trust_remote_code=True)
        except Exception:
            self.processor = None
        self.tokenizer = self.processor if self.processor is not None else None

    def _generate(self, messages, max_new_tokens=2048):
        import torch
        text = self.processor.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True
        ) if self.processor else messages[0]["content"]

        # 图片处理（如适用）
        images = None
        for m in messages:
            if isinstance(m.get("content"), list):
                for item in m["content"]:
                    if isinstance(item, dict) and item.get("type") == "image":
                        from PIL import Image
                        images = [Image.open(item["image_url"]).convert("RGB")]

        if images and self.processor:
            inputs = self.processor(text=text, images=images, return_tensors="pt").to(self.model.device)
        else:
            inputs = self.tokenizer(text, return_tensors="pt").to(self.model.device)

        with torch.no_grad():
            out = self.model.generate(**inputs, max_new_tokens=max_new_tokens, do_sample=False)
        result = self.processor.decode(out[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True) \
            if self.processor else self.tokenizer.decode(out[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True)
        return result

    def from_image(self, image_path: str, prompt: str = "请把这张网页截图转换成 HTML 代码。") -> str:
        messages = [{
            "role": "user",
            "content": [
                {"type": "image", "image_url": image_path},
                {"type": "text", "text": prompt},
            ],
        }]
        return extract_html(self._generate(messages, max_new_tokens=3072))

    def from_text(self, prompt: str) -> str:
        messages = [{"role": "user", "content": prompt}]
        return extract_html(self._generate(messages, max_new_tokens=2048))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["s2h", "t2h"], required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--image", help="s2h 模式的截图路径")
    parser.add_argument("--prompt", help="t2h 模式的需求描述")
    parser.add_argument("--out", default="output/page.html")
    parser.add_argument("--no-4bit", action="store_true", help="不用 4bit 加载（显存充足时更快）")
    args = parser.parse_args()

    gen = HTMLGenerator(args.model, load_4bit=not args.no_4bit)
    if args.mode == "s2h":
        if not args.image:
            print("s2h 模式需要 --image")
            return
        html = gen.from_image(args.image)
    else:
        if not args.prompt:
            print("t2h 模式需要 --prompt")
            return
        html = gen.from_text(args.prompt)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    print(f"[完成] HTML 已保存到 {out} ({len(html)} 字符)")


if __name__ == "__main__":
    main()
