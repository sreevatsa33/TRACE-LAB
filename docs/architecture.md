cat > docs/architecture.md <<'EOF'
# TRACE//LAB Architecture

## 1. Product Objective

Build a cloud-accessible AI agent reliability workbench that demonstrates how distributed tracing can reveal, explain, and help resolve failures in tool-using AI agents.

## 2. Primary Use Case

Repository Incident Investigation.

A user submits a repository and an issue description. The agent inspects source files, searches relevant code, examines test failures, and produces an evidence-backed investigation report.

## 3. System Components

### Frontend
React and TypeScript.

Responsibilities:
- Investigation interface
- Repository and session management
- Agent execution controls
- Trace exploration
- Experiment comparison
- Performance visualization

### Backend
Python and FastAPI.

Responsibilities:
- API endpoints
- Session management
- Agent lifecycle
- Experiment orchestration
- Model provider configuration
- Result persistence

### Agent Runtime
OpenAI Agents SDK with application-owned orchestration.

Responsibilities:
- Agent instructions
- Tool selection
- Execution limits
- Retry policies
- Result validation
- Investigation report generation

### Model Providers
Local Ollama inference during development and hosted inference for public demonstrations.

Provider-specific token reporting and cost calculations must be validated independently.

### MCP Integration
Selected AgentForge capabilities and purpose-built controlled experiment tools.

All tools must have explicit schemas, bounded execution, and documented permissions.

### Observability
Sentry Agent Tracing.

Capture:
- Agent invocations
- Model calls
- Tool executions
- Input and output tokens
- Latency
- Errors
- Conversation identifiers
- Relevant custom experiment metadata

## 4. Execution Flow

1. User submits an investigation.
2. Backend creates an experiment and conversation identifier.
3. Agent receives the investigation request.
4. Agent selects approved tools.
5. Tools execute and return structured results.
6. Agent evaluates the evidence.
7. Agent generates an investigation report.
8. Backend persists evaluation metrics.
9. Sentry receives execution telemetry.

## 5. Safety Boundaries

- No unrestricted shell execution.
- No unrestricted repository modifications.
- Read-only repository inspection by default.
- Test execution restricted to approved commands and isolated copies.
- Execution timeouts and bounded tool outputs.
- Secrets excluded from logs and public traces.
- Human approval required for sensitive operations.

## 6. Deployment

Frontend and backend will be independently deployable.

The hosted backend will manage model access, MCP tools, experiment execution, and Sentry instrumentation.

Local inference remains available for development and controlled comparisons.

## 7. Observability Principles

Sentry must capture actual agent behavior rather than fabricated or reconstructed telemetry.

Custom spans may supplement automatic instrumentation to associate traces with experiment IDs, scenario names, and optimization versions.

Conversation IDs must consistently identify multi-turn sessions.
EOF