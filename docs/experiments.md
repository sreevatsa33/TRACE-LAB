# Experimental Methodology

## Objective

Determine whether Sentry Agent Tracing can reveal meaningful reliability, latency, and token-efficiency problems in a tool-using AI agent.

## Failure Scenarios

- TOOL//TIMEOUT: controlled latency in an approved tool.
- TOOL//SCHEMA: malformed or unexpected tool results.
- RETRY//LOOP: controlled failures that trigger repeated calls.
- CONTEXT//WASTE: redundant repository reads.
- TOOL//ERROR: intermittent tool failures.

## Evaluation Metrics

### Reliability
- Task success rate
- Tool success rate
- Failure recovery rate
- Retry count

### Performance
- Total execution duration
- p50 and p95 latency
- Individual tool durations

### Model Efficiency
- Input and output tokens
- Model calls per investigation
- Estimated inference cost

## Experimental Controls

- Keep task inputs equivalent.
- Record model, provider, and configuration.
- Record scenario and experiment identifiers.
- Preserve raw experiment data.
- Record failed runs rather than excluding them.
- Separate local and hosted inference results.

## Statistical Reporting

Report sample sizes, median values, relevant percentiles, and uncertainty where appropriate. Do not claim improvements based on isolated runs.
