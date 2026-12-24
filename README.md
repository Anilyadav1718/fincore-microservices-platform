# FinCore — Digital Lending Microservices Ecosystem

FinCore is an independent, educational, production-style digital lending platform demonstrating enterprise microservices architecture, event-driven workflows, RAG-based AI customer support, and full-stack observability.

> **Disclaimer**: All customer data, KYC checks, credit/risk scores, and financial transactions are 100% synthetic simulations. FinCore does not connect to real banking, Aadhaar, PAN, or payment rails.

## Architecture Overview

FinCore consists of **11 independently deployable backend services/gateway**, a **Next.js + TypeScript + Tailwind CSS** frontend (Customer & Admin portals), and supporting infrastructure (**PostgreSQL**, **Redis**, **Apache Kafka**, **Qdrant**, **Prometheus**, **Grafana**).

### Services

| Service | Responsibility | Port | Database |
| :--- | :--- | :---: | :--- |
| **API Gateway** | Routing, JWT auth, rate limiting, correlation IDs | 8000 | Redis (rate limits) |
| **Auth Service** | Registration, OTP simulation, JWT + refresh rotation, RBAC | 8001 | `fincore_auth` |
| **Customer Service** | Customer profiles, preferences, account status | 8002 | `fincore_customer` |
| **KYC Service** | Fictional identity validation & mock verification | 8003 | `fincore_kyc` |
| **Loan Service** | Loan applications, lifecycle, repayment schedules | 8004 | `fincore_loan` |
| **Eligibility Service** | Configurable rule engine for loan eligibility | 8005 | `fincore_eligibility` |
| **Risk Service** | Simulated credit/risk scoring & explainable reasons | 8006 | `fincore_risk` |
| **Payment Service** | Mock disbursements, repayments, idempotency | 8007 | `fincore_payment` |
| **Notification Service** | Simulated SMS/Email/In-App notifications | 8008 | `fincore_notification` |
| **AI Support Service** | RAG chatbot (Qdrant + configurable LLM), read-only APIs | 8009 | `fincore_ai_support` + Qdrant |
| **Audit Service** | Immutable compliance & domain event audit log | 8010 | `fincore_audit` |

## Documentation

- [System Architecture & Diagrams](docs/architecture/system-architecture.md)
- [ADR-001: Microservices & Database Ownership](docs/decisions/ADR-001-microservices-and-db-ownership.md)
- [Implementation Checklist](docs/IMPLEMENTATION_CHECKLIST.md)

## Quick Start (Target — Post Phase 9)

```bash
cp .env.example .env
docker compose up --build
```
