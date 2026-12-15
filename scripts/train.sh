#!/usr/bin/env bash
# 训练入口：把配置和数据集同步到 LLaMA-Factory 并启动训练
# 用法: bash scripts/train.sh configs/qwen25vl_s2h.yaml
set -e

CFG="$1"
if [ -z "$CFG" ]; then
    echo "用法: bash scripts/train.sh <配置文件.yaml>"
    echo "例如: bash scripts/train.sh configs/qwen25vl_s2h.yaml"
    exit 1
fi

# 找到 LLaMA-Factory 目录
LF_DIR="LLaMA-Factory"
if [ ! -d "$LF_DIR" ]; then
    echo "[错误] 找不到 $LF_DIR，请先运行 bash scripts/install.sh"
    exit 1
fi

echo "[1/3] 同步数据集和配置到 LLaMA-Factory ..."
cp -r data/* "$LF_DIR/data/" 2>/dev/null || true
mkdir -p "$LF_DIR/configs"
cp "$CFG" "$LF_DIR/configs/"

echo "[2/3] 检查 GPU ..."
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader 2>/dev/null || echo "警告: 未检测到 GPU"

echo "[3/3] 启动训练 ..."
CFG_NAME=$(basename "$CFG")
cd "$LF_DIR"
llamafactory-cli train "configs/$CFG_NAME"

echo "训练完成！权重保存在 saves/ 目录"
