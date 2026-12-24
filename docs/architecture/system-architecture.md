# FinCore System Architecture

## 1. High-Level System Architecture

```mermaid
flowchart TB
    Client["Customer & Admin Web Apps (Next.js)"] --> GW["API Gateway (:8000)"]

    subgraph CoreServices["Core Microservices (FastAPI)"]
        Auth["Auth Service (:8001)"]
        Cust["Customer Service (:8002)"]
        KYC["KYC Service (:8003)"]
        Loan["Loan Service (:8004)"]
        Elig["Eligibility Service (:8005)"]
        Risk["Risk Service (:8006)"]
        Pay["Payment Service (:8007)"]
        Notif["Notification Service (:8008)"]
        AI["AI Support Service (:8009)"]
        Audit["Audit Service (:8010)"]
    end

    GW --> Auth & Cust & KYC & Loan & Pay & AI

    Loan -->|Sync HTTPX + CB| Elig
    Loan -->|Sync HTTPX + CB| Risk
    AI -->|Read-Only Sync HTTPX| Cust & Loan

    subgraph AsyncBus["Event Backbone"]
        Kafka["Apache Kafka (KRaft) + DLQ"]
    end

    Auth & KYC & Loan & Pay -->|Outbox / Events| Kafka
    Kafka -->|Consume| Cust & Notif & Audit & Loan

    subgraph DataStores["Data & AI Infrastructure"]
        PG[("PostgreSQL (Isolated DB per Service)")]
        Redis[("Redis (Rate Limit / Cache)")]
        Qdrant[("Qdrant Vector DB")]
    end

    CoreServices --> PG
    GW & Auth --> Redis
    AI --> Qdrant
```

> Rendered diagram: [SVG](../diagrams/legacy-1-high-level-system-architecture.svg) | [PNG](../diagrams/legacy-1-high-level-system-architecture.png)

## 2. Microservices Responsibility Matrix

| Service | Owns | Publishes Events | Consumes Events | Sync Dependencies |
| :--- | :--- | :--- | :--- | :--- |
| **API Gateway** | Routing, JWT validation, rate limits, correlation IDs | — | — | Auth, Customer, KYC, Loan, Payment, AI Support |
| **Auth Service** | Users, credentials (Argon2/bcrypt), OTPs, refresh tokens, RBAC | `CUSTOMER_REGISTERED` | — | — |
| **Customer Service** | Customer profiles, contact info, employment/income metadata | `CUSTOMER_PROFILE_UPDATED` | `CUSTOMER_REGISTERED`, `KYC_VERIFIED` | — |
| **KYC Service** | Fictional ID submissions, mock verification, KYC status history | `KYC_SUBMITTED`, `KYC_VERIFIED`, `KYC_REJECTED` | — | — |
| **Loan Service** | Loan applications, active loans, repayment schedules | `LOAN_APPLICATION_CREATED`, `LOAN_APPROVED`, `LOAN_REJECTED` | `DISBURSEMENT_COMPLETED`, `REPAYMENT_COMPLETED` | Eligibility, Risk, KYC, Customer |
| **Eligibility Service** | Configurable eligibility rules & evaluation logs | `ELIGIBILITY_COMPLETED` | — | — |
| **Risk Service** | Simulated risk scoring models, factor weights, scorecards | `RISK_ASSESSMENT_COMPLETED` | — | — |
| **Payment Service** | Disbursements, repayments, idempotency keys, ledger entries | `DISBURSEMENT_COMPLETED`, `REPAYMENT_COMPLETED`, `PAYMENT_FAILED` | `LOAN_APPROVED` | — |
| **Notification Service** | Notification templates, delivery logs (simulated SMS/Email/Push) | — | `CUSTOMER_REGISTERED`, `KYC_VERIFIED`, `LOAN_APPROVED`, `LOAN_REJECTED`, `DISBURSEMENT_COMPLETED`, `REPAYMENT_COMPLETED` | — |
| **AI Support Service** | Conversations, messages, RAG KB metadata, retrieval metrics | — | — | Customer (read-only), Loan (read-only) |
| **Audit Service** | Immutable append-only audit trail of all domain & security events | — | `*` (All domain events) | — |

## 3. Database Ownership Strategy

Each microservice owns its own logically isolated PostgreSQL database and Alembic migration history. **Cross-service SQL joins or direct database access are strictly prohibited.**

```mermaid
flowchart LR
    Auth --> DB1[("fincore_auth")]
    Cust --> DB2[("fincore_customer")]
    KYC --> DB3[("fincore_kyc")]
    Loan --> DB4[("fincore_loan")]
    Elig --> DB5[("fincore_eligibility")]
    Risk --> DB6[("fincore_risk")]
    Pay --> DB7[("fincore_payment")]
    Notif --> DB8[("fincore_notification")]
    AI --> DB9[("fincore_ai_support")]
    AI --> Qdrant[("Qdrant: fincore_support_kb")]
    Audit --> DB10[("fincore_audit")]
```

> Rendered diagram: [SVG](../diagrams/legacy-3-database-ownership-strategy.svg) | [PNG](../diagrams/legacy-3-database-ownership-strategy.png)

- **Identifiers**: UUIDv4 primary keys for all entities.
- **Transactional Outbox**: Services publishing critical domain events (`Auth`, `KYC`, `Loan`, `Payment`) write events to a local `outbox_events` table in the same ACID transaction as domain state changes, ensuring zero lost events.

## 4. Communication Patterns

### Synchronous (REST + HTTPX)
- **Service-to-Service Auth**: Signed internal JWT or `X-Service-Token` HMAC header verified by receiving services.
- **Resilience**: Strict connect/read timeouts (e.g., 2s/5s), bounded retries with exponential backoff + jitter on idempotent GETs, and a **Circuit Breaker** (Open/Half-Open/Closed) per downstream service.
- **Correlation**: `X-Correlation-ID` propagated from API Gateway across every HTTP call and Kafka message header.

### Asynchronous (Apache Kafka)
- **Topics**: Domain-aligned topics (`fincore.auth.events`, `fincore.kyc.events`, `fincore.loan.events`, `fincore.payment.events`).
- **Consumer Groups**: One consumer group per consuming service (e.g. `notification-service-group`, `audit-service-group`).
- **Idempotency**: Consumers record processed `event_id` in a local `processed_events` table to guarantee at-least-once delivery without duplicate side effects.
- **Dead Letter Queue (DLQ)**: Messages failing after max retries are routed to `<topic>.dlq` with error metadata for inspection and replay.

## 5. Loan Application Sequence Diagram

```mermaid
sequenceDiagram
    actor User
    participant GW as API Gateway
    participant Loan as Loan Service
    participant KYC as KYC Service
    participant Elig as Eligibility Service
    participant Risk as Risk Service
    participant Kafka as Kafka Bus
    participant Pay as Payment Service
    participant Notif as Notification Service

    User->>GW: POST /api/v1/loans/apply
    GW->>Loan: Forward with JWT + X-Correlation-ID
    Loan->>KYC: GET /internal/v1/kyc/status/{customer_id}
    KYC-->>Loan: VERIFIED
    Loan->>Elig: POST /internal/v1/eligibility/evaluate
    Elig-->>Loan: ELIGIBLE (rules passed)
    Loan->>Risk: POST /internal/v1/risk/score
    Risk-->>Loan: LOW_RISK (score: 780)
    Loan->>Loan: Persist Loan (APPROVED) + Outbox Event
    Loan-->>GW: 201 Created (APPROVED)
    Loan->>Kafka: Publish LOAN_APPROVED
    Kafka->>Pay: Consume LOAN_APPROVED -> Mock Disbursement
    Kafka->>Notif: Consume LOAN_APPROVED -> Send Notification
    Pay->>Kafka: Publish DISBURSEMENT_COMPLETED
    Kafka->>Loan: Consume DISBURSEMENT_COMPLETED -> Mark ACTIVE
```

> Rendered diagram: [SVG](../diagrams/legacy-5-loan-application-sequence-diagram.svg) | [PNG](../diagrams/legacy-5-loan-application-sequence-diagram.png)

## 6. AI Support RAG Architecture

```mermaid
flowchart LR
    User["Customer Query"] --> GW["API Gateway"]
    GW --> AI["AI Support Service"]
    AI --> Guard["Prompt Injection & PII Guard"]
    Guard --> Embed["Embedding Provider"]
    Embed --> Qdrant[("Qdrant Vector DB")]
    Qdrant --> Eval["Relevance & Confidence Evaluator"]
    AI -->|Read-Only Context| CustLoan["Customer & Loan APIs"]
    Eval & CustLoan --> Prompt["Grounded Prompt Builder"]
    Prompt --> LLM["Configurable LLM Provider"]
    LLM --> Resp["Answer + Source Citations"]
```

> Rendered diagram: [SVG](../diagrams/legacy-6-ai-support-rag-architecture.svg) | [PNG](../diagrams/legacy-6-ai-support-rag-architecture.png)

- **Strict Read-Only Boundary**: The AI Support Service only holds read-only service credentials and has zero endpoints or tools to approve loans, alter balances, or trigger payments.

## 7. Failure Recovery & Observability

- **Structured JSON Logging**: Every log line includes `timestamp`, `level`, `service`, `correlation_id`, `trace_id`, and PII-masked fields.
- **Metrics & Tracing**: `/metrics` (Prometheus) and OpenTelemetry spans exported across services, visualized in Grafana.
- **Graceful Degradation**:
  - If `Risk Service` or `Eligibility Service` trips its circuit breaker, `Loan Service` fails fast with `503 Service Unavailable` and preserves application in `PENDING_EVALUATION` for retry.
  - If `Kafka` is temporarily unreachable, `Outbox` rows remain `PENDING` and are flushed automatically when Kafka recovers.
  - If `LLM Provider` times out, `AI Support Service` falls back to top-ranked KB snippets with a safe apology message.
