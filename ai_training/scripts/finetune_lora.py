#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LJWX Stock AI 平台 - LoRA/QLoRA 微调训练脚本
支持 Qwen/Qwen-Coder 系列模型，CUDA 和 Apple Silicon (MPS)

用法:
    torchrun --nproc_per_node=1 finetune_lora.py \
      --base_model ./qwen3-coder-30b-instruct \
      --dataset ai_training/06_datasets/project_dataset.jsonl \
      --output_dir ai_training/07_models/qwen3-coder-30b-ljwx-ft \
      --use_qlora --num_epochs 2 --learning_rate 2e-5 --lora_r 8
"""

import os
import json
import math
import argparse
from dataclasses import dataclass
from typing import Dict, List, Optional

import torch
from torch.utils.data import Dataset

from transformers import (
    AutoModelForCausalLM,
    AutoTokenizer,
    DataCollatorForLanguageModeling,
    Trainer,
    TrainingArguments,
    set_seed,
)

# Optional: bitsandbytes (CUDA only)
try:
    import bitsandbytes as bnb  # noqa: F401
    HAS_BNB = True
except Exception:
    HAS_BNB = False

from peft import (
    LoraConfig,
    TaskType,
    get_peft_model,
    prepare_model_for_kbit_training,
)


# -----------------------------
# Utilities
# -----------------------------
def detect_device() -> str:
    if torch.cuda.is_available():
        return "cuda"
    if getattr(torch.backends, "mps", None) and torch.backends.mps.is_available():
        return "mps"
    return "cpu"


def smart_dtype():
    if torch.cuda.is_available():
        return torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
    if getattr(torch.backends, "mps", None) and torch.backends.mps.is_available():
        # MPS prefers float16 for speed, but bf16 also works on new macOS
        return torch.float16
    return torch.float32


def print_rank0(*args):
    # single-node convenience
    print(*args)


# -----------------------------
# Prompt Template (LJWX Stock AI 专用)
# -----------------------------
INSTRUCTION_TEMPLATE = """你是LJWX Stock AI平台的专用代码助手，专精于股票数据处理、量化分析、API开发等任务。

### 任务
{instruction}

{maybe_input}### 要求
- 代码必须可以编译和运行
- 遵循项目编码规范和命名约定
- 包含适当的错误处理和日志记录
- 添加简洁的文档字符串
- 考虑股票数据处理的特殊性（如数据完整性、异常值处理）

### 输出
"""

INPUT_TEMPLATE = """### 上下文
{input}

"""


def build_prompt(instruction: str, input_text: Optional[str]) -> str:
    maybe_input = ""
    if input_text and len(input_text.strip()) > 0:
        maybe_input = INPUT_TEMPLATE.format(input=input_text)
    return INSTRUCTION_TEMPLATE.format(instruction=instruction, maybe_input=maybe_input)


# -----------------------------
# Dataset
# -----------------------------
class JsonlSFTDataset(Dataset):
    def __init__(self, path: str, tokenizer: AutoTokenizer, max_len: int = 4096):
        self.samples = []
        self.tok = tokenizer
        self.max_len = max_len

        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                obj = json.loads(line)
                inst = obj.get("instruction", "").strip()
                inp = obj.get("input", "")
                out = obj.get("output", "").strip()

                if not inst or not out:
                    # skip malformed line
                    continue

                prompt = build_prompt(inst, inp)
                # concat prompt + label (teach with full targets)
                text = prompt + out

                self.samples.append(text)

        print_rank0(f"✅ 已加载 {len(self.samples)} 个训练样本从 {path}")

    def __len__(self):
        return len(self.samples)

    def __getitem__(self, idx):
        text = self.samples[idx]
        tokens = self.tok(
            text,
            truncation=True,
            max_length=self.max_len,
            padding="max_length",
            return_tensors="pt",
        )
        tokens = {k: v.squeeze(0) for k, v in tokens.items()}
        # LM labels are input_ids shifted by model; here we use full targets
        tokens["labels"] = tokens["input_ids"].clone()
        return tokens


# -----------------------------
# Training
# -----------------------------
def main():
    parser = argparse.ArgumentParser(description="LJWX Stock AI - LoRA微调训练")
    parser.add_argument("--base_model", type=str, required=True,
                        help="基座模型路径或HF ID (例如: ./qwen3-coder-30b-instruct)")
    parser.add_argument("--dataset", type=str, required=True,
                        help="JSONL训练数据集路径")
    parser.add_argument("--output_dir", type=str, required=True,
                        help="模型输出目录")
    parser.add_argument("--seed", type=int, default=42)

    # LoRA/QLoRA配置
    parser.add_argument("--use_qlora", action="store_true",
                        help="启用4-bit量化 (仅CUDA)")
    parser.add_argument("--load_8bit", action="store_true",
                        help="启用8-bit量化 (仅CUDA)")
    parser.add_argument("--lora_r", type=int, default=8,
                        help="LoRA rank")
    parser.add_argument("--lora_alpha", type=int, default=16,
                        help="LoRA alpha")
    parser.add_argument("--lora_dropout", type=float, default=0.05,
                        help="LoRA dropout")
    parser.add_argument("--target_modules", type=str,
                        default="q_proj,k_proj,v_proj,o_proj,gate_proj,up_proj,down_proj",
                        help="LoRA目标模块 (逗号分隔)")

    # 优化器配置
    parser.add_argument("--learning_rate", type=float, default=2e-5)
    parser.add_argument("--weight_decay", type=float, default=0.0)
    parser.add_argument("--warmup_ratio", type=float, default=0.03)
    parser.add_argument("--num_epochs", type=int, default=3)
    parser.add_argument("--train_bs", type=int, default=1,
                        help="训练批大小")
    parser.add_argument("--grad_accum", type=int, default=8,
                        help="梯度累积步数")
    parser.add_argument("--max_len", type=int, default=4096,
                        help="最大序列长度")
    parser.add_argument("--gradient_checkpointing", action="store_true",
                        help="启用梯度检查点")
    parser.add_argument("--save_steps", type=int, default=500,
                        help="保存间隔步数")
    parser.add_argument("--logging_steps", type=int, default=20,
                        help="日志记录间隔")
    parser.add_argument("--eval_samples", type=int, default=0,
                        help="评估样本数量")

    args = parser.parse_args()
    set_seed(args.seed)

    device = detect_device()
    dtype = smart_dtype()
    print_rank0(f"🖥️  设备: {device} | 数据类型: {dtype} | bitsandbytes: {HAS_BNB}")

    # 分词器
    print_rank0("📦 加载分词器...")
    tok = AutoTokenizer.from_pretrained(
        args.base_model,
        use_fast=True,
        trust_remote_code=True,
    )
    # Qwen/Qwen-Coder 特殊处理
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    tok.padding_side = "right"

    # 模型加载配置
    load_in_4bit = args.use_qlora and HAS_BNB and (device == "cuda")
    load_in_8bit = (not load_in_4bit) and args.load_8bit and HAS_BNB and (device == "cuda")

    model_kwargs = dict(
        trust_remote_code=True,
        torch_dtype=dtype,
    )

    if load_in_4bit:
        from transformers import BitsAndBytesConfig
        print_rank0("🔧 使用4-bit量化 (QLoRA)")
        bnb_config = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_use_double_quant=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_compute_dtype=torch.bfloat16 if dtype == torch.bfloat16 else torch.float16,
        )
        model_kwargs.update(dict(
            quantization_config=bnb_config,
            device_map="auto",
        ))
    elif load_in_8bit:
        print_rank0("🔧 使用8-bit量化")
        model_kwargs.update(dict(
            load_in_8bit=True,
            device_map="auto",
        ))
    else:
        # 全精度训练
        if device == "cuda":
            model_kwargs["device_map"] = "auto"
        # MPS/CPU: 让HF自动放置

    print_rank0("📦 加载基座模型...")
    model = AutoModelForCausalLM.from_pretrained(args.base_model, **model_kwargs)

    if args.gradient_checkpointing:
        model.gradient_checkpointing_enable()

    # 为k-bit训练做准备
    if load_in_4bit or load_in_8bit:
        model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=args.gradient_checkpointing)

    # PEFT LoRA配置
    target_modules = [m.strip() for m in args.target_modules.split(",") if m.strip()]
    lora_cfg = LoraConfig(
        task_type=TaskType.CAUSAL_LM,
        r=args.lora_r,
        lora_alpha=args.lora_alpha,
        lora_dropout=args.lora_dropout,
        bias="none",
        target_modules=target_modules,
    )

    model = get_peft_model(model, lora_cfg)
    model.print_trainable_parameters()

    # 数据集
    print_rank0("📊 加载训练数据集...")
    full_ds = JsonlSFTDataset(args.dataset, tok, max_len=args.max_len)

    if args.eval_samples and args.eval_samples > 0 and args.eval_samples < len(full_ds):
        # 简单分割：尾部作为评估集
        train_size = len(full_ds) - args.eval_samples
        train_ds, eval_ds = torch.utils.data.random_split(full_ds, [train_size, args.eval_samples])
        print_rank0(f"📈 训练集: {len(train_ds)} 样本, 评估集: {len(eval_ds)} 样本")
    else:
        train_ds, eval_ds = full_ds, None
        print_rank0(f"📈 训练集: {len(train_ds)} 样本")

    data_collator = DataCollatorForLanguageModeling(tok, mlm=False)

    # 训练参数
    train_args = TrainingArguments(
        output_dir=args.output_dir,
        overwrite_output_dir=True,
        num_train_epochs=args.num_epochs,
        per_device_train_batch_size=args.train_bs,
        gradient_accumulation_steps=args.grad_accum,
        learning_rate=args.learning_rate,
        weight_decay=args.weight_decay,
        warmup_ratio=args.warmup_ratio,
        logging_steps=args.logging_steps,
        save_steps=args.save_steps,
        save_total_limit=2,
        bf16=(dtype == torch.bfloat16),
        fp16=(dtype == torch.float16 and device == "cuda"),
        gradient_checkpointing=args.gradient_checkpointing,
        report_to="none",
        lr_scheduler_type="cosine",
        dataloader_pin_memory=False,  # MPS兼容性
    )

    trainer = Trainer(
        model=model,
        args=train_args,
        train_dataset=train_ds,
        eval_dataset=eval_ds,
        data_collator=data_collator,
        tokenizer=tok,
    )

    # 保存训练配置
    config_path = os.path.join(args.output_dir, "training_config.json")
    os.makedirs(args.output_dir, exist_ok=True)
    training_config = {
        "base_model": args.base_model,
        "dataset": args.dataset,
        "output_dir": args.output_dir,
        "use_qlora": load_in_4bit,
        "load_8bit": load_in_8bit,
        "lora_config": {
            "r": args.lora_r,
            "alpha": args.lora_alpha,
            "dropout": args.lora_dropout,
            "target_modules": target_modules
        },
        "training_args": {
            "num_epochs": args.num_epochs,
            "learning_rate": args.learning_rate,
            "batch_size": args.train_bs,
            "grad_accum": args.grad_accum,
            "max_len": args.max_len
        },
        "device": device,
        "dtype": str(dtype)
    }

    with open(config_path, "w", encoding="utf-8") as f:
        json.dump(training_config, f, ensure_ascii=False, indent=2)

    print_rank0("🚀 开始训练...")
    trainer.train()

    print_rank0("💾 保存模型...")
    trainer.save_model(args.output_dir)
    tok.save_pretrained(args.output_dir)

    print_rank0(f"✅ 训练完成! LoRA模型已保存至: {args.output_dir}")

    # 推理提示
    print_rank0("\n📋 推理使用提示:")
    print_rank0("1. 加载模型进行推理:")
    print_rank0(f"   from peft import PeftModel")
    print_rank0(f"   model = AutoModelForCausalLM.from_pretrained('{args.base_model}')")
    print_rank0(f"   model = PeftModel.from_pretrained(model, '{args.output_dir}')")
    print_rank0("")
    print_rank0("2. 或合并LoRA权重:")
    print_rank0(f"   python merge_lora.py --base-model {args.base_model} --lora-path {args.output_dir}")


if __name__ == "__main__":
    main()