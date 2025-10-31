#!/bin/bash

# 贪吃蛇游戏启动脚本
# 用于测试游戏性能和功能

echo "🐍 贪吃蛇游戏 - 启动测试"
echo "=========================="
echo ""

# 检查游戏文件是否存在
if [ ! -f "snake-game.html" ]; then
    echo "❌ 错误: 找不到游戏文件 snake-game.html"
    exit 1
fi

echo "✅ 游戏文件已找到"
echo "📄 文件大小: $(ls -lh snake-game.html | awk '{print $5}')"
echo "📏 代码行数: $(wc -l snake-game.html | awk '{print $1}')"
echo ""

# 启动本地服务器
echo "🚀 正在启动本地服务器..."
echo "🌐 游戏地址: http://localhost:8080"
echo ""
echo "📋 游戏控制说明:"
echo "   • 使用方向键 ↑ ↓ ← → 控制蛇的移动"
echo "   • 空格键: 暂停/继续游戏"
echo "   • R键: 重新开始游戏"
echo ""
echo "⏹️  按 Ctrl+C 停止服务器"
echo ""

# 尝试启动Python HTTP服务器
if command -v python3 &> /dev/null; then
    echo "使用 Python3 启动服务器..."
    python3 -m http.server 8080
elif command -v python &> /dev/null; then
    echo "使用 Python 启动服务器..."
    python -m http.server 8080
else
    echo "❌ 错误: 找不到 Python 环境"
    echo "💡 建议: 安装 Python 或直接用浏览器打开 snake-game.html 文件"

    # 尝试用默认浏览器打开
    if command -v open &> /dev/null; then
        echo "🌐 正在用默认浏览器打开游戏..."
        open snake-game.html
    elif command -v xdg-open &> /dev/null; then
        echo "🌐 正在用默认浏览器打开游戏..."
        xdg-open snake-game.html
    else
        echo "请手动用浏览器打开 snake-game.html 文件"
    fi
fi