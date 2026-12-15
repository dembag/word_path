# Design

## Context

See proposal.md for the motivation. `services/session_start.py` exposes `create_practice_session(db, request)` and raises custom exceptions without importing FastAPI. `routers/sessions.py` still duplicates the service's validation, generation, persistence, and response construction. The route currently maps missing learners to 404, configuration failures to 422 using their details, and question-generation failures to 503 with a generic detail.

## Goals / Non-Goals

**Goals:**

- Make the route a small HTTP adapter over the existing service.
- Keep HTTP responses and route metadata stable.
- Keep route-level characterization coverage while placing service dependency patches at their new ownership boundary.

**Non-Goals:**

- Changing the service workflow, validation rules, exception details, response model, or persistence behavior.
- Refactoring session attempt or completion routes.
- Running tests as part of this proposal's implementation plan unless requested by the user.

## Decisions

### Keep HTTP exception mapping in the route

The route calls `create_practice_session` and catches `LearnerNotFoundError`, `SessionConfigurationError`, and `QuestionGenerationUnavailableError`. It translates them to the existing 404, 422, and 503 responses, preserving the existing details and suppressing internal exception context for the generic 503. This keeps the service independent of FastAPI and keeps transport concerns at the route boundary.

**Alternative considered:** Raise `HTTPException` from the service. This would couple the service to FastAPI and reverse the current separation of responsibilities.

### Patch dependencies where the service owns them

Location tests patch `services.session_start` dependencies such as vocabulary retrieval, random selection, and question generation. They continue to invoke `sessions.start_session` for behavior assertions. Error tests should likewise invoke the route and assert status/detail, using service exceptions or controlled service dependencies as appropriate.

**Alternative considered:** Patch only the route's `create_practice_session` call for all tests. That would verify mapping but would no longer characterize the existing location selection and generation workflow through its actual service.

## Risks / Trade-offs

- [Exception mapping could drift from current responses] → Preserve each existing status and detail, and retain route-call assertions for missing learner, invalid configuration, and generation failure.
- [Tests may continue patching obsolete route-module dependencies] → Move patches to `services.session_start` and keep route-level invocation in the tests.

## Migration Plan

1. Replace the duplicated route body with the service call and explicit exception mapping; inspect the route to confirm it retains its decorator, response model, dependency, and request parameter.
2. Update location characterization tests to patch service-owned dependencies and preserve HTTP assertions; inspect the updated tests for coverage of explicit, omitted, and absent locations and relevant errors.

Rollback is a code revert. The service already contains the extracted workflow, so restoring the prior route body would restore the duplicate implementation without changing persisted data or API configuration.
