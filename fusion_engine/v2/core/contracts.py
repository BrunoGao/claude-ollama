"""
Claude-Ollama Fusion Engine v2 - 结构化契约系统
用于Claude和Ollama之间的标准化数据交换
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any
from datetime import datetime
from enum import Enum
import json
import uuid
import os

class TaskStatus(str, Enum):
    PENDING = "pending"
    PLANNING = "planning"
    EXECUTING = "executing"
    REVIEWING = "reviewing"
    IMPROVING = "improving"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"

class ExecutionMode(str, Enum):
    AUTO = "auto"  # 自动模式，自动循环改进
    SINGLE = "single"  # 单次执行，不自动改进
    INTERACTIVE = "interactive"  # 交互模式，每步确认

@dataclass
class TaskContext:
    """任务执行上下文"""
    task_id: str
    user_requirement: str
    status: TaskStatus = TaskStatus.PENDING
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    mode: ExecutionMode = ExecutionMode.AUTO

    # 契约和结果
    contract: Optional['DevelopmentContract'] = None
    execution_result: Optional['ExecutionResult'] = None
    review_report: Optional['ReviewReport'] = None

    # 执行历史
    iterations: List[Dict[str, Any]] = field(default_factory=list)
    execution_history: List[Dict[str, Any]] = field(default_factory=list)
    review_history: List[Dict[str, Any]] = field(default_factory=list)

    # 配置
    quality_threshold: 'QualityThreshold' = None
    max_iterations: int = 3
    auto_improve: bool = True

    # 元数据
    metadata: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if self.quality_threshold is None:
            from enum import Enum
            class QualityThreshold(Enum):
                EXCELLENT = 0.9
                GOOD = 0.8
                ACCEPTABLE = 0.7
                POOR = 0.6
            self.quality_threshold = QualityThreshold.GOOD

    def update_status(self, new_status: TaskStatus, metadata: Dict[str, Any] = None):
        """更新任务状态"""
        self.status = new_status
        self.updated_at = datetime.now()
        if metadata:
            self.metadata.update(metadata)

    def add_iteration(self, iteration_type: str, data: Dict[str, Any]):
        """添加执行迭代记录"""
        iteration = {
            "type": iteration_type,
            "timestamp": datetime.now().isoformat(),
            "data": data
        }
        self.iterations.append(iteration)
        self.metadata["total_iterations"] = len(self.iterations)

    def get_current_iteration_count(self) -> int:
        """获取当前迭代次数"""
        return len(self.iterations)

    def should_continue_improvement(self) -> bool:
        """判断是否应该继续改进"""
        if not self.auto_improve:
            return False

        if self.get_current_iteration_count() >= self.max_iterations:
            return False

        if not self.review_report:
            return True

        return self.review_report.needs_improvement(self.quality_threshold)

@dataclass
class ExecutionSummary:
    """执行结果摘要"""
    task_id: str
    success: bool
    total_time: float
    iterations: int
    final_quality_score: float
    approval_status: str
    final_code: str
    file_info: Dict[str, Any]
    improvement_summary: Dict[str, Any]
    metadata: Dict[str, Any]

class TaskType(str, Enum):
    FEATURE_DEVELOPMENT = "feature_development"
    BUG_FIX = "bug_fix"
    REFACTORING = "refactoring"
    TESTING = "testing"
    DOCUMENTATION = "documentation"
    ANALYSIS = "analysis"

class TaskPriority(str, Enum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"

class QualityThreshold(float, Enum):
    POOR = 0.5
    FAIR = 0.7
    GOOD = 0.8
    EXCELLENT = 0.9
    PERFECT = 1.0

@dataclass
class TaskRequirement:
    """任务需求定义"""
    title: str
    description: str
    user_story: str
    acceptance_criteria: List[str]
    constraints: List[str] = field(default_factory=list)
    priority: TaskPriority = TaskPriority.NORMAL
    estimated_hours: int = 0
    story_points: int = 3

@dataclass
class TechnicalPlan:
    """技术方案"""
    tech_stack: List[str]
    architecture: str
    components: List[str]
    dependencies: List[str]
    security_considerations: List[str] = field(default_factory=list)
    testing_strategy: str = ""
    deployment_notes: str = ""

@dataclass
class DevelopmentContract:
    """Claude -> Ollama 结构化开发契约"""
    # 基础信息
    task_id: str = field(default_factory=lambda: f"TASK-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:6]}")
    title: str = ""
    objective: str = ""
    description: str = ""
    task_type: TaskType = TaskType.FEATURE_DEVELOPMENT
    priority: TaskPriority = TaskPriority.NORMAL

    # 需求和技术方案
    requirement: TaskRequirement = field(default_factory=TaskRequirement)
    technical_plan: TechnicalPlan = field(default_factory=TechnicalPlan)

    # 执行指导
    implementation_prompt: str = ""
    context: Dict[str, Any] = field(default_factory=dict)
    constraints: List[str] = field(default_factory=list)

    # 质量要求
    quality_threshold: QualityThreshold = QualityThreshold.GOOD
    acceptance_criteria: List[str] = field(default_factory=list)

    # 元数据
    created_at: datetime = field(default_factory=datetime.now)
    created_by: str = "claude-planner"
    version: str = "2.0"
    tags: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            "task_id": self.task_id,
            "title": self.title,
            "objective": self.objective,
            "description": self.description,
            "task_type": self.task_type.value,
            "priority": self.priority.value,
            "requirement": {
                "title": self.requirement.title,
                "description": self.requirement.description,
                "user_story": self.requirement.user_story,
                "acceptance_criteria": self.requirement.acceptance_criteria,
                "constraints": self.requirement.constraints,
                "priority": self.requirement.priority.value,
                "estimated_hours": self.requirement.estimated_hours,
                "story_points": self.requirement.story_points
            },
            "technical_plan": {
                "tech_stack": self.technical_plan.tech_stack,
                "architecture": self.technical_plan.architecture,
                "components": self.technical_plan.components,
                "dependencies": self.technical_plan.dependencies,
                "security_considerations": self.technical_plan.security_considerations,
                "testing_strategy": self.technical_plan.testing_strategy,
                "deployment_notes": self.technical_plan.deployment_notes
            },
            "implementation_prompt": self.implementation_prompt,
            "context": self.context,
            "constraints": self.constraints,
            "quality_threshold": self.quality_threshold.value,
            "acceptance_criteria": self.acceptance_criteria,
            "metadata": {
                "created_at": self.created_at.isoformat(),
                "created_by": self.created_by,
                "version": self.version,
                "tags": self.tags
            }
        }

    def to_json(self) -> str:
        """转换为JSON字符串"""
        return json.dumps(self.to_dict(), indent=2, ensure_ascii=False)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'DevelopmentContract':
        """从字典创建契约"""
        contract = cls()

        # 基础信息
        contract.task_id = data.get("task_id", contract.task_id)
        contract.title = data.get("title", "")
        contract.objective = data.get("objective", "")
        contract.description = data.get("description", "")
        contract.task_type = TaskType(data.get("task_type", TaskType.FEATURE_DEVELOPMENT))
        contract.priority = TaskPriority(data.get("priority", TaskPriority.NORMAL))

        # 需求
        req_data = data.get("requirement", {})
        contract.requirement = TaskRequirement(
            title=req_data.get("title", ""),
            description=req_data.get("description", ""),
            user_story=req_data.get("user_story", ""),
            acceptance_criteria=req_data.get("acceptance_criteria", []),
            constraints=req_data.get("constraints", []),
            priority=TaskPriority(req_data.get("priority", TaskPriority.NORMAL)),
            estimated_hours=req_data.get("estimated_hours", 0),
            story_points=req_data.get("story_points", 3)
        )

        # 技术方案
        tech_data = data.get("technical_plan", {})
        contract.technical_plan = TechnicalPlan(
            tech_stack=tech_data.get("tech_stack", []),
            architecture=tech_data.get("architecture", ""),
            components=tech_data.get("components", []),
            dependencies=tech_data.get("dependencies", []),
            security_considerations=tech_data.get("security_considerations", []),
            testing_strategy=tech_data.get("testing_strategy", ""),
            deployment_notes=tech_data.get("deployment_notes", "")
        )

        # 执行指导
        contract.implementation_prompt = data.get("implementation_prompt", "")
        contract.context = data.get("context", {})
        contract.constraints = data.get("constraints", [])
        contract.quality_threshold = QualityThreshold(data.get("quality_threshold", QualityThreshold.GOOD))
        contract.acceptance_criteria = data.get("acceptance_criteria", [])

        # 元数据
        metadata = data.get("metadata", {})
        contract.created_by = metadata.get("created_by", "claude-planner")
        contract.version = metadata.get("version", "2.0")
        contract.tags = metadata.get("tags", [])

        return contract

    @classmethod
    def from_json(cls, json_str: str) -> 'DevelopmentContract':
        """从JSON字符串创建契约"""
        data = json.loads(json_str)
        return cls.from_dict(data)

    def save_to_file(self, file_path: str) -> None:
        """保存到文件"""
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(self.to_json())

    @classmethod
    def load_from_file(cls, file_path: str) -> 'DevelopmentContract':
        """从文件加载"""
        with open(file_path, 'r', encoding='utf-8') as f:
            return cls.from_json(f.read())

@dataclass
class ExecutionResult:
    """Ollama执行结果"""
    task_id: str
    success: bool
    code_content: str
    file_type: str
    file_name: str
    language: str
    lines_count: int
    size_bytes: int
    execution_time: float
    model_used: str
    error_message: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "task_id": self.task_id,
            "success": self.success,
            "code_content": self.code_content,
            "file_type": self.file_type,
            "file_name": self.file_name,
            "language": self.language,
            "lines_count": self.lines_count,
            "size_bytes": self.size_bytes,
            "execution_time": self.execution_time,
            "model_used": self.model_used,
            "error_message": self.error_message,
            "metadata": self.metadata,
            "created_at": self.created_at.isoformat()
        }

@dataclass
class ReviewReport:
    """Claude审查结果"""
    task_id: str
    quality_score: float
    approval_status: str  # "APPROVED", "NEEDS_REVISION", "REJECTED"
    issues: List[Dict[str, Any]] = field(default_factory=list)
    strengths: List[str] = field(default_factory=list)
    recommendations: List[str] = field(default_factory=list)
    improvement_prompt: str = ""
    auto_fix_possible: bool = False
    detailed_scores: Dict[str, float] = field(default_factory=dict)
    reviewer: str = "claude-reviewer"
    review_time: float = 0.0
    created_at: datetime = field(default_factory=datetime.now)

    def meets_threshold(self, threshold: QualityThreshold) -> bool:
        """检查是否达到质量阈值"""
        return self.quality_score >= threshold.value

    def needs_improvement(self, threshold: QualityThreshold) -> bool:
        """是否需要改进"""
        return not self.meets_threshold(threshold)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "task_id": self.task_id,
            "quality_score": self.quality_score,
            "approval_status": self.approval_status,
            "issues": self.issues,
            "strengths": self.strengths,
            "recommendations": self.recommendations,
            "improvement_prompt": self.improvement_prompt,
            "auto_fix_possible": self.auto_fix_possible,
            "detailed_scores": self.detailed_scores,
            "reviewer": self.reviewer,
            "review_time": self.review_time,
            "created_at": self.created_at.isoformat()
        }

# 契约管理器
class ContractManager:
    """契约文件管理器"""

    def __init__(self, contracts_dir: str = "contracts"):
        self.contracts_dir = contracts_dir
        os.makedirs(contracts_dir, exist_ok=True)

    def save_contract(self, contract: DevelopmentContract) -> str:
        """保存契约到文件"""
        file_path = os.path.join(self.contracts_dir, f"{contract.task_id}.json")
        contract.save_to_file(file_path)
        return file_path

    def load_contract(self, task_id: str) -> Optional[DevelopmentContract]:
        """加载契约"""
        file_path = os.path.join(self.contracts_dir, f"{task_id}.json")
        if os.path.exists(file_path):
            return DevelopmentContract.load_from_file(file_path)
        return None

    def list_contracts(self) -> List[str]:
        """列出所有契约ID"""
        files = [f for f in os.listdir(self.contracts_dir) if f.endswith('.json')]
        return [f.replace('.json', '') for f in files]

    def delete_contract(self, task_id: str) -> bool:
        """删除契约"""
        file_path = os.path.join(self.contracts_dir, f"{task_id}.json")
        if os.path.exists(file_path):
            os.remove(file_path)
            return True
        return False