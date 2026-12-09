"""Load a page written by pygame-webpacker in headless chromium, let the game run
a moment with some input, fail on errors.

    pixi run -e test test
    python tests/test_page.py site --screenshot site.png
"""

import argparse
import functools
import http.server
import sys
import threading
import time
from pathlib import Path

from playwright.sync_api import sync_playwright


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def serve(directory):
    handler = functools.partial(QuietHandler, directory=str(directory))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{server.server_address[1]}/"


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("page", type=Path, help="the page directory")
    parser.add_argument("--screenshot", type=Path, help="a screenshot of the running game")
    parser.add_argument("--timeout", type=float, default=120.0, help="seconds to wait for the game")
    args = parser.parse_args()

    problems = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.on("console", lambda m: m.type == "error" and problems.append(f"console error: {m.text}"))
        page.on("pageerror", lambda error: problems.append(f"page error: {error}"))
        page.goto(serve(args.page))
        # the game runs: the loading screen is gone, the canvas has the game's size
        start = time.perf_counter()
        running = "document.getElementById('loading').hidden && document.getElementById('canvas').width > 300"
        while not page.evaluate(running) and not problems and time.perf_counter() - start < args.timeout:
            page.wait_for_timeout(200)
        if not page.evaluate(running):
            problems.append(f"not running after {time.perf_counter() - start:.0f} s")
        else:
            # frames go by while the game loop runs (the page is not frozen), with input
            box = page.locator("#canvas").bounding_box()
            page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 4)
            page.keyboard.down("ArrowDown")
            frames = page.evaluate(
                "new Promise((resolve) => { let n = 0; const count = () => { n += 1; requestAnimationFrame(count); };"
                " requestAnimationFrame(count); setTimeout(() => resolve(n), 2000); })"
            )
            page.keyboard.up("ArrowDown")
            print(f"{frames} frames in 2 s")
            if frames < 20:
                problems.append(f"only {frames} frames in 2 s")
            if args.screenshot:
                page.screenshot(path=str(args.screenshot))
        status = page.inner_text("#status")
        if status:
            problems.append(f"status: {status}")
        browser.close()
    for problem in problems:
        print(problem)
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
