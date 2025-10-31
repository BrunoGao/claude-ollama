# LJWX Stock AI 平台 - 本地大模型自学习体系

这是为 LJWX Stock AI 平台量身定制的本地大模型自学习系统，通过项目驱动的微调循环持续提升 Qwen3-30B（Ollama）的代码生成能力。

## 📁 目录结构

```
/ai_training/
│
├── 01_prompts/               # Claude 分析蓝图存档（输入）
│   ├── analyze_data_sync.json
│   ├── analyze_ai_predict.json
│   └── analyze_dashboard.json
│
├── 02_generated/             # Ollama 原始生成结果
│   ├── data_sync_ollama.py
│   ├── ai_predict_ollama.py
│   └── dashboard_ollama.vue
│
├── 03_reviews/               # Claude 审查结果
│   ├── data_sync_review.md
│   ├── ai_predict_review.md
│   └── dashboard_review.md
│
├── 04_final/                 # 人工修改后的最终版本
│   ├── data_sync_final.py
│   ├── ai_predict_final.py
│   └── dashboard_final.vue
│
├── 05_diffs/                 # 自动生成的代码差异（git diff）
│   ├── data_sync_diff.patch
│   └── ai_predict_diff.patch
│
├── 06_datasets/              # 训练数据集
│   ├── project_dataset.jsonl
│   └── review_distill.jsonl
│
├── 07_models/                # 微调输出目录
│   ├── qwen3-coder-30b-ljwx-ft/
│   └── logs/
│
├── 08_evaluation/            # 自动评估结果与日志
│   ├── eval_report.json
│   └── eval_dashboard.html
│
├── scripts/                  # 自动化脚本
│   ├── record_session.sh      # 记录训练会话
│   ├── build_dataset.py       # 构建训练数据集
│   ├── finetune_lora.py       # LoRA微调主脚本
│   ├── train_lora.sh          # LoRA训练包装脚本
│   ├── evaluate_model.py      # 模型评估
│   ├── distill_review.py      # Claude审查蒸馏
│   ├── merge_lora.py          # LoRA权重合并
│   ├── build_incremental_dataset.py  # 增量数据集构建
│   └── requirements.txt       # Python依赖
│
└── README.md
```

## 🚀 快速开始

### 1. 环境准备

```bash
# 创建Python虚拟环境
python3 -m venv .venv
source .venv/bin/activate  # Linux/Mac
# 或 .venv\Scripts\activate  # Windows

# 安装依赖
pip install -r ai_training/scripts/requirements.txt

# 确保Ollama已安装并运行
ollama --version
```

### 2. 数据准备

```bash
# 方法1: 使用现有的Claude分析和最终代码
# 将文件放入对应目录：
# - 01_prompts/: Claude分析结果
# - 04_final/: 最终修正版代码

# 方法2: 基于git diff自动构建增量数据集
cd ai_training/scripts
python build_incremental_dataset.py --since-commit HEAD~5 --to-commit HEAD
```

### 3. 构建训练数据集

```bash
cd ai_training/scripts
python build_dataset.py
```

### 4. 开始训练

#### CUDA GPU 训练（推荐）
```bash
# QLoRA 4-bit量化训练
./train_lora.sh --base-model qwen3-coder-30b \
                --use-qlora \
                --num-epochs 3 \
                --learning-rate 2e-5 \
                --lora-r 8 \
                --gpus 2
```

#### Apple Silicon (MPS) 训练
```bash
# LoRA FP16训练
./train_lora.sh --base-model qwen2.5-coder-7b-instruct \
                --num-epochs 2 \
                --learning-rate 2e-5 \
                --lora-r 4 \
                --max-len 2048
```

### 5. 模型评估

```bash
# 评估微调效果
python evaluate_model.py --base-model qwen3-coder-30b \
                         --ft-model qwen3-coder-30b-ljwx-ft
```

### 6. 合并LoRA权重（可选）

```bash
# 合并LoRA适配器到基座模型
python merge_lora.py --base-model qwen3-coder-30b \
                     --lora-path ai_training/07_models/qwen3-coder-30b-ljwx-ft
```

## 🔄 自学习闭环

### 阶段①：数据收集
```bash
# 记录开发会话
./record_session.sh data_sync src/data_sync.py
```

### 阶段②：数据构建
```bash
# 构建训练集
python build_dataset.py

# 蒸馏Claude审查经验
python distill_review.py --merge
```

### 阶段③：模型微调
```bash
# 执行LoRA训练
./train_lora.sh --use-qlora --num-epochs 3
```

### 阶段④：模型评估
```bash
# 自动评估对比
python evaluate_model.py
```

### 阶段⑤：审查蒸馏
```bash
# 提取Claude审查经验
python distill_review.py
```

## 📊 评估指标

| 指标 | 含义 | 来源 |
|------|------|------|
| 语法正确率 | 生成代码能否运行 | pytest 自动验证 |
| 业务准确率 | 代码逻辑是否正确 | Claude 审查 |
| 风格一致率 | 命名规范/注释格式 | pylint/black |
| 审查通过率 | Claude 审查评分 | Claude 自动评分 |

## 🛠️ 核心脚本说明

### record_session.sh
自动记录开发会话，保存Ollama生成结果、最终代码和git差异。

**用法:**
```bash
./record_session.sh <module_name> <target_file>
./record_session.sh data_sync src/data_sync.py
```

### build_dataset.py
从分析蓝图和最终代码自动生成训练集。

**特性:**
- 支持JSON和文本格式的分析文件
- 自动提取模块信息和上下文
- 生成统计报告

### finetune_lora.py
LoRA/QLoRA微调训练主脚本。

**特性:**
- 支持CUDA和Apple Silicon MPS
- 自动设备检测和配置
- 量化支持 (4-bit/8-bit)
- LJWX Stock AI专用prompt模板

### evaluate_model.py
模型性能自动评估脚本。

**特性:**
- 针对股票AI场景的专门测试集
- 代码语法检查和质量评估
- HTML可视化仪表板
- Claude辅助评分（可选）

### distill_review.py
Claude审查经验蒸馏，将审查结果转化为训练样本。

**特性:**
- 自动提取问题、建议和最佳实践
- 多种样本类型（问题修复、代码改进、最佳实践）
- 支持与主数据集加权合并

### merge_lora.py
LoRA适配器合并工具。

**特性:**
- 安全合并模式
- Ollama Modelfile生成
- 量化版本创建（需要llama.cpp）
- 模型验证

### build_incremental_dataset.py
基于git diff自动构建增量训练集。

**特性:**
- 支持commit范围和分支比较
- 自动推断任务类型和上下文
- 智能文件过滤和代码提取

## 📈 最佳实践

### 数据集构建
1. **分桶训练**: 先用"风格/约定"样本训练，再加入"业务逻辑"样本
2. **样本去重**: 保留最新审查通过的版本
3. **评估集**: 从近期PR中随机抽样，固定不参与训练

### 训练策略
1. **学习率**: 2e-5 是较好的起点
2. **LoRA配置**: r=8, alpha=16 适合30B级别模型
3. **批大小**: 根据GPU内存调整，配合梯度累积

### 评估流程
1. **定期评估**: 每次训练后运行评估脚本
2. **A/B测试**: 对比基座模型和微调模型
3. **人工抽查**: 定期人工检查生成质量

## 🎯 使用场景示例

### 场景1: 新功能开发
```bash
# 1. 开发新模块（如股票预测）
# 2. 记录会话
./record_session.sh stock_predictor src/stock_predictor.py

# 3. 保存Claude分析和审查
# 手动将文件放入01_prompts/和03_reviews/

# 4. 更新数据集
python build_dataset.py
python distill_review.py

# 5. 增量训练
./train_lora.sh --num-epochs 1
```

### 场景2: 批量重构
```bash
# 1. 基于git diff构建数据集
python build_incremental_dataset.py --branch feature/refactor

# 2. 训练重构专用模型
./train_lora.sh --output-dir models/refactor_ft

# 3. 评估重构效果
python evaluate_model.py --ft-model models/refactor_ft
```

### 场景3: 代码质量提升
```bash
# 1. 收集所有Claude审查
python distill_review.py --merge --weight 2.0

# 2. 训练质量提升模型
./train_lora.sh --dataset 06_datasets/merged_dataset.jsonl

# 3. 验证质量改进
python evaluate_model.py
```

## 🔧 配置文件示例

### train_config.json
```json
{
    "base_model": "qwen3-coder-30b",
    "dataset": "ai_training/06_datasets/project_dataset.jsonl",
    "output_dir": "ai_training/07_models/qwen3-coder-30b-ljwx-ft",
    "use_qlora": true,
    "num_epochs": 3,
    "learning_rate": 2e-5,
    "lora_r": 8,
    "lora_alpha": 16,
    "train_bs": 1,
    "grad_accum": 16,
    "max_len": 4096
}
```

## 📝 训练日志

每次训练都会生成详细的日志文件：

- `07_models/{model_name}/logs/train.log`: 训练过程日志
- `08_evaluation/eval_report.json`: 评估报告
- `08_evaluation/eval_dashboard.html`: 可视化仪表板

## 🤝 贡献指南

1. **数据收集**: 按照目录结构组织开发数据
2. **脚本改进**: 提交PR优化自动化脚本
3. **评估扩展**: 添加更多股票AI相关的评估案例
4. **文档完善**: 补充使用经验和最佳实践

## 📞 支持

如有问题或建议，请：

1. 查看相关日志文件排查问题
2. 检查依赖版本和配置文件
3. 提交Issue或联系开发团队

---

*LJWX Stock AI 平台 - 让本地大模型成为你的专属编程助手* 🚀