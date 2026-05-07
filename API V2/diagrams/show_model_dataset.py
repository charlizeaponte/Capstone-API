"""
Renders a sample of api_traffic_model.csv as a styled table image.
Run from machineLearning/:  python show_model_dataset.py
"""

import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import os

CSV_PATH = "../loadTesting/api_traffic_model.csv"

if not os.path.exists(CSV_PATH):
    print(f"[ERROR] {CSV_PATH} not found — run the simulation first.")
    exit()

COLS = [
    "requests", "duration", "requests_per_second",
    "failed_logins", "login_attempt_ratio",
    "order_count", "browse_to_order_ratio",
    "cart_size", "unique_products_viewed", "product_diversity",
    "max_quantity_per_item", "blocked_requests", "error_rate", "label"
]

df = pd.read_csv(CSV_PATH)[COLS].fillna(0)

# ── Select 5 diverse rows from actual data ────────────────────────
normal   = df[df["label"] == 0]
attack   = df[df["label"] == 1]

stuffing = attack[attack["failed_logins"] > 3]
scraping = attack[(attack["unique_products_viewed"] > 5) & (attack["failed_logins"] == 0)]
blocked  = attack[attack["blocked_requests"] > 0]

rows = []
if len(normal)   >= 2: rows.append(normal.iloc[0]);  rows.append(normal.iloc[1])
elif len(normal) == 1: rows.append(normal.iloc[0])

if len(stuffing) >= 1: rows.append(stuffing.iloc[0])
elif len(attack) >= 1: rows.append(attack.iloc[0])

if len(scraping) >= 1: rows.append(scraping.iloc[0])
elif len(attack) >= 2: rows.append(attack.iloc[1])

if len(blocked)  >= 1: rows.append(blocked.iloc[0])
elif len(attack) >= 3: rows.append(attack.iloc[2])

sample = pd.DataFrame(rows[:5]).reset_index(drop=True)

# ── Round floats for readability ──────────────────────────────────
for col in ["duration", "requests_per_second", "login_attempt_ratio",
            "browse_to_order_ratio", "product_diversity", "error_rate"]:
    if col in sample.columns:
        sample[col] = sample[col].round(3)

# ── Short column headers ──────────────────────────────────────────
short = {
    "requests":              "Requests",
    "duration":              "Duration",
    "requests_per_second":   "Req/s",
    "failed_logins":         "Failed\nLogins",
    "login_attempt_ratio":   "Login\nRatio",
    "order_count":           "Orders",
    "browse_to_order_ratio": "Browse/\nOrder",
    "cart_size":             "Cart\nSize",
    "unique_products_viewed":"Unique\nProds",
    "product_diversity":     "Prod\nDiversity",
    "max_quantity_per_item": "Max\nQty",
    "blocked_requests":      "Blocked\nReqs",
    "error_rate":            "Error\nRate",
    "label":                 "Label",
}
sample = sample.rename(columns=short)

# ── Render table ──────────────────────────────────────────────────
fig, ax = plt.subplots(figsize=(20, 3.2))
ax.axis("off")
fig.patch.set_facecolor("white")

ax.text(0.5, 1.01,
        "Sample Rows from api_traffic_model.csv  (training features — no user_id, no caught_by_traditional)",
        ha="center", va="bottom", fontsize=11, fontweight="bold",
        color="#1a1a2e", transform=ax.transAxes)

col_labels = list(sample.columns)
cell_data  = [[str(v) for v in row] for row in sample.values.tolist()]

table = ax.table(
    cellText=cell_data,
    colLabels=col_labels,
    loc="center",
    cellLoc="center",
)
table.auto_set_font_size(False)
table.set_fontsize(8.5)
table.scale(1, 2.2)

# header style
for j in range(len(col_labels)):
    cell = table[0, j]
    cell.set_facecolor("#1a3a6b")
    cell.set_text_props(color="white", fontweight="bold")
    cell.set_edgecolor("#ffffff")
    cell.set_linewidth(1.5)

# row colours
for i, row_vals in enumerate(cell_data):
    is_atk = str(row_vals[-1]).strip() == "1"
    bg     = "#fff8f8" if is_atk else "#f4fff4"
    for j, col_name in enumerate(col_labels):
        cell = table[i + 1, j]
        cell.set_facecolor(bg)
        cell.set_edgecolor("#dddddd")

        # highlight blocked_requests and error_rate when non-zero
        if col_name in ("Blocked\nReqs", "Error\nRate"):
            try:
                if float(row_vals[j]) > 0:
                    cell.set_facecolor("#ffe0e0")
                    cell.set_text_props(color="#cc0000", fontweight="bold")
            except ValueError:
                pass

        # label column
        if col_name == "Label":
            cell.set_facecolor("#ffcccc" if is_atk else "#ccffcc")
            cell.set_text_props(
                color="#cc0000" if is_atk else "#1a7a1a",
                fontweight="bold"
            )

# ── Legend ────────────────────────────────────────────────────────
legend = [
    mpatches.Patch(facecolor="#f4fff4", edgecolor="#aaa", label="Label 0 — Normal User"),
    mpatches.Patch(facecolor="#fff8f8", edgecolor="#aaa", label="Label 1 — Attack"),
    mpatches.Patch(facecolor="#ffe0e0", edgecolor="#aaa", label="Non-zero blocked_requests / error_rate  (V2 protection features)"),
]
ax.legend(handles=legend, loc="lower center", bbox_to_anchor=(0.5, -0.28),
          ncol=3, fontsize=8.5, frameon=True)

plt.tight_layout()
plt.savefig("model_dataset_sample.png", dpi=180, bbox_inches="tight", facecolor="white")
print("Saved: model_dataset_sample.png")
plt.show()
