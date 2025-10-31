"""
Claude-Ollama Fusion Framework - Ollama Executor（执行层）
负责代码生成、实现、测试等执行任务
"""

import re
import json
from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from .client import get_client, ChatMessage, ModelProvider
from .planner import DevelopmentTask, TaskType

class CodeType(str, Enum):
    FRONTEND = "frontend"
    BACKEND = "backend"
    FULL_STACK = "full_stack"
    MOBILE = "mobile"
    DESKTOP = "desktop"
    LIBRARY = "library"
    API = "api"
    DATABASE = "database"

@dataclass
class GeneratedCode:
    """生成的代码"""
    content: str
    file_type: str
    file_name: str
    language: str
    size_bytes: int
    lines_count: int
    metadata: Dict[str, Any]

@dataclass
class TestSuite:
    """测试套件"""
    unit_tests: str
    integration_tests: str
    e2e_tests: str
    coverage_target: float = 0.8

@dataclass
class Documentation:
    """文档"""
    api_docs: str
    user_guide: str
    developer_docs: str
    readme: str

class OllamaExecutor:
    """Ollama 执行器 - 负责代码生成和实现"""

    def __init__(self):
        self.client = get_client()
        self.code_extractor = CodeExtractor()

    def generate_code(self, task: DevelopmentTask, context: Dict[str, Any]) -> GeneratedCode:
        """生成代码"""
        prompt = self._build_code_generation_prompt(task, context)

        # 选择合适的模型
        model = self._select_model_for_task(task)

        messages = [
            ChatMessage(role="system", content="你是一个专业的高级软件工程师，擅长编写高质量、可维护的代码。"),
            ChatMessage(role="user", content=prompt)
        ]

        try:
            response = self.client.chat(messages, provider=ModelProvider.OLLAMA, model=model)

            # 提取代码
            code_content = self.code_extractor.extract_code(response.content)

            # 分析代码类型
            file_type = self.code_extractor.detect_file_type(code_content)
            language = self.code_extractor.detect_language(code_content)

            # 生成文件名
            file_name = self._generate_filename(task.title, file_type)

            return GeneratedCode(
                content=code_content,
                file_type=file_type,
                file_name=file_name,
                language=language,
                size_bytes=len(code_content.encode('utf-8')),
                lines_count=len(code_content.split('\n')),
                metadata={
                    "task_id": task.id,
                    "model_used": model,
                    "generation_time": response.response_time
                }
            )

        except Exception as e:
            raise Exception(f"代码生成失败: {str(e)}")

    def improve_code(self, original_code: GeneratedCode, feedback: str,
                    suggestions: List[str]) -> GeneratedCode:
        """改进代码"""
        prompt = f"""
请根据以下反馈和建议改进代码：

原始代码:
```{original_code.language}
{original_code.content}
```

反馈: {feedback}

改进建议:
{chr(10).join(f"- {suggestion}" for suggestion in suggestions)}

改进要求：
1. 保持原有功能不变
2. 修复指出的问题
3. 提升代码质量
4. 添加必要注释
5. 确保代码可运行

请输出完整的改进后代码，不要有解释说明。
"""

        messages = [
            ChatMessage(role="system", content="你是一个代码优化专家，擅长改进和重构代码。"),
            ChatMessage(role="user", content=prompt)
        ]

        try:
            response = self.client.chat(messages, provider=ModelProvider.OLLAMA)

            improved_content = self.code_extractor.extract_code(response.content)

            return GeneratedCode(
                content=improved_content,
                file_type=original_code.file_type,
                file_name=original_code.file_name,
                language=original_code.language,
                size_bytes=len(improved_content.encode('utf-8')),
                lines_count=len(improved_content.split('\n')),
                metadata={
                    **original_code.metadata,
                    "improved": True,
                    "feedback": feedback,
                    "suggestions": suggestions
                }
            )

        except Exception as e:
            raise Exception(f"代码改进失败: {str(e)}")

    def generate_tests(self, code: GeneratedCode, requirements: List[str]) -> TestSuite:
        """生成测试"""
        prompt = f"""
为以下代码生成完整的测试套件：

代码:
```{code.language}
{code.content}
```

需求:
{chr(10).join(f"- {req}" for req in requirements)}

请生成：
1. 单元测试（使用适合的测试框架）
2. 集成测试
3. 端到端测试（如适用）

要求：
- 测试覆盖率目标: 80%
- 包含正常和异常情况测试
- 测试要有清晰的描述
- 使用最佳实践

输出格式：
```javascript
// 单元测试
// 集成测试
// E2E测试
```
"""

        messages = [
            ChatMessage(role="system", content="你是一个测试工程师，擅长编写全面的测试用例。"),
            ChatMessage(role="user", content=prompt)
        ]

        try:
            response = self.client.chat(messages, provider=ModelProvider.OLLAMA)

            # 解析测试代码
            test_content = response.content

            # 简单分离不同类型的测试
            unit_tests = self._extract_test_section(test_content, ["unit", "单元"])
            integration_tests = self._extract_test_section(test_content, ["integration", "集成"])
            e2e_tests = self._extract_test_section(test_content, ["e2e", "端到端", "end-to-end"])

            return TestSuite(
                unit_tests=unit_tests,
                integration_tests=integration_tests,
                e2e_tests=e2e_tests,
                coverage_target=0.8
            )

        except Exception as e:
            # 降级返回基础测试
            return TestSuite(
                unit_tests=f"// 基础单元测试框架\n// TODO: 添加具体测试用例",
                integration_tests="// 集成测试\n// TODO: 添加集成测试",
                e2e_tests="// 端到端测试\n// TODO: 添加E2E测试",
                coverage_target=0.6
            )

    def generate_documentation(self, code: GeneratedCode, plan: Dict[str, Any]) -> Documentation:
        """生成文档"""
        prompt = f"""
为以下代码生成完整的文档：

代码:
```{code.language}
{code.content}
```

技术方案: {plan.get('technical_plan', {}).get('architecture', '')}

请生成：
1. API文档（如果有接口）
2. 用户使用指南
3. 开发者文档
4. README说明

要求：
- 文档要清晰易懂
- 包含使用示例
- 说明安装和配置步骤
- 添加常见问题解答

输出格式：
```
# API文档
[API文档内容]

# 用户指南
[用户指南内容]

# 开发者文档
[开发者文档内容]

# README
[README内容]
```
"""

        messages = [
            ChatMessage(role="system", content="你是一个技术写作专家，擅长编写清晰的技术文档。"),
            ChatMessage(role="user", content=prompt)
        ]

        try:
            response = self.client.chat(messages, provider=ModelProvider.OLLAMA)

            doc_content = response.content

            # 分离不同类型的文档
            api_docs = self._extract_doc_section(doc_content, ["API", "api"])
            user_guide = self._extract_doc_section(doc_content, ["用户指南", "User Guide"])
            developer_docs = self._extract_doc_section(doc_content, ["开发者文档", "Developer"])
            readme = self._extract_doc_section(doc_content, ["README", "readme"])

            return Documentation(
                api_docs=api_docs,
                user_guide=user_guide,
                developer_docs=developer_docs,
                readme=readme if readme else doc_content  # 如果没有分离出README，使用全文
            )

        except Exception as e:
            # 降级返回基础文档
            return Documentation(
                api_docs="// API文档待完善",
                user_guide="# 用户指南\n功能概述：\n- 基础功能\n- 使用方法",
                developer_docs="# 开发者文档\n## 安装\n## 配置\n## 扩展",
                readme=f"# {code.file_name}\n\n基础功能实现。"
            )

    def _build_code_generation_prompt(self, task: DevelopmentTask, context: Dict[str, Any]) -> str:
        """构建代码生成提示词"""
        plan = context.get('technical_plan', {})
        requirement = context.get('requirement', {})

        prompt = f"""
请根据以下任务和需求生成完整的代码：

任务: {task.title}
描述: {task.description}
类型: {task.task_type.value}

需求信息:
- 标题: {requirement.get('title', '')}
- 描述: {requirement.get('description', '')}
- 用户故事: {requirement.get('user_story', '')}
- 验收标准: {requirement.get('acceptance_criteria', [])}

技术方案:
- 架构: {plan.get('architecture', '')}
- 技术栈: {plan.get('technology_stack', [])}
- 组件: {plan.get('components', [])}

生成要求：
1. 创建完整的、可运行的代码
2. 遵循最佳实践和编码规范
3. 添加必要的注释和说明
4. 包含错误处理
5. 确保代码结构清晰、可维护
6. 如果是Web应用，使用响应式设计
7. 优先使用现代技术特性

请直接输出完整代码，不要有占位符或TODO注释。
"""

        return prompt

    def _select_model_for_task(self, task: DevelopmentTask) -> str:
        """为任务选择合适的模型"""
        task_model_mapping = {
            TaskType.FEATURE_DEVELOPMENT: "qwen2.5-coder:32b",
            TaskType.LEGACY_REFACTOR: "deepseek-coder:33b",
            TaskType.TESTING: "qwen2.5-coder:32b",
            TaskType.DOCUMENTATION: "qwen2.5:32b",
            TaskType.MAINTENANCE: "qwen2.5-coder:32b"
        }

        return task_model_mapping.get(task.task_type, "qwen2.5-coder:32b")

    def _generate_filename(self, title: str, file_type: str) -> str:
        """生成文件名"""
        # 清理标题，移除特殊字符
        clean_title = re.sub(r'[^\w\s-]', '', title)
        clean_title = re.sub(r'[-\s]+', '_', clean_title.lower())

        # 限制长度
        if len(clean_title) > 20:
            clean_title = clean_title[:20]

        return f"{clean_title}{file_type}"

    def _extract_test_section(self, content: str, keywords: List[str]) -> str:
        """提取测试部分"""
        for keyword in keywords:
            pattern = rf'(?:#|//).*?{keyword}.*?\n(.*?)(?=\n(?:#|//)|\Z)'
            match = re.search(pattern, content, re.IGNORECASE | re.DOTALL)
            if match:
                return match.group(1).strip()
        return "// 测试代码待完善"

    def _extract_doc_section(self, content: str, keywords: List[str]) -> str:
        """提取文档部分"""
        for keyword in keywords:
            pattern = rf'#.*?{keyword}.*?\n(.*?)(?=\n#|\Z)'
            match = re.search(pattern, content, re.IGNORECASE | re.DOTALL)
            if match:
                return match.group(1).strip()
        return ""

class CodeExtractor:
    """代码提取器"""

    def extract_code(self, content: str) -> str:
        """从响应中提取代码"""
        # 尝试多种代码块格式
        patterns = [
            r'```[\w]*\n(.*?)\n```',  # 标准代码块
            r'```[\w]*\n(.*?)(?=```|\Z)',  # 未闭合的代码块
            r'<!DOCTYPE html>.*</html>',  # HTML文件
            r'<html.*</html>',  # HTML片段
            r'(?:class|def|function|import|export|public).*?(?=\n\n|\Z)',  # 代码片段
        ]

        for pattern in patterns:
            match = re.search(pattern, content, re.DOTALL | re.IGNORECASE)
            if match:
                return match.group(1).strip()

        # 如果没有找到代码块，尝试提取主要内容
        lines = content.split('\n')
        code_lines = []
        in_code = False

        for line in lines:
            if any(keyword in line for keyword in ['<!DOCTYPE', '<html', '<head>', '<body>', 'function', 'class ', 'def ', 'import ', 'public class']):
                in_code = True
            if in_code:
                code_lines.append(line)
            if line.strip() == '</html>' and in_code:
                break

        return '\n'.join(code_lines) if code_lines else content

    def detect_file_type(self, content: str) -> str:
        """检测文件类型"""
        content_lower = content.lower()

        if '<!doctype html' in content_lower or '<html' in content_lower:
            return '.html'
        elif 'public class ' in content_lower or 'import java' in content_lower:
            return '.java'
        elif 'using System' in content_lower or 'namespace ' in content_lower:
            return '.cs'
        elif 'def ' in content_lower and 'import ' in content_lower:
            return '.py'
        elif 'function ' in content_lower or 'const ' in content_lower or 'let ' in content_lower:
            return '.js'
        elif '#include' in content_lower or 'int main(' in content_lower:
            return '.cpp'
        elif 'create table' in content_lower or 'select ' in content_lower:
            return '.sql'
        else:
            return '.txt'

    def detect_language(self, content: str) -> str:
        """检测编程语言"""
        file_type = self.detect_file_type(content)
        language_mapping = {
            '.html': 'html',
            '.css': 'css',
            '.js': 'javascript',
            '.py': 'python',
            '.java': 'java',
            '.cpp': 'cpp',
            '.cs': 'csharp',
            '.sql': 'sql',
            '.php': 'php',
            '.rb': 'ruby',
            '.go': 'go',
            '.rs': 'rust',
        }

        return language_mapping.get(file_type, 'text')