"""
Claude-Ollama Fusion Framework
企业级 AI 协作开发框架

使用方法:
    from claude_ollama import Fusion

    fusion = Fusion()
    result = fusion.develop("创建一个贪吃蛇游戏")
    print(result['code'])
    print(result['review']['score'])
"""

from .core.orchestrator import ClaudeOllamaOrchestrator
from .core.config import FusionConfig, get_config
from .core.client import get_client, ChatMessage
from .workflows.fusion_workflow import FusionWorkflow

# 版本信息
__version__ = "2.0.0"
__author__ = "Claude-Ollama Team"
__description__ = "Enterprise-grade AI collaborative development framework"

# 主要接口类
class Fusion:
    """
    Claude-Ollama 融合框架的主要接口

    提供简单的 API 来使用 AI 协作开发功能
    """

    def __init__(self, config=None):
        """
        初始化 Fusion 实例

        Args:
            config: FusionConfig 配置对象，如果为 None 则使用默认配置
        """
        if config is None:
            config = get_config()

        self.orchestrator = ClaudeOllamaOrchestrator(config)
        self.workflow = FusionWorkflow(config)

    def develop(self, requirement: str, **kwargs) -> dict:
        """
        一站式开发接口

        Args:
            requirement: 开发需求描述
            **kwargs: 其他参数
                - story_points: 故事点数 (默认: 3)
                - output_dir: 输出目录
                - iterations: 最大迭代次数 (默认: 3)
                - auto_improve: 是否自动改进 (默认: True)

        Returns:
            dict: 开发结果
        """
        return self.workflow.develop_feature(requirement, **kwargs)

    def review_code(self, code: str, language: str = "auto", **kwargs) -> dict:
        """
        代码审查接口

        Args:
            code: 要审查的代码
            language: 编程语言
            **kwargs: 其他参数

        Returns:
            dict: 审查报告
        """
        return self.workflow.review_code(code, language, **kwargs)

    def improve_code(self, code: str, feedback: str, language: str = "auto") -> dict:
        """
        代码改进接口

        Args:
            code: 原始代码
            feedback: 改进反馈
            language: 编程语言

        Returns:
            dict: 改进后的代码
        """
        return self.workflow.improve_code(code, feedback, language)

    def plan_project(self, requirement: str) -> dict:
        """
        项目规划接口

        Args:
            requirement: 项目需求

        Returns:
            dict: 项目计划
        """
        return self.workflow.plan_project(requirement)

    def get_status(self) -> dict:
        """
        获取系统状态

        Returns:
            dict: 系统状态信息
        """
        return self.orchestrator.get_system_status()

# 便捷函数
def develop(requirement: str, **kwargs) -> dict:
    """便捷的开发函数"""
    fusion = Fusion()
    return fusion.develop(requirement, **kwargs)

def review(code: str, language: str = "auto", **kwargs) -> dict:
    """便捷的审查函数"""
    fusion = Fusion()
    return fusion.review_code(code, language, **kwargs)

def status() -> dict:
    """便捷的状态函数"""
    fusion = Fusion()
    return fusion.get_status()

# 导出的公共接口
__all__ = [
    'Fusion',
    'ClaudeOllamaOrchestrator',
    'FusionConfig',
    'get_config',
    'get_client',
    'ChatMessage',
    'develop',
    'review',
    'status'
]