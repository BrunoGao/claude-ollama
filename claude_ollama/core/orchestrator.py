"""
Claude-Ollama Fusion Framework - 核心编排器
统一协调三层架构的协同工作
"""

import time
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from pathlib import Path

from .config import FusionConfig, get_config
from .client import get_client, ModelProvider
from .planner import ClaudePlanner
from .executor import OllamaExecutor
from .reviewer import ClaudeReviewer

@dataclass
class FusionResult:
    """融合执行结果"""
    requirement: str
    plan: Dict[str, Any]
    code: str
    review: Dict[str, Any]
    metadata: Dict[str, Any]
    success: bool
    execution_time: float
    iterations: int

class ClaudeOllamaOrchestrator:
    """
    Claude-Ollama 融合编排器

    协调三层架构的工作流程：
    1. Claude Planner - 分析和策划
    2. Ollama Executor - 代码生成和执行
    3. Claude Reviewer - 审查和优化
    """

    def __init__(self, config: FusionConfig = None):
        self.config = config or get_config()

        # 初始化三层组件
        self.planner = ClaudePlanner()
        self.executor = OllamaExecutor()
        self.reviewer = ClaudeReviewer()

        # 配置质量阈值
        self.quality_threshold = self.config.quality_threshold
        self.max_iterations = self.config.max_iterations
        self.auto_improvement = self.config.auto_improvement

    def get_system_status(self) -> Dict[str, Any]:
        """获取系统状态"""
        client = get_client()
        health_status = client.health_check()
        available_models = client.list_all_models()

        return {
            "system_status": "healthy" if any(health_status.values()) else "unhealthy",
            "providers": {
                provider.value: status
                for provider, status in health_status.items()
            },
            "available_models": {
                provider.value: models
                for provider, models in available_models.items()
            },
            "config": {
                "environment": self.config.environment.value,
                "quality_threshold": self.quality_threshold,
                "max_iterations": self.max_iterations,
                "auto_improvement": self.auto_improvement
            },
            "timestamp": time.time()
        }

    def develop_feature(self, requirement: str, **kwargs) -> FusionResult:
        """
        功能开发一站式工作流

        Args:
            requirement: 功能需求描述
            **kwargs: 其他参数
                - story_points: 故事点数
                - iterations: 最大迭代次数
                - auto_improve: 是否自动改进
                - output_dir: 输出目录

        Returns:
            FusionResult: 开发结果
        """
        start_time = time.time()

        # 提取参数
        story_points = kwargs.get('story_points', 3)
        max_iterations = kwargs.get('iterations', self.max_iterations)
        auto_improve = kwargs.get('auto_improve', self.auto_improvement)
        output_dir = Path(kwargs.get('output_dir', 'generated_projects'))

        print(f"🚀 开始功能开发: {requirement}")
        print(f"📊 故事点: {story_points}, 最大迭代: {max_iterations}")

        try:
            # 第一阶段：需求分析和技术规划
            print("📋 第一阶段: 需求分析和技术规划...")
            plan = self.planner.generate_execution_plan(requirement)

            # 构建执行上下文
            requirement_obj = plan.get('requirement')
            technical_plan_obj = plan.get('technical_plan')
            context = {
                'requirement': {
                    'title': getattr(requirement_obj, 'title', ''),
                    'description': getattr(requirement_obj, 'description', ''),
                    'user_story': getattr(requirement_obj, 'user_story', ''),
                    'acceptance_criteria': getattr(requirement_obj, 'acceptance_criteria', []),
                    'story_points': getattr(requirement_obj, 'story_points', story_points)
                } if requirement_obj else {},
                'technical_plan': {
                    'architecture': getattr(technical_plan_obj, 'architecture', ''),
                    'technology_stack': getattr(technical_plan_obj, 'technology_stack', []),
                    'components': getattr(technical_plan_obj, 'components', []),
                    'dependencies': getattr(technical_plan_obj, 'dependencies', []),
                    'estimation_hours': getattr(technical_plan_obj, 'estimation_hours', 0),
                    'complexity_score': getattr(technical_plan_obj, 'complexity_score', 0.5)
                } if technical_plan_obj else {},
                'tasks': plan.get('tasks', []),
                'story_points': story_points
            }

            # 第二阶段：代码生成
            print("💻 第二阶段: 代码生成...")
            main_task = self._get_main_task(plan.get('tasks', []))

            if main_task:
                generated_code = self.executor.generate_code(main_task, context)
            else:
                # 如果没有明确的任务，使用需求描述
                task_description = requirement
                from .executor import DevelopmentTask, TaskType
                fallback_task = DevelopmentTask(
                    id="main_task",
                    title=requirement[:50],
                    description=task_description,
                    task_type=TaskType.FEATURE_DEVELOPMENT,
                    estimated_hours=story_points * 2,
                    dependencies=[]
                )
                generated_code = self.executor.generate_code(fallback_task, context)

            # 第三阶段：代码审查
            print("🔍 第三阶段: 代码审查...")
            review_report = self.reviewer.review_code(generated_code, context)

            # 第四阶段：迭代改进（如果需要）
            iterations_used = 1
            final_code = generated_code
            final_review = review_report

            if auto_improve and review_report.approval_status != "APPROVED":
                print("🔄 第四阶段: 迭代改进...")

                for iteration in range(1, max_iterations):
                    if final_review.approval_status == "APPROVED":
                        break

                    print(f"  第 {iteration + 1} 次改进...")

                    # 生成改进建议
                    improvement_suggestions = self.reviewer.generate_improvement_suggestions(final_review)

                    if improvement_suggestions.get('auto_fix_possible', False):
                        # 自动修复
                        feedback = improvement_suggestions['message']
                        suggestions = improvement_suggestions.get('suggestions', [])

                        improved_code = self.executor.improve_code(
                            final_code, feedback, suggestions
                        )

                        # 重新审查
                        final_review = self.reviewer.review_code(improved_code, context)
                        final_code = improved_code
                        iterations_used += 1

                        print(f"    质量分数: {final_review.quality_score.overall:.2f}")

                        if final_review.approval_status == "APPROVED":
                            print("  ✅ 改进完成，代码已通过审查")
                            break
                    else:
                        print("  ⚠️ 需要手动改进，自动改进终止")
                        break

            execution_time = time.time() - start_time

            # 构建结果
            result = FusionResult(
                requirement=requirement,
                plan=plan,
                code=final_code.content,
                review={
                    "score": final_review.quality_score.overall,
                    "status": final_review.approval_status,
                    "issues": len(final_review.issues),
                    "strengths": final_review.strengths,
                    "recommendations": final_review.recommendations,
                    "detailed_report": final_review
                },
                metadata={
                    "iterations": iterations_used,
                    "execution_time": execution_time,
                    "file_name": final_code.file_name,
                    "language": final_code.language,
                    "lines_count": final_code.lines_count,
                    "size_bytes": final_code.size_bytes,
                    "story_points": story_points
                },
                success=final_review.approval_status in ["APPROVED", "NEEDS_REVISION"],
                execution_time=execution_time,
                iterations=iterations_used
            )

            # 保存结果到文件
            self._save_result(result, output_dir)

            # 输出结果摘要
            self._print_summary(result)

            return result

        except Exception as e:
            execution_time = time.time() - start_time
            print(f"❌ 开发失败: {str(e)}")

            return FusionResult(
                requirement=requirement,
                plan={},
                code="",
                review={"error": str(e)},
                metadata={"error": str(e)},
                success=False,
                execution_time=execution_time,
                iterations=0
            )

    def review_code_only(self, code: str, language: str = "auto", context: Dict = None) -> Dict[str, Any]:
        """仅执行代码审查"""
        from .executor import GeneratedCode

        # 创建GeneratedCode对象
        generated_code = GeneratedCode(
            content=code,
            file_type="unknown",
            file_name="review_target",
            language=language,
            size_bytes=len(code.encode('utf-8')),
            lines_count=len(code.split('\n')),
            metadata={}
        )

        # 执行审查
        review_report = self.reviewer.review_code(generated_code, context or {})

        return {
            "score": review_report.quality_score.overall,
            "status": review_report.approval_status,
            "issues": [
                {
                    "category": issue.category.value,
                    "severity": issue.severity.value,
                    "line": issue.line_number,
                    "message": issue.message,
                    "suggestion": issue.suggestion
                }
                for issue in review_report.issues
            ],
            "strengths": review_report.strengths,
            "recommendations": review_report.recommendations,
            "detailed_scores": {
                "overall": review_report.quality_score.overall,
                "correctness": review_report.quality_score.correctness,
                "maintainability": review_report.quality_score.maintainability,
                "security": review_report.quality_score.security,
                "performance": review_report.quality_score.performance,
                "documentation": review_report.quality_score.documentation,
                "best_practices": review_report.quality_score.best_practices
            }
        }

    def _get_main_task(self, tasks: List) -> Optional:
        """获取主要开发任务"""
        # 优先选择功能开发任务
        for task in tasks:
            if hasattr(task, 'task_type') and task.task_type.value == 'feature_development':
                return task

        # 如果没有功能开发任务，选择第一个任务
        return tasks[0] if tasks else None

    def _save_result(self, result: FusionResult, output_dir: Path):
        """保存结果到文件"""
        output_dir.mkdir(parents=True, exist_ok=True)

        # 生成项目名称
        project_name = result.requirement[:30].replace(' ', '_').replace('/', '_')
        timestamp = time.strftime("%Y%m%d_%H%M%S")

        project_dir = output_dir / f"{project_name}_{timestamp}"
        project_dir.mkdir(exist_ok=True)

        # 保存代码文件
        code_file = project_dir / result.metadata.get('file_name', 'main.html')
        with open(code_file, 'w', encoding='utf-8') as f:
            f.write(result.code)

        # 保存元数据
        import json
        metadata_file = project_dir / 'fusion_result.json'
        with open(metadata_file, 'w', encoding='utf-8') as f:
            # 序列化结果（去除不可序列化的对象）
            serializable_result = {
                "requirement": result.requirement,
                "review": result.review,
                "metadata": result.metadata,
                "success": result.success,
                "execution_time": result.execution_time,
                "iterations": result.iterations
            }
            json.dump(serializable_result, f, indent=2, ensure_ascii=False)

        # 保存使用说明
        readme_content = f"""# {result.requirement}

## 开发信息
- **开发时间**: {result.execution_time:.2f} 秒
- **迭代次数**: {result.iterations}
- **质量分数**: {result.review['score']:.2f}
- **审批状态**: {result.review['status']}

## 代码信息
- **文件**: {result.metadata.get('file_name', 'main.html')}
- **语言**: {result.metadata.get('language', 'unknown')}
- **行数**: {result.metadata.get('lines_count', 0)}
- **大小**: {result.metadata.get('size_bytes', 0)} 字节

## 质量评估
### 分数详情
- 整体质量: {result.review.get('detailed_scores', {}).get('overall', 'N/A')}
- 功能正确性: {result.review.get('detailed_scores', {}).get('correctness', 'N/A')}
- 可维护性: {result.review.get('detailed_scores', {}).get('maintainability', 'N/A')}
- 安全性: {result.review.get('detailed_scores', {}).get('security', 'N/A')}
- 性能: {result.review.get('detailed_scores', {}).get('performance', 'N/A')}
- 文档完整性: {result.review.get('detailed_scores', {}).get('documentation', 'N/A')}
- 最佳实践: {result.review.get('detailed_scores', {}).get('best_practices', 'N/A')}

### 优点
{chr(10).join(f"- {strength}" for strength in result.review.get('strengths', []))}

### 改进建议
{chr(10).join(f"- {rec}" for rec in result.review.get('recommendations', []))}

### 发现的问题
{chr(10).join(f"- {issue}" for issue in result.review.get('issues', []))}

## 使用方法
1. 直接打开 `{result.metadata.get('file_name', 'main.html')}` 文件
2. 或使用本地服务器：
   ```bash
   python -m http.server 8000
   # 然后访问 http://localhost:8000
   ```

## 开发信息
- **框架**: Claude-Ollama Fusion Framework
- **版本**: 2.0.0
- **开发时间**: {time.strftime('%Y-%m-%d %H:%M:%S')}
"""

        readme_file = project_dir / 'README.md'
        with open(readme_file, 'w', encoding='utf-8') as f:
            f.write(readme_content)

        print(f"💾 项目已保存到: {project_dir}")

    def _print_summary(self, result: FusionResult):
        """打印结果摘要"""
        print(f"\n🎉 开发完成！")
        print("=" * 50)
        print(f"✅ 成功: {result.success}")
        print(f"⏱️  执行时间: {result.execution_time:.2f} 秒")
        print(f"🔄 迭代次数: {result.iterations}")
        print(f"📊 质量分数: {result.review['score']:.2f}")
        print(f"📝 审批状态: {result.review['status']}")
        print(f"📏 代码规模: {result.metadata.get('lines_count', 0)} 行")
        print(f"💾 文件: {result.metadata.get('file_name', 'unknown')}")

        if result.review.get('strengths'):
            print(f"\n🌟 主要优点:")
            for strength in result.review['strengths'][:3]:
                print(f"   • {strength}")

        if result.review.get('recommendations'):
            print(f"\n💡 改进建议:")
            for rec in result.review['recommendations'][:3]:
                print(f"   • {rec}")

        if result.review['status'] == "APPROVED":
            print(f"\n🎯 代码质量优秀，可以直接使用！")
        elif result.review['status'] == "NEEDS_REVISION":
            print(f"\n⚠️  代码需要小幅改进")
        else:
            print(f"\n❌ 代码需要重新生成")