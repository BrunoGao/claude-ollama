"""
Claude-Ollama Fusion Framework - 核心配置模块
统一的模型、环境、配置管理
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any
from enum import Enum
import os
from pathlib import Path

class Environment(str, Enum):
    DEVELOPMENT = "development"
    TESTING = "testing"
    STAGING = "staging"
    PRODUCTION = "production"

class ModelProvider(str, Enum):
    OLLAMA = "ollama"
    CLAUDE = "claude"
    OPENAI = "openai"

@dataclass
class ModelConfig:
    """模型配置"""
    name: str
    provider: ModelProvider
    api_url: str
    api_key: Optional[str] = None
    temperature: float = 0.1
    max_tokens: int = 4096
    timeout: int = 300
    enabled: bool = True

@dataclass
class ClaudeConfig:
    """Claude 配置"""
    api_key: str = field(default_factory=lambda: os.getenv("CLAUDE_API_KEY", ""))
    base_url: str = "https://api.anthropic.com"
    model: str = "claude-3-sonnet-20240229"
    max_tokens: int = 4096
    temperature: float = 0.1

@dataclass
class OllamaConfig:
    """Ollama 配置"""
    base_url: str = "http://localhost:11434"
    default_model: str = "qwen2.5-coder:32b"
    timeout: int = 300
    retry_attempts: int = 3
    retry_delay: int = 2

@dataclass
class CacheConfig:
    """缓存配置"""
    enabled: bool = True
    redis_url: str = "redis://localhost:6379/1"
    ttl_seconds: int = 3600
    prefix: str = "claude_ollama:"

@dataclass
class MetricsConfig:
    """指标配置"""
    enabled: bool = True
    prometheus_port: int = 8090
    collection_interval: int = 30
    retention_days: int = 30

@dataclass
class LoggingConfig:
    """日志配置"""
    level: str = "INFO"
    format: str = "json"
    file_path: Optional[str] = None
    max_file_size: str = "100MB"
    backup_count: int = 5

@dataclass
class FusionConfig:
    """主配置类"""
    environment: Environment = Environment.DEVELOPMENT
    debug: bool = False

    # 模型配置
    claude: ClaudeConfig = field(default_factory=ClaudeConfig)
    ollama: OllamaConfig = field(default_factory=OllamaConfig)

    # 系统配置
    cache: CacheConfig = field(default_factory=CacheConfig)
    metrics: MetricsConfig = field(default_factory=MetricsConfig)
    logging: LoggingConfig = field(default_factory=LoggingConfig)

    # 工作流配置
    max_iterations: int = 3
    quality_threshold: float = 0.85
    auto_improvement: bool = True

    # 模型映射
    task_models: Dict[str, str] = field(default_factory=lambda: {
        "code_generation": "qwen2.5-coder:32b",
        "code_review": "qwen2.5-coder:32b",
        "requirements_analysis": "claude-3-sonnet-20240229",
        "documentation": "qwen2.5:32b",
        "testing": "deepseek-coder:33b",
        "refactoring": "qwen2.5-coder:32b"
    })

    @classmethod
    def from_env(cls) -> 'FusionConfig':
        """从环境变量加载配置"""
        return cls(
            environment=Environment(os.getenv("FUSION_ENV", "development")),
            debug=os.getenv("FUSION_DEBUG", "false").lower() == "true",

            claude=ClaudeConfig(
                api_key=os.getenv("CLAUDE_API_KEY", ""),
                base_url=os.getenv("CLAUDE_BASE_URL", "https://api.anthropic.com"),
                model=os.getenv("CLAUDE_MODEL", "claude-3-sonnet-20240229")
            ),

            ollama=OllamaConfig(
                base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
                default_model=os.getenv("OLLAMA_DEFAULT_MODEL", "qwen2.5-coder:32b")
            ),

            cache=CacheConfig(
                redis_url=os.getenv("REDIS_URL", "redis://localhost:6379/1")
            )
        )

    @classmethod
    def from_file(cls, config_path: str) -> 'FusionConfig':
        """从配置文件加载"""
        import json
        import yaml

        path = Path(config_path)
        if not path.exists():
            return cls()

        with open(path, 'r', encoding='utf-8') as f:
            if path.suffix.lower() == '.json':
                data = json.load(f)
            else:
                data = yaml.safe_load(f)

        return cls(**data)

# 预定义配置模板
DEVELOPMENT_CONFIG = FusionConfig(
    environment=Environment.DEVELOPMENT,
    debug=True,
    metrics=MetricsConfig(enabled=False),
    logging=LoggingConfig(level="DEBUG")
)

PRODUCTION_CONFIG = FusionConfig(
    environment=Environment.PRODUCTION,
    debug=False,
    cache=CacheConfig(enabled=True),
    metrics=MetricsConfig(enabled=True),
    logging=LoggingConfig(level="INFO", file_path="logs/fusion.log")
)

# 全局配置实例
_config: Optional[FusionConfig] = None

def get_config() -> FusionConfig:
    """获取全局配置"""
    global _config
    if _config is None:
        _config = FusionConfig.from_env()
    return _config

def set_config(config: FusionConfig):
    """设置全局配置"""
    global _config
    _config = config