"""Build a static web page (e.g. for GitHub Pages) running a pygame game.

    pygame-webpacker my_game --out site       # starts my_game/main.py
    python -m http.server -d site 8000        # open http://localhost:8000

The whole game directory is shipped (assets too) and is the working directory in
the browser. The page needs no server-side setup: python (pyjs) comes from npm and
is copied into the page, pygame-ce and other packages from emscripten-forge.
"""

import argparse
import asyncio
import gzip
import hashlib
import json
import shutil
import tarfile
import urllib.request
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import url2pathname

import rattler
from rattler.exceptions import SolverError

# pyjs and the python its packages must be built for: update together
PYJS_VERSION = "7.0.0"
PYTHON_VERSION = "3.14"
PYJS_TARBALL = f"https://registry.npmjs.org/@derthorsten/pyjs/-/pyjs-{PYJS_VERSION}.tgz"
FORGE = "https://repo.prefix.dev/emscripten-forge/6x"
CONDA_FORGE = "https://conda.anaconda.org/conda-forge"
PAGE = Path(__file__).resolve().parent / "web"
# in the pyjs runtime already
PROVIDED = {"python", "python_abi", "pyjs", "emscripten-abi"}


def _download(url):
    # the channel's storage refuses urllib's default user agent
    request = urllib.request.Request(url, headers={"User-Agent": "pygame-webpacker"})
    with urllib.request.urlopen(request) as response:
        return response.read()


def _cached(url, cache):
    path = cache / url.rsplit("/", 1)[-1]
    if not path.exists():
        print(f"downloading {url}")
        cache.mkdir(parents=True, exist_ok=True)
        path.write_bytes(_download(url))
    return path


def content_hash(data):
    return hashlib.sha256(data).hexdigest()[:16]


def solve(packages, arch, channel=None):
    """the urls of pygame-ce, `packages` (conda match specs, e.g. "numpy <3") and
    their dependencies, solved for the python and the pyjs of the page's runtime.
    Channels in order of priority: `channel` (a local one), emscripten-forge,
    conda-forge (its pure python packages)."""
    channels = [Path(channel).resolve().as_uri()] if channel else []
    specs = ["pygame-ce", f"python {PYTHON_VERSION}.*", f"pyjs =={PYJS_VERSION}", *packages]
    try:
        records = asyncio.run(rattler.solve(
            [*channels, FORGE, CONDA_FORGE], specs, platforms=[f"emscripten-{arch}", "noarch"]))
    except SolverError as error:
        raise SystemExit(f"the packages cannot be installed together:\n{error}") from None
    return sorted(r.url for r in records if r.name.normalized not in PROVIDED)


def _normalized(info):
    """no caches and hidden files, no times and owners: an unchanged game directory
    gives the same archive (same hash: the browsers keep their cached copy)"""
    name = info.name.rsplit("/", 1)[-1]
    if name == "__pycache__" or name.endswith(".pyc") or (name.startswith(".") and name != "."):
        return None
    info.mtime, info.uid, info.gid, info.uname, info.gname = 0, 0, 0, "", ""
    return info


def _package(out, path):
    """a package file copied into the page, in a dir named by its hash (pyjs caches
    packages by url, and needs the file name): its url"""
    data = Path(path).read_bytes()
    url = f"packages/{content_hash(data)}/{Path(path).name}"
    (out / url).parent.mkdir(parents=True, exist_ok=True)
    (out / url).write_bytes(data)
    return url


def copy_pyjs(out, cache, arch):
    """pyjs' dist/ and the assets of `arch` into the page: the entry module's url"""
    other = "wasm64" if arch == "wasm32" else "wasm32"
    target = out / f"pyjs-{PYJS_VERSION}"
    with tarfile.open(_cached(PYJS_TARBALL, cache), "r:gz") as tar:
        for member in tar.getmembers():
            name = member.name.removeprefix("package/")
            if member.isfile() and name.startswith(("dist/", f"assets/{arch}/")) and other not in name:
                (target / name).parent.mkdir(parents=True, exist_ok=True)
                (target / name).write_bytes(tar.extractfile(member).read())
    # (index.js: the wasm32 runtime, wasm64.js: the wasm64 one)
    return f"./pyjs-{PYJS_VERSION}/dist/{'index' if arch == 'wasm32' else arch}.js"


def copy_page(out, title):
    """index.html and main.js (its url with a content hash: no stale browser cache)"""
    main = (PAGE / "main.js").read_text()
    index = (PAGE / "index.html").read_text().replace("__TITLE__", title)
    index = index.replace('"./main.js"', f'"./main.js?v={content_hash(main.encode())}"')
    (out / "main.js").write_text(main)
    (out / "index.html").write_text(index)


def build(code, out, title=None, main="main.py", packages=(), channel=None, cache=None, arch="wasm32"):
    """write the page for the game directory `code` into `out` (recreated)"""
    code, out = Path(code).resolve(), Path(out).resolve()
    cache = Path(cache) if cache else Path.home() / ".cache" / "pygame-webpacker"
    if not (code / main).is_file():
        raise SystemExit(f"no {main} in {code}")
    if out.exists():
        if any(out.iterdir()) and not (out / "main.js").exists():
            raise SystemExit(f"{out} is not empty and not a page written by pygame-webpacker")
        shutil.rmtree(out)
    out.mkdir(parents=True)

    copy_page(out, title or code.name)
    pyjs_url = copy_pyjs(out, cache, arch)

    # the packages, solved and pinned now (no solver in the browser).
    # emscripten-forge's are loaded from there, local and conda-forge's are
    # copied into the page
    urls = []
    for url in solve(packages, arch, channel):
        if url.startswith("file:"):
            url = _package(out, url2pathname(urlparse(url).path))
        elif not url.startswith(FORGE):
            url = _package(out, _cached(url, cache))
        urls.append(url)

    # the game directory, unpacked at /app in the browser
    with gzip.GzipFile(out / "app.tar.gz", "wb", mtime=0) as gz, tarfile.open(fileobj=gz, mode="w") as tar:
        tar.add(code, arcname=".", filter=_normalized)
        # for the game's `from pygame_webpacker import set_main_loop_callback`
        tar.add(Path(__file__).parent / "__init__.py", arcname="./pygame_webpacker/__init__.py", filter=_normalized)
    app = f"app-{content_hash((out / 'app.tar.gz').read_bytes())}.tar.gz"
    (out / "app.tar.gz").rename(out / app)

    config = {"pyjs": pyjs_url, "urls": urls, "app": app, "main": main}
    (out / "config.json").write_text(json.dumps(config, indent=2))
    print(f"page for {code.name} ({main}) written to {out}")


def main():
    parser = argparse.ArgumentParser(prog="pygame-webpacker", description=__doc__.splitlines()[0])
    parser.add_argument("code", type=Path, help="the game directory (shipped as a whole)")
    parser.add_argument("--out", type=Path, required=True, help="the page directory (recreated)")
    parser.add_argument("--title", help="the page title (default: the name of the game directory)")
    parser.add_argument("--main", default="main.py", help="the file that is started (default: main.py)")
    parser.add_argument("--packages", nargs="*", default=[],
                        help="more packages, e.g. numpy or \"numpy <3\": from emscripten-forge, pure "
                        "python ones also from conda-forge (solved and pinned at build time)")
    parser.add_argument("--channel", type=Path,
                        help="a local channel that comes first, e.g. a rattler-build output dir "
                        "with a pygame-ce of your own")
    parser.add_argument("--cache", type=Path, help="download cache (default: ~/.cache/pygame-webpacker)")
    parser.add_argument("--arch", choices=["wasm32", "wasm64"], default="wasm32",
                        help="the WebAssembly architecture (wasm64: memory64, newer browsers)")
    build(**vars(parser.parse_args()))


if __name__ == "__main__":
    main()
