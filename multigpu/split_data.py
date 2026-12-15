#!/usr/bin/env python3
"""把 Ella-v1 训练数据切成 N 份，供多台 T4 独立训练 LoRA。

用法: python3 split_data.py --num-shards 4
输出:
  data/shards/ella_shard_0.json ... shard_N-1.json
  data/dataset_info.json 中注册 ella_shard_0 ... ella_shard_N-1
每份都包含:
  - 均分后的截图→HTML 配对（带身份 system）
  - 全量身份问答样本（保证每个 adapter 都学到身份认知）
"""
import argparse, json, os, random

BASE = "/workspace/html-lm-workshop/data"
SHARD_DIR = f"{BASE}/shards"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--num-shards", type=int, default=4, help="分片数 = 同时运行的 T4 台数")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()
    N = args.num_shards
    os.makedirs(SHARD_DIR, exist_ok=True)

    s2h = json.load(open(f"{BASE}/ella_s2h_identity.json", encoding="utf-8"))
    identity = json.load(open(f"{BASE}/ella_self_awareness.json", encoding="utf-8"))
    random.seed(args.seed)
    random.shuffle(s2h)

    # 轮询分片
    shards = [[] for _ in range(N)]
    for i, r in enumerate(s2h):
        shards[i % N].append(r)

    # 每份注入全量身份问答
    for i in range(N):
        shards[i] += identity
        random.shuffle(shards[i])
        fp = f"{SHARD_DIR}/ella_shard_{i}.json"
        json.dump(shards[i], open(fp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(f"shard_{i}: {len(shards[i])} 条 (HTML {len(shards[i])-len(identity)} + 身份 {len(identity)}) -> {fp}")

    # 注册到 dataset_info.json
    tags = {"role_tag":"from","content_tag":"value","user_tag":"human","assistant_tag":"gpt","system_tag":"system"}
    info_p = f"{BASE}/dataset_info.json"
    info = json.load(open(info_p))
    for i in range(N):
        info[f"ella_shard_{i}"] = {
            "file_name": f"shards/ella_shard_{i}.json",
            "formatting": "sharegpt",
            "columns": {"messages":"conversations","images":"images"},
            "tags": tags,
        }
    json.dump(info, open(info_p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"\n已注册 ella_shard_0 .. ella_shard_{N-1} 到 dataset_info.json")
    print(f"提示: 每台 T4 训练时 dataset 填 ella_shard_<机器编号>，其余配置相同")

if __name__ == "__main__":
    main()
