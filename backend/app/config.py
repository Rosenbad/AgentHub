"""
集中配置管理（基于 pydantic-settings）

从环境变量或 .env 文件读取所有配置项，提供类型验证和默认值。

用法:
    from app.config import settings
    print(settings.llm_model)
"""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ── LLM ──
    llm_base_url: str = "http://localhost:11434"
    llm_model: str = "qwen3.5:9b"
    llm_api_key: str = ""

    # ── 搜索 ──
    search_engine: str = "auto"  # auto / bing / duckduckgo / tavily
    tavily_api_key: str = ""

    # ── API Key 认证 ──
    api_key: str = ""  # 明文密钥（开发用）
    api_key_file: str = ""  # 从文件读取密钥
    api_key_hash: str = ""  # SHA-256 哈希值（最安全）

    # ── CORS ──
    allow_origins: str = ""  # 逗号分隔，空字符串使用默认值

    # ── 沙箱 ──
    allow_local_execution: bool = False
    deploy_dir: str = ""  # 空字符串使用默认路径

    # ── 速率限制 ──
    rate_limit_enabled: bool = True
    rate_limit_requests: int = 60
    rate_limit_window_secs: int = 60
    rate_limit_chat_requests: int = 10
    rate_limit_stream_requests: int = 5

    # ── 日志 ──
    log_level: str = "INFO"
    log_file: str = ""
    log_max_bytes: int = 10 * 1024 * 1024
    log_backup_count: int = 5

    # ── 数据库 ──
    db_path: str = ""  # 空字符串使用默认路径

    # ── 服务器 ──
    server_host: str = "127.0.0.1"
    server_port: int = 8088

    @property
    def cors_origins(self) -> list[str]:
        """解析 CORS 允许的源列表"""
        if self.allow_origins == "*":
            return ["*"]
        if self.allow_origins:
            return [o.strip() for o in self.allow_origins.split(",") if o.strip()]
        # 默认：仅允许本地开发端口
        return [
            "http://localhost:3000",
            "http://127.0.0.1:3000",
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ]

    @property
    def cors_credentials(self) -> bool:
        """CORS 是否允许凭证（* 与 credentials=True 不可同用）"""
        return self.allow_origins != "*"

    @property
    def debug(self) -> bool:
        """是否为调试模式（基于日志级别判断）"""
        return self.log_level.upper() == "DEBUG"


# 全局单例
settings = Settings()
