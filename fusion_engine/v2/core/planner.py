"""
Claude-Ollama Fusion Engine v2 - Claude Planner (分析和策划层)
负责需求分析、技术方案设计、生成结构化开发契约
"""

import json
import time
from typing import Dict, List, Optional, Any
from datetime import datetime

from .contracts import DevelopmentContract, TaskRequirement, TechnicalPlan, TaskType, TaskPriority
from .client import ModelClient, ModelProvider

class ClaudePlanner:
    """Claude规划器 - 负责分析和生成结构化契约"""

    def __init__(self, client: ModelClient):
        self.client = client
        self.planning_prompt_template = self._load_planning_template()

    def _load_planning_template(self) -> str:
        """加载规划Prompt模板"""
        return """
你是一名资深软件架构师和产品经理。请将以下用户需求转化为结构化开发契约(JSON格式)，用于传递给代码生成模型执行。

要求输出格式：
{
  "task_id": "自动生成的唯一任务ID",
  "title": "任务标题",
  "objective": "目标描述（1-2句话）",
  "description": "详细描述",
  "task_type": "feature_development|bug_fix|refactoring|testing|documentation|analysis",
  "priority": "low|normal|high|urgent",
  "requirement": {
    "title": "需求标题",
    "description": "详细需求描述",
    "user_story": "作为[用户角色]，我希望[功能]，以便[价值]",
    "acceptance_criteria": ["可测试的验收标准1", "验收标准2"],
    "constraints": ["约束条件1", "约束条件2"],
    "priority": "low|normal|high|urgent",
    "estimated_hours": 预估工时数字,
    "story_points": 1-8
  },
  "technical_plan": {
    "tech_stack": ["技术1", "技术2", "技术3"],
    "architecture": "系统架构描述",
    "components": ["组件1", "组件2", "组件3"],
    "dependencies": ["依赖1", "依赖2"],
    "security_considerations": ["安全考虑1", "安全考虑2"],
    "testing_strategy": "测试策略描述",
    "deployment_notes": "部署说明"
  },
  "implementation_prompt": "明确的代码生成指导prompt，包含具体的技术要求和实现细节",
  "context": {
    "additional_info": "额外上下文信息"
  },
  "constraints": ["开发约束1", "约束条件2"],
  "quality_threshold": 0.8,
  "acceptance_criteria": ["最终验收标准1", "验收标准2"]
}

特别注意：
1. implementation_prompt要具体明确，指导代码生成模型
2. acceptance_criteria要可测试和可验证
3. tech_stack要列出具体的技术版本
4. estimated_hours要合理估算
5. story_points按斐波那契数列估算(1,2,3,5,8)

用户需求：
{user_requirement}

请直接输出JSON格式，不要其他解释。
"""

    def analyze_requirement(self, user_requirement: str) -> DevelopmentContract:
        """分析用户需求并生成开发契约"""
        start_time = time.time()

        # 构建完整的规划prompt
        full_prompt = self.planning_prompt_template.format(
            user_requirement=user_requirement
        )

        messages = [
            {
                "role": "system",
                "content": "你是一名资深软件架构师，擅长需求分析、技术方案设计和任务分解。输出必须是有效的JSON格式。"
            },
            {
                "role": "user",
                "content": full_prompt
            }
        ]

        try:
            # 调用Claude进行分析
            response = self.client.chat(
                messages=messages,
                provider=ModelProvider.CLAUDE,
                temperature=0.1,
                max_tokens=4000
            )

            analysis_time = time.time() - start_time

            # 解析Claude返回的JSON
            try:
                contract_data = self._extract_json_from_response(response.content)
                contract = DevelopmentContract.from_dict(contract_data)

                # 添加执行时间到元数据
                contract.metadata["analysis_time"] = analysis_time
                contract.metadata["model_used"] = "claude-3.5-sonnet"
                contract.metadata["prompt_tokens"] = response.usage.get("input_tokens", 0) if response.usage else 0
                contract.metadata["completion_tokens"] = response.usage.get("output_tokens", 0) if response.usage else 0

                return contract

            except json.JSONDecodeError as e:
                # JSON解析失败，降级处理
                print(f"Claude返回的JSON解析失败: {e}")
                return self._create_fallback_contract(user_requirement, analysis_time)

        except Exception as e:
            print(f"Claude分析失败: {e}")
            return self._create_fallback_contract(user_requirement, time.time() - start_time)

    def _extract_json_from_response(self, content: str) -> Dict[str, Any]:
        """从Claude响应中提取JSON"""
        # 清理响应内容，移除可能的markdown代码块标记
        cleaned_content = content.strip()

        # 移除 ```json 和 ``` 标记
        if cleaned_content.startswith("```json"):
            cleaned_content = cleaned_content[7:]
        if cleaned_content.endswith("```"):
            cleaned_content = cleaned_content[:-3]

        cleaned_content = cleaned_content.strip()

        # 尝试直接解析
        try:
            return json.loads(cleaned_content)
        except json.JSONDecodeError:
            pass

        # 尝试查找JSON对象
        import re
        json_match = re.search(r'\{.*\}', cleaned_content, re.DOTALL)
        if json_match:
            try:
                return json.loads(json_match.group())
            except json.JSONDecodeError:
                pass

        # 如果都失败了，抛出异常
        raise ValueError("无法从Claude响应中提取有效的JSON")

    def _create_fallback_contract(self, user_requirement: str, analysis_time: float) -> DevelopmentContract:
        """创建降级契约（当Claude分析失败时）"""
        contract = DevelopmentContract()
        contract.title = user_requirement[:50] + "..." if len(user_requirement) > 50 else user_requirement
        contract.objective = user_requirement
        contract.description = user_requirement
        contract.task_type = TaskType.FEATURE_DEVELOPMENT
        contract.priority = TaskPriority.NORMAL

        # 基础需求
        contract.requirement = TaskRequirement(
            title=contract.title,
            description=user_requirement,
            user_story=f"作为用户，我希望{user_requirement}",
            acceptance_criteria=["功能正常工作", "用户界面友好", "性能满足要求"],
            story_points=3,
            estimated_hours=8
        )

        # 通用技术方案
        contract.technical_plan = TechnicalPlan(
            tech_stack=["HTML5", "CSS3", "JavaScript", "Python"],
            architecture="Web应用架构",
            components=["前端界面", "后端API", "数据存储"],
            dependencies=["Flask", "SQLite"],
            testing_strategy="单元测试 + 集成测试"
        )

        # 执行指导
        contract.implementation_prompt = f"根据需求实现以下功能：{user_requirement}。请确保代码质量高，包含必要的错误处理和测试。"
        contract.constraints = ["代码必须可运行", "包含必要注释", "遵循最佳实践"]

        # 元数据
        contract.metadata["analysis_time"] = analysis_time
        contract.metadata["model_used"] = "claude-fallback"
        contract.metadata["fallback_mode"] = True

        return contract

    def refine_contract(self, contract: DevelopmentContract, feedback: str) -> DevelopmentContract:
        """根据反馈优化契约"""
        refinement_prompt = f"""
基于以下反馈，优化开发契约：

原始契约：
{contract.to_json()}

用户反馈：
{feedback}

请输出优化后的完整契约JSON格式，保持结构不变。
"""

        messages = [
            {
                "role": "system",
                "content": "你是一个专业的软件架构师，擅长根据反馈优化技术方案。"
            },
            {
                "role": "user",
                "content": refinement_prompt
            }
        ]

        try:
            response = self.client.chat(
                messages=messages,
                provider=ModelProvider.CLAUDE,
                temperature=0.1,
                max_tokens=4000
            )

            refined_data = self._extract_json_from_response(response.content)
            refined_contract = DevelopmentContract.from_dict(refined_data)

            # 保持原有的task_id和元数据
            refined_contract.task_id = contract.task_id
            refined_contract.created_at = contract.created_at
            refined_contract.metadata.update({
                "refined_at": datetime.now().isoformat(),
                "refinement_count": contract.metadata.get("refinement_count", 0) + 1,
                "original_task_id": contract.task_id
            })

            return refined_contract

        except Exception as e:
            print(f"契约优化失败: {e}")
            # 返回原契约
            return contract

    def validate_contract(self, contract: DevelopmentContract) -> Dict[str, Any]:
        """验证契约的完整性"""
        validation_result = {
            "valid": True,
            "errors": [],
            "warnings": [],
            "score": 1.0
        }

        # 检查必需字段
        required_fields = ["title", "objective", "implementation_prompt"]
        for field in required_fields:
            if not getattr(contract, field, None):
                validation_result["valid"] = False
                validation_result["errors"].append(f"缺少必需字段: {field}")
                validation_result["score"] -= 0.2

        # 检查需求完整性
        if not contract.requirement.user_story:
            validation_result["warnings"].append("缺少用户故事")
            validation_result["score"] -= 0.1

        if not contract.requirement.acceptance_criteria:
            validation_result["errors"].append("缺少验收标准")
            validation_result["score"] -= 0.2

        # 检查技术方案
        if not contract.technical_plan.tech_stack:
            validation_result["warnings"].append("缺少技术栈定义")
            validation_result["score"] -= 0.1

        # 检查实现指导
        if len(contract.implementation_prompt) < 50:
            validation_result["warnings"].append("实现指导过于简短")
            validation_result["score"] -= 0.1

        validation_result["score"] = max(0.0, validation_result["score"])
        return validation_result