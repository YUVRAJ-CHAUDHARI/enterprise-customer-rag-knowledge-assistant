from app.telemetry import MetricsRegistry, estimate_llm_cost


def test_http_metrics_aggregate_without_tenant_labels():
    registry = MetricsRegistry()
    registry.observe_http("GET", "/health", 200, 0.02)
    registry.observe_http("GET", "/health", 200, 0.03)
    output = registry.render_prometheus()
    assert 'app_http_requests_total{method="GET",route="/health",status="200"} 2' in output
    assert "tenant_id" not in output
    assert "customer_id" not in output


def test_llm_metrics_capture_tokens_and_estimated_cost():
    registry = MetricsRegistry()
    registry.observe_llm("test-model", "success", 0.4, 1000, 500, 0.02)
    output = registry.render_prometheus()
    assert 'app_llm_requests_total{model="test-model",status="success"} 1' in output
    assert 'app_llm_tokens_total{model="test-model",direction="input"} 1000' in output
    assert 'app_llm_tokens_total{model="test-model",direction="output"} 500' in output
    assert 'app_llm_estimated_cost_usd_total{model="test-model"} 0.020000' in output


def test_cost_estimator_uses_configured_rates(monkeypatch):
    monkeypatch.setenv("LLM_INPUT_COST_PER_1K_USD", "0.01")
    monkeypatch.setenv("LLM_OUTPUT_COST_PER_1K_USD", "0.02")
    assert estimate_llm_cost(1000, 500) == 0.02


def test_invalid_cost_configuration_returns_zero(monkeypatch):
    monkeypatch.setenv("LLM_INPUT_COST_PER_1K_USD", "invalid")
    assert estimate_llm_cost(100, 100) == 0.0



def test_http_latency_histogram_exposes_cumulative_buckets():
    registry = MetricsRegistry()
    registry.observe_http("GET", "/health", 200, 0.02)
    registry.observe_http("GET", "/health", 200, 0.4)
    output = registry.render_prometheus()
    assert 'app_http_request_duration_seconds_bucket{method="GET",route="/health",status="200",le="0.025"} 1' in output
    assert 'app_http_request_duration_seconds_bucket{method="GET",route="/health",status="200",le="+Inf"} 2' in output


def test_tracing_is_disabled_without_explicit_endpoint(monkeypatch):
    from app.telemetry import configure_tracing, traced_span
    monkeypatch.delenv("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT", raising=False)
    assert configure_tracing() is False
    with traced_span("test.span", {"test.name": "telemetry"}) as span:
        assert span is None or hasattr(span, "set_attribute")
