# FinCore — Microservice Design & Service Boundaries

Each microservice in FinCore represents a cohesive **bounded context** with independent code, configuration, Dockerfile, tests, and database ownership.

---

## 1. API Gateway (`gateway`, Port `8000`)
- **Business Responsibility**: Centralized ingress for all client traffic (`/api/v1/*`).
- **Boundaries**: Routing, JWT verification, Redis-backed rate limiting, request size/header validation, `X-Correlation-ID` injection, standardized error envelopes, and aggregated OpenAPI docs strategy. Contains **zero business logic**.
- **APIs Exposed**: `/api/v1/auth/*`, `/api/v1/customers/*`, `/api/v1/kyc/*`, `/api/v1/loans/*`, `/api/v1/payments/*`, `/api/v1/ai-support/*`, `/api/v1/admin/*`, `/health`, `/ready`.
- **Database Ownership**: None (uses Redis for rate-limit counters).
- **Events**: None.
- **Dependencies**: Redis, all public-facing backend services.
- **Failure Scenarios**: Downstream timeout (returns `504`), circuit open (`503`), Redis down (fail-open rate limiter with warning log).
- **Security**: Enforces JWT signature/expiry, strips client-spoofed internal headers, applies CORS and rate limits.

## 2. Authentication Service (`auth-service`, Port `8001`)
- **Business Responsibility**: User identity, registration, login, simulated OTP verification, password hashing, JWT access/refresh token lifecycle, and RBAC.
- **Boundaries**: Owns credentials and tokens only; does **not** store customer profile/financial data.
- **APIs Exposed**: `POST /api/v1/auth/register`, `POST /api/v1/auth/verify-otp`, `POST /api/v1/auth/login`, `POST /api/v1/auth/refresh`, `POST /api/v1/auth/logout`, `GET /api/v1/auth/me`.
- **Database Ownership**: `fincore_auth` (`users`, `otp_challenges`, `refresh_tokens`, `outbox_events`).
- **Events Published**: `CUSTOMER_REGISTERED`.
- **Events Consumed**: None.
- **Dependencies**: PostgreSQL, Redis (token blacklist/OTP TTL), Kafka (via Outbox).
- **Failure Scenarios**: Brute-force login (rate-limited + account lockout), DB unavailable (`503`).
- **Security**: Argon2/bcrypt hashing, refresh token rotation with reuse detection, short-lived access tokens (15 min).

## 3. Customer Service (`customer-service`, Port `8002`)
- **Business Responsibility**: Customer profiles, contact info, employment/income metadata, and account status.
- **Boundaries**: Owns customer profile state; does **not** store passwords or KYC document artifacts.
- **APIs Exposed**: `GET /api/v1/customers/me`, `PUT /api/v1/customers/me`, `GET /internal/v1/customers/{customer_id}` (read-only for Loan/AI/Admin).
- **Database Ownership**: `fincore_customer` (`customers`, `customer_addresses`, `processed_events`, `outbox_events`).
- **Events Published**: `CUSTOMER_PROFILE_UPDATED`.
- **Events Consumed**: `CUSTOMER_REGISTERED` (auto-creates initial profile), `KYC_VERIFIED` / `KYC_REJECTED` (updates cached KYC badge).
- **Dependencies**: PostgreSQL, Kafka.
- **Failure Scenarios**: Duplicate `CUSTOMER_REGISTERED` event (handled idempotently via `processed_events`).
- **Security**: PII masking in logs, RBAC (`CUSTOMER` accesses own profile only; `AI_READONLY` gets read-only projection).

## 4. KYC Service (`kyc-service`, Port `8003`)
- **Business Responsibility**: Simulated identity verification, fictional document metadata, and verification audit trail.
- **Boundaries**: Owns KYC submissions and mock provider responses; never connects to real Aadhaar/PAN.
- **APIs Exposed**: `POST /api/v1/kyc/submit`, `GET /api/v1/kyc/status`, `POST /api/v1/kyc/admin/review/{kyc_id}`, `GET /internal/v1/kyc/status/{customer_id}`.
- **Database Ownership**: `fincore_kyc` (`kyc_submissions`, `kyc_documents`, `kyc_verification_logs`, `outbox_events`).
- **Events Published**: `KYC_VERIFICATION_REQUESTED`, `KYC_VERIFIED`, `KYC_REJECTED`.
- **Events Consumed**: None.
- **Dependencies**: PostgreSQL, Kafka.
- **Failure Scenarios**: Mock provider timeout -> stays `PENDING` for async/retry resolution.
- **Security**: Strict validation of fictional ID formats; masked ID numbers in logs and responses.

## 5. Loan Application Service (`loan-service`, Port `8004`)
- **Business Responsibility**: Loan application creation, lifecycle orchestration, final loan decision authority, and repayment schedule management.
- **Boundaries**: Orchestrates Eligibility & Risk checks synchronously, records the authoritative decision, and updates loan status on disbursement/repayment events.
- **APIs Exposed**: `POST /api/v1/loans/apply`, `GET /api/v1/loans`, `GET /api/v1/loans/{loan_id}`, `GET /api/v1/loans/{loan_id}/schedule`, `GET /internal/v1/loans/customer/{customer_id}` (read-only).
- **Database Ownership**: `fincore_loan` (`loan_applications`, `loans`, `repayment_schedules`, `processed_events`, `outbox_events`).
- **Events Published**: `LOAN_APPLICATION_CREATED`, `LOAN_APPROVED`, `LOAN_REJECTED`.
- **Events Consumed**: `DISBURSEMENT_COMPLETED` (transitions loan to `ACTIVE`), `REPAYMENT_COMPLETED` (marks installment `PAID` / closes loan).
- **Dependencies**: PostgreSQL, Kafka, KYC Service, Customer Service, Eligibility Service, Risk Service.
- **Failure Scenarios**: Eligibility or Risk service down -> circuit breaker trips, application saved as `PENDING_EVALUATION`, returns `503` gracefully.
- **Security**: Ownership checks on all loan endpoints; internal endpoints require service auth.

## 6. Eligibility Service (`eligibility-service`, Port `8005`)
- **Business Responsibility**: Stateless/configurable rule engine evaluating age, income, tenure, and amount bounds.
- **Boundaries**: Evaluates eligibility **only**; does not compute credit risk scores or approve loans.
- **APIs Exposed**: `POST /internal/v1/eligibility/evaluate`, `GET /api/v1/eligibility/rules` (Admin).
- **Database Ownership**: `fincore_eligibility` (`eligibility_rules`, `eligibility_evaluations`, `outbox_events`).
- **Events Published**: `ELIGIBILITY_EVALUATED`.
- **Events Consumed**: None.
- **Dependencies**: PostgreSQL, Redis (rule caching), Kafka.
- **Failure Scenarios**: Redis cache miss -> falls back to PostgreSQL rules.
- **Security**: Internal evaluation endpoint restricted to authenticated services (`Loan Service`).

## 7. Risk Assessment Service (`risk-service`, Port `8006`)
- **Business Responsibility**: Simulated risk scoring (e.g., 300–900 scale), risk tiering (`LOW`, `MEDIUM`, `HIGH`), and transparent factor explanations.
- **Boundaries**: Provides risk assessment **only**; final approval/rejection authority remains with `Loan Application Service`.
- **APIs Exposed**: `POST /internal/v1/risk/assess`, `GET /api/v1/risk/assessments/{application_id}` (Admin).
- **Database Ownership**: `fincore_risk` (`risk_assessments`, `risk_factor_weights`, `outbox_events`).
- **Events Published**: `RISK_ASSESSMENT_COMPLETED`.
- **Events Consumed**: None.
- **Dependencies**: PostgreSQL, Kafka.
- **Failure Scenarios**: Invalid input -> `422 Unprocessable Entity`; DB down -> `503` (handled by Loan Service circuit breaker).
- **Security**: Internal service authentication required.

## 8. Payment Service (`payment-service`, Port `8007`)
- **Business Responsibility**: Simulated loan disbursements, simulated customer repayments, transaction ledger, and idempotency enforcement.
- **Boundaries**: Owns all financial simulation records; never connects to real payment rails.
- **APIs Exposed**: `POST /api/v1/payments/repay` (requires `Idempotency-Key` header), `GET /api/v1/payments/transactions`, `GET /api/v1/payments/admin/failed`.
- **Database Ownership**: `fincore_payment` (`payment_transactions`, `idempotency_keys`, `processed_events`, `outbox_events`).
- **Events Published**: `DISBURSEMENT_REQUESTED`, `DISBURSEMENT_COMPLETED`, `REPAYMENT_COMPLETED`.
- **Events Consumed**: `LOAN_APPROVED` (triggers mock disbursement).
- **Dependencies**: PostgreSQL, Kafka.
- **Failure Scenarios**: Duplicate repayment request -> returns cached idempotent response; mock provider failure -> records `FAILED` status and supports retry.
- **Security**: Mandatory `Idempotency-Key`, strict customer ownership check, immutable transaction ledger.

## 9. Notification Service (`notification-service`, Port `8008`)
- **Business Responsibility**: Event-driven simulated Email/SMS/In-App notifications, template rendering, and delivery retry tracking.
- **Boundaries**: Purely reactive consumer; never mutates lending or payment state.
- **APIs Exposed**: `GET /api/v1/notifications` (Customer in-app inbox), `GET /api/v1/notifications/admin/logs`.
- **Database Ownership**: `fincore_notification` (`notifications`, `notification_templates`, `processed_events`).
- **Events Published**: None.
- **Events Consumed**: `CUSTOMER_REGISTERED`, `KYC_VERIFIED`, `KYC_REJECTED`, `LOAN_APPROVED`, `LOAN_REJECTED`, `DISBURSEMENT_COMPLETED`, `REPAYMENT_COMPLETED`.
- **Dependencies**: PostgreSQL, Kafka.
- **Failure Scenarios**: Simulated provider failure -> exponential retry, then DLQ after max attempts.
- **Security**: PII masking in notification logs; customers only see their own notifications.

## 10. AI Support Service (`ai-support-service`, Port `8009`)
- **Business Responsibility**: RAG-powered customer support chatbot, KB ingestion, Qdrant vector search, retrieval evaluation, prompt versioning, and conversation history.
- **Boundaries**: **Strictly read-only** access to Customer and Loan APIs. Zero ability to approve loans, alter balances, or trigger payments.
- **APIs Exposed**: `POST /api/v1/ai-support/chat`, `GET /api/v1/ai-support/conversations`, `POST /api/v1/ai-support/admin/ingest`, `GET /api/v1/ai-support/admin/metrics`.
- **Database Ownership**: `fincore_ai_support` (`conversations`, `messages`, `prompt_versions`, `retrieval_evaluations`) + Qdrant collection `fincore_support_kb`.
- **Events Published**: None.
- **Events Consumed**: None.
- **Dependencies**: PostgreSQL, Qdrant, Configurable LLM/Embedding Provider, Customer Service (RO), Loan Service (RO).
- **Failure Scenarios**: LLM timeout -> graceful fallback to top KB snippets; prompt injection detected -> blocked with safe refusal.
- **Security**: Prompt-injection sanitizer, PII redaction before external LLM calls, read-only `AI_READONLY` service token.

## 11. Audit Service (`audit-service`, Port `8010`)
- **Business Responsibility**: Immutable, append-only compliance and operational audit trail across all domain and admin actions.
- **Boundaries**: Write-once/read-only queryable log; consumes all domain events passively.
- **APIs Exposed**: `GET /api/v1/audit/events` (Admin), `GET /api/v1/audit/events/{entity_id}` (Admin).
- **Database Ownership**: `fincore_audit` (`audit_logs`, `processed_events`).
- **Events Published**: None.
- **Events Consumed**: All domain events (`*`).
- **Dependencies**: PostgreSQL, Kafka.
- **Failure Scenarios**: High event burst -> Kafka buffering & consumer lag scaling; invalid payload -> routed to DLQ.
- **Security**: `ADMIN`-only read access; no `DELETE` or `UPDATE` endpoints exposed.

---

### Why Each Service Deserves an Independent Boundary
- **Security & Compliance**: `Auth` and `KYC` isolate sensitive credentials and identity data from lending logic.
- **Independent Scaling**: `AI Support` (CPU/IO bound on embeddings/LLM) and `Notification` (bursty async I/O) scale independently of transactional `Loan` and `Payment` services.
- **Clear Authority**: Separating `Eligibility` (rules) and `Risk` (scoring) from `Loan` (decision authority) prevents tangled underwriting monoliths while keeping each service small and testable.
