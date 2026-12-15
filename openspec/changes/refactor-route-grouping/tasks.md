# Tasks

## 1. Router foundation

- [x] 1.1 Add the `routers` package and shared web helpers for `BASE_DIR`, Jinja templates, and `static_symbol_url`; verify `main.py` can import the shared helpers without importing route modules.
- [x] 1.2 Record the current FastAPI route table (path, methods, response model, status code, and schema visibility) as a comparison reference before moving handlers.

## 2. Move page and profile routes

- [x] 2.1 Move the six browser page handlers into `routers/pages.py`, preserving decorators and handler bodies; verify their registered route metadata matches the recorded route table.
- [x] 2.2 Move user CRUD handlers into `routers/users.py` and update `main.py` to include the page and user routers; verify all moved route metadata matches the reference and user file cleanup still resolves through the shared base directory.

## 3. Move symbols and vocabulary routes

- [x] 3.1 Move shared and custom symbol handlers into `routers/symbols.py`, preserving upload, rendering, persistence, and assignment behavior; verify both symbol routes retain their registered metadata.
- [x] 3.2 Move learner vocabulary handlers into `routers/vocabulary.py` and include the router; verify all vocabulary route metadata matches the reference.

## 4. Move session routes and integrate

- [x] 4.1 Move session start, attempt, and completion handlers plus the `session_answers` mapping into `routers/sessions.py`; verify the mapping remains a single process-local object used by all three handlers.
- [x] 4.2 Include the session router and remove only the moved handlers and imports from `main.py`; verify the complete registered route table matches the pre-refactor reference, the application imports successfully, and the progression/report placeholders remain unchanged.
