# FinCore — Security Architecture

## 1. Authentication & Authorization
- **Password Hashing**: `Argon2id` (primary, via `argon2-cffi`/`passlib`) with per-user salt.
- **JWT Authentication**: Short-lived access tokens (15 minutes, `HS256` or `RS256`) + long-lived refresh tokens (7 days) with **refresh token rotation** and reuse detection (revoking token families on suspected theft).
- **Role-Based Access Control (RBAC)**:
  - `CUSTOMER`: Access to own profile, KYC, loans, payments, notifications, and AI chat.
  - `ADMIN`: Access to operations dashboard, KYC review simulation, audit logs, DLQ/event monitoring, and AI metrics.
  - `AI_READONLY`: Scoped read-only access to customer & loan summaries.
  - `INTERNAL_SERVICE`: Service-to-service communication.

## 2. Service-to-Service Security
- Internal endpoints (`/internal/v1/*`) are **not exposed** through the public API Gateway routes.
- Internal calls carry a signed `X-Service-Token` (HMAC/JWT with `SERVICE_AUTH_SECRET`) identifying the calling service and its allowed scopes.

## 3. Input Validation & API Protection
- **Pydantic v2** strict schema validation on all request bodies, path params, and headers.
- **SQL Injection Protection**: SQLAlchemy ORM parameterized queries only; zero raw string SQL interpolation.
- **Rate Limiting**: Redis-backed sliding-window rate limiting at the API Gateway (stricter limits on `/auth/login`, `/auth/register`, and `/ai-support/chat`).
- **CORS**: Explicit allowlist of frontend origins (`http://localhost:3000` in dev); wildcard `*` prohibited with credentials.

## 4. Sensitive Data, PII Masking & Secrets
- **Sensitive Data Classification**:
  - *Restricted*: Passwords, JWT signing secrets, `SERVICE_AUTH_SECRET`, LLM API keys.
  - *PII*: Email, mobile number, fictional KYC document numbers, residential address.
- **PII Masking**: Structured log formatters automatically mask emails (`a***@domain.com`), mobile numbers (`******7890`), and IDs (`XXXX-XXXX-1234`).
- **Secrets Management**: Loaded exclusively via environment variables (`.env` in dev, secret manager/K8s Secrets in prod). Zero secrets in source code or Git.

## 5. Auditability & Data Retention
- **Audit Trails**: All authentication events, KYC decisions, loan approvals/rejections, disbursements, repayments, and admin actions are recorded in `fincore_audit` (append-only).
- **AI Guardrails**: Input sanitization against prompt injection, PII redaction before external LLM calls, and strict read-only data access.
