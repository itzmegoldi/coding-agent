from functools import lru_cache

from pydantic import BaseModel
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
    AWS_URL: str = "http://localhost:4566"
    AWS_REGION: str = "ap-south-1"
    AWS_S3_REQUIREMENT_BUCKET: str = "requirements"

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


@lru_cache
def get_settings() -> Settings:
    return Settings()


class LlmProvider(BaseModel):
    provider_url: str
    api_key: str
    model_name: str


class Config(BaseModel, ConfigMixIn):
    database: DatabaseConfig
    server: ServerConfig
    aws: AwsConfig
