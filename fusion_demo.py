#!/usr/bin/env python3
"""
Claude-Ollama Fusion Framework - 简化演示
企业级 AI 协作开发框架的一站式体验

现在只需要两行代码就能完成复杂的应用开发！
"""

import sys
import os

# 添加 claude_ollama 到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def demo_basic_usage():
    """基础使用演示"""
    print("🚀 Claude-Ollama Fusion Framework - 基础使用演示")
    print("=" * 60)

    try:
        from claude_ollama import Fusion

        # 一行代码创建 Fusion 实例
        fusion = Fusion()

        # 一行代码完成应用开发
        result = fusion.develop("创建一个贪吃蛇游戏，支持键盘控制和计分系统")

        print(f"✅ 开发成功: {result['success']}")
        print(f"📊 质量分数: {result['review']['score']:.2f}")
        print(f"📝 审批状态: {result['review']['status']}")
        print(f"📏 代码行数: {result['metadata']['lines_count']}")
        print(f"⏱️  执行时间: {result['execution_time']:.2f}秒")
        print(f"🔄 迭代次数: {result['iterations']}")

        return result

    except Exception as e:
        print(f"❌ 演示失败: {str(e)}")
        return None

def demo_advanced_usage():
    """高级使用演示"""
    print("\n🎯 Claude-Ollama Fusion Framework - 高级使用演示")
    print("=" * 60)

    try:
        from claude_ollama import Fusion

        fusion = Fusion()

        # 1. 项目规划
        print("📋 步骤1: 项目规划")
        plan = fusion.plan_project("开发一个待办事项管理应用")
        print(f"   - 预估工时: {plan.get('estimated_hours', 0)} 小时")
        print(f"   - 任务数量: {plan.get('task_count', 0)}")
        print(f"   - 技术栈: {', '.join(plan.get('technology_stack', []))}")

        # 2. 功能开发
        print("\n💻 步骤2: 功能开发")
        result = fusion.develop(
            "开发一个待办事项管理应用，支持增删改查和数据持久化",
            story_points=5,
            iterations=2
        )

        print(f"   - 开发成功: {result['success']}")
        print(f"   - 文件: {result['file_name']}")

        # 3. 代码审查
        print("\n🔍 步骤3: 代码审查")
        code = result['code']
        review = fusion.review_code(code, language='html')
        print(f"   - 审查分数: {review['score']:.2f}")
        print(f"   - 问题数量: {len(review.get('issues', []))}")

        # 4. 代码改进（如果需要）
        if review['score'] < 0.8:
            print("\n🔄 步骤4: 代码改进")
            feedback = "需要改进用户体验和代码结构"
            improved = fusion.improve_code(code, feedback, language='html')
            print(f"   - 改进成功: {improved['success']}")
            print(f"   - 改进量: {improved.get('improvements', 0)} 字符")

        return result

    except Exception as e:
        print(f"❌ 高级演示失败: {str(e)}")
        return None

def demo_batch_development():
    """批量开发演示"""
    print("\n📦 Claude-Ollama Fusion Framework - 批量开发演示")
    print("=" * 60)

    try:
        from claude_ollama import Fusion

        fusion = Fusion()

        # 批量开发多个小应用
        applications = [
            "创建一个计算器应用",
            "开发一个数字时钟",
            "制作一个待办事项列表",
            "写一个简单的记事本"
        ]

        batch_result = fusion.batch_develop(
            applications,
            output_dir="batch_demos",
            iterations=1
        )

        print(f"✅ 批量开发完成")
        print(f"📊 成功率: {batch_result['success_rate']:.1%}")
        print(f"⏱️  总时间: {batch_result['total_execution_time']:.2f}秒")
        print(f"📈 平均质量: {batch_result['summary']['average_quality']:.2f}")

        return batch_result

    except Exception as e:
        print(f"❌ 批量演示失败: {str(e)}")
        return None

def demo_system_status():
    """系统状态演示"""
    print("\n🔧 Claude-Ollama Fusion Framework - 系统状态")
    print("=" * 60)

    try:
        from claude_ollama import status

        system_info = status()

        print(f"🖥️  系统状态: {system_info['system_status']}")
        print(f"🤖 可用提供商:")
        for provider, status in system_info['providers'].items():
            status_icon = "✅" if status else "❌"
            print(f"   {status_icon} {provider}")

        print(f"📋 可用模型:")
        for provider, models in system_info['available_models'].items():
            print(f"   {provider}: {len(models)} 个模型")

        print(f"⚙️  配置信息:")
        config = system_info['config']
        print(f"   环境: {config['environment']}")
        print(f"   质量阈值: {config['quality_threshold']}")
        print(f"   最大迭代: {config['max_iterations']}")

        return system_info

    except Exception as e:
        print(f"❌ 状态检查失败: {str(e)}")
        return None

def show_comparison():
    """对比展示"""
    print("\n📈 Claude-Ollama vs 传统开发对比")
    print("=" * 60)

    comparison_data = [
        {
            "任务": "贪吃蛇游戏",
            "传统开发": "8-16小时",
            "Fusion开发": "1-2分钟",
            "效率提升": "480-960倍"
        },
        {
            "任务": "待办事项应用",
            "传统开发": "4-8小时",
            "Fusion开发": "1-2分钟",
            "效率提升": "240-480倍"
        },
        {
            "任务": "计算器应用",
            "传统开发": "2-4小时",
            "Fusion开发": "45秒",
            "效率提升": "160-320倍"
        }
    ]

    print(f"{'任务':<15} {'传统开发':<12} {'Fusion开发':<12} {'效率提升':<12}")
    print("-" * 60)

    for item in comparison_data:
        print(f"{item['任务']:<15} {item['传统开发']:<12} {item['Fusion开发']:<12} {item['效率提升']:<12}")

def show_usage_examples():
    """使用示例"""
    print("\n💡 使用示例")
    print("=" * 60)

    examples = [
        {
            "场景": "快速原型",
            "代码": "from claude_ollama import Fusion\nfusion = Fusion()\nresult = fusion.develop('创建一个用户登录页面')"
        },
        {
            "场景": "代码审查",
            "代码": "from claude_ollama import review\nresult = review(your_code, language='python')"
        },
        {
            "场景": "批量开发",
            "代码": "from claude_ollama import Fusion\nfusion = Fusion()\napps = ['计算器', '时钟', '记事本']\nresult = fusion.batch_develop(apps)"
        },
        {
            "场景": "项目分析",
            "代码": "from claude_ollama import Fusion\nfusion = Fusion()\nanalysis = fusion.analyze_project('/path/to/project')"
        }
    ]

    for i, example in enumerate(examples, 1):
        print(f"\n{i}. {example['场景']}:")
        print(f"   {example['code']}")

def main():
    """主演示函数"""
    print("🎊 Claude-Ollama Fusion Framework v2.0")
    print("企业级 AI 协作开发框架")
    print("现在真正实现了一行代码开发应用！")
    print("\n选择演示类型:")
    print("1. 基础使用 (推荐)")
    print("2. 高级使用")
    print("3. 批量开发")
    print("4. 系统状态")
    print("5. 全部演示")
    print("6. 使用示例")
    print("0. 退出")

    while True:
        try:
            choice = input("\n请选择 (0-6): ").strip()

            if choice == '0':
                print("👋 演示结束，感谢使用 Claude-Ollama Fusion Framework!")
                break
            elif choice == '1':
                demo_basic_usage()
            elif choice == '2':
                demo_advanced_usage()
            elif choice == '3':
                demo_batch_development()
            elif choice == '4':
                demo_system_status()
            elif choice == '5':
                demo_basic_usage()
                demo_advanced_usage()
                demo_batch_development()
                demo_system_status()
                show_comparison()
            elif choice == '6':
                show_usage_examples()
            else:
                print("❌ 无效选择，请输入 0-6")

        except KeyboardInterrupt:
            print("\n👋 演示被中断")
            break
        except Exception as e:
            print(f"❌ 演示出错: {str(e)}")

if __name__ == "__main__":
    main()