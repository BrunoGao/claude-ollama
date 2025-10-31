#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LJWX Stock AI 平台 - 基于git diff的增量训练集构造脚本
自动分析git diff，提取代码变更并构造增量训练样本

用法:
    python build_incremental_dataset.py
    python build_incremental_dataset.py --since-commit HEAD~5 --to-commit HEAD
    python build_incremental_dataset.py --branch feature/stock-prediction
"""

import json
import subprocess
import os
import argparse
import re
from typing import List, Dict, Any, Optional, Tuple
from pathlib import Path
import difflib
from datetime import datetime


class GitDiffAnalyzer:
    def __init__(self, repo_path: str = "."):
        self.repo_path = Path(repo_path).resolve()
        if not (self.repo_path / ".git").exists():
            raise ValueError(f"目录 {repo_path} 不是git仓库")

    def get_changed_files(self, since_commit: str = "HEAD~1", to_commit: str = "HEAD") -> List[str]:
        """获取变更的文件列表"""
        try:
            cmd = ["git", "diff", "--name-only", f"{since_commit}..{to_commit}"]
            result = subprocess.run(
                cmd,
                cwd=self.repo_path,
                capture_output=True,
                text=True,
                encoding='utf-8'
            )

            if result.returncode != 0:
                print(f"⚠️  git diff失败: {result.stderr}")
                return []

            return [f.strip() for f in result.stdout.strip().split('\n') if f.strip()]

        except Exception as e:
            print(f"❌ 获取变更文件失败: {e}")
            return []

    def get_file_diff(self, file_path: str, since_commit: str = "HEAD~1", to_commit: str = "HEAD") -> str:
        """获取单个文件的diff"""
        try:
            cmd = ["git", "diff", f"{since_commit}..{to_commit}", "--", file_path]
            result = subprocess.run(
                cmd,
                cwd=self.repo_path,
                capture_output=True,
                text=True,
                encoding='utf-8'
            )

            if result.returncode != 0:
                print(f"⚠️  获取文件diff失败 {file_path}: {result.stderr}")
                return ""

            return result.stdout

        except Exception as e:
            print(f"❌ 获取文件diff失败 {file_path}: {e}")
            return ""

    def get_commit_info(self, commit_hash: str) -> Dict[str, Any]:
        """获取commit信息"""
        try:
            cmd = ["git", "show", "--format=%H|%an|%ad|%s", "--no-patch", commit_hash]
            result = subprocess.run(
                cmd,
                cwd=self.repo_path,
                capture_output=True,
                text=True,
                encoding='utf-8'
            )

            if result.returncode != 0:
                return {}

            parts = result.stdout.strip().split('|')
            if len(parts) >= 4:
                return {
                    "hash": parts[0],
                    "author": parts[1],
                    "date": parts[2],
                    "message": parts[3]
                }

            return {}

        except Exception as e:
            print(f"❌ 获取commit信息失败: {e}")
            return {}

    def parse_diff_hunks(self, diff_text: str) -> List[Dict[str, Any]]:
        """解析diff hunks"""
        hunks = []
        current_hunk = None

        for line in diff_text.split('\n'):
            # 文件头
            if line.startswith('diff --git'):
                if current_hunk:
                    hunks.append(current_hunk)
                current_hunk = {
                    "file_path": "",
                    "old_file": "",
                    "new_file": "",
                    "changes": []
                }

            # 文件信息
            elif line.startswith('---'):
                if current_hunk:
                    current_hunk["old_file"] = line[4:]
            elif line.startswith('+++'):
                if current_hunk:
                    current_hunk["new_file"] = line[4:]

            # hunk头
            elif line.startswith('@@'):
                if current_hunk:
                    hunk_info = {
                        "type": "hunk_header",
                        "content": line
                    }
                    current_hunk["changes"].append(hunk_info)

            # 变更内容
            elif line.startswith(('+', '-', ' ')) and current_hunk:
                change_type = "added" if line.startswith('+') else "removed" if line.startswith('-') else "context"
                change_info = {
                    "type": change_type,
                    "content": line[1:],  # 移除+/-/空格
                    "line_prefix": line[0]
                }
                current_hunk["changes"].append(change_info)

        if current_hunk:
            hunks.append(current_hunk)

        return hunks

    def extract_code_changes(self, diff_text: str) -> Tuple[str, str]:
        """从diff中提取添加和删除的代码"""
        added_lines = []
        removed_lines = []

        for line in diff_text.split('\n'):
            if line.startswith('+') and not line.startswith('+++'):
                added_lines.append(line[1:])
            elif line.startswith('-') and not line.startswith('---'):
                removed_lines.append(line[1:])

        return '\n'.join(added_lines), '\n'.join(removed_lines)


class IncrementalDatasetBuilder:
    def __init__(self, repo_path: str = ".", output_dir: str = "ai_training/06_datasets"):
        self.analyzer = GitDiffAnalyzer(repo_path)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # 文件类型到任务类型的映射
        self.file_type_mapping = {
            ".py": "Python代码",
            ".js": "JavaScript代码",
            ".ts": "TypeScript代码",
            ".vue": "Vue组件",
            ".jsx": "React组件",
            ".tsx": "React组件",
            ".sql": "SQL脚本",
            ".sh": "Shell脚本",
            ".json": "配置文件",
            ".yaml": "配置文件",
            ".yml": "配置文件",
            ".md": "文档"
        }

    def infer_task_type(self, file_path: str, diff_text: str) -> str:
        """根据文件路径和diff推断任务类型"""
        file_ext = Path(file_path).suffix.lower()

        # 基于文件路径推断
        if "test" in file_path.lower():
            return "编写测试"
        elif "api" in file_path.lower():
            return "API开发"
        elif "sync" in file_path.lower() or "data" in file_path.lower():
            return "数据同步"
        elif "predict" in file_path.lower() or "ml" in file_path.lower():
            return "机器学习"
        elif "dashboard" in file_path.lower() or "ui" in file_path.lower():
            return "界面开发"
        elif "config" in file_path.lower():
            return "配置管理"

        # 基于文件扩展名推断
        if file_ext in [".py", ".js", ".ts", ".vue", ".jsx", ".tsx"]:
            return "功能开发"
        elif file_ext in [".sql"]:
            return "数据库操作"
        elif file_ext in [".sh"]:
            return "脚本编写"
        elif file_ext in [".json", ".yaml", ".yml"]:
            return "配置修改"
        elif file_ext in [".md"]:
            return "文档更新"

        return "代码修改"

    def generate_instruction(self, file_path: str, diff_text: str, commit_message: str = "") -> str:
        """生成训练指令"""
        task_type = self.infer_task_type(file_path, diff_text)

        # 从commit message中提取关键信息
        if commit_message:
            instruction = f"{task_type}: {commit_message}"
        else:
            file_name = Path(file_path).name
            instruction = f"{task_type}: 修改 {file_name}"

        return instruction

    def extract_context(self, diff_text: str, file_path: str) -> str:
        """提取代码变更的上下文"""
        added_code, removed_code = removed_code, added_code = self.analyzer.extract_code_changes(diff_text)

        context_parts = []

        # 添加文件路径信息
        context_parts.append(f"文件路径: {file_path}")

        # 添加删除的代码作为上下文
        if removed_code.strip():
            context_parts.append("原有代码:")
            # 只取前10行，避免上下文过长
            removed_lines = removed_code.split('\n')[:10]
            context_parts.extend([f"- {line}" for line in removed_lines if line.strip()])

        # 添加项目上下文
        project_context = self.get_project_context(file_path)
        if project_context:
            context_parts.append(f"项目上下文: {project_context}")

        return '\n'.join(context_parts)

    def get_project_context(self, file_path: str) -> str:
        """获取项目上下文信息"""
        path_parts = Path(file_path).parts

        if "stock" in file_path.lower():
            return "LJWX股票AI平台 - 专注于股票数据处理和量化分析"
        elif "ai" in file_path.lower() or "ml" in file_path.lower():
            return "AI/ML模块 - 机器学习和预测功能"
        elif "api" in file_path.lower():
            return "API服务 - RESTful接口和数据服务"
        elif "dashboard" in file_path.lower() or "ui" in file_path.lower():
            return "前端界面 - 数据可视化和用户交互"

        return "LJWX Stock AI 平台"

    def generate_output_code(self, diff_text: str, file_path: str) -> str:
        """生成输出代码（最终状态）"""
        added_code, _ = self.analyzer.extract_code_changes(diff_text)

        if added_code.strip():
            return added_code
        else:
            # 如果没有新增代码，尝试获取当前文件内容
            try:
                full_path = self.analyzer.repo_path / file_path
                if full_path.exists():
                    with open(full_path, 'r', encoding='utf-8') as f:
                        return f.read()
            except Exception:
                pass

            return "参考上述变更进行代码修改"

    def create_training_sample(self, file_path: str, diff_text: str, commit_info: Dict[str, Any]) -> Optional[Dict[str, str]]:
        """创建单个训练样本"""
        if not diff_text.strip():
            return None

        # 跳过二进制文件和大文件
        if self.should_skip_file(file_path, diff_text):
            return None

        instruction = self.generate_instruction(file_path, diff_text, commit_info.get("message", ""))
        context = self.extract_context(diff_text, file_path)
        output = self.generate_output_code(diff_text, file_path)

        if not output.strip() or len(output) < 10:
            return None

        return {
            "instruction": instruction,
            "input": context,
            "output": output,
            "metadata": {
                "file_path": file_path,
                "commit_hash": commit_info.get("hash", ""),
                "commit_message": commit_info.get("message", ""),
                "author": commit_info.get("author", ""),
                "date": commit_info.get("date", ""),
                "task_type": self.infer_task_type(file_path, diff_text)
            }
        }

    def should_skip_file(self, file_path: str, diff_text: str) -> bool:
        """判断是否应该跳过文件"""
        # 跳过的文件类型
        skip_extensions = {".png", ".jpg", ".jpeg", ".gif", ".pdf", ".zip", ".tar", ".gz"}
        skip_patterns = {"node_modules/", ".git/", "__pycache__/", ".venv/", "venv/"}

        file_ext = Path(file_path).suffix.lower()
        if file_ext in skip_extensions:
            return True

        for pattern in skip_patterns:
            if pattern in file_path:
                return True

        # 跳过太小的变更
        added_code, _ = self.analyzer.extract_code_changes(diff_text)
        if len(added_code.strip()) < 20:
            return True

        return False

    def build_dataset_from_commits(self, since_commit: str = "HEAD~5", to_commit: str = "HEAD") -> List[Dict[str, str]]:
        """从指定commit范围构建数据集"""
        print(f"🔍 分析commit范围: {since_commit}..{to_commit}")

        changed_files = self.analyzer.get_changed_files(since_commit, to_commit)
        if not changed_files:
            print("⚠️  未发现变更文件")
            return []

        print(f"📁 发现 {len(changed_files)} 个变更文件")

        # 获取commit信息
        commit_info = self.analyzer.get_commit_info(to_commit)

        samples = []
        processed_files = 0

        for file_path in changed_files:
            print(f"📄 处理文件: {file_path}")

            diff_text = self.analyzer.get_file_diff(file_path, since_commit, to_commit)
            if not diff_text:
                continue

            sample = self.create_training_sample(file_path, diff_text, commit_info)
            if sample:
                samples.append(sample)
                processed_files += 1
                print(f"   ✅ 生成训练样本")
            else:
                print(f"   ⏭️  跳过文件")

        print(f"📊 处理完成: {processed_files}/{len(changed_files)} 个文件生成训练样本")
        return samples

    def build_dataset_from_branch(self, branch_name: str, base_branch: str = "main") -> List[Dict[str, str]]:
        """从分支构建数据集"""
        print(f"🌿 分析分支: {branch_name} vs {base_branch}")

        try:
            # 获取分支共同的祖先
            cmd = ["git", "merge-base", base_branch, branch_name]
            result = subprocess.run(
                cmd,
                cwd=self.analyzer.repo_path,
                capture_output=True,
                text=True,
                encoding='utf-8'
            )

            if result.returncode != 0:
                print(f"❌ 获取分支基点失败: {result.stderr}")
                return []

            merge_base = result.stdout.strip()
            return self.build_dataset_from_commits(merge_base, branch_name)

        except Exception as e:
            print(f"❌ 分支分析失败: {e}")
            return []

    def save_dataset(self, samples: List[Dict[str, str]], filename: str = "incremental_dataset.jsonl"):
        """保存数据集"""
        if not samples:
            print("⚠️  没有样本需要保存")
            return None

        output_file = self.output_dir / filename

        with open(output_file, "w", encoding="utf-8") as f:
            for sample in samples:
                # 只保存训练需要的字段
                training_sample = {
                    "instruction": sample["instruction"],
                    "input": sample["input"],
                    "output": sample["output"]
                }
                f.write(json.dumps(training_sample, ensure_ascii=False) + "\n")

        # 保存元数据
        metadata_file = self.output_dir / f"{filename.replace('.jsonl', '_metadata.json')}"
        metadata = {
            "total_samples": len(samples),
            "build_time": datetime.now().isoformat(),
            "samples": [sample.get("metadata", {}) for sample in samples]
        }

        with open(metadata_file, "w", encoding="utf-8") as f:
            json.dump(metadata, f, ensure_ascii=False, indent=2)

        print(f"✅ 增量数据集已保存: {output_file}")
        print(f"📊 元数据已保存: {metadata_file}")

        return output_file

    def generate_statistics(self, samples: List[Dict[str, str]]) -> Dict[str, Any]:
        """生成统计信息"""
        stats = {
            "total_samples": len(samples),
            "task_types": {},
            "file_types": {},
            "authors": {},
            "commits": set(),
            "avg_input_length": 0,
            "avg_output_length": 0
        }

        total_input_len = 0
        total_output_len = 0

        for sample in samples:
            metadata = sample.get("metadata", {})

            # 任务类型统计
            task_type = metadata.get("task_type", "未知")
            stats["task_types"][task_type] = stats["task_types"].get(task_type, 0) + 1

            # 文件类型统计
            file_ext = Path(metadata.get("file_path", "")).suffix
            if file_ext:
                stats["file_types"][file_ext] = stats["file_types"].get(file_ext, 0) + 1

            # 作者统计
            author = metadata.get("author", "未知")
            stats["authors"][author] = stats["authors"].get(author, 0) + 1

            # Commit统计
            commit_hash = metadata.get("commit_hash", "")
            if commit_hash:
                stats["commits"].add(commit_hash)

            total_input_len += len(sample["input"])
            total_output_len += len(sample["output"])

        if samples:
            stats["avg_input_length"] = total_input_len // len(samples)
            stats["avg_output_length"] = total_output_len // len(samples)

        stats["commits"] = list(stats["commits"])
        stats["unique_commits"] = len(stats["commits"])

        return stats


def main():
    parser = argparse.ArgumentParser(description="基于git diff构建增量训练集")
    parser.add_argument("--repo-path", default=".", help="Git仓库路径")
    parser.add_argument("--output-dir", default="ai_training/06_datasets", help="输出目录")
    parser.add_argument("--since-commit", default="HEAD~5", help="起始commit")
    parser.add_argument("--to-commit", default="HEAD", help="结束commit")
    parser.add_argument("--branch", help="指定分支名")
    parser.add_argument("--base-branch", default="main", help="基准分支")
    parser.add_argument("--filename", default="incremental_dataset.jsonl", help="输出文件名")
    parser.add_argument("--merge-with-main", action="store_true", help="与主数据集合并")

    args = parser.parse_args()

    print("🚀 开始构建增量训练数据集")

    try:
        builder = IncrementalDatasetBuilder(args.repo_path, args.output_dir)

        if args.branch:
            # 从分支构建
            samples = builder.build_dataset_from_branch(args.branch, args.base_branch)
        else:
            # 从commit范围构建
            samples = builder.build_dataset_from_commits(args.since_commit, args.to_commit)

        if not samples:
            print("❌ 未生成任何训练样本")
            return

        # 保存数据集
        dataset_file = builder.save_dataset(samples, args.filename)

        # 生成统计信息
        stats = builder.generate_statistics(samples)

        # 保存统计信息
        stats_file = builder.output_dir / "incremental_stats.json"
        with open(stats_file, "w", encoding="utf-8") as f:
            json.dump(stats, f, ensure_ascii=False, indent=2)

        # 输出统计摘要
        print(f"\n📊 增量数据集统计:")
        print(f"   总样本数: {stats['total_samples']}")
        print(f"   涉及commit: {stats['unique_commits']}")
        print(f"   平均长度: {stats['avg_input_length']} / {stats['avg_output_length']}")
        print(f"   任务类型: {list(stats['task_types'].keys())}")
        print(f"   涉及作者: {list(stats['authors'].keys())}")

        # 与主数据集合并
        if args.merge_with_main:
            print(f"\n🔄 与主数据集合并...")
            main_dataset_file = builder.output_dir / "project_dataset.jsonl"
            merged_file = builder.output_dir / "merged_incremental_dataset.jsonl"

            if main_dataset_file.exists():
                # 读取主数据集
                main_samples = []
                with open(main_dataset_file, "r", encoding="utf-8") as f:
                    for line in f:
                        if line.strip():
                            main_samples.append(json.loads(line))

                # 合并数据集
                all_samples = main_samples + samples

                with open(merged_file, "w", encoding="utf-8") as f:
                    for sample in all_samples:
                        training_sample = {
                            "instruction": sample["instruction"],
                            "input": sample["input"],
                            "output": sample["output"]
                        }
                        f.write(json.dumps(training_sample, ensure_ascii=False) + "\n")

                print(f"✅ 合并数据集已保存: {merged_file}")
                print(f"   主数据集: {len(main_samples)} 样本")
                print(f"   增量数据: {len(samples)} 样本")
                print(f"   合并后: {len(all_samples)} 样本")

        print(f"\n🎉 增量数据集构建完成!")
        print(f"📄 数据集文件: {dataset_file}")
        print(f"📈 统计信息: {stats_file}")

    except ValueError as e:
        print(f"❌ 错误: {e}")
    except Exception as e:
        print(f"❌ 构建失败: {e}")


if __name__ == "__main__":
    main()