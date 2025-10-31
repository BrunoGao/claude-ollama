"""
Claude-Ollama Fusion Framework - Claude Planner（分析/策划层）
负责需求分析、技术方案设计、任务分解
"""

from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from enum import Enum
import json
import time
from .client import get_client, ChatMessage, ModelProvider

class TaskType(str, Enum):
    FEATURE_DEVELOPMENT = "feature_development"
    LEGACY_REFACTOR = "legacy_refactor"
    MAINTENANCE = "maintenance"
    TESTING = "testing"
    DOCUMENTATION = "documentation"

class Priority(str, Enum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"

@dataclass
class TaskRequirement:
    """任务需求"""
    title: str
    description: str
    user_story: str
    acceptance_criteria: List[str]
    constraints: List[str] = None
    story_points: int = 3
    priority: Priority = Priority.NORMAL

@dataclass
class TechnicalPlan:
    """技术方案"""
    architecture: str
    technology_stack: List[str]
    components: List[str]
    dependencies: List[str]
    risks: List[str]
    estimation_hours: int
    complexity_score: float  # 0-1

@dataclass
class DevelopmentTask:
    """开发任务"""
    id: str
    title: str
    description: str
    task_type: TaskType
    estimated_hours: int
    dependencies: List[str]
    assignee: str = "ollama"
    status: str = "pending"

class ClaudePlanner:
    """Claude 规划器 - 负责分析和策划"""

    def __init__(self):
        self.client = get_client()

    def analyze_requirement(self, user_input: str) -> TaskRequirement:
        """分析用户需求，生成结构化需求"""
        prompt = f"""
你是一个专业的产品经理和技术分析师。请分析以下用户需求，并生成结构化的需求文档。

用户输入: {user_input}

请分析并输出JSON格式：
{{
    "title": "需求标题",
    "description": "详细描述",
    "user_story": "作为[用户角色]，我希望[功能]，以便[价值]",
    "acceptance_criteria": ["验收标准1", "验收标准2", "验收标准3"],
    "constraints": ["约束条件1", "约束条件2"],
    "story_points": 数字(1-8),
    "priority": "low/normal/high/urgent"
}}

注意：
1. 如果用户输入不完整，请合理推断和补充
2. 确保acceptance_criteria是可测试的
3. story_points按照斐波那契数列估算(1,2,3,5,8)
4. 直接输出JSON，不要其他解释
"""

        messages = [
            ChatMessage(role="system", content="你是一个专业的产品经理，擅长需求分析和技术方案设计。"),
            ChatMessage(role="user", content=prompt)
        ]

        try:
            response = self.client.chat(messages, provider=ModelProvider.CLAUDE)

            # 提取JSON
            import re
            json_match = re.search(r'\{.*\}', response.content, re.DOTALL)
            if json_match:
                data = json.loads(json_match.group())
                return TaskRequirement(**data)
            else:
                # 如果解析失败，返回基础需求
                return TaskRequirement(
                    title=user_input[:50],
                    description=user_input,
                    user_story=f"作为用户，我希望{user_input}",
                    acceptance_criteria=["功能正常工作"],
                    story_points=3
                )

        except Exception as e:
            # 降级处理
            return TaskRequirement(
                title=user_input[:50],
                description=user_input,
                user_story=f"作为用户，我希望{user_input}",
                acceptance_criteria=["功能正常工作"],
                story_points=3
            )

    def generate_technical_plan(self, requirement: TaskRequirement) -> TechnicalPlan:
        """生成技术方案"""
        prompt = f"""
你是一个资深架构师。基于以下需求，设计技术方案：

需求信息：
- 标题: {requirement.title}
- 描述: {requirement.description}
- 用户故事: {requirement.user_story}
- 验收标准: {requirement.acceptance_criteria}
- 约束条件: {requirement.constraints}

请设计技术方案并输出JSON：
{{
    "architecture": "系统架构描述",
    "technology_stack": ["技术1", "技术2", "技术3"],
    "components": ["组件1", "组件2", "组件3"],
    "dependencies": ["依赖1", "依赖2"],
    "risks": ["风险1", "风险2"],
    "estimation_hours": 数字,
    "complexity_score": 0.0-1.0
}}

要求：
1. technology_stack要具体（如HTML5, CSS3, JavaScript ES6+）
2. components要包含主要功能模块
3. estimation_hours要合理估算
4. complexity_score评估难度(0.1-0.9)
"""

        messages = [
            ChatMessage(role="system", content="你是一个资深架构师，擅长技术方案设计。"),
            ChatMessage(role="user", content=prompt)
        ]

        try:
            response = self.client.chat(messages, provider=ModelProvider.CLAUDE)

            import re
            json_match = re.search(r'\{.*\}', response.content, re.DOTALL)
            if json_match:
                data = json.loads(json_match.group())
                return TechnicalPlan(**data)

        except Exception as e:
            pass

        # 降级返回基础方案
        return TechnicalPlan(
            architecture="Web应用架构",
            technology_stack=["HTML5", "CSS3", "JavaScript"],
            components=["前端界面", "业务逻辑", "数据存储"],
            dependencies=["无"],
            risks=["技术风险"],
            estimation_hours=requirement.story_points * 2,
            complexity_score=0.5
        )

    def decompose_tasks(self, requirement: TaskRequirement, plan: TechnicalPlan) -> List[DevelopmentTask]:
        """分解开发任务"""
        prompt = f"""
你是一个项目经理。请将以下需求分解为具体的开发任务：

需求: {requirement.title}
技术方案: {plan.architecture}
组件: {plan.components}

请分解为开发任务并输出JSON数组：
{{
    "tasks": [
        {{
            "title": "任务标题",
            "description": "任务描述",
            "task_type": "feature_development|legacy_refactor|maintenance|testing|documentation",
            "estimated_hours": 数字,
            "dependencies": ["依赖任务ID"],
            "assignee": "ollama|claude",
            "status": "pending"
        }}
    ]
}}

要求：
1. 任务要具体可执行
2. 任务之间要有逻辑依赖关系
3. 合理估算工时
4. 代码生成任务分配给ollama，分析和设计任务分配给claude
"""

        messages = [
            ChatMessage(role="system", content="你是一个项目经理，擅长任务分解和项目管理。"),
            ChatMessage(role="user", content=prompt)
        ]

        try:
            response = self.client.chat(messages, provider=ModelProvider.CLAUDE)

            import re
            json_match = re.search(r'\{.*\}', response.content, re.DOTALL)
            if json_match:
                data = json.loads(json_match.group())
                tasks = []
                for i, task_data in enumerate(data.get("tasks", [])):
                    task = DevelopmentTask(
                        id=f"task_{i+1}",
                        **task_data
                    )
                    tasks.append(task)
                return tasks

        except Exception as e:
            pass

        # 降级返回基础任务
        return [
            DevelopmentTask(
                id="task_1",
                title="主要功能开发",
                description="实现核心功能",
                task_type=TaskType.FEATURE_DEVELOPMENT,
                estimated_hours=plan.estimation_hours,
                dependencies=[],
                assignee="ollama"
            )
        ]

    def generate_execution_plan(self, user_input: str) -> Dict[str, Any]:
        """生成完整的执行计划"""
        # 1. 分析需求
        requirement = self.analyze_requirement(user_input)

        # 2. 生成技术方案
        technical_plan = self.generate_technical_plan(requirement)

        # 3. 分解任务
        tasks = self.decompose_tasks(requirement, technical_plan)

        return {
            "requirement": requirement,
            "technical_plan": technical_plan,
            "tasks": tasks,
            "total_estimated_hours": sum(task.estimated_hours for task in tasks),
            "generated_at": str(time.time())
        }

    def optimize_plan(self, plan: Dict[str, Any], feedback: str) -> Dict[str, Any]:
        """根据反馈优化计划"""
        prompt = f"""
基于以下反馈，优化执行计划：

原始计划: {json.dumps(plan, indent=2, ensure_ascii=False)}
用户反馈: {feedback}

请输出优化后的计划，保持JSON格式。
"""

        messages = [
            ChatMessage(role="system", content="你是一个项目管理专家，擅长根据反馈优化方案。"),
            ChatMessage(role="user", content=prompt)
        ]

        try:
            response = self.client.chat(messages, provider=ModelProvider.CLAUDE)

            import re
            json_match = re.search(r'\{.*\}', response.content, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
        except:
            pass

        return plan  # 如果优化失败，返回原计划