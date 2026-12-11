cat > README.md <<'EOF'
# TRACE//LAB

An AI Agent Reliability Workbench.

TRACE//LAB is an observability-driven environment for investigating, reproducing, and improving failures in tool-using AI agents.

The project combines a repository investigation agent, controlled MCP tools, reproducible fault injection, quantitative evaluation, and Sentry Agent Tracing.

## Core Capabilities

- AI-powered repository incident investigation
- MCP-based tool execution
- Local and hosted model providers
- Controlled agent failure injection
- Sentry Agent Tracing
- Conversation and execution analysis
- Token, latency, reliability, and cost evaluation
- Baseline versus optimized agent comparisons

## Architecture

- Frontend: React and TypeScript
- Backend: Python and FastAPI
- Agent runtime: OpenAI Agents SDK with custom orchestration
- Tool integration: MCP and selected AgentForge capabilities
- Local inference: Ollama
- Hosted inference: OpenAI-compatible provider
- Observability: Sentry Agent Tracing
- Initial persistence: SQLite

## Experimental Focus

TRACE//LAB investigates five failure categories:

1. Tool latency
2. Tool schema violations
3. Repeated tool calls and retry loops
4. Unnecessary context consumption
5. Intermittent tool failures

## Evaluation

Agent behavior is evaluated through repeated controlled experiments using:

- Task success rate
- Tool failure rate
- Retry count
- p50 and p95 latency
- Input and output tokens
- Total token consumption
- Estimated inference cost
- Failure recovery rate

All reported performance results must originate from recorded experiments.

## Project Status

Day 1: Project specification and repository foundation.

## Challenge

Sentry Agent Tracing Challenge 2026

Submission deadline: December 27, 2026.

## License

MIT
EOF