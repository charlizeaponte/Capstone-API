"""
V2 Security-Hardened Architecture — same style as v1_architecture.py
Run from machineLearning/:  python architecture_v2.py
"""

import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

fig, ax = plt.subplots(figsize=(15, 11))
ax.set_xlim(0, 15)
ax.set_ylim(0, 11)
ax.axis("off")
fig.patch.set_facecolor("#F8F9FA")


# ── Helpers (identical to V1) ──────────────────────────────────────
def box(x, y, w, h, color, label, sublabel=None,
        text_color="white", fontsize=10, zorder=3):
    ax.add_patch(FancyBboxPatch(
        (x, y), w, h, boxstyle="round,pad=0.14",
        facecolor=color, edgecolor="white", linewidth=2.0, zorder=zorder
    ))
    cy = y + h / 2 + (0.17 if sublabel else 0)
    ax.text(x + w / 2, cy, label, ha="center", va="center",
            fontsize=fontsize, fontweight="bold", color=text_color, zorder=zorder + 1)
    if sublabel:
        ax.text(x + w / 2, y + h / 2 - 0.22, sublabel,
                ha="center", va="center", fontsize=8.0,
                color=text_color, alpha=0.9, zorder=zorder + 1)


def v_arrow(cx, y1, y2, color="#444444", lw=2.4):
    ax.annotate("", xy=(cx, y2), xytext=(cx, y1),
                arrowprops=dict(arrowstyle="-|>", color=color, lw=lw,
                                mutation_scale=20,
                                connectionstyle="arc3,rad=0.0"), zorder=7)


def h_arrow(y, x1, x2, color="#444444", lw=2.4):
    ax.annotate("", xy=(x2, y), xytext=(x1, y),
                arrowprops=dict(arrowstyle="-|>", color=color, lw=lw,
                                mutation_scale=20,
                                connectionstyle="arc3,rad=0.0"), zorder=7)


def hline(y, x1, x2, color="#444444", lw=2.4, dashed=False):
    ax.plot([x1, x2], [y, y], color=color, lw=lw,
            linestyle="--" if dashed else "-", zorder=6)


def vline(x, y1, y2, color="#444444", lw=2.4, dashed=False):
    ax.plot([x, x], [y1, y2], color=color, lw=lw,
            linestyle="--" if dashed else "-", zorder=6)


# ── Green "protected zone" background ─────────────────────────────
ax.add_patch(FancyBboxPatch(
    (3.8, 0.75), 9.2, 8.9, boxstyle="round,pad=0.2",
    facecolor="#F0FFF4", edgecolor="#2d6a4f",
    linewidth=2.4, linestyle="--", zorder=1
))
ax.add_patch(FancyBboxPatch(
    (4.8, 9.35), 6.5, 0.5, boxstyle="round,pad=0.08",
    facecolor="white", edgecolor="#2d6a4f",
    linewidth=1.6, zorder=5
))
ax.text(8.05, 9.6, "Defense-in-Depth  —  All Security Layers Active",
        ha="center", va="center", fontsize=10.5,
        color="#2d6a4f", fontstyle="italic", fontweight="bold", zorder=6)

# ── Title ──────────────────────────────────────────────────────────
ax.text(7.4, 10.65,
        "Figure 4.2  —  Cultura Co. V2 Security-Hardened Architecture",
        ha="center", fontsize=12.5, fontweight="bold", color="#1a1a2e", zorder=6)

# ── CLIENT ────────────────────────────────────────────────────────
box(0.2, 4.2, 3.0, 2.0, "#1a1a2e", "Client Requests",
    "Normal Users  /  Attackers", fontsize=9.5)

# ── FASTAPI (with security headers noted) ─────────────────────────
box(4.1, 8.35, 8.5, 1.05, "#2d6a4f", "FastAPI Application",
    "Security Headers Middleware  |  Lifespan  |  Exception Handlers", fontsize=9.5)

# ── JWT AUTH + JTI BLACKLIST ──────────────────────────────────────
box(4.1, 7.05, 8.5, 1.0, "#457b9d", "JWT Auth Layer",
    "Bearer Tokens  |  Decode & Type Check  |  RBAC  |  Account Lockout", fontsize=9.5)

# ── RATE LIMITER  (NEW in V2 — solid, not dashed) ─────────────────
box(4.1, 5.85, 8.5, 0.9, "#1b6ca8", "Sliding-Window Rate Limiter",
    "IP-based via X-Forwarded-For  |  /register 3/min  ·  /login 5/min  →  429", fontsize=9.5)

# ── ROUTERS ───────────────────────────────────────────────────────
for lbl, rx in [("/auth", 4.1), ("/products", 6.5), ("/orders", 8.9)]:
    box(rx, 4.65, 2.05, 0.9, "#6d6875", lbl, "Pydantic Validation", fontsize=10)

# ── BEHAVIORAL ANOMALY ENGINE  (runs inside route handler) ────────
box(4.1, 3.45, 8.5, 0.9, "#005cbb", "Behavioral Anomaly Engine",
    "Scraping > 20 products  ·  Sequential pages  ·  Order freq > 5/hr  →  429", fontsize=9.5)

# ── BEHAVIORAL ANOMALY RULES CALLOUT (right side) ─────────────────
ax.add_patch(FancyBboxPatch(
    (13.0, 2.9), 1.85, 1.6, boxstyle="round,pad=0.14",
    facecolor="#e8f0fe", edgecolor="#005cbb", linewidth=1.8, zorder=3
))
ax.text(13.925, 4.32, "Detection Rules", ha="center", fontsize=8.5,
        fontweight="bold", color="#005cbb", zorder=5)
rules = [
    "> 20 products / 10 min",
    "5 consecutive pages",
    "> 5 orders / hour",
]
for i, r in enumerate(rules):
    ax.text(13.1, 4.0 - i * 0.37, f"• {r}", fontsize=8,
            color="#1a3a6b", va="center", zorder=5)

# connector line from anomaly box to callout
hline(3.9, 12.6, 13.0, color="#005cbb", lw=1.5, dashed=True)

# ── SQLALCHEMY ────────────────────────────────────────────────────
box(4.1, 2.1, 8.5, 1.0, "#e76f51", "SQLAlchemy ORM",
    "Async Sessions  |  Auto-commit  |  Auto-rollback on exception", fontsize=9.5)

# ── MYSQL (blacklisted_tokens highlighted) ────────────────────────
box(4.1, 0.75, 8.5, 1.05, "#264653",
    "MySQL  —  cultura_co",
    "users  ·  products  ·  orders  ·  order_items  ·  refresh_tokens",
    fontsize=9)

# ── NORMAL FLOW ARROWS ────────────────────────────────────────────
# Client → FastAPI
hline(6.5, 3.2, 3.7)
vline(3.7, 6.5, 8.87)
h_arrow(8.87, 3.7, 4.1, lw=2.4)
ax.text(3.9, 9.05, "HTTP Request", ha="center", fontsize=8.5, color="#444",
        bbox=dict(boxstyle="round,pad=0.2", facecolor="white",
                  edgecolor="#BBBBBB", linewidth=1.0), zorder=7)

# FastAPI → JWT
v_arrow(8.35, 8.35, 8.05)

# JWT → Rate Limiter
v_arrow(8.35, 7.05, 6.75)

# Rate Limiter → Routers (fan out)
v_arrow(8.35, 5.85, 5.65)
hline(5.65, 5.13, 10.93)
for cx in [5.13, 7.53, 9.93]:
    v_arrow(cx, 5.65, 5.55)

# Routers → Behavioral Anomaly Engine (collect and drop)
for cx in [5.13, 7.53, 9.93]:
    vline(cx, 4.65, 4.42)
hline(4.42, 5.13, 9.93)
v_arrow(8.35, 4.42, 4.35)

# Behavioral Anomaly → SQLAlchemy
v_arrow(8.35, 3.45, 3.1)

# SQLAlchemy → MySQL
v_arrow(8.35, 2.1, 1.8)

# ── ATTACK PATH ───────────────────────────────────────────────────
ax_r = 13.5

# Client exit → right side vertical attack line
vline(3.2, 3.9, 4.2, color="#CC0000", lw=2.4, dashed=True)
hline(4.2, 3.2, ax_r, color="#CC0000", lw=2.4, dashed=True)

# Red line spans from Behavioral Anomaly (y=3.9) up to Rate Limiter (y=6.3)
vline(ax_r, 3.9, 6.3, color="#CC0000", lw=2.4, dashed=True)

# Arrowheads into FastAPI and JWT (attack passes through)
h_arrow(8.87, ax_r, 12.6, color="#CC0000", lw=2.0)  # → FastAPI
h_arrow(7.55, ax_r, 12.6, color="#CC0000", lw=2.0)  # → JWT Auth

# Arrowheads into Rate Limiter and Behavioral Anomaly (attack blocked)
h_arrow(6.3,  ax_r, 12.6, color="#CC0000", lw=2.0)  # → Rate Limiter
h_arrow(3.9,  ax_r, 12.6, color="#CC0000", lw=2.0)  # → Behavioral Anomaly

# ── BLOCKED marker 1 — Rate Limiter ───────────────────────────────
ax.text(8.35, 5.85 + 0.45, "⛔  BLOCKED HERE", ha="center", va="center",
        fontsize=9.5, fontweight="bold", color="#CC0000",
        bbox=dict(boxstyle="round,pad=0.25", facecolor="white",
                  edgecolor="#CC0000", linewidth=1.8), zorder=8)

# ── BLOCKED marker 2 — Behavioral Anomaly Engine ──────────────────
ax.text(8.35, 3.45 + 0.45, "⛔  BLOCKED HERE", ha="center", va="center",
        fontsize=9.5, fontweight="bold", color="#CC0000",
        bbox=dict(boxstyle="round,pad=0.25", facecolor="white",
                  edgecolor="#CC0000", linewidth=1.8), zorder=8)

# ── V2 NEW FEATURES CALLOUT ───────────────────────────────────────
ax.add_patch(FancyBboxPatch(
    (0.15, 0.7), 3.3, 3.2, boxstyle="round,pad=0.14",
    facecolor="white", edgecolor="#2d6a4f", linewidth=1.8, zorder=3
))
ax.text(1.8, 3.7, "V2  New Layers", ha="center", fontsize=10,
        fontweight="bold", color="#2d6a4f", zorder=4)

new_items = [
    ("●", "#1b6ca8", "Rate Limiter  (IP)"),
    ("●", "#005cbb", "Anomaly Engine"),
    ("●", "#2d6a4f", "Security Headers"),
    ("●", "#264653", "Account Lockout"),
    ("●", "#6d6875", "Input Validation"),
]
for i, (sym, col, lbl) in enumerate(new_items):
    y_i = 3.3 - i * 0.47
    ax.text(0.45, y_i, sym, fontsize=12, color=col, va="center", zorder=4)
    ax.text(0.75, y_i, lbl, fontsize=8.8, color="#333", va="center", zorder=4)

# ── KEY ────────────────────────────────────────────────────────────
kx, ky = 0.15, 7.2
ax.add_patch(FancyBboxPatch(
    (kx, ky - 1.55), 3.3, 1.95, boxstyle="round,pad=0.14",
    facecolor="white", edgecolor="#AAAAAA", linewidth=1.6, zorder=3
))
ax.text(kx + 1.65, ky + 0.25, "Key", ha="center",
        fontsize=10, fontweight="bold", color="#333", zorder=4)

hline(ky - 0.12, kx + 0.2, kx + 0.95, lw=2.4)
h_arrow(ky - 0.12, kx + 0.84, kx + 0.96, lw=2.2)
ax.text(kx + 1.05, ky - 0.12, "Normal request flow",
        va="center", fontsize=9, color="#333", zorder=4)

hline(ky - 0.65, kx + 0.2, kx + 0.95, color="#CC0000", lw=2.4, dashed=True)
h_arrow(ky - 0.65, kx + 0.84, kx + 0.96, color="#CC0000", lw=2.2)
ax.text(kx + 1.05, ky - 0.65, "Attack — blocked at V2 layer",
        va="center", fontsize=9, color="#CC0000", zorder=4)

ax.text(kx + 1.05, ky - 1.18, "X Attack stopped  →  429",
        va="center", fontsize=9, color="#CC0000",
        fontweight="bold", zorder=4)

plt.tight_layout()
plt.savefig("architecture_v2.png", dpi=180, bbox_inches="tight",
            facecolor=fig.get_facecolor())
print("Saved: architecture_v2.png")
plt.show()
