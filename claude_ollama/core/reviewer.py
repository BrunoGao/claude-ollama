"""
Claude-Ollama Fusion Framework - Claude Reviewer（评审层）
负责自动化审查、质量评估、优化建议
"""

import ast
import re
import json
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

from .client import get_client, ChatMessage, ModelProvider
from .executor import GeneratedCode

class Severity(str, Enum):
    CRITICAL = "critical"
    MAJOR = "major"
    MINOR = "minor"
    INFO = "info"

class IssueCategory(str, Enum):
    SYNTAX = "syntax"
    LOGIC = "logic"
    SECURITY = "security"
    PERFORMANCE = "performance"
    STYLE = "style"
    DOCUMENTATION = "documentation"
    TESTING = "testing"
    BEST_PRACTICES = "best_practices"

@dataclass
class ReviewIssue:
    """审查问题"""
    category: IssueCategory
    severity: Severity
    line_number: Optional[int]
    message: str
    suggestion: str
    code_snippet: Optional[str] = None

@dataclass
class QualityScore:
    """质量评分"""
    overall: float  # 0-1
    correctness: float
    maintainability: float
    security: float
    performance: float
    documentation: float
    best_practices: float

@dataclass
class ReviewReport:
    """审查报告"""
    code_info: Dict[str, Any]
    quality_score: QualityScore
    issues: List[ReviewIssue]
    strengths: List[str]
    recommendations: List[str]
    approval_status: str  # "APPROVED", "NEEDS_REVISION", "REJECTED"
    metadata: Dict[str, Any] = field(default_factory=dict)

class ClaudeReviewer:
    """Claude 审查器 - 负责代码审查和质量评估"""

    def __init__(self):
        self.client = get_client()
        self.quality_threshold = 0.85

    def review_code(self, code: GeneratedCode, context: Dict[str, Any]) -> ReviewReport:
        """全面审查代码"""
        # 1. 静态分析
        static_issues = self._static_analysis(code)

        # 2. Claude 审查
        claude_review = self._claude_review(code, context)

        # 3. 综合评分
        quality_score = self._calculate_quality_score(code, static_issues, claude_review)

        # 4. 生成报告
        report = self._generate_review_report(code, context, static_issues, claude_review, quality_score)

        return report

    def _static_analysis(self, code: GeneratedCode) -> List[ReviewIssue]:
        """静态代码分析"""
        issues = []

        # 基础语法检查
        if code.language == "python":
            issues.extend(self._python_static_analysis(code.content))
        elif code.language == "javascript":
            issues.extend(self._javascript_static_analysis(code.content))
        elif code.language == "html":
            issues.extend(self._html_static_analysis(code.content))

        # 通用问题检查
        issues.extend(self._common_static_analysis(code.content))

        return issues

    def _python_static_analysis(self, content: str) -> List[ReviewIssue]:
        """Python 静态分析"""
        issues = []

        try:
            tree = ast.parse(content)
        except SyntaxError as e:
            issues.append(ReviewIssue(
                category=IssueCategory.SYNTAX,
                severity=Severity.CRITICAL,
                line_number=e.lineno,
                message=f"语法错误: {e.msg}",
                suggestion="修复语法错误"
            ))
            return issues

        lines = content.split('\n')

        # 检查常见问题
        for i, node in enumerate(ast.walk(tree)):
            if isinstance(node, ast.FunctionDef):
                # 函数长度检查
                func_end = node.end_lineno if hasattr(node, 'end_lineno') else len(lines)
                if func_end - node.lineno > 50:
                    issues.append(ReviewIssue(
                        category=IssueCategory.BEST_PRACTICES,
                        severity=Severity.MAJOR,
                        line_number=node.lineno,
                        message=f"函数 {node.name} 过长 ({func_end - node.lineno} 行)",
                        suggestion="考虑将大函数拆分为更小的函数"
                    ))

                # 函数参数检查
                if len(node.args.args) > 5:
                    issues.append(ReviewIssue(
                        category=IssueCategory.BEST_PRACTICES,
                        severity=Severity.MINOR,
                        line_number=node.lineno,
                        message=f"函数 {node.name} 参数过多 ({len(node.args.args)} 个)",
                        suggestion="考虑使用对象或配置字典来减少参数数量"
                    ))

        # 检查安全问题
        security_patterns = [
            (r'eval\s*\(', "使用 eval() 存在安全风险"),
            (r'exec\s*\(', "使用 exec() 存在安全风险"),
            (r'shell=True', "shell=True 存在命令注入风险"),
            (r'pickle\.loads?', "pickle 反序列化存在安全风险"),
        ]

        for i, line in enumerate(lines, 1):
            for pattern, message in security_patterns:
                if re.search(pattern, line):
                    issues.append(ReviewIssue(
                        category=IssueCategory.SECURITY,
                        severity=Severity.MAJOR,
                        line_number=i,
                        message=message,
                        suggestion="使用更安全的替代方案",
                        code_snippet=line.strip()
                    ))

        return issues

    def _javascript_static_analysis(self, content: str) -> List[ReviewIssue]:
        """JavaScript 静态分析"""
        issues = []
        lines = content.split('\n')

        # 检查常见问题
        for i, line in enumerate(lines, 1):
            # 安全问题
            if 'eval(' in line:
                issues.append(ReviewIssue(
                    category=IssueCategory.SECURITY,
                    severity=Severity.MAJOR,
                    line_number=i,
                    message="使用 eval() 存在安全风险",
                    suggestion="避免使用 eval()，使用更安全的替代方案"
                ))

            # 性能问题
            if 'document.getElementById' in line and '.appendChild' in line:
                issues.append(ReviewIssue(
                    category=IssueCategory.PERFORMANCE,
                    severity=Severity.MINOR,
                    line_number=i,
                    message="频繁的 DOM 操作可能影响性能",
                    suggestion="考虑使用文档片段或批量更新 DOM"
                ))

            # 现代语法建议
            if 'var ' in line and not line.strip().startswith('//'):
                issues.append(ReviewIssue(
                    category=IssueCategory.BEST_PRACTICES,
                    severity=Severity.MINOR,
                    line_number=i,
                    message="建议使用 let 或 const 替代 var",
                    suggestion="使用 let (可重新赋值) 或 const (不可重新赋值)"
                ))

        return issues

    def _html_static_analysis(self, content: str) -> List[ReviewIssue]:
        """HTML 静态分析"""
        issues = []
        lines = content.split('\n')

        # 检查基础结构
        if not re.search(r'<!DOCTYPE html>', content, re.IGNORECASE):
            issues.append(ReviewIssue(
                category=IssueCategory.SYNTAX,
                severity=Severity.MAJOR,
                line_number=1,
                message="缺少 DOCTYPE 声明",
                suggestion="添加 <!DOCTYPE html>"
            ))

        if not re.search(r'<meta charset=', content):
            issues.append(ReviewIssue(
                category=IssueCategory.BEST_PRACTICES,
                severity=Severity.MINOR,
                line_number=None,
                message="缺少字符编码声明",
                suggestion="在 <head> 中添加 <meta charset=\"UTF-8\">"
            ))

        if not re.search(r'<meta name="viewport"', content):
            issues.append(ReviewIssue(
                category=IssueCategory.BEST_PRACTICES,
                severity=Severity.MINOR,
                line_number=None,
                message="缺少 viewport meta 标签",
                suggestion="添加 <meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\">"
            ))

        # 检查可访问性
        if '<img' in content and 'alt=' not in content:
            issues.append(ReviewIssue(
                category=IssueCategory.BEST_PRACTICES,
                severity=Severity.MINOR,
                line_number=None,
                message="图片缺少 alt 属性",
                suggestion="为所有图片添加 alt 属性以提高可访问性"
            ))

        return issues

    def _common_static_analysis(self, content: str) -> List[ReviewIssue]:
        """通用静态分析"""
        issues = []
        lines = content.split('\n')

        # 检查TODO/FIXME注释
        for i, line in enumerate(lines, 1):
            if re.search(r'\b(TODO|FIXME|HACK|XXX)\b', line, re.IGNORECASE):
                issues.append(ReviewIssue(
                    category=IssueCategory.BEST_PRACTICES,
                    severity=Severity.MINOR,
                    line_number=i,
                    message="代码中包含待办事项标记",
                    suggestion="完成相应的实现或移除标记",
                    code_snippet=line.strip()
                ))

        # 检查调试代码
        debug_patterns = [
            r'console\.log',
            r'print\s*\(',
            r'debugger',
            r'alert\s*\('
        ]

        for i, line in enumerate(lines, 1):
            for pattern in debug_patterns:
                if re.search(pattern, line) and not line.strip().startswith('//'):
                    issues.append(ReviewIssue(
                        category=IssueCategory.BEST_PRACTICES,
                        severity=Severity.MINOR,
                        line_number=i,
                        message="代码中包含调试输出",
                        suggestion="移除或替换为适当的日志记录",
                        code_snippet=line.strip()
                    ))

        return issues

    def _claude_review(self, code: GeneratedCode, context: Dict[str, Any]) -> Dict[str, Any]:
        """Claude 审查"""
        requirement = context.get('requirement', {})
        plan = context.get('technical_plan', {})

        prompt = f"""
你是一个资深代码审查专家。请对以下代码进行全面审查：

代码信息:
- 文件名: {code.file_name}
- 语言: {code.language}
- 大小: {code.size_bytes} 字节 ({code.lines_count} 行)

代码内容:
```{code.language}
{code.content}
```

需求信息:
- 标题: {requirement.get('title', '')}
- 描述: {requirement.get('description', '')}
- 验收标准: {requirement.get('acceptance_criteria', [])}

技术方案:
- 架构: {plan.get('architecture', '')}
- 技术栈: {plan.get('technology_stack', [])}

请从以下维度进行审查：
1. 功能正确性 - 是否满足需求
2. 代码质量 - 结构、可读性、维护性
3. 安全性 - 是否有安全漏洞
4. 性能 - 是否有性能问题
5. 最佳实践 - 是否遵循编码规范
6. 文档 - 注释和说明是否充分

请输出JSON格式的审查结果：
{{
    "overall_assessment": "代码整体评价",
    "correctness_score": 0.0-1.0,
    "quality_score": 0.0-1.0,
    "security_score": 0.0-1.0,
    "performance_score": 0.0-1.0,
    "best_practices_score": 0.0-1.0,
    "documentation_score": 0.0-1.0,
    "strengths": ["优点1", "优点2"],
    "issues": [
        {{
            "category": "syntax|logic|security|performance|style|documentation|best_practices",
            "severity": "critical|major|minor|info",
            "line_number": 数字或null,
            "message": "问题描述",
            "suggestion": "改进建议"
        }}
    ],
    "recommendations": ["改进建议1", "改进建议2"],
    "approval_status": "APPROVED|NEEDS_REVISION|REJECTED"
}}

注意：
- 分数范围: 0.0-1.0
- approval_status 标准:
  * APPROVED: 总分 >= 0.85 且无 critical 问题
  * NEEDS_REVISION: 总分 >= 0.7 或存在 major 问题
  * REJECTED: 总分 < 0.7 或存在 critical 问题
"""

        messages = [
            ChatMessage(role="system", content="你是一个资深代码审查专家，擅长多维度代码质量评估。"),
            ChatMessage(role="user", content=prompt)
        ]

        try:
            response = self.client.chat(messages, provider=ModelProvider.CLAUDE)

            # 提取JSON结果
            import re
            json_match = re.search(r'\{.*\}', response.content, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())

        except Exception as e:
            print(f"Claude 审查失败: {e}")

        # 降级返回基础审查结果
        return {
            "overall_assessment": "基础审查完成",
            "correctness_score": 0.7,
            "quality_score": 0.7,
            "security_score": 0.8,
            "performance_score": 0.7,
            "best_practices_score": 0.7,
            "documentation_score": 0.6,
            "strengths": ["代码结构清晰"],
            "issues": [],
            "recommendations": ["添加更多注释", "完善错误处理"],
            "approval_status": "NEEDS_REVISION"
        }

    def _calculate_quality_score(self, code: GeneratedCode,
                               static_issues: List[ReviewIssue],
                               claude_review: Dict[str, Any]) -> QualityScore:
        """计算质量评分"""
        # 结合静态分析和Claude审查的结果
        static_penalty = 0
        for issue in static_issues:
            severity_weights = {
                Severity.CRITICAL: 0.2,
                Severity.MAJOR: 0.1,
                Severity.MINOR: 0.05,
                Severity.INFO: 0.02
            }
            static_penalty += severity_weights.get(issue.severity, 0.05)

        # 限制静态分析扣分
        static_penalty = min(static_penalty, 0.3)

        # Claude审查分数
        claude_scores = {
            'correctness': claude_review.get('correctness_score', 0.7),
            'maintainability': claude_review.get('quality_score', 0.7),
            'security': claude_review.get('security_score', 0.8),
            'performance': claude_review.get('performance_score', 0.7),
            'documentation': claude_review.get('documentation_score', 0.6),
            'best_practices': claude_review.get('best_practices_score', 0.7)
        }

        # 调整分数
        adjusted_scores = {}
        for key, score in claude_scores.items():
            adjusted_scores[key] = max(0, score - static_penalty)

        # 计算总分
        overall = sum(adjusted_scores.values()) / len(adjusted_scores)

        return QualityScore(
            overall=overall,
            correctness=adjusted_scores['correctness'],
            maintainability=adjusted_scores['maintainability'],
            security=adjusted_scores['security'],
            performance=adjusted_scores['performance'],
            documentation=adjusted_scores['documentation'],
            best_practices=adjusted_scores['best_practices']
        )

    def _generate_review_report(self, code: GeneratedCode,
                              context: Dict[str, Any],
                              static_issues: List[ReviewIssue],
                              claude_review: Dict[str, Any],
                              quality_score: QualityScore) -> ReviewReport:
        """生成审查报告"""
        # 合并问题
        all_issues = static_issues.copy()
        for issue_data in claude_review.get('issues', []):
            issue = ReviewIssue(
                category=IssueCategory(issue_data['category']),
                severity=Severity(issue_data['severity']),
                line_number=issue_data.get('line_number'),
                message=issue_data['message'],
                suggestion=issue_data['suggestion']
            )
            all_issues.append(issue)

        # 确定审批状态
        if quality_score.overall >= self.quality_threshold and not any(
            issue.severity == Severity.CRITICAL for issue in all_issues
        ):
            approval_status = "APPROVED"
        elif quality_score.overall >= 0.7:
            approval_status = "NEEDS_REVISION"
        else:
            approval_status = "REJECTED"

        return ReviewReport(
            code_info={
                "file_name": code.file_name,
                "language": code.language,
                "size_bytes": code.size_bytes,
                "lines_count": code.lines_count,
                "generation_metadata": code.metadata
            },
            quality_score=quality_score,
            issues=all_issues,
            strengths=claude_review.get('strengths', []),
            recommendations=claude_review.get('recommendations', []),
            approval_status=approval_status,
            metadata={
                "claude_review": claude_review.get('overall_assessment'),
                "static_issues_count": len(static_issues),
                "claude_issues_count": len(claude_review.get('issues', [])),
                "review_timestamp": str(code.metadata.get('generation_time', ''))
            }
        )

    def generate_improvement_suggestions(self, report: ReviewReport) -> Dict[str, Any]:
        """生成改进建议"""
        critical_issues = [i for i in report.issues if i.severity == Severity.CRITICAL]
        major_issues = [i for i in report.issues if i.severity == Severity.MAJOR]

        if report.approval_status == "APPROVED":
            return {
                "status": "approved",
                "message": "代码质量优秀，无需改进",
                "suggestions": []
            }
        elif report.approval_status == "REJECTED":
            return {
                "status": "rejected",
                "message": "代码质量不符合要求，需要重新生成",
                "suggestions": [
                    "建议重新生成代码，重点关注：",
                    f"- 修复 {len(critical_issues)} 个严重问题",
                    f"- 改进 {len(major_issues)} 个主要问题"
                ]
            }
        else:  # NEEDS_REVISION
            suggestions = []
            for issue in critical_issues + major_issues:
                suggestions.append(f"- {issue.message}: {issue.suggestion}")

            return {
                "status": "needs_revision",
                "message": "代码需要改进后才能使用",
                "suggestions": suggestions,
                "auto_fix_possible": len(critical_issues) == 0
            }