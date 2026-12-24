# FinCore — Observability & Reliability Design

## 1. Three Pillars of Observability

### Metrics (Prometheus + Grafana)
Every service exposes `/metrics` in Prometheus format:
- **RED Metrics**: Request count, error rate (`4xx`/`5xx`), and request duration histograms (`http_request_duration_seconds`).
- **Infrastructure**: SQLAlchemy connection pool usage, Redis latency, Kafka consumer lag, and DLQ message counts.
- **AI / RAG Metrics**: LLM response latency, token usage, Qdrant retrieval latency, top-k similarity score distribution, and fallback rate.

### Structured JSON Logging
All services emit single-line JSON logs to `stdout` with:
- `timestamp` (ISO-8601 UTC), `level`, `service`, `correlation_id`, `trace_id`, `span_id`, `message`, and PII-masked context fields.

### Distributed Tracing (OpenTelemetry)
- `X-Correlation-ID` generated at the API Gateway (or preserved if supplied) and propagated across all HTTPX calls and Kafka message headers.
- OpenTelemetry SDK instruments FastAPI, HTTPX, SQLAlchemy, and Kafka producers/consumers to provide end-to-end request traces.

## 2. Reliability & Resilience Patterns

| Pattern | Implementation Strategy |
| :--- | :--- |
| **Health & Readiness** | `/health` (liveness) and `/ready` (checks DB/Redis/Kafka connectivity) on every service. |
| **Timeouts & Retries** | HTTPX connect timeout `2s`, read timeout `5s`. Retries (max 2) with exponential backoff + jitter on idempotent `GET` calls only. |
| **Circuit Breakers** | Per-downstream circuit breaker (Closed -> Open after 5 consecutive failures -> Half-Open after 30s) to prevent cascading failures. |
| **Idempotency** | `Idempotency-Key` header on payment mutations; `processed_events` table on all Kafka consumers. |
| **Graceful Degradation** | Loan Service saves `PENDING_EVALUATION` if Risk/Eligibility is open; AI Support falls back to KB snippets if LLM times out. |
| **Connection Pooling** | SQLAlchemy async/sync pools with `pool_pre_ping=True`, bounded `pool_size` and `max_overflow`. |
| **Backpressure & Scaling** | Stateless FastAPI workers scale horizontally; Kafka consumer groups scale up to topic partition count. |
