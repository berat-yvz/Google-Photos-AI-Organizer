"""Offline synthetic archive. Run python -m benchmarks.scale SIZE once per fresh process."""

import hashlib
import json
import platform
import sqlite3
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import numpy as np
import sklearn
from sklearn.metrics import normalized_mutual_info_score
from threadpoolctl import threadpool_limits

from src.clustering import cluster_large_scale_vectors
from src.database import Database
from src.models import RpcLibraryItem
from src.offline_eval import score_clustering_predictions


def peak_mib():
    if sys.platform == "win32":
        import ctypes as ct

        # PROCESS_MEMORY_COUNTERS starts with two DWORDs and eight SIZE_Ts.
        counters = (ct.c_size_t * 10)()
        if not ct.windll.psapi.GetProcessMemoryInfo(ct.c_void_p(-1), counters, ct.sizeof(counters)):
            raise ct.WinError()
        return counters[8 // ct.sizeof(ct.c_size_t)] / 2**20
    import resource

    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (2**20 if sys.platform == "darwin" else 1024)


def run(n, seed=42, dim=768):
    rng = np.random.default_rng(seed)
    centers = rng.standard_normal((64, dim), dtype=np.float32)
    centers[1] = 0.90 * centers[0] + 0.436 * centers[1]
    truth = np.arange(n) // 16 % len(centers)
    keys = [f"m{i:06}" for i in range(n)]
    moments = {k: str(i // 16) for i, k in enumerate(keys)}
    times = {}
    paused = start = perf_counter()
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "archive.db"
        for stop in (n // 2, n):
            with Database(path) as db:
                offset = int(db.get_scan_state("cursor") or 0)
                if stop == n:
                    assert offset == n // 2
                    assert (
                        db.conn.execute(
                            "SELECT COUNT(*) FROM vision_analyses WHERE embedding_blob IS NOT NULL"
                        ).fetchone()[0]
                        == offset
                    )
                    times["resume"] = perf_counter() - paused
                for i in range(offset, stop, 500):
                    batch = keys[i : min(i + 500, stop)]
                    db.upsert_photos_batch(
                        RpcLibraryItem(media_key=k, dedup_key=k, thumbnail_url="") for k in batch
                    )
                    db.save_vision_analyses_batch(
                        [
                            dict(
                                media_key=k,
                                theme="sample",
                                visual_summary="synthetic archive",
                                tags=["sample"],
                                suggested_album="sample",
                                confidence=0.9,
                            )
                            for k in batch
                        ]
                    )
                    block = centers[truth[i : i + len(batch)]] + 0.28 * rng.standard_normal(
                        (len(batch), dim), dtype=np.float32
                    )
                    db.update_photo_embeddings_batch(
                        [(v.tobytes(), k) for v, k in zip(block, batch, strict=True)]
                    )
                    db.set_scan_state("cursor", str(i + len(batch)))
            paused = perf_counter()
        times["write"] = paused - start - times["resume"]
        disk = path.stat().st_size / 2**20
        vectors = np.empty((n, dim), dtype=np.float32)
        with Database(path) as db:
            rows = []
            for idx, row in enumerate(
                db.conn.execute("SELECT media_key,embedding_blob FROM vision_analyses ORDER BY media_key")
            ):
                assert row[0] == keys[idx]
                rows.append({"media_key": row[0]})
                vectors[idx] = np.frombuffer(row[1], dtype=np.float32)
            assert len(rows) == n
        loaded = perf_counter()
        times["read"] = loaded - paused
        labels = cluster_large_scale_vectors(vectors, rows, moment_id_by_media=moments)
        clustered = perf_counter()
        times["cluster"] = clustered - loaded
        metrics = score_clustering_predictions(truth.tolist(), labels.tolist())
        metrics["nmi"] = round(float(normalized_mutual_info_score(truth, labels)), 6)
        end = perf_counter()
        times.update(score=end - clustered, total=end - start)
        _, first, inv = np.unique(labels, return_index=True, return_inverse=True)
        signature = hashlib.sha256(first[inv].astype("<i8").tobytes()).hexdigest()
        return dict(
            n=n,
            seed=seed,
            dim=dim,
            python=platform.python_version(),
            numpy=np.__version__,
            sklearn=sklearn.__version__,
            sqlite=sqlite3.sqlite_version,
            platform=platform.system(),
            times=times,
            peak=peak_mib(),
            disk=disk,
            metrics=metrics,
            groups=len(first),
            partition=signature,
        )


if __name__ == "__main__":
    with threadpool_limits(limits=2):
        print(json.dumps(run(int(sys.argv[1]))))
