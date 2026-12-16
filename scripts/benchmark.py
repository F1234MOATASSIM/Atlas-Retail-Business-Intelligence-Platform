"""Benchmark: row-by-row baseline vs vectorised vs chunked computation of
net revenue, cost and gross profit (integer centimes, half-up rounding).

Run from the project root:  python scripts/benchmark.py
Time: best of 3 runs (time.perf_counter). Peak memory: tracemalloc (peak Python
and NumPy allocations during one run). Results are checked to be identical.
"""
import time
import tracemalloc

import numpy as np
import pandas as pd

RATE_SCALE = 10_000
SIZES = (50_000, 250_000, 500_000)
CHUNK = 10_000


def make_data(n: int, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    return pd.DataFrame({
        "quantity": rng.integers(1, 6, n),
        "unit_price_cents": rng.integers(2_000, 2_500_000, n),
        "unit_cost_cents": rng.integers(2_000, 2_000_000, n),
        "discount_rate": rng.integers(0, 101, n) / 100,
    })


def baseline(df: pd.DataFrame):
    """One Python iteration per row."""
    rev = cost = 0
    for q, p, c, d in zip(df["quantity"], df["unit_price_cents"],
                          df["unit_cost_cents"], df["discount_rate"]):
        rate = round(d * RATE_SCALE)
        rev += (int(q) * int(p) * (RATE_SCALE - rate) + RATE_SCALE // 2) // RATE_SCALE
        cost += int(q) * int(c)
    return rev, cost, rev - cost


def vectorised(df: pd.DataFrame):
    q = df["quantity"].to_numpy("int64")
    p = df["unit_price_cents"].to_numpy("int64")
    c = df["unit_cost_cents"].to_numpy("int64")
    rate = np.rint(df["discount_rate"].to_numpy() * RATE_SCALE).astype("int64")
    rev = ((q * p * (RATE_SCALE - rate) + RATE_SCALE // 2) // RATE_SCALE).sum()
    cost = (q * c).sum()
    return int(rev), int(cost), int(rev - cost)


def chunked(df: pd.DataFrame):
    rev = cost = 0
    for start in range(0, len(df), CHUNK):
        r, c, _ = vectorised(df.iloc[start:start + CHUNK])
        rev += r
        cost += c
    return rev, cost, rev - cost


def measure(fn, df):
    best = float("inf")
    for _ in range(3):
        t0 = time.perf_counter()
        result = fn(df)
        best = min(best, time.perf_counter() - t0)
    tracemalloc.start()
    fn(df)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    return result, best, peak / 1024 / 1024


if __name__ == "__main__":
    print(f"{'rows':>9} {'method':<11} {'time (s)':>10} {'peak MB':>9} {'speed-up':>9}")
    for n in SIZES:
        df = make_data(n)
        results, base_time = {}, None
        for name, fn in (("baseline", baseline), ("vectorised", vectorised), ("chunked", chunked)):
            res, seconds, mb = measure(fn, df)
            results[name] = res
            base_time = seconds if name == "baseline" else base_time
            print(f"{n:>9,} {name:<11} {seconds:>10.4f} {mb:>9.2f} {base_time / seconds:>8.1f}x")
        assert results["baseline"] == results["vectorised"] == results["chunked"], "results differ"
    print("All methods return identical totals.")