"""
Tests input validation (422) and account lockout (5 fails → temp lock).

Register rate limit is 3/min — tests are grouped into batches of 3
with a 61s wait between each batch.

Total runtime: ~3 minutes
"""

import time
import requests

BASE  = "http://localhost:8001/v2"
REG   = f"{BASE}/auth/register"
LOGIN = f"{BASE}/auth/login"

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
        print(f"         {resp.text[:120]}")
    else:
        PASS_COUNT += 1


def wait(seconds, reason):
    print(f"\n  ⏳ waiting {seconds}s — {reason}")
    time.sleep(seconds)
    print()


# ── helpers ───────────────────────────────────────────────────────
VALID_REG = {
    "email": "valid@valtest.com",
    "password": "Valid1!pass",
    "first_name": "Jane",
    "last_name": "Doe",
}


# BATCH 1 — password rules  (3 requests)
print("\n" + "="*55)
print("  INPUT VALIDATION — /auth/register  (batch 1/3)")
print("="*55)

check("password too short (<8 chars)",
    requests.post(REG, json={**VALID_REG, "password": "Ab1!"}), 422)

check("password no uppercase",
    requests.post(REG, json={**VALID_REG, "password": "nouppercase1!"}), 422, "uppercase")

check("password no digit",
    requests.post(REG, json={**VALID_REG, "password": "NoDigitPass!"}), 422, "digit")

wait(61, "register rate limit (3/min) — resetting window")

# BATCH 2 — password + email  (3 requests)
print("="*55)
print("  INPUT VALIDATION — /auth/register  (batch 2/3)")
print("="*55)

check("password no special character",
    requests.post(REG, json={**VALID_REG, "password": "NoSpecial1pass"}), 422, "special")

check("invalid email format",
    requests.post(REG, json={**VALID_REG, "email": "notanemail"}), 422)

check("missing email field",
    requests.post(REG, json={"password": "Valid1!pass", "first_name": "Jane", "last_name": "Doe"}), 422)

wait(61, "register rate limit — resetting window")

# BATCH 3 — name validation + missing fields  (3 requests)
print("="*55)
print("  INPUT VALIDATION — /auth/register  (batch 3/3)")
print("="*55)

check("first_name blank string",
    requests.post(REG, json={**VALID_REG, "first_name": "   "}), 422)

check("first_name contains numbers",
    requests.post(REG, json={**VALID_REG, "first_name": "Jane123"}), 422)

check("missing password field",
    requests.post(REG, json={"email": "valid@valtest.com", "first_name": "Jane", "last_name": "Doe"}), 422)


# LOGIN validation  (no rate limit issue — separate endpoint)
print("\n" + "="*55)
print("  INPUT VALIDATION — /auth/login")
print("="*55)

check("empty password",
    requests.post(LOGIN, json={"email": "admin1@cultura.co", "password": ""}), 422)

check("invalid email format",
    requests.post(LOGIN, json={"email": "notanemail", "password": "somepassword"}), 422)

check("missing email field",
    requests.post(LOGIN, json={"password": "Valid1!pass"}), 422)


# ORDERS validation
print("\n" + "="*55)
print("  INPUT VALIDATION — /orders")
print("="*55)

tok = requests.post(LOGIN, json={"email": "admin1@cultura.co", "password": "Admin123!"})
if tok.status_code == 200:
    headers = {"Authorization": f"Bearer {tok.json()['access_token']}"}
    ORDERS  = f"{BASE}/orders/"
    payment = {"card_number": "4111111111111111", "expiry": "12/28", "cvv": "123"}

    check("quantity > 50",
        requests.post(ORDERS, headers=headers,
            json={"items": [{"product_id": 1, "size": "M", "color": "Black", "quantity": 51}], "payment": payment}),
        422)

    check("product_id = 0  (must be > 0)",
        requests.post(ORDERS, headers=headers,
            json={"items": [{"product_id": 0, "size": "M", "color": "Black", "quantity": 1}], "payment": payment}),
        422)

    check("product_id negative",
        requests.post(ORDERS, headers=headers,
            json={"items": [{"product_id": -5, "size": "M", "color": "Black", "quantity": 1}], "payment": payment}),
        422)

    check("empty items list",
        requests.post(ORDERS, headers=headers,
            json={"items": [], "payment": payment}),
        422)

    check("card number not 16 digits",
        requests.post(ORDERS, headers=headers,
            json={"items": [{"product_id": 1, "size": "M", "color": "Black", "quantity": 1}],
                  "payment": {**payment, "card_number": "1234"}}),
        422)
else:
    print(f"  [SKIP] admin login failed ({tok.status_code})")


# ACCOUNT LOCKOUT
print("\n" + "="*55)
print("  ACCOUNT LOCKOUT — 5 failed attempts → lock")
print("="*55)

lock_user = {"email": "lockout_v2@cultura.co", "password": "LockTest1!",
             "first_name": "Lock", "last_name": "Test"}

reg = requests.post(REG, json=lock_user)
if reg.status_code == 429:
    wait(61, "register rate limit before lockout user")
    reg = requests.post(REG, json=lock_user)

if reg.status_code not in (201, 409):
    print(f"  [SKIP] Could not register lockout user ({reg.status_code})")
else:
    print(f"  Lockout user ready  (HTTP {reg.status_code})\n")

    print("  Sending 5 wrong-password attempts...")
    for i in range(1, 6):
        r = requests.post(LOGIN, json={"email": lock_user["email"], "password": "WrongPass99!"})
        check(f"attempt {i}/5 → 401 invalid credentials", r, 401, "invalid")
        time.sleep(0.5)

    wait(61, "login rate limit — resetting window before lockout check")

    r = requests.post(LOGIN, json={"email": lock_user["email"], "password": lock_user["password"]})
    check("correct password after lockout → still 401 locked", r, 401, "locked")

    r = requests.post(LOGIN, json={"email": lock_user["email"], "password": "WrongPass99!"})
    check("wrong password after lockout  → still 401 locked", r, 401, "locked")


# SUMMARY
total = PASS_COUNT + FAIL_COUNT
print(f"\n{'='*55}")
print(f"  {PASS_COUNT}/{total} passed   {FAIL_COUNT} failed")
print(f"{'='*55}\n")
