#!/usr/bin/env bash
# 安装 LLaMA-Factory 训练环境
# 版本约束对齐 hiyouga/LLaMA-Factory (0.9.6.dev0) 的 pyproject.toml，
# 避免 peft/trl/accelerate/datasets 装到超出上限而导致训练报错。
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

# 2. 安装与框架约束对齐的核心依赖
echo "[2/4] 安装版本对齐的核心依赖 ..."
pip install \
    "transformers>=4.55.0,<=5.26.0,!=4.57.0,!=5.6.0" \
    "datasets>=2.16.0,<=4.0.0" \
    "accelerate>=1.3.0,<=1.11.0" \
    "peft>=0.18.0,<=0.18.1" \
    "trl>=0.18.0,<=0.24.0" \
    "bitsandbytes>=0.43" \
    "deepspeed>=0.14" \
    "liger-kernel" "qwen-vl-utils" "modelscope" "hf_transfer" \
    "sentencepiece" "tiktoken"

# 3. 安装框架本体（此时依赖已满足，不会被 pip 改动版本）
echo "[3/4] 安装 LLaMA-Factory 本体 ..."
cd LLaMA-Factory
pip install -e .

# 4. 验证
echo "[4/4] 验证 ..."
llamafactory-cli version
python -c "import torch; print('torch', torch.__version__, 'cuda', torch.cuda.is_available())"

echo ""
echo "=========================================="
echo "安装完成。下一步:"
echo "  cp -r ../data ../configs .   # 在 LLaMA-Factory 目录内执行"
echo "  llamafactory-cli train configs/qwen25vl_s2h.yaml"
echo "=========================================="
