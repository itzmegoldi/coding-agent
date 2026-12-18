from unittest.mock import AsyncMock, MagicMock

import pytest

from src.models.workflow_run import WorkflowRunModel
from src.repositories.workflow_run import WorkflowRunRepository


@pytest.fixture
def db_session():
    session = MagicMock()
    session.__aenter__ = AsyncMock(return_value=session)
    session.__aexit__ = AsyncMock(return_value=False)
    session.flush = AsyncMock()
    session.refresh = AsyncMock()
    session.execute = AsyncMock()

    transaction = MagicMock()
    transaction.__aenter__ = AsyncMock(return_value=transaction)
    transaction.__aexit__ = AsyncMock(return_value=False)
    session.begin.return_value = transaction

    return session


@pytest.fixture
def db_handler(db_session):
    handler = MagicMock()
    handler.get_async_session = AsyncMock(return_value=db_session)
    return handler


@pytest.fixture
def repository(db_handler):
    return WorkflowRunRepository(db_handler=db_handler)


@pytest.fixture
def workflow_run():
    return WorkflowRunModel(
        id="workflow-123",
        process_id="process-123",
        status="queued",
        created_at=1730000000,
        updated_at=1730000000,
    )


def scalar_result(value):
    result = MagicMock()
    result.scalar_one_or_none.return_value = value
    return result


def list_result(values):
    result = MagicMock()
    result.scalars.return_value.all.return_value = values
    return result


@pytest.mark.asyncio
async def test_create_workflow_run_success(repository, db_session):
    result = await repository.create(process_id="process-123")

    assert isinstance(result, WorkflowRunModel)
    assert result.process_id == "process-123"
    assert result.status == "queued"
    assert result.id

    db_session.add.assert_called_once_with(result)
    db_session.flush.assert_awaited_once()
    db_session.refresh.assert_awaited_once_with(result)
    db_session.expunge.assert_called_once_with(result)


@pytest.mark.asyncio
async def test_create_workflow_run_database_error(repository, db_session):
    db_session.flush.side_effect = RuntimeError("Database failure")

    with pytest.raises(RuntimeError, match="Database failure"):
        await repository.create(process_id="process-123")

    db_session.expunge.assert_not_called()


@pytest.mark.asyncio
async def test_get_by_id_success(repository, db_session, workflow_run):
    db_session.execute.return_value = scalar_result(workflow_run)

    result = await repository.get_by_id("workflow-123")

    assert result is workflow_run
    db_session.expunge.assert_called_once_with(workflow_run)


@pytest.mark.asyncio
async def test_get_by_id_not_found(repository, db_session):
    db_session.execute.return_value = scalar_result(None)

    result = await repository.get_by_id("missing-workflow")

    assert result is None
    db_session.expunge.assert_not_called()


@pytest.mark.asyncio
async def test_list_by_process_success(repository, db_session, workflow_run):
    db_session.execute.return_value = list_result([workflow_run])

    result = await repository.list_by_process("process-123")

    assert result == [workflow_run]
    db_session.expunge.assert_called_once_with(workflow_run)


@pytest.mark.asyncio
async def test_list_by_process_empty(repository, db_session):
    db_session.execute.return_value = list_result([])

    result = await repository.list_by_process("process-123")

    assert result == []
    db_session.expunge.assert_not_called()
