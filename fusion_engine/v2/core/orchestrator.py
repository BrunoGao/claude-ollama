"""
Claude-Ollama Fusion Engine v2 - Orchestrator (核心调度器)
负责管理全流程、缓存上下文、控制反馈循环
"""

import json
import time
import uuid
from typing import Dict, List, Optional, Any, Callable
from datetime import datetime, timedelta
from enum import Enum
from dataclasses import dataclass, field

from .contracts import (
    DevelopmentContract, ExecutionResult, ReviewReport,
    QualityThreshold, TaskType, ContractManager,
    TaskContext, TaskStatus, ExecutionMode, ExecutionSummary
)
from .planner import ClaudePlanner
from .executor import OllamaExecutor
from .reviewer import ClaudeReviewer
from .client import ModelClient
from .storage import StorageManager
from .metrics import MetricsCollector


class FusionOrchestrator:
    """Claude-Ollama融合调度器"""

    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or self._load_default_config()

        # 初始化组件
        self.client = ModelClient(self.config)
        self.planner = ClaudePlanner(self.client)
        self.executor = OllamaExecutor(self.client)
        self.reviewer = ClaudeReviewer(self.client)
        self.contract_manager = ContractManager(self.config.get("contracts_dir", "contracts"))
        self.storage_manager = StorageManager(self.config.get("storage_dir", "storage"))
        self.metrics_collector = MetricsCollector(self.config.get("metrics_dir", "metrics"))

        # 任务管理
        self.active_tasks: Dict[str, TaskContext] = {}
        self.task_history: List[TaskContext] = []

        # 事件回调
        self.callbacks: Dict[str, List[Callable]] = {
            "task_started": [],
            "task_completed": [],
            "task_failed": [],
            "iteration_completed": []
        }

    def _load_default_config(self) -> Dict[str, Any]:
        """加载默认配置"""
        return {
            "contracts_dir": "contracts",
            "storage_dir": "storage",
            "metrics_dir": "metrics",
            "default_quality_threshold": 0.8,
            "default_max_iterations": 3,
            "default_auto_improve": True,
            "execution_timeout": 300,
            "enable_metrics": True,
            "enable_storage": True
        }

    def register_callback(self, event: str, callback: Callable):
        """注册事件回调"""
        if event in self.callbacks:
            self.callbacks[event].append(callback)

    def _trigger_event(self, event: str, data: Dict[str, Any]):
        """触发事件回调"""
        for callback in self.callbacks.get(event, []):
            try:
                callback(data)
            except Exception as e:
                print(f"事件回调执行失败 {event}: {e}")

    def execute_task(self, user_requirement: str, mode: ExecutionMode = ExecutionMode.AUTO,
                    **kwargs) -> ExecutionSummary:
        """执行完整任务流程"""
        # 创建任务上下文
        task_id = f"TASK-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:6]}"
        context = TaskContext(
            task_id=task_id,
            user_requirement=user_requirement,
            mode=mode,
            quality_threshold=QualityThreshold(kwargs.get("quality_threshold", self.config["default_quality_threshold"])),
            max_iterations=kwargs.get("max_iterations", self.config["default_max_iterations"]),
            auto_improve=kwargs.get("auto_improve", self.config["default_auto_improve"])
        )

        # 设置自定义配置
        if "output_dir" in kwargs:
            context.metadata["output_dir"] = kwargs["output_dir"]

        self.active_tasks[task_id] = context

        try:
            # 触发任务开始事件
            self._trigger_event("task_started", {"task_id": task_id, "requirement": user_requirement})

            # 开始执行流程
            summary = self._execute_workflow(context)

            # 保存任务历史
            self.task_history.append(context)
            del self.active_tasks[task_id]

            # 触发任务完成事件
            self._trigger_event("task_completed", {"task_id": task_id, "summary": summary})

            return summary

        except Exception as e:
            context.update_status(TaskStatus.FAILED, {"error": str(e)})

            # 保存失败的任务
            self.task_history.append(context)
            del self.active_tasks[task_id]

            # 触发任务失败事件
            self._trigger_event("task_failed", {"task_id": task_id, "error": str(e)})

            raise

    def _execute_workflow(self, context: TaskContext) -> ExecutionSummary:
        """执行完整工作流程"""
        start_time = time.time()

        try:
            # 阶段1: 需求分析和契约生成
            context.update_status(TaskStatus.PLANNING)
            contract = self._planning_phase(context)
            context.contract = contract

            # 保存契约
            if self.config.get("enable_storage", True):
                self.contract_manager.save_contract(contract)

            # 主循环：执行 -> 审查 -> (可选)改进
            iteration_count = 0
            while iteration_count < context.max_iterations:
                iteration_count += 1

                # 阶段2: 代码执行
                context.update_status(TaskStatus.EXECUTING)
                execution_result = self._execution_phase(context, contract)
                context.execution_result = execution_result

                # 阶段3: 代码审查
                context.update_status(TaskStatus.REVIEWING)
                review_report = self._reviewing_phase(context, execution_result, contract)
                context.review_report = review_report

                # 记录迭代
                context.add_iteration("execution_review", {
                    "iteration": iteration_count,
                    "quality_score": review_report.quality_score,
                    "approval_status": review_report.approval_status,
                    "lines_count": execution_result.lines_count
                })

                # 触发迭代完成事件
                self._trigger_event("iteration_completed", {
                    "task_id": context.task_id,
                    "iteration": iteration_count,
                    "quality_score": review_report.quality_score,
                    "approval_status": review_report.approval_status
                })

                # 检查是否需要继续改进
                if not context.should_continue_improvement():
                    break

                if context.mode == ExecutionMode.SINGLE:
                    break

                # 阶段4: 改进执行（如果需要）
                if review_report.needs_improvement(context.quality_threshold):
                    context.update_status(TaskStatus.IMPROVING)
                    improvement_result = self._improvement_phase(context, contract, execution_result, review_report)
                    if improvement_result.success:
                        # 用改进后的代码继续下一轮审查
                        execution_result = improvement_result
                        context.execution_result = execution_result

            # 完成任务
            context.update_status(TaskStatus.COMPLETED)
            total_time = time.time() - start_time

            # 保存结果
            if self.config.get("enable_storage", True):
                self._save_results(context)

            # 收集指标
            if self.config.get("enable_metrics", True):
                self._collect_metrics(context)

            # 生成摘要
            summary = self._create_summary(context, total_time)
            return summary

        except Exception as e:
            context.update_status(TaskStatus.FAILED, {"error": str(e), "phase": context.status.value})
            raise

    def _planning_phase(self, context: TaskContext) -> DevelopmentContract:
        """规划阶段：生成开发契约"""
        print(f"🧠 [PLANNING] Claude正在分析需求...")

        contract = self.planner.analyze_requirement(context.user_requirement)

        # 验证契约
        validation = self.planner.validate_contract(contract)
        if not validation["valid"]:
            print(f"⚠️ 契约验证警告: {validation['warnings']}")

        print(f"✅ 契约生成完成: {contract.task_id}")
        print(f"📊 任务: {contract.title}")
        print(f"🎯 目标: {contract.objective}")
        print(f"⚡ 质量阈值: {contract.quality_threshold.value}")

        return contract

    def _execution_phase(self, context: TaskContext, contract: DevelopmentContract) -> ExecutionResult:
        """执行阶段：代码生成"""
        print(f"⚙️ [EXECUTING] Ollama正在生成代码...")

        result = self.executor.execute_contract(contract)

        if result.success:
            print(f"✅ 代码生成完成: {result.file_name}")
            print(f"📏 {result.lines_count} 行代码 ({result.size_bytes} bytes)")
            print(f"⏱️ 执行时间: {result.execution_time:.2f}s")
            print(f"🤖 使用模型: {result.model_used}")
        else:
            print(f"❌ 代码生成失败: {result.error_message}")

        return result

    def _reviewing_phase(self, context: TaskContext, execution_result: ExecutionResult,
                        contract: DevelopmentContract) -> ReviewReport:
        """审查阶段：代码质量评估"""
        print(f"🔍 [REVIEWING] Claude正在审查代码质量...")

        review = self.reviewer.review_code(execution_result, contract)

        print(f"📊 质量评分: {review.quality_score:.2f}")
        print(f"✅ 审批状态: {review.approval_status}")
        print(f"🔍 发现问题: {len(review.issues)} 个")
        print(f"💡 改进建议: {len(review.recommendations)} 条")

        if review.strengths:
            print("🌟 主要优点:")
            for strength in review.strengths[:3]:
                print(f"   • {strength}")

        return review

    def _improvement_phase(self, context: TaskContext, contract: DevelopmentContract,
                          execution_result: ExecutionResult, review_report: ReviewReport) -> ExecutionResult:
        """改进阶段：基于审查结果改进代码"""
        print(f"🔄 [IMPROVING] 正在改进代码质量...")

        # 生成改进建议
        improvement_suggestions = self.reviewer.generate_improvement_suggestions(review_report)

        if not improvement_suggestions["need_improvement"]:
            print("ℹ️ 无需改进")
            return execution_result

        print(f"🎯 需要改进: {improvement_suggestions['message']}")
        print(f"🔧 自动修复: {'是' if improvement_suggestions['auto_fix_possible'] else '否'}")
        print(f"⏱️ 预估工作量: {improvement_suggestions['estimated_effort']}")

        if not improvement_suggestions["auto_fix_possible"]:
            print("⚠️ 存在无法自动修复的问题，终止改进")
            return execution_result

        # 执行改进
        improved_result = self.executor.improve_code(
            contract,
            execution_result.code_content,
            review_report.improvement_prompt
        )

        if improved_result.success:
            print(f"✅ 代码改进完成: {improved_result.lines_count} 行")
        else:
            print(f"❌ 代码改进失败: {improved_result.error_message}")

        return improved_result

    def _save_results(self, context: TaskContext):
        """保存执行结果"""
        if not context.execution_result or not context.review_report:
            return

        # 保存到存储管理器
        self.storage_manager.save_task_results(context)

    def _collect_metrics(self, context: TaskContext):
        """收集执行指标"""
        self.metrics_collector.record_task_execution(context)

    def _create_summary(self, context: TaskContext, total_time: float) -> ExecutionSummary:
        """创建执行摘要"""
        return ExecutionSummary(
            task_id=context.task_id,
            success=context.status == TaskStatus.COMPLETED,
            total_time=total_time,
            iterations=context.get_current_iteration_count(),
            final_quality_score=context.review_report.quality_score if context.review_report else 0.0,
            approval_status=context.review_report.approval_status if context.review_report else "UNKNOWN",
            final_code=context.execution_result.code_content if context.execution_result else "",
            file_info={
                "file_name": context.execution_result.file_name if context.execution_result else "",
                "file_type": context.execution_result.file_type if context.execution_result else "",
                "language": context.execution_result.language if context.execution_result else "",
                "lines_count": context.execution_result.lines_count if context.execution_result else 0,
                "size_bytes": context.execution_result.size_bytes if context.execution_result else 0
            },
            improvement_summary={
                "auto_fix_possible": context.review_report.auto_fix_possible if context.review_report else False,
                "issues_count": len(context.review_report.issues) if context.review_report else 0,
                "strengths_count": len(context.review_report.strengths) if context.review_report else 0,
                "recommendations_count": len(context.review_report.recommendations) if context.review_report else 0
            },
            metadata={
                "mode": context.mode.value,
                "quality_threshold": context.quality_threshold.value,
                "max_iterations": context.max_iterations,
                "contract_version": context.contract.version if context.contract else "2.0",
                "iterations_detail": context.iterations
            }
        )

    def get_task_status(self, task_id: str) -> Optional[TaskContext]:
        """获取任务状态"""
        if task_id in self.active_tasks:
            return self.active_tasks[task_id]

        for task in self.task_history:
            if task.task_id == task_id:
                return task

        return None

    def list_active_tasks(self) -> List[str]:
        """列出活跃任务"""
        return list(self.active_tasks.keys())

    def get_task_history(self, limit: int = 10) -> List[TaskContext]:
        """获取任务历史"""
        return self.task_history[-limit:]

    def cancel_task(self, task_id: str) -> bool:
        """取消任务"""
        if task_id in self.active_tasks:
            context = self.active_tasks[task_id]
            context.update_status(TaskStatus.CANCELLED)
            self.task_history.append(context)
            del self.active_tasks[task_id]
            return True
        return False

    def get_system_stats(self) -> Dict[str, Any]:
        """获取系统统计"""
        return {
            "active_tasks": len(self.active_tasks),
            "completed_tasks": len([t for t in self.task_history if t.status == TaskStatus.COMPLETED]),
            "failed_tasks": len([t for t in self.task_history if t.status == TaskStatus.FAILED]),
            "total_tasks": len(self.task_history) + len(self.active_tasks),
            "success_rate": len([t for t in self.task_history if t.status == TaskStatus.COMPLETED]) / max(len(self.task_history), 1),
            "average_quality": sum(t.review_report.quality_score for t in self.task_history if t.review_report) / max(len([t for t in self.task_history if t.review_report]), 1) if self.task_history else 0
        }