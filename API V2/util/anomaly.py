"""
Behavioural anomaly detection — all state is in-process memory.

Rules:
  Scraping — unique products: > 20 distinct product IDs viewed in 10 min  → 429
  Scraping — sequential pages: 5+ consecutive page numbers accessed        → 429
  Order frequency:             > 5 orders attempted per hour               → 429
  Cart size:                   > 10 items in one order                     → 422 (schema)
"""

import time
from collections import defaultdict, deque

from util.errors import RateLimitError

# ── tuneable thresholds ────────────────────────────────────────────
_SCRAPE_WINDOW       = 600   # seconds (10 min)
_MAX_UNIQUE_PRODUCTS = 20    # distinct product IDs before blocking
_SEQ_PAGE_TRIGGER    = 5     # consecutive ascending pages before blocking

_ORDER_WINDOW        = 3600  # seconds (1 hour)
_MAX_ORDERS_PER_HOUR = 5

# ── in-memory stores (keyed by user_id string) ────────────────────
_product_views: dict[str, deque] = defaultdict(deque)  # (monotonic_ts, product_id)
_page_history:  dict[str, deque] = defaultdict(deque)  # page numbers
_order_times:   dict[str, deque] = defaultdict(deque)  # monotonic timestamps


def record_product_view(user_id: str, product_id: int) -> None:
    """Raise 429 if the user has viewed > MAX unique products in the scrape window."""
    now    = time.monotonic()
    cutoff = now - _SCRAPE_WINDOW

    bucket = _product_views[user_id]
    while bucket and bucket[0][0] < cutoff:
        bucket.popleft()
    bucket.append((now, product_id))

    if len({pid for _, pid in bucket}) > _MAX_UNIQUE_PRODUCTS:
        raise RateLimitError(
            f"Unusual browsing pattern detected — too many unique products viewed. Please slow down."
        )


def record_page_access(user_id: str, page: int) -> None:
    """Raise 429 if the user has accessed N consecutive ascending pages."""
    history = _page_history[user_id]
    history.append(page)
    while len(history) > _SEQ_PAGE_TRIGGER:
        history.popleft()

    pages = list(history)
    if len(pages) == _SEQ_PAGE_TRIGGER:
        if all(pages[i] + 1 == pages[i + 1] for i in range(len(pages) - 1)):
            raise RateLimitError(
                "Sequential catalog scanning detected. Please browse naturally."
            )


def check_order_frequency(user_id: str) -> None:
    """Raise 429 if the user has exceeded MAX order attempts within the hour window."""
    now    = time.monotonic()
    cutoff = now - _ORDER_WINDOW

    bucket = _order_times[user_id]
    while bucket and bucket[0] < cutoff:
        bucket.popleft()

    if len(bucket) >= _MAX_ORDERS_PER_HOUR:
        raise RateLimitError(
            f"Order frequency limit reached — maximum {_MAX_ORDERS_PER_HOUR} orders per hour."
        )
    bucket.append(now)
