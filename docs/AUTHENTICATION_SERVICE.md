# FinCore — Authentication Service (`auth-service`)

## 1. Architecture

`auth-service` owns user credentials, password hashing, JWT issuance, refresh token rotation, and RBAC claims.

```mermaid
flowchart TB
    Client["Client / API Gateway"] --> API["Auth FastAPI Routes (/api/v1/auth/*)"]
    API --> Svc["AuthService (Business Logic)"]
    Svc --> Sec["Argon2id + PyJWT"]
    Svc --> Repo["UserRepository"]
    Repo --> DB[("fincore_auth (users, refresh_tokens)")]
    Svc -->|"HTTPX + X-Service-Token"| Cust["Customer Service (:8002)"]
```

## 2. Registration & Partial-Failure Recovery
- `POST /api/v1/auth/register` validates email and password complexity, hashes the password with **Argon2id**, and creates a `User` in `PENDING_PROFILE` status.
- It then calls `Customer Service` (`POST /api/v1/customers`) with an HMAC-signed `X-Service-Token` and `X-Correlation-ID`.
- On success, `registration_status` transitions to `ACTIVE` and JWT tokens are returned.
- If `Customer Service` is unavailable, `User` remains `PENDING_PROFILE` and `503` is returned; retrying with the same email and matching password safely resumes profile creation without duplicate users.

## 3. Login, JWT Lifecycle & Refresh Rotation

```mermaid
sequenceDiagram
    actor User
    participant Auth as Auth Service
    participant DB as fincore_auth

    User->>Auth: POST /api/v1/auth/login
    Auth->>DB: Fetch User by email
    Auth->>Auth: Argon2id verify (constant-time dummy verify if missing)
    Auth->>DB: Store RefreshToken (jti, token_family_id)
    Auth-->>User: 200 OK (Access JWT 15m + Refresh JWT 7d)

    User->>Auth: POST /api/v1/auth/refresh
    Auth->>DB: Lookup RefreshToken by jti
    alt Already Revoked (Reuse Attack)
        Auth->>DB: Revoke entire token_family_id
        Auth-->>User: 401 Unauthorized
    else Valid
        Auth->>DB: Mark old jti revoked, issue rotated jti
        Auth-->>User: 200 OK (New Access + Refresh JWT)
    end
```

## 4. Logout & Revocation Trade-Offs
- `POST /api/v1/auth/logout` revokes the refresh token `jti` in PostgreSQL (`refresh_tokens.revoked_at`).
- **Trade-off**: Storing refresh token state in PostgreSQL avoids introducing Redis in Phase 2 while giving ACID rotation and reuse detection. Access tokens remain short-lived (15 min) stateless JWTs.

## 5. Security Controls
- **Argon2id** hashing (`time_cost=2`, `memory_cost=65536`, `parallelism=2`).
- Constant-time dummy hash verification on unknown emails to prevent timing-based user enumeration.
- Sliding-window login rate limiter per email+IP.
- PII-masked structured JSON logs.
