#!/bin/bash

# Claude-Ollama 一键式安装脚本
# 支持 macOS 和 Linux

set -e

echo "🚀 Claude-Ollama 一键式安装程序"
echo "=================================="

# 检查操作系统
OS=$(uname -s)
echo "🖥️  检测到操作系统: $OS"

# 1. 检查 Python
echo "🐍 检查 Python..."
if command -v python3 &> /dev/null; then
    PYTHON_VERSION=$(python3 --version 2>&1 | cut -d' ' -f2)
    echo "✅ Python 已安装: $PYTHON_VERSION"
else
    echo "❌ 未找到 Python3，正在安装..."
    if [[ "$OS" == "Darwin" ]]; then
        # macOS
        if command -v brew &> /dev/null; then
            brew install python3
        else
            echo "请先安装 Homebrew: https://brew.sh"
            exit 1
        fi
    else
        # Linux
        sudo apt-get update
        sudo apt-get install -y python3 python3-pip
    fi
fi

# 2. 安装 Python 依赖
echo "📦 安装 Python 依赖..."
python3 -m pip install --user requests requests

# 3. 检查并安装 Ollama
echo "🤖 检查 Ollama..."
if command -v ollama &> /dev/null; then
    echo "✅ Ollama 已安装"
else
    echo "📥 安装 Ollama..."
    curl -fsSL https://ollama.ai/install.sh | sh
fi

# 4. 启动 Ollama 服务
echo "🚀 启动 Ollama 服务..."
if ! pgrep -x "ollama" > /dev/null; then
    ollama serve &
    sleep 5
fi

# 5. 检查 Ollama 是否正常运行
echo "🔍 验证 Ollama 服务..."
if curl -s http://localhost:11434/api/tags > /dev/null; then
    echo "✅ Ollama 服务运行正常"
else
    echo "⚠️  Ollama 服务可能需要手动启动"
fi

# 6. 推荐下载模型
echo "📥 检查推荐模型..."
RECOMMENDED_MODELS=("qwen2.5-coder:32b" "qwen2.5:32b" "deepseek-coder:33b")

for model in "${RECOMMENDED_MODELS[@]}"; do
    if ollama list | grep -q "$model"; then
        echo "✅ 模型 $model 已存在"
    else
        echo "📥 推荐下载模型: $model"
        echo "   运行: ollama pull $model"
    fi
done

# 7. 创建启动脚本
echo "📝 创建启动脚本..."
cat > co_dev.sh << 'EOF'
#!/bin/bash
# Claude-Ollama 开发工具启动脚本

# 确保在正确的目录
cd "$(dirname "$0")"

# 检查 Python
if ! command -v python3 &> /dev/null; then
    echo "❌ 未找到 Python3"
    exit 1
fi

# 检查 Ollama 服务
if ! curl -s http://localhost:11434/api/tags > /dev/null; then
    echo "🚀 启动 Ollama 服务..."
    ollama serve &
    sleep 5
fi

# 运行开发工具
python3 co_dev.py "$@"
EOF

chmod +x co_dev.sh

# 8. 验证安装
echo "🧪 验证安装..."
if python3 co_dev.py --status; then
    echo "✅ 安装验证成功"
else
    echo "⚠️  安装可能有问题，请检查日志"
fi

echo ""
echo "🎉 安装完成！"
echo "=================================="
echo ""
echo "📖 使用方法:"
echo "  ./co_dev.sh '创建一个贪吃蛇游戏'"
echo "  python3 co_dev.py --help"
echo ""
echo "🔧 管理命令:"
echo "  ollama list                 # 查看已安装模型"
echo "  ollama pull qwen2.5-coder:32b  # 下载推荐模型"
echo "  ./co_dev.sh --list-models   # 查看可用模型"
echo ""
echo "🌐 更多帮助: https://github.com/claude-ollama"