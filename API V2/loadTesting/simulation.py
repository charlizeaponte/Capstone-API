import requests
import time
import random
import pandas as pd
from collections import defaultdict, deque
from concurrent.futures import ThreadPoolExecutor, as_completed

from config import BASE_URL

# Slow users browse deliberately; fast users are impatient (false positive risk)
# Borderline users know exactly what they want — near-zero browsing, very fast, still legitimate
SPEED_DELAYS = {
    "slow":       (0.5, 2.0),
    "fast":       (0.05, 0.4),
    "borderline": (0.01, 0.1),
}

# Fast attacks are automated; slow attacks are evasive/human-paced
ATTACK_DELAYS = {
    "fast": (0.01, 0.1),
    "slow": (0.1, 0.6),
}

NUM_VERSIONS = 3

data = []

# ------------------------
# USER MEMORY + HISTORY
# ------------------------
users = {}
registered_users = set()
user_events = defaultdict(deque)
WINDOW_SECONDS = 600  # 10 minutes


# ------------------------
# REALISTIC NAME DATA
# ------------------------
FIRST_NAMES = [
    "Liam", "Noah", "Oliver", "Elijah", "James", "William", "Benjamin", "Lucas",
    "Henry", "Alexander", "Mason", "Michael", "Ethan", "Daniel", "Jacob", "Logan",
    "Jackson", "Levi", "Sebastian", "Mateo", "Jack", "Owen", "Theodore", "Aiden",
    "Samuel", "Joseph", "John", "David", "Wyatt", "Matthew", "Luke", "Asher",
    "Carter", "Julian", "Grayson", "Leo", "Gabriel", "Isaac", "Lincoln"
]

LAST_NAMES = [
    "Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller",
    "Davis", "Rodriguez", "Martinez", "Hernandez", "Lopez", "Gonzalez",
    "Wilson", "Anderson", "Thomas", "Taylor", "Moore", "Jackson", "Martin",
    "Lee", "Perez", "Thompson", "White", "Harris", "Clark", "Lewis",
    "Robinson", "Walker", "Young", "Allen", "King", "Wright", "Scott",
    "Torres", "Nguyen", "Hill", "Flores"
]

DOMAINS = ["gmail.com", "outlook.com", "yahoo.com", "icloud.com"]


# ------------------------
# CARD GENERATION
# ------------------------
def generate_card():
    return {
        "card_number": "4" + "".join(str(random.randint(0, 9)) for _ in range(15)),
        "expiry": f"{random.randint(1, 12):02d}/{random.randint(26, 30)}",
        "cvv": str(random.randint(100, 999))
    }


# ------------------------
# USER CREATION (REALISTIC + STORES CARD)
# ------------------------
def create_user(user_id):
    first_name = random.choice(FIRST_NAMES)
    last_name = random.choice(LAST_NAMES)

    pattern = random.choice([
        "{first}.{last}",
        "{first}{last}",
        "{first}_{last}",
        "{first}{rand}"
    ])

    email_local = pattern.format(
        first=first_name.lower(),
        last=last_name.lower(),
        rand=random.randint(10, 999)
    )

    email = f"{email_local}@{random.choice(DOMAINS)}"

    user = {
        "user_id": user_id,
        "email": email,
        "password": f"Pass{user_id}!123",
        "first_name": first_name,
        "last_name": last_name,
        "card": generate_card()
    }

    print(f"[USER CREATED] {user}")  

    return user


def get_user(user_id):
    if user_id not in users:
        users[user_id] = create_user(user_id)
    return users[user_id]



# EVENT LOGGING

def log_event(user_id, event_type):
    now = time.time()
    user_events[user_id].append((now, event_type))

    while user_events[user_id] and now - user_events[user_id][0][0] > WINDOW_SECONDS:
        user_events[user_id].popleft()
        
# standard row template for data 
def empty_row(user_id, label):
    return {
        "user_id": user_id,
        "requests": 0,
        "duration": 0,
        "requests_per_second": 0,
        "failed_logins": 0,
        "login_attempt_ratio": 0,
        "order_count": 0,
        "browse_to_order_ratio": 0,
        "cart_size": 0,
        "unique_products_viewed": 0,
        "product_diversity": 0,
        "max_quantity_per_item": 0,
        "blocked_requests": 0,
        "error_rate": 0,
        "caught_by_traditional": 0,
        "label": label
    }

# NORMAL USER

def normal_user(user_id, speed="fast", fake_ip=None):
    session = requests.Session()
    if fake_ip:
        session.headers.update({"X-Forwarded-For": fake_ip})
    start = time.time()

    user = get_user(user_id)

    email = user["email"]
    password = user["password"]

    delay_range = SPEED_DELAYS[speed]

    request_count    = 0
    failed_requests  = 0
    blocked_requests = 0
    failed_logins    = 0
    login_attempts   = 0
    order_count      = 0
    view_count       = 0

    products_viewed = set()
    max_quantity_per_item = 0

    # ------------------------
    # REGISTER (first session only)
    # ------------------------
    if user_id not in registered_users:
        session.post(f"{BASE_URL}/auth/register", json={
            "email": email,
            "password": password,
            "first_name": user["first_name"],
            "last_name": user["last_name"]
        })
        registered_users.add(user_id)
        request_count += 1
        log_event(user_id, "register")
        time.sleep(random.uniform(*delay_range))

    # FAILED LOGIN ATTEMPTS (realistic noise — 70% none, 20% one, 10% two)
    num_bad = random.choices([0, 1, 2], weights=[70, 20, 10])[0]
    for _ in range(num_bad):
        session.post(f"{BASE_URL}/auth/login", json={
            "email": email,
            "password": "wrong" + str(random.randint(1, 999))
        })
        failed_logins += 1
        login_attempts += 1
        request_count += 1
        time.sleep(random.uniform(*delay_range))

    login_attempts += 1

    # ------------------------
    # LOGIN
    # ------------------------
    res = session.post(f"{BASE_URL}/auth/login", json={
        "email": email,
        "password": password
    })
    request_count += 1
    log_event(user_id, "login")

    if res.status_code != 200:
        failed_logins += 1
        return None

    token = res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    
    # FETCH PRODUCTS
    
    res = session.get(f"{BASE_URL}/products/?limit=100", headers=headers)
    request_count += 1

    try:
        products = res.json()
    except:
        return None

    if isinstance(products, dict):
        products = products.get("items") or products.get("data") or []

    if not isinstance(products, list) or len(products) == 0:
        return None

    # ------------------------
    # INITIAL PRODUCT VIEW
    # ------------------------
    product = random.choice(products)
    product_id = product["id"]

    r = session.get(f"{BASE_URL}/products/{product_id}", headers=headers)
    request_count += 1
    if r.status_code in (429, 403):
        blocked_requests += 1
        failed_requests  += 1
        return None   # normal user stops when blocked
    view_count += 1
    products_viewed.add(product_id)
    log_event(user_id, "view")

   
    # PICK RANDOM CART
    # borderline users know what they want — small cart, no browsing
    if speed == "borderline":
        cart_size = random.randint(1, 2)
    else:
        persona = random.random()
        if persona < 0.70:
            cart_size = random.randint(1, 3)    # casual browser     (~15% of catalog)
        elif persona < 0.95:
            cart_size = random.randint(4, 8)    # dedicated fan      (~20–40% of catalog)
        else:
            cart_size = random.randint(10, 16)  # bulk buyer/outlier (~50–80% of catalog)

    selected_products = random.sample(products, k=min(cart_size, len(products)))

    items = []

    for product in selected_products:
        qty = random.randint(1, product["per_customer_limit"])

        items.append({
            "product_id": product["id"],
            "size": random.choice(product["sizes"]),
            "color": random.choice(product["colors"]),
            "quantity": qty
        })

        products_viewed.add(product["id"])
        max_quantity_per_item = max(max_quantity_per_item, qty)

    # BROWSING BEFORE ORDER
    # borderline users skip browsing — go straight to checkout
    if speed != "borderline":
        for p in selected_products:
            r = session.get(f"{BASE_URL}/products/{p['id']}", headers=headers)
            request_count += 1
            if r.status_code in (429, 403):
                blocked_requests += 1
                failed_requests  += 1
                break   # normal user stops browsing when blocked
            else:
                view_count += 1
            time.sleep(random.uniform(*delay_range))

    
    # PLACE ORDER

    order_count += 1

    r = session.post(
        f"{BASE_URL}/orders/",
        json={"items": items, "payment": user["card"]},
        headers=headers
    )
    request_count += 1
    if r.status_code in (429, 403):
        blocked_requests += 1
        failed_requests  += 1
    elif r.status_code >= 400:
        failed_requests  += 1
    else:
        log_event(user_id, "order")

   
    # FEATURES (FOR ML MODEL)
    
    duration = time.time() - start
    requests_per_second = request_count / duration if duration > 0 else 0

    login_attempt_ratio = failed_logins / login_attempts if login_attempts > 0 else 0
    browse_to_order_ratio = view_count / order_count if order_count > 0 else 0

    unique_products_viewed = len(products_viewed)
    product_diversity = unique_products_viewed / len(products) if len(products) > 0 else 0

    
    # RETURN FEATURES
    
    return {
        "user_id": user_id,

        # quantity features
        "requests": request_count,
        "duration": duration,
        "requests_per_second": requests_per_second,

        # behavior features
        "failed_logins": failed_logins,
        "login_attempt_ratio": login_attempt_ratio,
        "order_count": order_count,
        "browse_to_order_ratio": browse_to_order_ratio,

        # shopping behavior
        "cart_size": len(items),
        "unique_products_viewed": unique_products_viewed,
        "product_diversity": product_diversity,
        "max_quantity_per_item": max_quantity_per_item,

        # protection impact features
        "blocked_requests": blocked_requests,
        "error_rate": failed_requests / request_count if request_count else 0,
        "caught_by_traditional": 1 if blocked_requests > 0 else 0,

        "label": 0
    }


# ATTACKS 
def credential_stuffing(speed="fast", fake_ip=None):
    start = time.time()
    request_count    = 0
    failed_requests  = 0
    blocked_requests = 0
    failed_logins    = 0
    success_logins   = 0
    ip_header        = {"X-Forwarded-For": fake_ip} if fake_ip else {}

    PASSWORD_POOL = [ "123456", "password", "123456789", "admin", "admin123", "qwerty", "letmein", "welcome", "iloveyou", "123123", "pass123", "test123", "password1", "abc123", "football", "monkey", "login", "dragon", "sunshine", "princess", "qwerty123", "trustno1", "welcome123", "master", "hello123", "freedom", "whatever", "superman", "batman", "charlie", "donald", "pokemon", "zaq12wsx", "1q2w3e4r", "admin@123", "root", "toor", "guest", "changeme", "default", "secret", "password123", "123qwe", "qwe123", "passw0rd"]

    attempts = random.randint(10, 30)

    for i in range(attempts):

        if users and random.random() < 0.4:
            user = random.choice(list(users.values()))
            email = user["email"]
            password = random.choice(PASSWORD_POOL + [user["password"]])
        else:
            email = f"user{i}@{random.choice(DOMAINS)}"
            password = random.choice(PASSWORD_POOL)

        res = requests.post(f"{BASE_URL}/auth/login",
            json={"email": email, "password": password},
            headers=ip_header,
        )

        request_count += 1

        if res.status_code == 200:
            success_logins += 1
        elif res.status_code in (429, 403):
            blocked_requests += 1
            failed_requests  += 1
            failed_logins    += 1
            time.sleep(random.uniform(1, 5))   # attacker adapts — waits then retries
            continue
        else:
            failed_logins   += 1
            failed_requests += 1

        time.sleep(random.uniform(*ATTACK_DELAYS[speed]))

    duration = time.time() - start

    login_attempt_ratio = failed_logins / request_count if request_count else 0
    order_count = random.choice([0, 0, 0, 1])

    return {
        "user_id": -1,
        "requests": request_count,
        "duration": duration,
        "requests_per_second": request_count / duration if duration > 0 else 0,
        "failed_logins": failed_logins,
        "login_attempt_ratio": login_attempt_ratio,
        "order_count": order_count,
        "browse_to_order_ratio": random.uniform(0, 2),
        "cart_size": random.choice([0, 0, 1]),
        "unique_products_viewed": random.randint(0, 3),
        "product_diversity": 0,
        "max_quantity_per_item": random.choice([0, 1, 2]),
        "blocked_requests": blocked_requests,
        "error_rate": failed_requests / request_count if request_count else 0,
        "caught_by_traditional": 1 if blocked_requests > 0 else 0,
        "label": 1
    }


def scraping_attack(speed="fast", fake_ip=None):
    session = requests.Session()
    if fake_ip:
        session.headers.update({"X-Forwarded-For": fake_ip})
    start = time.time()

    if not users:
        return empty_row(-2, 1)

    user = random.choice(list(users.values()))

    login = session.post(f"{BASE_URL}/auth/login", json={
        "email": user["email"],
        "password": user["password"]
    })

    if login.status_code != 200:
        return empty_row(-2, 1)

    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    request_count    = 0
    failed_requests  = 0
    blocked_requests = 0
    products_viewed  = set()

    pages = list(range(1, random.randint(10, 25)))
    random.shuffle(pages)

    for page in pages:
        res = session.get(
            f"{BASE_URL}/products/?page={page}&limit={random.choice([10,20,50])}",
            headers=headers
        )

        request_count += 1

        if res.status_code in (429, 403):
            blocked_requests += 1
            failed_requests  += 1
            time.sleep(random.uniform(1, 5))   # attacker adapts
            continue

        try:
            result = res.json()
            products = result if isinstance(result, list) else (result.get("items") or result.get("data") or [])
        except:
            products = []

        for p in products:
            if "id" in p:
                products_viewed.add(p["id"])

        time.sleep(random.uniform(*ATTACK_DELAYS[speed]))

    duration = time.time() - start

    return {
        "user_id": -2,
        "requests": request_count,
        "duration": duration,
        "requests_per_second": request_count / duration if duration > 0 else 0,
        "failed_logins": 0,
        "login_attempt_ratio": 0,
        "order_count": random.choice([0, 0, 1]),
        "browse_to_order_ratio": random.uniform(0, 1),
        "cart_size": random.choice([0, 0, 1]),
        "unique_products_viewed": len(products_viewed),
        "product_diversity": random.uniform(0, 2),
        "max_quantity_per_item": random.choice([0, 1, 2]),
        "blocked_requests": blocked_requests,
        "error_rate": failed_requests / request_count if request_count else 0,
        "caught_by_traditional": 1 if blocked_requests > 0 else 0,
        "label": 1
    }

def burst_traffic(speed="fast", fake_ip=None):
    session = requests.Session()
    if fake_ip:
        session.headers.update({"X-Forwarded-For": fake_ip})
    start = time.time()

    if not users:
        return empty_row(-3, 1)

    user = random.choice(list(users.values()))

    login = session.post(f"{BASE_URL}/auth/login", json={
        "email": user["email"],
        "password": user["password"]
    })

    if login.status_code != 200:
        return empty_row(-3, 1)

    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    request_count    = 0
    failed_requests  = 0
    blocked_requests = 0
    products_viewed  = set()

    bursts = random.randint(2, 6)

    for _ in range(bursts):
        for _ in range(random.randint(15, 70)):
            endpoint = random.choice([
                "/products/",
                f"/products/{random.randint(1,10)}",
                "/products/?limit=10"
            ])

            res = session.get(f"{BASE_URL}{endpoint}", headers=headers)
            request_count += 1

            if res.status_code in (429, 403):
                blocked_requests += 1
                failed_requests  += 1
                time.sleep(random.uniform(1, 5))   # attacker adapts
                continue                            # skip normal delay
            elif res.status_code == 200:
                products_viewed.add(endpoint)

            time.sleep(random.uniform(*ATTACK_DELAYS[speed]))

        time.sleep(random.uniform(0.5, 4))

    duration = time.time() - start

    return {
        "user_id": -3,
        "requests": request_count,
        "duration": duration,
        "requests_per_second": request_count / duration if duration > 0 else 0,
        "failed_logins": 0,
        "login_attempt_ratio": 0,
        "order_count": random.choice([0, 0, 1]),
        "browse_to_order_ratio": random.uniform(0, 1.5),
        "cart_size": random.choice([0, 0, 1]),
        "unique_products_viewed": len(products_viewed),
        "product_diversity": random.uniform(0, 3),
        "max_quantity_per_item": random.choice([0, 1, 2]),
        "blocked_requests": blocked_requests,
        "error_rate": failed_requests / request_count if request_count else 0,
        "caught_by_traditional": 1 if blocked_requests > 0 else 0,
        "label": 1
    }
# ------------------------
# THREAD WORKERS
# ------------------------
ATTACK_TYPES = [
    credential_stuffing,
    scraping_attack,
    burst_traffic
]

def run_normal_user(user_base, speed, sessions):
    results = []
    for session_num in range(sessions):
        # unique user_id per session — prevents product view counter accumulating
        uid     = user_base * 1000 + session_num
        fake_ip = f"10.1.{user_base % 256}.{session_num % 256}"
        try:
            r = normal_user(uid, speed=speed, fake_ip=fake_ip)
            if r:
                results.append(r)
        except Exception:
            pass
    return results

def run_attacker(attacker_id, speed, sessions):
    # persistent fake IP per attacker — login rate limit correctly tracks them across sessions
    fake_ip = f"10.2.{attacker_id % 256}.1"
    results = []
    for _ in range(sessions):
        try:
            r = random.choice(ATTACK_TYPES)(speed=speed, fake_ip=fake_ip)
            if r:
                results.append(r)
        except Exception:
            pass
    return results

if __name__ == "__main__":
    # ------------------------
    # RUN SIMULATION
    # ------------------------
    data = []

    print("Running hybrid randomized simulation...")

    for version in range(1, NUM_VERSIONS + 1):
        num_normal    = random.randint(30, 50)
        num_attackers = random.randint(10, 20)
        sessions      = random.randint(15, 30)

        print(f"\n=== Version {version} | normal={num_normal}  attackers={num_attackers}  sessions={sessions} ===")

        futures = []
        with ThreadPoolExecutor(max_workers=num_normal + num_attackers) as executor:

            # ~30% slow, ~55% fast, ~15% borderline (borderline = false positive risk)
            for i in range(num_normal):
                speed = random.choices(["slow", "fast", "borderline"], weights=[30, 55, 15])[0]
                futures.append(executor.submit(run_normal_user, i, speed, sessions))

            # 50/50 fast vs slow attackers
            for attacker_id in range(num_attackers):
                speed = random.choice(["fast", "slow"])
                futures.append(executor.submit(run_attacker, attacker_id, speed, sessions))

            for future in as_completed(futures):
                data.extend(future.result())

    print(f"\nTotal rows generated: {len(data)}")

    # ------------------------
    # SAVE DATA
    # ------------------------
    df = pd.DataFrame(data)
    df = df.fillna(0)

    # full data — everything including comparison columns
    df.to_csv("api_traffic_full.csv", index=False)

    # model data — strips user_id and caught_by_traditional
    # caught_by_traditional is a comparison column, not a training feature
    # (feeding "was blocked = attack" into the model would be cheating)
    model_cols = [c for c in df.columns if c not in ("user_id", "caught_by_traditional")]
    df[model_cols].to_csv("api_traffic_model.csv", index=False)

    print("Done.")
    print(f"  api_traffic_full.csv  — {len(df)} rows (with user_id)")
    print(f"  api_traffic_model.csv — {len(df)} rows (user_id dropped)")
    print(df.head())