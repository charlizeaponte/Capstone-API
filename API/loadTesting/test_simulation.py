import random
import pandas as pd
from concurrent.futures import ThreadPoolExecutor, as_completed

from simulation import (
    normal_user, credential_stuffing, scraping_attack, burst_traffic,
    run_normal_user, run_attacker, ATTACK_TYPES,
    users, registered_users
)

# small fixed params so this finishes in ~1-2 minutes
NUM_NORMAL   = 5
NUM_ATTACKERS = 3
SESSIONS     = 3

# ------------------------
# MINI RUN
# ------------------------
data = []

print("Running test simulation (small scale)...")
print(f"  {NUM_NORMAL} normal users | {NUM_ATTACKERS} attackers | {SESSIONS} sessions each\n")

futures = []
with ThreadPoolExecutor(max_workers=NUM_NORMAL + NUM_ATTACKERS) as executor:

    for i in range(NUM_NORMAL):
        speed = random.choices(["slow", "fast", "borderline"], weights=[30, 55, 15])[0]
        futures.append(executor.submit(run_normal_user, i, speed, SESSIONS))

    for _ in range(NUM_ATTACKERS):
        speed = random.choice(["fast", "slow"])
        futures.append(executor.submit(run_attacker, speed, SESSIONS))

    for future in as_completed(futures):
        data.extend(future.result())

print(f"Total rows collected: {len(data)}\n")

# ------------------------
# SAVE TEST CSV
# ------------------------
df = pd.DataFrame(data)
df = df.fillna(0)
df.to_csv("test_api_traffic_full.csv", index=False)
df.drop(columns=["user_id"]).to_csv("test_api_traffic_model.csv", index=False)

# ------------------------
# VALIDATION SUMMARY
# ------------------------
normal = df[df["label"] == 0]
attack = df[df["label"] == 1]

print("========== VALIDATION SUMMARY ==========")

# label distribution
print(f"\n[Label Distribution]")
print(f"  Normal users (label=0) : {len(normal)} rows ({100*len(normal)/len(df):.1f}%)")
print(f"  Attackers   (label=1)  : {len(attack)} rows ({100*len(attack)/len(df):.1f}%)")

# failed logins — normal users should be 0-2, attackers much higher
print(f"\n[Failed Logins]")
print(f"  Normal    — min: {normal['failed_logins'].min():.0f}  max: {normal['failed_logins'].max():.0f}  mean: {normal['failed_logins'].mean():.2f}")
print(f"  Attackers — min: {attack['failed_logins'].min():.0f}  max: {attack['failed_logins'].max():.0f}  mean: {attack['failed_logins'].mean():.2f}")

# login_attempt_ratio — attackers should be much higher
print(f"\n[Login Attempt Ratio]")
print(f"  Normal    — mean: {normal['login_attempt_ratio'].mean():.3f}  max: {normal['login_attempt_ratio'].max():.3f}")
print(f"  Attackers — mean: {attack['login_attempt_ratio'].mean():.3f}  max: {attack['login_attempt_ratio'].max():.3f}")

# product_diversity — scrapers near 1.0, normal users lower
print(f"\n[Product Diversity]")
print(f"  Normal    — mean: {normal['product_diversity'].mean():.3f}  max: {normal['product_diversity'].max():.3f}")
print(f"  Attackers — mean: {attack['product_diversity'].mean():.3f}  max: {attack['product_diversity'].max():.3f}")

# requests per second — attackers should be higher
print(f"\n[Requests Per Second]")
print(f"  Normal    — mean: {normal['requests_per_second'].mean():.3f}  max: {normal['requests_per_second'].max():.3f}")
print(f"  Attackers — mean: {attack['requests_per_second'].mean():.3f}  max: {attack['requests_per_second'].max():.3f}")

# data quality — nulls and fully-zero rows
print(f"\n[Data Quality]")
null_counts = df.isnull().sum()
nulls = null_counts[null_counts > 0]
if nulls.empty:
    print("  No nulls found")
else:
    print(f"  Nulls found:\n{nulls}")

zero_rows = df[(df["requests"] == 0) & (df["duration"] == 0)]
if zero_rows.empty:
    print("  No fully-zero rows found")
else:
    print(f"  WARNING: {len(zero_rows)} fully-zero rows (empty_row fallbacks) detected")

print("\n=========================================")
print("\nTest CSVs saved:")
print("  test_api_traffic_full.csv")
print("  test_api_traffic_model.csv")
