#!/usr/bin/env bash
# 安装 LLaMA-Factory 训练环境
set -e

echo "=========================================="
echo "安装 HTML-LM Workshop 训练环境"
echo "=========================================="

# 1. 克隆 LLaMA-Factory（如果当前目录没有）
if [ ! -d "LLaMA-Factory" ]; then
    echo "[1/4] 克隆 LLaMA-Factory ..."
    git clone --depth 1 https://github.com/hiyouga/LLaMA-Factory.git
else
    echo "[1/4] LLaMA-Factory 已存在，跳过"
fi

# 2. 安装核心依赖
echo "[2/4] 安装 PyTorch + LLaMA-Factory ..."
cd LLaMA-Factory
pip install -e ".[torch,metrics]"

# 3. 安装 QLoRA 依赖
echo "[3/4] 安装 bitsandbytes / peft / accelerate ..."
pip install "bitsandbytes>=0.43" "peft>=0.13" "accelerate>=1.0"

# 4. 安装数据处理依赖
echo "[4/4] 安装数据处理依赖 ..."
pip install huggingface_hub datasets pillow

echo ""
echo "=========================================="
echo "安装完成！验证:"
echo "  llamafactory-cli version"
echo "=========================================="
echo ""
echo "下一步: 把本仓库的 data/ configs/ 复制到 LLaMA-Factory 目录下"
echo "  cp -r ../data ../configs .   # 在 LLaMA-Factory 目录内执行"
