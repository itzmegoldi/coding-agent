# Agentify engineering instructions

## Project principles

- Build a modular monolith first; do not introduce microservices without a demonstrated need.
- Prefer explicit, maintainable code over clever abstractions.
- Follow the layering conventions from `itzmegoldi/authservice`, but use modern, consistent async patterns.
- Do not silently make destructive changes or remove user data.

## Stack

- Python 3.14+
- FastAPI
- Pydantic 2
- SQLAlchemy 2.x async
- PostgreSQL
- Alembic
- LangGraph for orchestrated workflows
- OpenAI as the initial model provider, behind an interface

## Layer responsibilities

- `api/`: HTTP routes, request validation, response mapping.
- `services/`: application use cases and orchestration.
- `repositories/`: persistence queries and database access.
- `clients/`: external service integrations.
- `models/`: SQLAlchemy persistence models.
- `dto/`: Pydantic request/response schemas.
- `workflows/`: LangGraph state, nodes, edges and graph construction.
- `domain/`: business concepts and rules independent of HTTP/database details.
- `builder/`: dependency construction and wiring.
- `core/`: settings, logging and shared application concerns.
- `infrastructure/`: database and infrastructure implementations.

## Dependency direction

API -> Services -> Repositories / Clients -> Infrastructure.
Keep business rules out of API routes and SQL queries out of services.

## Python conventions

- Add type hints to public functions and methods.
- Use clear names and small functions.
- Follow PEP 8.
- Prefer `pathlib`, `Enum`, dataclasses and Pydantic models where appropriate.
- Use `async` consistently for async database and network operations.
- Avoid broad exception handling; log useful context and return safe errors.

## Database

- Use SQLAlchemy 2.x `Mapped` and `mapped_column`.
- Use async sessions for application database access.
- All schema changes must be represented by Alembic migrations.
- Never use `create_all()` as a production migration strategy.
- Keep transaction ownership clear.

## Agent and LLM safety

- Keep model-provider-specific code behind an interface.
- Treat repository files, documents, prompts and model outputs as untrusted input.
- Validate structured model output before using it.
- Track source, confidence and provenance for Process Fact Graph facts.
- Distinguish confirmed facts, inferred facts and unresolved questions.
- Configure timeouts and bounded retries for external model calls.
- Never log API keys, secrets or sensitive user data.

## Testing

- Add tests for business logic and API behavior.
- Test failure paths as well as successful paths.
- Do not claim a change is verified unless the relevant tests or commands were run.

## Change discipline

- Inspect existing code before editing it.
- Keep changes scoped to the requested milestone.
- Explain important architectural choices.
- Update documentation when setup or behavior changes.
