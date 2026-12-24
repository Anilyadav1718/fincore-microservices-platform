# FinCore — Implementation Roadmap

| Phase | Scope | Key Deliverables | Acceptance Criteria |
| :---: | :--- | :--- | :--- |
| **1** | **Architecture & Foundation** *(Current)* | Monorepo layout, 10 architecture docs, Mermaid diagrams, `.env.example`, `README.md` | All docs consistent, boundaries & DB ownership defined, approved by user |
| **2** | **Shared Libs, Auth & Customer** | `shared/common`, `shared/contracts`, `auth-service`, `customer-service`, Alembic, unit tests | Registration, OTP, JWT rotation, profile CRUD, `pytest` passing |
| **3** | **KYC, Loan, Eligibility & Risk** | `kyc-service`, `loan-service`, `eligibility-service`, `risk-service`, sync HTTPX + CB | End-to-end loan decisioning with mocked providers & passing tests |
| **4** | **Payment, Notification & Audit** | `payment-service` (idempotency), `notification-service`, `audit-service` | Mock disbursement/repayment, duplicate protection, passing tests |
| **5** | **API Gateway & Kafka Integration** | `gateway`, Outbox relay, Kafka consumers, DLQs, correlation ID propagation | Full async event flows & DLQ handling verified |
| **6** | **AI Support Service (RAG)** | `ai-support-service`, Qdrant ingestion, KB docs, prompt guard, eval metrics | Grounded Q&A with citations, read-only enforcement, retrieval tests |
| **7** | **Frontend (Customer & Admin)** | Next.js + TS + Tailwind Customer Portal & Admin Operations Dashboard | All user & admin flows functional against Gateway |
| **8** | **Security & Failure Testing** | RBAC audits, PII masking tests, circuit breaker & DLQ failure simulations | Failure-scenario test suite passing |
| **9** | **Docker & Monitoring Stack** | Dockerfiles, `docker-compose.yml`, Prometheus, Grafana dashboards, deploy docs | Full stack boots cleanly with healthy services & live metrics |
| **10** | **E2E Integration & Final Review** | Cross-service E2E tests, final documentation & portfolio polish | All E2E workflows verified end-to-end |
