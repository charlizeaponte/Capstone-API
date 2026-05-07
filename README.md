# Cultura Co. API — Capstone Project

**Author:** Charlize Aponte  
**Stack:** FastAPI · SQLAlchemy (async) · MySQL · Python 3.12  
**Project:** Detecting Automated API Abuse Using Machine Learning

---

## Overview

Cultura Co. is a streetwear e-commerce REST API built in two versions to support a capstone security research project.

- **V1** — Baseline API with core e-commerce functionality (auth, products, orders)
- **V2** — Security-hardened version that adds IP rate limiting, account lockout, behavioral anomaly detection, and security response headers

Both versions generate labeled traffic data via a traffic simulation module. That data is fed into three ML models to evaluate whether machine learning–based behavioral detection improves the identification of automated API abuse compared to traditional rule-based controls.

---

## Project Structure

```
All APIs/
├── API/                        # V1 — baseline API
│   ├── main.py
│   ├── config.py
│   ├── router/
│   ├── models/
│   ├── schema/
│   ├── util/
│   ├── database/
│   └── migrations/
│
└── API V2/                     # V2 — security-hardened API
    ├── main.py
    ├── config.py
    ├── router/
    │   ├── auth.py             # Register, login, refresh, logout
    │   ├── products.py         # Product catalog + admin CRUD
    │   └── orders.py           # Order placement and history
    ├── models/
    │   └── model.py            # SQLAlchemy ORM models
    ├── schema/
    │   └── schema.py           # Pydantic request/response schemas
    ├── util/
    │   ├── auth.py             # JWT creation, decoding, auth dependencies
    │   ├── rate_limit.py       # Sliding-window IP-based rate limiter
    │   ├── anomaly.py          # Behavioral anomaly detection
    │   └── errors.py           # AppError hierarchy + exception handlers
    ├── database/
    │   └── session.py          # Async SQLAlchemy engine + session factory
    ├── loadTesting/
    │   ├── simulation.py       # Traffic simulation (normal + 3 attack types)
    │   └── config.py           # Simulation settings
    ├── machineLearning/
    │   └── mlModels.py         # Random Forest, Isolation Forest, XGBoost
    └── diagrams/               # Architecture and dataset visualizations
```

---

## Setup

### Prerequisites

- Python 3.12+
- MySQL (running locally or via Docker)

### Install Dependencies

```bash
cd "API V2"
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### Configure Environment

Copy the example env file and fill in your values:

```bash
cp .env.example .env
```

Key variables:

- **`DATABASE_URL`** — Async MySQL connection string (e.g. `asyncmy+mysql://user:pass@host/db`)
- **`JWT_SECRET`** — Secret key used to sign JWTs. Change this before any deployment.
- **`ADMIN1_EMAIL` / `ADMIN1_PASSWORD`** — Credentials for the seeded admin account.
- **`APP_DEBUG`** — Set to `False` in production to suppress SQL query logging.

### Run Database Migrations

```bash
alembic upgrade head
```

### Start the API

```bash
uvicorn main:app --reload
```

Interactive docs available at:
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

---

## API Endpoints

All routes are prefixed with `/v2`.

### Auth — `/v2/auth`

- **POST `/auth/register`** — Create account, returns access + refresh tokens _(no auth)_
- **POST `/auth/login`** — Login, returns access + refresh tokens _(no auth)_
- **POST `/auth/refresh`** — Exchange refresh token for new access token _(no auth)_
- **POST `/auth/logout`** — Revoke refresh token _(auth required)_

### Products — `/v2/products`

- **GET `/products/`** — Paginated product listing (filter by category) _(auth required)_
- **GET `/products/{id}`** — Single product detail _(auth required)_
- **POST `/products/`** — Create product _(admin only)_
- **DELETE `/products/{id}`** — Soft-delete product _(admin only)_

### Orders — `/v2/orders`

- **GET `/orders/`** — Get current user's orders _(auth required)_
- **POST `/orders/`** — Place order with mock payment _(auth required)_
- **GET `/orders/all`** — Get all orders (all users) _(admin only)_
- **PATCH `/orders/{id}/status`** — Update order status _(admin only)_

### Health

```
GET /v2/health
```

---

## Security Features (V2)

### Rate Limiting
Sliding-window IP-based rate limiter keyed on `X-Forwarded-For`. Limits:
- `/register` — 3 requests/minute/IP
- `/login` — 5 requests/minute/IP

### Account Lockout
After 5 consecutive failed login attempts, the account is locked for 5–15 minutes (randomized). Lock state is persisted to the database and survives server restarts.

### Behavioral Anomaly Detection
In-process detection keyed by user ID:
- **Catalog scraping** — blocked after viewing 20+ unique products within 10 minutes
- **Sequential scraping** — blocked after accessing 5+ consecutively ascending page numbers
- **Burst ordering** — blocked after 5+ order attempts within a rolling hour
- **Cart size cap** — orders with more than 10 items rejected at the schema level
- **Per-customer limits** — enforced at the database level per product

### Security Response Headers
Applied via raw ASGI middleware on every response:
- `X-Content-Type-Options: nosniff`
- `X-Frame-Options: DENY`
- `X-XSS-Protection: 1; mode=block`
- `Referrer-Policy: strict-origin-when-cross-origin`
- `Cache-Control: no-store`

---

## ML Pipeline

### Traffic Simulation

Run the simulation to generate labeled training data:

```bash
cd "API V2/loadTesting"
python simulation.py
```

Simulates:
- **Normal users** — register, browse, and place orders with realistic behavior
- **Credential stuffing attackers** — rapid login attempts with common passwords
- **Scraping attackers** — systematic catalog enumeration
- **Burst traffic attackers** — high-frequency repeated requests

Outputs:
- `api_traffic_model.csv` — feature vectors used for ML training
- `api_traffic_full.csv` — same data with additional metadata columns

### ML Models

Train and evaluate all three models:

```bash
cd "API V2/machineLearning"
python mlModels.py
```

Models:

- **Random Forest** (Supervised) — 100 estimators, balanced class weights
- **XGBoost** (Supervised) — 100 estimators, lr=0.1, max depth=5
- **Isolation Forest** (Unsupervised) — Contamination=0.3, label-free training

Outputs include confusion matrices, precision-recall threshold curves, feature importance plots, and a final comparison chart across all three models.

---

## Running Tests

```bash
cd "API V2"
pytest test_rate_limit.py test_security.py test_attacks.py test_anomaly.py -v
```

- **`test_rate_limit.py`** — Rate limit enforcement on `/register` and `/login`
- **`test_security.py`** — Input validation (422s) and account lockout
- **`test_attacks.py`** — Attack simulation feature vectors and labels
- **`test_anomaly.py`** — All five behavioral anomaly detection rules

---

## OWASP API Security Top 10 Coverage

- **API1 — BOLA** — Orders and data scoped to token owner
- **API2 — Broken Authentication** — Rate limiting, account lockout, refresh token revocation
- **API3 — Object Property Auth** — Role hardcoded to `user` on registration; password hash never returned
- **API4 — Resource Consumption** — Rate limiter, order frequency check, quantity caps
- **API5 — Function-Level Auth** — `AdminUser` dependency on all admin endpoints
- **API6 — Business Flow Abuse** — Order frequency check, per-customer limits, anomaly detection
- **API8 — Security Misconfiguration** — Security headers, generic 500 handler, secrets via `.env`
- **API9 — Inventory Management** — Versioned `/v2` prefix, Swagger and ReDoc available
