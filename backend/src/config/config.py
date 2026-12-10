from functools import lru_cache

from pydantic import BaseModel, SecretStr
from typing import Literal
from pydantic_settings import BaseSettings, SettingsConfigDict
from src.config.aws import AwsConfig

from src.config.server import ServerConfig
from src.pkg.config import ConfigMixIn
from src.pkg.db import DatabaseConfig
from src.config.aws import AwsConfig


class Settings(BaseSettings):
    APP_ENV: str = "local"
    APP_NAME: str = "Agentify-backend"
    APP_URL: str = "0.0.0.0"
    APP_PORT: str = "8080"
    DB_USERNAME: str = "db_user"
    DB_PASSWORD: str = "db_password"
    DB_URL: str = "localhost"
    DB_PORT: str = "5432"
    DB_NAME: str = "db_name"
    REDIS_URL: str = "localhost"
    REDIS_PORT: str = "6379"
    REDIS_DB: int = 0
    REDIS_PASSWORD: str = ""
    AWS_URL: str = "http://localhost:4566"
    AWS_REGION: str = "ap-south-1"
    AWS_S3_REQUIREMENT_BUCKET: str = "requirements"
    LLM_PROVIDER: Literal["openai", "ollama"] = "ollama"
    LLM_MODEL: str = "qwen2.5-coder:7b"
    LLM_BASE_URL: str | None = "http://localhost:11434"
    LLM_API_KEY: SecretStr | None = None
    LLM_TEMPERATURE: float = 0.0
    LLM_TIMEOUT: float = 120.0

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    def get_db_config(self):
        return {
            "username": self.DB_USERNAME,
            "password": self.DB_PASSWORD,
            "database": self.DB_NAME,
            "url": self.DB_URL,
            "port": self.DB_PORT,
        }

    def get_server_config(self):
        return {
            "host": self.APP_URL,
            "port": self.APP_PORT,
            "auth": [
                {
                    "client_name": "agent   ",
                    "client_key": "agent_key",
                }
            ],
        }

    def get_aws_config(self):
        return {
            "s3": {
                "endpoint_url": self.AWS_URL,
                "requirement_bucket": self.AWS_S3_REQUIREMENT_BUCKET,
                "region": self.AWS_REGION,
            }
        }

    def get_redis_config(self):
        return {
            "host": self.REDIS_URL,
            "port": self.REDIS_PORT,
            "db": self.REDIS_DB,
            "password": self.REDIS_PASSWORD,
        }

    def get_llm_config(self) -> dict:
        return {
            "provider": self.LLM_PROVIDER,
            "model": self.LLM_MODEL,
            "base_url": self.LLM_BASE_URL,
            "api_key": self.LLM_API_KEY,
            "temperature": self.LLM_TEMPERATURE,
            "timeout": self.LLM_TIMEOUT,
        }


@lru_cache
def get_settings() -> Settings:
    return Settings()


class LLMConfig(BaseModel):
    provider: Literal["openai", "ollama"] = "ollama"
    model: str
    base_url: str | None = None
    api_key: SecretStr | None = None
    temperature: float = 0.0
    timeout: float = 120.0


class RedisConfig(BaseModel):
    host: str = "localhost"
    port: int = 6379
    db: int = 0
    password: SecretStr | None = None

    @property
    def url(self) -> str:
        credentials = ""

        if self.password:
            credentials = f":{self.password.get_secret_value()}@"

        return f"redis://{credentials}{self.host}:{self.port}/{self.db}"


from pydantic import BaseModel, Field


class CeleryConfig(BaseModel):
    task_serializer: str = "json"
    result_serializer: str = "json"
    accept_content: list[str] = Field(default_factory=lambda: ["json"])
    task_track_started: bool = True
    task_acks_late: bool = True
    worker_prefetch_multiplier: int = 1


class Config(BaseModel, ConfigMixIn):
    database: DatabaseConfig
    server: ServerConfig
    aws: AwsConfig
    redis: RedisConfig
    celery: CeleryConfig
    llm: LLMConfig
