# FinCore — Technology Decisions & Trade-Offs

| Technology | Role | Alternatives Considered | Why Selected & Trade-Offs |
| :--- | :--- | :--- | :--- |
| **Python 3.12+ & FastAPI** | Microservices & Gateway | Go, Node.js/NestJS, Spring Boot | FastAPI offers async I/O, Pydantic v2 validation, OpenAPI generation, and shares a single ecosystem with AI/RAG libraries. Trade-off: lower raw CPU throughput than Go, mitigated by horizontal scaling. |
| **PostgreSQL** | Transactional DB per service | MySQL, MongoDB | Strong ACID guarantees for financial ledger/outbox patterns, UUID support, and mature Alembic migrations. |
| **Redis** | Rate limiting & hot cache | Memcached, in-memory dict | Atomic sliding-window counters for Gateway rate limiting and distributed token revocation. Ephemeral only; never primary storage. |
| **Apache Kafka (KRaft)** | Event streaming backbone | RabbitMQ, Redis Streams | Durable partitioned event log, consumer groups, replayability, and industry-standard fintech event streaming. KRaft mode eliminates Zookeeper operational overhead. |
| **Qdrant** | Vector database for RAG | pgvector, Pinecone, Milvus | Purpose-built vector filtering + fast HNSW search in a lightweight container, cleanly separating vector storage from transactional PostgreSQL. |
| **Next.js + TypeScript + Tailwind** | Customer & Admin UI | React SPA (Vite), Vue | App Router, strong TypeScript safety, fast responsive UI development with Tailwind CSS. |
| **Prometheus + Grafana + OTel** | Observability stack | Datadog, ELK | Open-source, vendor-neutral, self-hostable in Docker Compose and directly transferable to Kubernetes. |
| **Custom FastAPI Gateway (+ Nginx option)** | API Gateway | Kong, Traefik | Keeps JWT/rate-limit/correlation logic transparent and testable in Python without heavy gateway configuration DSLs. |
