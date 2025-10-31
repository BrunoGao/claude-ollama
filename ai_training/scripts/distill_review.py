#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LJWX Stock AI 平台 - Claude审查经验蒸馏脚本
将Claude审查结果转换为训练样本

用法:
    python distill_review.py
    python distill_review.py --reviews-dir 03_reviews
"""

import json
import glob
import re
import os
import argparse
from typing import List, Dict, Any, Tuple
from pathlib import Path


class ReviewDistiller:
    def __init__(self, reviews_dir: str = "ai_training/03_reviews", output_dir: str = "ai_training/06_datasets"):
        self.reviews_dir = Path(reviews_dir)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # 审查结果模式匹配
        self.patterns = {
            "issues": [
                r"问题[:：]\s*(.+)",
                r"错误[:：]\s*(.+)",
                r"缺陷[:：]\s*(.+)",
                r"bug[:：]\s*(.+)",
                r"改进点[:：]\s*(.+)",
                r"不足[:：]\s*(.+)"
            ],
            "suggestions": [
                r"建议[:：]\s*(.+)",
                r"修复[:：]\s*(.+)",
                r"优化[:：]\s*(.+)",
                r"解决方案[:：]\s*(.+)",
                r"改进方案[:：]\s*(.+)",
                r"正确做法[:：]\s*(.+)"
            ],
            "principles": [
                r"原则[:：]\s*(.+)",
                r"规范[:：]\s*(.+)",
                r"标准[:：]\s*(.+)",
                r"要求[:：]\s*(.+)"
            ]
        }

    def extract_review_content(self, review_text: str) -> Dict[str, List[str]]:
        """从审查文本中提取结构化内容"""
        content = {
            "issues": [],
            "suggestions": [],
            "principles": [],
            "raw_text": review_text
        }

        # 按行处理文本
        lines = review_text.split('\n')
        current_section = None

        for line in lines:
            line = line.strip()
            if not line:
                continue

            # 检查是否是章节标题
            if any(keyword in line for keyword in ["问题", "错误", "缺陷", "不足", "改进点"]):
                current_section = "issues"
                continue
            elif any(keyword in line for keyword in ["建议", "修复", "优化", "方案", "做法"]):
                current_section = "suggestions"
                continue
            elif any(keyword in line for keyword in ["原则", "规范", "标准", "要求"]):
                current_section = "principles"
                continue

            # 使用正则表达式提取内容
            for category, patterns in self.patterns.items():
                for pattern in patterns:
                    matches = re.findall(pattern, line, re.IGNORECASE)
                    for match in matches:
                        clean_match = match.strip()
                        if clean_match and clean_match not in content[category]:
                            content[category].append(clean_match)

            # 如果有当前章节，收集内容
            if current_section and line.startswith(('-', '•', '*', '1.', '2.', '3.', '4.', '5.', '6.', '7.', '8.', '9.')):
                clean_line = re.sub(r'^[-•*\d.\s]+', '', line).strip()
                if clean_line and clean_line not in content[current_section]:
                    content[current_section].append(clean_line)

        return content

    def extract_module_name(self, review_file: Path) -> str:
        """从审查文件名提取模块名"""
        filename = review_file.stem
        # 移除后缀
        for suffix in ["_review", "_analysis", "_check"]:
            if filename.endswith(suffix):
                filename = filename[:-len(suffix)]
                break
        return filename

    def load_final_code(self, module_name: str) -> str:
        """加载最终修正版代码"""
        final_file = self.output_dir.parent / "04_final" / f"{module_name}_final.py"
        if not final_file.exists():
            final_file = self.output_dir.parent / "04_final" / f"{module_name}_final.js"
        if not final_file.exists():
            final_file = self.output_dir.parent / "04_final" / f"{module_name}_final.vue"

        if final_file.exists():
            with open(final_file, 'r', encoding='utf-8') as f:
                return f.read()
        return ""

    def create_training_samples(self, review_file: Path) -> List[Dict[str, str]]:
        """从单个审查文件创建训练样本"""
        module_name = self.extract_module_name(review_file)

        try:
            with open(review_file, 'r', encoding='utf-8') as f:
                review_text = f.read()
        except Exception as e:
            print(f"⚠️  无法读取审查文件 {review_file}: {e}")
            return []

        content = self.extract_review_content(review_text)
        final_code = self.load_final_code(module_name)

        samples = []

        # 1. 问题修复样本
        if content["issues"] and content["suggestions"]:
            for i, (issue, suggestion) in enumerate(zip(content["issues"], content["suggestions"])):
                sample = {
                    "instruction": f"修复{module_name}模块中的问题",
                    "input": f"问题描述: {issue}\n模块上下文: 股票数据处理系统",
                    "output": suggestion,
                    "type": "bug_fix",
                    "module": module_name,
                    "source": f"{review_file.name}#{i+1}"
                }
                samples.append(sample)

        # 2. 代码改进样本
        if final_code and content["suggestions"]:
            combined_suggestions = "\n".join(content["suggestions"])
            sample = {
                "instruction": f"改进{module_name}模块代码质量",
                "input": f"改进要求: {combined_suggestions}\n模块类型: 股票数据处理",
                "output": final_code,
                "type": "code_improvement",
                "module": module_name,
                "source": review_file.name
            }
            samples.append(sample)

        # 3. 最佳实践样本
        if content["principles"]:
            for principle in content["principles"]:
                sample = {
                    "instruction": "遵循代码编写最佳实践",
                    "input": f"编程原则: {principle}\n应用场景: 股票AI系统开发",
                    "output": principle,
                    "type": "best_practice",
                    "module": module_name,
                    "source": f"{review_file.name}#principle"
                }
                samples.append(sample)

        # 4. 综合审查样本
        if content["issues"] or content["suggestions"]:
            all_issues = "\n".join([f"• {issue}" for issue in content["issues"]])
            all_suggestions = "\n".join([f"• {suggestion}" for suggestion in content["suggestions"]])

            if all_issues or all_suggestions:
                context = []
                if all_issues:
                    context.append(f"发现的问题:\n{all_issues}")
                if all_suggestions:
                    context.append(f"改进建议:\n{all_suggestions}")

                sample = {
                    "instruction": f"基于Claude审查结果重构{module_name}模块",
                    "input": "\n\n".join(context),
                    "output": final_code if final_code else "参考上述建议进行代码重构",
                    "type": "comprehensive_review",
                    "module": module_name,
                    "source": review_file.name
                }
                samples.append(sample)

        return samples

    def distill_all_reviews(self) -> List[Dict[str, str]]:
        """处理所有审查文件"""
        review_files = list(self.reviews_dir.glob("*.md")) + list(self.reviews_dir.glob("*.txt"))

        if not review_files:
            print(f"⚠️  在目录 {self.reviews_dir} 中未找到审查文件")
            return []

        print(f"🔍 找到 {len(review_files)} 个审查文件")

        all_samples = []
        processed_modules = set()

        for review_file in review_files:
            print(f"📄 处理审查文件: {review_file.name}")
            samples = self.create_training_samples(review_file)
            all_samples.extend(samples)
            processed_modules.add(self.extract_module_name(review_file))
            print(f"   ✅ 生成 {len(samples)} 个训练样本")

        return all_samples

    def save_samples(self, samples: List[Dict[str, str]], filename: str = "review_distill.jsonl"):
        """保存蒸馏样本"""
        output_file = self.output_dir / filename

        with open(output_file, 'w', encoding='utf-8') as f:
            for sample in samples:
                # 移除元数据字段，只保留训练需要的字段
                training_sample = {
                    "instruction": sample["instruction"],
                    "input": sample["input"],
                    "output": sample["output"]
                }
                f.write(json.dumps(training_sample, ensure_ascii=False) + "\n")

        print(f"✅ 蒸馏样本已保存到: {output_file}")

        # 保存详细元数据
        metadata_file = self.output_dir / "review_distill_metadata.json"
        with open(metadata_file, 'w', encoding='utf-8') as f:
            json.dump(samples, f, ensure_ascii=False, indent=2)

        return output_file

    def generate_statistics(self, samples: List[Dict[str, str]]) -> Dict[str, Any]:
        """生成统计信息"""
        stats = {
            "total_samples": len(samples),
            "modules": set(),
            "types": {},
            "avg_input_length": 0,
            "avg_output_length": 0
        }

        total_input_len = 0
        total_output_len = 0

        for sample in samples:
            module = sample.get("module", "unknown")
            sample_type = sample.get("type", "unknown")

            stats["modules"].add(module)

            if sample_type not in stats["types"]:
                stats["types"][sample_type] = 0
            stats["types"][sample_type] += 1

            total_input_len += len(sample["input"])
            total_output_len += len(sample["output"])

        if samples:
            stats["avg_input_length"] = total_input_len // len(samples)
            stats["avg_output_length"] = total_output_len // len(samples)

        stats["modules"] = list(stats["modules"])

        return stats

    def create_training_report(self, samples: List[Dict[str, str]], stats: Dict[str, Any]):
        """创建训练报告"""
        report_file = self.output_dir.parent / "08_evaluation" / "distillation_report.md"
        report_file.parent.mkdir(parents=True, exist_ok=True)

        report_content = f"""# Claude审查经验蒸馏报告

## 统计摘要

- **总样本数**: {stats['total_samples']}
- **涉及模块数**: {len(stats['modules'])}
- **平均输入长度**: {stats['avg_input_length']} 字符
- **平均输出长度**: {stats['avg_output_length']} 字符

## 样本类型分布

"""

        for sample_type, count in stats["types"].items():
            percentage = count / stats['total_samples'] * 100
            report_content += f"- **{sample_type}**: {count} 样本 ({percentage:.1f}%)\n"

        report_content += f"""
## 涉及模块

{chr(10).join([f"- **{module}**" for module in stats['modules']])}

## 数据集文件

- **主数据集**: `ai_training/06_datasets/review_distill.jsonl`
- **元数据**: `ai_training/06_datasets/review_distill_metadata.json`
- **统计信息**: `ai_training/06_datasets/distillation_stats.json`

## 使用建议

1. **单独训练**: 可以使用此数据集单独训练一个"代码审查助手"模型
2. **混合训练**: 与项目主数据集合并，提升模型代码质量意识
3. **权重调整**: 建议给此类样本较高权重，强化最佳实践

## 生成时间

{time.strftime("%Y-%m-%d %H:%M:%S")}
"""

        with open(report_file, 'w', encoding='utf-8') as f:
            f.write(report_content)

        print(f"📋 蒸馏报告已保存到: {report_file}")

        # 保存统计信息
        stats_file = self.output_dir / "distillation_stats.json"
        with open(stats_file, 'w', encoding='utf-8') as f:
            json.dump(stats, f, ensure_ascii=False, indent=2)

    def merge_with_main_dataset(self, review_samples: List[Dict[str, str]], weight_factor: float = 1.5):
        """将审查样本与主数据集合并"""
        main_dataset_file = self.output_dir / "project_dataset.jsonl"
        merged_file = self.output_dir / "merged_dataset.jsonl"

        if not main_dataset_file.exists():
            print("⚠️  主数据集不存在，只保存审查样本")
            return self.save_samples(review_samples, "merged_dataset.jsonl")

        # 读取主数据集
        main_samples = []
        with open(main_dataset_file, 'r', encoding='utf-8') as f:
            for line in f:
                if line.strip():
                    main_samples.append(json.loads(line))

        # 加权合并（审查样本重复指定次数以增加权重）
        weighted_samples = []
        weighted_samples.extend(main_samples)

        # 根据权重因子重复添加审查样本
        repeat_times = int(weight_factor)
        for _ in range(repeat_times):
            weighted_samples.extend(review_samples)

        # 保存合并数据集
        with open(merged_file, 'w', encoding='utf-8') as f:
            for sample in weighted_samples:
                training_sample = {
                    "instruction": sample["instruction"],
                    "input": sample["input"],
                    "output": sample["output"]
                }
                f.write(json.dumps(training_sample, ensure_ascii=False) + "\n")

        print(f"✅ 合并数据集已保存: {merged_file}")
        print(f"   主数据集样本: {len(main_samples)}")
        print(f"   审查样本: {len(review_samples)}")
        print(f"   权重因子: {weight_factor}")
        print(f"   总样本数: {len(weighted_samples)}")


def main():
    import time

    parser = argparse.ArgumentParser(description="蒸馏Claude审查结果")
    parser.add_argument("--reviews-dir", default="ai_training/03_reviews", help="审查文件目录")
    parser.add_argument("--output-dir", default="ai_training/06_datasets", help="输出目录")
    parser.add_argument("--merge", action="store_true", help="与主数据集合并")
    parser.add_argument("--weight", type=float, default=1.5, help="审查样本权重因子")

    args = parser.parse_args()

    print("🚀 开始Claude审查经验蒸馏")
    print(f"📁 审查目录: {args.reviews_dir}")
    print(f"📁 输出目录: {args.output_dir}")

    distiller = ReviewDistiller(args.reviews_dir, args.output_dir)

    # 蒸馏所有审查
    samples = distiller.distill_all_reviews()

    if not samples:
        print("❌ 未生成任何训练样本")
        return

    # 生成统计信息
    stats = distiller.generate_statistics(samples)

    # 保存样本
    distiller.save_samples(samples)

    # 生成报告
    distiller.create_training_report(samples, stats)

    # 可选：与主数据集合并
    if args.merge:
        print(f"\n🔄 合并数据集 (权重因子: {args.weight})")
        distiller.merge_with_main_dataset(samples, args.weight)

    # 输出摘要
    print(f"\n📊 蒸馏完成摘要:")
    print(f"   总样本数: {stats['total_samples']}")
    print(f"   涉及模块: {len(stats['modules'])}")
    print(f"   样本类型: {list(stats['types'].keys())}")
    print(f"   平均长度: {stats['avg_input_length']} / {stats['avg_output_length']}")


if __name__ == "__main__":
    main()