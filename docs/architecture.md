# TRACE//LAB Architecture

## Product Objective

Build a cloud-accessible AI agent reliability workbench that demonstrates how distributed tracing can reveal, explain, and help resolve failures in tool-using AI agents.

## Primary Use Case

Repository Incident Investigation.

A user submits a repository path and issue description. The agent inspects source files, searches relevant code, and produces an evidence-backed investigation report.

## System Components

### Frontend
React and TypeScript.

### Backend
Python and FastAPI. Responsible for API endpoints, investigation lifecycle, configuration, and persistence.

### Agent Runtime
Application-owned orchestration with bounded model and tool execution.

### Model Providers
Ollama for local development and an OpenAI-compatible hosted provider for public demonstrations.

### Repository Tools
Explicitly approved, read-only file listing, text search, and file reading.

### MCP Integration
Selected AgentForge capabilities and purpose-built controlled experiment tools.

### Observability
Sentry Agent Tracing. Capture actual model calls, tool executions, latency, token usage, errors, and experiment metadata.

## Execution Flow

1. User submits an investigation.
2. Backend creates an investigation identifier.
3. Agent receives the issue.
4. Agent selects approved tools.
5. Tools execute and return structured evidence.
6. Agent generates an investigation report.
7. Backend persists the result and metrics.
8. Observability captures execution telemetry.

## Safety Boundaries

- No unrestricted shell execution.
- No unrestricted repository modifications.
- Read-only repository inspection by default.
- Tool allowlisting and bounded outputs.
- No intentional secret collection.
- Hosted deployment requires authentication and isolated repository access.

## Deployment

Frontend and backend will be independently deployable. Local inference remains available for development and controlled comparisons.
