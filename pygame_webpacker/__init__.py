"""pygame-webpacker: a static web page from a pygame game (the tool: pack.py).

This file is also shipped with the game, for `set_main_loop_callback`.
"""

import sys
import traceback
from time import perf_counter

try:
    import pyjs
except ImportError:
    pyjs = None

__version__ = "0.1.0"

# a frame of set_main_loop_callback runs (the page: flip() must not wait there)
in_frame = False


def set_main_loop_callback(func):
    """Call `func(dt)` once per frame, until it returns False.

    Natively this loops and returns when the loop ended. In the browser it
    returns at once: the frames come from the browser (requestAnimationFrame),
    in every browser. An error in a frame stops the loop there.
    """
    last_t = perf_counter()
    if pyjs is None:
        while True:
            now = perf_counter()
            if func(now - last_t) is False:
                return
            last_t = now

    def frame(_):
        global in_frame
        nonlocal last_t
        now = perf_counter()
        in_frame = True
        try:
            if func(now - last_t) is False:
                pyjs.cancel_main_loop()
        except Exception:
            pyjs.cancel_main_loop()
            text = traceback.format_exc()
            print(text, file=sys.stderr)
            pyjs.js.globalThis.pygameError(text)  # shown by the page
        finally:
            in_frame = False
        last_t = now

    pyjs.set_main_loop_callback(frame, 0)
