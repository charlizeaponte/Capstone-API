import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

fig, ax = plt.subplots(figsize=(15, 11))
ax.set_xlim(0, 15)
ax.set_ylim(0, 11)
ax.axis("off")
fig.patch.set_facecolor("#F8F9FA")


# Helper functions for drawing boxes and arrows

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
    ls = "--" if dashed else "-"
    ax.plot([x1, x2], [y, y], color=color, lw=lw, linestyle=ls, zorder=6)


def vline(x, y1, y2, color="#444444", lw=2.4, dashed=False):
    ls = "--" if dashed else "-"
    ax.plot([x, x], [y1, y2], color=color, lw=lw, linestyle=ls, zorder=6)


# Background region showing no behavioral interception exists in V1
ax.add_patch(FancyBboxPatch(
    (3.8, 1.0), 9.2, 8.9, boxstyle="round,pad=0.2",
    facecolor="#FFF5F5", edgecolor="#CC0000",
    linewidth=2.4, linestyle="--", zorder=1
))

# White label box placed on the border so it reads cleanly
ax.add_patch(FancyBboxPatch(
    (5.2, 9.6), 5.8, 0.5, boxstyle="round,pad=0.08",
    facecolor="white", edgecolor="#CC0000",
    linewidth=1.6, zorder=5
))
ax.text(8.1, 9.85, "No Behavioral Interception Layer",
        ha="center", va="center", fontsize=10.5,
        color="#CC0000", fontstyle="italic", fontweight="bold", zorder=6)

# Title
ax.text(7.4, 10.65,
        "Cultura Co. V1 Baseline Architecture (Vulnerable)",
        ha="center", fontsize=12.5, fontweight="bold", color="#1a1a2e", zorder=6)

# Client box — represents both normal users and attackers
box(0.2, 4.7, 3.0, 1.9, "#1a1a2e", "Client Requests",
    "Normal Users  /  Attackers", fontsize=9.5)

# FastAPI app layer — entry point, lifespan, exception handlers
box(4.1, 8.0, 8.5, 1.05, "#2d6a4f", "FastAPI Application",
    "main.py  |  Lifespan: seed admins  |  Exception handlers", fontsize=9.5)

# JWT auth layer — decodes tokens, checks type, enforces RBAC
box(4.1, 6.5, 8.5, 1.05, "#457b9d", "JWT Auth Layer",
    "Bearer Tokens  |  Decode & Type Check  |  RBAC", fontsize=9.5)

# Ghost layer showing where rate limiting would be in V2 but is absent here
ax.add_patch(FancyBboxPatch(
    (4.1, 5.25), 8.5, 0.85, boxstyle="round,pad=0.12",
    facecolor="#FFE8E8", edgecolor="#CC0000",
    linewidth=2.0, linestyle="--", zorder=3
))
ax.text(8.35, 5.675,
        "No   Rate Limiting  /  Traffic Detection  —  NOT PRESENT IN V1",
        ha="center", va="center", fontsize=9.5,
        color="#CC0000", fontstyle="italic", fontweight="bold", zorder=4)

# Router boxes — one per route group
for label, rx in [("/auth", 4.1), ("/products", 6.5), ("/orders", 8.9)]:
    box(rx, 3.8, 2.05, 0.9, "#6d6875", label, fontsize=10)

# SQLAlchemy ORM layer — handles sessions and transactions
box(4.1, 2.45, 8.5, 1.0, "#e76f51", "SQLAlchemy ORM",
    "Async Sessions  |  Auto-commit  |  Auto-rollback on exception", fontsize=9.5)

# MySQL database — all tables
box(4.1, 1.0, 8.5, 1.1, "#264653",
    "MySQL  —  cultura_co",
    "users  ·  products  ·  orders  ·  order_items  ·  mock_payments  ·  refresh_tokens",
    fontsize=9)

# Normal request flow arrows
# Client exits right at y=6.1, routes up to FastAPI
hline(6.1, 3.2, 3.7)
vline(3.7, 6.1, 8.52)
h_arrow(8.52, 3.7, 4.1, lw=2.4)
ax.text(3.9, 8.68, "HTTP Request", ha="center", fontsize=8.5,
        color="#444",
        bbox=dict(boxstyle="round,pad=0.2", facecolor="white",
                  edgecolor="#BBBBBB", linewidth=1.0), zorder=7)

# FastAPI down to JWT
v_arrow(8.35, 8.0, 7.55)

# JWT down through the missing layer
v_arrow(8.35, 6.5, 6.1)

# Missing layer down to routers, fanning out to each route
v_arrow(8.35, 5.25, 4.82)
hline(4.82, 5.13, 10.93)
for cx in [5.13, 7.53, 9.93]:
    v_arrow(cx, 4.82, 4.7)

# Routers collect and drop down to SQLAlchemy
for cx in [5.13, 7.53, 9.93]:
    vline(cx, 3.8, 3.5)
hline(3.5, 5.13, 9.93)
v_arrow(8.35, 3.5, 3.45)

# SQLAlchemy down to MySQL
v_arrow(8.35, 2.45, 2.1)

# Attack path — dashed red line running down the right side of the diagram
ax_r = 13.5

# Annotation box explaining that attacks pass through undetected
ax.add_patch(FancyBboxPatch(
    (13.6, 3.3), 1.25, 2.2, boxstyle="round,pad=0.2",
    facecolor="white", edgecolor="#CC0000", linewidth=1.8, zorder=5
))
ax.text(14.22, 4.4, "Attack\ntraffic\npasses\nthrough\nundetected",
        ha="center", va="center", fontsize=9.0,
        color="#CC0000", fontstyle="italic", fontweight="bold", zorder=6)

# Attack exits client bottom, runs right to the attack column
vline(3.2, 3.3, 4.7, color="#CC0000", lw=2.4, dashed=True)
hline(3.3, 3.2, ax_r, color="#CC0000", lw=2.4, dashed=True)

# Vertical attack line spanning the full application stack
vline(ax_r, 1.55, 9.05, color="#CC0000", lw=2.4, dashed=True)

# Arrowheads pointing into each layer to show attacks reach all of them
h_arrow(8.525, ax_r, 12.6, color="#CC0000", lw=2.0)   # into FastAPI
h_arrow(7.025, ax_r, 12.6, color="#CC0000", lw=2.0)   # into JWT Auth
h_arrow(4.25,  ax_r, 10.95, color="#CC0000", lw=2.0)  # into Routers
h_arrow(2.95,  ax_r, 12.6, color="#CC0000", lw=2.0)   # into SQLAlchemy
h_arrow(1.55,  ax_r, 12.6, color="#CC0000", lw=2.0)   # into MySQL

# Connector from the vertical attack line to the annotation box
hline(5.5, ax_r, 13.6, color="#CC0000", lw=1.8, dashed=True)

# Legend / key box
kx, ky = 0.2, 4.0
ax.add_patch(FancyBboxPatch(
    (kx, ky - 1.55), 3.3, 1.95, boxstyle="round,pad=0.14",
    facecolor="white", edgecolor="#AAAAAA", linewidth=1.6, zorder=3
))
ax.text(kx + 1.65, ky + 0.25, "Key",
        ha="center", fontsize=10, fontweight="bold", color="#333", zorder=4)

# Solid arrow — normal request flow
hline(ky - 0.12, kx + 0.2, kx + 0.95, lw=2.4)
h_arrow(ky - 0.12, kx + 0.84, kx + 0.96, lw=2.2)
ax.text(kx + 1.05, ky - 0.12, "Normal request flow",
        va="center", fontsize=9, color="#333", zorder=4)

# Dashed red arrow — attack traffic
hline(ky - 0.65, kx + 0.2, kx + 0.95, color="#CC0000", lw=2.4, dashed=True)
h_arrow(ky - 0.65, kx + 0.84, kx + 0.96, color="#CC0000", lw=2.2)
ax.text(kx + 1.05, ky - 0.65, "Attack — passes undetected",
        va="center", fontsize=9, color="#CC0000", zorder=4)

# Dashed red box — missing protection layer
hline(ky - 1.18, kx + 0.2, kx + 0.7, color="#CC0000", lw=1.8, dashed=True)
ax.text(kx + 1.05, ky - 1.18, "Missing protection layer",
        va="center", fontsize=9, color="#CC0000", zorder=4)
ax.add_patch(FancyBboxPatch(
    (kx + 0.18, ky - 1.3), 0.54, 0.24, boxstyle="round,pad=0.02",
    facecolor="#FFE8E8", edgecolor="#CC0000",
    linewidth=1.4, linestyle="--", zorder=4
))

plt.tight_layout()
plt.savefig("v1_architecture.png", dpi=180, bbox_inches="tight",
            facecolor=fig.get_facecolor())
print("Saved: v1_architecture.png")
plt.show()
