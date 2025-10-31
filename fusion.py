#!/usr/bin/env python3
"""
Claude-Ollama Fusion Engine v2 - 主启动脚本
企业级AI协作开发框架

使用方法:
    # 交互式模式 (推荐)
    python fusion.py

    # 直接执行任务
    python fusion.py "创建一个用户登录系统"

    # 带参数执行
    python fusion.py "开发API接口" --mode auto --quality-threshold 0.9

安装依赖:
    pip install flask flask-cors

环境要求:
    - Python 3.8+
    - Claude CLI 可用
    - Ollama 可用 (qwen3-coder:30b)
"""

import sys
import os
from pathlib import Path

# 添加当前目录到Python路径
current_dir = Path(__file__).parent
sys.path.insert(0, str(current_dir))

def check_dependencies():
    """检查依赖项"""
    missing_deps = []

    # 检查Python版本
    if sys.version_info < (3, 8):
        missing_deps.append("Python 3.8+")

    # 检查Flask
    try:
        import flask
    except ImportError:
        missing_deps.append("flask")

    # 检查Flask-CORS
    try:
        import flask_cors
    except ImportError:
        missing_deps.append("flask-cors")

    if missing_deps:
        print("❌ 缺少依赖项:")
        for dep in missing_deps:
            print(f"   • {dep}")
        print("\n请使用以下命令安装:")
        print("pip install " + " ".join(missing_deps))
        return False

    return True

def main():
    """主函数"""
    # 检查依赖
    if not check_dependencies():
        return 1

    try:
        # 导入v2版本CLI
        from fusion_engine.v2.cli import FusionCLI

        # 创建CLI实例
        cli = FusionCLI()

        print("🚀 Claude-Ollama Fusion Engine v2")
        print("🤖 企业级AI协作开发框架")
        print("=" * 50)

        # 检查命令行参数
        if len(sys.argv) > 1:
            # 有参数，执行非交互模式
            # 解析命令行参数
            import argparse

            parser = argparse.ArgumentParser(
                description='Claude-Ollama Fusion Engine v2',
                add_help=False
            )

            parser.add_argument(
                'requirement',
                nargs='*',
                help='开发需求描述'
            )

            parser.add_argument(
                '--mode',
                choices=['auto', 'single', 'interactive'],
                default='auto',
                help='执行模式'
            )

            parser.add_argument(
                '--quality-threshold',
                type=float,
                default=0.8,
                help='质量阈值'
            )

            parser.add_argument(
                '--max-iterations',
                type=int,
                default=3,
                help='最大迭代次数'
            )

            parser.add_argument(
                '--output-dir',
                help='输出目录'
            )

            parser.add_argument(
                '--help',
                '-h',
                action='store_true',
                help='显示帮助信息'
            )

            args = parser.parse_args()

            # 显示帮助
            if args.help:
                print(__doc__)
                return 0

            # 如果有需求参数，执行任务
            if args.requirement:
                requirement = ' '.join(args.requirement)

                print(f"📋 执行任务: {requirement}")
                print(f"🔧 模式: {args.mode}")
                print(f"🎯 质量阈值: {args.quality_threshold}")
                print(f"🔄 最大迭代: {args.max_iterations}")
                print()

                # 初始化引擎
                cli.initialize_engine()

                # 执行任务
                from fusion_engine.v2.orchestrator import ExecutionMode
                result = cli.engine.run(
                    requirement,
                    ExecutionMode(args.mode),
                    quality_threshold=args.quality_threshold,
                    max_iterations=args.max_iterations,
                    output_dir=args.output_dir
                )

                # 显示结果
                cli._show_task_result(result)
                return 0

        else:
            # 无参数，启动交互模式
            print("🚀 启动交互模式...")
            print("💡 直接输入需求开始开发")
            print("💡 输入 'help' 查看命令帮助")
            print("💡 输入 'quit' 退出")
            print()

            # 初始化引擎并启动交互模式
            cli.initialize_engine()
            cli.start_interactive_mode()

        return 0

    except KeyboardInterrupt:
        print("\n👋 再见！")
        return 0
    except ImportError as e:
        print(f"❌ 导入失败: {str(e)}")
        print("请检查模块是否正确安装")
        return 1
    except Exception as e:
        print(f"❌ 执行失败: {str(e)}")
        return 1

if __name__ == "__main__":
    sys.exit(main())