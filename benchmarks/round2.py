"""Synthetic local workloads. Each invocation uses an isolated, disposable archive."""

import json
import sys
from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import numpy as np
from threadpoolctl import threadpool_limits

from benchmarks.scale import peak_mib
from src.database import Database
from src.models import PlanActionItem, PlanDocument, RpcLibraryItem


def populate(db, n, dim, atomic):
    rng = np.random.default_rng(42)
    centers = rng.standard_normal((100, dim), dtype=np.float32)
    elapsed = 0
    for i in range(0, n, 500):
        ids = np.arange(i, min(n, i + 500))
        items = [RpcLibraryItem(media_key=f"m{j:06}", dedup_key=f"d{j}", thumbnail_url="") for j in ids]
        records = [
            dict(
                media_key=item.media_key,
                theme="park",
                visual_summary=f"Çiçekli bahçede yürüyüş {j}",
                tags=["gezi", "yürüyüş"],
                suggested_album="Bahçeler",
                confidence=0.93,
            )
            for j, item in enumerate(items, i)
        ]
        vectors = centers[ids % 100] + 0.32 * rng.standard_normal((len(items), dim), dtype=np.float32)
        blobs = [(v.tobytes(), item.media_key) for v, item in zip(vectors, items, strict=True)]
        start = perf_counter()
        with db.write_transaction() if atomic else nullcontext():
            db.upsert_photos_batch(items)
            db.save_vision_analyses_batch(records)
            db.update_photo_embeddings_batch(blobs)
            db.set_scan_state("cursor", str(i + len(ids)))
        elapsed += perf_counter() - start
    return elapsed


def writes(root, atomic):
    path = root / "write.db"
    with Database(path) as db:
        elapsed = populate(db, 100000, 768, atomic)
        wal = Path(str(path) + "-wal").stat().st_size
    with Database(path) as db:
        assert db.get_scan_state("cursor") == "100000"
        assert (
            db.conn.execute(
                "select count(*) from vision_analyses where length(embedding_blob)=3072"
            ).fetchone()[0]
            == 100000
        )
        assert (
            db.conn.execute(
                "select count(*) from vision_fts where vision_fts match ?", ("yuruyus",)
            ).fetchone()[0]
            == 100000
        )
        assert db.conn.execute("pragma quick_check").fetchone()[0] == "ok"
    return dict(write=elapsed, peak=peak_mib(), disk=path.stat().st_size / 2**20, wal_end=wal / 2**20)


def chrome_working_set(browser_session):
    """Sum resident working sets for this browser only. Shared pages may count twice."""
    if sys.platform != "win32":
        return None
    import ctypes as ct

    kernel = ct.windll.kernel32
    kernel.OpenProcess.restype = ct.c_void_p
    total = 0
    for process in browser_session.send("SystemInfo.getProcessInfo")["processInfo"]:
        handle = ct.c_void_p(kernel.OpenProcess(0x1000, False, process["id"]))
        if not handle:
            return None
        try:
            counters = (ct.c_size_t * 10)()
            if not ct.windll.psapi.GetProcessMemoryInfo(handle, counters, ct.sizeof(counters)):
                return None
            total += counters[8 // ct.sizeof(ct.c_size_t) + 1]
        finally:
            kernel.CloseHandle(handle)
    return total / 2**20


def panel(root, atomic):
    from patchright.sync_api import sync_playwright
    from PIL import Image

    from src.preview_report import generate_plan_preview_html

    n = 100000
    path = root / "panel.html"
    with Database(root / "panel.db") as db:
        populate(db, n, 64, atomic)
        for i in range(100):
            thumb = root / f"sample{i}.jpg"
            Image.new("RGB", (96, 96), (i * 2, 80, 160)).save(thumb)
        with db.conn:
            db.conn.executemany(
                "update photos set thumb_path=? where media_key=?",
                [(str(root / f"sample{i % 100}.jpg"), f"m{i:06}") for i in range(10000)],
            )
        doc = PlanDocument(
            plan_run_id="synthetic",
            generated_at="2026-01-01",
            total_photos=n,
            actions=[
                PlanActionItem(
                    media_key=f"m{i:06}",
                    dedup_key=f"d{i}",
                    action_type="create_and_add" if i % 2 else "add_to_existing",
                    target_album_title=f"Garden {(i + 2 * (i % 19 == 0)) % 100:03}",
                    similarity_score=0.9,
                )
                for i in range(n)
            ],
        )
        start = perf_counter()
        generate_plan_preview_html(doc, db, path)
        result = dict(generate=perf_counter() - start, peak=peak_mib(), html=path.stat().st_size / 2**20)
    del doc
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", args=["--enable-precise-memory-info"])
        page = browser.new_page(offline=True)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        browser_session = browser.new_browser_cdp_session()
        session = page.context.new_cdp_session(page)
        session.send("Performance.enable")

        def measure():
            stats = {x["name"]: x["value"] for x in session.send("Performance.getMetrics")["metrics"]}
            return dict(
                chrome_ws=chrome_working_set(browser_session),
                heap=stats["JSHeapUsedSize"] / 2**20,
                nodes=page.locator("*").count(),
                cards=page.locator(".photo-card").count(),
            )

        start = perf_counter()
        page.goto(path.as_uri(), timeout=90000)
        page.locator(".folio").first.wait_for()
        page.evaluate("()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(1))))")
        result.update(open=perf_counter() - start, initial=measure(), chrome=browser.version)
        assert page.locator(".folio").count() == 100

        def click(selector):
            return page.evaluate(
                """async selector=>{const t=performance.now(); document.querySelector(selector).click();
            await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(1))));return performance.now()-t}""",
                selector,
            )

        result["filter_ms"] = click("[data-filter=create_and_add]")
        assert page.locator(".folio").count() == 50
        click("[data-filter=all]")
        result["photos_ms"] = click("#folio-switch")
        result["photos"] = measure()
        result["priority_ms"] = click("#triage-priority-btn")
        result["priority"] = measure()
        result["priority_count"] = page.locator("#triage-priority-btn").inner_text()
        assert result["priority"]["cards"] and not errors, errors
        assert "5264" in result["priority_count"]
        page.locator(".sheet-pages").first.locator("button").last.click()
        page.locator(".card-include-btn").first.click()
        assert page.locator(".photo-card.excluded").count() == 1
        page.locator("#undo-btn").click()
        assert not page.locator(".photo-card.excluded").count()
        browser.close()
    return result


if __name__ == "__main__":
    with TemporaryDirectory() as tmp, threadpool_limits(limits=2):
        print(json.dumps({"writes": writes, "panel": panel}[sys.argv[1]](Path(tmp), sys.argv[2] == "atomic")))
