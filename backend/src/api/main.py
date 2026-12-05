from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI
from pydantic import BaseModel

from src.api.deps import ErrorMiddleware, LoggerInitMiddleware, get_client
from src.builder.helper import fetch_config_and_build_services, fetch_pydantic_config
from src.pkg import logging
from src.api.v1 import router as v1_router

logging.configure_logger(
    default_logger_names=[
        "root",
        "fastapi",
        "uvicorn",
        "uvicorn.error",
        "uvicorn.access",
    ]
)
logger = logging.get_logger()


@asynccontextmanager
async def lifespan(_: FastAPI):
    fetch_config_and_build_services()
    yield


app = FastAPI(lifespan=lifespan)


class HealthCheckModel(BaseModel):
    status: str


@app.get("/health-check/", response_model=HealthCheckModel)
def health_check():
    return {"status": "ok"}


app.add_middleware(middleware_class=ErrorMiddleware)
app.add_middleware(middleware_class=LoggerInitMiddleware)

app.include_router(router=v1_router)

if __name__ == "__main__":
    cfg = fetch_pydantic_config()
    uvicorn.run(app, host=cfg.server.host, port=cfg.server.port, log_config=None)
