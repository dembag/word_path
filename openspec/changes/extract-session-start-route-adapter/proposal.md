# Proposal

## Why

Session-start validation, question generation, persistence, and response construction already live in a framework-independent service, but the route still duplicates that entire workflow. Completing the extraction makes the HTTP boundary easier to read while keeping its current status codes and details.

## What Changes

- Replace the duplicated `start_session` workflow with a call to the session-start service and translate its domain exceptions to the existing HTTP responses.
- Update session-location characterization tests to patch service dependencies while continuing to exercise the route's HTTP behavior.
- Preserve the existing request and response models, route metadata, validation behavior, and error responses.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. This is an implementation-only refactor with no intended change to externally visible behavior. `skip_specs: true` is set in this change's metadata.

## Impact

- Affected code: `routers/sessions.py`, `services/session_start.py`, and `tests/test_session_location.py`.
- The route remains responsible for FastAPI request handling and exception-to-HTTP mapping; the service remains responsible for the session-start workflow.
- No API schema, database model, dependency, or runtime behavior changes are intended.
