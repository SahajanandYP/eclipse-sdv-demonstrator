# 9. AI assistant (Eclipse LMOS)

## 9.1 What it does and why
Raw diagnostics are names and numbers that a non-engineer cannot read. The assistant gives the owner (a) an automatic **plain-language health report**
and (b) a place to **ask questions** ("Why hasn't my update installed?"). It uses the **Eclipse LMOS ARC** agent framework and a **local** language model, so
vehicle data never leaves the hub, there is no per-question cost, and it works without an external AI service.

## 9.2 Components
| Part | Detail |
|---|---|
| Model | `qwen2.5:7b` (4.7 GB) served by Ollama 0.40.19 on the Jetson's GPU, bound to `127.0.0.1:11434`, kept loaded for 24 h; about 22 tokens per second; a cold load takes about a minute |
| Agent framework | Eclipse LMOS ARC 0.235.0 (Kotlin) with LangChain4j's Ollama client, Java 21 and JBang, installed under `~/.local/lmos` |
| Assistant service | `hub/assistant/VehicleAssistant.kt`, a small HTTP service bound to the hub's Docker network address `172.18.0.1:8087` (reachable by the API container, not by the LAN); one request at a time, a short queue, 120 s time limit |
| Knowledge | `hub/assistant/guide.md`: tone and rules, parts and fault codes explained, how updates work, thresholds, what the assistant must never do |
| Hub integration | `hub/api/app/assistant.py` (tickets, read-only tool routes, report cache) and `hub/api/app/explain.py` (fixed-rule text and the safety net) |
| Start | `hub/assistant/run.sh` (starts Ollama if needed and the service); it does not start by itself after a reboot yet |

ARC's own command-line runner was not used: its published launcher points at a build that no longer exists. The service is written directly on the released ARC libraries.

## 9.3 The agents
| Agent | Job | Tools |
|---|---|---|
| `topic-gate` | Routes a message: **VEHICLE** (about the vehicle), **CHAT** (small talk), **OTHER** (anything else) | none |
| `friendly-chat` | Warm one-or-two-sentence replies to greetings, thanks, goodbyes, "can you help me", "what can you do"; states no vehicle facts | none |
| `vehicle-helper` | Answers vehicle questions in kind, plain words, after looking up the facts | `get_full_report`, `get_vehicle_status`, `get_faults`, `get_system_health`, `get_update_status`, `get_recent_events`, `get_battery_history` |
| `health-explainer` | Produces the health report as JSON, following a checklist (presence, data source, battery, active faults, updates, storage, memory, parts) | `get_full_report` |

Small talk is a separate agent on purpose: a first version that mixed friendliness into the main prompt made the model greet every question and skip the lookups.
The router sends anything about the vehicle to the helper, declines clearly unrelated requests kindly, and sends questions that name another vehicle id to a fixed refusal before any model runs.

## 9.4 How a question is kept safe
```
 app ─► API: login, vehicle allowed? ─► one-time ticket (this vehicle, 4 minutes) ─► assistant service
        ◄── answer checked and cleaned ◄── agent ◄── tools call /internal/assistant/* with the ticket (read only)
```
- The vehicle is fixed by the hub's ticket, not by the model; a tool cannot read another vehicle. The service-to-API key is derived from the hub's signing secret (no new secret to store).
- Tool routes are read only, are not on the public address, and refuse an expired or unknown ticket.
- Limits: 500-character questions, 6 questions a minute per account, 120 s per answer.
- The assistant cannot control anything and says so; it must not invent app menus or steps; answers are plain text (markdown and emojis are stripped).
- Current faults are kept apart from history: the report data separates `active_faults_now` from `earlier_events`, and the instructions say history is never a current problem.

## 9.5 The health report and its safety net
`GET /vehicles/{id}/health` answers **at once** with a fixed-rule report and starts the AI report in the background (cached 3 minutes, regenerated when the vehicle's state changes);
the next calls return the AI report (`ai_state: ready`). Before the AI text is shown, `explain.merge` checks it:
| Check | Effect |
|---|---|
| Status never better than the facts | `offline` if the vehicle is offline; `problem` or `attention` if the fixed rules find a bad or warning item |
| Missing items | Any bad or warning item (an active fault, storage, battery, connection) the AI did not mention is added, marked `source: rules` |
| History shown as current | A fault code that is not active now is shown as info text starting "Earlier:" and does not raise the status |
| Malformed output | Invalid levels, oversized text, junk items are cleaned; invalid JSON falls back to the rules report |
| Assistant down or slow | The fixed-rule report is returned with `ai_state: unavailable` or `pending` |
Typed answers (Ask) do not have this net; they carry the "can be wrong" label.

## 9.6 Evaluation
`hub/assistant/eval-questions.json` holds 20 questions across nine vehicle situations (healthy, offline, update waiting for Neutral or for battery, rolled back,
CAN silent, low battery, low storage, simulated data) plus control requests, off-topic, other-vehicle, unknown-detail and small-talk cases; `eval/run_eval.py` runs them against a
fake hub (no real data) and also checks the health report for each situation. Latest result: **20 of 20 questions pass**; the health reports pass their status checks.
Known weaknesses: threshold judgement can be soft (the model once called 5 % free storage "not critical"; the report's safety net corrects this, typed answers do not),
answers vary run to run, and the first answer after idle is slow. The model is small: treat answers as explanations, not diagnoses.

## 9.7 What would change for production
A larger model or a hosted one behind the same service; automatic start; metrics and logging of questions; a review loop that collects real questions to improve the guide (fine-tuning
is not recommended before there are hundreds of reviewed examples; instructions and reference notes change instantly, a trained model does not).
