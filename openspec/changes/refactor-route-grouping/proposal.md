# Proposal

## Why

`main.py` currently combines application setup, six browser page handlers, user CRUD, symbol management, learner vocabulary management, practice-session workflows, and placeholder progression/report handlers. Grouping the existing routes into focused routers will make the entry point easier to scan and each route area easier to navigate while preserving current behavior.

## What Changes

- Move the existing browser page handlers into a `pages` router.
- Move user CRUD handlers into a `users` router.
- Move shared and custom symbol handlers into a `symbols` router.
- Move learner vocabulary handlers into a `vocabulary` router.
- Move practice-session start, attempt, and completion handlers into a `sessions` router.
- Keep application creation, lifespan, static mounting, and shared app setup in `main.py`, and include the routers there.
- Keep route paths, methods, response models, status codes, dependencies, and runtime behavior unchanged.
- Leave the placeholder progression and reports handlers outside this refactor unless a concrete behavior is added separately.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. This is a structural refactor with no intended change to externally visible behavior. `skip_specs: true` is set in this change's metadata.

## Impact

- Affected code: `main.py` and new route modules under `routers/`.
- The page router needs access to the configured Jinja templates and static symbol URL helper.
- The sessions router needs a home for the existing in-memory `session_answers` state.
- User deletion currently uses `BASE_DIR` to remove custom symbol files; that path dependency must remain valid after moving the handler.
- No API contract, database schema, dependency, template, or browser asset changes are intended.
