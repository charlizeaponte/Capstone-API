import requests

BASE = "http://localhost:8001/v2/auth"


def hit(label: str, url: str, body: dict, expected_limit: int):
    print(f"\n{'='*40}")
    print(f"Testing {label}  (limit: {expected_limit}/min)")
    print(f"{'='*40}")
    for i in range(1, expected_limit + 2):
        resp = requests.post(url, json=body)
        status = resp.status_code
        flag = "BLOCKED 429" if status == 429 else "ok"
        print(f"  Request {i}: {status}  {flag}")
        if status == 429:
            print(f"  Body: {resp.json()}")
            break


hit(
    label="/register",
    url=f"{BASE}/register",
    body={"email": "ratelimituser@test.com", "password": "Test123!", "first_name": "Rate", "last_name": "Limit"},
    expected_limit=3,
)

hit(
    label="/login",
    url=f"{BASE}/login",
    body={"email": "admin1@cultura.co", "password": "Admin123!"},
    expected_limit=5,
)
