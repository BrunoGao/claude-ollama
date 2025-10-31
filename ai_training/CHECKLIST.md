# LJWX Stock AI 自学习体系检查清单

## 📋 环境准备清单

- [ ] Python 3.8+ 已安装
- [ ] Git 仓库已初始化
- [ ] Ollama 已安装并运行
- [ ] 虚拟环境已创建
- [ ] 依赖包已安装 (`pip install -r scripts/requirements.txt`)
- [ ] CUDA 环境检查（如使用GPU）
- [ ] Apple Silicon MPS 支持（如使用Mac）

## 📁 目录结构检查

- [ ] `ai_training/01_prompts/` - Claude 分析目录
- [ ] `ai_training/02_generated/` - Ollama 生成结果
- [ ] `ai_training/03_reviews/` - Claude 审查结果
- [ ] `ai_training/04_final/` - 最终修正版本
- [ ] `ai_training/05_diffs/` - Git 差异文件
- [ ] `ai_training/06_datasets/` - 训练数据集
- [ ] `ai_training/07_models/` - 模型输出目录
- [ ] `ai_training/08_evaluation/` - 评估结果
- [ ] `ai_training/scripts/` - 自动化脚本

## 🛠️ 脚本权限检查

```bash
# 检查脚本可执行权限
ls -la ai_training/scripts/

# 添加执行权限（如需要）
chmod +x ai_training/scripts/*.sh
chmod +x ai_training/scripts/*.py
```

- [ ] `record_session.sh` - 可执行
- [ ] `train_lora.sh` - 可执行
- [ ] 所有 Python 脚本 - 可执行

## 📊 数据准备清单

### 初始数据准备
- [ ] 至少一个 Claude 分析文件在 `01_prompts/`
- [ ] 对应的最终代码文件在 `04_final/`
- [ ] Claude 审查文件在 `03_reviews/`（可选）

### 数据集构建
- [ ] 运行 `python build_dataset.py` 成功
- [ ] 生成 `project_dataset.jsonl`
- [ ] 检查数据集格式和内容

### 增量数据准备
- [ ] Git 仓库有提交历史
- [ ] 运行 `python build_incremental_dataset.py` 成功
- [ ] 生成 `incremental_dataset.jsonl`

## 🚀 训练前检查

### 模型检查
- [ ] 基座模型已下载 (`ollama pull qwen3-coder-30b`)
- [ ] 确认模型路径正确
- [ ] 检查磁盘空间（至少需要 20GB 可用空间）

### 配置检查
- [ ] 检查 `train_lora.sh` 配置参数
- [ ] 确认数据集路径正确
- [ ] 设置合适的训练参数

## 🔧 训练执行检查

### 启动训练
```bash
# 检查训练命令
cd ai_training/scripts
./train_lora.sh --help

# 预览训练配置（不实际训练）
./train_lora.sh --base-model qwen3-coder-30b \
                --dataset ../06_datasets/project_dataset.jsonl \
                --output-dir ../07_models/test-run \
                --num-epochs 1 \
                --dry-run  # 如果支持
```

- [ ] 训练脚本无语法错误
- [ ] 数据集文件可读取
- [ ] 输出目录可写

### 训练监控
- [ ] 训练日志正常生成
- [ ] loss 曲线正常下降
- [ ] 检查点正常保存
- [ ] 无显存溢出（GPU）或内存不足（CPU）

## 📈 评估验证检查

### 模型评估
```bash
# 运行评估脚本
python evaluate_model.py --base-model qwen3-coder-30b \
                         --ft-model ../07_models/qwen3-coder-30b-ljwx-ft
```

- [ ] 评估脚本运行成功
- [ ] 生成评估报告 (`eval_report.json`)
- [ ] 生成可视化仪表板 (`eval_dashboard.html`)
- [ ] 微调模型性能优于基座模型

### 模型验证
```bash
# 合并LoRA权重（可选）
python merge_lora.py --base-model qwen3-coder-30b \
                     --lora-path ../07_models/qwen3-coder-30b-ljwx-ft

# 测试合并后的模型
ollama run ljwx-stock-ai
```

- [ ] LoRA权重合并成功
- [ ] 模型可正常加载和推理
- [ ] 生成质量符合预期

## 🔄 持续改进检查

### 审查蒸馏
```bash
# 提取Claude审查经验
python distill_review.py --merge
```

- [ ] 审查文件格式正确
- [ ] 蒸馏样本生成成功
- [ ] 与主数据集合并成功

### 自动化流程
- [ ] `record_session.sh` 正常记录会话
- [ ] 数据集构建流程自动化
- [ ] 评估报告定期生成
- [ ] 训练配置可复现

## 📊 性能基准检查

### 基线测试
- [ ] 基座模型性能基准已建立
- [ ] 评估测试集已准备
- [ ] 性能指标定义清晰

### 改进验证
- [ ] 微调后模型性能提升
- [ ] 代码生成质量改善
- [ ] Claude审查工作量减少

## 🛡️ 安全检查

### 数据安全
- [ ] 敏感信息已从数据集中移除
- [ ] API密钥和密码已清理
- [ ] 训练数据符合安全规范

### 模型安全
- [ ] 模型输出经过安全检查
- [ ] 恶意代码生成防护已启用
- [ ] 模型访问权限已控制

## 📝 文档检查

### 使用文档
- [ ] README.md 内容完整
- [ ] 脚本使用说明清晰
- [ ] 配置示例正确

### 开发文档
- [ ] 代码注释充分
- [ ] API文档完整
- [ ] 故障排除指南可用

## ✅ 快速验证流程

```bash
# 1. 环境检查
python --version
ollama --version
git --version

# 2. 数据检查
ls -la ai_training/01_prompts/
ls -la ai_training/04_final/
python build_dataset.py

# 3. 训练检查（小规模测试）
./train_lora.sh --base-model qwen2.5-coder-7b-instruct \
                --num-epochs 1 \
                --lora-r 4 \
                --max-len 1024

# 4. 评估检查
python evaluate_model.py --ft-model ../07_models/test-run

# 5. 完整流程验证（如果以上都通过）
./train_lora.sh --use-qlora --num-epochs 2
```

## 🚨 常见问题排查

### 训练失败
1. 检查数据集格式是否正确
2. 确认模型路径和权限
3. 检查内存/显存是否充足
4. 查看训练日志中的错误信息

### 评估异常
1. 确认Ollama服务正在运行
2. 检查模型是否已下载
3. 验证网络连接
4. 查看评估脚本错误输出

### 数据集问题
1. 检查JSONL文件格式
2. 确认文件编码为UTF-8
3. 验证必需字段存在
4. 检查数据样本数量

---

## 📞 获取帮助

如遇到问题，请：

1. 查看相关日志文件
2. 检查上述清单项目
3. 查阅 README.md 文档
4. 联系技术支持团队

**完成所有检查项后，您的LJWX Stock AI自学习体系就可以正常运行了！** 🎉