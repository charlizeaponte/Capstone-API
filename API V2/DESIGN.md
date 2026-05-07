# Cultura Co. API — V2 Design Document

**Author:** Charlize Aponte  
**Project:** Capstone — REST API Security & ML Fraud Detection  
**Version:** 2.0.0  
**Stack:** FastAPI · SQLAlchemy (async) · MySQL · Python 3.12  
**Base path:** `/v2`

---

## 1. Overview

V2 is a security-hardened version of the Cultura Co. streetwear e-commerce API. It builds on the same core business logic as V1 — authentication, product browsing, and order placement — but adds a full layer of traditional security controls: IP-based rate limiting, account lockout, stronger input validation, behavioral anomaly detection, and security response headers. Every request in V2 produces richer behavioral signals, which is the foundation of the capstone research question:

> Does adding traditional security controls and richer behavioral features (V2) improve ML attack detection accuracy compared to V1?

V2 is not just a more secure API — it is also a data collection instrument. The security controls shape the feature space in ways that make attacks measurably distinguishable from normal traffic, and the goal is to quantify how much that matters for a machine learning classifier.

---

## 2. Project Structure

```
API V2/
├── main.py                  — App entry point, security headers middleware, router registration
├── config.py                — Settings loaded from .env (no hardcoded secrets)
├── router/
│   ├── auth.py              — Register, login, refresh, logout
│   ├── products.py          — Product catalog (browse + admin CRUD)
│   └── orders.py            — Order placement and history
├── models/
│   └── model.py             — SQLAlchemy ORM models
├── schema/
│   └── schema.py            — Pydantic request/response schemas + validation
├── util/
│   ├── auth.py              — JWT creation, decoding, FastAPI auth dependencies
│   ├── rate_limit.py        — Sliding-window IP-based rate limiter
│   ├── anomaly.py           — Behavioral anomaly detection (in-process)
│   └── errors.py            — AppError hierarchy + exception handlers
├── database/
│   └── session.py           — Async SQLAlchemy engine + session factory
├── loadTesting/
│   ├── config.py            — Simulation base URL + delay settings
│   └── simulation.py        — Traffic simulation (normal users + 3 attack types)
└── machineLearning/
    └── mlModels.py          — Random Forest, Isolation Forest, XGBoost training
```

---

## 3. Configuration

All settings are loaded from a `.env` file via pydantic-settings. Nothing sensitive is hardcoded in the source. The `DATABASE_URL` defaults to a local asyncmy MySQL connection and should be overridden in any real deployment. `JWT_SECRET` has a weak placeholder default that must be replaced before the API is exposed. Access tokens expire after 900 seconds (15 minutes) and refresh tokens after 604800 seconds (7 days). `APP_DEBUG` controls SQLAlchemy query logging — it should be set to `False` in production to avoid leaking SQL parameters to stdout. Two admin accounts can be seeded at startup using `ADMIN1_EMAIL`, `ADMIN1_PASSWORD`, `ADMIN2_EMAIL`, and `ADMIN2_PASSWORD`; if a password variable is missing, that seed is silently skipped.

---

## 4. Data Models

### User

The `users` table stores each account's email, bcrypt-hashed password, role, and active status. `failed_login_attempts` tracks consecutive login failures, and `locked_until` records a temporary lockout timestamp if the threshold is crossed. `logged_in_at` is updated on every successful login. Both lockout fields are stored in the database so they survive server restarts.

### RefreshToken

Refresh tokens are stored as bcrypt hashes — the raw token never touches the database. Each row tracks the owning user, the hash, an expiry timestamp, and a `revoked` flag that is set to true on logout.

### Product

Products have a name, optional description, category, price, JSON arrays of available sizes and colors, an inventory quantity, and a per-customer purchase limit. `launched_at` is nullable: a product with no launch date can be listed in the catalog but cannot be ordered. `deleted_at` is the soft-delete column — any non-null value hides the product from all listings without deleting the database row.

### Order, OrderItem, and MockPayment

Orders belong to a user (nullable, to handle deleted accounts) and track a status and a total that includes tax and shipping. Each order has one or more order items, which record the product, size, color, quantity, and the unit price at the time of purchase — prices are locked at checkout and not affected by later product price changes. Each order has at most one mock payment record, which stores only the last four digits of the card number and the payment status.

---

## 5. API Endpoints

### Auth — `/v2/auth`

`POST /auth/register` creates a new account and returns both an access token and a refresh token. It is rate-limited to 3 requests per minute per IP. The role is always set to `user` — there is no way to self-register as an admin. Returns 201 on success, 409 if the email already exists.

`POST /auth/login` authenticates with email and password. It is rate-limited to 5 requests per minute per IP. On success it returns both tokens and updates `logged_in_at`. If the account has been locked due to repeated failures, it returns 401 with a message indicating how long the lock remains. After 5 consecutive failures, the account is locked for a random 5–15 minutes.

`POST /auth/refresh` exchanges a valid refresh token for a new access token. It verifies the token against the stored bcrypt hash and checks that it has not been revoked. Returns 401 if the token is invalid, expired, or revoked.

`POST /auth/logout` requires a valid Bearer token in the header and the refresh token in the request body. It marks the matching refresh token as revoked so it can no longer be used.

### Products — `/v2/products`

All product endpoints require authentication. `GET /products/` returns a paginated list of active products and accepts optional query parameters: `category` to filter results, `page` for pagination (default 1), and `limit` for page size (default 5, max 100). Each page access is recorded for sequential-scraping detection. Admins receive `ProductAdminResponse`, which includes the inventory `quantity` field; regular users receive `ProductResponse`, which omits it. Soft-deleted products are excluded from all listings.

`GET /products/{product_id}` returns the full details of one product. The view is recorded for unique-product scraping detection. Returns 404 if the product doesn't exist or has been soft-deleted.

`POST /products/` is admin-only and creates a new product with `launched_at` set to the current UTC time. `DELETE /products/{product_id}` is admin-only and soft-deletes a product by setting `deleted_at`.

### Orders — `/v2/orders`

`GET /orders/` returns all orders for the authenticated user, sorted newest first. It always returns a list — never a 404 — including an empty list if the user has no orders.

`POST /orders/` places an order and processes payment atomically. Before any business logic runs, the order frequency check fires — if the user has already attempted more than 5 orders in the past hour, the request is rejected with 429. Then the payment is validated (a card ending in `0000` is declined before anything is written to the database). Each item is then validated for product existence, launch status, size validity, color validity, available stock, and the per-customer purchase limit. If everything passes, the order, items, and mock payment are created, inventory is deducted, and the entire transaction commits atomically. Any failure rolls everything back.

`GET /orders/all` is admin-only and returns every order across all users. `PATCH /orders/{order_id}/status` is admin-only and updates an order to any valid status value from the enum.

---

## 6. Authentication & Authorization

V2 uses the same two-token system as V1. Access tokens are short-lived JWTs (15 minutes) signed with HS256. Refresh tokens are longer-lived (7 days), stored as bcrypt hashes, and revoked on logout. Every authenticated request must include `Authorization: Bearer <access_token>` in the header.

The `CurrentUser` dependency decodes the token and validates its type. The `AdminUser` dependency additionally checks that the role is `admin`. Role is hardcoded to `user` on self-registration and can only be set to `admin` through the startup seeding process.

Account lockout is fully implemented in V2 and is database-persisted. After 5 consecutive failed login attempts, the account is locked for a randomly chosen duration between 5 and 15 minutes. The lock duration is randomized to prevent timing attacks. The DB commit that records the lock happens before the `AuthError` is raised, so even if the session would normally roll back on exception, the lock persists. A successful login resets both `failed_login_attempts` and `locked_until` to their initial values.

---

## 7. Input Validation

All validation runs at the Pydantic schema layer before the route handler executes. Validation failures return 422. The one exception is `/register` and `/login`, where the rate limiter dependency runs before the request body is parsed.

Registration requires a valid email, a password between 8 and 128 characters that contains at least one uppercase letter, one lowercase letter, one digit, and one special character. First and last names must be between 1 and 100 characters and may only contain letters, spaces, hyphens, and apostrophes.

Login requires a valid email and a non-empty password of at most 128 characters.

The product creation schema (admin only) requires a name between 1 and 255 characters, an optional description up to 1000 characters, a category and price, non-empty lists of sizes and colors with no blank entries, a quantity of at least 0, and a per-customer limit between 1 and 100.

Order items must reference a valid product ID greater than zero, with a quantity between 1 and 50, a size of up to 10 characters, and a color of up to 50 characters. Each order can have between 1 and 10 items. Payment requires exactly 16 digits for the card number, `MM/YY` format for expiry, and a 3–4 digit CVV.

---

## 8. Security Controls

### Rate Limiting

The rate limiter is an in-process sliding-window implementation keyed by client IP. It reads the `X-Forwarded-For` header first so it behaves correctly behind a reverse proxy. The limiter runs as a FastAPI dependency before the route handler, which means it fires even if the request body is invalid. `/register` is limited to 3 requests per minute per IP. `/login` is limited to 5 requests per minute per IP. Exceeding either limit returns 429.

### Behavioral Anomaly Detection

Anomaly detection runs in-process and is keyed by user ID extracted from the JWT. State is held in memory and resets on server restart. All checks run at the start of the route handler before any business logic.

The unique product rule blocks a user who views more than 20 distinct product IDs within a 10-minute window, which is a signal for automated catalog scraping. The sequential page rule blocks a user who accesses 5 or more consecutively ascending page numbers, another scraping pattern. The order frequency rule blocks more than 5 order attempts per user within a rolling hour window, which targets automated bulk purchasing. The cart size cap is enforced at the schema level — orders with more than 10 items are rejected with 422. Per-customer limits are enforced at the database level and count all non-cancelled orders for that user and product across their entire account history.

All anomaly blocks return 429. The fact that a request was blocked is captured as `blocked_requests` in the traffic simulation feature vector, which is one of the key signals that distinguishes V2 attack data from V1 attack data.

### Security Response Headers

Security headers are added to every response through a raw ASGI middleware class rather than FastAPI's `BaseHTTPMiddleware`. This avoids a known Starlette bug where `BaseHTTPMiddleware` can silently swallow exceptions raised inside the application. The middleware injects `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `X-XSS-Protection: 1; mode=block`, `Referrer-Policy: strict-origin-when-cross-origin`, and `Cache-Control: no-store` on every HTTP response.

---

## 9. Error Convention

All errors return a consistent JSON body: `{ "error": "human-readable message" }`. The error class hierarchy maps to HTTP status codes as follows: `ValidationError` is 400 for app-level bad requests, `AuthError` is 401 for invalid or expired tokens and failed credentials, `ForbiddenError` is 403 for authenticated but unauthorized requests, `NotFoundError` is 404, `ConflictError` is 409 for business rule violations like duplicate emails or exceeded stock, `RateLimitError` is 429 for rate or anomaly limits, and Pydantic's `RequestValidationError` is 422. Any unhandled exception returns a generic 500 with no internal details exposed to the caller.

---

## 10. OWASP API Security Top 10 (2023) Coverage

V2 improves meaningfully on V1 across most of the OWASP API Top 10. BOLA (API1) is addressed the same way as V1 — orders and data are always scoped to the token owner's `sub` claim, and there is no endpoint that lets a regular user look up another user's orders by ID. Broken authentication (API2) is significantly strengthened: V2 adds IP rate limiting on login, database-persisted account lockout after 5 failed attempts, and refresh token revocation. Object property authorization (API3) is handled by hardcoding `role = "user"` on registration and ensuring the password hash never appears in any response schema. Resource consumption (API4) is addressed by the rate limiter, order frequency check, per-item quantity caps, and the page limit cap on catalog queries. Function-level authorization (API5) is enforced by the `AdminUser` dependency on every admin endpoint. Business flow abuse (API6) is covered by the order frequency check, per-customer limits enforced at the database level, and the behavioral anomaly detection layer. SSRF (API7) and unsafe API consumption (API10) are not applicable because the API makes no external URL requests and uses a fully mocked payment system. Security misconfiguration (API8) is partially addressed through the security headers middleware, the generic 500 handler, and the requirement to configure secrets through `.env` — though `APP_DEBUG=True` remains the default. Inventory management (API9) is handled by the `/v2` versioned prefix and the availability of `/docs` and `/redoc`.

---

## 11. Traffic Simulation & ML Pipeline

### Purpose

The simulation generates labeled traffic data to train and evaluate ML fraud detection models. The research goal is to measure whether the traditional security controls added in V2 — and the richer behavioral features they produce — improve ML classification accuracy compared to V1's baseline data.

### Simulated Behaviors

Normal users follow a realistic browsing and purchasing flow: register on the first session, attempt login (with occasional intentional failures), browse the catalog, view individual products, build a cart based on a behavioral persona, and place an order. Three attack types run in parallel. Credential stuffing attackers make repeated rapid login attempts with common passwords, producing high `failed_logins` and `login_attempt_ratio` values. Scraping attackers log in and systematically fetch product pages, producing high `unique_products_viewed`. Burst traffic attackers send rapid repeated requests, producing very high `requests_per_second`.

Attackers are designed to adapt: when they receive a 429, they sleep for 1–5 seconds and continue rather than giving up. This is intentionally realistic — it produces longer session durations with elevated `blocked_requests` in the feature vector, which is a meaningful signal for the ML model. Normal users, by contrast, abandon the session when blocked, simulating the behavior of a confused legitimate user.

### IP Assignment

Because all traffic originates from one machine, fake IP addresses are injected via the `X-Forwarded-For` header so the rate limiter treats each simulated entity independently. Normal users receive a unique IP per session (`10.1.{user_base}.{session_num}`), so each session starts with a clean rate limit slate. Attackers receive a persistent IP per thread (`10.2.{attacker_id}.1`), so rate limit state correctly accumulates against them across sessions.

### Feature Vector

Each session produces one CSV row. The features are: `requests` (total API calls), `duration` (session length in seconds), `requests_per_second`, `failed_logins`, `login_attempt_ratio` (failed logins divided by total requests), `order_count`, `browse_to_order_ratio` (product views divided by orders), `cart_size`, `unique_products_viewed`, `product_diversity` (unique products viewed divided by total catalog size), `max_quantity_per_item`, `blocked_requests` (count of 429 and 403 responses, which is the key V2-specific feature), `error_rate`, and `label` (0 for normal, 1 for attack).

Two CSV files are written: `api_traffic_full.csv` includes all columns plus `user_id` and a `caught_by_traditional` flag. `api_traffic_model.csv` drops both of those columns and is used directly for ML training. The `caught_by_traditional` flag — which is 1 if `blocked_requests > 0` — is excluded from training to avoid circular reasoning (teaching the model that "blocked equals attack" without actually learning behavioral patterns).

---

## 12. ML Models

Three models are trained in `machineLearning/mlModels.py` on `api_traffic_model.csv`. The data is split 80/20 with stratification, and StandardScaler is applied to features for the supervised models (Isolation Forest trains on raw features). Random Forest uses 100 estimators with `class_weight="balanced"` to handle class imbalance. XGBoost uses 100 estimators, a learning rate of 0.1, and a max depth of 5. Isolation Forest uses a contamination parameter of 0.3 and trains on features only, ignoring labels entirely.

Each model's output includes a classification report, a confusion matrix, and — for the supervised models — a precision-recall threshold curve used to find the F1-maximizing decision threshold. Feature importance plots are generated for Random Forest and XGBoost. A final grouped bar chart compares all three models on precision, recall, and F1, which is the primary result used to answer the capstone research question.

The evaluation balances two concerns: precision (how often a flagged session is actually an attack, i.e., the false positive rate against legitimate users) and recall (how many attacks the model actually catches, i.e., the miss rate). The confusion matrix is used to manually tune thresholds when neither metric alone is sufficient.

---

## 13. Test Coverage

`test_rate_limit.py` verifies that `/register` is blocked on the 4th request and `/login` on the 6th. `test_security.py` covers all input validation rules that return 422 and confirms that account lockout kicks in after 5 failed login attempts. `test_attacks.py` checks that the three attack simulation functions — credential stuffing, scraping, and burst traffic — produce the expected feature vectors and labels. `test_anomaly.py` covers all five behavioral detection rules: the unique product block, sequential page block, order frequency limit, cart size cap, and per-customer purchase limit.
