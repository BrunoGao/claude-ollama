"""
Claude-Ollama Fusion Framework - 统一工作流
封装常用的开发工作流模板
"""

from typing import Dict, List, Optional, Any
from pathlib import Path
import json

from ..core.orchestrator import ClaudeOllamaOrchestrator, FusionResult
from ..core.config import FusionConfig

class FusionWorkflow:
    """
    Claude-Ollama 融合工作流

    提供常用开发场景的标准工作流模板
    """

    def __init__(self, config: FusionConfig = None):
        self.config = config or FusionConfig.from_env()
        self.orchestrator = ClaudeOllamaOrchestrator(self.config)

    def develop_feature(self, requirement: str, **kwargs) -> Dict[str, Any]:
        """
        功能开发工作流

        Args:
            requirement: 功能需求描述
            **kwargs: 其他参数
                - story_points: 故事点数 (默认: 3)
                - output_dir: 输出目录
                - iterations: 最大迭代次数
                - auto_improve: 是否自动改进

        Returns:
            dict: 开发结果
        """
        result = self.orchestrator.develop_feature(requirement, **kwargs)

        # 转换为字典格式返回
        return {
            "success": result.success,
            "requirement": result.requirement,
            "code": result.code,
            "file_name": result.metadata.get('file_name', 'main.html'),
            "language": result.metadata.get('language', 'unknown'),
            "lines_count": result.metadata.get('lines_count', 0),
            "review": result.review,
            "execution_time": result.execution_time,
            "iterations": result.iterations,
            "metadata": result.metadata,
            "plan": result.plan
        }

    def review_code(self, code: str, language: str = "auto", **kwargs) -> Dict[str, Any]:
        """
        代码审查工作流

        Args:
            code: 要审查的代码
            language: 编程语言
            **kwargs: 其他参数
                - context: 上下文信息
                - strict_mode: 严格模式

        Returns:
            dict: 审查结果
        """
        context = kwargs.get('context', {})
        if 'requirement' not in context:
            context['requirement'] = {'title': '代码审查', 'description': '用户提供的代码'}

        result = self.orchestrator.review_code_only(code, language, context)

        # 添加工作流特定信息
        result.update({
            "workflow": "code_review",
            "language": language,
            "code_length": len(code),
            "timestamp": str(result.get('timestamp', ''))
        })

        return result

    def improve_code(self, code: str, feedback: str, language: str = "auto", **kwargs) -> Dict[str, Any]:
        """
        代码改进工作流

        Args:
            code: 原始代码
            feedback: 改进反馈
            language: 编程语言
            **kwargs: 其他参数
                - context: 上下文信息

        Returns:
            dict: 改进结果
        """
        from ..core.executor import GeneratedCode, DevelopmentTask, TaskType

        # 创建 GeneratedCode 对象
        generated_code = GeneratedCode(
            content=code,
            file_type="unknown",
            file_name="improved_code",
            language=language,
            size_bytes=len(code.encode('utf-8')),
            lines_count=len(code.split('\n')),
            metadata={}
        )

        # 创建虚拟任务
        task = DevelopmentTask(
            id="improve_task",
            title="代码改进",
            description=f"根据反馈改进代码: {feedback}",
            task_type=TaskType.MAINTENANCE,
            estimated_hours=1,
            dependencies=[]
        )

        context = kwargs.get('context', {})

        try:
            # 执行改进
            improved_code = self.orchestrator.executor.improve_code(
                generated_code, feedback, [feedback]
            )

            # 审查改进后的代码
            review_result = self.orchestrator.review_code_only(
                improved_code.content, language, context
            )

            return {
                "success": True,
                "original_code": code,
                "improved_code": improved_code.content,
                "improvements": len(improved_code.content) - len(code),
                "review": review_result,
                "file_name": improved_code.file_name,
                "language": improved_code.language,
                "metadata": improved_code.metadata
            }

        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "original_code": code,
                "improved_code": code
            }

    def plan_project(self, requirement: str, **kwargs) -> Dict[str, Any]:
        """
        项目规划工作流

        Args:
            requirement: 项目需求
            **kwargs: 其他参数
                - complexity: 复杂度级别 (low/medium/high)
                - team_size: 团队大小
                - timeline: 时间线

        Returns:
            dict: 项目计划
        """
        try:
            plan = self.orchestrator.planner.generate_execution_plan(requirement)

            return {
                "success": True,
                "requirement": requirement,
                "plan": plan,
                "estimated_hours": plan.get('total_estimated_hours', 0),
                "task_count": len(plan.get('tasks', [])),
                "complexity_score": plan.get('technical_plan', {}).get('complexity_score', 0),
                "technology_stack": plan.get('technical_plan', {}).get('technology_stack', []),
                "components": plan.get('technical_plan', {}).get('components', [])
            }

        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "requirement": requirement
            }

    def generate_documentation(self, code: str, project_info: Dict = None, **kwargs) -> Dict[str, Any]:
        """
        文档生成工作流

        Args:
            code: 源代码
            project_info: 项目信息
            **kwargs: 其他参数
                - doc_types: 要生成的文档类型
                - language: 编程语言

        Returns:
            dict: 生成的文档
        """
        from ..core.executor import GeneratedCode, DevelopmentTask, TaskType

        # 创建 GeneratedCode 对象
        generated_code = GeneratedCode(
            content=code,
            file_type="unknown",
            file_name="documented_code",
            language=kwargs.get('language', 'auto'),
            size_bytes=len(code.encode('utf-8')),
            lines_count=len(code.split('\n')),
            metadata={}
        )

        # 创建虚拟任务
        task = DevelopmentTask(
            id="doc_task",
            title="生成文档",
            description="为代码生成完整文档",
            task_type=TaskType.DOCUMENTATION,
            estimated_hours=1,
            dependencies=[]
        )

        context = {
            'requirement': {
                'title': project_info.get('title', '文档生成'),
                'description': project_info.get('description', '为代码生成文档')
            },
            'technical_plan': {
                'architecture': project_info.get('architecture', '文档系统'),
                'technology_stack': project_info.get('technology_stack', ['Markdown', 'HTML'])
            }
        }

        try:
            # 生成文档
            docs = self.orchestrator.executor.generate_documentation(generated_code, context)

            return {
                "success": True,
                "documentation": {
                    "api_docs": docs.api_docs,
                    "user_guide": docs.user_guide,
                    "developer_docs": docs.developer_docs,
                    "readme": docs.readme
                },
                "coverage_target": docs.coverage_target,
                "metadata": {
                    "code_length": len(code),
                    "project_info": project_info
                }
            }

        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "documentation": {}
            }

    def create_test_suite(self, code: str, requirements: List[str], **kwargs) -> Dict[str, Any]:
        """
        测试套件生成工作流

        Args:
            code: 源代码
            requirements: 测试需求
            **kwargs: 其他参数
                - test_framework: 测试框架
                - language: 编程语言

        Returns:
            dict: 测试套件
        """
        from ..core.executor import GeneratedCode, DevelopmentTask, TaskType

        # 创建 GeneratedCode 对象
        generated_code = GeneratedCode(
            content=code,
            file_type="unknown",
            file_name="tested_code",
            language=kwargs.get('language', 'auto'),
            size_bytes=len(code.encode('utf-8')),
            lines_count=len(code.split('\n')),
            metadata={}
        )

        # 创建虚拟任务
        task = DevelopmentTask(
            id="test_task",
            title="生成测试",
            description="为代码生成测试套件",
            task_type=TaskType.TESTING,
            estimated_hours=1,
            dependencies=[]
        )

        try:
            # 生成测试
            tests = self.orchestrator.executor.generate_tests(generated_code, requirements)

            return {
                "success": True,
                "test_suite": {
                    "unit_tests": tests.unit_tests,
                    "integration_tests": tests.integration_tests,
                    "e2e_tests": tests.e2e_tests
                },
                "coverage_target": tests.coverage_target,
                "requirements_count": len(requirements),
                "metadata": {
                    "code_length": len(code),
                    "test_framework": kwargs.get('test_framework', 'auto')
                }
            }

        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "test_suite": {}
            }

    def batch_develop(self, requirements: List[str], **kwargs) -> Dict[str, Any]:
        """
        批量开发工作流

        Args:
            requirements: 需求列表
            **kwargs: 其他参数

        Returns:
            dict: 批量开发结果
        """
        results = []
        total_time = 0
        success_count = 0

        for i, requirement in enumerate(requirements):
            print(f"\n📋 批量开发 {i+1}/{len(requirements)}: {requirement}")

            # 为每个需求设置独立的输出目录
            output_dir = Path(kwargs.get('output_dir', 'batch_projects')) / f"project_{i+1}"

            result = self.develop_feature(
                requirement,
                output_dir=str(output_dir),
                **{k: v for k, v in kwargs.items() if k != 'output_dir'}
            )

            results.append(result)
            total_time += result.get('execution_time', 0)

            if result.get('success'):
                success_count += 1

        return {
            "success": True,
            "total_count": len(requirements),
            "success_count": success_count,
            "failure_count": len(requirements) - success_count,
            "success_rate": success_count / len(requirements),
            "total_execution_time": total_time,
            "average_execution_time": total_time / len(requirements),
            "results": results,
            "summary": {
                "best_quality": max(r.get('review', {}).get('score', 0) for r in results),
                "worst_quality": min(r.get('review', {}).get('score', 0) for r in results),
                "average_quality": sum(r.get('review', {}).get('score', 0) for r in results) / len(results)
            }
        }

    def analyze_project(self, project_path: str, **kwargs) -> Dict[str, Any]:
        """
        项目分析工作流

        Args:
            project_path: 项目路径
            **kwargs: 其他参数

        Returns:
            dict: 项目分析结果
        """
        project_path = Path(project_path)

        if not project_path.exists():
            return {
                "success": False,
                "error": f"项目路径不存在: {project_path}"
            }

        try:
            # 扫描项目文件
            code_files = []
            for pattern in ['*.py', '*.js', '*.html', '*.css', '*.java', '*.cpp', '*.cs']:
                code_files.extend(project_path.rglob(pattern))

            # 分析代码文件
            analysis_results = []
            total_issues = 0
            total_lines = 0

            for file_path in code_files:
                try:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        content = f.read()

                    # 检测语言
                    language = self._detect_language(file_path.suffix)

                    # 代码审查
                    review_result = self.review_code(
                        content,
                        language=language,
                        context={'file_path': str(file_path)}
                    )

                    analysis_results.append({
                        "file_path": str(file_path.relative_to(project_path)),
                        "language": language,
                        "lines_count": len(content.split('\n')),
                        "review": review_result
                    })

                    total_lines += len(content.split('\n'))
                    total_issues += review_result.get('issues', [])

                except Exception as e:
                    analysis_results.append({
                        "file_path": str(file_path.relative_to(project_path)),
                        "error": str(e)
                    })

            # 计算项目统计
            avg_quality = sum(
                r.get('review', {}).get('score', 0)
                for r in analysis_results
                if 'review' in r
            ) / len(analysis_results) if analysis_results else 0

            return {
                "success": True,
                "project_path": str(project_path),
                "file_count": len(code_files),
                "total_lines": total_lines,
                "total_issues": len(total_issues),
                "average_quality": avg_quality,
                "language_distribution": self._analyze_language_distribution(analysis_results),
                "files": analysis_results,
                "summary": {
                    "health_status": "healthy" if avg_quality >= 0.8 else "needs_attention" if avg_quality >= 0.6 else "poor",
                    "recommendations": self._generate_project_recommendations(analysis_results)
                }
            }

        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "project_path": str(project_path)
            }

    def _detect_language(self, file_extension: str) -> str:
        """检测编程语言"""
        language_mapping = {
            '.py': 'python',
            '.js': 'javascript',
            '.html': 'html',
            '.css': 'css',
            '.java': 'java',
            '.cpp': 'cpp',
            '.cs': 'csharp',
            '.php': 'php',
            '.rb': 'ruby',
            '.go': 'go',
            '.rs': 'rust',
            '.ts': 'typescript'
        }
        return language_mapping.get(file_extension.lower(), 'unknown')

    def _analyze_language_distribution(self, analysis_results: List[Dict]) -> Dict[str, int]:
        """分析语言分布"""
        distribution = {}
        for result in analysis_results:
            language = result.get('language', 'unknown')
            distribution[language] = distribution.get(language, 0) + 1
        return distribution

    def _generate_project_recommendations(self, analysis_results: List[Dict]) -> List[str]:
        """生成项目改进建议"""
        recommendations = []

        # 分析常见问题
        issue_types = {}
        total_issues = 0

        for result in analysis_results:
            if 'review' in result and 'issues' in result['review']:
                for issue in result['review']['issues']:
                    category = issue.get('category', 'unknown')
                    issue_types[category] = issue_types.get(category, 0) + 1
                    total_issues += 1

        # 生成建议
        if total_issues == 0:
            recommendations.append("代码质量优秀，继续保持")
        else:
            recommendations.append(f"发现 {total_issues} 个需要改进的问题")

        # 针对最常见问题类型提供建议
        if issue_types:
            most_common = max(issue_types.items(), key=lambda x: x[1])
            if most_common[0] == 'documentation':
                recommendations.append("建议增加代码注释和文档")
            elif most_common[0] == 'best_practices':
                recommendations.append("建议遵循编码最佳实践")
            elif most_common[0] == 'security':
                recommendations.append("需要关注安全性问题")
            elif most_common[0] == 'performance':
                recommendations.append("建议优化性能瓶颈")

        return recommendations