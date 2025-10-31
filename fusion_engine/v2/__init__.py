"""
Claude-Ollama Fusion Engine v2
企业级AI协作开发框架

一个标准化、可复用的Claude-Ollama自动开发系统：
- Claude负责：需求分析、技术方案设计、代码审查
- Ollama负责：具体代码生成和实现
- 自动循环优化机制
- 结构化契约系统
- 完整的可观测性和监控

使用示例:
    from fusion_engine.v2 import FusionEngine

    # 简单调用
    engine = FusionEngine()
    result = engine.run("创建一个用户登录系统")
    print(result.summary)

    # 高级配置
    engine = FusionEngine(config="fusion_config.yaml")
    result = engine.run("开发API接口", mode="auto", max_iterations=5)
"""

from .core.orchestrator import FusionOrchestrator, ExecutionSummary, ExecutionMode
from .core.contracts import DevelopmentContract, TaskType, QualityThreshold
from .core.storage import StorageManager
from .core.metrics import MetricsCollector
from .core.client import ModelClient, ModelProvider

import os
import yaml
import time
from pathlib import Path
from typing import Dict, Any, Optional, Union

class FusionEngine:
    """
    Claude-Ollama融合引擎主接口

    提供简单易用的API来执行AI协作开发任务
    """

    def __init__(self, config: Union[str, Dict[str, Any], None] = None):
        """
        初始化融合引擎

        Args:
            config: 配置文件路径、配置字典或None(使用默认配置)
        """
        # 加载配置
        self.config = self._load_config(config)

        # 初始化核心组件
        self.orchestrator = FusionOrchestrator(self.config)
        self.storage_manager = StorageManager(self.config.get("storage", {}).get("local", {}).get("storage_dir", "storage"))
        self.metrics_collector = MetricsCollector(self.config.get("monitoring", {}).get("metrics", {}).get("metrics_dir", "metrics"))

        # 引擎信息
        self.version = "2.0.0"
        self.start_time = None

    def _load_config(self, config: Union[str, Dict[str, Any], None]) -> Dict[str, Any]:
        """加载配置"""
        if config is None:
            # 使用默认配置
            config_file = Path(__file__).parent / "fusion_config.yaml"
            if config_file.exists():
                return self._load_yaml_config(str(config_file))
            else:
                return self._get_default_config()

        elif isinstance(config, str):
            # 从文件加载
            if os.path.exists(config):
                return self._load_yaml_config(config)
            else:
                raise FileNotFoundError(f"配置文件不存在: {config}")

        elif isinstance(config, dict):
            # 直接使用配置字典
            return config

        else:
            raise ValueError("配置参数必须是文件路径、配置字典或None")

    def _load_yaml_config(self, config_path: str) -> Dict[str, Any]:
        """从YAML文件加载配置"""
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)
            print(f"✅ 配置加载成功: {config_path}")
            return config
        except Exception as e:
            print(f"⚠️ 配置加载失败，使用默认配置: {e}")
            return self._get_default_config()

    def _get_default_config(self) -> Dict[str, Any]:
        """获取默认配置"""
        return {
            "system": {
                "version": "2.0",
                "environment": "development",
                "directories": {
                    "contracts": "contracts",
                    "storage": "storage",
                    "metrics": "metrics"
                }
            },
            "quality": {
                "default_threshold": 0.8,
                "max_iterations": 3,
                "auto_improve": True
            },
            "monitoring": {
                "metrics": {
                    "enabled": True,
                    "metrics_dir": "metrics"
                }
            },
            "storage": {
                "local": {
                    "enabled": True,
                    "storage_dir": "storage"
                }
            }
        }

    def run(self, requirement: str, mode: ExecutionMode = ExecutionMode.AUTO, **kwargs) -> ExecutionSummary:
        """
        执行开发任务

        Args:
            requirement: 用户需求描述
            mode: 执行模式 (auto/single/interactive)
            **kwargs: 额外参数
                - quality_threshold: 质量阈值 (0.0-1.0)
                - max_iterations: 最大迭代次数
                - auto_improve: 是否自动改进
                - output_dir: 输出目录

        Returns:
            ExecutionSummary: 执行结果摘要
        """
        if self.start_time is None:
            self.start_time = True  # 标记引擎启动

        print(f"🚀 Claude-Ollama Fusion Engine v{self.version}")
        print(f"📋 需求: {requirement[:100]}{'...' if len(requirement) > 100 else ''}")
        print(f"🔧 模式: {mode.value}")

        # 设置默认参数
        if "quality_threshold" not in kwargs:
            kwargs["quality_threshold"] = self.config.get("quality", {}).get("default_threshold", 0.8)
        if "max_iterations" not in kwargs:
            kwargs["max_iterations"] = self.config.get("quality", {}).get("max_iterations", 3)
        if "auto_improve" not in kwargs:
            kwargs["auto_improve"] = self.config.get("quality", {}).get("auto_improve", True)

        try:
            # 执行任务
            summary = self.orchestrator.execute_task(requirement, mode, **kwargs)

            # 输出结果摘要
            self._print_execution_summary(summary)

            return summary

        except Exception as e:
            print(f"❌ 任务执行失败: {str(e)}")
            raise

    def _print_execution_summary(self, summary: ExecutionSummary):
        """打印执行摘要"""
        print(f"\n{'='*60}")
        print(f"🎯 任务执行完成")
        print(f"{'='*60}")

        print(f"✅ 成功: {summary.success}")
        print(f"⏱️  总耗时: {summary.total_time:.2f} 秒")
        print(f"🔄 迭代次数: {summary.iterations}")
        print(f"📊 质量评分: {summary.final_quality_score:.2f}")
        print(f"📝 审批状态: {summary.approval_status}")

        if summary.file_info:
            print(f"\n📁 生成文件:")
            print(f"   • 文件名: {summary.file_info['file_name']}")
            print(f"   • 类型: {summary.file_info['file_type']}")
            print(f"   • 语言: {summary.file_info['language']}")
            print(f"   • 行数: {summary.file_info['lines_count']}")
            print(f"   • 大小: {summary.file_info['size_bytes']} bytes")

        if summary.improvement_summary:
            imp_summary = summary.improvement_summary
            print(f"\n📈 改进统计:")
            print(f"   • 发现问题: {imp_summary['issues_count']} 个")
            print(f"   • 主要优点: {imp_summary['strengths_count']} 个")
            print(f"   • 改进建议: {imp_summary['recommendations_count']} 条")
            print(f"   • 自动修复: {'支持' if imp_summary['auto_fix_possible'] else '不支持'}")

        if not summary.success:
            print(f"\n❌ 任务失败，请检查错误日志")

        print(f"{'='*60}")

    def get_status(self) -> Dict[str, Any]:
        """获取引擎状态"""
        system_stats = self.orchestrator.get_system_stats()
        storage_stats = self.storage_manager.get_storage_stats()

        return {
            "engine": {
                "version": self.version,
                "uptime_seconds": time.time() - (self.start_time or time.time()),
                "config": self.config.get("system", {})
            },
            "tasks": system_stats,
            "storage": storage_stats,
            "models": self.orchestrator.client.health_check()
        }

    def list_tasks(self, limit: int = 10) -> List[Dict[str, Any]]:
        """列出任务历史"""
        tasks = self.orchestrator.get_task_history(limit)
        return [
            {
                "task_id": task.task_id,
                "status": task.status.value,
                "created_at": task.created_at.isoformat(),
                "requirement": task.user_requirement[:50] + "..." if len(task.user_requirement) > 50 else task.user_requirement,
                "iterations": task.get_current_iteration_count(),
                "quality_score": task.review_report.quality_score if task.review_report else 0
            }
            for task in tasks
        ]

    def get_task_details(self, task_id: str) -> Optional[Dict[str, Any]]:
        """获取任务详情"""
        context = self.orchestrator.get_task_status(task_id)
        if not context:
            return None

        return {
            "task_id": context.task_id,
            "user_requirement": context.user_requirement,
            "status": context.status.value,
            "mode": context.mode.value,
            "created_at": context.created_at.isoformat(),
            "updated_at": context.updated_at.isoformat(),
            "iterations": context.iterations,
            "contract": context.contract.to_dict() if context.contract else None,
            "execution_result": context.execution_result.to_dict() if context.execution_result else None,
            "review_report": context.review_report.to_dict() if context.review_report else None,
            "metadata": context.metadata
        }

    def get_metrics(self, days: int = 7) -> Dict[str, Any]:
        """获取性能指标"""
        return self.metrics_collector.get_performance_report(days)

    def export_data(self, output_path: str, days: int = 30) -> None:
        """导出数据"""
        from datetime import datetime, timedelta

        end_date = datetime.now()
        start_date = end_date - timedelta(days=days)

        self.metrics_collector.export_metrics(output_path, start_date, end_date)

    def cleanup(self, days: int = 30) -> int:
        """清理旧数据"""
        # 清理存储中的旧任务
        deleted_tasks = self.storage_manager.cleanup_old_tasks(days)
        print(f"🧹 清理完成，删除 {deleted_tasks} 个旧任务")

        return deleted_tasks

    def register_callback(self, event: str, callback):
        """注册事件回调"""
        self.orchestrator.register_callback(event, callback)

    # 便捷方法
    def develop(self, requirement: str, **kwargs) -> ExecutionSummary:
        """开发功能（便捷方法）"""
        return self.run(requirement, ExecutionMode.AUTO, **kwargs)

    def analyze(self, requirement: str) -> Dict[str, Any]:
        """仅分析需求（便捷方法）"""
        contract = self.orchestrator.planner.analyze_requirement(requirement)
        return contract.to_dict()

    def review_code(self, code: str, language: str = "auto") -> Dict[str, Any]:
        """仅审查代码（便捷方法）"""
        from .contracts import ExecutionResult

        # 创建临时执行结果对象
        execution_result = ExecutionResult(
            task_id=f"REVIEW-{int(time.time())}",
            success=True,
            code_content=code,
            file_type="text",
            file_name="review_input",
            language=language,
            lines_count=len(code.split('\n')),
            size_bytes=len(code.encode('utf-8')),
            execution_time=0,
            model_used="manual"
        )

        # 创建临时契约对象
        contract = type('Contract', (), {
            'implementation_prompt': "代码质量审查",
            'acceptance_criteria': ["代码质量良好", "遵循最佳实践"]
        })()

        review = self.orchestrator.reviewer.review_code(execution_result, contract)
        return review.to_dict()

# 便捷函数
def create_engine(config: Union[str, Dict[str, Any], None] = None) -> FusionEngine:
    """创建融合引擎实例"""
    return FusionEngine(config)

def develop(requirement: str, **kwargs) -> ExecutionSummary:
    """快速开发功能"""
    engine = FusionEngine()
    return engine.develop(requirement, **kwargs)

def analyze(requirement: str) -> Dict[str, Any]:
    """快速需求分析"""
    engine = FusionEngine()
    return engine.analyze(requirement)

def review(code: str, language: str = "auto") -> Dict[str, Any]:
    """快速代码审查"""
    engine = FusionEngine()
    return engine.review_code(code, language)

# 版本信息
__version__ = "2.0.0"
__author__ = "Claude-Ollama Fusion Team"
__description__ = "Enterprise-grade AI collaborative development framework"

# 导出的公共接口
__all__ = [
    # 主要类
    'FusionEngine',

    # 核心组件
    'FusionOrchestrator',
    'DevelopmentContract',
    'ExecutionMode',
    'TaskType',
    'QualityThreshold',

    # 工具函数
    'create_engine',
    'develop',
    'analyze',
    'review',

    # 版本信息
    '__version__',
    '__author__',
    '__description__'
]