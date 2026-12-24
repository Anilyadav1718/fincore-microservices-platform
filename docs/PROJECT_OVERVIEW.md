# FinCore — Project Overview

## 1. Project Purpose

**FinCore** is an independent, educational, production-style **Digital Lending & AI Platform** designed to simulate the core business workflows, distributed systems architecture, and operational practices of a modern fintech lending ecosystem.

> **Simulation Disclaimer**: All customer identities, KYC documents, credit/risk scores, loan approvals, disbursements, and repayments in FinCore are **100% synthetic simulations**. FinCore never connects to real banking rails, payment gateways, credit bureaus, Aadhaar/PAN, or government identity systems.

## 2. Scope

### In Scope
- **Customer Onboarding & Identity**: Registration, simulated OTP verification, JWT authentication with refresh token rotation, and RBAC.
- **Customer Profile Management**: Profile creation, updates, and account status lifecycle.
- **Simulated KYC**: Fictional identity metadata submission, mock verification provider, and status tracking (`PENDING`, `VERIFIED`, `REJECTED`).
- **Loan Origination & Servicing**: Loan application creation, rule-based eligibility evaluation, simulated risk scoring, transparent loan decisions, and repayment schedule tracking.
- **Mock Payments**: Simulated loan disbursement and repayment processing with strict idempotency keys.
- **Event-Driven Notifications & Auditing**: Asynchronous SMS/Email/In-App notification simulation and immutable compliance audit trails.
- **AI Customer Support (RAG)**: Read-only AI assistant backed by Qdrant vector search, document ingestion, retrieval evaluation, prompt versioning, and prompt-injection/PII guards.
- **Admin Operations Portal**: Monitoring of applications, customers, KYC reviews, transactions, Kafka events, AI support metrics, and service health.
- **Observability & Reliability**: Structured JSON logging, correlation IDs, OpenTelemetry tracing, Prometheus metrics, Grafana dashboards, circuit breakers, retries, and Dead Letter Queues.

### Out of Scope
- Real financial transactions, bank integrations, or payment gateway SDKs.
- Real government ID verification (Aadhaar, PAN, Passport, etc.).
- Real credit bureau integrations or legally binding underwriting models.
- Multi-region active-active cloud deployment in the initial local/Docker Compose phase (architecture is Kubernetes-ready).

## 3. Business Capabilities

| Capability Domain | Capabilities |
| :--- | :--- |
| **Identity & Access** | Registration, Login, Simulated OTP, JWT + Refresh Rotation, RBAC (`CUSTOMER`, `ADMIN`, `AI_READONLY`, `INTERNAL_SERVICE`) |
| **Customer & KYC** | Profile CRUD, Fictional KYC submission, Mock provider verification, Status history |
| **Lending Core** | Eligibility rules engine, Simulated risk scoring, Application lifecycle, Repayment schedules |
| **Payments (Simulated)** | Mock disbursement, Mock repayment, Idempotency enforcement, Transaction ledger |
| **Engagement & Compliance** | Template-driven simulated notifications, Immutable audit log |
| **AI Support** | Knowledge base ingestion, Semantic RAG via Qdrant, Read-only customer/loan context lookup, Grounded responses |

## 4. Functional & Non-Functional Requirements

### Functional Requirements
- **FR-1**: Customers can register, verify simulated OTP, log in, and manage their profile.
- **FR-2**: Customers can submit fictional KYC details and view verification outcomes.
- **FR-3**: Verified customers can check eligibility, apply for loans, view decisions with reasons, and track repayment schedules.
- **FR-4**: Approved loans trigger simulated disbursement; customers can make simulated repayments with duplicate-request protection.
- **FR-5**: Customers receive simulated notifications for key lifecycle events.
- **FR-6**: Customers can chat with an AI Support Assistant that cites knowledge base sources and safely reads their loan/profile status without write privileges.
- **FR-7**: Admins can monitor customers, loans, payments, failed transactions, audit events, AI metrics, and service health.

### Non-Functional Requirements
- **NFR-1 (Isolation)**: Strict database-per-service ownership; zero cross-service SQL access.
- **NFR-2 (Resilience)**: Timeouts, bounded retries with exponential backoff + jitter, circuit breakers, and transactional outbox + DLQ for async events.
- **NFR-3 (Security)**: Argon2/bcrypt password hashing, short-lived JWTs, service-to-service auth, rate limiting, and PII masking in logs.
- **NFR-4 (Observability)**: 100% correlation ID propagation (`X-Correlation-ID`), OpenTelemetry traces, Prometheus `/metrics`, and structured JSON logs.
- **NFR-5 (Testability)**: Independent unit, integration, contract, and failure-scenario tests per service.
