// Starts a pygame game with pyjs. config.json is written by pygame-webpacker:
// what to load (pyjs, the packages, the game directory) and the file to start.

const $ = (id) => document.getElementById(id);

// one browser frame: what a game waits for in pygame.display.flip() (SETUP)
globalThis.pygameNextFrame = () => new Promise((resolve) => requestAnimationFrame(resolve));

/** the canvas scaled to the page, its aspect kept (the game sets its resolution:
 * pygame.display.set_mode). SDL maps the mouse by the element's css size. */
function fitCanvas() {
  const stage = $("stage");
  const canvas = $("canvas");
  const layout = () => {
    if (!canvas.width || !canvas.height) return;
    const scale = Math.min(stage.clientWidth / canvas.width, stage.clientHeight / canvas.height);
    canvas.style.width = `${Math.floor(canvas.width * scale)}px`;
    canvas.style.height = `${Math.floor(canvas.height * scale)}px`;
  };
  new ResizeObserver(layout).observe(stage);
  new MutationObserver(layout).observe(canvas, { attributes: true, attributeFilter: ["width", "height", "style"] });
}

/** python: the game directory is unpacked at /app (working dir, on sys.path).
 *
 * A pygame game is a loop that never returns, which would freeze the page. So
 * pygame.display.flip() / update() and pygame.time.wait() / delay() give the
 * browser its turn: the python stack is suspended (JSPI, pyjs.run_sync) until
 * the next frame. Browsers without JSPI need the game written as a coroutine,
 * with `await asyncio.sleep(0)` in its loop and started by asyncio.run(main())
 * (the same as for pygbag). */
const SETUP = `
import asyncio, os, runpy, sys, traceback
import pyjs
sys.path.insert(0, "/app")
os.chdir("/app")
pyjs.set_canvas(pyjs.js.document.getElementById("canvas"))
import pygame

def _in_coroutine():
    try:
        return asyncio.current_task() is not None
    except RuntimeError:
        return False

_in_frame = False
_set_main_loop_callback = pyjs.set_main_loop_callback

def _main_loop_callback(function, fps=0):
    # the game's frame function, called by the browser: False or an error ends it
    def frame(dt):
        global _in_frame
        _in_frame = True
        try:
            if function(dt) is False:
                pyjs.cancel_main_loop()
        except Exception:
            pyjs.cancel_main_loop()
            text = traceback.format_exc()
            print(text, file=sys.stderr)
            pyjs.js.globalThis.pygameError(text)
        finally:
            _in_frame = False
    _set_main_loop_callback(frame, fps)

pyjs.set_main_loop_callback = _main_loop_callback

def _pause(awaitable):
    # (in a frame of pyjs.set_main_loop_callback: the browser calls the next one)
    if _in_frame:
        return
    if pyjs.can_run_sync():
        pyjs.run_sync(awaitable)
    elif not _in_coroutine():
        raise RuntimeError(
            "This browser cannot pause a running game loop (no JSPI). Use a current Chrome, Edge "
            "or Firefox, or give the game's frame function to pyjs.set_main_loop_callback, or write "
            "it as a coroutine: 'await asyncio.sleep(0)' in the loop, started with asyncio.run(main())."
        )

def _then_next_frame(function):
    def wrapper(*args, **kwargs):
        result = function(*args, **kwargs)
        _pause(pyjs.js.globalThis.pygameNextFrame())
        return result
    return wrapper

def _wait(milliseconds):
    _pause(asyncio.sleep(milliseconds / 1000))
    return milliseconds

pygame.display.flip = _then_next_frame(pygame.display.flip)
pygame.display.update = _then_next_frame(pygame.display.update)
pygame.time.wait = pygame.time.delay = _wait
# (asyncio.run refuses to start: the browser's event loop always runs)
asyncio.run = lambda main, **_: asyncio.get_event_loop().run_until_complete(main)

def _pygame_run(entry):
    sys.argv = [entry]
    try:
        runpy.run_path(entry, run_name="__main__")
    except SystemExit:
        pass
`;

async function main() {
  const config = await (await fetch("config.json", { cache: "no-cache" })).json();
  const absolute = (url) => new URL(url, location.href).href;
  fitCanvas();

  const { initializePyjsRuntime } = await import(absolute(config.pyjs));
  const pyjs = await initializePyjsRuntime({
    urls: config.urls.map(absolute),
    archives: [{ url: absolute(config.app), path: "/app", cache: true }],
    onProgress: ({ item, phase, done, total }) => {
      $("loading-step").textContent = `${phase} ${item.split("/").pop()}…`;
      if (phase === "download" && total) $("loading-bar").style.width = `${Math.round((100 * done) / total)}%`;
    },
  });
  globalThis.pyjs = pyjs; // for the browser console
  // an error in a frame of pyjs.set_main_loop_callback (SETUP)
  globalThis.pygameError = (text) => { $("status").textContent = text; };

  await pyjs.runPythonAsync(SETUP);
  $("loading").hidden = true;
  $("canvas").focus({ preventScroll: true }); // keys go to the game
  pyjs.saveBytecode(); // faster start on the next visit
  // (callPromising: python that may be suspended, see SETUP)
  await pyjs.globals.get("_pygame_run").callPromising(config.main);
}

main().catch((e) => {
  console.error(e);
  $("loading").hidden = true;
  $("status").textContent = String(e?.message ?? e);
});
