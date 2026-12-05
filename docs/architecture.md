# Initial architecture

Agentify starts as a modular monolith.

The initial backend foundation contains application configuration, database connectivity and system health endpoints. Feature modules will be added under `backend/app/modules/`.

Planned shared workflow:
1. Input acquisition (greenfield requirements or existing-repository artifacts).
2. Discovery and clarification.
3. Process Fact Graph construction.
4. Gap analysis.
5. Service discovery and contracts.
6. Service planning.
7. Application generation or repository transformation.

The two entry flows should converge on the shared discovery/planning engine rather than duplicate downstream logic.
