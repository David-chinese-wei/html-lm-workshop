#!/usr/bin/env python3
"""下载 Qwen3-VL-4B-Instruct 权重到 /workspace/models（Ella-v1 基底）。"""
import os, time
from modelscope import snapshot_download

MODEL_ID = "Qwen/Qwen3-VL-4B-Instruct"
CACHE_DIR = "/workspace/models"

def main():
    print(f"[{time.strftime('%H:%M:%S')}] 开始下载 {MODEL_ID} -> {CACHE_DIR}", flush=True)
    path = snapshot_download(MODEL_ID, cache_dir=CACHE_DIR)
    print(f"[{time.strftime('%H:%M:%S')}] 下载完成: {path}", flush=True)
    total = 0
    for root, dirs, files in os.walk(path):
        for f in files:
            fp = os.path.join(root, f)
            sz = os.path.getsize(fp)
            total += sz
            print(f"  {os.path.relpath(fp, path)}: {sz/1024/1024/1024:.3f} GB", flush=True)
    print(f"总计: {total/1024/1024/1024:.2f} GB", flush=True)

if __name__ == "__main__":
    main()
