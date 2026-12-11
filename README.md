# TRACE//LAB

An AI Agent Reliability Workbench.

TRACE//LAB investigates, reproduces, and evaluates failures in tool-using AI agents.

## Core Capabilities

- AI-powered repository incident investigation
- Controlled repository inspection tools
- Local and hosted OpenAI-compatible model providers
- Reproducible fault injection
- Sentry Agent Tracing
- Execution and conversation analysis
- Token, latency, reliability, and cost evaluation

## Architecture

- Frontend: React and TypeScript
- Backend: Python and FastAPI
- Agent runtime: Application-owned orchestration
- Tool integration: MCP and selected AgentForge capabilities
- Local inference: Ollama
- Hosted inference: OpenAI-compatible provider
- Observability: Sentry Agent Tracing
- Persistence: SQLite

## Experimental Focus

1. Tool latency
2. Tool schema violations
3. Repeated tool calls and retry loops
4. Unnecessary context consumption
5. Intermittent tool failures

## Day 2

Implemented the first repository investigation vertical slice:

- Model-provider abstraction
- Approved read-only repository tools
- Bounded tool execution
- Investigation orchestration
- FastAPI endpoints
- SQLite result persistence
- Initial automated tests

## Safety

The initial API is intended for local development. Do not expose it publicly without authentication, repository isolation, and deployment-specific access controls.

## Challenge

Sentry Agent Tracing Challenge 2026.

Submission deadline: December 27, 2026.

## License

MIT
