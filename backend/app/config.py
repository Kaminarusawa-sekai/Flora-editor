import os
from dotenv import load_dotenv

load_dotenv()


class Settings:
    # Neo4j 配置
    NEO4J_URI: str = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    NEO4J_USER: str = os.getenv("NEO4J_USER", "neo4j")
    NEO4J_PASSWORD: str = os.getenv("NEO4J_PASSWORD", "password")

    # AI 提供商选择: dashscope | openai
    AI_PROVIDER: str = os.getenv("AI_PROVIDER", "dashscope")

    # DashScope (阿里云 Qwen) 配置
    DASHSCOPE_API_KEY: str = os.getenv("DASHSCOPE_API_KEY", "")
    DASHSCOPE_MODEL: str = os.getenv("DASHSCOPE_MODEL", "qwen-max")

    # OpenAI 配置 (兼容)
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    OPENAI_BASE_URL: str = os.getenv("OPENAI_BASE_URL", "")
    OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "gpt-4o")

    # 应用配置
    DEBUG: bool = os.getenv("DEBUG", "false").lower() == "true"


settings = Settings()
