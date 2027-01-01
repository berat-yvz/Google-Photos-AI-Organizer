"""Offline Chrome snapshots, no captions, paths, keys or screenshots in results."""

import json
import sys
from pathlib import Path
from time import perf_counter

from patchright.sync_api import sync_playwright

from benchmarks.round2 import chrome_working_set


def sample(pw, path):
    browser = pw.chromium.launch(channel="chrome", args=["--enable-precise-memory-info"])
    try:
        page = browser.new_page(offline=True, viewport={"width": 1280, "height": 800})
        errors = []
        page.on("pageerror", lambda _: errors.append(True))
        session = page.context.new_cdp_session(page)
        processes = browser.new_browser_cdp_session()
        session.send("Performance.enable")

        def snapshot():
            page.wait_for_timeout(600)
            stats = {m["name"]: m["value"] for m in session.send("Performance.getMetrics")["metrics"]}
            return dict(
                ws=chrome_working_set(processes),
                heap=stats["JSHeapUsedSize"] / 2**20,
                images=page.locator("img").evaluate_all("imgs=>imgs.filter(i=>i.naturalWidth>0).length"),
            )

        result = {"blank": snapshot()}
        start = perf_counter()
        page.goto(path.resolve().as_uri(), timeout=90000)
        page.locator(".folio").first.wait_for()
        result["open"] = perf_counter() - start
        result["wall"] = snapshot()
        page.locator("#folio-switch").click()
        result["sheet"] = snapshot()
        for _ in range(3):
            page.locator("#triage-priority-btn").click()
            page.wait_for_timeout(250)
            page.locator("[data-triage=all]").click()
            page.wait_for_timeout(250)
        result["return"] = snapshot()
        assert result["wall"]["images"] and result["sheet"]["images"] and not errors
        return result
    finally:
        browser.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        for _ in range(3):
            for file in sys.argv[1:]:
                print(json.dumps(sample(pw, Path(file))), flush=True)
