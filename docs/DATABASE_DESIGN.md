# FinCore — Database Design & Ownership Strategy

## 1. Database-per-Service Strategy

FinCore enforces strict **database-per-service ownership**. Every stateful microservice owns a dedicated logical PostgreSQL database (`fincore_<service>`) and manages its own schema via **Alembic**.

- **Why avoid a shared database?** Shared tables create invisible coupling, prevent independent schema evolution, and turn simple deployments into coordinated monolith releases.
- **Cross-Service Data Access**: Services **never** query another service's database. Data owned elsewhere is accessed either:
  1. Synchronously via versioned internal REST APIs (e.g., `Loan Service` -> `KYC Service` status check), or
  2. Asynchronously via Kafka domain events cached in a local read-model (e.g., `Customer Service` caching KYC badge on `KYC_VERIFIED`).

### Diagram 3: Database Ownership

```mermaid
flowchart LR
    Auth["Auth Service"] --> DB1[("fincore_auth")]
    Cust["Customer Service"] --> DB2[("fincore_customer")]
    KYC["KYC Service"] --> DB3[("fincore_kyc")]
    Loan["Loan Service"] --> DB4[("fincore_loan")]
    Elig["Eligibility Service"] --> DB5[("fincore_eligibility")]
    Risk["Risk Service"] --> DB6[("fincore_risk")]
    Pay["Payment Service"] --> DB7[("fincore_payment")]
    Notif["Notification Service"] --> DB8[("fincore_notification")]
    AI["AI Support Service"] --> DB9[("fincore_ai_support")]
    AI --> Qdrant[("Qdrant: fincore_support_kb")]
    Audit["Audit Service"] --> DB10[("fincore_audit")]
    GW["API Gateway"] --> Redis[("Redis: Rate Limits & Cache")]
```

> Rendered diagram: [SVG](diagrams/database-ownership.svg) | [PNG](diagrams/database-ownership.png)

## 2. Database Ownership Matrix

| Service | Primary Store | Key Planned Entities (Phase 2+) | Secondary Store |
| :--- | :--- | :--- | :--- |
| **API Gateway** | None | — | **Redis** (sliding-window rate limits) |
| **Auth Service** | `fincore_auth` | `users`, `otp_challenges`, `refresh_tokens`, `outbox_events` | **Redis** (revoked JTIs, OTP TTL) |
| **Customer Service** | `fincore_customer` | `customers`, `customer_addresses`, `processed_events`, `outbox_events` | — |
| **KYC Service** | `fincore_kyc` | `kyc_submissions`, `kyc_documents`, `kyc_verification_logs`, `outbox_events` | — |
| **Loan Service** | `fincore_loan` | `loan_applications`, `loans`, `repayment_schedules`, `processed_events`, `outbox_events` | — |
| **Eligibility Service** | `fincore_eligibility` | `eligibility_rules`, `eligibility_evaluations`, `outbox_events` | **Redis** (active rule cache) |
| **Risk Service** | `fincore_risk` | `risk_assessments`, `risk_factor_weights`, `outbox_events` | — |
| **Payment Service** | `fincore_payment` | `payment_transactions`, `idempotency_keys`, `processed_events`, `outbox_events` | — |
| **Notification Service** | `fincore_notification` | `notifications`, `notification_templates`, `processed_events` | — |
| **AI Support Service** | `fincore_ai_support` | `conversations`, `messages`, `prompt_versions`, `retrieval_evaluations` | **Qdrant** (KB vectors & chunk metadata) |
| **Audit Service** | `fincore_audit` | `audit_logs`, `processed_events` | — |

## 3. Keys, Constraints & Consistency

- **Primary Keys**: `UUIDv4` across all domain entities to prevent sequential ID enumeration and allow safe distributed generation.
- **Foreign Keys**: Enforced strictly **within** service database boundaries (e.g., `repayment_schedules.loan_id -> loans.id`). Cross-service references (e.g., `loans.customer_id`) are stored as indexed UUIDs without cross-DB foreign key constraints.
- **Timestamps & Auditing**: All tables include `created_at` and `updated_at` (UTC `TIMESTAMPTZ`).
- **Consistency Model**:
  - **Strong ACID Consistency** within each service boundary (e.g., `Payment` records transaction + `idempotency_key` + `outbox_event` in one transaction).
  - **Eventual Consistency** across services via Kafka (e.g., `DISBURSEMENT_COMPLETED` updates `Loan` status to `ACTIVE`).

## 4. Storage Role Boundaries
- **PostgreSQL**: Source of truth for all transactional, relational, and outbox/idempotency state.
- **Redis**: Ephemeral state only (rate-limit counters, token revocation lists, short-lived rule caches). Never the sole source of truth for financial or customer data.
- **Qdrant**: Vector embeddings and document chunk metadata for semantic search only; never stores transactional loan or payment records.
