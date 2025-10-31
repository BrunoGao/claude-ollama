"""
Claude-Ollama Fusion Engine v2 - 统一客户端
支持多模型、多提供商的统一调用接口
"""

import os
import json
import time
import requests
from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass
from enum import Enum

class ModelProvider(str, Enum):
    CLAUDE = "claude"
    OLLAMA = "ollama"
    OPENAI = "openai"

@dataclass
class ChatMessage:
    """聊天消息"""
    role: str  # "user", "assistant", "system"
    content: str
    metadata: Dict[str, Any] = None

@dataclass
class ChatResponse:
    """聊天响应"""
    content: str
    model: str
    provider: ModelProvider
    usage: Dict[str, Any] = None
    response_time: float = 0.0
    metadata: Dict[str, Any] = None

class BaseLLMClient(ABC):
    """LLM客户端基类"""

    def __init__(self, config: Dict[str, Any]):
        self.config = config

    @abstractmethod
    def chat(self, messages: List[ChatMessage], **kwargs) -> ChatResponse:
        """聊天接口"""
        pass

    @abstractmethod
    def list_models(self) -> List[str]:
        """列出可用模型"""
        pass

    @abstractmethod
    def health_check(self) -> bool:
        """健康检查"""
        pass

class ClaudeClient(BaseLLMClient):
    """Claude客户端"""

    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.api_key = config.get("claude", {}).get("api_key") or os.getenv("CLAUDE_API_KEY")
        self.base_url = config.get("claude", {}).get("base_url", "https://api.anthropic.com")
        self.default_model = config.get("claude", {}).get("model", "claude-3-sonnet-20240229")

    def chat(self, messages: List[ChatMessage], **kwargs) -> ChatResponse:
        """调用Claude API"""
        import subprocess

        start_time = time.time()

        try:
            # 使用Claude CLI调用
            prompt = messages[-1].content if messages else ""

            # 构建claude命令
            cmd = [
                "claude", "-p", prompt,
                "--output-format", "json",
                "--model", kwargs.get("model", self.default_model)
            ]

            # 执行命令
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=kwargs.get("timeout", 300)
            )

            if result.returncode != 0:
                raise Exception(f"Claude CLI调用失败: {result.stderr}")

            # 解析响应
            try:
                response_data = json.loads(result.stdout)
                content = response_data.get("result", result.stdout)
            except json.JSONDecodeError:
                content = result.stdout

            response_time = time.time() - start_time

            # 模拟使用信息（Claude CLI可能不提供）
            usage = {
                "input_tokens": len(prompt.encode('utf-8')) // 4,  # 粗略估算
                "output_tokens": len(content.encode('utf-8')) // 4
            }

            return ChatResponse(
                content=content,
                model=kwargs.get("model", self.default_model),
                provider=ModelProvider.CLAUDE,
                usage=usage,
                response_time=response_time
            )

        except subprocess.TimeoutExpired:
            raise Exception("Claude调用超时")
        except Exception as e:
            raise Exception(f"Claude调用失败: {str(e)}")

    def list_models(self) -> List[str]:
        """列出Claude可用模型"""
        return ["claude-3-opus-20240229", "claude-3-sonnet-20240229", "claude-3-haiku-20240307"]

    def health_check(self) -> bool:
        """Claude健康检查"""
        try:
            result = subprocess.run(["claude", "--version"], capture_output=True, text=True)
            return result.returncode == 0
        except:
            return False

class OllamaClient(BaseLLMClient):
    """Ollama客户端"""

    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.base_url = config.get("ollama", {}).get("base_url", "http://localhost:11434")
        self.default_model = config.get("ollama", {}).get("default_model", "qwen3-coder:30b")
        self.timeout = config.get("ollama", {}).get("timeout", 300)

    def chat(self, messages: List[ChatMessage], **kwargs) -> ChatResponse:
        """调用Ollama API"""
        start_time = time.time()

        # 选择模型
        model = kwargs.get("model", self.default_model)

        # 构建请求
        payload = {
            "model": model,
            "messages": [{"role": msg.role, "content": msg.content} for msg in messages],
            "stream": False,
            "options": {
                "temperature": kwargs.get("temperature", 0.1),
                "num_predict": kwargs.get("max_tokens", 8192)
            }
        }

        try:
            response = requests.post(
                f"{self.base_url}/api/chat",
                json=payload,
                timeout=self.timeout
            )
            response.raise_for_status()

            data = response.json()
            response_time = time.time() - start_time

            content = data.get("message", {}).get("content", "")
            usage = {
                "prompt_eval_count": data.get("prompt_eval_count", 0),
                "eval_count": data.get("eval_count", 0),
                "total_duration": data.get("total_duration", 0)
            }

            return ChatResponse(
                content=content,
                model=model,
                provider=ModelProvider.OLLAMA,
                usage=usage,
                response_time=response_time,
                metadata={
                    "done": data.get("done", True),
                    "created_at": data.get("created_at")
                }
            )

        except requests.exceptions.RequestException as e:
            raise Exception(f"Ollama API调用失败: {str(e)}")
        except Exception as e:
            raise Exception(f"Ollama调用失败: {str(e)}")

    def list_models(self) -> List[str]:
        """列出Ollama可用模型"""
        try:
            response = requests.get(f"{self.base_url}/api/tags", timeout=10)
            response.raise_for_status()

            data = response.json()
            models = [model["name"] for model in data.get("models", [])]
            return models

        except Exception as e:
            print(f"获取Ollama模型列表失败: {e}")
            return [self.default_model]

    def health_check(self) -> bool:
        """Ollama健康检查"""
        try:
            response = requests.get(f"{self.base_url}/api/tags", timeout=5)
            return response.status_code == 200
        except:
            return False

class ModelClient:
    """统一模型客户端"""

    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or {}
        self.claude_client = ClaudeClient(self.config)
        self.ollama_client = OllamaClient(self.config)

    def chat(self, messages: List[ChatMessage], provider: ModelProvider = ModelProvider.OLLAMA, **kwargs) -> ChatResponse:
        """统一聊天接口"""
        if provider == ModelProvider.CLAUDE:
            return self.claude_client.chat(messages, **kwargs)
        elif provider == ModelProvider.OLLAMA:
            return self.ollama_client.chat(messages, **kwargs)
        else:
            raise ValueError(f"不支持的模型提供商: {provider}")

    def list_models(self, provider: ModelProvider = None) -> Dict[str, List[str]]:
        """列出可用模型"""
        result = {}

        if provider is None or provider == ModelProvider.CLAUDE:
            try:
                result["claude"] = self.claude_client.list_models()
            except Exception as e:
                print(f"获取Claude模型失败: {e}")
                result["claude"] = []

        if provider is None or provider == ModelProvider.OLLAMA:
            try:
                result["ollama"] = self.ollama_client.list_models()
            except Exception as e:
                print(f"获取Ollama模型失败: {e}")
                result["ollama"] = []

        return result

    def health_check(self) -> Dict[str, bool]:
        """健康检查所有提供商"""
        return {
            "claude": self.claude_client.health_check(),
            "ollama": self.ollama_client.health_check()
        }

    def get_available_providers(self) -> List[ModelProvider]:
        """获取可用的提供商"""
        health_status = self.health_check()
        available = []

        if health_status.get("claude", False):
            available.append(ModelProvider.CLAUDE)

        if health_status.get("ollama", False):
            available.append(ModelProvider.OLLAMA)

        return available