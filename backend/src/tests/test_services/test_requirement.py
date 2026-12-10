from unittest.mock import AsyncMock, MagicMock

import pytest

from src.dto.requirement import (
    RequirementCreateDTO,
    RequirementGapCreateDTO,
    RequirementGapSeverity,
    RequirementGapType,
    RequirementPriority,
    RequirementRevisionCreateDTO,
    RequirementStatus,
    RequirementType,
)
from src.models.requirement import RequirementModel
from src.models.requirement_gap import RequirementGapModel
from src.models.requirement_version import RequirementVersionModel
from src.services.requirement import (
    InvalidRequirementError,
    ProcessNotFoundError,
    RequirementAlreadyExistsError,
    RequirementNotFoundError,
    RequirementService,
)


@pytest.fixture
def process_repository():
    return MagicMock(
        get_by_id=AsyncMock(),
    )


@pytest.fixture
def requirement_repository():
    return MagicMock(
        create=AsyncMock(),
        get_by_id=AsyncMock(),
        get_by_key=AsyncMock(),
        list_by_process=AsyncMock(),
        get_versions=AsyncMock(),
        create_revision=AsyncMock(),
        update_status=AsyncMock(),
        create_gap=AsyncMock(),
        list_gaps=AsyncMock(),
        resolve_gap=AsyncMock(),
    )


@pytest.fixture
def service(process_repository, requirement_repository):
    return RequirementService(
        process_repository=process_repository,
        requirement_repository=requirement_repository,
    )


@pytest.fixture
def process():
    return MagicMock(id="process-123")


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
        impact="Authentication implementation cannot be finalized.",
        question="Which authentication provider should be used?",
        suggested_answers=["OAuth2", "OpenID Connect"],
        severity="medium",
        status="open",
        created_at=1730000000,
        updated_at=1730000000,
    )


@pytest.fixture
def create_requirement_data():
    return RequirementCreateDTO(
        requirement_key="REQ-001",
        title="User authentication",
        description="Users must authenticate before accessing the system.",
        requirement_type=RequirementType.FUNCTIONAL,
        priority=RequirementPriority.HIGH,
        acceptance_criteria=["Users can log in"],
        source_input_ids=["input-123"],
    )


@pytest.fixture
def revision_data():
    return RequirementRevisionCreateDTO(
        title="Updated authentication",
        description="Users must authenticate using OAuth2.",
        acceptance_criteria=["OAuth2 authentication succeeds"],
        source_input_ids=["input-456"],
        change_summary="Updated authentication approach",
    )


@pytest.fixture
def create_gap_data():
    return RequirementGapCreateDTO(
        requirement_id="requirement-123",
        gap_type=RequirementGapType.MISSING_INFORMATION,
        description="Authentication provider is not specified.",
        impact="Authentication implementation cannot be finalized.",
        question="Which authentication provider should be used?",
        suggested_answers=["OAuth2", "OpenID Connect"],
        severity=RequirementGapSeverity.HIGH,
    )


# ---------------------------------------------------------
# Create requirement
# ---------------------------------------------------------


@pytest.mark.asyncio
async def test_create_requirement_success(
    service,
    process_repository,
    requirement_repository,
    process,
    requirement,
    create_requirement_data,
):
    process_repository.get_by_id.return_value = process
    requirement_repository.get_by_key.return_value = None
    requirement_repository.create.return_value = requirement

    result = await service.create_requirement(
        "process-123",
        create_requirement_data,
    )

    assert result.id == "requirement-123"
    assert result.requirement_key == "REQ-001"
    assert result.current_version == 1

    requirement_repository.create.assert_awaited_once_with(
        process_id="process-123",
        requirement_key="REQ-001",
        title="User authentication",
        description="Users must authenticate before accessing the system.",
        requirement_type="functional",
        priority="high",
        acceptance_criteria=["Users can log in"],
        source_input_ids=["input-123"],
    )


@pytest.mark.asyncio
async def test_create_requirement_process_not_found(
    service,
    process_repository,
    requirement_repository,
    create_requirement_data,
):
    process_repository.get_by_id.return_value = None

    with pytest.raises(ProcessNotFoundError):
        await service.create_requirement(
            "missing",
            create_requirement_data,
        )

    requirement_repository.create.assert_not_awaited()
    requirement_repository.get_by_key.assert_not_awaited()


@pytest.mark.asyncio
async def test_create_requirement_duplicate_key(
    service,
    process_repository,
    requirement_repository,
    process,
    requirement,
    create_requirement_data,
):
    process_repository.get_by_id.return_value = process
    requirement_repository.get_by_key.return_value = requirement

    with pytest.raises(RequirementAlreadyExistsError):
        await service.create_requirement(
            "process-123",
            create_requirement_data,
        )

    requirement_repository.create.assert_not_awaited()


# ---------------------------------------------------------
# Get requirement
# ---------------------------------------------------------


@pytest.mark.asyncio
async def test_get_requirement_success(
    service,
    process_repository,
    requirement_repository,
    process,
    requirement,
    requirement_version,
):
    process_repository.get_by_id.return_value = process
    requirement_repository.get_by_id.return_value = requirement
    requirement_repository.get_versions.return_value = [requirement_version]

    result = await service.get_requirement(
        "process-123",
        "requirement-123",
    )

    assert result.id == "requirement-123"
    assert len(result.versions) == 1
    assert result.versions[0].version == 1


@pytest.mark.asyncio
async def test_get_requirement_process_not_found(
    service,
    process_repository,
    requirement_repository,
):
    process_repository.get_by_id.return_value = None

    with pytest.raises(ProcessNotFoundError):
        await service.get_requirement("missing", "requirement-123")

    requirement_repository.get_by_id.assert_not_awaited()


@pytest.mark.asyncio
async def test_get_requirement_not_found(
    service,
    process_repository,
    requirement_repository,
    process,
):
    process_repository.get_by_id.return_value = process
    requirement_repository.get_by_id.return_value = None

    with pytest.raises(RequirementNotFoundError):
        await service.get_requirement(
            "process-123",
            "missing",
        )

    requirement_repository.get_versions.assert_not_awaited()


# ---------------------------------------------------------
# List requirements
# ---------------------------------------------------------


@pytest.mark.asyncio
async def test_list_requirements_success(
    service,
    process_repository,
    requirement_repository,
    process,
    requirement,
):
    process_repository.get_by_id.return_value = process
    requirement_repository.list_by_process.return_value = (
        [requirement],
        1,
    )

    result = await service.list_requirements(
        "process-123",
        limit=10,
        offset=0,
    )

    assert result.total == 1
    assert len(result.items) == 1
    assert result.items[0].id == "requirement-123"
    assert result.limit == 10
    assert result.offset == 0


@pytest.mark.asyncio
async def test_list_requirements_process_not_found(
    service,
    process_repository,
    requirement_repository,
):
    process_repository.get_by_id.return_value = None

    with pytest.raises(ProcessNotFoundError):
        await service.list_requirements("missing")

    requirement_repository.list_by_process.assert_not_awaited()


# ---------------------------------------------------------
# Revise requirement
# ---------------------------------------------------------


@pytest.mark.asyncio
async def test_revise_requirement_success(
    service,
    process_repository,
    requirement_repository,
    process,
    requirement,
    revision_data,
):
    process_repository.get_by_id.return_value = process
    requirement_repository.get_by_id.return_value = requirement
    requirement_repository.create_revision.return_value = requirement

    result = await service.revise_requirement(
        "process-123",
        "requirement-123",
        revision_data,
    )

    assert result.id == "requirement-123"

    requirement_repository.create_revision.assert_awaited_once_with(
        requirement_id="requirement-123",
        title="Updated authentication",
        description="Users must authenticate using OAuth2.",
        acceptance_criteria=["OAuth2 authentication succeeds"],
        source_input_ids=["input-456"],
        change_summary="Updated authentication approach",
    )


@pytest.mark.asyncio
async def test_revise_requirement_not_found(
    service,
    process_repository,
    requirement_repository,
    process,
    revision_data,
):
    process_repository.get_by_id.return_value = process
    requirement_repository.get_by_id.return_value = None

    with pytest.raises(RequirementNotFoundError):
        await service.revise_requirement(
            "process-123",
            "missing",
            revision_data,
        )

    requirement_repository.create_revision.assert_not_awaited()


@pytest.mark.asyncio
async def test_revise_requirement_deleted_concurrently(
    service,
    process_repository,
    requirement_repository,
    process,
    requirement,
    revision_data,
):
    process_repository.get_by_id.return_value = process
    requirement_repository.get_by_id.return_value = requirement
    requirement_repository.create_revision.return_value = None

    with pytest.raises(RequirementNotFoundError):
        await service.revise_requirement(
            "process-123",
            "requirement-123",
            revision_data,
        )


# ---------------------------------------------------------
# Update requirement status
# ---------------------------------------------------------


@pytest.mark.asyncio
async def test_update_requirement_status_success(
    service,
    process_repository,
    requirement_repository,
    process,
    requirement,
):
    process_repository.get_by_id.return_value = process
    requirement_repository.get_by_id.return_value = requirement
    requirement_repository.update_status.return_value = requirement

    result = await service.update_requirement_status(
        "process-123",
        "requirement-123",
        RequirementStatus.APPROVED,
    )

    assert result.status == "draft"  # Mock returns unchanged model.

    requirement_repository.update_status.assert_awaited_once_with(
        requirement_id="requirement-123",
        status="approved",
    )


@pytest.mark.asyncio
async def test_update_requirement_status_process_not_found(
    service,
    process_repository,
    requirement_repository,
    requirement,
):
    process_repository.get_by_id.return_value = None

    with pytest.raises(ProcessNotFoundError):
        await service.update_requirement_status(
            "missing",
            "requirement-123",
            RequirementStatus.APPROVED,
        )

    requirement_repository.update_status.assert_not_awaited()


@pytest.mark.asyncio
async def test_update_requirement_status_requirement_not_found(
    service,
    process_repository,
    requirement_repository,
    process,
):
    process_repository.get_by_id.return_value = process
    requirement_repository.get_by_id.return_value = None

    with pytest.raises(RequirementNotFoundError):
        await service.update_requirement_status(
            "process-123",
            "missing",
            RequirementStatus.APPROVED,
        )

    requirement_repository.update_status.assert_not_awaited()


@pytest.mark.asyncio
async def test_update_requirement_status_missing_during_update(
    service,
    process_repository,
    requirement_repository,
    process,
    requirement,
):
    process_repository.get_by_id.return_value = process
    requirement_repository.get_by_id.return_value = requirement
    requirement_repository.update_status.return_value = None

    with pytest.raises(RequirementNotFoundError):
        await service.update_requirement_status(
            "process-123",
            "requirement-123",
            RequirementStatus.APPROVED,
        )


# ---------------------------------------------------------
# Create requirement gap
# ---------------------------------------------------------


@pytest.mark.asyncio
async def test_create_gap_success(
    service,
    process_repository,
    requirement_repository,
    process,
    requirement,
    requirement_gap,
    create_gap_data,
):
    process_repository.get_by_id.return_value = process
    requirement_repository.get_by_id.return_value = requirement
    requirement_repository.create_gap.return_value = requirement_gap

    result = await service.create_gap(
        "process-123",
        create_gap_data,
    )

    assert result.id == "gap-123"
    assert result.status == "open"

    requirement_repository.create_gap.assert_awaited_once_with(
        process_id="process-123",
        requirement_id="requirement-123",
        gap_type="missing_information",
        description="Authentication provider is not specified.",
        impact="Authentication implementation cannot be finalized.",
        question="Which authentication provider should be used?",
        suggested_answers=["OAuth2", "OpenID Connect"],
        severity="high",
    )


@pytest.mark.asyncio
async def test_create_gap_process_not_found(
    service,
    process_repository,
    requirement_repository,
    create_gap_data,
):
    process_repository.get_by_id.return_value = None

    with pytest.raises(ProcessNotFoundError):
        await service.create_gap("missing", create_gap_data)

    requirement_repository.create_gap.assert_not_awaited()


@pytest.mark.asyncio
async def test_create_gap_requirement_not_found(
    service,
    process_repository,
    requirement_repository,
    process,
    create_gap_data,
):
    process_repository.get_by_id.return_value = process
    requirement_repository.get_by_id.return_value = None

    with pytest.raises(RequirementNotFoundError):
        await service.create_gap(
            "process-123",
            create_gap_data,
        )

    requirement_repository.create_gap.assert_not_awaited()


@pytest.mark.asyncio
async def test_create_process_level_gap(
    service,
    process_repository,
    requirement_repository,
    process,
    requirement_gap,
):
    process_repository.get_by_id.return_value = process
    requirement_repository.create_gap.return_value = requirement_gap

    data = RequirementGapCreateDTO(
        gap_type=RequirementGapType.AMBIGUITY,
        description="The application scope is unclear.",
        severity=RequirementGapSeverity.MEDIUM,
        impact="Application scope cannot be finalized.",
        question="Which application features are in scope?",
        suggested_answers=["Core features only", "Full feature set"],
    )

    await service.create_gap("process-123", data)

    requirement_repository.get_by_id.assert_not_awaited()

    requirement_repository.create_gap.assert_awaited_once_with(
        process_id="process-123",
        requirement_id=None,
        gap_type="ambiguity",
        description="The application scope is unclear.",
        impact="Application scope cannot be finalized.",
        question="Which application features are in scope?",
        suggested_answers=["Core features only", "Full feature set"],
        severity="medium",
    )


# ---------------------------------------------------------
# List requirement gaps
# ---------------------------------------------------------


@pytest.mark.asyncio
async def test_list_gaps_success(
    service,
    process_repository,
    requirement_repository,
    process,
    requirement_gap,
):
    process_repository.get_by_id.return_value = process
    requirement_repository.list_gaps.return_value = [requirement_gap]

    result = await service.list_gaps("process-123")

    assert len(result) == 1
    assert result[0].id == "gap-123"


@pytest.mark.asyncio
async def test_list_gaps_by_requirement(
    service,
    process_repository,
    requirement_repository,
    process,
    requirement,
    requirement_gap,
):
    process_repository.get_by_id.return_value = process
    requirement_repository.get_by_id.return_value = requirement
    requirement_repository.list_gaps.return_value = [requirement_gap]

    result = await service.list_gaps(
        "process-123",
        "requirement-123",
    )

    assert len(result) == 1
    requirement_repository.get_by_id.assert_awaited_once_with(
        process_id="process-123",
        requirement_id="requirement-123",
    )


@pytest.mark.asyncio
async def test_list_gaps_requirement_not_found(
    service,
    process_repository,
    requirement_repository,
    process,
):
    process_repository.get_by_id.return_value = process
    requirement_repository.get_by_id.return_value = None

    with pytest.raises(RequirementNotFoundError):
        await service.list_gaps("process-123", "missing")

    requirement_repository.list_gaps.assert_not_awaited()


# ---------------------------------------------------------
# Resolve requirement gap
# ---------------------------------------------------------


@pytest.mark.asyncio
async def test_resolve_gap_success(
    service,
    process_repository,
    requirement_repository,
    process,
    requirement_gap,
):
    process_repository.get_by_id.return_value = process
    requirement_repository.resolve_gap.return_value = requirement_gap

    result = await service.resolve_gap(
        "process-123",
        "gap-123",
        "Authentication provider selected.",
    )

    assert result.id == "gap-123"

    requirement_repository.resolve_gap.assert_awaited_once_with(
        process_id="process-123",
        gap_id="gap-123",
        resolution="Authentication provider selected.",
        status="resolved",
    )


@pytest.mark.asyncio
async def test_resolve_gap_waived(
    service,
    process_repository,
    requirement_repository,
    process,
    requirement_gap,
):
    process_repository.get_by_id.return_value = process
    requirement_repository.resolve_gap.return_value = requirement_gap

    await service.resolve_gap(
        "process-123",
        "gap-123",
        "Accepted limitation.",
        status="waived",
    )

    requirement_repository.resolve_gap.assert_awaited_once_with(
        process_id="process-123",
        gap_id="gap-123",
        resolution="Accepted limitation.",
        status="waived",
    )


@pytest.mark.asyncio
async def test_resolve_gap_invalid_status(
    service,
    process_repository,
    requirement_repository,
    process,
):
    process_repository.get_by_id.return_value = process

    with pytest.raises(InvalidRequirementError):
        await service.resolve_gap(
            "process-123",
            "gap-123",
            "Invalid resolution",
            status="open",
        )

    requirement_repository.resolve_gap.assert_not_awaited()


@pytest.mark.asyncio
async def test_resolve_gap_not_found(
    service,
    process_repository,
    requirement_repository,
    process,
):
    process_repository.get_by_id.return_value = process
    requirement_repository.resolve_gap.return_value = None

    with pytest.raises(InvalidRequirementError):
        await service.resolve_gap(
            "process-123",
            "missing",
            "Resolution",
        )
