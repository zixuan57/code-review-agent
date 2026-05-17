#!/usr/bin/env python3
"""
配置管理模块
集中管理所有配置项，支持环境变量覆盖
"""

import os
from typing import Optional
from dataclasses import dataclass, field


@dataclass
class Config:
    """应用配置类"""
    
    # OpenAI 配置
    openai_api_key: str = field(default_factory=lambda: os.getenv("OPENAI_API_KEY", ""))
    openai_model: str = field(default_factory=lambda: os.getenv("OPENAI_MODEL", "gpt-4"))
    openai_base_url: Optional[str] = field(default_factory=lambda: os.getenv("OPENAI_BASE_URL"))
    
    # GitHub 配置
    github_webhook_secret: str = field(default_factory=lambda: os.getenv("GITHUB_WEBHOOK_SECRET", ""))
    github_token: str = field(default_factory=lambda: os.getenv("GITHUB_TOKEN", ""))
    
    # GitLab 配置
    gitlab_webhook_secret: str = field(default_factory=lambda: os.getenv("GITLAB_WEBHOOK_SECRET", ""))
    gitlab_token: str = field(default_factory=lambda: os.getenv("GITLAB_TOKEN", ""))
    gitlab_base_url: str = field(default_factory=lambda: os.getenv("GITLAB_BASE_URL", "https://gitlab.com"))
    
    # 知识库配置
    knowledge_base_path: str = field(default_factory=lambda: os.getenv("KNOWLEDGE_BASE_PATH", "knowledge_base.db"))
    wiki_output_dir: str = field(default_factory=lambda: os.getenv("WIKI_OUTPUT_DIR", "wiki"))
    
    # 服务器配置
    host: str = field(default_factory=lambda: os.getenv("HOST", "0.0.0.0"))
    port: int = field(default_factory=lambda: int(os.getenv("PORT", "8000")))
    debug: bool = field(default_factory=lambda: os.getenv("DEBUG", "false").lower() == "true")
    
    # Agent 配置
    enable_security_agent: bool = field(default_factory=lambda: os.getenv("ENABLE_SECURITY_AGENT", "true").lower() == "true")
    enable_performance_agent: bool = field(default_factory=lambda: os.getenv("ENABLE_PERFORMANCE_AGENT", "true").lower() == "true")
    enable_style_agent: bool = field(default_factory=lambda: os.getenv("ENABLE_STYLE_AGENT", "true").lower() == "true")
    
    # 报告配置
    auto_post_comment: bool = field(default_factory=lambda: os.getenv("AUTO_POST_COMMENT", "true").lower() == "true")
    comment_template: str = field(default_factory=lambda: os.getenv("COMMENT_TEMPLATE", "detailed"))  # simple/detailed
    
    def validate(self) -> bool:
        """验证配置是否有效"""
        if not self.openai_api_key:
            raise ValueError("OPENAI_API_KEY 必须设置")
        
        # 至少启用一个 Agent
        if not any([
            self.enable_security_agent,
            self.enable_performance_agent,
            self.enable_style_agent
        ]):
            raise ValueError("至少启用一个 Agent")
        
        return True
    
    def to_dict(self) -> dict:
        """转换为字典（隐藏敏感信息）"""
        return {
            'openai_model': self.openai_model,
            'openai_base_url': self.openai_base_url,
            'host': self.host,
            'port': self.port,
            'debug': self.debug,
            'knowledge_base_path': self.knowledge_base_path,
            'wiki_output_dir': self.wiki_output_dir,
            'enable_security_agent': self.enable_security_agent,
            'enable_performance_agent': self.enable_performance_agent,
            'enable_style_agent': self.enable_style_agent,
            'auto_post_comment': self.auto_post_comment,
            'comment_template': self.comment_template,
        }
