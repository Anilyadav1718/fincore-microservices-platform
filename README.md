# FinCore — Digital Lending & AI Microservices Platform

FinCore is an independent, educational, production-style **Digital Lending & AI Platform** built with a modular microservices architecture, event-driven Kafka workflows, RAG-based AI customer support, and full-stack observability.

> **Disclaimer**: All customer identities, KYC checks, credit/risk scores, and financial transactions are **100% synthetic simulations**. FinCore never connects to real banking, payment, Aadhaar, PAN, or credit bureau systems.

## Phase 2 Quick Start (Auth & Customer Services)

### Local Python Execution
```powershell
# Run Alembic migrations
cd services/auth-service && ../../.venv/Scripts/alembic.exe upgrade head
cd ../customer-service && ../../.venv/Scripts/alembic.exe upgrade head

# Run automated tests
.venv/Scripts/pytest.exe services/auth-service/tests services/customer-service/tests tests/integration
```

### Docker Compose (PostgreSQL + Auth + Customer)
```bash
cp .env.example .env
docker compose up --build
```

## Architecture & Phase Documentation

1. [Project Overview](docs/PROJECT_OVERVIEW.md) — Purpose, scope, business capabilities, and requirements
2. [System Architecture](docs/SYSTEM_ARCHITECTURE.md) — High-level architecture, communication, RAG, and deployment diagrams
3. [Microservice Design](docs/MICROSERVICE_DESIGN.md) — Boundaries, APIs, events, dependencies, and failure modes for all 11 services
4. [Database Design](docs/DATABASE_DESIGN.md) — Database-per-service ownership matrix and consistency model
5. [Event-Driven Architecture](docs/EVENT_DRIVEN_ARCHITECTURE.md) — Kafka topics, domain event catalog, outbox, idempotency, and DLQs
6. [Business Workflows](docs/BUSINESS_WORKFLOWS.md) — End-to-end sequence diagrams for Registration, KYC, Loans, Payments, and AI Support
7. [Security Design](docs/SECURITY_DESIGN.md) — Auth, RBAC, service-to-service security, PII masking, and AI guardrails
8. [Observability Design](docs/OBSERVABILITY_DESIGN.md) — Prometheus metrics, structured JSON logging, OpenTelemetry tracing, and resilience
9. [Technology Decisions](docs/TECHNOLOGY_DECISIONS.md) — Stack evaluation, alternatives considered, and trade-offs
10. [Implementation Roadmap](docs/IMPLEMENTATION_ROADMAP.md) — 10-phase delivery plan and acceptance criteria
11. [Authentication Service (Phase 2)](docs/AUTHENTICATION_SERVICE.md)
12. [Customer Service (Phase 2)](docs/CUSTOMER_SERVICE.md)
13. [Phase 2 Implementation Guide](docs/PHASE_2_IMPLEMENTATION.md)
