"""
Runs credential_stuffing, scraping_attack, and burst_traffic once each
and validates the returned data matches expected attack behavior.

WARNING: credential_stuffing sleeps 0.1–1.5s per attempt (30–90 attempts).
         Expect this test to take 1–3 minutes total.
"""

import sys
import time
import requests

sys.path.insert(0, "loadTesting")
sys.path.insert(1, ".")

from loadTesting.config import BASE_URL
import loadTesting.simulation as sim


# 1. Register 5 test users so scraping/burst can pick from a real pool 
SEED_USERS = [
    {"email": "testuser1@cultura.co", "password": "TestPass1!", "first_name": "Alice",   "last_name": "Ray"},
    {"email": "testuser2@cultura.co", "password": "TestPass2!", "first_name": "Brandon", "last_name": "Cruz"},
    {"email": "testuser3@cultura.co", "password": "TestPass3!", "first_name": "Carmen",  "last_name": "Diaz"},
    {"email": "testuser4@cultura.co", "password": "TestPass4!", "first_name": "Derek",   "last_name": "Moss"},
    {"email": "testuser5@cultura.co", "password": "TestPass5!", "first_name": "Elena",   "last_name": "Park"},
]

def seed_users():
    for i, payload in enumerate(SEED_USERS):
        while True:
            r = requests.post(f"{BASE_URL}/auth/register", json=payload)
            if r.status_code == 429:
                print(f"[SEED] Rate limited — waiting 61s before retrying {payload['email']}...")
                time.sleep(61)
                continue
            # 201 = created, 409 = already exists — both are fine
            if r.status_code not in (201, 409):
                print(f"[SEED] Unexpected status {r.status_code} for {payload['email']}: {r.json()}")
                sys.exit(1)
            break

        uid = 9000 + i
        sim.users[uid] = {
            "user_id": uid,
            "email": payload["email"],
            "password": payload["password"],
            "first_name": payload["first_name"],
            "last_name": payload["last_name"],
            "card": sim.generate_card(),
        }
        print(f"[SEED] ({i+1}/5) {payload['email']}  →  user_id={uid}")

    print(f"\n[SEED] {len(sim.users)} users in pool\n")


#  Validation helpers
REQUIRED_KEYS = {
    "user_id", "requests", "duration", "requests_per_second",
    "failed_logins", "login_attempt_ratio", "order_count",
    "browse_to_order_ratio", "cart_size", "unique_products_viewed",
    "product_diversity", "max_quantity_per_item", "label",
}

def validate(name, result, checks):
    print(f"{'='*50}")
    print(f"  {name}")
    print(f"{'='*50}")

    missing = REQUIRED_KEYS - result.keys()
    if missing:
        print(f"  [FAIL] Missing keys: {missing}")
    else:
        print(f"  [PASS] All required keys present")

    for description, ok in checks:
        status = "[PASS]" if ok else "[FAIL]"
        print(f"  {status} {description}")

    print(f"\n  Raw result:")
    for k, v in result.items():
        print(f"    {k}: {v}")
    print()


# 3. Run each attack 
seed_users()

# credential_stuffing 
print("Running credential_stuffing()  (this may take 1–2 min)...")
cs = sim.credential_stuffing()
validate("credential_stuffing", cs, [
    ("user_id == -1",                       cs["user_id"] == -1),
    ("label == 1 (attack)",                 cs["label"] == 1),
    ("made >= 30 requests",                 cs["requests"] >= 30),
    ("has failed_logins > 0",              cs["failed_logins"] > 0),
    ("login_attempt_ratio > 0",            cs["login_attempt_ratio"] > 0),
    ("cart_size == 0",                      cs["cart_size"] == 0),
    ("max_quantity_per_item == 0",          cs["max_quantity_per_item"] == 0),
])

# scraping_attack 
print("Waiting 61s for login rate limit to reset after credential_stuffing...")
time.sleep(61)
print("Running scraping_attack()  (this may take ~1 min)...")
sa = sim.scraping_attack()
validate("scraping_attack", sa, [
    ("user_id == -2",                       sa["user_id"] == -2),
    ("label == 1 (attack)",                 sa["label"] == 1),
    ("made >= 9 requests (pages scraped)",  sa["requests"] >= 9),
    ("failed_logins == 0",                  sa["failed_logins"] == 0),
    ("login_attempt_ratio == 0",            sa["login_attempt_ratio"] == 0),
    ("cart_size == 0",                      sa["cart_size"] == 0),
    ("unique_products_viewed >= 0",         sa["unique_products_viewed"] >= 0),
])

#burst_traffic 
print("Running burst_traffic()  (this may take ~1 min)...")
bt = sim.burst_traffic()
validate("burst_traffic", bt, [
    ("user_id == -3",                       bt["user_id"] == -3),
    ("label == 1 (attack)",                 bt["label"] == 1),
    ("made >= 30 requests (2 bursts x 15)", bt["requests"] >= 30),
    ("failed_logins == 0",                  bt["failed_logins"] == 0),
    ("login_attempt_ratio == 0",            bt["login_attempt_ratio"] == 0),
    ("requests_per_second > 1",             bt["requests_per_second"] > 1),
    ("cart_size == 0",                      bt["cart_size"] == 0),
])
