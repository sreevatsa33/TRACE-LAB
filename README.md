
# TRACE-LAB

### AI Agent Reliability Workbench

**Investigate. Reproduce. Measure. Improve.**

A reliability workbench for understanding AI agent execution, investigating failures, comparing model behavior, and measuring system reliability.

[![Python](https://img.shields.io/badge/Python-3.13+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-Frontend-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Vite](https://img.shields.io/badge/Vite-Build-646CFF?logo=vite&logoColor=white)](https://vite.dev/)

---

## Overview

AI agents can fail in ways that are difficult to reproduce, understand, and debug. Failed model calls, unsuccessful tool executions, unexpected latency, and inconsistent model behavior can make agents unreliable and difficult to maintain.

**TRACE-LAB** is an AI Agent Reliability Workbench designed to make these problems observable and measurable.

It brings investigation workflows, execution timelines, evidence relationships, failure analysis, incident replay, counterfactual experiments, reliability metrics, and report generation into one workspace.

Instead of relying entirely on model-generated explanations, TRACE-LAB emphasizes recorded execution evidence and measurable outcomes.

## Features

### Investigation Engine

Organize AI agent reliability investigations and examine execution evidence through a centralized workflow.

### Sentry Agent Tracing

Integrate Sentry instrumentation into AI agent workflows to support execution observability and debugging.

### Incident Command Center

Centralize investigation context and provide an interface for examining agent execution incidents.

### Execution Timeline

Visualize recorded execution events chronologically to understand the progression of an investigation.

### Evidence Graph

Connect related evidence and investigation events to make relationships between execution failures easier to understand.

### Failure Autopsy

Examine recorded failure evidence and investigate possible causes instead of relying solely on generated explanations.

### Incident Replay

Reconstruct persisted execution evidence without re-executing the original agent.

Replay uses recorded information and avoids exposing sensitive prompts and tool contents.

### Counterfactual Experiments

Compare baseline and intervention model executions using the same supplied task and configuration.

Recorded measurements include:

- Model execution status
- Execution latency
- Provider-reported prompt tokens
- Provider-reported completion tokens
- Sanitized failure categories
- Experiment timestamps

### Reliability Fingerprint

Calculate evidence-based reliability metrics from persisted experiment records.

Metrics include:

- Success rate
- Failure rate
- p50 execution latency
- p95 execution latency
- Prompt and completion token consumption
- Model-specific reliability profiles
- Failure distribution
- Optional cost estimates using explicitly configured pricing

Missing measurements remain unavailable rather than being represented as zero.

### Investigation Reports

Export reliability and experiment evidence in Markdown and JSON formats.

Reports include recorded experiment outcomes, reliability metrics, and measurement limitations while excluding prompts and model outputs.

### Security Hardening

Security-related functionality includes:

- Request correlation IDs
- HTTP security response headers
- Validation of declared request body sizes
- Repository secret-scanning checks
- Security and deployment documentation

These protections complement rather than replace authentication, authorization, rate limiting, and deployment-level security controls.

---

## Architecture

The system is organized around a React frontend, FastAPI backend, persistent investigation data, model-provider integrations, and observability.

| Component | Responsibility |
|---|---|
| React frontend | Investigation dashboards and visualization |
| FastAPI backend | API endpoints and investigation workflows |
| SQLite | Persistent investigation and experiment records |
| Ollama | Local model inference |
| OpenAI-compatible API | Model execution interface |
| Sentry | Application and agent observability |

## Technology Stack

| Layer | Technology |
|---|---|
| Frontend | React |
| Language | TypeScript |
| Frontend tooling | Vite |
| Backend | Python |
| API framework | FastAPI |
| Data persistence | SQLite |
| Model execution | OpenAI-compatible API |
| Local model provider | Ollama |
| Observability | Sentry |
| Testing | Pytest |
| Version control | Git and GitHub |

---

## Project Structure

The repository is organized into backend services, frontend components, automated tests, documentation, and utility scripts.

- `backend/` — API endpoints, investigation logic, experiments, replay, reliability metrics, reports, and security middleware.
- `frontend/` — React and TypeScript application.
- `tests/` — Backend regression and feature tests.
- `docs/` — Architecture, security, demo, submission, and release documentation.
- `scripts/` — Security scanning and release validation utilities.

---

## Getting Started

### Prerequisites

- Python 3.13 or compatible version
- Node.js 22 or compatible version
- npm
- Git
- Ollama or another OpenAI-compatible model provider
- Sentry project and DSN for telemetry integration

### Clone the repository

```bash
git clone https://github.com/sreevatsa33/TRACE-LAB.git
cd TRACE-LAB
```

### Backend setup

Create and activate a virtual environment:

```bash
python -m venv .venv
source .venv/bin/activate
```

Install the project's Python dependencies:

```bash
pip install -r requirements.txt
```

### Frontend setup

```bash
cd frontend
npm install
npm run dev
```

### Model provider

TRACE-LAB supports an Ollama-based local model workflow through an OpenAI-compatible API.

Example configuration:

- Base URL: `http://localhost:11434/v1`
- Example model: `qwen2.5:3b`

Ensure Ollama is running and the selected model is available before running model-dependent experiments.

### Sentry configuration

Configure your Sentry DSN through the project's environment configuration.

Do not commit API keys, DSNs containing sensitive credentials, or other secrets.

### Backend startup

Start the FastAPI application using the entry point configured in the repository. For example, if the application is exposed as `app` in `backend/main.py`:

```bash
uvicorn backend.main:app --reload
```

---

## Testing

### Backend tests

Run from the repository root:

```bash
python -m pytest -q
```

### Frontend production build

```bash
cd frontend
npm run build
```

### Security checks

```bash
python scripts/security_check.py
```

### Release validation

```bash
python scripts/release_check.py
```

---

## Reliability and Measurement Philosophy

TRACE-LAB is built around evidence-based reliability analysis.

A reliability dashboard is only useful when its measurements accurately represent what happened during execution.

The project follows several principles:

- **No fabricated token usage:** Token counts are recorded only when reported by the model provider.
- **No assumed costs:** Cost estimates require explicitly configured model pricing.
- **Evidence-based replay:** Incident replay reconstructs persisted evidence rather than silently executing an agent again.
- **Privacy-conscious telemetry:** Sensitive prompts, model outputs, and tool contents should not be included in telemetry attributes or reports.
- **Explicit limitations:** Metrics that cannot be measured from available records should remain unavailable.
- **Reproducibility:** Experiments preserve relevant metadata to support comparison of execution outcomes.

## Current Limitations

- Token metrics depend on provider-reported usage.
- Cost estimates depend on explicitly configured model pricing.
- Reliability metrics are limited to persisted experiment data.
- Retry, recovery, and tool-success rates require corresponding execution records.
- Incident replay reconstructs stored evidence; it does not re-run the original agent.
- Sentry telemetry must be verified in the connected Sentry project to establish successful end-to-end instrumentation.

These limitations are intentional: TRACE-LAB avoids presenting estimates as verified measurements.

---

## Documentation

- [Architecture](docs/architecture.md)
- [Security Hardening](docs/security-hardening.md)
- [Demo Script](docs/DEMO_SCRIPT.md)
- [Challenge Submission](docs/CHALLENGE_SUBMISSION.md)
- [Release Checklist](docs/RELEASE_CHECKLIST.md)

---

## Roadmap

- [x] Investigation foundation
- [x] Investigation engine
- [x] Trace data architecture
- [x] Sentry Agent Tracing integration
- [x] React and TypeScript frontend
- [x] Incident Command Center
- [x] Execution Timeline
- [x] Evidence Graph
- [x] Failure Autopsy
- [x] Incident Replay
- [x] Counterfactual Experiments
- [x] Reliability Fingerprint
- [x] Investigation Reports
- [x] Security hardening implementation
- [ ] Final release validation
- [ ] End-to-end demo and submission

---

## Contributing

Contributions, bug reports, and suggestions are welcome.

1. Fork the repository.
2. Create a feature branch.
3. Implement and test your changes.
4. Submit a pull request with a clear description of the problem and solution.

Please avoid committing credentials, private prompts, sensitive execution data, or other secrets.

## Author

**Sreevatsa Rajesh**

- GitHub: [@sreevatsa33](https://github.com/sreevatsa33)
- Repository: [TRACE-LAB](https://github.com/sreevatsa33/TRACE-LAB)

---

<div align="center">

**TRACE-LAB — Making AI agent reliability measurable.**

</div>
