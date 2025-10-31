"""
Claude-Ollama Fusion Engine v2 - 存储管理
负责保存和管理执行结果、契约、报告等
"""

import os
import json
import shutil
from typing import Dict, List, Optional, Any
from datetime import datetime
from pathlib import Path

from .contracts import DevelopmentContract, ExecutionResult, ReviewReport, TaskContext, TaskStatus

class StorageManager:
    """存储管理器"""

    def __init__(self, storage_dir: str = "storage"):
        self.storage_dir = Path(storage_dir)
        self.storage_dir.mkdir(exist_ok=True)

        # 创建子目录
        self.tasks_dir = self.storage_dir / "tasks"
        self.contracts_dir = self.storage_dir / "contracts"
        self.code_dir = self.storage_dir / "code"
        self.reports_dir = self.storage_dir / "reports"
        self.metadata_dir = self.storage_dir / "metadata"

        for dir_path in [self.tasks_dir, self.contracts_dir, self.code_dir,
                        self.reports_dir, self.metadata_dir]:
            dir_path.mkdir(exist_ok=True)

    def save_task_results(self, context: TaskContext) -> str:
        """保存完整任务结果"""
        task_id = context.task_id
        task_dir = self.tasks_dir / task_id
        task_dir.mkdir(exist_ok=True)

        # 保存任务上下文
        context_file = task_dir / "context.json"
        self._save_json(context_file, self._serialize_context(context))

        # 保存契约
        if context.contract:
            contract_file = self.contracts_dir / f"{task_id}.json"
            context.contract.save_to_file(str(contract_file))

        # 保存代码
        if context.execution_result:
            code_file = self.code_dir / f"{task_id}.{context.execution_result.file_type}"
            with open(code_file, 'w', encoding='utf-8') as f:
                f.write(context.execution_result.code_content)

            # 保存执行结果元数据
            execution_file = task_dir / "execution.json"
            self._save_json(execution_file, context.execution_result.to_dict())

        # 保存审查报告
        if context.review_report:
            review_file = self.reports_dir / f"{task_id}_review.json"
            self._save_json(review_file, context.review_report.to_dict())

        # 保存完整的任务摘要
        summary_file = task_dir / "summary.json"
        summary = self._create_task_summary(context)
        self._save_json(summary_file, summary)

        # 创建README文件
        readme_file = task_dir / "README.md"
        self._create_task_readme(context, readme_file)

        return str(task_dir)

    def load_task_results(self, task_id: str) -> Optional[TaskContext]:
        """加载任务结果"""
        context_file = self.tasks_dir / task_id / "context.json"
        if not context_file.exists():
            return None

        try:
            with open(context_file, 'r', encoding='utf-8') as f:
                context_data = json.load(f)

            return self._deserialize_context(context_data)

        except Exception as e:
            print(f"加载任务结果失败 {task_id}: {e}")
            return None

    def list_tasks(self, status: TaskStatus = None) -> List[str]:
        """列出任务"""
        tasks = []
        for task_dir in self.tasks_dir.iterdir():
            if task_dir.is_dir():
                if status is None:
                    tasks.append(task_dir.name)
                else:
                    # 检查任务状态
                    context = self.load_task_results(task_dir.name)
                    if context and context.status == status:
                        tasks.append(task_dir.name)

        return sorted(tasks, reverse=True)

    def delete_task(self, task_id: str) -> bool:
        """删除任务"""
        task_dir = self.tasks_dir / task_id
        if not task_dir.exists():
            return False

        try:
            # 删除相关文件
            (self.contracts_dir / f"{task_id}.json").unlink(missing_ok=True)
            (self.code_dir / f"{task_id}.*").unlink(missing_ok=True)
            (self.reports_dir / f"{task_id}_review.json").unlink(missing_ok=True)

            # 删除任务目录
            shutil.rmtree(task_dir)
            return True

        except Exception as e:
            print(f"删除任务失败 {task_id}: {e}")
            return False

    def get_task_file_path(self, task_id: str, file_type: str) -> Optional[str]:
        """获取任务文件路径"""
        if file_type == "contract":
            file_path = self.contracts_dir / f"{task_id}.json"
        elif file_type == "code":
            # 查找代码文件
            for file_path in self.code_dir.glob(f"{task_id}.*"):
                return str(file_path)
            return None
        elif file_type == "review":
            file_path = self.reports_dir / f"{task_id}_review.json"
        elif file_type == "summary":
            file_path = self.tasks_dir / task_id / "summary.json"
        else:
            return None

        return str(file_path) if file_path.exists() else None

    def get_storage_stats(self) -> Dict[str, Any]:
        """获取存储统计"""
        stats = {
            "total_tasks": len(list(self.tasks_dir.iterdir())),
            "total_size_mb": 0,
            "tasks_by_status": {},
            "storage_dir": str(self.storage_dir)
        }

        # 计算总大小
        for root, dirs, files in os.walk(self.storage_dir):
            for file in files:
                file_path = os.path.join(root, file)
                if os.path.isfile(file_path):
                    stats["total_size_mb"] += os.path.getsize(file_path) / (1024 * 1024)

        stats["total_size_mb"] = round(stats["total_size_mb"], 2)

        # 按状态统计任务
        all_tasks = self.list_tasks()
        for task_id in all_tasks:
            context = self.load_task_results(task_id)
            if context:
                status = context.status.value
                stats["tasks_by_status"][status] = stats["tasks_by_status"].get(status, 0) + 1

        return stats

    def cleanup_old_tasks(self, days: int = 30) -> int:
        """清理旧任务"""
        cutoff_time = datetime.now().timestamp() - (days * 24 * 3600)
        deleted_count = 0

        for task_dir in self.tasks_dir.iterdir():
            if task_dir.is_dir():
                try:
                    dir_time = task_dir.stat().st_mtime
                    if dir_time < cutoff_time:
                        self.delete_task(task_dir.name)
                        deleted_count += 1
                except Exception as e:
                    print(f"清理任务失败 {task_dir.name}: {e}")

        return deleted_count

    def export_task(self, task_id: str, export_path: str) -> bool:
        """导出任务"""
        task_dir = self.tasks_dir / task_id
        if not task_dir.exists():
            return False

        try:
            export_path = Path(export_path)
            export_path.mkdir(parents=True, exist_ok=True)

            # 复制所有相关文件
            shutil.copytree(task_dir, export_path / task_id)

            # 复制契约
            contract_src = self.contracts_dir / f"{task_id}.json"
            if contract_src.exists():
                shutil.copy2(contract_src, export_path / "contracts")

            # 复制代码
            for code_file in self.code_dir.glob(f"{task_id}.*"):
                shutil.copy2(code_file, export_path / "code")

            # 复制报告
            review_src = self.reports_dir / f"{task_id}_review.json"
            if review_src.exists():
                shutil.copy2(review_src, export_path / "reports")

            return True

        except Exception as e:
            print(f"导出任务失败 {task_id}: {e}")
            return False

    def _save_json(self, file_path: Path, data: Dict[str, Any]):
        """保存JSON文件"""
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False, default=str)

    def _serialize_context(self, context: TaskContext) -> Dict[str, Any]:
        """序列化任务上下文"""
        return {
            "task_id": context.task_id,
            "user_requirement": context.user_requirement,
            "status": context.status.value,
            "created_at": context.created_at.isoformat(),
            "updated_at": context.updated_at.isoformat(),
            "mode": context.mode.value,
            "quality_threshold": context.quality_threshold.value,
            "max_iterations": context.max_iterations,
            "auto_improve": context.auto_improve,
            "iterations": context.iterations,
            "execution_history": context.execution_history,
            "review_history": context.review_history,
            "metadata": context.metadata,
            "contract_data": context.contract.to_dict() if context.contract else None,
            "execution_data": context.execution_result.to_dict() if context.execution_result else None,
            "review_data": context.review_report.to_dict() if context.review_report else None
        }

    def _deserialize_context(self, data: Dict[str, Any]) -> TaskContext:
        """反序列化任务上下文"""
        from .orchestrator import TaskContext, ExecutionMode, TaskStatus
        from .contracts import DevelopmentContract, ExecutionResult, ReviewReport, QualityThreshold

        context = TaskContext(
            task_id=data["task_id"],
            user_requirement=data["user_requirement"],
            status=TaskStatus(data["status"]),
            created_at=datetime.fromisoformat(data["created_at"]),
            updated_at=datetime.fromisoformat(data["updated_at"]),
            mode=ExecutionMode(data["mode"]),
            quality_threshold=QualityThreshold(data["quality_threshold"]),
            max_iterations=data["max_iterations"],
            auto_improve=data["auto_improve"]
        )

        context.iterations = data.get("iterations", [])
        context.execution_history = data.get("execution_history", [])
        context.review_history = data.get("review_history", [])
        context.metadata = data.get("metadata", {})

        # 反序列化契约
        if data.get("contract_data"):
            context.contract = DevelopmentContract.from_dict(data["contract_data"])

        # 反序列化执行结果
        if data.get("execution_data"):
            exec_data = data["execution_data"]
            context.execution_result = ExecutionResult(
                task_id=exec_data["task_id"],
                success=exec_data["success"],
                code_content=exec_data["code_content"],
                file_type=exec_data["file_type"],
                file_name=exec_data["file_name"],
                language=exec_data["language"],
                lines_count=exec_data["lines_count"],
                size_bytes=exec_data["size_bytes"],
                execution_time=exec_data["execution_time"],
                model_used=exec_data["model_used"],
                error_message=exec_data.get("error_message", ""),
                metadata=exec_data.get("metadata", {}),
                created_at=datetime.fromisoformat(exec_data["created_at"])
            )

        # 反序列化审查报告
        if data.get("review_data"):
            review_data = data["review_data"]
            context.review_report = ReviewReport(
                task_id=review_data["task_id"],
                quality_score=review_data["quality_score"],
                approval_status=review_data["approval_status"],
                issues=review_data.get("issues", []),
                strengths=review_data.get("strengths", []),
                recommendations=review_data.get("recommendations", []),
                improvement_prompt=review_data.get("improvement_prompt", ""),
                auto_fix_possible=review_data.get("auto_fix_possible", False),
                detailed_scores=review_data.get("detailed_scores", {}),
                reviewer=review_data.get("reviewer", "claude-v2"),
                review_time=review_data.get("review_time", 0.0),
                created_at=datetime.fromisoformat(review_data["created_at"])
            )

        return context

    def _create_task_summary(self, context: TaskContext) -> Dict[str, Any]:
        """创建任务摘要"""
        return {
            "task_id": context.task_id,
            "user_requirement": context.user_requirement,
            "status": context.status.value,
            "success": context.status == TaskStatus.COMPLETED,
            "iterations": context.get_current_iteration_count(),
            "created_at": context.created_at.isoformat(),
            "updated_at": context.updated_at.isoformat(),
            "duration_seconds": (context.updated_at - context.created_at).total_seconds(),
            "contract": {
                "title": context.contract.title if context.contract else "",
                "objective": context.contract.objective if context.contract else "",
                "task_type": context.contract.task_type.value if context.contract else ""
            },
            "execution": {
                "success": context.execution_result.success if context.execution_result else False,
                "file_name": context.execution_result.file_name if context.execution_result else "",
                "lines_count": context.execution_result.lines_count if context.execution_result else 0,
                "model_used": context.execution_result.model_used if context.execution_result else "",
                "execution_time": context.execution_result.execution_time if context.execution_result else 0
            } if context.execution_result else None,
            "review": {
                "quality_score": context.review_report.quality_score if context.review_report else 0,
                "approval_status": context.review_report.approval_status if context.review_report else "",
                "issues_count": len(context.review_report.issues) if context.review_report else 0,
                "strengths_count": len(context.review_report.strengths) if context.review_report else 0
            } if context.review_report else None
        }

    def _create_task_readme(self, context: TaskContext, readme_path: Path):
        """创建任务README文件"""
        with open(readme_path, 'w', encoding='utf-8') as f:
            f.write(f"# {context.contract.title if context.contract else context.task_id}\n\n")
            f.write(f"## 任务信息\n")
            f.write(f"- **任务ID**: {context.task_id}\n")
            f.write(f"- **状态**: {context.status.value}\n")
            f.write(f"- **创建时间**: {context.created_at.strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"- **更新时间**: {context.updated_at.strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"- **执行模式**: {context.mode.value}\n")
            f.write(f"- **迭代次数**: {context.get_current_iteration_count()}\n\n")

            if context.contract:
                f.write(f"## 需求描述\n")
                f.write(f"{context.contract.description}\n\n")
                f.write(f"## 技术方案\n")
                f.write(f"**技术栈**: {', '.join(context.contract.technical_plan.tech_stack)}\n")
                f.write(f"**架构**: {context.contract.technical_plan.architecture}\n\n")

            if context.execution_result:
                f.write(f"## 生成代码\n")
                f.write(f"- **文件名**: {context.execution_result.file_name}\n")
                f.write(f"- **语言**: {context.execution_result.language}\n")
                f.write(f"- **行数**: {context.execution_result.lines_count}\n")
                f.write(f"- **大小**: {context.execution_result.size_bytes} bytes\n")
                f.write(f"- **执行时间**: {context.execution_result.execution_time:.2f}s\n")
                f.write(f"- **使用模型**: {context.execution_result.model_used}\n\n")

            if context.review_report:
                f.write(f"## 质量评估\n")
                f.write(f"- **质量评分**: {context.review_report.quality_score:.2f}\n")
                f.write(f"- **审批状态**: {context.review_report.approval_status}\n")
                f.write(f"- **问题数量**: {len(context.review_report.issues)}\n")
                f.write(f"- **优点数量**: {len(context.review_report.strengths)}\n")

                if context.review_report.strengths:
                    f.write(f"\n### 主要优点\n")
                    for strength in context.review_report.strengths[:5]:
                        f.write(f"- {strength}\n")

                if context.review_report.recommendations:
                    f.write(f"\n### 改进建议\n")
                    for rec in context.review_report.recommendations[:5]:
                        f.write(f"- {rec}\n")

                f.write(f"\n### 详细评分\n")
                scores = context.review_report.detailed_scores
                for metric, score in scores.items():
                    f.write(f"- **{metric}**: {score:.2f}\n")

            f.write(f"\n## 文件结构\n")
            f.write(f"```\n")
            f.write(f"{context.task_id}/\n")
            f.write(f"├── context.json          # 任务上下文\n")
            f.write(f"├── summary.json          # 执行摘要\n")
            f.write(f"└── README.md             # 本文件\n")
            if context.contract:
                f.write(f"\ncontracts/\n")
                f.write(f"└── {context.task_id}.json    # 开发契约\n")
            if context.execution_result:
                f.write(f"\ncode/\n")
                f.write(f"└── {context.execution_result.file_name}    # 生成代码\n")
            if context.review_report:
                f.write(f"\nreports/\n")
                f.write(f"└── {context.task_id}_review.json  # 审查报告\n")
            f.write(f"```\n")