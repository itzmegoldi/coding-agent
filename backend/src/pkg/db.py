# db package overriding sql alchemy BaseModel
import asyncio
import os
import ssl
from abc import ABCMeta, abstractmethod
from enum import Enum
from typing import Optional

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from psycopg.conninfo import make_conninfo
from psycopg_pool import AsyncConnectionPool
from pydantic import BaseModel as PydBaseModel
from sqlalchemy import (
    BigInteger,
    Column,
    MetaData,
    String,
    Table,
    create_engine,
)
from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import Session, declarative_base, sessionmaker


class DatabaseType(str, Enum):
    POSTGRES = "postgres"


class DbSslConfig(PydBaseModel):
    sslmode: str = "verify-full"
    cert_path: str


class DatabaseConfig(PydBaseModel):
    type: DatabaseType = DatabaseType.POSTGRES
    username: str
    password: str
    database: str
    url: str
    port: str
    ssl: Optional[DbSslConfig] = None


Base = declarative_base()


class BaseModel(Base):
    __abstract__ = True

    id = Column(String, primary_key=True)
    created_at = Column(BigInteger)
    updated_at = Column(BigInteger)
    deleted_at = Column(BigInteger, nullable=True, default=None)

    def dict(self):
        return {k: v for k, v in self.__dict__.items() if k != "_sa_instance_state"}


class IHandler(metaclass=ABCMeta):  # pragma: no cover

    @abstractmethod
    def get_session(self) -> Session:
        pass

    @abstractmethod
    async def get_async_session(self) -> AsyncSession:
        pass

    @abstractmethod
    async def get_checkpointer(self) -> AsyncPostgresSaver:
        pass

    @abstractmethod
    async def close_checkpointer(self) -> None:
        pass

    @abstractmethod
    async def close(self) -> None:
        pass


class PostgresDbHandler(IHandler):
    config: DatabaseConfig

    def __init__(self, config: DatabaseConfig) -> None:
        self.config = config
        self.__db_url = URL.create(
            drivername="postgresql",
            username=config.username,
            password=config.password,
            host=config.url,
            port=int(config.port),
            database=config.database,
        )

        self.__async_db_url = self.__db_url.set(
            drivername="postgresql+asyncpg",
        )
        connect_args: dict[str, str] = {
            "sslmode": "disable",
        }
        if config.ssl is not None:
            connect_args = {
                "sslmode": config.ssl.sslmode,
                "sslrootcert": f"{os.getcwd()}/{config.ssl.cert_path}",
            }

        self.engine = create_engine(
            self.__db_url,
            connect_args=connect_args,
        )
        async_connect_args = {}
        if config.ssl is not None:
            ssl_context = ssl.create_default_context(
                cafile=f"{os.getcwd()}/{config.ssl.cert_path}"
            )
            ssl_context.verify_mode = ssl.CERT_REQUIRED
            async_connect_args = {"ssl": ssl_context}
        self.async_engine = create_async_engine(
            self.__async_db_url, connect_args=async_connect_args
        )
        self.__session_local = sessionmaker(
            autocommit=False, autoflush=False, bind=self.engine
        )

        self.__checkpointer_pool: AsyncConnectionPool | None = None
        self.__checkpointer: AsyncPostgresSaver | None = None
        self.__checkpointer_lock = asyncio.Lock()

    def get_session(self) -> Session:
        return self.__session_local()

    async def get_async_session(self) -> AsyncSession:
        """Returns an asynchronous session."""
        return async_sessionmaker(
            expire_on_commit=True, bind=self.async_engine, class_=AsyncSession
        )()

    async def load_table(self, table_name) -> Table:
        return Table(
            table_name,
            MetaData(),
            autoload_with=self.engine,
        )

    async def get_checkpointer(self) -> AsyncPostgresSaver:
        """Returns the initialized LangGraph PostgreSQL checkpointer."""

        async with self.__checkpointer_lock:
            if self.__checkpointer is not None:
                return self.__checkpointer

            ssl_args = {}

            if self.config.ssl is not None:
                ssl_args = {
                    "sslmode": self.config.ssl.sslmode,
                    "sslrootcert": os.path.abspath(self.config.ssl.cert_path),
                }

            conninfo = make_conninfo(
                host=self.config.url,
                port=int(self.config.port),
                user=self.config.username,
                password=self.config.password,
                dbname=self.config.database,
                **ssl_args,
            )

            pool = AsyncConnectionPool(
                conninfo=conninfo,
                min_size=1,
                max_size=10,
                open=False,
                kwargs={
                    "autocommit": True,
                    "prepare_threshold": 0,
                },
            )

            try:
                await pool.open()

                checkpointer = AsyncPostgresSaver(pool)
                await checkpointer.setup()

                self.__checkpointer_pool = pool
                self.__checkpointer = checkpointer

                return checkpointer

            except Exception:
                await pool.close()
                raise

    async def close(self) -> None:
        """Close all database resources owned by this handler."""
        try:
            await self.close_checkpointer()
        finally:
            try:
                await self.async_engine.dispose()
            finally:
                self.engine.dispose()

    async def close_checkpointer(self) -> None:
        """Closes the LangGraph checkpointer connection pool."""

        async with self.__checkpointer_lock:
            pool = self.__checkpointer_pool

            try:
                if pool is not None:
                    await pool.close()
            finally:
                self.__checkpointer_pool = None
                self.__checkpointer = None
