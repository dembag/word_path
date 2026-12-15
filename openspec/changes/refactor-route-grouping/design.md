# Design

## Context

See proposal.md for the motivation and scope. `main.py` currently owns app and lifespan setup, the static mount, Jinja template setup, a static-symbol URL helper, an in-memory session answer map, and all implemented page and JSON routes. Route handlers directly use module-level objects such as `BASE_DIR`, `templates`, and `session_answers`.

## Goals / Non-Goals

**Goals:**

- Make the application's route groups discoverable through small FastAPI `APIRouter` modules.
- Keep route registration details and handler behavior stable during relocation.
- Keep `main.py` as the composition point that creates the app, configures shared application infrastructure, and includes the routers.

**Non-Goals:**

- Extracting business logic from handlers into service modules.
- Changing database access, validation, API schemas, response behavior, templates, or frontend assets.
- Implementing the progression and reports placeholders.

## Decisions

### Use five focused routers with the existing URL paths

Create `routers/pages.py`, `routers/users.py`, `routers/symbols.py`, `routers/vocabulary.py`, and `routers/sessions.py`. Each module defines an `APIRouter` and owns the corresponding existing handlers. Preserve the current full route paths directly in the decorators; do not add router prefixes during this refactor. `main.py` includes each router. Keeping symbols and learner vocabulary separate follows their different responsibilities and URL families, even though custom-symbol creation currently also assigns the new symbol to a learner's vocabulary.

**Alternative considered:** Keep all handlers in `main.py` and only add section markers. This improves scanning slightly but does not reduce the file's size or isolate route registration.

### Keep shared web configuration outside route modules

Add a small `routers/shared.py` module for `BASE_DIR`, the configured `Jinja2Templates` instance, and `static_symbol_url`. Both `main.py` and `pages.py` can import these without importing the app module from a router. `main.py` continues to use `BASE_DIR` for the static mount, and page handlers keep using the same template instance and symbol URL behavior.

**Alternative considered:** Import `templates` and helper functions from `main.py` inside `pages.py`. That creates a circular import once `main.py` imports the pages router.

### Keep session answer state with session routes

Move the existing `session_answers` mapping to `routers/sessions.py`, alongside the handlers that read and update it. It remains process-local and has the same lifetime and keying behavior.

**Alternative considered:** Keep the mapping in `main.py` and pass it to the router. This makes app composition responsible for state that is used only by the session route group and adds setup without changing behavior.

### Leave workflow logic inside the moved handlers

Move each handler body intact and adjust only imports and references required by the new module locations. In particular, keep custom symbol file cleanup, upload processing, session scoring, and AI calls in their current route handlers for this structural pass. This bounds the refactor and avoids combining route relocation with a business-logic redesign.

## Risks / Trade-offs

- [Moving route definitions can change application registration or endpoint behavior] -> Preserve each decorator's path, HTTP method, response model, status code, and `include_in_schema` setting; compare the registered route table before and after the move.
- [Shared state or filesystem paths can be accidentally duplicated or changed] -> Keep one shared `BASE_DIR`, template instance, and URL helper; move the session mapping as a single module-level object with its handlers.
- [Import cycles can arise between the app and routers] -> Router modules import shared helpers and application dependencies directly, never import `app` or route modules from `main.py`.

## Migration Plan

1. Add the router package and shared web helper module.
2. Move page, user, symbol, vocabulary, and session handlers into their router modules, updating imports and shared references only as required.
3. Keep app construction and lifespan in `main.py`, import and include the five routers, and leave the existing placeholder handlers unchanged.
4. Compare route registrations and run the project's existing verification workflow to confirm paths, methods, schemas, statuses, and runtime behavior are preserved.

Rollback is a code revert: restore route definitions to `main.py` and remove the new router modules. No database or persisted data changes are part of this refactor.
