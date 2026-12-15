#!/usr/bin/env python3
"""把多台 T4 训练出的 LoRA adapter 合并成一个，再导出完整 Ella-v1 模型。

原理: 所有 adapter 基于同一 base model + 同一 lora_rank/target 训练，
      用 peft 的 add_weighted_adapter(combination_type="cat") 把多个 LoRA
      的增量权重按秩拼接，保留各分片学到的全部知识。

用法:
  # 1) 合并 adapter（在 Colab 上，CPU 即可，需加载 base model）
  python3 merge_lora_adapters.py \
      --base-model /path/to/Qwen3-VL-4B-Instruct \
      --adapters saves/t4_0/saves/Qwen3-VL-4B/lora/sft saves/t4_1/... \
      --output-adapter saves/ella_v1_merged_adapter \
      --combination cat

  # 2) 用 LLaMA-Factory 导出完整模型（见 merge_export.yaml）
"""
import argparse, os, torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoProcessor

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-model", required=True)
    ap.add_argument("--adapters", nargs="+", required=True, help="多个 adapter 目录")
    ap.add_argument("--output-adapter", required=True)
    ap.add_argument("--combination", default="cat", choices=["cat","linear","svd"])
    ap.add_argument("--weights", nargs="*", type=float, default=None, help="各 adapter 权重(linear用)")
    args = ap.parse_args()

    print(f"[1/4] 加载 base model: {args.base_model}", flush=True)
    model = AutoModelForCausalLM.from_pretrained(
        args.base_model, torch_dtype=torch.float16, device_map="cpu", trust_remote_code=True
    )

    print(f"[2/4] 加载第一个 adapter 作为基座: {args.adapters[0]}", flush=True)
    model = PeftModel.from_pretrained(model, args.adapters[0], adapter_name="base")

    n = len(args.adapters)
    names = [f"t4_{i}" for i in range(1, n)]
    weights = args.weights if args.weights else [1.0] * n
    # add_weighted_adapter 的 weights 第一个对应当前激活的 adapter(base)
    all_weights = [weights[0]] + weights[1:]

    print(f"[3/4] 合并 {n} 个 adapter: combination={args.combination}, weights={all_weights}", flush=True)
    for i, adapter_dir in enumerate(args.adapters[1:], start=1):
        model.load_adapter(adapter_dir, adapter_name=names[i-1])
    model.add_weighted_adapter(
        adapters=["base"] + names,
        weights=all_weights,
        adapter_name="ella_merged",
        combination_type=args.combination,
    )

    print(f"[4/4] 保存合并 adapter -> {args.output_adapter}", flush=True)
    import shutil, tempfile
    # peft 0.18 在多 adapter 场景下，save_pretrained 会把每个 adapter 存成子目录。
    # 先存到临时目录，再把 ella_merged 子目录的内容提取为最终 adapter（平铺）。
    tmp = tempfile.mkdtemp(prefix="ella_merge_")
    model.save_pretrained(tmp, safe_serialization=True)
    merged_sub = os.path.join(tmp, "ella_merged")
    if not os.path.isdir(merged_sub):
        # 兼容某些版本：只有一个 adapter 时直接平铺
        merged_sub = tmp
    os.makedirs(args.output_adapter, exist_ok=True)
    for f in os.listdir(merged_sub):
        src = os.path.join(merged_sub, f)
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(args.output_adapter, f))
    shutil.rmtree(tmp, ignore_errors=True)
    # 校验产出
    import json
    cfg = json.load(open(os.path.join(args.output_adapter, "adapter_config.json")))
    print(f"  合并后 lora_rank(r) = {cfg.get('r')} (= 各分片 rank × {n} 的 cat 结果)", flush=True)
    assert os.path.isfile(os.path.join(args.output_adapter, "adapter_model.safetensors")), "缺少 adapter 权重!"
    print(f"完成! 合并 adapter 已保存到 {args.output_adapter}", flush=True)
    print("下一步: llamafactory-cli export merge_export.yaml 导出完整 Ella-v1 模型", flush=True)

if __name__ == "__main__":
    main()
