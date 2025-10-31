#!/usr/bin/env python3
"""
Claude-Ollama 一键式开发工具
彻底简化的 AI 协作开发体验

使用方法:
  python co_dev.py "创建一个贪吃蛇游戏"
  python co_dev.py "开发一个待办事项应用" --output=todo_app
  python co_dev.py --help
"""

import argparse
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional, Tuple

class OllamaManager:
    """Ollama 服务管理器"""

    def __init__(self):
        self.ollama_url = "http://localhost:11434"
        self.default_model = "qwen2.5-coder:32b"

    def check_service(self) -> bool:
        """检查 Ollama 服务是否运行"""
        try:
            import requests
            response = requests.get(f"{self.ollama_url}/api/tags", timeout=5)
            return response.status_code == 200
        except:
            return False

    def start_service(self) -> bool:
        """启动 Ollama 服务"""
        try:
            print("🚀 启动 Ollama 服务...")
            # macOS 使用 brew 安装的 ollama
            subprocess.Popen(["ollama", "serve"],
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL)

            # 等待服务启动
            for i in range(30):  # 最多等待30秒
                if self.check_service():
                    print("✅ Ollama 服务已启动")
                    return True
                time.sleep(1)

            print("❌ Ollama 服务启动失败")
            return False
        except FileNotFoundError:
            print("❌ 未找到 ollama 命令，请先安装 Ollama")
            print("   安装方法: curl -fsSL https://ollama.ai/install.sh | sh")
            return False

    def get_available_models(self) -> list:
        """获取可用模型列表"""
        try:
            import requests
            response = requests.get(f"{self.ollama_url}/api/tags", timeout=5)
            if response.status_code == 200:
                data = response.json()
                return [model["name"] for model in data.get("models", [])]
        except:
            pass
        return []

    def call_ollama(self, prompt: str, model: str = None) -> Optional[str]:
        """调用 Ollama API 并返回解析后的内容"""
        if not model:
            model = self.default_model

        try:
            import requests
            payload = {
                "model": model,
                "messages": [{"role": "user", "content": prompt}],
                "stream": False,
                "options": {"temperature": 0.1}
            }

            print(f"🤖 调用模型: {model}")
            start_time = time.time()

            response = requests.post(f"{self.ollama_url}/api/chat",
                                   json=payload, timeout=300)
            duration = time.time() - start_time

            if response.status_code == 200:
                data = response.json()
                content = data["message"]["content"]
                print(f"✅ 生成完成，耗时 {duration:.1f}秒，长度: {len(content)} 字符")
                return content
            else:
                print(f"❌ API 错误: {response.status_code}")
                return None

        except Exception as e:
            print(f"❌ 调用失败: {str(e)}")
            return None

class ContentExtractor:
    """内容提取和清理器"""

    @staticmethod
    def extract_code_blocks(content: str, language: str = "html") -> str:
        """从生成内容中提取代码块"""
        # 尝试多种代码块格式
        patterns = [
            rf"```{language}\s*\n(.*?)\n```",
            rf"```{language}\s*\n(.*?)(?=```|\Z)",
            r"```\s*\n(.*?)\n```",
            r"<!DOCTYPE html>.*</html>",  # 直接匹配HTML
        ]

        for pattern in patterns:
            match = re.search(pattern, content, re.DOTALL | re.IGNORECASE)
            if match:
                return match.group(1).strip()

        # 如果没有找到代码块，尝试直接提取主要内容
        lines = content.split('\n')
        code_lines = []
        in_code = False

        for line in lines:
            if any(marker in line for marker in ['<!DOCTYPE', '<html', '<head>', '<body', 'function', 'class ']):
                in_code = True
            if in_code:
                code_lines.append(line)
            if line.strip() == '</html>' and in_code:
                break

        return '\n'.join(code_lines) if code_lines else content

    @staticmethod
    def detect_file_type(content: str) -> str:
        """自动检测文件类型"""
        content_lower = content.lower()

        if '<!doctype html' in content_lower or '<html' in content_lower:
            return '.html'
        elif 'public class ' in content_lower or 'import java' in content_lower:
            return '.java'
        elif 'using System' in content_lower or 'namespace ' in content_lower:
            return '.cs'
        elif 'def ' in content_lower and 'import ' in content_lower:
            return '.py'
        elif 'function ' in content_lower or 'const ' in content_lower:
            return '.js'
        elif '#include' in content_lower or 'int main(' in content_lower:
            return '.cpp'
        else:
            return '.txt'

class ProjectManager:
    """项目管理器"""

    def __init__(self, base_dir: str = "generated_projects"):
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(exist_ok=True)

    def create_project(self, name: str, content: str, file_type: str = None) -> Path:
        """创建项目文件"""
        if not file_type:
            file_type = ContentExtractor.detect_file_type(content)

        # 清理项目名称
        clean_name = re.sub(r'[^\w\-_.]', '_', name)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        project_dir = self.base_dir / f"{clean_name}_{timestamp}"
        project_dir.mkdir(exist_ok=True)

        # 主文件
        main_file = project_dir / f"main{file_type}"
        with open(main_file, 'w', encoding='utf-8') as f:
            f.write(content)

        # 创建项目信息
        project_info = {
            "name": name,
            "created_at": datetime.now().isoformat(),
            "file_type": file_type,
            "file_size": len(content),
            "main_file": str(main_file)
        }

        info_file = project_dir / "project_info.json"
        with open(info_file, 'w', encoding='utf-8') as f:
            json.dump(project_info, f, indent=2, ensure_ascii=False)

        print(f"📁 项目创建: {project_dir}")
        print(f"📄 主文件: {main_file}")

        return project_dir

class ClaudeOllamaDev:
    """主要的 Claude-Ollama 开发工具"""

    def __init__(self):
        self.ollama = OllamaManager()
        self.extractor = ContentExtractor()
        self.project_manager = ProjectManager()

    def generate_smart_prompt(self, user_request: str) -> str:
        """根据用户请求生成智能提示词"""
        return f"""
你是一个专业的前端和全栈开发工程师。请根据以下用户需求，创建一个完整、可运行的项目。

用户需求: {user_request}

要求:
1. 创建单个文件包含所有必要的代码（HTML、CSS、JavaScript）
2. 确保代码可以直接运行，功能完整
3. 使用现代技术和最佳实践
4. 添加美观的界面设计和用户体验
5. 包含必要的错误处理和边界情况
6. 如果是Web应用，确保响应式设计
7. 添加适当的注释说明关键功能

请生成完整的代码，不要使用占位符或注释说明"这里需要实现什么功能"，而是直接实现所有功能。
输出格式: 直接输出完整代码，不需要额外的解释说明。
"""

    def validate_result(self, content: str) -> Tuple[bool, str]:
        """验证生成结果的质量"""
        issues = []

        # 基本检查
        if len(content) < 100:
            issues.append("内容过短，可能不完整")

        if content.count('<') < 5 and 'function' not in content:
            issues.append("缺少代码结构")

        # 常见问题检查
        if 'TODO' in content or 'FIXME' in content:
            issues.append("包含未完成的标记")

        if 'console.log' in content and content.count('console.log') > 5:
            issues.append("调试代码过多")

        if issues:
            return False, "; ".join(issues)

        return True, "验证通过"

    def develop(self, user_request: str, output_name: str = None,
                model: str = None, iterations: int = 1) -> Optional[Path]:
        """主要的开发流程"""
        print("🚀 Claude-Ollama 一键式开发工具")
        print("="*50)
        print(f"📝 用户需求: {user_request}")

        # 1. 检查并启动 Ollama
        if not self.ollama.check_service():
            if not self.ollama.start_service():
                return None

        # 2. 选择模型
        available_models = self.ollama.get_available_models()
        if model and model not in available_models:
            print(f"⚠️  模型 {model} 不可用，使用默认模型")
            model = None

        if not model:
            # 智能选择模型
            coding_models = [m for m in available_models if 'coder' in m or 'code' in m]
            model = coding_models[0] if coding_models else available_models[0] if available_models else self.ollama.default_model

        print(f"🤖 使用模型: {model}")

        # 3. 生成提示词
        prompt = self.generate_smart_prompt(user_request)

        # 4. 调用模型生成内容
        for attempt in range(iterations):
            if attempt > 0:
                print(f"🔄 第 {attempt + 1} 次尝试...")

            content = self.ollama.call_ollama(prompt, model)
            if not content:
                continue

            # 5. 提取和处理内容
            extracted_content = self.extractor.extract_code_blocks(content)

            # 6. 验证结果
            is_valid, message = self.validate_result(extracted_content)

            if is_valid:
                print(f"✅ {message}")

                # 7. 创建项目
                project_name = output_name or user_request[:50]
                project_path = self.project_manager.create_project(
                    project_name, extracted_content
                )

                # 8. 生成使用说明
                self.generate_usage_guide(project_path, user_request)

                print(f"\n🎉 开发完成！")
                print(f"📂 项目路径: {project_path}")
                print(f"💡 使用方法: open {project_path}/main.html")

                return project_path
            else:
                print(f"⚠️  验证失败: {message}")
                if attempt < iterations - 1:
                    prompt += f"\n\n注意：上次生成的代码有以下问题需要修复：{message}。请生成完整可用的代码。"

        print("❌ 开发失败，请检查需求或更换模型")
        return None

    def generate_usage_guide(self, project_path: Path, original_request: str):
        """生成使用说明"""
        guide = f"""# 使用说明

## 项目信息
- 原始需求: {original_request}
- 创建时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
- 开发方式: Claude-Ollama AI 协作开发

## 快速开始

### 方法1: 直接打开
```bash
open main.html
```

### 方法2: 使用本地服务器
```bash
# Python 3
python -m http.server 8000

# Node.js
npx serve .

# 然后访问 http://localhost:8000
```

## 功能特性
- ✅ 完整实现用户需求
- ✅ 响应式设计
- ✅ 现代化界面
- ✅ 最佳实践代码

## 技术栈
- HTML5 + CSS3 + JavaScript
- 现代前端技术
- AI 辅助开发

## 支持与反馈
如有问题或需要改进，请使用 Claude-Ollama 开发工具继续迭代。
"""

        guide_file = project_path / "README.md"
        with open(guide_file, 'w', encoding='utf-8') as f:
            f.write(guide)

def main():
    """命令行入口"""
    parser = argparse.ArgumentParser(
        description="Claude-Ollama 一键式开发工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例用法:
  python co_dev.py "创建一个贪吃蛇游戏"
  python co_dev.py "开发一个待办事项应用" --output=todo_app
  python co_dev.py "写一个计算器应用" --model=qwen2.5-coder:32b
  python co_dev.py "制作一个个人博客" --iterations=3
        """
    )

    parser.add_argument("request", nargs="?", help="开发需求描述")
    parser.add_argument("--output", "-o", help="输出项目名称")
    parser.add_argument("--model", "-m", help="指定使用的模型")
    parser.add_argument("--iterations", "-i", type=int, default=1, help="重试次数")
    parser.add_argument("--list-models", action="store_true", help="列出可用模型")
    parser.add_argument("--status", action="store_true", help="检查系统状态")

    args = parser.parse_args()

    dev = ClaudeOllamaDev()

    if args.list_models:
        print("🤖 可用模型列表:")
        models = dev.ollama.get_available_models()
        if models:
            for i, model in enumerate(models, 1):
                print(f"  {i}. {model}")
        else:
            print("  没有可用模型，请确保 Ollama 正在运行")
        return

    if args.status:
        print("🔍 系统状态检查:")
        ollama_status = "✅ 运行中" if dev.ollama.check_service() else "❌ 未运行"
        print(f"  Ollama 服务: {ollama_status}")

        if dev.ollama.check_service():
            models = dev.ollama.get_available_models()
            print(f"  可用模型数: {len(models)}")
        return

    if not args.request:
        parser.print_help()
        return

    # 执行开发流程
    result = dev.develop(
        user_request=args.request,
        output_name=args.output,
        model=args.model,
        iterations=args.iterations
    )

    if result:
        print(f"\n🎊 开发成功！项目已保存到: {result}")
        sys.exit(0)
    else:
        print(f"\n❌ 开发失败")
        sys.exit(1)

if __name__ == "__main__":
    main()