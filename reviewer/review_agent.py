"""
Claude + Ollama Fusion System - Review Agent
Automated code review and validation system for Claude to assess local LLM outputs
"""

import ast
import re
import os
import json
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass
from enum import Enum
import structlog
from datetime import datetime

logger = structlog.get_logger()

class ReviewResult(str, Enum):
    PASS = "pass"
    FAIL = "fail"
    NEEDS_REVISION = "needs_revision"

class IssueType(str, Enum):
    SYNTAX_ERROR = "syntax_error"
    LOGIC_ERROR = "logic_error"
    STYLE_ISSUE = "style_issue"
    SECURITY_ISSUE = "security_issue"
    PERFORMANCE_ISSUE = "performance_issue"
    DOCUMENTATION_MISSING = "documentation_missing"
    TEST_MISSING = "test_missing"
    INCOMPLETE = "incomplete"

@dataclass
class ReviewIssue:
    type: IssueType
    severity: str  # "critical", "major", "minor", "info"
    line_number: Optional[int]
    message: str
    suggestion: Optional[str] = None

@dataclass
class ReviewReport:
    task_id: str
    content: str
    review_result: ReviewResult
    score: float  # 0.0 to 1.0
    issues: List[ReviewIssue]
    strengths: List[str]
    recommendations: List[str]
    execution_time: float
    reviewed_at: datetime

class CodeReviewer:
    """Automated code review system"""

    def __init__(self):
        self.review_patterns = self._load_review_patterns()
        self.security_patterns = self._load_security_patterns()

    def _load_review_patterns(self) -> Dict[str, List[re.Pattern]]:
        """Load code review patterns"""
        return {
            "python_syntax": [
                re.compile(r'^\s*def\s+\w+\s*\([^)]*\)\s*:'),
                re.compile(r'^\s*class\s+\w+\s*(\([^)]*\))?\s*:'),
                re.compile(r'^\s*import\s+\w+'),
                re.compile(r'^\s*from\s+\w+\s+import'),
            ],
            "best_practices": [
                re.compile(r'^\s*#.*TODO|^\\s*#.*FIXME', re.IGNORECASE),
                re.compile(r'print\('),  # Should use logging
                re.compile(r'eval\('),   # Security concern
                re.compile(r'exec\('),   # Security concern
            ],
            "documentation": [
                re.compile(r'""".*?"""', re.DOTALL),  # Docstrings
                re.compile(r"'''.*?'''", re.DOTALL),  # Alternative docstrings
                re.compile(r'^\s*#.*'),  # Comments
            ]
        }

    def _load_security_patterns(self) -> List[re.Pattern]:
        """Load security vulnerability patterns"""
        return [
            re.compile(r'shell=True'),  # Command injection risk
            re.compile(r'pickle\.loads?'),  # Deserialization risk
            re.compile(r'input\(\)'),  # Input validation needed
            re.compile(r'sql.*?\+.*?%'),  # SQL injection risk
            re.compile(r'subprocess\.call'),  # Command execution
        ]

    def review_code(self, task_id: str, content: str, language: str = "python") -> ReviewReport:
        """
        Perform comprehensive code review
        """
        start_time = datetime.now()
        logger.info("Starting code review", task_id=task_id, language=language)

        issues = []
        strengths = []
        recommendations = []

        # Basic syntax validation
        syntax_issues = self._check_syntax(content, language)
        issues.extend(syntax_issues)

        # Security analysis
        security_issues = self._check_security(content)
        issues.extend(security_issues)

        # Code quality analysis
        quality_issues = self._check_code_quality(content, language)
        issues.extend(quality_issues)

        # Documentation analysis
        doc_issues = self._check_documentation(content, language)
        issues.extend(doc_issues)

        # Test coverage analysis
        test_issues = self._check_test_coverage(content, language)
        issues.extend(test_issues)

        # Identify strengths
        strengths = self._identify_strengths(content, language)

        # Generate recommendations
        recommendations = self._generate_recommendations(issues, content)

        # Calculate overall score and result
        score = self._calculate_score(issues, strengths, len(content))
        review_result = self._determine_result(score, issues)

        execution_time = (datetime.now() - start_time).total_seconds()

        report = ReviewReport(
            task_id=task_id,
            content=content,
            review_result=review_result,
            score=score,
            issues=issues,
            strengths=strengths,
            recommendations=recommendations,
            execution_time=execution_time,
            reviewed_at=datetime.now()
        )

        logger.info("Code review completed",
                   task_id=task_id,
                   result=review_result,
                   score=score,
                   issues_count=len(issues))

        return report

    def _check_syntax(self, content: str, language: str) -> List[ReviewIssue]:
        """Check for syntax errors"""
        issues = []

        if language == "python":
            try:
                ast.parse(content)
                issues.append(ReviewIssue(
                    type=IssueType.SYNTAX_ERROR,
                    severity="info",
                    line_number=None,
                    message="Syntax is valid",
                    suggestion=None
                ))
            except SyntaxError as e:
                issues.append(ReviewIssue(
                    type=IssueType.SYNTAX_ERROR,
                    severity="critical",
                    line_number=e.lineno,
                    message=f"Syntax error: {e.msg}",
                    suggestion="Fix the syntax error before proceeding"
                ))

        return issues

    def _check_security(self, content: str) -> List[ReviewIssue]:
        """Check for security vulnerabilities"""
        issues = []
        lines = content.split('\n')

        for pattern in self.security_patterns:
            for match in pattern.finditer(content):
                line_num = content[:match.start()].count('\n') + 1
                issues.append(ReviewIssue(
                    type=IssueType.SECURITY_ISSUE,
                    severity="major",
                    line_number=line_num,
                    message=f"Potential security vulnerability: {match.group()}",
                    suggestion="Review this code for security risks and consider safer alternatives"
                ))

        return issues

    def _check_code_quality(self, content: str, language: str) -> List[ReviewIssue]:
        """Check code quality and best practices"""
        issues = []
        lines = content.split('\n')

        # Check for TODO/FIXME comments
        todo_pattern = re.compile(r'^\s*#\s*(TODO|FIXME|HACK)', re.IGNORECASE)
        for i, line in enumerate(lines, 1):
            if todo_pattern.match(line):
                issues.append(ReviewIssue(
                    type=IssueType.STYLE_ISSUE,
                    severity="minor",
                    line_number=i,
                    message="Temporary comment found (TODO/FIXME)",
                    suggestion="Address the noted issue or remove the comment"
                ))

        # Check for print statements (should use logging)
        if language == "python":
            print_pattern = re.compile(r'print\s*\(')
            for i, line in enumerate(lines, 1):
                if print_pattern.search(line) and not line.strip().startswith('#'):
                    issues.append(ReviewIssue(
                        type=IssueType.STYLE_ISSUE,
                        severity="minor",
                        line_number=i,
                        message="Use of print statement detected",
                        suggestion="Consider using logging instead of print for production code"
                    ))

        # Check function complexity (basic heuristic)
        if language == "python":
            functions = self._extract_functions(content)
            for func_name, func_lines in functions.items():
                if len(func_lines) > 50:  # Too many lines
                    issues.append(ReviewIssue(
                        type=IssueType.PERFORMANCE_ISSUE,
                        severity="major",
                        line_number=func_lines[0] if func_lines else None,
                        message=f"Function '{func_name}' is too long ({len(func_lines)} lines)",
                        suggestion="Consider breaking this function into smaller, more focused functions"
                    ))

        return issues

    def _check_documentation(self, content: str, language: str) -> List[ReviewIssue]:
        """Check documentation coverage"""
        issues = []

        if language == "python":
            # Check for docstrings in functions and classes
            functions = self._extract_functions(content)
            classes = self._extract_classes(content)

            # Check function documentation
            for func_name, func_lines in functions.items():
                has_docstring = False
                if func_lines:
                    # Look for docstring in first few lines of function
                    for line in func_lines[:min(3, len(func_lines))]:
                        if '"""' in line or "'''" in line:
                            has_docstring = True
                            break

                if not has_docstring:
                    issues.append(ReviewIssue(
                        type=IssueType.DOCUMENTATION_MISSING,
                        severity="minor",
                        line_number=func_lines[0] if func_lines else None,
                        message=f"Function '{func_name}' lacks documentation",
                        suggestion="Add a docstring explaining the function's purpose, parameters, and return value"
                    ))

            # Check class documentation
            for class_name, class_lines in classes.items():
                has_docstring = False
                if class_lines:
                    for line in class_lines[:min(3, len(class_lines))]:
                        if '"""' in line or "'''" in line:
                            has_docstring = True
                            break

                if not has_docstring:
                    issues.append(ReviewIssue(
                        type=IssueType.DOCUMENTATION_MISSING,
                        severity="minor",
                        line_number=class_lines[0] if class_lines else None,
                        message=f"Class '{class_name}' lacks documentation",
                        suggestion="Add a docstring explaining the class's purpose and usage"
                    ))

        return issues

    def _check_test_coverage(self, content: str, language: str) -> List[ReviewIssue]:
        """Check for test coverage indicators"""
        issues = []

        # Look for test patterns
        test_patterns = [
            re.compile(r'def\s+test_\w+'),
            re.compile(r'import\s+unittest|from\s+unittest'),
            re.compile(r'import\s+pytest|from\s+pytest'),
            re.compile(r'class\s+\w*Test\w*'),
        ]

        has_tests = any(pattern.search(content) for pattern in test_patterns)

        # If this is a module with functions but no tests
        if language == "python" and self._has_functions(content) and not has_tests:
            issues.append(ReviewIssue(
                type=IssueType.TEST_MISSING,
                severity="major",
                line_number=None,
                message="No tests found in code",
                suggestion="Consider adding unit tests to verify functionality"
            ))

        return issues

    def _extract_functions(self, content: str) -> Dict[str, List[int]]:
        """Extract functions and their line numbers"""
        functions = {}
        lines = content.split('\n')

        for i, line in enumerate(lines, 1):
            match = re.match(r'^\s*def\s+(\w+)\s*\(', line)
            if match:
                func_name = match.group(1)
                functions[func_name] = [i]  # Store starting line

        return functions

    def _extract_classes(self, content: str) -> Dict[str, List[int]]:
        """Extract classes and their line numbers"""
        classes = {}
        lines = content.split('\n')

        for i, line in enumerate(lines, 1):
            match = re.match(r'^\s*class\s+(\w+)', line)
            if match:
                class_name = match.group(1)
                classes[class_name] = [i]  # Store starting line

        return classes

    def _has_functions(self, content: str) -> bool:
        """Check if content contains functions"""
        return bool(self._extract_functions(content))

    def _identify_strengths(self, content: str, language: str) -> List[str]:
        """Identify code strengths"""
        strengths = []

        # Check for good practices
        if '"""' in content or "'''" in content:
            strengths.append("Good documentation coverage")

        if 'try:' in content and 'except' in content:
            strengths.append("Proper error handling")

        if 'if __name__ == "__main__"' in content:
            strengths.append("Proper module structure")

        # Check for type hints (Python)
        if language == "python":
            if ':' in content and '->' in content:
                strengths.append("Type hints used for better code clarity")

        return strengths

    def _generate_recommendations(self, issues: List[ReviewIssue], content: str) -> List[str]:
        """Generate improvement recommendations"""
        recommendations = []

        critical_issues = [i for i in issues if i.severity == "critical"]
        major_issues = [i for i in issues if i.severity == "major"]

        if critical_issues:
            recommendations.append("Address critical issues immediately before deployment")

        if major_issues:
            recommendations.append("Consider refactoring to address major quality issues")

        # Security recommendations
        security_issues = [i for i in issues if i.type == IssueType.SECURITY_ISSUE]
        if security_issues:
            recommendations.append("Review and address security vulnerabilities")

        # Documentation recommendations
        doc_issues = [i for i in issues if i.type == IssueType.DOCUMENTATION_MISSING]
        if doc_issues:
            recommendations.append("Improve documentation coverage for better maintainability")

        # Test recommendations
        test_issues = [i for i in issues if i.type == IssueType.TEST_MISSING]
        if test_issues:
            recommendations.append("Add comprehensive tests to ensure code reliability")

        return list(set(recommendations))  # Remove duplicates

    def _calculate_score(self, issues: List[ReviewIssue], strengths: List[str], content_length: int) -> float:
        """Calculate overall quality score (0.0 to 1.0)"""
        if not issues:
            return 1.0

        # Weight issues by severity
        severity_weights = {
            "critical": 0.4,
            "major": 0.3,
            "minor": 0.2,
            "info": 0.1
        }

        total_penalty = 0
        for issue in issues:
            weight = severity_weights.get(issue.severity, 0.1)
            total_penalty += weight

        # Normalize by content length (longer code gets more leniency)
        length_factor = min(1.0, 1000 / max(content_length, 100))

        # Calculate penalty score
        penalty_score = (total_penalty * length_factor) / max(len(issues), 1)

        # Bonus for strengths
        strength_bonus = len(strengths) * 0.05

        # Final score
        score = max(0.0, min(1.0, 1.0 - penalty_score + strength_bonus))

        return round(score, 2)

    def _determine_result(self, score: float, issues: List[ReviewIssue]) -> ReviewResult:
        """Determine overall review result"""
        critical_issues = [i for i in issues if i.severity == "critical"]

        if critical_issues:
            return ReviewResult.FAIL

        if score >= 0.8:
            return ReviewResult.PASS
        elif score >= 0.6:
            return ReviewResult.NEEDS_REVISION
        else:
            return ReviewResult.FAIL

# Claude Review Interface
class ClaudeReviewInterface:
    """Interface for Claude to conduct reviews"""

    def __init__(self):
        self.reviewer = CodeReviewer()

    def generate_review_prompt(self, content: str, task_type: str = "code_generation") -> str:
        """Generate a review prompt for Claude"""
        return f"""
You are conducting a thorough review of AI-generated code. Please analyze the following content:

```python
{content}
```

Review Criteria:
1. **Correctness**: Does the code correctly implement the requirements?
2. **Quality**: Is the code well-structured and maintainable?
3. **Security**: Are there any security vulnerabilities?
4. **Performance**: Are there obvious performance issues?
5. **Documentation**: Is the code adequately documented?
6. **Testing**: Are tests included or suggested?

Please provide:
- Overall assessment (PASS/NEEDS_REVISION/FAIL)
- Specific issues found (with line numbers if applicable)
- Suggestions for improvement
- Any security concerns
- Recommendations for testing

Task Type: {task_type}
"""

    def parse_claude_review(self, claude_response: str) -> Dict[str, Any]:
        """Parse Claude's review response"""
        # Extract assessment
        assessment = "NEEDS_REVISION"
        if "PASS" in claude_response.upper():
            assessment = "PASS"
        elif "FAIL" in claude_response.upper():
            assessment = "FAIL"

        return {
            "assessment": assessment,
            "review_text": claude_response,
            "confidence": self._extract_confidence(claude_response),
            "actionable": self._is_actionable(claude_response)
        }

    def _extract_confidence(self, response: str) -> float:
        """Extract confidence level from response"""
        # Simple heuristic based on language
        if "definitely" in response.lower() or "certainly" in response.lower():
            return 0.9
        elif "probably" in response.lower() or "likely" in response.lower():
            return 0.7
        elif "might" in response.lower() or "possibly" in response.lower():
            return 0.5
        else:
            return 0.6

    def _is_actionable(self, response: str) -> bool:
        """Check if review provides actionable feedback"""
        actionable_keywords = ["fix", "change", "add", "remove", "replace", "improve", "update"]
        return any(keyword in response.lower() for keyword in actionable_keywords)

# Example usage
if __name__ == "__main__":
    reviewer = CodeReviewer()
    claude_interface = ClaudeReviewInterface()

    # Example code to review
    sample_code = '''
def calculate_average(numbers):
    total = sum(numbers)
    return total / len(numbers)

def main():
    print("Average calculator")
    nums = [1, 2, 3, 4, 5]
    avg = calculate_average(nums)
    print(f"Average: {avg}")
'''

    # Perform automated review
    report = reviewer.review_code("test_task", sample_code, "python")
    print(f"Review Result: {report.review_result}")
    print(f"Score: {report.score}")
    print(f"Issues: {len(report.issues)}")
    print(f"Strengths: {report.strengths}")

    # Generate Claude review prompt
    claude_prompt = claude_interface.generate_review_prompt(sample_code)
    print(f"\nClaude Review Prompt:\n{claude_prompt}")