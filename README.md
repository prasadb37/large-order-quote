# Large Order Quote (LOQ): Delivery Estimation, Python Edition

A practice re-implementation of the Large Order Quote delivery-status app using the
client JD stack: **Python, FastAPI, PostgreSQL, MongoDB, Docker, Kubernetes,
GitHub Actions CI/CD and Azure**.

Salespeople create a quote with line items. The system estimates when the whole order
can be delivered, from stock on hand, plant capacity and raw-material lead time. It then
flags the quote **ON_TRACK** or **AT_RISK** against the date the customer asked for.

---

## 1. Architecture

```
            ┌──────────────┐  HTTPS   ┌───────────────────┐  HTTP (internal)  ┌──────────────────────┐
 Angular ──►│  (browser)   │ ───────► │   quote-service   │ ────────────────► │  estimation-service  │
 (optional) └──────────────┘          │  FastAPI :8000    │                   │  FastAPI :8001       │
                                      └─────────┬─────────┘                   └──────────┬───────────┘
                                                │ SQLAlchemy                              │ PyMongo
                                         ┌──────▼──────┐                          ┌───────▼────────┐
                                         │ PostgreSQL  │                          │ MongoDB        │
                                         │ quotes,     │                          │ products       │
                                         │ quote_items │                          │ (stock, capacity)│
                                         └─────────────┘                          └────────────────┘
```

| Service | Owns | Database | Why that DB |
|---|---|---|---|
| quote-service | Quotes and line items, committed dates | PostgreSQL | Relational and transactional (header plus lines) |
| estimation-service | Product inventory and the estimation rules | MongoDB | Flexible product documents, read-heavy |

**Database per service**: each service owns its own data, and they talk only over HTTP.
That's the core microservice rule.

**Graceful degradation**: if estimation-service is down, quote-service still saves the
quote as `PENDING` instead of failing. `POST /quotes/{id}/re-estimate` fixes it later.

### APIs

| Method | Endpoint | Service |
|---|---|---|
| POST | `/quotes` | Create a quote and get its estimate |
| GET | `/quotes?delivery_status=AT_RISK&skip=0&limit=50` | List and filter quotes |
| GET | `/quotes/{id}` | Get one quote |
| POST | `/quotes/{id}/re-estimate` | Recalculate after stock or capacity changes |
| POST | `/estimate` | estimation-service: the core calculation |
| GET / PUT | `/products`, `/products/{sku}` | estimation-service: manage inventory |
| GET | `/health` | Both: Kubernetes and Container Apps probes |

Swagger UI is at `/docs` on each service.

### Estimation rule (estimation-service/app/estimator.py)

```
per line:   from_stock  = min(qty, stock_on_hand)
            to_produce  = qty - from_stock
            work_days   = processing_days                                     (all from stock)
                        = lead_time + ceil(to_produce / daily_capacity) + processing_days
            ready_date  = order_date + work_days  (business days, skip weekends)
order:      delivery    = slowest line's ready_date + shipping_days
status:     ON_TRACK if delivery <= requested_date, else AT_RISK
```

---

## 2. Folder structure

```
large-order-quote/
├── services/
│   ├── quote-service/
│   │   ├── app/  main.py, config.py, database.py, models.py, schemas.py,
│   │   │         routers/quotes.py, clients/estimation_client.py
│   │   ├── tests/   conftest.py (SQLite + fake client), test_quotes.py
│   │   ├── Dockerfile, requirements.txt
│   └── estimation-service/
│       ├── app/  main.py, config.py, estimator.py (pure logic), repository.py, schemas.py, seed.py
│       ├── tests/   test_estimator.py, test_api.py
│       ├── Dockerfile, requirements.txt
├── docker-compose.yml          run the whole system locally
├── k8s/                        Kubernetes manifests (local cluster)
└── infra/
    ├── azure-deploy.sh         one-time Azure setup (free tier)
    └── ci-cd.yml               GitHub Actions pipeline → move to .github/workflows/
```

---

## 3. Quick plan (about 7 to 10 days, 2 to 3 hours a day)

| Day | Do | Concepts you get hands-on with |
|---|---|---|
| 1 | Run both services locally in a venv and try them in Swagger. Read every file. | FastAPI, Pydantic, `Depends`, routers |
| 2 | Run the tests, then add 3 tests of your own (e.g. weekend order date, multi-line order). | pytest, fixtures, parametrize, dependency overrides |
| 3 | `docker compose up --build` | Dockerfile, images, compose networking, volumes |
| 4 | Deploy to a local Kubernetes cluster | Deployment, Service, ConfigMap, Secret, probes, HPA |
| 5 | Push to GitHub and watch CI run the tests | GitHub Actions, matrix builds |
| 6 | Run `infra/azure-deploy.sh` in Azure Cloud Shell | Container Apps, ACR, PostgreSQL Flexible, Cosmos DB |
| 7 | Hook CD to Azure, push a change, watch it deploy | Service principal, `az acr build`, revisions |
| 8–10 | Pick 2 or 3 extensions from section 9 | Alembic, JWT, Key Vault, App Insights, Angular |

---

## 4. Run locally (Windows, PowerShell)

Install **Python 3.12**, **Git** and **Docker Desktop** (turn on Kubernetes in its settings for Day 4).

```powershell
cd "C:\Users\Admin\Desktop\Interview Prep\Python\large-order-quote"

# Start only the databases in Docker
docker compose up -d postgres mongo

# Terminal 1: estimation-service
cd services\estimation-service
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8001
# → http://localhost:8001/docs   (sample products are seeded on first start)

# Terminal 2: quote-service
cd services\quote-service
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
# → http://localhost:8000/docs
```

Try this in `POST /quotes`:

```json
{
  "customer_name": "ACME Refineries",
  "salesperson": "prasad",
  "order_date": "2026-12-14",
  "requested_date": "2026-12-24",
  "items": [{"sku": "PUMP-100", "quantity": 40}, {"sku": "VALVE-12", "quantity": 100}]
}
```

→ `estimated_delivery_date: 2026-12-31`, `delivery_status: AT_RISK`. Change `requested_date`
to `2027-01-10` and it becomes `ON_TRACK`. Now stop the estimation-service and create a
quote again: you get `PENDING`, not an error.

### Tests

```powershell
cd services\quote-service;      pytest -v
cd ..\estimation-service;       pytest -v
```

The tests need no database: quote-service uses in-memory SQLite and a fake estimation
client, and estimation-service uses an in-memory repository.

### Everything in Docker

```powershell
docker compose up --build
docker compose down          # add -v to wipe the database volumes
```

---

## 5. Kubernetes (local: Docker Desktop or minikube)

```powershell
# Build images where the cluster can see them (Docker Desktop shares its image store)
docker build -t estimation-service:local services\estimation-service
docker build -t quote-service:local services\quote-service
# minikube users: run  minikube image load <image>:local  for both

kubectl apply -f k8s\
kubectl get pods -n loq -w                      # wait for Running / READY 1/1
kubectl port-forward -n loq svc/quote-service 8000:8000
# → http://localhost:8000/docs
```

Things to try, and be ready to explain:

```powershell
kubectl logs -n loq deploy/quote-service
kubectl describe pod -n loq <pod-name>          # see probes and events
kubectl delete pod -n loq <quote-pod>           # watch it self-heal
kubectl scale -n loq deploy/estimation-service --replicas=0   # quotes go PENDING
kubectl scale -n loq deploy/estimation-service --replicas=2
kubectl rollout restart -n loq deploy/quote-service
kubectl rollout history -n loq deploy/quote-service
kubectl delete namespace loq                    # cleanup
```

The HPA (`12-hpa.yaml`) needs metrics-server: `minikube addons enable metrics-server`.

> **AKS?** The AKS control plane can be free, but the worker-node VMs are billed. Practice
> Kubernetes locally. If you want AKS on your CV, use the free-account credit for a
> 1-node cluster for a few hours, then delete it.

---

## 6. Azure deployment (free tier)

| Component | Azure service | Free-tier note |
|---|---|---|
| Both microservices | **Azure Container Apps** (Consumption) | Monthly free grant per subscription. `min-replicas 0` = scale to zero when idle |
| Quotes DB | **Azure Database for PostgreSQL Flexible Server**, Burstable B1MS | 12 months free on a new free account |
| Products DB | **Azure Cosmos DB for MongoDB** (free tier) | One free-tier account per subscription |
| Images | **Azure Container Registry** | 12 months free on the free account |
| Frontend (optional) | **Azure Static Web Apps**, Free plan | Free |

> ⚠️ Sign up through the **Azure free account** (azure.microsoft.com/free). In India the
> 12-month free services are not given to accounts created directly as pay-as-you-go.
> Set a **budget alert** (Cost Management → Budgets → e.g. ₹500) on day one.

**Steps**

1. Push this folder to a GitHub repo.
2. In portal.azure.com, open **Cloud Shell (Bash)**, then
   `git clone https://github.com/<you>/large-order-quote && cd large-order-quote`.
3. `bash infra/azure-deploy.sh` (takes about 10 to 15 minutes). It prints your public Swagger URL.
4. Open `https://<quote-service-fqdn>/docs` and create a quote. The first call after idle
   is slow (cold start from zero replicas), which is worth mentioning in interviews.

Note that **estimation-service has `--ingress internal`**: only quote-service can reach it,
not the internet. This is the same idea as a ClusterIP service in Kubernetes.

---

## 7. CI/CD with GitHub Actions

The pipeline file is at `infra/ci-cd.yml`. **Move it first**: GitHub only runs workflows from
`.github/workflows/`.

```powershell
mkdir .github\workflows; move infra\ci-cd.yml .github\workflows\ci-cd.yml
```

What it does:

- **On every PR and push**: runs pytest for both services in parallel (matrix).
- **On push to main, after tests pass**: `az acr build` builds each image *in Azure*
  (no Docker on the runner), tags it with the commit SHA, and `az containerapp update`
  rolls out a new revision.

**One-time setup** (in Cloud Shell):

```bash
SUB=$(az account show --query id -o tsv)
az ad sp create-for-rbac --name gh-loq --role contributor \
  --scopes /subscriptions/$SUB/resourceGroups/rg-loq --json-auth
```

In GitHub: **Settings → Secrets and variables → Actions**
- Secret `AZURE_CREDENTIALS` = the JSON printed above
- Variable `ACR_NAME` = the registry name printed by the deploy script

Make a small change (e.g. `shipping_days` default) and push. Watch the pipeline go
test → build → deploy, then check the new revision in the portal.

> Next level: swap the client secret for **OIDC federated credentials**
> (`azure/login` with `client-id`, `tenant-id`, `subscription-id`), so no secret is stored at all.

---

## 8. Cleanup (important for staying free)

```bash
az group delete -n rg-loq --yes --no-wait
```

Re-run the deploy script whenever you want it back. Everything is scripted.

---

## 9. Extensions (pick 2 or 3; each maps to a JD line)

| Extension | JD line | Hint |
|---|---|---|
| **Angular UI**: quote list with status badges and a create-quote form | Frontend: Angular | Your strength. Deploy to Static Web Apps (free) |
| **Alembic migrations** instead of `create_all` | SQL databases | `alembic init`, autogenerate, run `alembic upgrade head` in CI |
| **JWT auth** with roles (salesperson / admin) | REST APIs | `OAuth2PasswordBearer`, `python-jose`, a `Depends(get_current_user)` |
| **Azure Key Vault** for the DB password | Cloud | Container Apps secrets can reference Key Vault via managed identity |
| **Application Insights** logging and tracing | Cloud / DevOps | `azure-monitor-opentelemetry`, one line `configure_azure_monitor()` |
| **Async messaging**: publish `QuoteCreated` to Azure Service Bus or Storage Queue | Microservices | A third "notification-service" consumes it |
| **Retry + circuit breaker** on the estimation call | Microservices | `tenacity` for retries with backoff |
| **Django admin** for products | Django | Small separate Django app, or just know the concepts |
| **Coverage gate** in CI | Testing | `pytest --cov=app --cov-fail-under=80` |

---

## 10. Interview talking points (things you built and can now explain)

- **Why two services?** Different change rates and data shapes. Estimation rules change often
  and are read-heavy; quotes are transactional. Each scales and deploys on its own.
- **How do services talk?** Synchronous REST through an HTTP client with a timeout. If the
  callee is down, degrade to PENDING. Next step: async events through a queue.
- **Database per service**: quote-service never reads the products collection directly.
- **Dependency injection in FastAPI**: `Depends(get_db)` and `Depends(get_estimation_client)`,
  overridden in tests with `app.dependency_overrides` (like mocking DI in .NET).
- **Repository pattern**: the estimation logic is pure Python with no DB, so it's unit-testable.
- **Sync vs async**: endpoints are plain `def`, so FastAPI runs them in a threadpool; that's correct
  for sync SQLAlchemy and PyMongo. Calling blocking code inside `async def` would block the event loop.
- **Docker**: slim base image, layer caching (requirements copied first), non-root user, .dockerignore.
- **Kubernetes**: readiness vs liveness probes, rolling updates with `maxUnavailable: 0`,
  resource requests and limits, HPA, ConfigMap vs Secret, service DNS (`http://estimation-service:8001`).
- **Azure**: Container Apps vs AKS vs App Service trade-offs; internal vs external ingress;
  scale to zero and cold starts; managed PostgreSQL and Cosmos DB (Mongo API).
- **CI/CD**: tests gate deployment; images tagged with the commit SHA for traceability and rollback.

Describe this honestly as a hands-on Python/Azure implementation you built of a system you
know from your .NET project. You understand the domain deeply *and* you've done the Python
work yourself, and that answer holds up under follow-up questions.
