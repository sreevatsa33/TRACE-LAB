cat > docs/decisions.md <<'EOF'
# Architecture Decision Records

## ADR-001: Hybrid Agent Foundation

Status: Accepted

Decision:
Use a custom application-owned orchestration layer with the OpenAI Agents SDK and selected AgentForge MCP capabilities.

Reason:
Maintain control over experiments and execution policies while reusing supported agent and tool infrastructure.

Constraint:
Validate the Sentry integration and model-provider compatibility before final dependency pinning.

## ADR-002: Hybrid Model Providers

Status: Accepted

Decision:
Use Ollama for local development and a hosted provider for the public demonstration.

Reason:
Keep development costs low while making the public application accessible.

Constraint:
Validate tool calling, token reporting, latency, and model compatibility independently.

## ADR-003: Cloud Deployment

Status: Accepted

Decision:
Deploy the frontend and backend to public hosting environments.

Reason:
Judges must be able to access and test the application without installing local dependencies.

## ADR-004: Sentry as Primary Observability Platform

Status: Accepted

Decision:
Use Sentry Agent Tracing as the primary source of agent execution evidence.

Reason:
The challenge explicitly evaluates meaningful use of Sentry tracing.

Constraint:
Verify actual model calls, tool calls, token usage, and conversation grouping in Sentry.

## ADR-005: Controlled Experimentation

Status: Accepted

Decision:
Use reproducible fault injection and baseline-versus-optimized comparisons.

Reason:
Make debugging claims measurable and independently explainable.

## ADR-006: Repository Safety

Status: Accepted

Decision:
Use read-only repository inspection by default and isolated execution for approved tests.

Reason:
Prevent arbitrary agent actions against user-provided repositories.
EOF