#!/usr/bin/env python3
"""
Claude-Ollama Fusion Engine v2 - 演示脚本
展示新架构的强大功能和易用性
"""

import sys
import time
from pathlib import Path

# 添加路径
sys.path.insert(0, str(Path(__file__).parent))

from fusion_engine.v2 import FusionEngine, ExecutionMode, create_engine

def demo_basic_usage():
    """基础使用演示"""
    print("🚀 Claude-Ollama Fusion Engine v2 - 基础使用演示")
    print("=" * 60)

    try:
        # 创建引擎实例
        engine = create_engine()

        # 检查状态
        status = engine.get_status()
        print(f"✅ 引擎状态: {status['engine']['version']}")
        print(f"🔧 系统环境: {status['engine']['config']['environment']}")
        print(f"🤖 模型状态: {status['models']}")

        # 简单开发任务
        print(f"\n📋 执行开发任务: 创建简单的计算器应用")
        start_time = time.time()

        result = engine.develop(
            "创建一个简单的网页计算器，支持基本四则运算，界面美观易用",
            quality_threshold=0.8,
            max_iterations=2
        )

        execution_time = time.time() - start_time

        print(f"\n✅ 开发完成!")
        print(f"⏱️  总耗时: {execution_time:.2f}秒")
        print(f"📊 质量评分: {result.final_quality_score:.2f}")
        print(f"📝 审批状态: {result.approval_status}")

        return result

    except Exception as e:
        print(f"❌ 演示失败: {str(e)}")
        return None

def demo_advanced_usage():
    """高级使用演示"""
    print("\n🎯 Claude-Ollama Fusion Engine v2 - 高级使用演示")
    print("=" * 60)

    try:
        # 使用自定义配置创建引擎
        engine = FusionEngine(config="fusion_config.yaml")

        # 执行复杂任务
        print(f"📋 执行复杂任务: 开发用户管理系统API")
        start_time = time.time()

        result = engine.run(
            "开发一个完整的用户管理系统API，包含用户注册、登录、权限管理等功能",
            mode=ExecutionMode.AUTO,
            quality_threshold=0.85,  # 更高的质量要求
            max_iterations=3,       # 更多迭代次数
            auto_improve=True
        )

        execution_time = time.time() - start_time

        print(f"\n✅ 开发完成!")
        print(f"⏱️  总耗时: {execution_time:.2f}秒")
        print(f"🔄 迭代次数: {result.iterations}")
        print(f"📊 质量评分: {result.final_quality_score:.2f}")
        print(f"📝 审批状态: {result.approval_status}")

        # 获取任务详情
        task_details = engine.get_task_details(result.task_id)
        if task_details:
            print(f"\n📋 任务详情:")
            print(f"   任务ID: {task_details['task_id']}")
            print(f"   状态: {task_details['status']}")
            print(f"   迭代次数: {len(task_details['iterations'])}")

        return result

    except Exception as e:
        print(f"❌ 演示失败: {str(e)}")
        return None

def demo_separated_tasks():
    """分离任务演示"""
    print("\n🔬 Claude-Ollama Fusion Engine v2 - 分离任务演示")
    print("=" * 60)

    try:
        engine = create_engine()

        # 1. 仅需求分析
        print("🧠 第一步: Claude需求分析...")
        analysis = engine.analyze("创建一个在线任务管理系统")
        print(f"✅ 分析完成，标题: {analysis.get('title', '')}")
        print(f"🎯 目标: {analysis.get('objective', '')}")

        # 2. 仅代码审查
        print("\n🔍 第二步: Claude代码审查...")
        sample_code = """
def calculate(a, b, operation):
    if operation == '+':
        return a + b
    elif operation == '-':
        return a - b
    else:
        return None
"""
        review = engine.review_code(sample_code, "python")
        print(f"✅ 审查完成，质量评分: {review.get('quality_score', 0):.2f}")
        print(f"📝 审批状态: {review.get('approval_status', '')}")

        return True

    except Exception as e:
        print(f"❌ 演示失败: {str(e)}")
        return False

def demo_metrics_and_monitoring():
    """指标和监控演示"""
    print("\n📊 Claude-Ollama Fusion Engine v2 - 指标监控演示")
    print("=" * 60)

    try:
        engine = create_engine()

        # 获取系统状态
        status = engine.get_status()
        print(f"📈 系统状态:")
        print(f"   总任务数: {status['tasks']['total_tasks']}")
        print(f"   完成任务数: {status['tasks']['completed_tasks']}")
        print(f"   成功率: {status['tasks']['success_rate']:.2%}")
        print(f"   平均质量: {status['tasks']['average_quality']:.2f}")

        # 获取性能指标
        metrics = engine.get_metrics(days=7)
        if 'error' not in metrics:
            print(f"\n📊 性能指标 (最近7天):")
            overview = metrics['overview']
            print(f"   总任务: {overview['total_tasks']}")
            print(f"   成功率: {overview['success_rate']:.2%}")
            performance = metrics['performance']
            print(f"   平均耗时: {performance['average_duration']:.2f}秒")
            print(f"   平均质量: {performance['average_quality']:.2f}")

        # 列出任务历史
        tasks = engine.list_tasks(limit=5)
        if tasks:
            print(f"\n📝 最近任务:")
            for task in tasks:
                print(f"   • {task['task_id'][:8]}... | {task['status']} | 质量:{task['quality_score']:.2f}")

        return True

    except Exception as e:
        print(f"❌ 演示失败: {str(e)}")
        return False

def demo_comparison_with_v1():
    """与v1版本对比演示"""
    print("\n🔄 Claude-Ollama Fusion Engine v2 - 版本对比演示")
    print("=" * 60)

    comparison_data = {
        "架构设计": {
            "v1": "线性脚本式，无状态管理",
            "v2": "结构化契约系统，完整状态管理"
        },
        "数据交换": {
            "v1": "非结构化文本传递",
            "v2": "JSON Contract标准化"
        },
        "质量保证": {
            "v1": "单次审查",
            "v2": "自动循环优化机制"
        },
        "可观测性": {
            "v1": "基本日志记录",
            "v2": "完整指标收集和Dashboard"
        },
        "配置管理": {
            "v1": "硬编码配置",
            "v2": "YAML配置文件，环境分离"
        },
        "API设计": {
            "v1": "fusion.develop()单一接口",
            "v2": "多层次API：engine.run(), engine.analyze(), engine.review()"
        }
    }

    print("🆚 V1 vs V2 功能对比:")
    for aspect, comparison in comparison_data.items():
        print(f"\n📌 {aspect}:")
        print(f"   V1: {comparison['v1']}")
        print(f"   V2: {comparison['v2']}")

    print(f"\n✨ V2 主要优势:")
    print(f"   • 工程化、模块化、可演化")
    print(f"   • 自动循环优化，质量保证")
    print(f"   • 完整的可观测性和监控")
    print(f"   • 标准化的API和配置")
    print(f"   • 企业级的可靠性和扩展性")

    return True

def main():
    """主演示函数"""
    print("🎉 欢迎使用 Claude-Ollama Fusion Engine v2!")
    print("这是一个演示脚本，展示v2版本的强大功能和改进")
    print()

    # 检查环境
    print("🔧 环境检查...")
    try:
        from fusion_engine.v2 import __version__
        print(f"✅ Fusion Engine v{__version__} 已安装")
    except ImportError:
        print("❌ Fusion Engine v2 未正确安装")
        return

    # 运行演示
    demos = [
        ("基础使用", demo_basic_usage),
        ("高级使用", demo_advanced_usage),
        ("分离任务", demo_separated_tasks),
        ("指标监控", demo_metrics_and_monitoring),
        ("版本对比", demo_comparison_with_v1)
    ]

    results = []
    for demo_name, demo_func in demos:
        try:
            print(f"\n{'='*80}")
            print(f"🚀 开始演示: {demo_name}")
            print(f"{'='*80}")

            result = demo_func()
            results.append((demo_name, "成功" if result else "失败"))

        except Exception as e:
            print(f"❌ {demo_name}演示失败: {str(e)}")
            results.append((demo_name, f"失败: {str(e)}"))

    # 输出演示总结
    print(f"\n{'='*80}")
    print(f"📊 演示完成总结")
    print(f"{'='*80}")

    for demo_name, status in results:
        icon = "✅" if "成功" in status else "❌"
        print(f"{icon} {demo_name}: {status}")

    success_count = sum(1 for _, status in results if "成功" in status)
    print(f"\n🎯 总体成功率: {success_count}/{len(results)} ({success_count/len(results)*100:.1f}%)")

    if success_count == len(results):
        print(f"\n🎉 所有演示都成功了！Fusion Engine v2 运行良好！")
    else:
        print(f"\n⚠️  部分演示失败，请检查配置和环境")

if __name__ == "__main__":
    main()