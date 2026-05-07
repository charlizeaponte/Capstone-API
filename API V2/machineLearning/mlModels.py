import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier, IsolationForest
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import (
    classification_report, confusion_matrix, ConfusionMatrixDisplay,
    precision_recall_curve, precision_score, recall_score, f1_score
)
from xgboost import XGBClassifier

# ------------------------
# LOAD DATA
# ------------------------
df = pd.read_csv("../loadTesting/api_traffic_model.csv")
df = df.fillna(0)

# ------------------------
# FEATURES / LABEL
# ------------------------
X = df.drop(columns=["label"])
y = df["label"]

# ------------------------
# SPLIT FIRST (NO DATA LEAKAGE)
# ------------------------
X_train, X_test, y_train, y_test = train_test_split(
    X, y,
    test_size=0.2,
    random_state=42,
    stratify=y
)

# ------------------------
# SCALE — used for RF and XGBoost
# Isolation Forest is tree-based and does not need scaling
# ------------------------
scaler = StandardScaler()
X_train_scaled = scaler.fit_transform(X_train)
X_test_scaled  = scaler.transform(X_test)

# ======================================================
# MODEL 1: RANDOM FOREST
# ======================================================
rf = RandomForestClassifier(
    n_estimators=100,
    class_weight="balanced",
    random_state=42
)

rf.fit(X_train_scaled, y_train)
rf_preds = rf.predict(X_test_scaled)
rf_probs = rf.predict_proba(X_test_scaled)[:, 1]

print("\n==============================")
print("RANDOM FOREST RESULTS")
print("==============================")
print(classification_report(y_test, rf_preds, target_names=["Normal", "Attack"]))
print("Confusion Matrix:")
print(confusion_matrix(y_test, rf_preds))

# Confusion Matrix (RF)
ConfusionMatrixDisplay(
    confusion_matrix(y_test, rf_preds),
    display_labels=["Normal", "Attack"]
).plot()
plt.title("Random Forest — Confusion Matrix")
plt.savefig("rf_confusion_matrix.png")
plt.show()

# Feature Importance (sorted)
importances = rf.feature_importances_
sorted_idx  = np.argsort(importances)

plt.figure()
plt.barh(X.columns[sorted_idx], importances[sorted_idx])
plt.title("Random Forest — Feature Importance")
plt.tight_layout()
plt.savefig("rf_feature_importance.png")
plt.show()

# Precision / Recall vs Threshold (RF)
rf_prec, rf_rec, rf_thresh = precision_recall_curve(y_test, rf_probs)
rf_f1    = 2 * (rf_prec * rf_rec) / (rf_prec + rf_rec + 1e-9)
rf_best  = rf_thresh[np.argmax(rf_f1[:-1])]
rf_tuned = (rf_probs >= rf_best).astype(int)

print(f"\n[RF] Best threshold: {rf_best:.3f}")
print(classification_report(y_test, rf_tuned, target_names=["Normal", "Attack"]))

plt.figure()
plt.plot(rf_thresh, rf_prec[:-1], label="Precision")
plt.plot(rf_thresh, rf_rec[:-1],  label="Recall")
plt.axvline(rf_best, color="red", linestyle="--", label=f"Best ({rf_best:.2f})")
plt.xlabel("Threshold")
plt.title("Random Forest — Precision / Recall vs Threshold")
plt.legend()
plt.savefig("rf_precision_recall_threshold.png")
plt.show()

# ======================================================
# MODEL 2: ISOLATION FOREST (unsupervised — raw features, no scaling)
# ======================================================
iso = IsolationForest(
    contamination=0.3,
    random_state=42
)

iso.fit(X_train)
iso_preds = [1 if p == -1 else 0 for p in iso.predict(X_test)]

print("\n==============================")
print("ISOLATION FOREST RESULTS")
print("==============================")
print(classification_report(y_test, iso_preds, target_names=["Normal", "Attack"]))
print("Confusion Matrix:")
print(confusion_matrix(y_test, iso_preds))

# Confusion Matrix (ISO)
ConfusionMatrixDisplay(
    confusion_matrix(y_test, iso_preds),
    display_labels=["Normal", "Attack"]
).plot()
plt.title("Isolation Forest — Confusion Matrix")
plt.savefig("iso_confusion_matrix.png")
plt.show()

# ======================================================
# MODEL 3: XGBOOST
# ======================================================
xgb_model = XGBClassifier(
    n_estimators=100,
    learning_rate=0.1,
    max_depth=5,
    eval_metric="logloss",
    random_state=42
)

xgb_model.fit(X_train_scaled, y_train)
xgb_preds = xgb_model.predict(X_test_scaled)
xgb_probs = xgb_model.predict_proba(X_test_scaled)[:, 1]

print("\n==============================")
print("XGBOOST RESULTS")
print("==============================")
print(classification_report(y_test, xgb_preds, target_names=["Normal", "Attack"]))
print("Confusion Matrix:")
print(confusion_matrix(y_test, xgb_preds))

# Confusion Matrix (XGBoost)
ConfusionMatrixDisplay(
    confusion_matrix(y_test, xgb_preds),
    display_labels=["Normal", "Attack"]
).plot()
plt.title("XGBoost — Confusion Matrix")
plt.savefig("xgb_confusion_matrix.png")
plt.show()

# Feature Importance (XGBoost)
xgb_importances = xgb_model.feature_importances_
xgb_sorted_idx  = np.argsort(xgb_importances)

plt.figure(figsize=(8, 6))
plt.barh(X.columns[xgb_sorted_idx], xgb_importances[xgb_sorted_idx], color="steelblue")
plt.xlabel("Importance Score")
plt.title("XGBoost — Feature Importance")
plt.tight_layout()
plt.savefig("xgb_feature_importance.png")
plt.show()

# Precision / Recall vs Threshold (XGBoost)
xgb_prec, xgb_rec, xgb_thresh = precision_recall_curve(y_test, xgb_probs)
xgb_f1    = 2 * (xgb_prec * xgb_rec) / (xgb_prec + xgb_rec + 1e-9)
xgb_best  = xgb_thresh[np.argmax(xgb_f1[:-1])]
xgb_tuned = (xgb_probs >= xgb_best).astype(int)

print(f"\n[XGBoost] Best threshold: {xgb_best:.3f}")
print(classification_report(y_test, xgb_tuned, target_names=["Normal", "Attack"]))

plt.figure()
plt.plot(xgb_thresh, xgb_prec[:-1], label="Precision")
plt.plot(xgb_thresh, xgb_rec[:-1],  label="Recall")
plt.axvline(xgb_best, color="red", linestyle="--", label=f"Best ({xgb_best:.2f})")
plt.xlabel("Threshold")
plt.title("XGBoost — Precision / Recall vs Threshold")
plt.legend()
plt.savefig("xgb_precision_recall_threshold.png")
plt.show()

# ======================================================
# MODEL COMPARISON — Precision / Recall / F1
# ======================================================
models = ["Random Forest", "Isolation Forest", "XGBoost"]

precisions = [precision_score(y_test, rf_preds), precision_score(y_test, iso_preds), precision_score(y_test, xgb_preds)]
recalls    = [recall_score(y_test, rf_preds),    recall_score(y_test, iso_preds),    recall_score(y_test, xgb_preds)]
f1s        = [f1_score(y_test, rf_preds),         f1_score(y_test, iso_preds),         f1_score(y_test, xgb_preds)]

x     = np.arange(len(models))
width = 0.25

plt.figure(figsize=(9, 5))
plt.bar(x - width, precisions, width, label="Precision")
plt.bar(x,         recalls,    width, label="Recall")
plt.bar(x + width, f1s,        width, label="F1")
plt.xticks(x, models)
plt.ylim(0, 1)
plt.title("Model Comparison — Precision / Recall / F1")
plt.legend()
plt.tight_layout()
plt.savefig("model_comparison.png")
plt.show()

print("\n==============================")
print("MODEL COMPARISON SUMMARY")
print("==============================")
print(f"{'Model':<20} {'Precision':>10} {'Recall':>10} {'F1':>10}")
print("-" * 52)
for name, p, r, f in zip(models, precisions, recalls, f1s):
    print(f"{name:<20} {p:>10.3f} {r:>10.3f} {f:>10.3f}")

# ======================================================
# V1 vs V2 COMPARISON
# Compares three approaches:
#   1. ML model trained on V1 data (no protections, basic features)
#   2. ML model trained on V2 data (with protections, richer features)
#   3. V2 traditional controls (caught_by_traditional as binary classifier)
#
# Before running: rename simulation outputs as:
#   api_traffic_model_v1.csv  — from V1 simulation (no rate limits / anomaly detection)
#   api_traffic_model_v2.csv  — from V2 simulation (with all security controls)
#   api_traffic_full_v2.csv   — full V2 output (contains caught_by_traditional)
# ======================================================
import os

V1_MODEL  = "../loadTesting/api_traffic_model_v1.csv"
V2_MODEL  = "../loadTesting/api_traffic_model_v2.csv"
V2_FULL   = "../loadTesting/api_traffic_full_v2.csv"

if not all(os.path.exists(p) for p in [V1_MODEL, V2_MODEL, V2_FULL]):
    print("\n[SKIP] V1/V2 CSVs not found — run both simulations first and rename outputs.")
else:
    # ── Train XGBoost on V1 data ───────────────────────────────────
    v1_df = pd.read_csv(V1_MODEL).fillna(0)
    X_v1  = v1_df.drop(columns=["label"])
    y_v1  = v1_df["label"]
    X_v1_tr, X_v1_te, y_v1_tr, y_v1_te = train_test_split(
        X_v1, y_v1, test_size=0.2, random_state=42, stratify=y_v1)
    sc_v1       = StandardScaler()
    X_v1_tr_s   = sc_v1.fit_transform(X_v1_tr)
    X_v1_te_s   = sc_v1.transform(X_v1_te)
    xgb_v1      = XGBClassifier(n_estimators=100, learning_rate=0.1,
                                 max_depth=5, eval_metric="logloss", random_state=42)
    xgb_v1.fit(X_v1_tr_s, y_v1_tr)
    v1_preds    = xgb_v1.predict(X_v1_te_s)

    # ── Train XGBoost on V2 data ───────────────────────────────────
    v2_df = pd.read_csv(V2_MODEL).fillna(0)
    X_v2  = v2_df.drop(columns=["label"])
    y_v2  = v2_df["label"]
    X_v2_tr, X_v2_te, y_v2_tr, y_v2_te = train_test_split(
        X_v2, y_v2, test_size=0.2, random_state=42, stratify=y_v2)
    sc_v2       = StandardScaler()
    X_v2_tr_s   = sc_v2.fit_transform(X_v2_tr)
    X_v2_te_s   = sc_v2.transform(X_v2_te)
    xgb_v2      = XGBClassifier(n_estimators=100, learning_rate=0.1,
                                 max_depth=5, eval_metric="logloss", random_state=42)
    xgb_v2.fit(X_v2_tr_s, y_v2_tr)
    v2_preds    = xgb_v2.predict(X_v2_te_s)

    # ── V2 traditional controls ────────────────────────────────────
    full_v2 = pd.read_csv(V2_FULL).fillna(0)
    _, full_v2_te = train_test_split(
        full_v2, test_size=0.2, random_state=42, stratify=full_v2["label"])
    trad_labels = full_v2_te["label"]
    trad_preds  = full_v2_te["caught_by_traditional"]

    # ── Print reports ──────────────────────────────────────────────
    print("\n==============================")
    print("V1 vs V2 COMPARISON")
    print("==============================")

    print("\n--- V1 Model  (no protections — basic behavioral features) ---")
    print(classification_report(y_v1_te, v1_preds, target_names=["Normal", "Attack"]))

    print("\n--- V2 Model  (with protections — blocked_requests + error_rate added) ---")
    print(classification_report(y_v2_te, v2_preds, target_names=["Normal", "Attack"]))

    print("\n--- V2 Traditional Controls  (caught_by_traditional) ---")
    print(classification_report(trad_labels, trad_preds, target_names=["Normal", "Attack"]))

    # ── Summary table ──────────────────────────────────────────────
    rows = [
        ("V1 ML Model",                v1_preds,   y_v1_te),
        ("V2 ML Model",                v2_preds,   y_v2_te),
        ("V2 Traditional Controls",    trad_preds, trad_labels),
    ]
    print(f"\n{'Approach':<30} {'Precision':>10} {'Recall':>10} {'F1':>10}")
    print("-" * 62)
    for name, preds, labels in rows:
        p = precision_score(labels, preds, zero_division=0)
        r = recall_score(labels, preds, zero_division=0)
        f = f1_score(labels, preds, zero_division=0)
        print(f"{name:<30} {p:>10.3f} {r:>10.3f} {f:>10.3f}")

    # ── Bar chart ──────────────────────────────────────────────────
    comp_labels = ["V1 ML Model", "V2 ML Model", "V2 Traditional\nControls"]
    comp_p = [precision_score(l, p, zero_division=0) for _, p, l in rows]
    comp_r = [recall_score(l, p, zero_division=0)    for _, p, l in rows]
    comp_f = [f1_score(l, p, zero_division=0)        for _, p, l in rows]
    x2     = np.arange(len(comp_labels))

    plt.figure(figsize=(9, 5))
    plt.bar(x2 - width, comp_p, width, label="Precision", color="#4C72B0")
    plt.bar(x2,         comp_r, width, label="Recall",    color="#DD8452")
    plt.bar(x2 + width, comp_f, width, label="F1",        color="#55A868")
    plt.xticks(x2, comp_labels)
    plt.ylim(0, 1)
    plt.title("V1 vs V2  —  ML Detection vs Traditional Security Controls")
    plt.legend()
    plt.tight_layout()
    plt.savefig("v1_v2_comparison.png")
    plt.show()
