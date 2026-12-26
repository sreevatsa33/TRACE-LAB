
# TRACE-LAB

### An AI Agent Reliability Workbench for investigating failures, replaying incidents, and testing interventions.

AI agents are becoming more complex. They call tools, make multiple model requests, and execute multi-step workflows.

When something goes wrong, the final response rarely explains the entire failure.

TRACE-LAB helps developers investigate what happened, inspect execution evidence, replay recorded incidents, and compare potential interventions using measurable reliability indicators.

The goal is to move AI debugging beyond inspecting the final answer.

## Why TRACE-LAB?

A failed AI interaction can involve several different problems:

- An incorrect tool call.
- An unexpected execution path.
- Excessive latency.
- Token usage that is difficult to explain.
- A failure that is hard to reproduce.
- A proposed fix whose impact has not been measured.

TRACE-LAB brings investigation, replay, experimentation, and reliability analysis into one workflow.

## Core Features

### 1. AI Agent Investigations

Create investigations around agent executions and inspect the evidence associated with an incident.

The investigation interface includes:

- Execution timelines.
- Evidence graphs.
- Failure analysis and autopsy workflows.
- Correlation between recorded events.
- Investigation-level reporting.

Instead of treating an agent failure as a single error message, TRACE-LAB helps developers examine the sequence of events behind it.

### 2. Observability with Sentry

TRACE-LAB integrates Sentry for application and AI execution observability.

The instrumentation is designed to make execution behavior easier to inspect, including model and tool activity where instrumented and available.

Sentry traces and spans should be treated as actual observability evidence, not simulated trace data.

### 3. Incident Replay

Recorded investigations can be opened through the replay workflow.

The replay endpoint is:

`GET /investigations/{investigation_id}/replay`

Replay reconstructs the investigation view from persisted evidence without executing the original agent again.

This makes it possible to inspect a recorded incident without depending on the original execution environment or repeating external actions.

### 4. Counterfactual Experiments

TRACE-LAB supports baseline-versus-intervention experiments.

The purpose is to evaluate a proposed change against a baseline and inspect whether the observed outcome differs.

This makes debugging more experimental:

1. Establish a baseline.
2. Define an intervention.
3. Compare the outcomes.
4. Inspect the resulting evidence.

### 5. Reliability Metrics

The workbench tracks reliability indicators such as:

- Success and failure rates.
- p50 and p95 latency.
- Provider-reported token usage.
- Model profiles.
- Failure distributions.
- Cost estimates when configured.

These measurements help developers understand reliability and performance beyond whether an agent produced an answer.

### 6. Reports

Investigation results can be exported in:

- Markdown.
- JSON.

Reports make it easier to preserve findings, share evidence, and communicate reliability results.

## Architecture

| Layer | Technology |
|---|---|
| Frontend | React 19, TypeScript |
| Frontend tooling | Vite |
| Backend | Python 3.13, FastAPI |
| Persistence | SQLite |
| Model interface | OpenAI-compatible API |
| Local model support | Ollama |
| Observability | Sentry |

The backend handles investigation workflows, persistence, replay, and experiment operations. The frontend provides the investigation and analysis interface.

## Privacy and Security

Privacy is an engineering requirement, not an afterthought.

TRACE-LAB is designed to:

- Exclude sensitive prompts and model outputs from persisted investigation data and telemetry.
- Exclude tool arguments from persisted investigation data and telemetry.
- Validate incoming request sizes.
- Apply security headers.
- Use correlation IDs to support request-level investigation.
- Avoid exposing secrets through diagnostic output.
- Exclude sensitive local directories and files from tool-safety operations.

Do not submit API keys, credentials, or private data as test inputs.

## Getting Started

### Prerequisites

- Python 3.13.
- Node.js and npm.
- Ollama or another compatible model API.
- Git.

### 1. Clone the Repository

```bash
git clone https://github.com/sreevatsa33/TRACE-LAB.git
cd TRACE-LAB
```

### 2. Set Up the Backend

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Start the API:

```bash
uvicorn backend.main:app --reload
```

### 3. Set Up the Frontend

Open another terminal:

```bash
cd TRACE-LAB/frontend
npm install
npm run dev
```

### 4. Run the Tests

Backend:

```bash
python -m pytest -q
```

Frontend production build:

```bash
cd frontend
npm run build
```

### 5. Run with a Local Model

TRACE-LAB supports OpenAI-compatible model APIs, including Ollama.

Start Ollama and make the intended model available before running an investigation. Configure the application to use the appropriate local API endpoint and model.

## Typical Workflow

1. Open an investigation.
2. Inspect the execution timeline and evidence graph.
3. Analyze the failure.
4. Replay the recorded incident.
5. Run a baseline-versus-intervention experiment.
6. Compare reliability metrics.
7. Export the investigation report.

## Project Goals

TRACE-LAB is built around three principles:

- **Understand failures:** inspect the evidence behind an agent's behavior.
- **Test improvements:** compare interventions rather than relying on intuition.
- **Measure reliability:** evaluate latency, token usage, and execution outcomes.

Reliable AI systems need more than good answers. They need observable, testable, and explainable execution.

## Project Status

TRACE-LAB is an evolving AI agent reliability workbench. Features and workflows are being developed and refined.

## Contributing

Contributions, bug reports, and technical suggestions are welcome.

For changes involving investigations, replay, experiments, or telemetry, include tests that demonstrate the expected behavior.

## License

See the repository for licensing information.
