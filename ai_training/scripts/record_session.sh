#!/bin/bash
# LJWX Stock AI 平台 - 自动记录训练会话脚本
# 用法: ./record_session.sh <module_name> <target_file>
# 示例: ./record_session.sh data_sync src/data_sync.py

set -e

# 参数检查
if [ $# -lt 2 ]; then
    echo "❌ 用法: $0 <module_name> <target_file>"
    echo "示例: $0 data_sync src/data_sync.py"
    exit 1
fi

MODULE=$1
TARGET_FILE=$2
BASE_DIR="ai_training"
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")

echo "🔧 开始记录模块: $MODULE"
echo "📁 目标文件: $TARGET_FILE"
echo "⏰ 时间戳: $TIMESTAMP"

# 确保目录存在
mkdir -p "$BASE_DIR"/{02_generated,04_final,05_diffs}

# 1. 保存Ollama原始生成结果
if [ -f "$TARGET_FILE" ]; then
    cp "$TARGET_FILE" "$BASE_DIR/02_generated/${MODULE}_ollama.py"
    echo "✅ 已保存Ollama生成结果: $BASE_DIR/02_generated/${MODULE}_ollama.py"
else
    echo "⚠️  警告: 目标文件不存在: $TARGET_FILE"
fi

# 2. 如果有git仓库，保存代码差异
if git rev-parse --git-dir > /dev/null 2>&1; then
    # 获取最新的commit hash作为参考
    LATEST_COMMIT=$(git rev-parse HEAD)

    # 保存相对于最新commit的差异
    git diff "$LATEST_COMMIT" -- "$TARGET_FILE" > "$BASE_DIR/05_diffs/${MODULE}_diff.patch" 2>/dev/null || true

    if [ -s "$BASE_DIR/05_diffs/${MODULE}_diff.patch" ]; then
        echo "✅ 已保存代码差异: $BASE_DIR/05_diffs/${MODULE}_diff.patch"
    else
        echo "ℹ️  未检测到代码变更"
    fi

    # 保存当前commit信息
    echo "Commit: $LATEST_COMMIT" > "$BASE_DIR/05_diffs/${MODULE}_commit.txt"
    git log -1 --oneline >> "$BASE_DIR/05_diffs/${MODULE}_commit.txt"

else
    echo "⚠️  警告: 当前目录不是git仓库，无法生成diff"
fi

# 3. 创建会话记录文件
SESSION_FILE="$BASE_DIR/session_${MODULE}_${TIMESTAMP}.json"
cat > "$SESSION_FILE" << EOF
{
    "module": "$MODULE",
    "target_file": "$TARGET_FILE",
    "timestamp": "$TIMESTAMP",
    "ollama_output": "$BASE_DIR/02_generated/${MODULE}_ollama.py",
    "diff_file": "$BASE_DIR/05_diffs/${MODULE}_diff.patch",
    "status": "recorded"
}
EOF

echo "📝 会话记录已保存: $SESSION_FILE"

# 4. 提示下一步操作
echo ""
echo "🎯 下一步操作建议:"
echo "1. 将最终修正版保存到: $BASE_DIR/04_final/${MODULE}_final.py"
echo "2. 将Claude分析保存到: $BASE_DIR/01_prompts/analyze_${MODULE}.json"
echo "3. 将Claude审查保存到: $BASE_DIR/03_reviews/${MODULE}_review.md"
echo "4. 运行数据集构建: ./build_dataset.py"
echo ""

echo "✅ 记录完成！"