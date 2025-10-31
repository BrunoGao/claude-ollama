"""
Claude-Ollama Fusion Framework - 统一 API 客户端
支持多模型、多环境的统一调用接口
"""

import asyncio
import json
import time
from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass
import requests
from .config import get_config, ModelProvider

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
    """LLM 客户端基类"""

    def __init__(self, config):
        self.config = config

    @abstractmethod
    async def chat(self, messages: List[ChatMessage], **kwargs) -> ChatResponse:
        """异步聊天接口"""
        pass

    @abstractmethod
    def chat_sync(self, messages: List[ChatMessage], **kwargs) -> ChatResponse:
        """同步聊天接口"""
        pass

    @abstractmethod
    def list_models(self) -> List[str]:
        """列出可用模型"""
        pass

    @abstractmethod
    def health_check(self) -> bool:
        """健康检查"""
        pass

class OllamaClient(BaseLLMClient):
    """Ollama 客户端"""

    def __init__(self, config):
        super().__init__(config)
        self.base_url = config.ollama.base_url
        self.default_model = config.ollama.default_model
        self.timeout = config.ollama.timeout
        self.retry_attempts = config.ollama.retry_attempts

    def _format_messages(self, messages: List[ChatMessage]) -> List[Dict[str, str]]:
        """格式化消息"""
        return [{"role": msg.role, "content": msg.content} for msg in messages]

    async def chat(self, messages: List[ChatMessage], model: str = None, **kwargs) -> ChatResponse:
        """异步聊天"""
        import aiohttp
        import json

        model = model or self.default_model
        payload = {
            "model": model,
            "messages": self._format_messages(messages),
            "stream": False,
            "options": {
                "temperature": kwargs.get("temperature", 0.1),
                "max_tokens": kwargs.get("max_tokens", 4096)
            }
        }

        start_time = time.time()

        for attempt in range(self.retry_attempts):
            try:
                async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=self.timeout)) as session:
                    async with session.post(f"{self.base_url}/api/chat", json=payload) as response:
                        if response.status == 200:
                            data = await response.json()
                            response_time = time.time() - start_time

                            return ChatResponse(
                                content=data["message"]["content"],
                                model=model,
                                provider=ModelProvider.OLLAMA,
                                response_time=response_time,
                                metadata={"attempt": attempt + 1}
                            )
                        else:
                            error_text = await response.text()
                            raise Exception(f"Ollama API error: {response.status} - {error_text}")

            except Exception as e:
                if attempt == self.retry_attempts - 1:
                    raise
                await asyncio.sleep(self.config.ollama.retry_delay)

    def chat_sync(self, messages: List[ChatMessage], model: str = None, **kwargs) -> ChatResponse:
        """同步聊天"""
        model = model or self.default_model
        payload = {
            "model": model,
            "messages": self._format_messages(messages),
            "stream": False,
            "options": {
                "temperature": kwargs.get("temperature", 0.1),
                "max_tokens": kwargs.get("max_tokens", 4096)
            }
        }

        start_time = time.time()

        for attempt in range(self.retry_attempts):
            try:
                response = requests.post(f"{self.base_url}/api/chat",
                                       json=payload,
                                       timeout=self.timeout)

                if response.status_code == 200:
                    data = response.json()
                    response_time = time.time() - start_time

                    return ChatResponse(
                        content=data["message"]["content"],
                        model=model,
                        provider=ModelProvider.OLLAMA,
                        response_time=response_time,
                        usage=data.get("usage", {}),
                        metadata={"attempt": attempt + 1}
                    )
                else:
                    raise Exception(f"Ollama API error: {response.status} - {response.text}")

            except Exception as e:
                if attempt == self.retry_attempts - 1:
                    raise Exception(f"Failed after {self.retry_attempts} attempts: {str(e)}")
                time.sleep(self.config.ollama.retry_delay)

    def list_models(self) -> List[str]:
        """列出可用模型"""
        try:
            response = requests.get(f"{self.base_url}/api/tags", timeout=10)
            if response.status_code == 200:
                data = response.json()
                return [model["name"] for model in data.get("models", [])]
        except:
            pass
        return []

    def health_check(self) -> bool:
        """健康检查"""
        try:
            response = requests.get(f"{self.base_url}/api/tags", timeout=5)
            return response.status_code == 200
        except:
            return False

class ClaudeClient(BaseLLMClient):
    """Claude 客户端"""

    def __init__(self, config):
        super().__init__(config)
        self.api_key = config.claude.api_key
        self.base_url = config.claude.base_url
        self.model = config.claude.model
        self.max_tokens = config.claude.max_tokens

    def _format_messages(self, messages: List[ChatMessage]) -> List[Dict[str, str]]:
        """格式化 Claude 消息"""
        formatted = []
        system_message = None

        for msg in messages:
            if msg.role == "system":
                system_message = msg.content
            else:
                formatted.append({"role": msg.role, "content": msg.content})

        return formatted, system_message

    async def chat(self, messages: List[ChatMessage], **kwargs) -> ChatResponse:
        """异步聊天（暂时使用同步版本）"""
        return self.chat_sync(messages, **kwargs)

    def chat_sync(self, messages: List[ChatMessage], **kwargs) -> ChatResponse:
        """同步聊天"""
        import anthropic

        client = anthropic.Anthropic(api_key=self.api_key)
        formatted_messages, system_message = self._format_messages(messages)

        start_time = time.time()

        try:
            response = client.messages.create(
                model=self.model,
                max_tokens=kwargs.get("max_tokens", self.max_tokens),
                temperature=kwargs.get("temperature", 0.1),
                system=system_message,
                messages=formatted_messages
            )

            response_time = time.time() - start_time

            return ChatResponse(
                content=response.content[0].text,
                model=self.model,
                provider=ModelProvider.CLAUDE,
                response_time=response_time,
                usage={
                    "input_tokens": response.usage.input_tokens,
                    "output_tokens": response.usage.output_tokens
                }
            )

        except Exception as e:
            raise Exception(f"Claude API error: {str(e)}")

    def list_models(self) -> List[str]:
        """列出可用模型"""
        return [
            "claude-3-opus-20240229",
            "claude-3-sonnet-20240229",
            "claude-3-haiku-20240307"
        ]

    def health_check(self) -> bool:
        """健康检查"""
        try:
            import anthropic
            client = anthropic.Anthropic(api_key=self.api_key)
            # 简单的健康检查
            return bool(self.api_key)
        except:
            return False

class MultiProviderClient:
    """多提供商客户端管理器"""

    def __init__(self, config=None):
        self.config = config or get_config()
        self._clients = {}
        self._initialize_clients()

    def _initialize_clients(self):
        """初始化客户端"""
        # 初始化 Ollama 客户端
        if self.config.ollama.base_url:
            self._clients[ModelProvider.OLLAMA] = OllamaClient(self.config)

        # 初始化 Claude 客户端
        if self.config.claude.api_key:
            self._clients[ModelProvider.CLAUDE] = ClaudeClient(self.config)

    def get_client(self, provider: ModelProvider) -> BaseLLMClient:
        """获取指定提供商的客户端"""
        if provider not in self._clients:
            raise ValueError(f"Client for provider {provider} not initialized")
        return self._clients[provider]

    def get_available_providers(self) -> List[ModelProvider]:
        """获取可用的提供商"""
        available = []
        for provider, client in self._clients.items():
            if client.health_check():
                available.append(provider)
        return available

    def chat(self, messages: List[ChatMessage], provider: ModelProvider = None, **kwargs) -> ChatResponse:
        """聊天接口"""
        if provider is None:
            # 自动选择可用的提供商
            available = self.get_available_providers()
            if not available:
                raise Exception("No available providers")
            provider = available[0]

        client = self.get_client(provider)
        return client.chat_sync(messages, **kwargs)

    async def chat_async(self, messages: List[ChatMessage], provider: ModelProvider = None, **kwargs) -> ChatResponse:
        """异步聊天接口"""
        if provider is None:
            available = self.get_available_providers()
            if not available:
                raise Exception("No available providers")
            provider = available[0]

        client = self.get_client(provider)
        return await client.chat(messages, **kwargs)

    def health_check(self) -> Dict[ModelProvider, bool]:
        """所有客户端健康检查"""
        status = {}
        for provider, client in self._clients.items():
            status[provider] = client.health_check()
        return status

    def list_all_models(self) -> Dict[ModelProvider, List[str]]:
        """列出所有提供商的模型"""
        models = {}
        for provider, client in self._clients.items():
            try:
                models[provider] = client.list_models()
            except:
                models[provider] = []
        return models

# 全局客户端实例
_client: Optional[MultiProviderClient] = None

def get_client() -> MultiProviderClient:
    """获取全局客户端"""
    global _client
    if _client is None:
        _client = MultiProviderClient()
    return _client

def set_client(client: MultiProviderClient):
    """设置全局客户端"""
    global _client
    _client = client