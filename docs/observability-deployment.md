# Observability configuration

## Included instrumentation

- Request correlation ID returned in the X-Request-ID response header.
- Structured request logs use route templates and omit query strings, authorization headers, prompts and customer data.
- Process-local Prometheus metrics include HTTP request counts and latency histograms, RAG outcomes, LLM request counts, token usage and estimated cost.
- Optional OpenTelemetry spans cover HTTP requests, RAG workflows and retrieval.
- Tenant administrators can inspect the metrics endpoint at /ops/metrics and the Audit & Access dashboard in the UI.

## Enable OTLP traces

The Docker image installs the optional observability dependencies. Set these variables in the root .env file:

- OTEL_EXPORTER_OTLP_TRACES_ENDPOINT — full OTLP/HTTP traces endpoint, such as http://otel-collector:4318/v1/traces.
- OTEL_SERVICE_NAME — service name attached to exported spans.

The collector must be reachable from the API container. Leave the endpoint empty to disable exporting. For a local Python install, install the optional extra with:

    pip install -e ".[observability]"

Span attributes intentionally omit tenant IDs, user IDs, raw questions, prompts, document contents, customer records and credentials.

## Configure estimated LLM cost

Set LLM_INPUT_COST_PER_1K_USD and LLM_OUTPUT_COST_PER_1K_USD using the current provider/model rates. Both default to zero, which disables cost estimates. Rates are not embedded in code because provider pricing changes.

## Metrics and limitations

- GET /ops/metrics requires an authenticated tenant-administrator bearer token.
- Metrics are process-local and reset when the API restarts.
- The in-process registry is suitable for a single-process portfolio demo, not multi-replica production aggregation.
- Configure a durable Prometheus-compatible collector, secure machine-to-machine scrape identity, dashboards and alert delivery before production.
- Average latency and counts shown in the UI are snapshots from the API process, not historical service-level reporting.
