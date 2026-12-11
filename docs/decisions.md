# Architecture Decision Records

## ADR-001: Hybrid Agent Foundation

Status: Accepted.

Use application-owned orchestration with explicit execution policies and selected AgentForge MCP capabilities.

## ADR-002: Hybrid Model Providers

Status: Accepted.

Use Ollama for local development and an OpenAI-compatible hosted provider for public demonstrations.

## ADR-003: Cloud Deployment

Status: Accepted.

Deploy the frontend and backend to public hosting environments with appropriate security boundaries.

## ADR-004: Sentry as Primary Observability Platform

Status: Accepted.

Use Sentry Agent Tracing as the primary source of agent execution evidence. Verify actual model calls, tool calls, token usage, and conversation grouping.

## ADR-005: Controlled Experimentation

Status: Accepted.

Use reproducible fault injection and baseline-versus-optimized comparisons. Performance claims must originate from recorded experiments.

## ADR-006: Repository Safety

Status: Accepted.

Use read-only repository inspection by default and isolated execution for approved tests.
