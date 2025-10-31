#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LJWX Stock AI 平台 - LoRA适配器合并脚本
将训练好的LoRA权重合并回基座模型，生成可直接使用的完整模型

用法:
    python merge_lora.py --base-model qwen3-coder-30b --lora-path ai_training/07_models/qwen3-coder-30b-ljwx-ft
    python merge_lora.py --config ai_training/07_models/qwen3-coder-30b-ljwx-ft/train_config.json
"""

import json
import os
import argparse
import shutil
from pathlib import Path
from typing import Dict, Any, Optional

import torch
from transformers import AutoTokenizer, AutoModelForCausalLM
from peft import PeftModel


class LoRAMerger:
    def __init__(self, base_model: str, lora_path: str, output_dir: str):
        self.base_model = base_model
        self.lora_path = lora_path
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def load_base_model_and_tokenizer(self):
        """加载基座模型和分词器"""
        print(f"📦 加载基座模型: {self.base_model}")

        device = "cuda" if torch.cuda.is_available() else "cpu"
        dtype = torch.bfloat16 if torch.cuda.is_available() and torch.cuda.is_bf16_supported() else torch.float16

        model = AutoModelForCausalLM.from_pretrained(
            self.base_model,
            torch_dtype=dtype,
            device_map="auto" if torch.cuda.is_available() else None,
            trust_remote_code=True
        )

        tokenizer = AutoTokenizer.from_pretrained(
            self.base_model,
            trust_remote_code=True
        )

        if tokenizer.pad_token is None:
            tokenizer.pad_token = tokenizer.eos_token

        print(f"✅ 基座模型加载完成，设备: {device}")
        return model, tokenizer, device

    def merge_and_save(self, safe_merge: bool = True):
        """合并LoRA权重并保存"""
        print("🔄 开始合并LoRA权重...")

        # 加载基座模型
        base_model, tokenizer, device = self.load_base_model_and_tokenizer()

        # 加载LoRA模型
        print(f"📦 加载LoRA适配器: {self.lora_path}")
        lora_model = PeftModel.from_pretrained(
            base_model,
            self.lora_path,
            device_map="auto" if torch.cuda.is_available() else None
        )

        print("🔧 执行权重合并...")

        # 合并权重
        if safe_merge:
            # 安全合并，保留原始权重
            merged_model = lora_model.merge_and_unload()
        else:
            # 直接合并
            merged_model = lora_model.base_model

        print(f"💾 保存合并后的模型到: {self.output_dir}")

        # 保存合并后的模型
        merged_model.save_pretrained(
            self.output_dir,
            safe_serialization=True,
            max_shard_size="2GB"
        )

        # 保存分词器
        tokenizer.save_pretrained(self.output_dir)

        # 保存合并配置
        merge_config = {
            "base_model": self.base_model,
            "lora_path": self.lora_path,
            "output_dir": str(self.output_dir),
            "safe_merge": safe_merge,
            "device": device,
            "merge_timestamp": torch.cuda.get_device_name() if torch.cuda.is_available() else "cpu"
        }

        with open(self.output_dir / "merge_config.json", "w", encoding="utf-8") as f:
            json.dump(merge_config, f, ensure_ascii=False, indent=2)

        print("✅ LoRA权重合并完成!")
        return self.output_dir

    def create_ollama_modelfile(self):
        """创建Ollama Modelfile"""
        modelfile_content = f"""FROM {self.output_dir}
TEMPLATE \"\"\"{{{{ if .System }}}}<|im_start|>system
{{{{ .System }}}}<|im_start|>user
{{{{ .Prompt }}}}<|im_end|>
<|im_start|>assistant
{{{{ .Response }}}}<|im_end|>
{{{{ else }}}}<|im_start|>user
{{{{ .Prompt }}}}<|im_end|>
<|im_start|>assistant
{{{{ .Response }}}}<|im_end|>
{{{{ end }}}}\"\"\"
PARAMETER stop "<|im_end|>"
PARAMETER stop "<|im_start|>"
PARAMETER temperature 0.7
PARAMETER top_p 0.9
PARAMETER repeat_penalty 1.1
PARAMETER num_predict 2048

# LJWX Stock AI 专用配置
PARAMETER seed 42
SYSTEM \"\"\\"你是LJWX Stock AI平台的专用代码助手，专精于股票数据处理、量化分析、API开发等任务。请根据用户需求生成高质量的代码。\"\"\"
"""

        modelfile_path = self.output_dir / "Modelfile"
        with open(modelfile_path, "w", encoding="utf-8") as f:
            f.write(modelfile_content)

        print(f"📄 Ollama Modelfile已创建: {modelfile_path}")
        return modelfile_path

    def create_quantized_version(self, quantization_type: str = "q4_k_m"):
        """创建量化版本（需要llama.cpp）"""
        try:
            import subprocess

            print(f"🔧 创建{quantization_type}量化版本...")

            # 转换为GGUF格式
            ggml_dir = self.output_dir.parent / f"{self.output_dir.name}_ggml"
            ggml_dir.mkdir(exist_ok=True)

            # 使用convert.py转换
            convert_cmd = [
                "python", "-m", "llama_cpp.convert",
                str(self.output_dir),
                "--outfile", str(ggml_dir / "model.gguf"),
                "--outtype", "f16"
            ]

            subprocess.run(convert_cmd, check=True)

            # 量化
            quantize_cmd = [
                "llama-quantize",
                str(ggml_dir / "model.gguf"),
                str(ggml_dir / f"model-{quantization_type}.gguf"),
                quantization_type
            ]

            subprocess.run(quantize_cmd, check=True)

            print(f"✅ 量化版本已创建: {ggml_dir}")
            return ggml_dir

        except (ImportError, subprocess.CalledProcessError, FileNotFoundError) as e:
            print(f"⚠️  量化失败 (llama.cpp未安装或不可用): {e}")
            return None

    def verify_merged_model(self):
        """验证合并后的模型"""
        print("🔍 验证合并后的模型...")

        try:
            # 尝试加载模型
            model = AutoModelForCausalLM.from_pretrained(
                self.output_dir,
                torch_dtype=torch.float16,
                device_map="cpu",  # 使用CPU验证以节省内存
                trust_remote_code=True
            )

            tokenizer = AutoTokenizer.from_pretrained(
                self.output_dir,
                trust_remote_code=True
            )

            # 测试推理
            test_prompt = "# 测试模型推理\nprint('Hello, LJWX Stock AI!')"
            inputs = tokenizer(test_prompt, return_tensors="pt")

            with torch.no_grad():
                outputs = model.generate(
                    inputs["input_ids"],
                    max_new_tokens=50,
                    do_sample=False
                )

            result = tokenizer.decode(outputs[0], skip_special_tokens=True)

            print("✅ 模型验证通过!")
            print(f"📝 测试输出: {result[:100]}...")

            return True

        except Exception as e:
            print(f"❌ 模型验证失败: {e}")
            return False


def load_config_from_file(config_path: str) -> Dict[str, Any]:
    """从配置文件加载参数"""
    with open(config_path, "r", encoding="utf-8") as f:
        return json.load(f)


def main():
    parser = argparse.ArgumentParser(description="合并LoRA适配器到基座模型")
    parser.add_argument("--base-model", help="基座模型路径或名称")
    parser.add_argument("--lora-path", help="LoRA适配器路径")
    parser.add_argument("--output-dir", help="输出目录")
    parser.add_argument("--config", help="训练配置文件路径")
    parser.add_argument("--safe-merge", action="store_true", default=True, help="安全合并模式")
    parser.add_argument("--create-quantized", action="store_true", help="创建量化版本")
    parser.add_argument("--quantization", default="q4_k_m", help="量化类型")
    parser.add_argument("--verify", action="store_true", default=True, help="验证合并后的模型")

    args = parser.parse_args()

    # 参数处理
    if args.config:
        if not os.path.exists(args.config):
            print(f"❌ 配置文件不存在: {args.config}")
            return

        config = load_config_from_file(args.config)
        base_model = config.get("base_model", args.base_model)
        lora_path = config.get("output_dir", args.lora_path)
        output_dir = f"{lora_path}_merged"

        print(f"📄 从配置文件加载: {args.config}")
    else:
        base_model = args.base_model
        lora_path = args.lora_path
        output_dir = args.output_dir or f"{lora_path}_merged"

    # 参数验证
    if not base_model or not lora_path:
        print("❌ 请提供 --base-model 和 --lora-path，或使用 --config 指定配置文件")
        return

    if not os.path.exists(lora_path):
        print(f"❌ LoRA路径不存在: {lora_path}")
        return

    print("🚀 开始LoRA权重合并")
    print(f"📦 基座模型: {base_model}")
    print(f"🔧 LoRA适配器: {lora_path}")
    print(f"📁 输出目录: {output_dir}")
    print(f"🔒 安全合并: {args.safe_merge}")
    print("")

    # 执行合并
    merger = LoRAMerger(base_model, lora_path, output_dir)
    merged_path = merger.merge_and_save(safe_merge=args.safe_merge)

    # 创建Ollama Modelfile
    merger.create_ollama_modelfile()

    # 验证模型
    if args.verify:
        verification_success = merger.verify_merged_model()
        if not verification_success:
            print("⚠️  模型验证失败，但合并过程已完成")
            return

    # 创建量化版本
    if args.create_quantized:
        merger.create_quantized_version(args.quantization)

    print("")
    print("🎉 LoRA合并完成!")
    print(f"📁 合并模型路径: {merged_path}")
    print("")
    print("📋 下一步操作:")
    print("1. 测试模型: ollama run ljwx-stock-ai")
    print("2. 或者创建Ollama模型:")
    print(f"   cd {merged_path}")
    print("   ollama create ljwx-stock-ai -f Modelfile")
    if args.create_quantized:
        print("3. 量化版本可用于更高性能的推理")


if __name__ == "__main__":
    main()