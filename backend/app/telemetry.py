from __future__ import annotations

import json
import logging
import os
import re
import threading
from contextlib import contextmanager
from collections import defaultdict
from typing import Any

logger = logging.getLogger("customer_support.telemetry")


class MetricsRegistry:
    """Process-local metrics without tenant, user, prompt, or customer labels."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._http: dict[tuple[str, str, int], list[float]] = defaultdict(lambda: [0, 0.0, [0] * 11])
        self._llm: dict[tuple[str, str], list[float]] = defaultdict(lambda: [0, 0.0, 0.0, 0.0])
        self._workflow: dict[tuple[str, str], int] = defaultdict(int)
        self._cost_microusd: dict[str, int] = defaultdict(int)

    def observe_http(self, method: str, route: str, status: int, duration: float) -> None:
        with self._lock:
            value = self._http[(method, route, status)]
            value[0] += 1
            value[1] += max(duration, 0.0)
            for index, bound in enumerate((0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0)):
                if duration <= bound:
                    value[2][index] += 1

    def observe_llm(self, model: str, status: str, duration: float,
                    prompt_tokens: int = 0, completion_tokens: int = 0,
                    estimated_cost: float = 0.0) -> None:
        safe_model = re.sub(r"[^a-zA-Z0-9_.-]", "_", model)[:64] or "unknown"
        with self._lock:
            value = self._llm[(safe_model, status)]
            value[0] += 1
            value[1] += max(duration, 0.0)
            value[2] += max(prompt_tokens, 0)
            value[3] += max(completion_tokens, 0)
            self._cost_microusd[safe_model] += int(max(estimated_cost, 0.0) * 1_000_000)

    def observe_workflow(self, workflow: str, outcome: str) -> None:
        with self._lock:
            self._workflow[(workflow[:48], outcome[:48])] += 1

    def render_prometheus(self) -> str:
        lines = [
            "# HELP app_http_requests_total Total HTTP requests.",
            "# TYPE app_http_requests_total counter",
            "# HELP app_http_request_duration_seconds HTTP request latency histogram.",
            "# TYPE app_http_request_duration_seconds histogram",
            "# HELP app_http_request_duration_seconds_sum Total HTTP request duration.",
            "# TYPE app_http_request_duration_seconds_sum counter",
            "# HELP app_http_request_duration_seconds_count Number of HTTP requests.",
            "# TYPE app_http_request_duration_seconds_count counter",
            "# HELP app_llm_requests_total LLM provider requests.",
            "# TYPE app_llm_requests_total counter",
            "# HELP app_llm_tokens_total LLM tokens by direction.",
            "# TYPE app_llm_tokens_total counter",
            "# HELP app_llm_estimated_cost_usd_total Estimated LLM cost in USD.",
            "# TYPE app_llm_estimated_cost_usd_total counter",
            "# HELP app_rag_workflows_total RAG workflow outcomes.",
            "# TYPE app_rag_workflows_total counter",
        ]
        with self._lock:
            http = [(key, value[:]) for key, value in self._http.items()]
            llm = [(key, value[:]) for key, value in self._llm.items()]
            workflows = list(self._workflow.items())
            costs = list(self._cost_microusd.items())
        for (method, route, status), (count, duration, buckets) in sorted(http):
            labels = f'method="{method}",route="{route}",status="{status}"'
            lines.append(f"app_http_requests_total{{{labels}}} {int(count)}")
            cumulative = 0
            bounds = (0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0)
            for bound, bucket_count in zip(bounds, buckets):
                cumulative += int(bucket_count)
                lines.append(f'app_http_request_duration_seconds_bucket{{{labels},le="{bound}"}} {cumulative}')
            lines.append(f'app_http_request_duration_seconds_bucket{{{labels},le="+Inf"}} {int(count)}')
            lines.append(f"app_http_request_duration_seconds_sum{{{labels}}} {duration:.6f}")
            lines.append(f"app_http_request_duration_seconds_count{{{labels}}} {int(count)}")
        for (model, status), (count, duration, prompt, completion) in sorted(llm):
            labels = f'model="{model}",status="{status}"'
            lines.append(f"app_llm_requests_total{{{labels}}} {int(count)}")
            lines.append(f'app_llm_tokens_total{{model="{model}",direction="input"}} {int(prompt)}')
            lines.append(f'app_llm_tokens_total{{model="{model}",direction="output"}} {int(completion)}')
            lines.append(f"app_llm_request_duration_seconds_sum{{{labels}}} {duration:.6f}")
        for model, cost in sorted(costs):
            lines.append(f'app_llm_estimated_cost_usd_total{{model="{model}"}} {cost / 1_000_000:.6f}')
        for (workflow, outcome), count in sorted(workflows):
            lines.append(f'app_rag_workflows_total{{workflow="{workflow}",outcome="{outcome}"}} {count}')
        return "\n".join(lines) + "\n"


metrics = MetricsRegistry()


def estimate_llm_cost(prompt_tokens: int, completion_tokens: int) -> float:
    try:
        input_rate = max(float(os.getenv("LLM_INPUT_COST_PER_1K_USD", "0")), 0.0)
        output_rate = max(float(os.getenv("LLM_OUTPUT_COST_PER_1K_USD", "0")), 0.0)
    except ValueError:
        return 0.0
    return (max(prompt_tokens, 0) * input_rate + max(completion_tokens, 0) * output_rate) / 1000.0


def record_llm_result(model: str, status: str, duration: float,
                      usage: dict[str, Any] | None = None) -> None:
    usage = usage or {}
    prompt = int(usage.get("prompt_tokens") or usage.get("input_tokens") or 0)
    completion = int(usage.get("completion_tokens") or usage.get("output_tokens") or 0)
    metrics.observe_llm(model, status, duration, prompt, completion,
                        estimate_llm_cost(prompt, completion))


def log_request(request_id: str, method: str, route: str, status: int, duration: float) -> None:
    logger.info(json.dumps({
        "event": "http_request",
        "request_id": request_id,
        "method": method,
        "route": route,
        "status_code": status,
        "duration_ms": round(duration * 1000, 2),
    }, separators=(",", ":")))



def configure_tracing() -> bool:
    """Enable OTLP/HTTP export only when explicitly configured and optional extras are installed."""
    endpoint = os.getenv("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT")
    if not endpoint:
        return False
    try:
        from opentelemetry import trace
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor
    except ImportError:
        logger.warning("OTLP endpoint configured but observability extras are not installed")
        return False
    provider = TracerProvider(resource=Resource.create({
        "service.name": os.getenv("OTEL_SERVICE_NAME", "enterprise-customer-rag-assistant")
    }))
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint)))
    trace.set_tracer_provider(provider)
    return True


@contextmanager
def traced_span(name: str, attributes: dict[str, Any] | None = None):
    """Create a span when OpenTelemetry API is available; otherwise remain a safe no-op."""
    try:
        from opentelemetry import trace
    except ImportError:
        yield None
        return
    tracer = trace.get_tracer("enterprise_customer_rag")
    with tracer.start_as_current_span(name) as span:
        for key, value in (attributes or {}).items():
            if value is not None:
                span.set_attribute(key, value)
        yield span
