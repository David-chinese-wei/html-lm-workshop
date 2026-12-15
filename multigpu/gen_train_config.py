#!/usr/bin/env python3
"""为每台 T4 生成独立的训练配置（只改 dataset 和 output_dir）。

用法: python3 gen_train_config.py --num-shards 4 --model 4b
"""
import argparse, os

TPL = """### Ella-v1 / {tag} — T4 #{idx} 分片训练配置
### model
model_name_or_path: {model_path}
image_max_pixels: 200704        # 控制截图分辨率,防显存溢出(448*448)
trust_remote_code: true

### method
stage: sft
do_train: true
finetuning_type: lora
lora_rank: 32
lora_target: all

### dataset
dataset: ella_shard_{idx},ella_self_awareness
template: {template}
cutoff_len: 2048
overwrite_cache: true
preprocessing_num_workers: 4

### output
output_dir: saves/t4_{idx}/{tag}/lora/sft
logging_steps: 5
save_steps: 200
plot_loss: true
overwrite_output_dir: true
save_only_model: true
report_to: none

### train — T4 不支持 bf16, 用 fp16
per_device_train_batch_size: 1
gradient_accumulation_steps: 8
learning_rate: 5.0e-5
lr_scheduler_type: cosine
warmup_ratio: 0.1
num_train_epochs: 3.0
fp16: true
bf16: false
gradient_checkpointing: true
ddp_timeout: 180000000
seed: {seed}
"""

MODELS = {
    "4b": ("/workspace/models/models/Qwen--Qwen3-VL-4B-Instruct/snapshots/master", "qwen3_vl_nothink"),
    "7b": ("/workspace/models/models/Qwen--Qwen2.5-VL-7B-Instruct/snapshots/master", "qwen2_vl"),
}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--num-shards", type=int, default=4)
    ap.add_argument("--model", choices=["4b","7b"], default="4b")
    ap.add_argument("--out-dir", default="/workspace/html-lm-workshop/multigpu/configs")
    args = ap.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)
    path, template = MODELS[args.model]
    tag = "ella_v1_4b" if args.model == "4b" else "qwen25vl_7b"
    for i in range(args.num_shards):
        cfg = TPL.format(tag=tag, idx=i, model_path=path, template=template, seed=42+i)
        fp = f"{args.out_dir}/train_t4_{i}_{tag}.yaml"
        open(fp, "w").write(cfg)
        print(f"生成 {fp}")
    print(f"\n共 {args.num_shards} 份 {tag} 配置。每台 T4 用对应编号的配置训练。")

if __name__ == "__main__":
    main()
