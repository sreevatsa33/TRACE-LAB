cat > docs/experiments.md <<'EOF'
# Experimental Methodology

## Objective

Determine whether Sentry Agent Tracing can reveal meaningful reliability, latency, and token-efficiency problems in a tool-using AI agent.

## Failure Scenarios

### TOOL//TIMEOUT
Introduce controlled latency into an approved tool.

Investigate:
- Tool duration
- Overall execution latency
- Timeout behavior
- Recovery behavior

### TOOL//SCHEMA
Return a deliberately malformed or unexpected tool result.

Investigate:
- Tool execution errors
- Agent response to invalid results
- Recovery and validation behavior

### RETRY//LOOP
Introduce a controlled failure that can trigger repeated tool calls.

Investigate:
- Number of repeated calls
- Token overhead
- Total execution duration
- Retry policy effectiveness

### CONTEXT//WASTE
Create an investigation task that encourages redundant repository reads.

Investigate:
- Repeated tool invocations
- Input token growth
- Context overhead
- Unnecessary execution steps

### TOOL//ERROR
Introduce intermittent tool failures.

Investigate:
- Tool error rate
- Successful recovery
- Final task success
- Retry overhead

## Evaluation Metrics

### Reliability
- Task success rate
- Tool success rate
- Failure recovery rate
- Retry count

### Performance
- Total execution duration
- p50 latency
- p95 latency
- Individual tool durations

### Model Efficiency
- Input tokens
- Output tokens
- Total tokens
- Model calls per investigation
- Estimated inference cost

## Experimental Controls

- Keep task inputs equivalent across comparisons.
- Record model and model version.
- Record provider and configuration.
- Record experiment and scenario identifiers.
- Use repeatable fault injection.
- Separate local and hosted inference results.
- Preserve raw experiment data.
- Record failed runs rather than excluding them.

## Baseline and Optimization

Each scenario will have a baseline configuration and an optimized configuration.

The same evaluation tasks and comparable conditions must be used for both.

Optimization claims must be supported by actual measurements.

## Statistical Reporting

Report sample sizes, mean or median values, relevant percentiles, and uncertainty where appropriate.

Do not claim improvements based on isolated runs.

Do not treat local inference cost as equivalent to hosted API cost.
EOF