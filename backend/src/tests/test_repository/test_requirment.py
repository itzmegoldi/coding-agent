from unittest.mock import AsyncMock, MagicMock

import pytest
from sqlalchemy.exc import IntegrityError

from src.models.process import ProcessModel
from src.models.requirement_analysis_run import RequirementAnalysisRunModel
from src.repositories.requirement import (
    AnalysisResultConflictError,
    RequirementRepository,
)
from src.models.requirement import RequirementModel
from src.models.requirement_gap import RequirementGapModel
from src.models.requirement_version import RequirementVersionModel
from src.repositories.requirement import RequirementRepository


@pytest.fixture
def db_session():
    session = MagicMock()

    # Async session operations
    session.__aenter__ = AsyncMock(return_value=session)
    session.__aexit__ = AsyncMock(return_value=False)
    session.flush = AsyncMock()
    session.refresh = AsyncMock()
    session.execute = AsyncMock()

    # Transaction context manager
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
    return RequirementRepository(db_handler=db_handler)


@pytest.fixture
def requirement_data():
    return {
        "process_id": "process-123",
        "requirement_key": "REQ-001",
        "title": "User authentication",
        "description": "Users must authenticate before accessing the system.",
        "requirement_type": "functional",
        "priority": "high",
        "acceptance_criteria": [
            "User can log in with valid credentials",
            "Invalid credentials are rejected",
        ],
        "source_input_ids": ["input-123"],
    }


@pytest.fixture
def requirement():
    return RequirementModel(
        id="requirement-123",
        process_id="process-123",
        requirement_key="REQ-001",
        title="User authentication",
        description="Users must authenticate before accessing the system.",
        requirement_type="functional",
        priority="high",
        status="draft",
        current_version=1,
        created_at=1730000000,
        updated_at=1730000000,
    )


@pytest.fixture
def requirement_version():
    return RequirementVersionModel(
        id="version-123",
        requirement_id="requirement-123",
        version=1,
        title="User authentication",
        description="Users must authenticate before accessing the system.",
        acceptance_criteria=["Users can log in"],
        source_input_ids=["input-123"],
        change_summary="Initial requirement version",
        created_at=1730000000,
        updated_at=1730000000,
    )


@pytest.fixture
def requirement_gap():
    return RequirementGapModel(
        id="gap-123",
        process_id="process-123",
        requirement_id="requirement-123",
        gap_type="missing_information",
        description="Authentication provider is not specified.",
        severity="medium",
        status="open",
        created_at=1730000000,
        updated_at=1730000000,
    )


@pytest.fixture
def process():
    return ProcessModel(
        id="process-123",
        name="Test process",
        process_type="greenfield",
        status="analyzing",
        created_at=1730000000,
        updated_at=1730000000,
    )


@pytest.fixture
def analysis_requirements():
    return [
        {
            "title": "User authentication",
            "description": "Users must authenticate before accessing the system.",
            "requirement_type": "functional",
            "priority": "high",
            "acceptance_criteria": ["Valid login succeeds"],
        }
    ]


@pytest.fixture
def analysis_gaps():
    return [
        {
            "gap_type": "missing_information",
            "description": "Authentication provider is not specified.",
            "impact": "The authentication implementation cannot be finalized.",
            "question": "Which authentication provider should be used?",
            "suggested_answers": ["OAuth2", "OpenID Connect"],
            "severity": "medium",
        }
    ]


@pytest.fixture
def analysis_run():
    return RequirementAnalysisRunModel(
        id="analysis-run-123",
        process_id="process-123",
        workflow_run_id="workflow-123",
        result_hash="a" * 64,
        created_at=1730000000,
        updated_at=1730000000,
    )


import hashlib
import json


def analysis_result_hash(
    requirements: list[dict],
    gaps: list[dict],
    source_input_ids: list[str],
) -> str:
    payload = {
        "requirements": sorted(
            requirements,
            key=lambda item: json.dumps(
                item,
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
            ),
        ),
        "gaps": sorted(
            gaps,
            key=lambda item: json.dumps(
                item,
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
            ),
        ),
        "source_input_ids": sorted(source_input_ids),
    }

    canonical = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )

    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def scalar_result(value):
    result = MagicMock()
    result.scalar_one_or_none.return_value = value
    return result


def list_result(values):
    result = MagicMock()
    result.scalars.return_value.all.return_value = values
    return result


# ---------------------------------------------------------
# Create requirement
# ---------------------------------------------------------


@pytest.mark.asyncio
async def test_create_requirement_success(
    repository,
    db_session,
    requirement_data,
):
    result = await repository.create(**requirement_data)

    assert isinstance(result, RequirementModel)
    assert result.process_id == "process-123"
    assert result.requirement_key == "REQ-001"
    assert result.current_version == 1
    assert result.status == "draft"

    # Requirement and initial version are persisted together.
    assert db_session.add.call_count == 2
    db_session.flush.assert_awaited_once()
    db_session.refresh.assert_awaited_once_with(result)
    db_session.expunge.assert_called_once_with(result)


@pytest.mark.asyncio
async def test_create_requirement_persists_initial_version(
    repository,
    db_session,
    requirement_data,
):
    await repository.create(**requirement_data)

    added_models = [call.args[0] for call in db_session.add.call_args_list]

    assert len(added_models) == 2

    created_requirement = next(
        item for item in added_models if isinstance(item, RequirementModel)
    )
    created_version = next(
        item for item in added_models if isinstance(item, RequirementVersionModel)
    )

    assert created_version.requirement_id == created_requirement.id
    assert created_version.version == 1
    assert created_version.acceptance_criteria == (
        requirement_data["acceptance_criteria"]
    )
    assert created_version.source_input_ids == (requirement_data["source_input_ids"])


@pytest.mark.asyncio
async def test_create_requirement_database_error_rolls_back(
    repository,
    db_session,
    requirement_data,
):
    db_session.flush.side_effect = IntegrityError(
        "INSERT",
        {},
        Exception("Duplicate requirement key"),
    )

    with pytest.raises(IntegrityError):
        await repository.create(**requirement_data)

    transaction = db_session.begin.return_value
    transaction.__aexit__.assert_awaited_once()
    assert transaction.__aexit__.await_args.args[0] is IntegrityError


# ---------------------------------------------------------
# Get requirement
# ---------------------------------------------------------


@pytest.mark.asyncio
async def test_get_by_id_success(
    repository,
    db_session,
    requirement,
):
    db_session.execute.return_value = scalar_result(requirement)

    result = await repository.get_by_id(
        process_id="process-123",
        requirement_id="requirement-123",
    )

    assert result == requirement
    db_session.execute.assert_awaited_once()


@pytest.mark.asyncio
async def test_get_by_id_not_found(repository, db_session):
    db_session.execute.return_value = scalar_result(None)

    result = await repository.get_by_id(
        process_id="process-123",
        requirement_id="missing",
    )

    assert result is None


@pytest.mark.asyncio
async def test_get_by_key_success(
    repository,
    db_session,
    requirement,
):
    db_session.execute.return_value = scalar_result(requirement)

    result = await repository.get_by_key(
        process_id="process-123",
        requirement_key="REQ-001",
    )

    assert result == requirement


@pytest.mark.asyncio
async def test_get_by_key_not_found(repository, db_session):
    db_session.execute.return_value = scalar_result(None)

    result = await repository.get_by_key(
        process_id="process-123",
        requirement_key="UNKNOWN",
    )

    assert result is None


# ---------------------------------------------------------
# List requirements
# ---------------------------------------------------------


@pytest.mark.asyncio
async def test_list_by_process_success(
    repository,
    db_session,
    requirement,
):
    count_result = MagicMock()
    count_result.scalar_one.return_value = 5

    db_session.execute.side_effect = [
        count_result,
        list_result([requirement]),
    ]

    items, total = await repository.list_by_process(
        process_id="process-123",
        limit=10,
        offset=0,
    )

    assert len(items) == 1
    assert items[0] == requirement
    assert total == 5
    assert db_session.execute.await_count == 2


@pytest.mark.asyncio
async def test_list_by_process_empty(repository, db_session):
    count_result = MagicMock()
    count_result.scalar_one.return_value = 0

    db_session.execute.side_effect = [
        count_result,
        list_result([]),
    ]

    items, total = await repository.list_by_process(
        process_id="process-123",
    )

    assert items == []
    assert total == 0


@pytest.mark.asyncio
async def test_persist_analysis_result_success(
    repository,
    db_session,
    process,
    analysis_requirements,
    analysis_gaps,
):
    db_session.execute.side_effect = [
        scalar_result(process),
        scalar_result(None),
    ]

    requirements, gaps = await repository.persist_analysis_result(
        process_id="process-123",
        workflow_run_id="workflow-123",
        requirements=analysis_requirements,
        gaps=analysis_gaps,
        source_input_ids=["input-123"],
    )

    assert len(requirements) == 1
    assert len(gaps) == 1

    assert requirements[0].title == "User authentication"
    assert requirements[0].current_version == 1

    assert gaps[0].question == ("Which authentication provider should be used?")
    assert gaps[0].status == "open"

    added_models = [call.args[0] for call in db_session.add.call_args_list]

    assert len(added_models) == 4
    assert any(isinstance(item, RequirementAnalysisRunModel) for item in added_models)
    assert any(isinstance(item, RequirementVersionModel) for item in added_models)

    db_session.flush.assert_awaited_once()
    assert db_session.refresh.await_count == 2


@pytest.mark.asyncio
async def test_persist_analysis_result_empty(
    repository,
    db_session,
    process,
):
    db_session.execute.side_effect = [
        scalar_result(process),
        scalar_result(None),
    ]

    requirements, gaps = await repository.persist_analysis_result(
        process_id="process-123",
        workflow_run_id="workflow-empty",
        requirements=[],
        gaps=[],
        source_input_ids=[],
    )

    assert requirements == []
    assert gaps == []

    db_session.add.assert_called_once()

    analysis_run = db_session.add.call_args.args[0]

    assert isinstance(analysis_run, RequirementAnalysisRunModel)
    assert analysis_run.workflow_run_id == "workflow-empty"
    assert len(analysis_run.result_hash) == 64

    db_session.flush.assert_awaited_once()
    db_session.refresh.assert_not_awaited()


# ---------------------------------------------------------
# Requirement versions
# ---------------------------------------------------------


@pytest.mark.asyncio
async def test_get_versions_success(
    repository,
    db_session,
    requirement_version,
):
    db_session.execute.return_value = list_result([requirement_version])

    result = await repository.get_versions("requirement-123")

    assert len(result) == 1
    assert result[0].version == 1


@pytest.mark.asyncio
async def test_get_versions_empty(repository, db_session):
    db_session.execute.return_value = list_result([])

    result = await repository.get_versions("requirement-123")

    assert result == []


@pytest.mark.asyncio
async def test_create_revision_success(
    repository,
    db_session,
    requirement,
):
    db_session.execute.return_value = scalar_result(requirement)

    result = await repository.create_revision(
        requirement_id="requirement-123",
        title="Updated authentication",
        description="Users must authenticate using OAuth2.",
        acceptance_criteria=["OAuth2 authentication succeeds"],
        source_input_ids=["input-456"],
        change_summary="Updated authentication approach",
        created_by="user-123",
    )

    assert result == requirement
    assert requirement.current_version == 2
    assert requirement.title == "Updated authentication"
    assert requirement.description == ("Users must authenticate using OAuth2.")

    added_version = db_session.add.call_args.args[0]

    assert isinstance(added_version, RequirementVersionModel)
    assert added_version.requirement_id == "requirement-123"
    assert added_version.version == 2
    assert added_version.created_by == "user-123"

    db_session.flush.assert_awaited_once()
    db_session.refresh.assert_awaited_once_with(requirement)


@pytest.mark.asyncio
async def test_create_revision_requirement_not_found(
    repository,
    db_session,
):
    db_session.execute.return_value = scalar_result(None)

    result = await repository.create_revision(
        requirement_id="missing",
        title="Updated requirement",
        description="Updated description",
        acceptance_criteria=[],
        source_input_ids=[],
    )

    assert result is None
    db_session.add.assert_not_called()


# ---------------------------------------------------------
# Requirement status
# ---------------------------------------------------------


@pytest.mark.asyncio
async def test_update_status_success(
    repository,
    db_session,
    requirement,
):
    db_session.execute.return_value = scalar_result(requirement)

    result = await repository.update_status(
        requirement_id="requirement-123",
        status="approved",
    )

    assert result == requirement
    assert requirement.status == "approved"
    db_session.flush.assert_awaited_once()
    db_session.refresh.assert_awaited_once_with(requirement)


@pytest.mark.asyncio
async def test_update_status_not_found(repository, db_session):
    db_session.execute.return_value = scalar_result(None)

    result = await repository.update_status(
        requirement_id="missing",
        status="approved",
    )

    assert result is None


# ---------------------------------------------------------
# Requirement gaps
# ---------------------------------------------------------


@pytest.mark.asyncio
async def test_create_gap_success(
    repository,
    db_session,
):
    result = await repository.create_gap(
        process_id="process-123",
        requirement_id="requirement-123",
        gap_type="missing_information",
        description="Authentication provider is not specified.",
        impact="Authentication implementation cannot be finalized.",
        question="Which authentication provider should be used?",
        suggested_answers=["OAuth2", "OpenID Connect"],
        severity="high",
    )

    assert isinstance(result, RequirementGapModel)
    assert result.process_id == "process-123"
    assert result.requirement_id == "requirement-123"
    assert result.status == "open"

    db_session.add.assert_called_once_with(result)
    db_session.flush.assert_awaited_once()
    db_session.refresh.assert_awaited_once_with(result)


@pytest.mark.asyncio
async def test_list_gaps_success(
    repository,
    db_session,
    requirement_gap,
):
    db_session.execute.return_value = list_result([requirement_gap])

    result = await repository.list_gaps("process-123")

    assert len(result) == 1
    assert result[0] == requirement_gap


@pytest.mark.asyncio
async def test_list_gaps_by_requirement(
    repository,
    db_session,
    requirement_gap,
):
    db_session.execute.return_value = list_result([requirement_gap])

    result = await repository.list_gaps(
        process_id="process-123",
        requirement_id="requirement-123",
    )

    assert len(result) == 1
    assert result[0].requirement_id == "requirement-123"


@pytest.mark.asyncio
async def test_list_gaps_empty(repository, db_session):
    db_session.execute.return_value = list_result([])

    result = await repository.list_gaps("process-123")

    assert result == []


@pytest.mark.asyncio
async def test_resolve_gap_success(
    repository,
    db_session,
    requirement_gap,
):
    db_session.execute.return_value = scalar_result(requirement_gap)

    result = await repository.resolve_gap(
        process_id="process-123",
        gap_id="gap-123",
        resolution="OAuth2 provider selected.",
    )

    assert result == requirement_gap
    assert requirement_gap.status == "resolved"
    assert requirement_gap.resolution == ("OAuth2 provider selected.")

    db_session.flush.assert_awaited_once()
    db_session.refresh.assert_awaited_once_with(requirement_gap)


@pytest.mark.asyncio
async def test_resolve_gap_waived(
    repository,
    db_session,
    requirement_gap,
):
    db_session.execute.return_value = scalar_result(requirement_gap)

    result = await repository.resolve_gap(
        process_id="process-123",
        gap_id="gap-123",
        resolution="Accepted as a known limitation.",
        status="waived",
    )

    assert result.status == "waived"


@pytest.mark.asyncio
async def test_resolve_gap_not_found(repository, db_session):
    db_session.execute.return_value = scalar_result(None)

    result = await repository.resolve_gap(
        process_id="process-123",
        gap_id="missing",
        resolution="Resolved",
    )

    assert result is None


@pytest.mark.asyncio
async def test_persist_analysis_result_same_execution_returns_existing(
    repository,
    db_session,
    process,
):
    result_hash = analysis_result_hash([], [], [])

    existing_run = RequirementAnalysisRunModel(
        id="analysis-run-123",
        process_id="process-123",
        workflow_run_id="workflow-123",
        result_hash=result_hash,
    )

    db_session.execute.side_effect = [
        scalar_result(process),
        scalar_result(existing_run),
    ]

    requirements, gaps = await repository.persist_analysis_result(
        process_id="process-123",
        workflow_run_id="workflow-123",
        requirements=[],
        gaps=[],
        source_input_ids=[],
    )

    assert requirements == []
    assert gaps == []

    # No new execution record or domain records should be inserted.
    db_session.add.assert_not_called()
    db_session.flush.assert_awaited_once()


@pytest.mark.asyncio
async def test_persist_analysis_result_conflicting_execution(
    repository,
    db_session,
    process,
    analysis_requirements,
):
    existing_run = RequirementAnalysisRunModel(
        id="analysis-run-123",
        process_id="process-123",
        workflow_run_id="workflow-123",
        result_hash="a" * 64,
    )

    db_session.execute.side_effect = [
        scalar_result(process),
        scalar_result(existing_run),
    ]

    with pytest.raises(AnalysisResultConflictError):
        await repository.persist_analysis_result(
            process_id="process-123",
            workflow_run_id="workflow-123",
            requirements=analysis_requirements,
            gaps=[],
            source_input_ids=[],
        )

    db_session.add.assert_not_called()
    db_session.flush.assert_not_awaited()


@pytest.mark.asyncio
async def test_persist_analysis_result_rolls_back_on_flush_failure(
    repository,
    db_session,
    process,
    analysis_requirements,
    analysis_gaps,
):
    db_session.execute.side_effect = [
        scalar_result(process),
        scalar_result(None),
    ]
    db_session.flush.side_effect = RuntimeError("Database flush failed")

    with pytest.raises(RuntimeError, match="Database flush failed"):
        await repository.persist_analysis_result(
            process_id="process-123",
            workflow_run_id="workflow-rollback",
            requirements=analysis_requirements,
            gaps=analysis_gaps,
            source_input_ids=["input-123"],
        )

    # The transaction context must receive the exception.
    transaction = db_session.begin.return_value
    transaction.__aexit__.assert_awaited_once()

    exit_args = transaction.__aexit__.await_args.args
    assert exit_args[0] is RuntimeError

    # All records were staged, but none should be committed.
    assert db_session.add.call_count == 4
    db_session.refresh.assert_not_awaited()


@pytest.mark.asyncio
async def test_persist_analysis_result_ids_are_process_scoped(
    repository,
    db_session,
    process,
    analysis_requirements,
):
    another_process = ProcessModel(
        id="process-456",
        name="Another process",
        process_type="greenfield",
        status="analyzing",
        created_at=1730000000,
        updated_at=1730000000,
    )

    db_session.execute.side_effect = [
        scalar_result(process),
        scalar_result(None),
        scalar_result(another_process),
        scalar_result(None),
    ]

    for process_id in ("process-123", "process-456"):
        await repository.persist_analysis_result(
            process_id=process_id,
            workflow_run_id="same-workflow-id",
            requirements=analysis_requirements,
            gaps=[],
            source_input_ids=[],
        )

    requirement_models = [
        call.args[0]
        for call in db_session.add.call_args_list
        if isinstance(call.args[0], RequirementModel)
    ]

    assert len(requirement_models) == 2
    assert requirement_models[0].id != requirement_models[1].id
