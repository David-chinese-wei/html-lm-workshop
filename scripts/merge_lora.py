#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""合并 LoRA 权重到基座模型，导出独立模型。

用法:
    python scripts/merge_lora.py \
        --base Qwen/Qwen2.5-VL-7B-Instruct \
        --lora saves/qwen25vl_s2h \
        --out models/html-vl-7b-s2h
"""
import argparse
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="Qwen/Qwen2.5-VL-7B-Instruct")
    parser.add_argument("--lora", required=True, help="LoRA 权重目录")
    parser.add_argument("--out", required=True, help="输出目录")
    args = parser.parse_args()

    try:
        from transformers import AutoModelForCausalLM, AutoTokenizer
        from peft import PeftModel
        import torch
    except ImportError:
        print("请先安装: pip install transformers peft torch")
        return

    print(f"[1/4] 加载基座模型: {args.base}")
    model = AutoModelForCausalLM.from_pretrained(
        args.base,
        torch_dtype=torch.bfloat16,
        device_map="cpu",       # 合并用 CPU 即可，省显存
        trust_remote_code=True,
    )
    tokenizer = AutoTokenizer.from_pretrained(args.base, trust_remote_code=True)

    print(f"[2/4] 加载 LoRA: {args.lora}")
    model = PeftModel.from_pretrained(model, args.lora)

    print("[3/4] 合并权重 ...")
    model = model.merge_and_unload()

    print(f"[4/4] 保存到: {args.out}")
    Path(args.out).mkdir(parents=True, exist_ok=True)
    model.save_pretrained(args.out, safe_serialization=True)
    tokenizer.save_pretrained(args.out)

    print("\n[完成] 独立模型已导出到", args.out)
    print("推理: python scripts/inference.py --model", args.out, "...")


if __name__ == "__main__":
    main()
