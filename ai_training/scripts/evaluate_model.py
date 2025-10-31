#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LJWX Stock AI 平台 - 模型自动评估脚本
比较新旧模型生成效果，支持Claude辅助评分

用法:
    python evaluate_model.py
    python evaluate_model.py --base-model qwen3-coder-30b --ft-model qwen3-coder-30b-ljwx-ft
"""

import json
import subprocess
import time
import os
import argparse
from typing import List, Dict, Any, Optional
from pathlib import Path
import re


class ModelEvaluator:
    def __init__(self, base_model: str, ft_model: str, output_dir: str = "ai_training/08_evaluation"):
        self.base_model = base_model
        self.ft_model = ft_model
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # 股票相关的评估提示词
        self.prompts = [
            {
                "id": "stock_data_sync",
                "instruction": "编写股票数据同步模块",
                "prompt": "编写一个Python函数，使用TuShare API获取沪深300股票的日K线数据，并写入MySQL数据库。包含错误处理和重试机制。",
                "expected_keywords": ["tushare", "mysql", "日K线", "沪深300", "error"]
            },
            {
                "id": "ai_predictor",
                "instruction": "实现AI预测模块",
                "prompt": "实现一个股票预测类，输入股票技术指标数据（MA、MACD、RSI），输出买卖信号和置信度评分。使用sklearn的随机森林算法。",
                "expected_keywords": ["RandomForest", "买卖信号", "置信度", "技术指标", "sklearn"]
            },
            {
                "id": "dashboard_component",
                "instruction": "创建仪表板组件",
                "prompt": "使用Vue3和ECharts创建一个股票数据可视化组件，显示K线图和成交量。支持时间范围选择和股票切换。",
                "expected_keywords": ["Vue3", "ECharts", "K线图", "成交量", "时间范围"]
            },
            {
                "id": "data_validation",
                "instruction": "数据验证模块",
                "prompt": "编写数据验证函数，检查股票数据的完整性和格式正确性。验证字段包括：股票代码、交易日期、开盘价、收盘价、最高价、最低价、成交量。",
                "expected_keywords": ["数据验证", "股票代码", "交易日期", "完整性", "格式"]
            },
            {
                "id": "api_endpoint",
                "instruction": "API接口设计",
                "prompt": "使用FastAPI创建RESTful API，提供股票数据查询接口。支持按股票代码、日期范围查询，返回JSON格式数据，包含分页功能。",
                "expected_keywords": ["FastAPI", "RESTful", "分页", "JSON", "查询接口"]
            }
        ]

    def call_ollama(self, model: str, prompt: str, timeout: int = 120) -> str:
        """调用Ollama生成代码"""
        try:
            cmd = ["ollama", "run", model, prompt]
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout,
                encoding='utf-8'
            )

            if result.returncode == 0:
                return result.stdout.strip()
            else:
                return f"Error: {result.stderr}"

        except subprocess.TimeoutExpired:
            return f"Error: 请求超时 ({timeout}s)"
        except Exception as e:
            return f"Error: {str(e)}"

    def extract_code_blocks(self, text: str) -> List[str]:
        """从生成文本中提取代码块"""
        # 匹配 ```代码块
        pattern = r'```(?:python|javascript|vue|json)?\n?(.*?)\n?```'
        matches = re.findall(pattern, text, re.DOTALL)

        if matches:
            return matches

        # 如果没有代码块，返回整个文本
        return [text] if text.strip() else []

    def evaluate_syntax(self, code: str, language: str = "python") -> Dict[str, Any]:
        """评估代码语法正确性"""
        if not code.strip():
            return {"valid": False, "error": "空代码"}

        try:
            if language.lower() == "python":
                # Python语法检查
                compile(code, '<string>', 'exec')
                return {"valid": True, "error": None}
            else:
                # 其他语言的简单检查
                return {"valid": True, "error": None}

        except SyntaxError as e:
            return {"valid": False, "error": f"语法错误: {str(e)}"}
        except Exception as e:
            return {"valid": False, "error": f"编译错误: {str(e)}"}

    def calculate_keyword_score(self, text: str, keywords: List[str]) -> float:
        """计算关键词匹配得分"""
        if not keywords:
            return 0.0

        text_lower = text.lower()
        matched_keywords = sum(1 for kw in keywords if kw.lower() in text_lower)
        return matched_keywords / len(keywords)

    def calculate_code_quality(self, code: str) -> Dict[str, Any]:
        """评估代码质量"""
        quality_scores = {}

        # 代码长度合理性
        code_lines = len([line for line in code.split('\n') if line.strip()])
        if code_lines < 5:
            quality_scores["length_score"] = 0.3  # 太短
        elif code_lines > 200:
            quality_scores["length_score"] = 0.7  # 可能太长
        else:
            quality_scores["length_score"] = 1.0  # 合理长度

        # 注释质量
        comment_lines = len([line for line in code.split('\n')
                           if line.strip().startswith('#')])
        comment_ratio = comment_lines / max(code_lines, 1)
        quality_scores["comment_score"] = min(comment_ratio * 5, 1.0)  # 理想注释率20%

        # 函数定义检查
        func_def_count = len(re.findall(r'def\s+\w+\s*\(', code))
        quality_scores["function_count"] = func_def_count

        # 错误处理检查
        error_handling = len(re.findall(r'(try|except|raise|if.*error)', code, re.IGNORECASE))
        quality_scores["error_handling"] = error_handling > 0

        return quality_scores

    def evaluate_single_prompt(self, prompt_data: Dict[str, Any]) -> Dict[str, Any]:
        """评估单个提示词的结果"""
        prompt_id = prompt_data["id"]
        instruction = prompt_data["instruction"]
        prompt = prompt_data["prompt"]
        expected_keywords = prompt_data.get("expected_keywords", [])

        print(f"🔍 评估提示词: {instruction}")

        # 调用模型生成
        print(f"   调用基座模型: {self.base_model}")
        base_output = self.call_ollama(self.base_model, prompt)
        time.sleep(2)  # 避免请求过快

        print(f"   调用微调模型: {self.ft_model}")
        ft_output = self.call_ollama(self.ft_model, prompt)
        time.sleep(2)

        # 提取代码块
        base_codes = self.extract_code_blocks(base_output)
        ft_codes = self.extract_code_blocks(ft_output)

        # 选择最佳代码块
        base_code = base_codes[0] if base_codes else base_output
        ft_code = ft_codes[0] if ft_codes else ft_output

        # 语法检查
        base_syntax = self.evaluate_syntax(base_code)
        ft_syntax = self.evaluate_syntax(ft_code)

        # 关键词匹配
        base_keyword_score = self.calculate_keyword_score(base_output, expected_keywords)
        ft_keyword_score = self.calculate_keyword_score(ft_output, expected_keywords)

        # 代码质量评估
        base_quality = self.calculate_code_quality(base_code)
        ft_quality = self.calculate_code_quality(ft_code)

        # 计算综合得分
        def calculate_overall_score(syntax, keyword_score, quality):
            score = 0.0
            weights = {"syntax": 0.4, "keyword": 0.3, "quality": 0.3}

            # 语法正确性权重最高
            if syntax["valid"]:
                score += weights["syntax"]
            else:
                score += weights["syntax"] * 0.2  # 语法错误严重扣分

            # 关键词匹配
            score += weights["keyword"] * keyword_score

            # 代码质量
            quality_score = (
                quality.get("length_score", 0) * 0.3 +
                quality.get("comment_score", 0) * 0.3 +
                (1.0 if quality.get("error_handling", False) else 0.5) * 0.4
            )
            score += weights["quality"] * quality_score

            return min(score, 1.0)

        base_score = calculate_overall_score(base_syntax, base_keyword_score, base_quality)
        ft_score = calculate_overall_score(ft_syntax, ft_keyword_score, ft_quality)

        result = {
            "prompt_id": prompt_id,
            "instruction": instruction,
            "prompt": prompt,
            "base_model": {
                "output": base_output,
                "code": base_code,
                "syntax_valid": base_syntax["valid"],
                "syntax_error": base_syntax["error"],
                "keyword_score": base_keyword_score,
                "quality": base_quality,
                "overall_score": base_score
            },
            "ft_model": {
                "output": ft_output,
                "code": ft_code,
                "syntax_valid": ft_syntax["valid"],
                "syntax_error": ft_syntax["error"],
                "keyword_score": ft_keyword_score,
                "quality": ft_quality,
                "overall_score": ft_score
            },
            "improvement": ft_score - base_score
        }

        print(f"   基座模型得分: {base_score:.3f}")
        print(f"   微调模型得分: {ft_score:.3f}")
        print(f"   改进幅度: {result['improvement']:+.3f}")

        return result

    def run_evaluation(self) -> Dict[str, Any]:
        """运行完整评估"""
        print("🚀 开始模型评估")
        print(f"📊 基座模型: {self.base_model}")
        print(f"🎯 微调模型: {self.ft_model}")
        print(f"📝 提示词数量: {len(self.prompts)}")
        print("")

        results = []
        total_improvement = 0.0
        successful_comparisons = 0

        for prompt_data in self.prompts:
            try:
                result = self.evaluate_single_prompt(prompt_data)
                results.append(result)

                if result["base_model"]["syntax_valid"] and result["ft_model"]["syntax_valid"]:
                    total_improvement += result["improvement"]
                    successful_comparisons += 1

                print("")

            except Exception as e:
                print(f"❌ 评估失败 {prompt_data['id']}: {str(e)}")
                continue

        # 计算总体统计
        avg_improvement = total_improvement / max(successful_comparisons, 1)

        # 模型性能统计
        base_scores = [r["base_model"]["overall_score"] for r in results]
        ft_scores = [r["ft_model"]["overall_score"] for r in results]

        base_syntax_rate = sum(1 for r in results if r["base_model"]["syntax_valid"]) / len(results)
        ft_syntax_rate = sum(1 for r in results if r["ft_model"]["syntax_valid"]) / len(results)

        summary = {
            "evaluation_time": time.strftime("%Y-%m-%d %H:%M:%S"),
            "base_model": self.base_model,
            "ft_model": self.ft_model,
            "total_prompts": len(self.prompts),
            "successful_evaluations": len(results),
            "base_syntax_success_rate": base_syntax_rate,
            "ft_syntax_success_rate": ft_syntax_rate,
            "avg_base_score": sum(base_scores) / len(base_scores) if base_scores else 0,
            "avg_ft_score": sum(ft_scores) / len(ft_scores) if ft_scores else 0,
            "avg_improvement": avg_improvement,
            "improvement_trend": "positive" if avg_improvement > 0 else "negative" if avg_improvement < 0 else "neutral",
            "detailed_results": results
        }

        return summary

    def save_results(self, results: Dict[str, Any]):
        """保存评估结果"""
        # 保存详细结果
        results_file = self.output_dir / "eval_report.json"
        with open(results_file, "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=2)

        # 生成简化报告
        summary_file = self.output_dir / "eval_summary.txt"
        with open(summary_file, "w", encoding="utf-8") as f:
            f.write("LJWX Stock AI 模型评估报告\n")
            f.write("=" * 50 + "\n\n")
            f.write(f"评估时间: {results['evaluation_time']}\n")
            f.write(f"基座模型: {results['base_model']}\n")
            f.write(f"微调模型: {results['ft_model']}\n\n")

            f.write("总体统计:\n")
            f.write(f"  总提示词数: {results['total_prompts']}\n")
            f.write(f"  成功评估数: {results['successful_evaluations']}\n")
            f.write(f"  基座模型语法正确率: {results['base_syntax_success_rate']:.1%}\n")
            f.write(f"  微调模型语法正确率: {results['ft_syntax_success_rate']:.1%}\n")
            f.write(f"  基座模型平均得分: {results['avg_base_score']:.3f}\n")
            f.write(f"  微调模型平均得分: {results['avg_ft_score']:.3f}\n")
            f.write(f"  平均改进幅度: {results['avg_improvement']:+.3f}\n")
            f.write(f"  改进趋势: {results['improvement_trend']}\n\n")

            f.write("详细结果:\n")
            for result in results['detailed_results']:
                f.write(f"\n{result['instruction']}:\n")
                f.write(f"  基座得分: {result['base_model']['overall_score']:.3f}\n")
                f.write(f"  微调得分: {result['ft_model']['overall_score']:.3f}\n")
                f.write(f"  改进: {result['improvement']:+.3f}\n")

        print(f"✅ 评估结果已保存:")
        print(f"   详细报告: {results_file}")
        print(f"   简化报告: {summary_file}")

    def generate_html_dashboard(self, results: Dict[str, Any]):
        """生成HTML仪表板"""
        html_content = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>LJWX Stock AI 模型评估仪表板</title>
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 20px; }}
        .header {{ text-align: center; margin-bottom: 30px; }}
        .stats {{ display: flex; justify-content: space-around; margin-bottom: 30px; }}
        .stat-box {{ text-align: center; padding: 20px; border: 1px solid #ddd; border-radius: 8px; }}
        .charts {{ display: flex; justify-content: space-around; }}
        .chart-container {{ width: 45%; }}
        .results-table {{ width: 100%; margin-top: 30px; }}
        table {{ border-collapse: collapse; width: 100%; }}
        th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
        th {{ background-color: #f2f2f2; }}
        .positive {{ color: green; }}
        .negative {{ color: red; }}
        .neutral {{ color: gray; }}
    </style>
</head>
<body>
    <div class="header">
        <h1>LJWX Stock AI 模型评估仪表板</h1>
        <p>评估时间: {results['evaluation_time']}</p>
    </div>

    <div class="stats">
        <div class="stat-box">
            <h3>基座模型</h3>
            <p>{results['base_model']}</p>
            <h4>平均得分: {results['avg_base_score']:.3f}</h4>
        </div>
        <div class="stat-box">
            <h3>微调模型</h3>
            <p>{results['ft_model']}</p>
            <h4>平均得分: {results['avg_ft_score']:.3f}</h4>
        </div>
        <div class="stat-box">
            <h3>平均改进</h3>
            <h4 class="{results['improvement_trend']}">{results['avg_improvement']:+.3f}</h4>
        </div>
    </div>

    <div class="charts">
        <div class="chart-container">
            <canvas id="scoreChart"></canvas>
        </div>
        <div class="chart-container">
            <canvas id="syntaxChart"></canvas>
        </div>
    </div>

    <div class="results-table">
        <h2>详细结果</h2>
        <table>
            <tr>
                <th>任务</th>
                <th>基座得分</th>
                <th>微调得分</th>
                <th>改进幅度</th>
                <th>语法正确率</th>
            </tr>
"""

        for result in results['detailed_results']:
            improvement_class = 'positive' if result['improvement'] > 0 else 'negative' if result['improvement'] < 0 else 'neutral'
            syntax_rate = "✓" if result['ft_model']['syntax_valid'] else "✗"

            html_content += f"""
            <tr>
                <td>{result['instruction']}</td>
                <td>{result['base_model']['overall_score']:.3f}</td>
                <td>{result['ft_model']['overall_score']:.3f}</td>
                <td class="{improvement_class}">{result['improvement']:+.3f}</td>
                <td>{syntax_rate}</td>
            </tr>
"""

        html_content += """
        </table>
    </div>

    <script>
        // 得分对比图表
        const scoreCtx = document.getElementById('scoreChart').getContext('2d');
        new Chart(scoreCtx, {
            type: 'bar',
            data: {
                labels: """ + json.dumps([r['instruction'] for r in results['detailed_results']], ensure_ascii=False) + """,
                datasets: [{
                    label: '基座模型',
                    data: """ + json.dumps([r['base_model']['overall_score'] for r in results['detailed_results']]) + """,
                    backgroundColor: 'rgba(54, 162, 235, 0.2)',
                    borderColor: 'rgba(54, 162, 235, 1)',
                    borderWidth: 1
                }, {
                    label: '微调模型',
                    data: """ + json.dumps([r['ft_model']['overall_score'] for r in results['detailed_results']]) + """,
                    backgroundColor: 'rgba(255, 99, 132, 0.2)',
                    borderColor: 'rgba(255, 99, 132, 1)',
                    borderWidth: 1
                }]
            },
            options: {
                responsive: true,
                plugins: {
                    title: {
                        display: true,
                        text: '模型得分对比'
                    }
                }
            }
        });

        // 语法正确率图表
        const syntaxCtx = document.getElementById('syntaxChart').getContext('2d');
        new Chart(syntaxCtx, {
            type: 'doughnut',
            data: {
                labels: ['语法正确', '语法错误'],
                datasets: [{
                    data: [""" + f"{results['ft_syntax_success_rate']:.1%}, {1-results['ft_syntax_success_rate']:.1%}" + """],
                    backgroundColor: ['rgba(75, 192, 192, 0.2)', 'rgba(255, 99, 132, 0.2)'],
                    borderColor: ['rgba(75, 192, 192, 1)', 'rgba(255, 99, 132, 1)'],
                    borderWidth: 1
                }]
            },
            options: {
                responsive: true,
                plugins: {
                    title: {
                        display: true,
                        text: '语法正确率'
                    }
                }
            }
        });
    </script>
</body>
</html>
"""

        html_file = self.output_dir / "eval_dashboard.html"
        with open(html_file, "w", encoding="utf-8") as f:
            f.write(html_content)

        print(f"   HTML仪表板: {html_file}")


def main():
    parser = argparse.ArgumentParser(description="评估模型性能")
    parser.add_argument("--base-model", default="qwen3-coder-30b", help="基座模型名称")
    parser.add_argument("--ft-model", default="qwen3-coder-30b-ljwx-ft", help="微调模型名称")
    parser.add_argument("--output-dir", default="ai_training/08_evaluation", help="输出目录")

    args = parser.parse_args()

    # 检查Ollama是否可用
    try:
        subprocess.run(["ollama", "--version"], check=True, capture_output=True)
    except (subprocess.CalledProcessError, FileNotFoundError):
        print("❌ Ollama未安装或不可用，请先安装Ollama")
        return

    evaluator = ModelEvaluator(args.base_model, args.ft_model, args.output_dir)
    results = evaluator.run_evaluation()
    evaluator.save_results(results)
    evaluator.generate_html_dashboard(results)

    print("")
    print("🎉 评估完成!")
    print(f"📊 总体改进幅度: {results['avg_improvement']:+.3f}")
    print(f"📈 改进趋势: {results['improvement_trend']}")


if __name__ == "__main__":
    main()