# HTML-LM Workshop：HTML 领域大语言 / 多模态模型训练工坊

> 一个面向 **HTML 领域** 的模型训练工程：同时支持 **① 截图/设计图 → HTML** 与 **② 文字描述 → HTML** 两个任务。
> 基于成熟开源框架 [LLaMA-Factory](https://github.com/hiyouga/LLaMA-Factory)，用 Qwen2.5-VL + QLoRA，在 Colab T4（免费）上即可跑通。

> 🔗 **本仓库地址**：https://github.com/David-chinese-wei/html-lm-workshop
> 📊 **优质开源仓库核验成果**：[核验报告](docs/07_仓库核验报告.md) · [采集白名单](data/collection_whitelist.csv)（282 个宽松许可证仓库） · [全量核验结果](data/verified_repos.csv)（412 个仓库，399 可达）

---

## 这个仓库解决什么问题

把网页设计图或一句自然语言需求，变成能直接用的 HTML/CSS 代码。典型场景：

- 📸 **视觉转代码**：给它一张网页截图 → 输出还原的 HTML/CSS（Visual-to-Code / Design2Code）
- ✍️ **文字转代码**：给它一句"做一个蓝色渐变登录页" → 输出完整 HTML 页面
- 🧩 两者统一到同一个多模态模型，既能看图也能读字

## 技术路线（已核实可用）

| 环节 | 选型 | 理由 |
|---|---|---|
| 训练框架 | **LLaMA-Factory** | 中文文档、零代码 WebUI、原生支持 Qwen2.5-VL 多模态 SFT + QLoRA |
| 基座模型 | **Qwen2.5-VL-7B-Instruct** | 视觉语言模型，能"看图写代码"，中文场景最强，7B 适合 T4 |
| 训练方式 | **QLoRA (4-bit)** | 把 7B 模型塞进 15GB 显存，训练成本降到最低 |
| 主数据集（视觉） | **MCD** 中的 HTML 子集 | 微软/北大/南科大，约 20 万对「HTML 代码-截图」 |
| 验证数据集 | **ScreenBench** | 1000 对截图-HTML，仅 946MB，跑通流程首选 |
| 主数据集（文本） | **MCD QA/HTML** + 自建指令 | 支持文字→HTML 任务 |
| 精致 UI 补充 | **GitHub 优质项目**（见 `docs/06`） | 液态玻璃/three.js/组件库的高质量 HTML+截图，补 MCD 合成数据不足 |
| 硬件 | Colab T4（免费）→ AutoDL 4090（进阶） | 先零成本验证，再上强卡提效果 |

> **`docs/06_优质开源资源目录.md`（1420 行）是核心资产**：按 S/A/B 分级收录 HTML 标准、UI 组件库、液态玻璃/物理/shader、Three.js/3D 建模、完整 Web 应用、工程化与测试、Agent Skill 等 12 大类资源，附「第一批核心仓库」清单与采集清洗规范。用 `data/verify_repos.py` 可批量核验仓库可达性与许可证。

## 仓库结构

```
html-lm-workshop/
├── README.md                       # 本文件
├── docs/
│   ├── 00_方案总览.md               # 整体方案、两个任务、路线图
│   ├── 01_环境搭建.md               # Colab T4 / AutoDL 环境配置
│   ├── 02_数据集准备.md             # MCD / ScreenBench 下载与处理
│   ├── 03_训练实战.md               # LLaMA-Factory 训练完整步骤
│   ├── 04_推理与评测.md             # 模型推理、出图、评测
│   ├── 05_常见问题.md               # 显存/报错/调参 FAQ
│   └── 06_优质开源资源目录.md       # ★ 1420行：HTML/UI/3D/物理/Skill 全资源目录
├── data/
│   ├── prepare_screenbench.py      # 下载 ScreenBench 并配对
│   ├── prepare_mcd.py              # 下载 MCD HTML 子集
│   ├── collect_github_ui.py        # ★ 采集 GitHub 优质项目 HTML+截图
│   ├── verify_repos.py             # ★ 核验目录里所有仓库的可达性/许可证
│   ├── convert_to_sharegpt.py      # 转成 LLaMA-Factory 格式
│   └── dataset_info.json           # 数据集注册配置
├── configs/
│   ├── qwen25vl_s2h.yaml           # 截图→HTML 训练配置（QLoRA）
│   └── qwen25vl_t2h.yaml           # 文字→HTML 训练配置（QLoRA）
├── colab/
│   └── train_html_lm.ipynb         # Colab 一键训练 notebook
├── scripts/
│   ├── install.sh                  # 环境安装
│   ├── train.sh                    # 命令行训练入口
│   ├── merge_lora.py               # 合并 LoRA 权重
│   └── inference.py                # 推理：截图/文字 → HTML
├── examples/
│   └── sample_conversations.json   # 数据格式示例
├── LICENSE
└── .gitignore
```

## 快速开始（3 步）

```bash
# 1. 克隆
git clone https://github.com/David-chinese-wei/html-lm-workshop.git
cd html-lm-workshop

# 2. 准备数据（先跑小的 ScreenBench 验证流程）
python data/prepare_screenbench.py
python data/convert_to_sharegpt.py --source screenbench

# 3. 训练（Colab 打开 colab/train_html_lm.ipynb，或本地）
bash scripts/train.sh configs/qwen25vl_s2h.yaml
```

更推荐直接用 Colab Notebook 一键跑：打开 `colab/train_html_lm.ipynb`，全程点下一步即可。

## 硬件与成本

| 阶段 | 推荐硬件 | 成本 |
|---|---|---|
| 流程验证 | Colab T4 | 免费 |
| 正式训练（QLoRA 7B） | Colab T4 / AutoDL 3090 | 免费 / 约 ¥2/小时 |
| 更强效果（全参/更大模型） | AutoDL 4090 24G | 约 ¥2-3/小时 |

## 重要说明

- 数据集中 MCD 约 18GB，需较大磁盘；Colab 有 100GB+ 空间，够用。
- QLoRA 训练 7B 模型在 T4 上可行但较慢，正式训练建议 AutoDL 3090/4090。
- 所有数据集遵循各自开源协议（MCD、ScreenBench 均为 CC BY-NC / Apache 2.0），使用前请查看 `docs/02_数据集准备.md` 的授权说明。

## 许可

本项目代码采用 MIT 许可，见 [LICENSE](LICENSE)。数据集版权归各自作者所有。
