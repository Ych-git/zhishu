"""集中配置管理 — 所有环境变量通过 Pydantic Settings 加载"""

import os
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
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

    # RabbitMQ
    RABBITMQ_URL: str = "amqp://guest:guest@localhost:5672/"
    RABBITMQ_CONNECT_TIMEOUT: float = 1.0
    RABBITMQ_RETRY_COOLDOWN: float = 30.0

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

    # Dify AI
    DIFY_MODE: str = "mock"  # "mock" | "cloud"
    DIFY_BASE_URL: str = "https://api.dify.ai/v1"
    DIFY_API_KEY_DIAGNOSIS: str = ""
    DIFY_API_KEY_RAG: str = ""
    DIFY_API_KEY_SUMMARY: str = ""
    DIFY_TIMEOUT: int = 60  # 同步阻塞调用超时（秒）
    DIFY_STREAM_TIMEOUT: int = 120  # SSE 流式调用超时（秒）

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
    def is_dify_mock(self) -> bool:
        return self.DIFY_MODE == "mock"

    @property
    def dify_api_keys(self) -> dict[str, str]:
        """返回 {workflow_name: api_key} 映射"""
        return {
            "diagnosis": self.DIFY_API_KEY_DIAGNOSIS,
            "rag": self.DIFY_API_KEY_RAG,
            "summary": self.DIFY_API_KEY_SUMMARY,
        }


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
