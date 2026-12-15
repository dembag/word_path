# Tasks

## 1. Adapt the session start route

- [x] 1.1 Replace the duplicated `start_session` workflow with `create_practice_session` and map the three service exceptions to the existing HTTP status codes and details; inspect the route to confirm its path, method, response model, and dependency are preserved.

## 2. Update session start characterization coverage

- [x] 2.1 Patch vocabulary, random-choice, and question-generation dependencies in `services.session_start` while continuing to call the route; inspect assertions for saved, omitted, and absent locations and unchanged HTTP errors.
- [x] 2.2 When the user requests verification, run the focused session tests and confirm the route mapping and service-owned dependency patches pass without changing the existing behavior.
