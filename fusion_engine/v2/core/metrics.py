"""
Claude-Ollama Fusion Engine v2 - 指标收集和监控
记录任务元数据与性能指标
"""

import json
import time
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
from pathlib import Path
from dataclasses import dataclass, asdict

from .orchestrator import TaskContext, TaskStatus
from .contracts import TaskType

@dataclass
class TaskMetrics:
    """任务指标"""
    task_id: str
    task_type: str
    start_time: datetime
    end_time: Optional[datetime]
    duration_seconds: float
    iterations: int
    success: bool
    quality_score: float
    approval_status: str
    lines_count: int
    file_size_bytes: int
    model_usage: Dict[str, Any]
    error_message: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "task_id": self.task_id,
            "task_type": self.task_type,
            "start_time": self.start_time.isoformat(),
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "duration_seconds": self.duration_seconds,
            "iterations": self.iterations,
            "success": self.success,
            "quality_score": self.quality_score,
            "approval_status": self.approval_status,
            "lines_count": self.lines_count,
            "file_size_bytes": self.file_size_bytes,
            "model_usage": self.model_usage,
            "error_message": self.error_message
        }

@dataclass
class SystemMetrics:
    """系统指标"""
    timestamp: datetime
    active_tasks: int
    total_tasks: int
    completed_tasks: int
    failed_tasks: int
    success_rate: float
    average_quality: float
    average_duration: float
    total_lines_generated: int
    models_status: Dict[str, bool]
    system_load: Dict[str, float]

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return asdict(self)

class MetricsCollector:
    """指标收集器"""

    def __init__(self, metrics_dir: str = "metrics"):
        self.metrics_dir = Path(metrics_dir)
        self.metrics_dir.mkdir(exist_ok=True)

        # 创建子目录
        self.tasks_metrics_dir = self.metrics_dir / "tasks"
        self.system_metrics_dir = self.metrics_dir / "system"
        self.daily_summary_dir = self.metrics_dir / "daily"

        for dir_path in [self.tasks_metrics_dir, self.system_metrics_dir, self.daily_summary_dir]:
            dir_path.mkdir(exist_ok=True)

        # 内存中的指标缓存
        self.task_metrics_cache: Dict[str, TaskMetrics] = {}
        self.system_metrics_history: List[SystemMetrics] = []

    def record_task_execution(self, context: TaskContext):
        """记录任务执行指标"""
        if not context.created_at or not context.updated_at:
            return

        # 计算持续时间
        duration = (context.updated_at - context.created_at).total_seconds()

        # 提取模型使用情况
        model_usage = self._extract_model_usage(context)

        # 创建任务指标
        task_metrics = TaskMetrics(
            task_id=context.task_id,
            task_type=context.contract.task_type.value if context.contract else "unknown",
            start_time=context.created_at,
            end_time=context.updated_at,
            duration_seconds=duration,
            iterations=context.get_current_iteration_count(),
            success=context.status == TaskStatus.COMPLETED,
            quality_score=context.review_report.quality_score if context.review_report else 0.0,
            approval_status=context.review_report.approval_status if context.review_report else "UNKNOWN",
            lines_count=context.execution_result.lines_count if context.execution_result else 0,
            file_size_bytes=context.execution_result.size_bytes if context.execution_result else 0,
            model_usage=model_usage,
            error_message=context.metadata.get("error", "") if context.status == TaskStatus.FAILED else ""
        )

        # 保存到缓存
        self.task_metrics_cache[context.task_id] = task_metrics

        # 保存到文件
        self._save_task_metrics(task_metrics)

        # 更新系统指标
        self._update_system_metrics()

    def _extract_model_usage(self, context: TaskContext) -> Dict[str, Any]:
        """提取模型使用情况"""
        usage = {
            "claude": {
                "used": False,
                "analysis_time": 0,
                "review_time": 0,
                "total_time": 0
            },
            "ollama": {
                "used": False,
                "model": "",
                "execution_time": 0,
                "iterations": 0
            }
        }

        # 从迭代历史中提取模型使用信息
        for iteration in context.iterations:
            iteration_type = iteration.get("type", "")
            if "planning" in iteration_type.lower() or "review" in iteration_type.lower():
                usage["claude"]["used"] = True
                # 假设Claude使用时间（可以从元数据中获取）
                if "analysis_time" in iteration.get("data", {}):
                    usage["claude"]["analysis_time"] += iteration["data"]["analysis_time"]
                if "review_time" in iteration.get("data", {}):
                    usage["claude"]["review_time"] += iteration["data"]["review_time"]

            elif "execution" in iteration_type.lower() or "improvement" in iteration_type.lower():
                usage["ollama"]["used"] = True
                usage["ollama"]["iterations"] += 1
                if context.execution_result:
                    usage["ollama"]["model"] = context.execution_result.model_used
                    usage["ollama"]["execution_time"] += context.execution_result.execution_time

        # 计算总时间
        usage["claude"]["total_time"] = usage["claude"]["analysis_time"] + usage["claude"]["review_time"]

        return usage

    def _save_task_metrics(self, metrics: TaskMetrics):
        """保存任务指标到文件"""
        file_path = self.tasks_metrics_dir / f"{metrics.task_id}.json"
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(metrics.to_dict(), f, indent=2, ensure_ascii=False)

    def _update_system_metrics(self):
        """更新系统指标"""
        # 基于缓存的任务指标计算系统指标
        all_tasks = list(self.task_metrics_cache.values())

        # 计算统计指标
        total_tasks = len(all_tasks)
        completed_tasks = len([t for t in all_tasks if t.success])
        failed_tasks = len([t for t in all_tasks if not t.success])
        success_rate = completed_tasks / max(total_tasks, 1)

        # 计算平均质量和持续时间
        successful_tasks = [t for t in all_tasks if t.success]
        average_quality = sum(t.quality_score for t in successful_tasks) / max(len(successful_tasks), 1)
        average_duration = sum(t.duration_seconds for t in all_tasks) / max(len(all_tasks), 1)
        total_lines = sum(t.lines_count for t in all_tasks)

        # 获取模型状态（简化实现）
        models_status = {"claude": True, "ollama": True}  # 实际实现中应该检查实际状态

        # 系统负载（简化实现）
        system_load = {
            "cpu_usage": 0.0,
            "memory_usage": 0.0,
            "disk_usage": 0.0
        }

        system_metrics = SystemMetrics(
            timestamp=datetime.now(),
            active_tasks=0,  # 需要从orchestrator获取
            total_tasks=total_tasks,
            completed_tasks=completed_tasks,
            failed_tasks=failed_tasks,
            success_rate=success_rate,
            average_quality=average_quality,
            average_duration=average_duration,
            total_lines_generated=total_lines,
            models_status=models_status,
            system_load=system_load
        )

        # 保存到历史记录
        self.system_metrics_history.append(system_metrics)

        # 保持最近1000条记录
        if len(self.system_metrics_history) > 1000:
            self.system_metrics_history = self.system_metrics_history[-1000:]

        # 保存当前系统指标
        self._save_system_metrics(system_metrics)

    def _save_system_metrics(self, metrics: SystemMetrics):
        """保存系统指标到文件"""
        timestamp_str = metrics.timestamp.strftime("%Y%m%d_%H%M%S")
        file_path = self.system_metrics_dir / f"system_{timestamp_str}.json"
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(metrics.to_dict(), f, indent=2, ensure_ascii=False)

        # 同时保存最新的系统指标
        latest_file = self.system_metrics_dir / "latest.json"
        with open(latest_file, 'w', encoding='utf-8') as f:
            json.dump(metrics.to_dict(), f, indent=2, ensure_ascii=False)

    def get_task_metrics(self, task_id: str) -> Optional[TaskMetrics]:
        """获取任务指标"""
        if task_id in self.task_metrics_cache:
            return self.task_metrics_cache[task_id]

        # 从文件加载
        file_path = self.tasks_metrics_dir / f"{task_id}.json"
        if file_path.exists():
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                metrics = TaskMetrics(
                    task_id=data["task_id"],
                    task_type=data["task_type"],
                    start_time=datetime.fromisoformat(data["start_time"]),
                    end_time=datetime.fromisoformat(data["end_time"]) if data["end_time"] else None,
                    duration_seconds=data["duration_seconds"],
                    iterations=data["iterations"],
                    success=data["success"],
                    quality_score=data["quality_score"],
                    approval_status=data["approval_status"],
                    lines_count=data["lines_count"],
                    file_size_bytes=data["file_size_bytes"],
                    model_usage=data["model_usage"],
                    error_message=data.get("error_message", "")
                )
                self.task_metrics_cache[task_id] = metrics
                return metrics
            except Exception as e:
                print(f"加载任务指标失败 {task_id}: {e}")

        return None

    def get_system_metrics(self, limit: int = 100) -> List[SystemMetrics]:
        """获取系统指标历史"""
        return self.system_metrics_history[-limit:]

    def get_daily_summary(self, date: datetime = None) -> Dict[str, Any]:
        """获取每日汇总"""
        if date is None:
            date = datetime.now()

        # 获取当天的任务指标
        date_str = date.strftime("%Y-%m-%d")
        daily_tasks = []

        for metrics in self.task_metrics_cache.values():
            if metrics.start_time.strftime("%Y-%m-%d") == date_str:
                daily_tasks.append(metrics)

        if not daily_tasks:
            return {"date": date_str, "tasks": 0}

        # 计算每日统计
        total_tasks = len(daily_tasks)
        completed_tasks = len([t for t in daily_tasks if t.success])
        total_lines = sum(t.lines_count for t in daily_tasks)
        total_duration = sum(t.duration_seconds for t in daily_tasks)
        average_quality = sum(t.quality_score for t in daily_tasks if t.success) / max(len([t for t in daily_tasks if t.success]), 1)

        # 按任务类型分组
        tasks_by_type = {}
        for task in daily_tasks:
            task_type = task.task_type
            if task_type not in tasks_by_type:
                tasks_by_type[task_type] = {"count": 0, "success": 0}
            tasks_by_type[task_type]["count"] += 1
            if task.success:
                tasks_by_type[task_type]["success"] += 1

        summary = {
            "date": date_str,
            "total_tasks": total_tasks,
            "completed_tasks": completed_tasks,
            "success_rate": completed_tasks / max(total_tasks, 1),
            "total_lines_generated": total_lines,
            "total_duration_hours": total_duration / 3600,
            "average_quality_score": average_quality,
            "tasks_by_type": tasks_by_type,
            "model_usage": self._summarize_model_usage(daily_tasks)
        }

        # 保存每日汇总
        summary_file = self.daily_summary_dir / f"{date_str}.json"
        with open(summary_file, 'w', encoding='utf-8') as f:
            json.dump(summary, f, indent=2, ensure_ascii=False)

        return summary

    def _summarize_model_usage(self, tasks: List[TaskMetrics]) -> Dict[str, Any]:
        """汇总模型使用情况"""
        summary = {
            "claude": {
                "tasks_used": 0,
                "total_time": 0,
                "average_time": 0
            },
            "ollama": {
                "tasks_used": 0,
                "total_iterations": 0,
                "total_time": 0,
                "average_time": 0,
                "models_used": {}
            }
        }

        claude_times = []
        ollama_times = []

        for task in tasks:
            if task.model_usage["claude"]["used"]:
                summary["claude"]["tasks_used"] += 1
                claude_time = task.model_usage["claude"]["total_time"]
                summary["claude"]["total_time"] += claude_time
                claude_times.append(claude_time)

            if task.model_usage["ollama"]["used"]:
                summary["ollama"]["tasks_used"] += 1
                summary["ollama"]["total_iterations"] += task.model_usage["ollama"]["iterations"]
                ollama_time = task.model_usage["ollama"]["execution_time"]
                summary["ollama"]["total_time"] += ollama_time
                ollama_times.append(ollama_time)

                # 统计使用的模型
                model = task.model_usage["ollama"]["model"]
                if model:
                    summary["ollama"]["models_used"][model] = summary["ollama"]["models_used"].get(model, 0) + 1

        # 计算平均时间
        if claude_times:
            summary["claude"]["average_time"] = sum(claude_times) / len(claude_times)
        if ollama_times:
            summary["ollama"]["average_time"] = sum(ollama_times) / len(ollama_times)

        return summary

    def export_metrics(self, output_path: str, start_date: datetime = None, end_date: datetime = None):
        """导出指标数据"""
        if start_date is None:
            start_date = datetime.now() - timedelta(days=30)
        if end_date is None:
            end_date = datetime.now()

        # 筛选指定时间范围内的任务
        filtered_tasks = []
        for metrics in self.task_metrics_cache.values():
            if start_date <= metrics.start_time <= end_date:
                filtered_tasks.append(metrics)

        export_data = {
            "export_info": {
                "start_date": start_date.isoformat(),
                "end_date": end_date.isoformat(),
                "total_tasks": len(filtered_tasks)
            },
            "task_metrics": [task.to_dict() for task in filtered_tasks],
            "system_metrics": [metrics.to_dict() for metrics in self.system_metrics_history],
            "summary": {
                "total_tasks": len(filtered_tasks),
                "completed_tasks": len([t for t in filtered_tasks if t.success]),
                "success_rate": len([t for t in filtered_tasks if t.success]) / max(len(filtered_tasks), 1),
                "total_lines_generated": sum(t.lines_count for t in filtered_tasks),
                "average_quality": sum(t.quality_score for t in filtered_tasks if t.success) / max(len([t for t in filtered_tasks if t.success]), 1)
            }
        }

        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(export_data, f, indent=2, ensure_ascii=False)

        print(f"指标数据已导出到: {output_path}")
        print(f"导出任务数: {len(filtered_tasks)}")

    def get_performance_report(self, days: int = 7) -> Dict[str, Any]:
        """生成性能报告"""
        end_date = datetime.now()
        start_date = end_date - timedelta(days=days)

        # 获取时间范围内的任务
        recent_tasks = []
        for metrics in self.task_metrics_cache.values():
            if start_date <= metrics.start_time <= end_date:
                recent_tasks.append(metrics)

        if not recent_tasks:
            return {"error": "指定时间范围内没有任务数据"}

        # 计算性能指标
        successful_tasks = [t for t in recent_tasks if t.success]
        failed_tasks = [t for t in recent_tasks if not t.success]

        report = {
            "period": {
                "start_date": start_date.strftime("%Y-%m-%d"),
                "end_date": end_date.strftime("%Y-%m-%d"),
                "days": days
            },
            "overview": {
                "total_tasks": len(recent_tasks),
                "completed_tasks": len(successful_tasks),
                "failed_tasks": len(failed_tasks),
                "success_rate": len(successful_tasks) / max(len(recent_tasks), 1)
            },
            "performance": {
                "average_duration": sum(t.duration_seconds for t in recent_tasks) / max(len(recent_tasks), 1),
                "average_quality": sum(t.quality_score for t in successful_tasks) / max(len(successful_tasks), 1),
                "total_lines_generated": sum(t.lines_count for t in recent_tasks),
                "average_lines_per_task": sum(t.lines_count for t in recent_tasks) / max(len(recent_tasks), 1)
            },
            "model_usage": self._summarize_model_usage(recent_tasks),
            "quality_distribution": self._calculate_quality_distribution(successful_tasks),
            "task_type_distribution": self._calculate_task_type_distribution(recent_tasks)
        }

        return report

    def _calculate_quality_distribution(self, tasks: List[TaskMetrics]) -> Dict[str, int]:
        """计算质量分布"""
        distribution = {
            "excellent": 0,  # >= 0.9
            "good": 0,        # >= 0.8
            "fair": 0,        # >= 0.7
            "poor": 0         # < 0.7
        }

        for task in tasks:
            if task.quality_score >= 0.9:
                distribution["excellent"] += 1
            elif task.quality_score >= 0.8:
                distribution["good"] += 1
            elif task.quality_score >= 0.7:
                distribution["fair"] += 1
            else:
                distribution["poor"] += 1

        return distribution

    def _calculate_task_type_distribution(self, tasks: List[TaskMetrics]) -> Dict[str, int]:
        """计算任务类型分布"""
        distribution = {}
        for task in tasks:
            task_type = task.task_type
            distribution[task_type] = distribution.get(task_type, 0) + 1
        return distribution