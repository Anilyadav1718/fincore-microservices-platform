# FinCore — Phase 2 Implementation Guide

## 1. Implemented Features
- **Shared Common (`shared/common/`)**: Structured JSON logging with PII masking, `CorrelationMiddleware` (`X-Correlation-ID` & `X-Request-ID`), JWT & HMAC `X-Service-Token` utilities, and standardized `AppException` error envelopes.
- **Authentication Service (`services/auth-service/`)**: Registration, login, JWT access + refresh rotation with reuse detection, logout revocation, `/me`, Alembic migrations, and Argon2id hashing.
- **Customer Service (`services/customer-service/`)**: Idempotent profile creation, `/me` retrieval & partial `PATCH`, RBAC-enforced `GET /{customer_id}`, Alembic migrations.

## 2. Inter-Service Communication & Recovery

```mermaid
sequenceDiagram
    actor User
    participant Auth as Auth Service (:8001)
    participant Cust as Customer Service (:8002)

    User->>Auth: POST /api/v1/auth/register
    Auth->>Auth: Create User (PENDING_PROFILE)
    Auth->>Cust: POST /api/v1/customers (X-Service-Token + X-Correlation-ID)
    alt Customer Service Healthy
        Cust-->>Auth: 201 Created (or 200 OK on retry)
        Auth->>Auth: Mark ACTIVE & issue JWTs
        Auth-->>User: 201 Created
    else Customer Service Unavailable / Timeout
        Auth-->>User: 503 Service Unavailable (User stays PENDING_PROFILE)
        User->>Auth: Retry POST /api/v1/auth/register
        Auth->>Cust: Retry profile creation (idempotent)
        Cust-->>Auth: 201 Created
        Auth-->>User: 201 Created (Recovered)
    end
```

*Future Phase 5 Kafka Events (not implemented in Phase 2)*: `CUSTOMER_REGISTERED`, `CUSTOMER_PROFILE_UPDATED`.

## 3. Local Setup & Migrations

```powershell
# 1. Activate virtual environment
.\.venv\Scripts\Activate.ps1

# 2. Run Alembic migrations for each service
cd services\auth-service
..\..\.venv\Scripts\alembic.exe upgrade head
cd ..\customer-service
..\..\.venv\Scripts\alembic.exe upgrade head

# 3. Start Customer Service (Port 8002) & Auth Service (Port 8001)
$env:PYTHONPATH = "<repo-root>"
uvicorn app.main:app --port 8002
uvicorn app.main:app --port 8001
```

## 4. Known Limitations (Phase 2)
- Login rate limiting uses an in-memory sliding window per process; Phase 5 Gateway will centralize rate limiting in Redis.
- Docker Compose (`docker-compose.yml`) is provided for PostgreSQL + both services, pending Docker Desktop installation on the host.
