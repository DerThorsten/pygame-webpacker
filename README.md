# pygame-webpacker

> **Deprecated:** pygame-webpacker is no longer developed. Use
> [pyjs-pack](https://github.com/DerThorsten/pyjs-pack) instead, with
> `dependencies = ["pygame-ce"]` and `pre-main = "pygame"` in
> `[tool.pyjs-pack]` of your `pyproject.toml`. Note that pyjs-pack does not
> suspend a blocking game loop (no JSPI): use
> `pyjs.set_main_loop_callback(frame)` or an `async def main()`.

Build a static web page from a [pygame](https://pyga.me) game, e.g. for GitHub
Pages. The game runs in the browser with
[pyjs](https://github.com/emscripten-forge/pyjs) and the `pygame-ce` of
[emscripten-forge](https://emscripten-forge.org).

```bash
pip install pygame-webpacker
pygame-webpacker my_game --out site      # starts my_game/main.py
python -m http.server -d site 8000       # open http://localhost:8000
```

The whole game directory is shipped (assets too) and is the working directory in
the browser. `site/` is all static files: put it on any web server.

![the example: pong](https://github.com/DerThorsten/pygame-webpacker/raw/main/screenshot.png)

## Your game

A game loop that never returns would freeze a web page. The ways around it:

**A frame function** (every browser, and natively; see
[examples/pong/main.py](https://github.com/DerThorsten/pygame-webpacker/blob/main/examples/pong/main.py)): natively it is called in a loop,
in the browser the browser calls it.

```python
import sys

def frame(_=None):      # return False to end the game
    ...
    pygame.display.flip()

if sys.platform == "emscripten":
    import pyjs
    pyjs.set_main_loop_callback(frame)
else:
    while frame() is not False:
        pass
```

The game imports nothing from pygame-webpacker: it is only the tool that builds
the page.

`frame` can also be an `async def`: the page then awaits it once per browser
frame, and the frame can await things itself.

**An async entry point**: a main file with a top level `async def main()` is run
with `__name__ == "__async_main__"` and `main()` is scheduled on the event loop
of pyjs, which is always running. The same file runs natively with
`asyncio.run(main())` (see
[examples/async/main.py](https://github.com/DerThorsten/pygame-webpacker/blob/main/examples/async/main.py)):

```python
import asyncio, sys

async def frame(dt=0.0):
    ...

async def main():
    await load_things()             # anything awaitable before the game starts
    if sys.platform == "emscripten":
        import pyjs
        pyjs.set_main_loop_callback(frame)
    else:
        while await frame() is not False:
            await asyncio.sleep(1 / 60)

if __name__ == "__main__":
    asyncio.run(main())
```

**A plain `while running:` loop**, unchanged: `pygame.display.flip()` /
`update()` and `pygame.time.wait()` / `delay()` give the browser its turn. This
needs a browser with JSPI (JavaScript Promise Integration): current Chrome, Edge
and Firefox.

**A coroutine** (every browser, and natively), as for
[pygbag](https://github.com/pygame-web/pygbag):

```python
import asyncio

async def main():
    while running:
        ...
        pygame.display.flip()
        await asyncio.sleep(0)

asyncio.run(main())
```

Limits of pygame-ce in the browser: images, sounds and fonts are loaded from
paths, not from file objects; `pygame.freetype` does not work (`pygame.font` does);
no threads; MIDI music only if the game brings a `timidity.cfg` and its instrument
patches. A browser plays sound only after the first key press or click.

## Options

| | |
|---|---|
| `--out DIR` | the page directory (recreated) |
| `--title TITLE` | the page title (default: the name of the game directory) |
| `--main FILE` | the file that is started (default: `main.py`) |
| `--packages A B` | more packages, e.g. `numpy` or `"numpy <3"`: from emscripten-forge, pure python ones also from conda-forge. They are solved together with pygame-ce at build time |
| `--channel DIR` | a local channel that comes first, e.g. a rattler-build output dir with a pygame-ce of your own |
| `--arch wasm32\|wasm64` | the WebAssembly architecture (default: `wasm32`) |

## GitHub Pages

[.github/workflows/pages.yml](https://github.com/DerThorsten/pygame-webpacker/blob/main/.github/workflows/pages.yml) builds the page of the
example with these two lines and publishes it (repository settings: Pages, source
"GitHub Actions"):

```yaml
- run: pip install pygame-webpacker
- run: pygame-webpacker my_game --out site
```

## Development

With [pixi](https://pixi.sh):

```bash
pixi run start          # the example, natively
pixi run serve          # build its page (site/) and serve it on http://localhost:8000
pixi run -e test test   # the page in headless chromium
```
