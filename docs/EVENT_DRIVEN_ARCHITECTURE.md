# FinCore — Event-Driven Architecture

## 1. Synchronous REST vs. Asynchronous Kafka

| Use **Synchronous REST (HTTPX)** When... | Use **Asynchronous Kafka Events** When... |
| :--- | :--- |
| The caller needs an immediate decision/response to continue (e.g., `Loan` checking `KYC`, `Eligibility`, and `Risk`). | Downstream side effects can happen eventually (e.g., sending notifications, writing audit logs). |
| Reading current authoritative state (e.g., `AI Support` reading customer loan summary). | Multiple independent services react to the same business fact (`LOAN_APPROVED` -> `Payment` + `Notification` + `Audit`). |
| Strict input validation must fail fast for the user. | Decoupling producer availability from consumer availability. |

## 2. Kafka Architecture

### Diagram 8: Kafka Event-Driven Architecture

```mermaid
flowchart LR
    subgraph Producers["Producing Services (Transactional Outbox)"]
        P1["Auth / Customer"]
        P2["KYC Service"]
        P3["Loan Service"]
        P4["Payment Service"]
    end

    P1 & P2 & P3 & P4 -->|Relay Worker| Topics

    subgraph Topics["Kafka Topics (KRaft)"]
        T1["fincore.customer.events"]
        T2["fincore.kyc.events"]
        T3["fincore.loan.events"]
        T4["fincore.payment.events"]
        DLQ["fincore.*.dlq"]
    end

    Topics -->|notification-group| C1["Notification Service"]
    Topics -->|audit-group| C2["Audit Service"]
    T1 -->|customer-group| C3["Customer Service"]
    T3 -->|payment-group| C4["Payment Service"]
    T4 -->|loan-group| C5["Loan Service"]

    C1 & C2 & C3 & C4 & C5 -->|Max Retries Exceeded| DLQ
```

> Rendered diagram: [SVG](diagrams/kafka-event-driven-architecture.svg) | [PNG](diagrams/kafka-event-driven-architecture.png)

## 3. Domain Event Catalog

| Event Name | Topic | Producer | Consumers | Key Payload Fields |
| :--- | :--- | :--- | :--- | :--- |
| `CUSTOMER_REGISTERED` | `fincore.customer.events` | Auth | Customer, Notification, Audit | `user_id`, `email`, `mobile`, `registered_at` |
| `CUSTOMER_PROFILE_UPDATED` | `fincore.customer.events` | Customer | Audit | `customer_id`, `updated_fields` |
| `KYC_VERIFICATION_REQUESTED` | `fincore.kyc.events` | KYC | Audit | `kyc_id`, `customer_id`, `document_type` |
| `KYC_VERIFIED` | `fincore.kyc.events` | KYC | Customer, Notification, Audit | `kyc_id`, `customer_id`, `verified_at` |
| `KYC_REJECTED` | `fincore.kyc.events` | KYC | Customer, Notification, Audit | `kyc_id`, `customer_id`, `reason` |
| `LOAN_APPLICATION_CREATED` | `fincore.loan.events` | Loan | Audit | `application_id`, `customer_id`, `amount`, `tenure_months` |
| `ELIGIBILITY_EVALUATED` | `fincore.loan.events` | Eligibility | Audit | `application_id`, `eligible`, `reasons` |
| `RISK_ASSESSMENT_COMPLETED` | `fincore.loan.events` | Risk | Audit | `application_id`, `risk_score`, `risk_tier` |
| `LOAN_APPROVED` | `fincore.loan.events` | Loan | Payment, Notification, Audit | `loan_id`, `application_id`, `customer_id`, `approved_amount` |
| `LOAN_REJECTED` | `fincore.loan.events` | Loan | Notification, Audit | `application_id`, `customer_id`, `reasons` |
| `DISBURSEMENT_REQUESTED` | `fincore.payment.events` | Payment | Audit | `transaction_id`, `loan_id`, `amount` |
| `DISBURSEMENT_COMPLETED` | `fincore.payment.events` | Payment | Loan, Notification, Audit | `transaction_id`, `loan_id`, `customer_id`, `amount`, `completed_at` |
| `REPAYMENT_COMPLETED` | `fincore.payment.events` | Payment | Loan, Notification, Audit | `transaction_id`, `loan_id`, `installment_id`, `amount`, `completed_at` |

## 4. Event Envelope & Versioning Strategy

All events share a standardized JSON envelope (`shared/contracts`):

```json
{
  "event_id": "uuid-v4",
  "event_type": "LOAN_APPROVED",
  "event_version": "1.0",
  "occurred_at": "2026-12-24T10:30:00Z",
  "producer": "loan-service",
  "correlation_id": "uuid-v4",
  "payload": {}
}
```

- **Backward-Compatible Evolution**: New optional fields may be added within `1.x`. Breaking schema changes increment the major version (`2.0`) and are supported concurrently during consumer migration.

## 5. Reliability Patterns

- **Transactional Outbox**: Producers insert domain rows and an `outbox_events` row in the same DB transaction. An outbox relay publishes pending rows to Kafka and marks them `PUBLISHED`.
- **Idempotent Consumers & Duplicate Handling**: Every consumer checks `processed_events(event_id)` inside its local DB transaction before applying state changes.
- **Event Ordering**: Events are partitioned by `customer_id` or `loan_id` so lifecycle events for the same entity arrive in order.
- **Retries & Dead Letter Queues (DLQ)**: Transient consumer errors retry with exponential backoff (up to 3 attempts). Persistent failures are published to `<topic>.dlq` with stack trace and original headers for admin inspection/replay.
- **Eventual Consistency & Recovery**: If a consumer restarts or lags, Kafka offsets ensure zero data loss and automatic catch-up.
