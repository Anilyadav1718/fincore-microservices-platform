# FinCore — Core Business Workflows

## Workflow A: Customer Registration

### Diagram 4: Customer Registration Flow

```mermaid
sequenceDiagram
    actor User
    participant GW as API Gateway
    participant Auth as Auth Service
    participant Kafka as Kafka Bus
    participant Cust as Customer Service
    participant Notif as Notification Service

    User->>GW: POST /api/v1/auth/register
    GW->>Auth: Forward request + Correlation ID
    Auth->>Auth: Hash password, create User + OTP + Outbox
    Auth-->>GW: 201 Created (OTP challenge)
    User->>GW: POST /api/v1/auth/verify-otp
    GW->>Auth: Verify simulated OTP
    Auth-->>GW: 200 OK (JWT Access + Refresh)
    Auth->>Kafka: Publish CUSTOMER_REGISTERED
    Kafka->>Cust: Consume -> Create Customer Profile
    Kafka->>Notif: Consume -> Send Welcome Notification
```

> Rendered diagram: [SVG](diagrams/customer-registration-flow.svg) | [PNG](diagrams/customer-registration-flow.png)

- **Failure Scenario**: If `Customer Service` is temporarily down, `CUSTOMER_REGISTERED` remains in Kafka and the profile is created as soon as `Customer Service` recovers.

---

## Workflow B: KYC Verification

### Diagram 5: KYC Workflow

```mermaid
sequenceDiagram
    actor User
    participant GW as API Gateway
    participant KYC as KYC Service
    participant Mock as Mock KYC Provider
    participant Kafka as Kafka Bus
    participant Cust as Customer Service
    participant Notif as Notification Service

    User->>GW: POST /api/v1/kyc/submit (Fictional ID)
    GW->>KYC: Forward with JWT
    KYC->>KYC: Validate format & save PENDING
    KYC->>Mock: Simulate external verification
    Mock-->>KYC: VERIFIED or REJECTED
    KYC->>KYC: Update status + Outbox Event
    KYC-->>GW: 200 OK (KYC Status)
    KYC->>Kafka: Publish KYC_VERIFIED / KYC_REJECTED
    Kafka->>Cust: Update KYC badge
    Kafka->>Notif: Send KYC result notification
```

> Rendered diagram: [SVG](diagrams/kyc-workflow.svg) | [PNG](diagrams/kyc-workflow.png)

- **Failure Scenario**: If the mock provider times out, KYC remains `PENDING` and can be retried or reviewed via the Admin portal.

---

## Workflow C: Loan Application & Decision

### Diagram 6: Loan Application and Decision Flow

```mermaid
sequenceDiagram
    actor User
    participant GW as API Gateway
    participant Loan as Loan Service
    participant KYC as KYC Service
    participant Elig as Eligibility Service
    participant Risk as Risk Service
    participant Kafka as Kafka Bus

    User->>GW: POST /api/v1/loans/apply
    GW->>Loan: Forward with JWT
    Loan->>KYC: GET /internal/v1/kyc/status/{customer_id}
    KYC-->>Loan: VERIFIED
    Loan->>Elig: POST /internal/v1/eligibility/evaluate
    Elig-->>Loan: ELIGIBLE (rules passed)
    Loan->>Risk: POST /internal/v1/risk/assess
    Risk-->>Loan: Score 760 (LOW_RISK)
    Loan->>Loan: Apply Decision Authority -> APPROVED
    Loan-->>GW: 201 Created (APPROVED + reasons)
    Loan->>Kafka: Publish LOAN_APPROVED
```

> Rendered diagram: [SVG](diagrams/loan-application-and-decision-flow.svg) | [PNG](diagrams/loan-application-and-decision-flow.png)

- **Separation of Authority**:
  - **Eligibility Service** checks hard policy rules (age, income, amount/tenure bounds).
  - **Risk Assessment Service** computes a simulated risk score and tier with factor explanations.
  - **Loan Application Service** holds final decision authority (`APPROVED` / `REJECTED`) and persists the schedule.
- **Failure Scenario**: If `Risk Service` is unavailable, the circuit breaker trips; `Loan Service` saves the application as `PENDING_EVALUATION` and returns `503 Service Unavailable`.

---

## Workflow D & E: Loan Disbursement & Repayment

### Diagram 7: Disbursement and Repayment Flow

```mermaid
sequenceDiagram
    participant Kafka as Kafka Bus
    participant Pay as Payment Service
    participant Loan as Loan Service
    participant Notif as Notification Service
    actor User

    Note over Kafka,Notif: Workflow D: Mock Disbursement
    Kafka->>Pay: Consume LOAN_APPROVED
    Pay->>Pay: Record mock disbursement (Idempotent)
    Pay->>Kafka: Publish DISBURSEMENT_COMPLETED
    Kafka->>Loan: Mark Loan ACTIVE + Generate Schedule
    Kafka->>Notif: Notify customer of disbursement

    Note over User,Notif: Workflow E: Mock Repayment
    User->>Pay: POST /api/v1/payments/repay (Idempotency-Key)
    Pay->>Pay: Check Idempotency-Key -> Mock charge
    Pay-->>User: 200 OK (Transaction Receipt)
    Pay->>Kafka: Publish REPAYMENT_COMPLETED
    Kafka->>Loan: Mark installment PAID
    Kafka->>Notif: Send repayment confirmation
```

> Rendered diagram: [SVG](diagrams/disbursement-and-repayment-flow.svg) | [PNG](diagrams/disbursement-and-repayment-flow.png)

- **Failure Scenario**: If a user retries a repayment request with the same `Idempotency-Key`, `Payment Service` returns the original recorded transaction without creating a duplicate charge.

---

## Workflow F: AI Customer Support (RAG)

1. User submits a question via `POST /api/v1/ai-support/chat`.
2. `API Gateway` validates JWT and forwards to `AI Support Service` with `X-Correlation-ID`.
3. `AI Support Service` runs prompt-injection & PII checks on the query.
4. Query is embedded and matched against **Qdrant** (`fincore_support_kb`) to retrieve top-k knowledge chunks; relevance scores are evaluated.
5. If the query asks about personal loan/profile status, `AI Support Service` calls `Customer Service` and `Loan Service` using a **read-only** `AI_READONLY` service token.
6. The grounded prompt (KB chunks + read-only summary + conversation history) is sent to the configured LLM provider.
7. Response is returned with **source citations** and logged for RAG observability. The AI service has **zero write endpoints** to customer, loan, or payment services.
