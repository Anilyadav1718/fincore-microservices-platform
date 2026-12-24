# FinCore — System Architecture

## 1. High-Level Architecture

FinCore follows a **domain-aligned microservices architecture** fronted by a centralized **API Gateway** and connected via **synchronous REST (HTTPX)** for immediate queries/decisions and **asynchronous Apache Kafka events** for decoupled state propagation, notifications, and auditing.

### Diagram 1: Overall System Architecture

```mermaid
flowchart TB
    Client["Customer & Admin Web Apps (Next.js + Tailwind)"] --> GW["API Gateway (:8000)"]

    subgraph CoreServices["Core Microservices (Python 3.12+ / FastAPI)"]
        Auth["Auth Service (:8001)"]
        Cust["Customer Service (:8002)"]
        KYC["KYC Service (:8003)"]
        Loan["Loan Application Service (:8004)"]
        Elig["Eligibility Service (:8005)"]
        Risk["Risk Assessment Service (:8006)"]
        Pay["Payment Service (:8007)"]
        Notif["Notification Service (:8008)"]
        AI["AI Support Service (:8009)"]
        Audit["Audit Service (:8010)"]
    end

    GW --> Auth & Cust & KYC & Loan & Pay & AI

    Loan -->|Sync HTTPX + CB| Elig
    Loan -->|Sync HTTPX + CB| Risk
    Loan -->|Sync HTTPX + CB| KYC
    Loan -->|Sync HTTPX + CB| Cust
    AI -->|Read-Only Sync HTTPX| Cust & Loan

    subgraph AsyncBus["Event Streaming"]
        Kafka["Apache Kafka (KRaft) + DLQ Topics"]
    end

    Auth & Cust & KYC & Loan & Pay -->|Outbox -> Kafka| Kafka
    Kafka -->|Consumer Groups| Cust & Loan & Pay & Notif & Audit

    subgraph DataStores["Storage & AI Layer"]
        PG[("PostgreSQL (Isolated DB per Service)")]
        Redis[("Redis (Rate Limit / Cache)")]
        Qdrant[("Qdrant Vector DB")]
    end

    CoreServices --> PG
    GW & Auth & Elig --> Redis
    AI --> Qdrant
```

> Rendered diagram: [SVG](diagrams/overall-system-architecture.svg) | [PNG](diagrams/overall-system-architecture.png)

## 2. Architectural Components

| Layer | Component | Purpose |
| :--- | :--- | :--- |
| **Presentation** | Next.js Web App | Responsive Customer Portal & Admin Operations Dashboard |
| **Edge / Gateway** | API Gateway | Single entry point, JWT validation, Redis rate limiting, correlation IDs, routing |
| **Core Services** | 10 FastAPI Services | Independent bounded contexts with isolated PostgreSQL databases |
| **Event Backbone** | Apache Kafka | Durable domain event streaming, consumer groups, retries, DLQs |
| **State & Cache** | PostgreSQL, Redis | ACID transactional storage per service; Redis for rate limits & hot caches |
| **AI & Vector** | Qdrant + LLM Interface | Vector similarity search for RAG + configurable LLM/embedding providers |
| **Observability** | Prometheus, Grafana, OTel | Metrics scraping, dashboards, distributed traces, structured JSON logs |

## 3. Microservice Communication Overview

### Diagram 2: Microservice Communication Matrix

```mermaid
flowchart LR
    GW["API Gateway"] -->|REST| Auth["Auth"]
    GW -->|REST| Cust["Customer"]
    GW -->|REST| KYC["KYC"]
    GW -->|REST| Loan["Loan"]
    GW -->|REST| Pay["Payment"]
    GW -->|REST| AI["AI Support"]

    Loan -->|Sync REST| KYC
    Loan -->|Sync REST| Cust
    Loan -->|Sync REST| Elig["Eligibility"]
    Loan -->|Sync REST| Risk["Risk"]

    AI -->|Read-Only REST| Cust
    AI -->|Read-Only REST| Loan

    Auth -.->|Kafka| Kafka(("Kafka"))
    Cust -.->|Kafka| Kafka
    KYC -.->|Kafka| Kafka
    Loan -.->|Kafka| Kafka
    Pay -.->|Kafka| Kafka

    Kafka -.->|Consume| Cust
    Kafka -.->|Consume| Loan
    Kafka -.->|Consume| Pay
    Kafka -.->|Consume| Notif["Notification"]
    Kafka -.->|Consume| Audit["Audit"]
```

> Rendered diagram: [SVG](diagrams/microservice-communication-matrix.svg) | [PNG](diagrams/microservice-communication-matrix.png)

## 4. AI Support RAG Architecture

### Diagram 9: AI RAG Architecture

```mermaid
flowchart LR
    User["Customer Query"] --> GW["API Gateway"]
    GW --> AI["AI Support Service"]
    AI --> Guard["Prompt Injection & PII Guard"]
    Guard --> Embed["Embedding Provider"]
    Embed --> Qdrant[("Qdrant Vector DB")]
    Qdrant --> Eval["Relevance & Confidence Evaluator"]
    AI -->|Read-Only Service Token| CustAPI["Customer Service (RO)"]
    AI -->|Read-Only Service Token| LoanAPI["Loan Service (RO)"]
    Eval & CustAPI & LoanAPI --> Prompt["Versioned Prompt Builder"]
    Prompt --> LLM["Configurable LLM Provider"]
    LLM --> Resp["Grounded Answer + Source Citations"]
```

> Rendered diagram: [SVG](diagrams/ai-rag-architecture.svg) | [PNG](diagrams/ai-rag-architecture.png)

## 5. Deployment Architecture

### Diagram 10: Deployment Architecture (Docker Compose -> Kubernetes Ready)

```mermaid
flowchart TB
    subgraph Host["Docker Compose Network / K8s Cluster"]
        Ingress["Nginx / API Gateway (:8000)"]
        FE["Next.js Frontend (:3000)"]
        Services["10 FastAPI Microservices (:8001-:8010)"]

        subgraph Infra["Stateful & Observability"]
            PG[("PostgreSQL (:5432)")]
            RD[("Redis (:6379)")]
            KF["Kafka KRaft (:9092)"]
            QD[("Qdrant (:6333)")]
            PM["Prometheus (:9090)"]
            GF["Grafana (:3001)"]
        end
    end

    Browser["User Browser"] --> FE & Ingress
    FE --> Ingress
    Ingress --> Services
    Services --> PG & RD & KF
    Services -->|AI Only| QD
    PM -->|Scrape /metrics| Services & Ingress
    GF --> PM
```

> Rendered diagram: [SVG](diagrams/deployment-architecture.svg) | [PNG](diagrams/deployment-architecture.png)

- **Local Development**: Single `docker-compose.yml` orchestrating all services, health checks, volumes, and networks.
- **Production Readiness**: Stateless services, externalized env config, `/health` & `/ready` probes, and isolated DB connections allow direct translation to Kubernetes Deployments, Services, and ConfigMaps/Secrets.
