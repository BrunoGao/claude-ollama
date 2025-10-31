#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LJWX Stock AI 平台 - 自动构建训练数据集
从分析蓝图 + 最终代码自动生成训练集

用法:
    python build_dataset.py
    python build_dataset.py --base-dir /path/to/ai_training
"""

import json
import glob
import os
import argparse
from typing import List, Dict, Any
from pathlib import Path


def load_prompt_file(prompt_path: str) -> Dict[str, Any]:
    """加载Claude分析文件"""
    try:
        with open(prompt_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError:
        # 如果不是JSON格式，尝试作为纯文本读取
        with open(prompt_path, "r", encoding="utf-8") as f:
            return {"analysis": f.read()}
    except FileNotFoundError:
        return {}


def load_final_file(final_path: str) -> str:
    """加载最终修正版代码"""
    try:
        with open(final_path, "r", encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return ""


def extract_module_info(file_path: str) -> Dict[str, str]:
    """从文件路径提取模块信息"""
    filename = os.path.basename(file_path)
    parts = filename.replace("_final.", ".").split("_")

    if len(parts) >= 2:
        module = parts[0]
        ext = parts[1] if len(parts) > 1 else ""
    else:
        module = parts[0].split(".")[0]
        ext = file_path.split(".")[-1] if "." in file_path else ""

    return {
        "module": module,
        "extension": ext,
        "type": "code" if ext in ["py", "js", "ts", "vue", "jsx", "tsx"] else "config"
    }


def format_instruction(module_info: Dict[str, str], prompt_data: Dict[str, Any]) -> str:
    """格式化指令"""
    module = module_info["module"]
    module_type = module_info["type"]

    if module_type == "code":
        return f"完善模块 {module}"
    else:
        return f"配置模块 {module}"


def extract_context_from_prompt(prompt_data: Dict[str, Any]) -> str:
    """从分析中提取上下文"""
    context_parts = []

    # 提取不同类型的分析内容
    for key in ["analysis", "requirements", "description", "task"]:
        if key in prompt_data and prompt_data[key]:
            context_parts.append(str(prompt_data[key]))

    return "\n".join(context_parts).strip()


def generate_training_samples(base_dir: str) -> List[Dict[str, str]]:
    """生成训练样本"""
    base_path = Path(base_dir)

    # 查找所有最终文件
    final_files = list(base_path.glob("04_final/*_final.*"))

    samples = []

    for final_file in final_files:
        module_info = extract_module_info(str(final_file))
        module = module_info["module"]

        # 查找对应的prompt文件
        prompt_files = [
            base_path / f"01_prompts/analyze_{module}.json",
            base_path / f"01_prompts/analyze_{module}.txt",
            base_path / f"01_prompts/{module}_analysis.json"
        ]

        prompt_data = {}
        for prompt_file in prompt_files:
            if prompt_file.exists():
                prompt_data = load_prompt_file(str(prompt_file))
                break

        if not prompt_data:
            print(f"⚠️  警告: 未找到模块 {module} 的分析文件")
            continue

        # 读取最终代码
        final_code = load_final_file(str(final_file))
        if not final_code.strip():
            print(f"⚠️  警告: 模块 {module} 的最终文件为空")
            continue

        # 构建训练样本
        instruction = format_instruction(module_info, prompt_data)
        context = extract_context_from_prompt(prompt_data)

        sample = {
            "instruction": instruction,
            "input": context,
            "output": final_code,
            "module": module,
            "type": module_info["type"],
            "source_file": str(final_file)
        }

        samples.append(sample)
        print(f"✅ 已处理模块: {module}")

    return samples


def save_dataset(samples: List[Dict[str, str]], output_path: str, format_type: str = "jsonl"):
    """保存数据集"""
    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    if format_type == "jsonl":
        with open(output_path, "w", encoding="utf-8") as f:
            for sample in samples:
                # 移除元数据，只保留训练需要的字段
                training_sample = {
                    "instruction": sample["instruction"],
                    "input": sample["input"],
                    "output": sample["output"]
                }
                f.write(json.dumps(training_sample, ensure_ascii=False) + "\n")

    elif format_type == "json":
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(samples, f, ensure_ascii=False, indent=2)

    print(f"✅ 数据集已保存到: {output_path}")


def generate_statistics(samples: List[Dict[str, str]]) -> Dict[str, Any]:
    """生成数据集统计信息"""
    stats = {
        "total_samples": len(samples),
        "modules": {},
        "types": {},
        "avg_output_length": 0
    }

    total_length = 0

    for sample in samples:
        module = sample["module"]
        sample_type = sample["type"]
        output_length = len(sample["output"])

        # 模块统计
        if module not in stats["modules"]:
            stats["modules"][module] = {"count": 0, "total_length": 0}
        stats["modules"][module]["count"] += 1
        stats["modules"][module]["total_length"] += output_length

        # 类型统计
        if sample_type not in stats["types"]:
            stats["types"][sample_type] = 0
        stats["types"][sample_type] += 1

        total_length += output_length

    if samples:
        stats["avg_output_length"] = total_length // len(samples)

    return stats


def main():
    parser = argparse.ArgumentParser(description="构建训练数据集")
    parser.add_argument("--base-dir", default="ai_training", help="AI训练根目录")
    parser.add_argument("--output-dir", default="06_datasets", help="输出目录")
    parser.add_argument("--format", choices=["jsonl", "json"], default="jsonl", help="输出格式")

    args = parser.parse_args()

    base_dir = args.base_dir
    output_dir = os.path.join(base_dir, args.output_dir)
    output_path = os.path.join(output_dir, "project_dataset.jsonl")

    print("🚀 开始构建训练数据集")
    print(f"📁 基础目录: {base_dir}")
    print(f"📄 输出格式: {args.format}")
    print("")

    # 生成训练样本
    samples = generate_training_samples(base_dir)

    if not samples:
        print("❌ 未找到任何训练样本，请检查目录结构和文件")
        return

    # 保存数据集
    save_dataset(samples, output_path, args.format)

    # 生成统计信息
    stats = generate_statistics(samples)

    # 保存统计信息
    stats_path = os.path.join(output_dir, "dataset_stats.json")
    os.makedirs(output_dir, exist_ok=True)
    with open(stats_path, "w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=2)

    # 输出统计摘要
    print("")
    print("📊 数据集统计:")
    print(f"   总样本数: {stats['total_samples']}")
    print(f"   平均输出长度: {stats['avg_output_length']} 字符")
    print(f"   模块数量: {len(stats['modules'])}")
    print(f"   类型分布: {stats['types']}")
    print("")
    print("📋 模块详情:")
    for module, info in stats["modules"].items():
        avg_len = info["total_length"] // info["count"] if info["count"] > 0 else 0
        print(f"   {module}: {info['count']} 样本, 平均长度: {avg_len}")

    print("")
    print("✅ 数据集构建完成!")
    print(f"📄 主数据集: {output_path}")
    print(f"📈 统计信息: {stats_path}")


if __name__ == "__main__":
    main()