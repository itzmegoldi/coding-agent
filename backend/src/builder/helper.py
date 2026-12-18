import os

from src.builder import Clients, set_clients, set_config, set_services
from src.builder.services import Services
from src.builder.repositories import Repositories
from src.config.config import Config, get_settings
from src.pkg import logging
from src.clients.document_extractor import DocumentExtractor

logger = logging.get_logger()


def fetch_yaml_config() -> Config:
    config_path = os.path.join(os.getcwd(), "config/")
    app_env = os.environ.get("APP_ENV", "local")
    logger.info(f"Loading file from {app_env} present at {config_path}")
    return Config.from_yaml(
        config_path,
        app_env,
    )


def fetch_pydantic_config() -> Config:
    settings = get_settings()
    config = {
        "server": settings.get_server_config(),
        "database": settings.get_db_config(),
        "aws": settings.get_aws_config(),
        "redis": settings.get_redis_config(),
        "celery": {},
        "llm": settings.get_llm_config(),
    }
    return Config.from_pydantic_settings(config)


def build_all_clients(config: Config) -> Clients:
    # TODO: add clients here //NOSONAR
    return (
        Clients()
        .with_pg_db_handler(config=config)
        .with_s3_client(config=config)
        .with_redis_client(config=config)
        .with_llm_provider(config=config)
    )


def build_all_repositories(clients: Clients) -> Repositories:
    return (
        Repositories()
        .with_process_repository(
            db_handler=clients.db_handler,
        )
        .with_process_input_repository(clients.db_handler)
        .with_requirement_repository(clients.db_handler)
        .with_workflow_run_repository(clients.db_handler)
        .with_workflow_stage_execution_repository(clients.db_handler)
        .with_outbox_event_repository(db_handler=clients.db_handler)
    )


def build_all_services(
    clients: Clients,
    repositories: Repositories,
) -> Services:
    services = (
        Services()
        .with_process_service(
            process_repository=repositories.process_repository,
        )
        .with_process_input_service(
            process_repository=repositories.process_repository,
            process_input_repository=repositories.process_input_repository,
            s3_client=clients.s3_client,
        )
        .with_requirement_service(
            repositories.process_repository,
            repositories.requirement_repository,
        )
        .with_document_service(
            s3_client=clients.s3_client,
            document_extractor=DocumentExtractor(),
        )
    )

    services = services.with_workflow_service(
        db_handler=clients.db_handler,
        llm=clients.llm,
        requirement_service=services.requirement_service,
        workflow_stage_execution_repository=(
            repositories.workflow_stage_execution_repository
        ),
    )
    services = services.with_workflow_execution_service(
        workflow_service=services.workflow_service,
        workflow_stage_execution_repository=(
            repositories.workflow_stage_execution_repository
        ),
    )

    return services


def fetch_config_and_build_services():
    cfg = fetch_pydantic_config()
    clients = build_all_clients(config=cfg)
    repositories = build_all_repositories(clients)
    svc = build_all_services(clients, repositories)
    set_config(cfg)
    set_clients(clients)
    set_services(svc)
