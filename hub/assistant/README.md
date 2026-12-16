# Vehicle assistant (Eclipse LMOS ARC agents, local model)

Two agents plus a topic filter, written on the Eclipse LMOS ARC libraries (0.235.0) and run by `VehicleAssistant.kt`:
- **health-explainer**: reads everything about one vehicle and writes the plain-language health report (JSON).
- **vehicle-helper**: answers an owner's typed question, looking facts up with read-only tools.
- **topic-gate**: refuses questions that are not about the owner's vehicle.

Model: `qwen2.5:7b` on Ollama (this machine only). Knowledge: `guide.md`. Tests: `eval/run_eval.py`, `eval-questions.json`.

## How a request flows
App -> hub API (checks the owner's login and vehicle) -> one-time ticket for that vehicle -> assistant service ->
tools call the hub's `/internal/assistant/*` routes with the ticket (read-only, not on the public address) -> model writes
the answer -> hub checks it. The health report is also checked by fixed rules (`explain.merge`): status never better than
the facts, missing faults added. If the assistant is down the app still gets the fixed-rule report.

## Start
1. Once: add `ASSISTANT_URL=http://172.18.0.1:8087` to `hub/.env`, then `docker compose up -d --build api`.
2. `./assistant/run.sh` (needs the model: `./scripts/ollama-model.sh`). Stop: `./assistant/run.sh stop`.
It does not start by itself after a reboot yet.

## Tests
- `python3 eval/run_eval.py --explain` against a fake hub (start the assistant with
  `HUB_INTERNAL_URL=http://127.0.0.1:8903 ASSISTANT_KEY=test-key`).
- Hub side: `api/tests/test_assistant.py` (throwaway container and database).

## Limits
Read-only. A 7B model sometimes misjudges; the safety net and the topic filter cover the known cases, but answers
should be treated as explanations, not diagnoses. First answer after the model has been idle for a day takes about a minute.
