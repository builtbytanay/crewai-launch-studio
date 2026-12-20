# CrewAI Launch Studio

A three-agent CrewAI service that turns a product brief and supplied source notes into an evidence-linked launch plan. Includes an offline scripted demo and an opt-in live LLM mode.

**Evidence analyst → launch strategist → critical reviewer.** Each task has a typed output, later tasks receive explicit prior-task context, and the final result is checked against the supplied sources.

## Run in five minutes

Requires Python 3.11–3.13 and [uv](https://docs.astral.sh/uv/). The committed lockfile pins transitive dependencies; no provider key is needed for demo mode.

```sh
uv sync --frozen
cp .env.example .env
uv run --frozen python -m launch_studio.cli
uv run --frozen uvicorn launch_studio.api:app --env-file .env \
  --host 127.0.0.1 --port 8000 --workers 1 --log-config launch_studio/logging.json
```

Open <http://localhost:8000/docs>. For protected endpoints, supply the `X-API-Key` header with your configured `APP_API_KEY`. The example token is for local development only.

```sh
curl http://localhost:8000/plans \
  -H 'Content-Type: application/json' \
  -H 'X-API-Key: local-development-token-change-me' \
  --data-binary @examples/brief.json
```

The response contains `run_id`, `mode`, `elapsed_ms`, and a plan with findings, quoted evidence, experiments, measurable targets, assumptions, and risks. Retrieve a saved result with `GET /runs/{run_id}` and the same authentication header. The CLI writes `data/demo-plan.json`.

## What demo and live mean

| Mode | Orchestration | Responses | External model calls |
| --- | --- | --- | --- |
| `demo` (default) | Actual CrewAI agents and sequential tasks | Scripted fixture provider using the first supplied source | None |
| `live` | Same agents, tasks, schemas, and evidence validation | Configured OpenAI model | Yes, billable |

The demo demonstrates plumbing; it does not perform intelligent market research. The synthetic example notes are fictional. A network-denied integration test executes the real three-agent demo workflow.

To opt into live mode, edit your **local** `.env`:

```dotenv
APP_MODE=live
APP_API_KEY=replace-with-a-long-random-service-token
LLM_MODEL=openai/YOUR_ENABLED_MODEL_ID
OPENAI_API_KEY=YOUR_PROVIDER_KEY
```

Select a model enabled on your provider account that supports the configured Chat Completions parameters, including `max_tokens`. Restart the service after changes. Provider configuration follows the [CrewAI LLM documentation](https://docs.crewai.com/en/concepts/llms). No live provider call is made by the tests or CI; live-model quality and compatibility require your own validation.

Briefs and source notes are sent to the configured model provider in live mode. There is no web search, URL fetching, browser automation, file access tool, or code execution tool in this crew. Research means analysis of the evidence **you supply**.

## Architecture

```mermaid
flowchart LR
    B[Brief + source notes] --> API[Authenticated FastAPI API]
    API --> A[Evidence analyst]
    A --> S[Launch strategist]
    A --> R[Critical reviewer]
    S --> R
    R --> V[Schema + source ID + exact quote checks]
    V --> DB[(SQLite result store)]
    DB --> O[Versioned HTTP response / saved run]
```

The API is versioned as application version `1.0.0`; response fields are defined by `RunResult`. Run IDs identify individual executions, not model versions.

| Operational feature | Behavior |
| --- | --- |
| Authentication | Shared `X-API-Key` on generation and saved results; minimum 24-character configured token |
| Input bounds | 64 KiB HTTP body, 1–8 unique sources, bounded fields, unknown fields rejected |
| Admission control | One running crew per process; overlapping generation requests get `503` and `Retry-After` |
| LLM limits | Three agent iterations, 45-second provider request timeout, provider retries disabled, 2,500 output-token limit per response |
| Evidence validation | Each final finding must reference a supplied source and contain an exact nonempty quote; experiments must use known source IDs |
| Persistence | SQLite WAL; completed validated results survive restart; source input objects are not stored |
| Errors | Generic `502` for generation/storage failures; app error logs omit exception strings, prompts, and API keys |
| Health | Public `/health/live` and `/health/ready`; readiness validates startup configuration and database access, not provider connectivity |
| Telemetry | Optional CrewAI/OpenTelemetry telemetry and tracing disabled by default before imports |
| Container | Non-root user, one worker, persistent data volume, health check, loopback-bound Compose port |

The exact-quote check verifies provenance, not factual truth or whether a claim follows logically from its quote. Prompt instructions help separate source data from instructions but do not guarantee prompt-injection immunity. Review the resulting plan before using it.

## Tests and CI

```sh
uv run --frozen ruff check .
uv run --frozen pytest -q
```

Tests cover actual offline CrewAI execution with network connections denied, explicit task context, invalid citations, missing live credentials, API authentication, validation, body limits, persistence after restart, redacted provider failures, and concurrent-request rejection.

GitHub CI also runs the demo CLI, builds the Docker image, and executes a real CrewAI `/plans` request inside the container. Upstream CrewAI currently emits deprecation warnings; these are visible in test output.

## Docker

```sh
cp .env.example .env
docker compose up --build
```

Compose stores results in a named volume at `/app/data`. Change `.env` locally before live use; secrets are excluded from Git and Docker build context. The complete dependency lockfile is shared between local development, CI, and the container.

## Deployment boundaries

This is a production-oriented reference service, not a deployed or load-tested platform. It runs synchronous crews in a single application worker. Admission control is per process; adding replicas needs a shared queue/worker pool. SQLite is appropriate for a small single-instance service, not shared network-volume scaling.

Provider timeouts and agent execution limits do not guarantee immediate cancellation of an already-started provider call. Repeated requests create new runs and can incur new charges; there is no idempotency or billing cap. Use provider budgets and an external worker supervisor for hard execution limits. Client disconnects do not necessarily cancel a running crew.

Before public exposure, configure authenticated TLS ingress, rate limits, request timeouts, monitoring, and retention/deletion of stored plans. Authentication uses one shared token with access to all saved runs; multi-user authorization is not implemented. Output plans can contain source quotations even though original input objects are not stored. CrewAI keeps its own local execution metadata under `data/crewai` by default; protect and expire the whole data directory as appropriate.

## Project map

```text
launch_studio/
  crew.py       # Three agents, sequential tasks, live and scripted providers
  schemas.py    # Input/output schemas and source validation
  api.py        # Authenticated generation, saved runs, health, admission control
  store.py      # SQLite persistence
  cli.py        # Offline CLI demonstration
examples/brief.json
tests/
.github/workflows/ci.yml
Dockerfile
compose.yaml
uv.lock
```

Banglay: prothome demo chalao, nijer brief ar source notes dao, tarpor result-er quote ar assumption check koro. Live mode-e provider key lagbe ar model usage-er khoroch hobe.
