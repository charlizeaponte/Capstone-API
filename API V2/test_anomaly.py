"""
Tests product scraping detection and order anomaly rules.

Uses dedicated test users (not admins) so each has:
  - clean order history  (per-customer limit test works correctly)
  - no prior product views (scraping counters start at zero)
  - realistic user role   (detections target users, not admins)

IMPORTANT: Restart the server before running so all in-memory counters reset.

Total runtime: ~20 seconds
"""

import time
import requests

BASE     = "http://localhost:8001/v2"
LOGIN    = f"{BASE}/auth/login"
REGISTER = f"{BASE}/auth/register"

PASS_COUNT = 0
FAIL_COUNT = 0


def check(label, resp, expected_status, fragment=""):
    global PASS_COUNT, FAIL_COUNT
    ok = resp.status_code == expected_status
    if fragment:
        ok = ok and fragment.lower() in resp.text.lower()
    mark = "[PASS]" if ok else "[FAIL]"
    extra = f"  got {resp.status_code}" if resp.status_code != expected_status else ""
    print(f"  {mark} {label}{extra}")
    if not ok:
        FAIL_COUNT += 1
        print(f"         {resp.text[:140]}")
    else:
        PASS_COUNT += 1


def register_and_login(email, password, first, last):
    """Register (or skip if exists) then log in. Returns auth headers."""
    requests.post(REGISTER, json={
        "email": email, "password": password,
        "first_name": first, "last_name": last,
    })
    # 201 = created, 409 = already exists — both fine
    r = requests.post(LOGIN, json={"email": email, "password": password})
    if r.status_code != 200:
        print(f"  [ERROR] login failed for {email}: {r.text[:100]}")
        return None
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


# ── register 4 dedicated test users (one per test) ─────────────────
# Spaced out to avoid the 3/min register rate limit
print("\nRegistering test users...")
h_scrape = register_and_login("anomaly_scrape@test.co",    "Scrape1!test", "Scrape",  "User")
time.sleep(21)
h_pages  = register_and_login("anomaly_pages@test.co",     "Pages1!test",  "Pages",   "User")
time.sleep(21)
h_orders = register_and_login("anomaly_orders@test.co",    "Orders1!test", "Orders",  "User")
time.sleep(21)
h_cart   = register_and_login("anomaly_cart@test.co",      "Cart1!test",   "Cart",    "User")
print("All users ready.\n")


# 1. UNIQUE PRODUCT SCRAPING
#    Rule: > 20 unique product IDs viewed in 10 min → 429
print("=" * 55)
print("  SCRAPING — unique products > 20")
print("=" * 55)

if h_scrape:
    blocked_at = None
    for pid in range(1, 26):
        r = requests.get(f"{BASE}/products/{pid}", headers=h_scrape)
        if r.status_code == 429:
            blocked_at = pid
            break

    check(f"blocked at product #{blocked_at} (expected ≤ 21)", r, 429, "unusual")

    r2 = requests.get(f"{BASE}/products/99", headers=h_scrape)
    check("subsequent requests remain blocked → 429", r2, 429)
else:
    print("  [SKIP] user unavailable")



# 2. SEQUENTIAL PAGE SCRAPING
#    Rule: 5 consecutive ascending pages → 429 on 5th

print("\n" + "=" * 55)
print("  SCRAPING — sequential pages 1 → 5")
print("=" * 55)

if h_pages:
    statuses = {}
    for page in range(1, 6):
        r = requests.get(f"{BASE}/products/?page={page}", headers=h_pages)
        statuses[page] = r.status_code

    print(f"  Page statuses: {statuses}")

    pages_ok = all(statuses[p] != 429 for p in range(1, 5))
    check("pages 1–4 allowed",
          type("R", (), {"status_code": 200 if pages_ok else 429, "text": ""})(), 200)
    check("page 5 triggers sequential block → 429",
          type("R", (), {"status_code": statuses[5], "text": ""})(), 429)
else:
    print("  [SKIP] user unavailable")


# 3. ORDER FREQUENCY
#    Rule: > 5 order attempts per hour → 429 on 6th

print("\n" + "=" * 55)
print("  ORDER ANOMALY — frequency > 5/hr")
print("=" * 55)

if h_orders:
    order_payload = {
        "items": [{"product_id": 1, "size": "M", "color": "Black", "quantity": 1}],
        "payment": {"card_number": "4111111111111111", "expiry": "12/28", "cvv": "123"}
    }

    statuses = []
    for _ in range(6):
        r = requests.post(f"{BASE}/orders/", headers=h_orders, json=order_payload)
        statuses.append(r.status_code)

    print(f"  Order attempt statuses: {statuses}")

    not_frequency_blocked = all(s != 429 for s in statuses[:5])
    check("attempts 1–5 not blocked by frequency (may fail for other reasons)",
          type("R", (), {"status_code": 200 if not_frequency_blocked else 429, "text": ""})(), 200)
    check("attempt 6 → 429 frequency limit",
          type("R", (), {"status_code": statuses[5], "text": ""})(), 429)
else:
    print("  [SKIP] user unavailable")


# 4. CART SIZE CAP
#    Rule: > 10 items in one order → 422 (schema)

print("\n" + "=" * 55)
print("  ORDER ANOMALY — cart size cap > 10")
print("=" * 55)

if h_cart:
    item    = {"product_id": 1, "size": "M", "color": "Black", "quantity": 1}
    payment = {"card_number": "4111111111111111", "expiry": "12/28", "cvv": "123"}

    r11 = requests.post(f"{BASE}/orders/", headers=h_cart,
                        json={"items": [item] * 11, "payment": payment})
    check("11 items → 422 (exceeds schema cap of 10)", r11, 422)

    r10 = requests.post(f"{BASE}/orders/", headers=h_cart,
                        json={"items": [item] * 10, "payment": payment})
    check("10 items → passes schema (not 422)",
          type("R", (), {"status_code": 200 if r10.status_code != 422 else 422, "text": r10.text})(), 200)
    print(f"  (10-item actual status: {r10.status_code})")
else:
    print("  [SKIP] user unavailable")



# 5. PER-CUSTOMER ITEM LIMIT
#    Rule: quantity > product.per_customer_limit → 409

print("\n" + "=" * 55)
print("  ORDER ANOMALY — per-customer item limit")
print("=" * 55)

if h_cart:
    products_resp = requests.get(f"{BASE}/products/", headers=h_cart)
    products = products_resp.json() if products_resp.status_code == 200 else []

    if products:
        p     = products[0]
        pid   = p["id"]
        size  = p["sizes"][0]
        color = p["colors"][0]
        limit = p["per_customer_limit"]
        print(f"  Product #{pid}  limit={limit}  size={size}  color={color}\n")

        payment = {"card_number": "4111111111111111", "expiry": "12/28", "cvv": "123"}

        r_over = requests.post(f"{BASE}/orders/", headers=h_cart, json={
            "items": [{"product_id": pid, "size": size, "color": color, "quantity": limit + 1}],
            "payment": payment,
        })
        check(f"ordering {limit + 1} units (limit={limit}) → 409", r_over, 409, "limit")

        r_at = requests.post(f"{BASE}/orders/", headers=h_cart, json={
            "items": [{"product_id": pid, "size": size, "color": color, "quantity": limit}],
            "payment": payment,
        })
        check(f"ordering exactly {limit} units → passes limit check (not 409)",
              type("R", (), {"status_code": 200 if r_at.status_code != 409 else 409, "text": r_at.text})(), 200)
        print(f"  (actual status: {r_at.status_code})")
    else:
        print("  [SKIP] no products found")
else:
    print("  [SKIP] user unavailable")


# SUMMARY

total = PASS_COUNT + FAIL_COUNT
print(f"\n{'=' * 55}")
print(f"  {PASS_COUNT}/{total} passed   {FAIL_COUNT} failed")
print(f"{'=' * 55}\n")
