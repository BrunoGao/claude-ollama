"""
Claude-Ollama Fusion Engine v2 - Claude Reviewer (评审层)
负责自动化审查、质量评估、生成改进建议
"""

import time
import json
import re
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime

from .contracts import ExecutionResult, ReviewReport, QualityThreshold
from .client import ModelClient, ModelProvider

class ClaudeReviewer:
    """Claude审查器 - 负责代码审查和质量评估"""

    def __init__(self, client: ModelClient):
        self.client = client
        self.review_prompt_template = self._load_review_template()
        self.static_analyzer = StaticCodeAnalyzer()

    def _load_review_template(self) -> str:
        """加载审查Prompt模板"""
        return """
你是一名资深代码审查工程师和质量评估专家。请对以下代码进行全面的质量审查和评估。

## 审查要求

请从以下7个维度评估代码质量（每个维度评分0-1）：

1. **正确性 (correctness)**: 代码逻辑正确，功能实现完整
2. **可维护性 (maintainability)**: 代码结构清晰，易于理解和修改
3. **安全性 (security)**: 包含必要的安全检查和防护
4. **性能 (performance)**: 代码效率高，无明显性能瓶颈
5. **文档完整性 (documentation)**: 注释充分，文档清晰
6. **最佳实践 (best_practices)**: 遵循行业最佳实践和编码规范
7. **可扩展性 (scalability)**: 代码设计考虑未来扩展

## 输出格式要求

请严格按照以下JSON格式输出：

{
  "task_id": "任务ID",
  "quality_score": 0.0-1.0,
  "approval_status": "APPROVED|NEEDS_REVISION|REJECTED",
  "detailed_scores": {
    "correctness": 0.0-1.0,
    "maintainability": 0.0-1.0,
    "security": 0.0-1.0,
    "performance": 0.0-1.0,
    "documentation": 0.0-1.0,
    "best_practices": 0.0-1.0,
    "scalability": 0.0-1.0
  },
  "issues": [
    {
      "category": "syntax|logic|security|performance|style|documentation|testing|best_practices",
      "severity": "critical|major|minor|info",
      "line": 行号或null,
      "message": "问题描述",
      "suggestion": "改进建议",
      "code_snippet": "相关代码片段（可选）"
    }
  ],
  "strengths": [
    "优点1",
    "优点2"
  ],
  "recommendations": [
    "改进建议1",
    "改进建议2"
  ],
  "improvement_prompt": "如果需要改进，提供具体的改进指导prompt",
  "auto_fix_possible": true/false
}

## 审查标准

- **APPROVED**: 总分 >= 0.85 且无critical问题
- **NEEDS_REVISION**: 0.7 <= 总分 < 0.85 或有major问题
- **REJECTED**: 总分 < 0.7 或有critical安全问题

## 待审查代码

**任务信息：**
- 任务ID: {task_id}
- 技术栈: {tech_stack}
- 验收标准: {acceptance_criteria}

**代码内容：**
```{language}
{code_content}
```

**契约要求：**
{implementation_prompt}

请进行全面的代码审查，并严格按照要求的JSON格式输出结果。
"""

    def review_code(self, execution_result: ExecutionResult, contract) -> ReviewReport:
        """全面审查代码"""
        start_time = time.time()

        try:
            # 1. 静态代码分析
            static_issues = self.static_analyzer.analyze(execution_result.code_content, execution_result.language)

            # 2. Claude代码审查
            claude_review = self._claude_review(execution_result, contract)

            # 3. 综合评估
            review_report = self._combine_analysis(execution_result, static_issues, claude_review)

            # 4. 设置审查时间
            review_report.review_time = time.time() - start_time
            review_report.task_id = execution_result.task_id

            return review_report

        except Exception as e:
            # 降级处理：返回基础审查报告
            return self._create_fallback_review(execution_result, str(e), time.time() - start_time)

    def _claude_review(self, execution_result: ExecutionResult, contract) -> Dict[str, Any]:
        """使用Claude进行代码审查"""
        review_prompt = self.review_prompt_template.format(
            task_id=execution_result.task_id,
            tech_stack=", ".join(contract.technical_plan.tech_stack),
            acceptance_criteria="\n".join(f"- {criteria}" for criteria in contract.acceptance_criteria),
            language=execution_result.language,
            code_content=execution_result.code_content,
            implementation_prompt=contract.implementation_prompt
        )

        messages = [
            {
                "role": "system",
                "content": "你是一名资深代码审查工程师，擅长多维度代码质量评估。必须输出有效的JSON格式结果。"
            },
            {
                "role": "user",
                "content": review_prompt
            }
        ]

        response = self.client.chat(
            messages=messages,
            provider=ModelProvider.CLAUDE,
            temperature=0.1,
            max_tokens=4000
        )

        try:
            # 解析Claude返回的JSON
            return self._extract_review_json(response.content)
        except Exception as e:
            print(f"Claude审查结果解析失败: {e}")
            return self._create_default_review(execution_result.task_id)

    def _extract_review_json(self, content: str) -> Dict[str, Any]:
        """从Claude响应中提取审查JSON"""
        # 清理响应内容
        cleaned_content = content.strip()

        # 移除 ```json 和 ``` 标记
        if cleaned_content.startswith("```json"):
            cleaned_content = cleaned_content[7:]
        if cleaned_content.endswith("```"):
            cleaned_content = cleaned_content[:-3]

        cleaned_content = cleaned_content.strip()

        try:
            return json.loads(cleaned_content)
        except json.JSONDecodeError:
            pass

        # 尝试查找JSON对象
        json_match = re.search(r'\{.*\}', cleaned_content, re.DOTALL)
        if json_match:
            try:
                return json.loads(json_match.group())
            except json.JSONDecodeError:
                pass

        raise ValueError("无法从Claude审查响应中提取有效的JSON")

    def _combine_analysis(self, execution_result: ExecutionResult,
                         static_issues: List[Dict], claude_review: Dict) -> ReviewReport:
        """综合静态分析和Claude审查结果"""
        # 从Claude审查结果中提取数据
        quality_score = claude_review.get("quality_score", 0.7)
        approval_status = claude_review.get("approval_status", "NEEDS_REVISION")
        detailed_scores = claude_review.get("detailed_scores", {})
        issues = claude_review.get("issues", [])
        strengths = claude_review.get("strengths", [])
        recommendations = claude_review.get("recommendations", [])
        improvement_prompt = claude_review.get("improvement_prompt", "")
        auto_fix_possible = claude_review.get("auto_fix_possible", False)

        # 添加静态分析发现的问题
        for static_issue in static_issues:
            # 检查是否重复
            if not self._is_duplicate_issue(issues, static_issue):
                issues.append(static_issue)

        # 创建审查报告
        review_report = ReviewReport(
            task_id=execution_result.task_id,
            quality_score=quality_score,
            approval_status=approval_status,
            issues=issues,
            strengths=strengths,
            recommendations=recommendations,
            improvement_prompt=improvement_prompt,
            auto_fix_possible=auto_fix_possible,
            detailed_scores=detailed_scores,
            reviewer="claude-v2"
        )

        return review_report

    def _is_duplicate_issue(self, existing_issues: List[Dict], new_issue: Dict) -> bool:
        """检查是否为重复问题"""
        for issue in existing_issues:
            if (issue.get("message") == new_issue.get("message") and
                issue.get("category") == new_issue.get("category")):
                return True
        return False

    def _create_default_review(self, task_id: str) -> Dict[str, Any]:
        """创建默认审查结果"""
        return {
            "task_id": task_id,
            "quality_score": 0.7,
            "approval_status": "NEEDS_REVISION",
            "detailed_scores": {
                "correctness": 0.7,
                "maintainability": 0.7,
                "security": 0.7,
                "performance": 0.7,
                "documentation": 0.7,
                "best_practices": 0.7,
                "scalability": 0.7
            },
            "issues": [],
            "strengths": ["代码结构基本清晰"],
            "recommendations": ["需要进一步优化和测试"],
            "improvement_prompt": "请优化代码结构和添加更多注释。",
            "auto_fix_possible": True
        }

    def _create_fallback_review(self, execution_result: ExecutionResult,
                               error_message: str, review_time: float) -> ReviewReport:
        """创建降级审查报告"""
        return ReviewReport(
            task_id=execution_result.task_id,
            quality_score=0.5,
            approval_status="REJECTED",
            issues=[{
                "category": "system",
                "severity": "critical",
                "line": None,
                "message": f"审查过程失败: {error_message}",
                "suggestion": "请检查系统配置或手动审查代码"
            }],
            strengths=[],
            recommendations=["修复审查系统后重新审查"],
            improvement_prompt="",
            auto_fix_possible=False,
            reviewer="fallback-system",
            review_time=review_time
        )

    def generate_improvement_suggestions(self, review_report: ReviewReport) -> Dict[str, Any]:
        """生成改进建议"""
        if review_report.approval_status == "APPROVED":
            return {
                "need_improvement": False,
                "message": "代码质量优秀，无需改进",
                "suggestions": []
            }

        suggestions = []
        auto_fix_possible = True

        # 根据问题类型生成建议
        for issue in review_report.issues:
            severity = issue.get("severity", "minor")
            category = issue.get("category", "general")

            if severity == "critical":
                if category in ["security", "logic"]:
                    suggestions.append({
                        "priority": "high",
                        "issue": issue["message"],
                        "suggestion": issue["suggestion"],
                        "auto_fix": False
                    })
                    auto_fix_possible = False
                else:
                    suggestions.append({
                        "priority": "high",
                        "issue": issue["message"],
                        "suggestion": issue["suggestion"],
                        "auto_fix": True
                    })

            elif severity == "major":
                suggestions.append({
                    "priority": "medium",
                    "issue": issue["message"],
                    "suggestion": issue["suggestion"],
                    "auto_fix": True
                })

        return {
            "need_improvement": True,
            "message": f"发现 {len(suggestions)} 个需要改进的问题",
            "suggestions": suggestions,
            "auto_fix_possible": auto_fix_possible and all(s.get("auto_fix", False) for s in suggestions),
            "estimated_effort": self._estimate_improvement_effort(suggestions)
        }

    def _estimate_improvement_effort(self, suggestions: List[Dict]) -> str:
        """估算改进工作量"""
        total_priority = sum(1 if s["priority"] == "high" else 0.5 for s in suggestions)

        if total_priority >= 3:
            return "high"
        elif total_priority >= 1.5:
            return "medium"
        else:
            return "low"

class StaticCodeAnalyzer:
    """静态代码分析器"""

    def __init__(self):
        self.analysis_rules = self._init_analysis_rules()

    def _init_analysis_rules(self) -> Dict[str, List]:
        """初始化分析规则"""
        return {
            "python": [
                (r"print\s*\(", "info", "建议使用logging而不是print"),
                (r"except\s*:", "major", "避免裸except，应指定具体异常类型"),
                (r"eval\s*\(", "critical", "避免使用eval，存在安全风险"),
                (r"exec\s*\(", "critical", "避免使用exec，存在安全风险"),
            ],
            "javascript": [
                (r"var\s+\w+", "info", "建议使用let或const代替var"),
                (r"==\s", "minor", "建议使用===代替==进行严格比较"),
                (r"eval\s*\(", "critical", "避免使用eval，存在安全风险"),
                (r"innerHTML\s*=", "major", "使用innerHTML可能存在XSS风险，建议使用textContent"),
            ],
            "html": [
                (r"<script[^>]*>[^<]*(eval|innerHTML)", "critical", "HTML中的内联脚本存在安全风险"),
                (r"<iframe[^>]*>", "major", "iframe标签可能存在安全风险，确保有适当的安全属性"),
            ]
        }

    def analyze(self, code: str, language: str) -> List[Dict[str, Any]]:
        """执行静态代码分析"""
        issues = []
        rules = self.analysis_rules.get(language.lower(), [])

        for pattern, severity, message in rules:
            matches = re.finditer(pattern, code, re.IGNORECASE | re.MULTILINE)
            for match in matches:
                line_number = code[:match.start()].count('\n') + 1
                issues.append({
                    "category": self._get_category_for_rule(pattern),
                    "severity": severity,
                    "line": line_number,
                    "message": message,
                    "suggestion": self._get_suggestion_for_pattern(pattern, message),
                    "code_snippet": self._extract_code_snippet(code, match.start(), match.end()),
                    "analyzer": "static"
                })

        return issues

    def _get_category_for_rule(self, pattern: str) -> str:
        """根据规则模式确定问题类别"""
        if "eval" in pattern or "exec" in pattern:
            return "security"
        elif "innerHTML" in pattern:
            return "security"
        elif "except" in pattern or "script" in pattern:
            return "best_practices"
        else:
            return "style"

    def _get_suggestion_for_pattern(self, pattern: str, message: str) -> str:
        """根据模式获取具体建议"""
        suggestions = {
            "print": "使用Python的logging模块进行日志记录",
            "var": "使用ES6的let或const声明变量",
            "==": "使用严格相等运算符===",
            "eval": "使用更安全的替代方案，如JSON.parse",
            "innerHTML": "使用textContent或安全的DOM操作方法",
            "except:": "指定具体的异常类型，如except ValueError:"
        }

        for key, suggestion in suggestions.items():
            if key in pattern:
                return suggestion

        return message

    def _extract_code_snippet(self, code: str, start: int, end: int, context: int = 50) -> str:
        """提取代码片段（包含上下文）"""
        snippet_start = max(0, start - context)
        snippet_end = min(len(code), end + context)
        snippet = code[snippet_start:snippet_end].strip()

        # 限制长度
        if len(snippet) > 200:
            snippet = snippet[:200] + "..."

        return snippet