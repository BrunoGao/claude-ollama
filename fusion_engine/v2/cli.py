#!/usr/bin/env python3
"""
Claude-Ollama Fusion Engine v2 - 交互式CLI
提供像claude一样的自然交互体验

使用方法:
    # 启动交互模式
    python -m fusion_engine.v2.cli

    # 直接执行任务
    python -m fusion_engine.v2.cli "创建一个用户登录系统"

    # 显示帮助
    python -m fusion_engine.v2.cli --help
"""

import sys
import os
import argparse
import readline  # 用于命令行历史和编辑
from pathlib import Path

# 添加路径
sys.path.insert(0, str(Path(__file__).parent))

from fusion_engine.v2 import FusionEngine, ExecutionMode, create_engine
from datetime import datetime

class FusionCLI:
    """交互式CLI类"""

    def __init__(self):
        self.engine = None
        self.session_id = self._generate_session_id()
        self.history = []
        self.config = None

    def _generate_session_id(self) -> str:
        """生成会话ID"""
        import uuid
        return f"session-{uuid.uuid4().hex[:8]}"

    def initialize_engine(self):
        """初始化引擎"""
        if self.engine is None:
            print("🚀 正在初始化 Claude-Ollama Fusion Engine v2...")
            self.engine = create_engine()

            # 检查状态
            status = self.engine.get_status()
            print(f"✅ 引擎已启动 (版本: {status['engine']['version']})")

            models_status = status.get('models', {})
            available_models = [k for k, v in models_status.items() if v]
            print(f"🤖 可用模型: {', '.join(available_models) if available_models else '无'}")

    def start_interactive_mode(self):
        """启动交互模式"""
        print(f"\n🎯 Claude-Ollama Fusion Engine v2 交互模式")
        print(f"💬 会话ID: {self.session_id}")
        print(f"🕐 启动时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"{'='*60}")
        print(f"💡 输入 'help' 查看命令帮助")
        print(f"💡 输入 'quit' 或 'exit' 退出")
        print(f"💡 直接输入需求开始开发")
        print(f"{'='*60}\n")

        while True:
            try:
                # 获取用户输入
                user_input = input("Fusion> ").strip()

                if not user_input:
                    continue

                # 处理特殊命令
                if self._handle_special_commands(user_input):
                    continue

                # 执行开发任务
                self._execute_task(user_input)

            except KeyboardInterrupt:
                print("\n👋 再见！")
                break
            except EOFError:
                print("\n👋 输入结束，再见！")
                break
            except Exception as e:
                print(f"❌ 错误: {str(e)}")
                continue

    def _handle_special_commands(self, user_input: str) -> bool:
        """处理特殊命令"""
        cmd = user_input.lower()

        # 帮助命令
        if cmd in ['help', 'h', '?']:
            self._show_help()
            return True

        # 退出命令
        elif cmd in ['quit', 'exit', 'q', 'bye']:
            return True  # 让主循环处理退出

        # 状态命令
        elif cmd in ['status', 'info']:
            self._show_status()
            return True

        # 历史命令
        elif cmd in ['history', 'his', 'ls']:
            self._show_history()
            return True

        # 清屏命令
        elif cmd in ['clear', 'cls']:
            self._clear_screen()
            return True

        # 配置命令
        elif cmd.startswith('config'):
            self._handle_config(cmd)
            return True

        # 模式切换
        elif cmd.startswith('mode'):
            self._handle_mode(cmd)
            return True

        # 快捷命令
        elif cmd.startswith('run '):
            # 去掉 'run ' 前缀，当作普通需求处理
            user_input = user_input[4:]
            self._execute_task(user_input)
            return True

        return False

    def _execute_task(self, requirement: str):
        """执行开发任务"""
        print(f"\n🚀 正在执行: {requirement}")
        print(f"🕐 开始时间: {datetime.now().strftime('%H:%M:%S')}")

        try:
            # 执行任务
            result = self.engine.run(requirement, ExecutionMode.AUTO)

            # 输出结果
            self._show_task_result(result)

            # 添加到历史
            self.history.append({
                'timestamp': datetime.now().isoformat(),
                'requirement': requirement,
                'success': result.success,
                'quality_score': result.final_quality_score,
                'iterations': result.iterations
            })

        except Exception as e:
            print(f"❌ 执行失败: {str(e)}")

    def _show_task_result(self, result):
        """显示任务结果"""
        print(f"\n{'='*60}")
        print(f"🎯 任务执行结果")
        print(f"{'='*60}")

        print(f"✅ 成功: {result.success}")
        print(f"⏱️  总耗时: {result.total_time:.2f} 秒")
        print(f"🔄 迭代次数: {result.iterations}")
        print(f"📊 质量评分: {result.final_quality_score:.2f}")
        print(f"📝 审批状态: {result.approval_status}")

        if result.file_info:
            print(f"\n📁 生成文件:")
            print(f"   • 文件名: {result.file_info['file_name']}")
            print(f"   • 类型: {result.file_info['file_type']}")
            print(f"   • 语言: {result.file_info['language']}")
            print(f"   • 行数: {result.file_info['lines_count']}")
            print(f"   • 大小: {result.file_info['size_bytes']} bytes")

        if not result.success:
            print(f"\n❌ 任务失败，请检查错误信息")
            if 'metadata' in result and 'error' in result.metadata:
                print(f"   错误: {result.metadata['error']}")

    def _show_help(self):
        """显示帮助信息"""
        print(f"\n📚 Claude-Ollama Fusion Engine v2 命令帮助")
        print(f"{'='*60}")
        print(f"\n🎯 基本命令:")
        print(f"  help, h, ?        - 显示此帮助信息")
        print(f"  quit, exit, q     - 退出程序")
        print(f"  status, info      - 显示系统状态")
        print(f"  history, his      - 显示历史记录")
        print(f"  clear, cls        - 清空屏幕")
        print(f"  mode [mode]      - 设置执行模式")
        print(f"  config show       - 显示当前配置")
        print(f"  config set <key> <value> - 设置配置项")
        print(f"\n💡 使用方法:")
        print(f"  • 直接输入需求开始开发:")
        print(f"    Fusion> 创建一个用户登录系统")
        print(f"    Fusion> 开发一个计算器应用")
        print(f"    Fusion> 实现REST API接口")
        print(f"\n  • 使用快捷命令:")
        print(f"    Fusion> run 创建一个简单的网站")
        print(f"    Fusion> mode auto 设置自动模式")
        print(f"    Fusion> config set quality_threshold 0.9")
        print(f"\n📋 执行模式:")
        print(f"  • auto - 自动模式，完整执行")
        print(f"  • single - 单次模式，不自动改进")
        print(f"  • interactive - 交互模式，每步确认")
        print(f"\n💡 示例需求:")
        print(f"  • '创建一个用户管理系统，支持注册、登录、权限管理'")
        print(f"  • '开发一个Python FastAPI项目，包含用户CRUD操作'")
        print(f"  • '实现一个响应式的电商网站前端，使用React和Tailwind'")
        print(f"  • '写一个数据处理的Python脚本，处理CSV文件并生成图表'")
        print(f"\n⚡ 高级功能:")
        print(f"  • 支持中文需求描述")
        print(f"  • 自动选择最适合的模型")
        print(f"  • 智能代码质量优化")
        print(f"  • 完整的开发过程追踪")

    def _show_status(self):
        """显示系统状态"""
        print(f"\n🔧 系统状态")
        print(f"{'='*60}")

        try:
            status = self.engine.get_status()

            print(f"🚀 引擎版本: {status['engine']['version']}")
            print(f"🌐 环境: {status['engine']['config']['environment']}")
            print(f"⏹️  运行时间: {status['engine']['uptime_seconds']:.1f}秒")

            print(f"\n📊 任务统计:")
            print(f"   • 总任务数: {status['tasks']['total_tasks']}")
            print(f"   • 完成任务: {status['tasks']['completed_tasks']}")
            print(f"   • 失败任务: {status['tasks']['failed_tasks']}")
            print(f"   • 成功率: {status['tasks']['success_rate']:.1%}")
            print(f"   • 平均质量: {status['tasks']['average_quality']:.2f}")

            print(f"\n🤖 模型状态:")
            models_status = status.get('models', {})
            for model, is_healthy in models_status.items():
                status_icon = "✅" if is_healthy else "❌"
                print(f"   {status_icon} {model}: {'正常' if is_healthy else '异常'}")

        except Exception as e:
            print(f"❌ 获取状态失败: {str(e)}")

    def _show_history(self):
        """显示历史记录"""
        print(f"\n📝 历史记录 (最近10条)")
        print(f"{'='*60}")

        if not self.history:
            print("暂无历史记录")
            return

        for i, record in enumerate(reversed(self.history[-10:]), 1):
            status_icon = "✅" if record['success'] else "❌"
            timestamp = datetime.fromisoformat(record['timestamp']).strftime('%m-%d %H:%M')
            quality = record.get('quality_score', 0)
            iterations = record.get('iterations', 0)

            print(f"{i:2d}. {status_icon} {timestamp} | 质量:{quality:.1f} | 迭代:{iterations} | {record['requirement'][:50]}{'...' if len(record['requirement']) > 50 else ''}")

    def _clear_screen(self):
        """清屏"""
        os.system('clear' if os.name == 'posix' else 'cls')

    def _handle_config(self, cmd: str):
        """处理配置命令"""
        if cmd == 'config':
            self._show_config()
        elif cmd.startswith('config show'):
            self._show_config()
        elif cmd.startswith('config set'):
            # 解析配置设置
            parts = cmd.split()
            if len(parts) >= 3:
                key = parts[2]
                value = parts[3] if len(parts) > 3 else ''
                self._set_config(key, value)
            else:
                print("❌ 用法: config set <key> <value>")
        else:
            print("❌ 未知配置命令")

    def _show_config(self):
        """显示当前配置"""
        print(f"\n⚙️ 当前配置")
        print(f"{'='*60}")

        try:
            config = self.engine.config
            print(f"版本: {config.get('system', {}).get('version', 'Unknown')}")
            print(f"环境: {config.get('system', {}).get('environment', 'development')}")

            quality_config = config.get('quality', {})
            print(f"\n质量控制:")
            print(f"  • 默认质量阈值: {quality_config.get('default_threshold', 'N/A')}")
            print(f"  • 最大迭代次数: {quality_config.get('max_iterations', 'N/A')}")
            print(f"  • 自动改进: {quality_config.get('auto_improve', 'N/A')}")

            monitoring_config = config.get('monitoring', {})
            if monitoring_config.get('metrics', {}).get('enabled'):
                print(f"  • 指标收集: 启用")
            else:
                print(f"  • 指标收集: 禁用")

        except Exception as e:
            print(f"❌ 显示配置失败: {str(e)}")

    def _set_config(self, key: str, value: str):
        """设置配置项"""
        # 这里可以实现配置持久化
        print(f"⚙️ 设置配置: {key} = {value}")
        # TODO: 实现配置保存到文件

    def _handle_mode(self, cmd: str):
        """处理模式命令"""
        parts = cmd.split()
        mode = parts[1] if len(parts) > 1 else 'auto'

        if mode in ['auto', 'single', 'interactive']:
            print(f"🔧 设置执行模式: {mode}")
            # TODO: 实现模式设置
        else:
            print(f"❌ 无效的模式: {mode}")
            print(f"可用模式: auto, single, interactive")

def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description='Claude-Ollama Fusion Engine v2 交互式CLI',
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
        help='执行模式 (默认: auto)'
    )

    parser.add_argument(
        '--quality-threshold',
        type=float,
        default=0.8,
        help='质量阈值 (0.0-1.0, 默认: 0.8)'
    )

    parser.add_argument(
        '--max-iterations',
        type=int,
        default=3,
        help='最大迭代次数 (默认: 3)'
    )

    parser.add_argument(
        '--output-dir',
        help='输出目录'
    )

    parser.add_argument(
        '--config',
        help='配置文件路径'
    )

    parser.add_argument(
        '-h', '--help',
        action='store_true',
        help='显示帮助信息'
    )

    args = parser.parse_args()

    # 显示帮助
    if args.help:
        print(__doc__)
        return

    try:
        # 创建CLI实例
        cli = FusionCLI()

        # 如果直接提供了需求，非交互模式
        if args.requirement:
            requirement = ' '.join(args.requirement)

            print(f"🚀 Claude-Ollama Fusion Engine v2")
            print(f"📋 需求: {requirement}")
            print(f"🔧 模式: {args.mode}")
            print(f"🎯 质量阈值: {args.quality_threshold}")
            print(f"🔄 最大迭代: {args.max_iterations}")
            print()

            # 初始化引擎并执行任务
            cli.initialize_engine()
            result = cli.engine.run(
                requirement,
                ExecutionMode(args.mode),
                quality_threshold=args.quality_threshold,
                max_iterations=args.max_iterations,
                output_dir=args.output_dir
            )

            # 显示结果
            cli._show_task_result(result)

        else:
            # 交互模式
            cli.initialize_engine()
            cli.start_interactive_mode()

    except KeyboardInterrupt:
        print("\n👋 再见！")
        return 0
    except Exception as e:
        print(f"❌ 程序执行失败: {str(e)}")
        return 1

if __name__ == "__main__":
    sys.exit(main())