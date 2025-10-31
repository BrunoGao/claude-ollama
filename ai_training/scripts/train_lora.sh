#!/bin/bash
# LJWX Stock AI 平台 - LoRA/QLoRA 微调训练脚本
# 支持CUDA和Apple Silicon (MPS)

set -e

# 默认配置
DATASET="ai_training/06_datasets/project_dataset.jsonl"
BASE_MODEL="qwen3-coder-30b"
OUTPUT_DIR="ai_training/07_models/qwen3-coder-30b-ljwx-ft"
USE_QLORA=false
LOAD_8BIT=false
NUM_EPOCHS=3
LEARNING_RATE=2e-5
LORA_R=8
LORA_ALPHA=16
LORA_DROPOUT=0.05
BATCH_SIZE=1
GRAD_ACCUM=8
MAX_LEN=4096
WARMUP_RATIO=0.03
SEED=42
GPUS=1

# 解析命令行参数
while [[ $# -gt 0 ]]; do
    case $1 in
        --dataset)
            DATASET="$2"
            shift 2
            ;;
        --base-model)
            BASE_MODEL="$2"
            shift 2
            ;;
        --output-dir)
            OUTPUT_DIR="$2"
            shift 2
            ;;
        --use-qlora)
            USE_QLORA=true
            shift
            ;;
        --load-8bit)
            LOAD_8BIT=true
            shift
            ;;
        --num-epochs)
            NUM_EPOCHS="$2"
            shift 2
            ;;
        --learning-rate)
            LEARNING_RATE="$2"
            shift 2
            ;;
        --lora-r)
            LORA_R="$2"
            shift 2
            ;;
        --lora-alpha)
            LORA_ALPHA="$2"
            shift 2
            ;;
        --lora-dropout)
            LORA_DROPOUT="$2"
            shift 2
            ;;
        --batch-size)
            BATCH_SIZE="$2"
            shift 2
            ;;
        --grad-accum)
            GRAD_ACCUM="$2"
            shift 2
            ;;
        --max-len)
            MAX_LEN="$2"
            shift 2
            ;;
        --warmup-ratio)
            WARMUP_RATIO="$2"
            shift 2
            ;;
        --seed)
            SEED="$2"
            shift 2
            ;;
        --gpus)
            GPUS="$2"
            shift 2
            ;;
        -h|--help)
            echo "LJWX Stock AI - LoRA 训练脚本"
            echo ""
            echo "用法: $0 [选项]"
            echo ""
            echo "必需选项:"
            echo "  --dataset PATH        训练数据集路径 (默认: $DATASET)"
            echo "  --base-model MODEL    基础模型名称或路径 (默认: $BASE_MODEL)"
            echo "  --output-dir DIR      输出目录 (默认: $OUTPUT_DIR)"
            echo ""
            echo "训练选项:"
            echo "  --use-qlora           启用4-bit QLoRA量化 (仅CUDA)"
            echo "  --load-8bit           启用8-bit量化 (仅CUDA)"
            echo "  --num-epochs N        训练轮数 (默认: $NUM_EPOCHS)"
            echo "  --learning-rate LR    学习率 (默认: $LEARNING_RATE)"
            echo "  --lora-r R            LoRA rank (默认: $LORA_R)"
            echo "  --lora-alpha A        LoRA alpha (默认: $LORA_ALPHA)"
            echo "  --lora-dropout D      LoRA dropout (默认: $LORA_DROPOUT)"
            echo "  --batch-size N        批大小 (默认: $BATCH_SIZE)"
            echo "  --grad-accum N        梯度累积步数 (默认: $GRAD_ACCUM)"
            echo "  --max-len N           最大序列长度 (默认: $MAX_LEN)"
            echo "  --warmup-ratio R      预热比例 (默认: $WARMUP_RATIO)"
            echo "  --seed S              随机种子 (默认: $SEED)"
            echo "  --gpus N              GPU数量 (默认: $GPUS)"
            echo ""
            echo "示例:"
            echo "  # CUDA GPU训练 (QLoRA)"
            echo "  $0 --use-qlora --num-epochs 2 --gpus 2"
            echo ""
            echo "  # Apple Silicon MPS训练"
            echo "  $0 --num-epochs 2 --lora-r 4 --max-len 2048"
            exit 0
            ;;
        *)
            echo "❌ 未知参数: $1"
            echo "使用 --help 查看帮助"
            exit 1
            ;;
    esac
done

# 环境检查
echo "🔍 环境检查..."

# 检查Python环境
if ! command -v python3 &> /dev/null; then
    echo "❌ 未找到 python3"
    exit 1
fi

# 检查数据集文件
if [ ! -f "$DATASET" ]; then
    echo "❌ 数据集文件不存在: $DATASET"
    echo "请先运行 build_dataset.py 生成数据集"
    exit 1
fi

# 检查CUDA可用性
CUDA_AVAILABLE=false
if command -v nvidia-smi &> /dev/null; then
    CUDA_AVAILABLE=true
    GPU_COUNT=$(nvidia-smi --list-gpus | wc -l)
    echo "✅ 检测到 $GPU_COUNT 个CUDA GPU"
else
    echo "⚠️  未检测到CUDA GPU，将使用CPU/MPS训练"
fi

# 检查Apple Silicon MPS
MPS_AVAILABLE=false
if [[ "$OSTYPE" == "darwin"* ]] && [[ $(uname -m) == "arm64" ]]; then
    MPS_AVAILABLE=true
    echo "✅ 检测到Apple Silicon，可使用MPS加速"
fi

# 构建训练命令
TRAIN_CMD="python3"

# 多GPU训练支持
if [ "$CUDA_AVAILABLE" = true ] && [ "$GPUS" -gt 1 ]; then
    if command -v torchrun &> /dev/null; then
        TRAIN_CMD="torchrun --nproc_per_node=$GPUS"
        echo "🚀 使用多GPU训练: $GPUS 个GPU"
    else
        echo "⚠️  torchrun不可用，使用单GPU训练"
    fi
fi

# 构建Python训练脚本参数
PYTHON_ARGS="--base_model $BASE_MODEL"
PYTHON_ARGS="$PYTHON_ARGS --dataset $DATASET"
PYTHON_ARGS="$PYTHON_ARGS --output_dir $OUTPUT_DIR"
PYTHON_ARGS="$PYTHON_ARGS --seed $SEED"
PYTHON_ARGS="$PYTHON_ARGS --num_epochs $NUM_EPOCHS"
PYTHON_ARGS="$PYTHON_ARGS --learning_rate $LEARNING_RATE"
PYTHON_ARGS="$PYTHON_ARGS --lora_r $LORA_R"
PYTHON_ARGS="$PYTHON_ARGS --lora_alpha $LORA_ALPHA"
PYTHON_ARGS="$PYTHON_ARGS --lora_dropout $LORA_DROPOUT"
PYTHON_ARGS="$PYTHON_ARGS --train_bs $BATCH_SIZE"
PYTHON_ARGS="$PYTHON_ARGS --grad_accum $GRAD_ACCUM"
PYTHON_ARGS="$PYTHON_ARGS --max_len $MAX_LEN"
PYTHON_ARGS="$PYTHON_ARGS --warmup_ratio $WARMUP_RATIO"
PYTHON_ARGS="$PYTHON_ARGS --gradient_checkpointing"
PYTHON_ARGS="$PYTHON_ARGS --save_steps 500"
PYTHON_ARGS="$PYTHON_ARGS --logging_steps 20"

# 量化选项
if [ "$USE_QLORA" = true ] && [ "$CUDA_AVAILABLE" = true ]; then
    PYTHON_ARGS="$PYTHON_ARGS --use_qlora"
    echo "✅ 启用4-bit QLoRA量化"
elif [ "$LOAD_8BIT" = true ] && [ "$CUDA_AVAILABLE" = true ]; then
    PYTHON_ARGS="$PYTHON_ARGS --load_8bit"
    echo "✅ 启用8-bit量化"
elif [ "$USE_QLORA" = true ] && [ "$CUDA_AVAILABLE" = false ]; then
    echo "⚠️  QLoRA需要CUDA，忽略--use-qlora选项"
fi

# 创建输出目录
mkdir -p "$OUTPUT_DIR"
mkdir -p "$(dirname "$OUTPUT_DIR")/logs"

# 保存训练配置
CONFIG_FILE="$OUTPUT_DIR/train_config.json"
cat > "$CONFIG_FILE" << EOF
{
    "dataset": "$DATASET",
    "base_model": "$BASE_MODEL",
    "output_dir": "$OUTPUT_DIR",
    "use_qlora": $USE_QLORA,
    "load_8bit": $LOAD_8BIT,
    "num_epochs": $NUM_EPOCHS,
    "learning_rate": $LEARNING_RATE,
    "lora_r": $LORA_R,
    "lora_alpha": $LORA_ALPHA,
    "lora_dropout": $LORA_DROPOUT,
    "batch_size": $BATCH_SIZE,
    "grad_accum": $GRAD_ACCUM,
    "max_len": $MAX_LEN,
    "warmup_ratio": $WARMUP_RATIO,
    "seed": $SEED,
    "gpus": $GPUS,
    "cuda_available": $CUDA_AVAILABLE,
    "mps_available": $MPS_AVAILABLE,
    "timestamp": "$(date -Iseconds)"
}
EOF

echo ""
echo "🚀 开始LoRA训练"
echo "📄 训练脚本: finetune_lora.py"
echo "⚙️  完整命令: $TRAIN_CMD finetune_lora.py $PYTHON_ARGS"
echo "📁 输出目录: $OUTPUT_DIR"
echo "📊 配置文件: $CONFIG_FILE"
echo ""

# 检查训练脚本是否存在
TRAIN_SCRIPT="ai_training/scripts/finetune_lora.py"
if [ ! -f "$TRAIN_SCRIPT" ]; then
    echo "❌ 训练脚本不存在: $TRAIN_SCRIPT"
    exit 1
fi

# 执行训练
cd "$(dirname "$0")/.."
$TRAIN_CMD "scripts/finetune_lora.py" $PYTHON_ARGS 2>&1 | tee "$OUTPUT_DIR/logs/train.log"

# 检查训练结果
if [ ${PIPESTATUS[0]} -eq 0 ]; then
    echo ""
    echo "🎉 训练成功完成!"
    echo "📁 模型保存在: $OUTPUT_DIR"
    echo ""
    echo "📋 下一步操作:"
    echo "1. 运行评估: ./evaluate_model.py"
    echo "2. 合并LoRA权重: ./merge_lora.py (可选)"
    echo "3. 更新Ollama模型: ollama create ..."
else
    echo ""
    echo "❌ 训练失败!"
    echo "📄 查看日志: $OUTPUT_DIR/logs/train.log"
    exit 1
fi