"""Local static server and atomic frontend rebuilds for cwm preview --watch."""

import os
import shutil
import subprocess
import threading
import time
import traceback
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory

from cwm import ROOT
from cwm.build import build_site_files, load
from cwm.errors import CwmError


class PreviewHandler(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def revision(*patterns):
    return {p: p.stat().st_mtime_ns for pattern in patterns for p in ROOT.glob(pattern) if p.is_file()}


def rebuilds(directory):
    source = loaded = rendered = previous = None
    current = directory / "current"
    while True:
        try:
            data = revision("data/**/*.yaml", "data/metrics.json", "CITATION.cff")
            pages = revision("templates/**/*.j2", "site/fonts/*", "site/*.svg", "site/*.png")
            scripts = revision("site/*.js", "site/*.css", "frontend/*.js", "frontend/build.mjs")
            state = data, pages, scripts
            if state != previous:
                previous = state
                if data != loaded:
                    source = load()
                    loaded = data
                # Only publish a complete build. Never write through a link to a live bundle.
                with TemporaryDirectory(dir=directory) as tmp:
                    stage = Path(tmp) / "site"
                    if current.exists() and (data, pages) == rendered:
                        shutil.copytree(
                            current,
                            stage,
                            copy_function=os.link,
                            ignore=shutil.ignore_patterns("browser.bundle.*", "query-editor.licenses.txt"),
                        )
                    else:
                        build_site_files(source, stage)
                    subprocess.run(
                        ["node", "frontend/build.mjs"],
                        cwd=ROOT,
                        check=True,
                        env={**os.environ, "CWM_PREVIEW_DIR": str(stage)},
                    )
                    old = current.resolve() if current.exists() else None
                    target = directory / ("b" if old == directory / "a" else "a")
                    stage.rename(target)
                    link = directory / "next"
                    link.symlink_to(target, target_is_directory=True)
                    link.replace(current)
                    rendered = data, pages
                    if old:
                        shutil.rmtree(old)
                yield current
        except Exception as exc:
            if rendered is None:
                raise CwmError(f"Initial preview build failed: {exc}") from exc
            traceback.print_exc()
        time.sleep(0.75)


def watch_site(root, port):
    if not (ROOT / "frontend/node_modules/esbuild").is_dir():
        raise CwmError("Run npm --prefix frontend ci before using --watch")
    builds = rebuilds(root)
    serve_site(next(builds), port, builds)


def serve_site(directory, port, builds=None):
    if not (directory / "index.html").is_file():
        raise CwmError("Run cwm build first")
    handler = partial(PreviewHandler, directory=directory)
    with ThreadingHTTPServer(("127.0.0.1", port), handler) as server:
        print(f"http://127.0.0.1:{server.server_port}", flush=True)
        if builds is None:
            server.serve_forever()
            return
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            for _ in builds:
                print("Preview ready. Refresh the browser.", flush=True)
        except KeyboardInterrupt:
            pass
        finally:
            server.shutdown()
