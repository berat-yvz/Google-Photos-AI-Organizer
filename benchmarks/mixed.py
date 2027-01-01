"""Seeded mixed-theme archives with incomplete metadata and unrelated singleton photos."""

import json
from time import perf_counter

import numpy as np
from sklearn.metrics import normalized_mutual_info_score
from threadpoolctl import threadpool_limits

from src.clustering import cluster_large_scale_vectors
from src.offline_eval import score_clustering_predictions


def evaluate(profile, seed, n=6000):
    rng = np.random.default_rng(seed)
    dim = 128
    centers = rng.standard_normal((48, dim), dtype=np.float32)
    strict = profile == "neighbors"
    rho = 0.925 if strict else 0.77
    centers[1::2] = rho * centers[::2] + np.sqrt(1 - rho**2) * centers[1::2]
    truth = rng.zipf(1.35, n) % 48
    noise = rng.uniform(0.10, 0.19, (n, 1)) if strict else rng.uniform(0.17, 0.47, (n, 1))
    x = centers[truth] + noise * rng.standard_normal((n, dim))
    # Consecutive burst duplicates, and unrelated photos whose true groups are singletons.
    burst = np.arange(1, n, 9)
    truth[burst] = truth[burst - 1]
    x[burst] = x[burst - 1] + 0.01 * rng.standard_normal((len(burst), dim))
    outliers = rng.choice(n, n // 20, replace=False)
    truth[outliers] = np.arange(len(outliers)) + 48
    x[outliers] = rng.standard_normal((len(outliers), dim))
    rows = []
    moments = {}
    for i, label in enumerate(truth):
        row = {"media_key": str(i)}
        if not strict and rng.random() < 0.35:
            row.update(
                geo_city=f"city{label % 7}", mobility_state="domestic_trip", geo_country_code=f"c{label % 3}"
            )
        if profile == "mixed" and rng.random() < 0.65:
            moments[str(i)] = str(i // 8)
        if profile == "sparse":
            moments[str(i)] = str(i)
        rows.append(row)
    start = perf_counter()
    pred = cluster_large_scale_vectors(
        x.astype(np.float32), rows, distance_threshold=0.05 if strict else 0.14, moment_id_by_media=moments
    )
    elapsed = perf_counter() - start
    return dict(
        profile=profile,
        seed=seed,
        n=n,
        groups=len(set(pred)),
        seconds=elapsed,
        nmi=float(normalized_mutual_info_score(truth, pred)),
        **score_clustering_predictions(truth.tolist(), pred.tolist()),
    )


if __name__ == "__main__":
    with threadpool_limits(limits=2):
        print(
            json.dumps(
                [evaluate(profile, s) for profile in ("neighbors", "mixed", "sparse") for s in (7, 42, 83)]
            )
        )
