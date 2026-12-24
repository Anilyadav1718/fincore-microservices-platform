# FinCore — Customer Service (`customer-service`)

## 1. Responsibilities & Architecture

`customer-service` owns customer profile data, contact details, and profile lifecycle status. It stores **zero** passwords or authentication credentials.

```mermaid
flowchart TB
    Caller["Auth Service / Client"] --> API["Customer FastAPI Routes (/api/v1/customers/*)"]
    API --> AuthDeps["JWT & X-Service-Token Guard"]
    AuthDeps --> Svc["CustomerService (Ownership & RBAC)"]
    Svc --> Repo["CustomerRepository"]
    Repo --> DB[("fincore_customer (customers)")]
```

## 2. Database Ownership (`fincore_customer`)
Table `customers`:
- `id` (`UUID` PK)
- `auth_user_id` (`UUID` unique, indexed)
- `first_name`, `last_name`, `email` (unique, indexed), `phone_number`, `date_of_birth`
- `status` (`ACTIVE` | `SUSPENDED` | `CLOSED`)
- `created_at`, `updated_at` (UTC timestamps)

## 3. APIs & Authorization

| Method & Path | Auth | Description |
| :--- | :--- | :--- |
| `POST /api/v1/customers` | `INTERNAL_SERVICE` or `ADMIN` or Self | Idempotent profile creation by `auth_user_id` |
| `GET /api/v1/customers/me` | `CUSTOMER` (JWT) | Retrieve own profile |
| `PATCH /api/v1/customers/me` | `CUSTOMER` (JWT) | Partial profile update |
| `GET /api/v1/customers/{customer_id}` | Self, `ADMIN`, `SUPPORT`, `INTERNAL_SERVICE` | Cross-customer access blocked (`403`) for `CUSTOMER` |
| `GET /health` & `GET /ready` | Public | Liveness & DB readiness probes |
