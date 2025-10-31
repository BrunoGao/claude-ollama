"""
Claude-Ollama Fusion Engine v2 - Ollama Executor (代码生成执行层)
根据结构化契约执行代码生成
"""

import time
import re
from typing import Dict, List, Optional, Any
from datetime import datetime

from .contracts import DevelopmentContract, ExecutionResult, TaskType
from .client import ModelClient, ModelProvider

class OllamaExecutor:
    """Ollama执行器 - 负责根据契约生成代码"""

    def __init__(self, client: ModelClient):
        self.client = client
        self.code_extractor = CodeExtractor()
        self.model_routing = self._init_model_routing()

    def _init_model_routing(self) -> Dict[TaskType, List[str]]:
        """初始化模型路由策略"""
        return {
            TaskType.FEATURE_DEVELOPMENT: ["qwen3-coder:30b", "qwen2.5-coder:32b", "deepseek-coder:33b"],
            TaskType.BUG_FIX: ["qwen3-coder:30b", "deepseek-coder:33b"],
            TaskType.REFACTORING: ["qwen3-coder:30b", "qwen2.5-coder:32b"],
            TaskType.TESTING: ["qwen3-coder:30b", "deepseek-coder:33b"],
            TaskType.DOCUMENTATION: ["qwen2.5:32b", "llama3.1:70b"],
            TaskType.ANALYSIS: ["llama3.1:70b", "qwen2.5:32b"]
        }

    def execute_contract(self, contract: DevelopmentContract) -> ExecutionResult:
        """执行开发契约，生成代码"""
        start_time = time.time()
        task_id = contract.task_id

        # 选择合适的模型
        model = self._select_model_for_contract(contract)

        try:
            # 构建执行prompt
            execution_prompt = self._build_execution_prompt(contract)

            # 调用Ollama生成代码
            response = self.client.chat(
                messages=[
                    {
                        "role": "system",
                        "content": self._get_system_prompt_for_task(contract.task_type)
                    },
                    {
                        "role": "user",
                        "content": execution_prompt
                    }
                ],
                provider=ModelProvider.OLLAMA,
                model=model,
                temperature=0.1,
                max_tokens=8192
            )

            execution_time = time.time() - start_time

            # 提取和处理代码
            code_content = self.code_extractor.extract_code(response.content)

            # 分析代码类型
            file_type = self.code_extractor.detect_file_type(code_content)
            language = self.code_extractor.detect_language(code_content)

            # 生成文件名
            file_name = self._generate_filename(contract, file_type)

            # 创建执行结果
            result = ExecutionResult(
                task_id=task_id,
                success=True,
                code_content=code_content,
                file_type=file_type,
                file_name=file_name,
                language=language,
                lines_count=len(code_content.split('\n')),
                size_bytes=len(code_content.encode('utf-8')),
                execution_time=execution_time,
                model_used=model,
                metadata={
                    "contract_version": contract.version,
                    "tech_stack": contract.technical_plan.tech_stack,
                    "task_type": contract.task_type.value,
                    "quality_threshold": contract.quality_threshold.value,
                    "response_length": len(response.content),
                    "prompt_length": len(execution_prompt)
                }
            )

            return result

        except Exception as e:
            execution_time = time.time() - start_time

            return ExecutionResult(
                task_id=task_id,
                success=False,
                code_content="",
                file_type="unknown",
                file_name="error",
                language="unknown",
                lines_count=0,
                size_bytes=0,
                execution_time=execution_time,
                model_used=model,
                error_message=str(e),
                metadata={
                    "error_type": type(e).__name__,
                    "contract_version": contract.version
                }
            )

    def improve_code(self, contract: DevelopmentContract, current_code: str,
                     improvement_prompt: str) -> ExecutionResult:
        """基于反馈改进代码"""
        start_time = time.time()
        model = self._select_model_for_contract(contract)

        try:
            # 构建改进prompt
            full_prompt = f"""
基于以下反馈，改进现有的代码：

当前代码：
{current_code}

改进要求：
{improvement_prompt}

原始契约要求：
{contract.implementation_prompt}

请输出完整的改进后代码，保持代码结构完整。
"""

            response = self.client.chat(
                messages=[
                    {
                        "role": "system",
                        "content": "你是一个高级软件工程师，擅长根据反馈改进和优化代码。"
                    },
                    {
                        "role": "user",
                        "content": full_prompt
                    }
                ],
                provider=ModelProvider.OLLAMA,
                model=model,
                temperature=0.1,
                max_tokens=8192
            )

            execution_time = time.time() - start_time
            improved_code = self.code_extractor.extract_code(response.content)

            return ExecutionResult(
                task_id=contract.task_id + "_improved",
                success=True,
                code_content=improved_code,
                file_type=self.code_extractor.detect_file_type(improved_code),
                file_name=self._generate_filename(contract, self.code_extractor.detect_file_type(improved_code)),
                language=self.code_extractor.detect_language(improved_code),
                lines_count=len(improved_code.split('\n')),
                size_bytes=len(improved_code.encode('utf-8')),
                execution_time=execution_time,
                model_used=model,
                metadata={
                    "improvement_iteration": True,
                    "original_task_id": contract.task_id,
                    "improvement_prompt": improvement_prompt
                }
            )

        except Exception as e:
            return ExecutionResult(
                task_id=contract.task_id + "_improved_failed",
                success=False,
                code_content="",
                file_type="unknown",
                file_name="error",
                language="unknown",
                lines_count=0,
                size_bytes=0,
                execution_time=time.time() - start_time,
                model_used=model,
                error_message=f"代码改进失败: {str(e)}"
            )

    def _select_model_for_contract(self, contract: DevelopmentContract) -> str:
        """根据契约选择最合适的模型"""
        task_type = contract.task_type
        available_models = self.model_routing.get(task_type, ["qwen3-coder:30b"])

        # 优先使用主模型
        primary_model = available_models[0]

        # 检查模型是否可用
        if self._is_model_available(primary_model):
            return primary_model

        # 尝试备用模型
        for fallback_model in available_models[1:]:
            if self._is_model_available(fallback_model):
                return fallback_model

        # 如果都不可用，返回默认模型
        return "qwen3-coder:30b"

    def _is_model_available(self, model: str) -> bool:
        """检查模型是否可用"""
        try:
            # 这里可以添加模型可用性检查逻辑
            # 例如调用Ollama API检查模型列表
            return True  # 简化实现，假设都可用
        except:
            return False

    def _build_execution_prompt(self, contract: DevelopmentContract) -> str:
        """构建代码生成的执行prompt"""
        prompt = f"""
# 开发任务：{contract.title}

## 目标
{contract.objective}

## 详细描述
{contract.description}

## 技术要求
- 技术栈：{', '.join(contract.technical_plan.tech_stack)}
- 架构：{contract.technical_plan.architecture}
- 主要组件：{', '.join(contract.technical_plan.components)}

## 具体实现要求
{contract.implementation_prompt}

## 验收标准
{chr(10).join(f"- {criteria}" for criteria in contract.acceptance_criteria)}

## 约束条件
{chr(10).join(f"- {constraint}" for constraint in contract.constraints)}

## 安全考虑
{chr(10).join(f"- {security}" for security in contract.technical_plan.security_considerations) if contract.technical_plan.security_considerations else "无特殊安全要求"}

## 测试策略
{contract.technical_plan.testing_strategy or "请包含基础测试"}

## 额外上下文
{json.dumps(contract.context, indent=2, ensure_ascii=False) if contract.context else "无额外上下文"}

请生成完整、可运行的代码，确保：
1. 代码结构清晰，注释充分
2. 包含必要的错误处理
3. 符合验收标准
4. 遵循安全要求
5. 包含基础测试（如适用）

直接输出代码，不需要额外的解释。
"""
        return prompt

    def _get_system_prompt_for_task(self, task_type: TaskType) -> str:
        """根据任务类型获取系统prompt"""
        system_prompts = {
            TaskType.FEATURE_DEVELOPMENT: "你是一个专业的全栈开发工程师，擅长根据需求生成高质量、可维护的代码。",
            TaskType.BUG_FIX: "你是一个专业的调试工程师，擅长定位和修复代码中的问题。",
            TaskType.REFACTORING: "你是一个专业的重构工程师，擅长优化代码结构和性能。",
            TaskType.TESTING: "你是一个专业的测试工程师，擅长编写全面的测试用例。",
            TaskType.DOCUMENTATION: "你是一个专业的技术文档工程师，擅长编写清晰的技术文档。",
            TaskType.ANALYSIS: "你是一个专业的系统分析师，擅长代码分析和架构评估。"
        }
        return system_prompts.get(task_type, "你是一个专业的软件工程师，擅长代码开发和实现。")

    def _generate_filename(self, contract: DevelopmentContract, file_type: str) -> str:
        """生成合适的文件名"""
        # 基于任务标题和技术栈生成文件名
        title_clean = re.sub(r'[^\w\s-]', '', contract.title).strip()
        title_clean = re.sub(r'[-\s]+', '_', title_clean).lower()

        # 根据文件类型确定扩展名
        extensions = {
            'html': 'html',
            'css': 'css',
            'javascript': 'js',
            'python': 'py',
            'java': 'java',
            'cpp': 'cpp',
            'c': 'c',
            'go': 'go',
            'rust': 'rs',
            'php': 'php',
            'ruby': 'rb'
        }

        ext = extensions.get(file_type.lower(), 'txt')
        base_name = title_clean[:30] if title_clean else contract.task_id.lower()

        return f"{base_name}.{ext}"

class CodeExtractor:
    """代码提取器"""

    def extract_code(self, content: str) -> str:
        """从响应内容中提取代码"""
        # 移除可能的markdown代码块标记
        content = content.strip()

        # 处理多个代码块
        code_blocks = re.findall(r'```(?:\w+)?\n(.*?)\n```', content, re.DOTALL)

        if code_blocks:
            # 如果有多个代码块，合并它们
            return '\n\n'.join(block.strip() for block in code_blocks)

        # 如果没有代码块标记，检查是否直接是代码
        if self._is_code_content(content):
            return content

        # 如果都不是，返回原内容（可能是没有标记的代码）
        return content

    def _is_code_content(self, content: str) -> bool:
        """判断内容是否为代码"""
        code_indicators = [
            r'function\s+\w+\s*\(',
            r'class\s+\w+',
            r'def\s+\w+\s*\(',
            r'import\s+\w+',
            r'from\s+\w+\s+import',
            r'#include',
            r'public\s+class',
            r'private\s+void',
            r'const\s+\w+\s*=',
            r'let\s+\w+\s*=',
            r'var\s+\w+\s*=',
        ]

        for pattern in code_indicators:
            if re.search(pattern, content, re.IGNORECASE):
                return True

        return False

    def detect_file_type(self, content: str) -> str:
        """检测代码文件类型"""
        patterns = {
            'html': [r'<!DOCTYPE\s+html>', r'<html', r'<div', r'<body'],
            'css': [r'\.?\w+\s*\{[^}]*\}', r'@media', r'@import'],
            'javascript': [r'function\s+\w+', r'const\s+\w+\s*=', r'let\s+\w+\s*=', r'var\s+\w+\s*=', r'=>'],
            'python': [r'def\s+\w+', r'import\s+\w+', r'from\s+\w+\s+import', r'print\s*\('],
            'java': [r'public\s+class', r'private\s+\w+', r'public\s+static\s+void\s+main'],
            'cpp': [r'#include\s*<', r'using\s+namespace\s+std', r'int\s+main\s*\('],
            'go': [r'package\s+main', r'func\s+main\s*\(', r'import\s*\('],
        }

        for file_type, pattern_list in patterns.items():
            for pattern in pattern_list:
                if re.search(pattern, content, re.IGNORECASE):
                    return file_type

        return 'text'

    def detect_language(self, content: str) -> str:
        """检测编程语言"""
        file_type = self.detect_file_type(content)

        language_map = {
            'html': 'html',
            'css': 'css',
            'javascript': 'javascript',
            'python': 'python',
            'java': 'java',
            'cpp': 'cpp',
            'go': 'go',
            'c': 'c',
            'rust': 'rust',
            'php': 'php',
            'ruby': 'ruby'
        }

        return language_map.get(file_type, 'text')