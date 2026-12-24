# ADR-001: Microservices Boundaries & Database Ownership

- **Status**: Accepted
- **Date**: 2026-12-24

## Context

Digital lending workflows involve distinct bounded contexts: identity/auth, customer profiles, KYC verification, loan origination/servicing, eligibility rules, risk scoring, payments, notifications, AI support, and compliance auditing.

## Decision

1. **10 Domain Microservices + 1 API Gateway**: Each service is an independent Python/FastAPI application with its own `Dockerfile`, `pyproject.toml`/`requirements.txt`, configuration, tests, and Alembic migrations.
2. **Database-per-Service Pattern**: Each service owns an isolated PostgreSQL database (`fincore_<service>`). No service may query another service's tables.
3. **Shared Library Discipline**: `shared/common` contains only cross-cutting infrastructure (structured logging, correlation ID middleware, JWT/service-auth helpers, circuit breaker, outbox/Kafka utilities). `shared/contracts` contains versioned Pydantic event schemas and API DTOs. No domain business logic lives in `shared/`.
4. **Transactional Outbox**: Services that mutate state and emit events write both in a single local DB transaction, avoiding dual-write inconsistency between PostgreSQL and Kafka.

## Consequences

- Services can be developed, tested, and deployed independently.
- Eventual consistency is explicit and handled via idempotent Kafka consumers and DLQs.
- Operational complexity is managed via Docker Compose in dev and standardized health/readiness/metrics endpoints.
