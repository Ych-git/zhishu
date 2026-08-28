"""集中配置管理 — 所有环境变量通过 Pydantic Settings 加载"""

import os
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

_project_env = Path(__file__).resolve().parents[2] / ".env"
_container_env = Path(__file__).resolve().parents[1] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(_project_env if _project_env.exists() else _container_env),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # 应用
    APP_NAME: str = "zhishu"
    APP_ENV: str = "development"
    DEBUG: bool = True

    # 数据库
    DATABASE_URL: str = "mysql+aiomysql://zhishu_dev:zhishu_dev_pass@localhost:3306/zhishu_dev"

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"

    # Elasticsearch
    ELASTICSEARCH_URL: str = "http://localhost:9200"

    # JWT
    JWT_SECRET: str = "zhishu-dev-secret-key-change-in-production"
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_EXPIRE_MINUTES: int = 120
    JWT_REFRESH_EXPIRE_DAYS: int = 7

    # CORS
    CORS_ORIGINS: list[str] = [
        "http://localhost:5173",
        "http://localhost:5174",
        "http://localhost:5175",
        "http://localhost:3000",
    ]

    # OSS（开发环境使用本地存储）
    OSS_ENDPOINT: str = ""
    OSS_ACCESS_KEY: str = ""
    OSS_SECRET_KEY: str = ""
    OSS_BUCKET: str = "zhishu"

    # AI/RAG stack
    AI_MODE: str = "mock"
    DEEPSEEK_API_KEY: str = ""
    DEEPSEEK_BASE_URL: str = "https://api.deepseek.com/v1"
    DEEPSEEK_MODEL: str = "deepseek-chat"
    SILICONFLOW_API_KEY: str = ""
    SILICONFLOW_BASE_URL: str = "https://api.siliconflow.cn/v1"
    EMBEDDING_MODEL: str = "BAAI/bge-m3"
    RAG_VECTOR_STORE: str = "chroma"
    CHROMA_MODE: str = "persistent"  # persistent | http
    CHROMA_PATH: str = "data/chroma"
    CHROMA_HOST: str = "localhost"
    CHROMA_PORT: int = 8001
    CHROMA_SSL: bool = False
    CHROMA_COLLECTION: str = "zhishu_knowledge_bge_m3_v1"
    RAG_TOP_K: int = 5
    RAG_CHUNK_SIZE: int = 512
    RAG_CHUNK_OVERLAP: int = 64
    RAG_INDEX_VERSION: str = "v1"

    CELERY_BROKER_URL: str = "amqp://guest:guest@localhost:5672//"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/1"
    OUTBOX_LOCK_SECONDS: int = 60
    OUTBOX_MAX_ATTEMPTS: int = 10

    # 支付
    PAY_ENV: str = "mock"
    PAY_WECHAT_APPID: str = ""
    PAY_WECHAT_MCH_ID: str = ""
    PAY_WECHAT_KEY: str = ""
    PAY_WECHAT_NOTIFY_URL: str = ""
    PAY_ALIPAY_APPID: str = ""
    PAY_ALIPAY_PRIVATE_KEY: str = ""
    PAY_ALIPAY_PUBLIC_KEY: str = ""
    PAY_ALIPAY_NOTIFY_URL: str = ""

    # 短信服务（阿里云 Dypnsapi）
    SMS_ENABLED: bool = False  # 开发环境默认关闭，验证码走 Mock
    SMS_ACCESS_KEY_ID: str = ""
    SMS_ACCESS_KEY_SECRET: str = ""
    SMS_SIGN_NAME: str = "智枢平台"
    SMS_TEMPLATE_CODE: str = ""
    SMS_ENDPOINT: str = "dypnsapi.aliyuncs.com"
    SMS_CODE_COOLDOWN: int = 60  # 重复发送间隔（秒）
    SMS_CODE_TTL: int = 300  # 验证码有效期（秒）

    # 追加报价超时（秒）
    ADDITIONAL_QUOTATION_EXPIRE: int = 86400

    # 文件上传 — 相对路径自动解析为 backend/uploads/
    UPLOAD_DIR: str = "uploads"
    MAX_UPLOAD_SIZE: int = 52428800  # 50MB

    @property
    def UPLOAD_DIR_ABS(self) -> str:
        """解析为绝对路径，无论从哪个目录启动 uvicorn"""
        if os.path.isabs(self.UPLOAD_DIR):
            return self.UPLOAD_DIR
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        return os.path.join(base, self.UPLOAD_DIR)

    @property
    def is_development(self) -> bool:
        return self.APP_ENV == "development"

    # 支付回调 IP 白名单（逗号分隔，生产环境强制）
    PAY_CALLBACK_IP_WHITELIST: str = ""  # e.g. "10.0.0.1,10.0.0.2"

    @property
    def is_pay_mock(self) -> bool:
        return self.PAY_ENV in ("mock", "sandbox")

    @property
    def is_ai_mock(self) -> bool:
        # Production must fail/degrade when credentials are missing; never hide a bad deployment as Mock.
        return self.AI_MODE == "mock"

    @property
    def chroma_path_abs(self) -> str:
        path = Path(self.CHROMA_PATH)
        if not path.is_absolute():
            path = Path(__file__).resolve().parents[1] / path
        return str(path)

@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
