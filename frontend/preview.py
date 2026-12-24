"""Run with uv run python frontend/preview.py and refresh the browser after edits."""

import os
import shutil
import subprocess
import threading
import time
import traceback
from argparse import ArgumentParser
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory

from cwm import ROOT
from cwm.build import build_site_files, load


class PreviewHandler(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def revision(*patterns):
    return {p: p.stat().st_mtime_ns for pattern in patterns for p in ROOT.glob(pattern) if p.is_file()}


def watch(directory):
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
                    print("Preview ready. Refresh the browser.", flush=True)
        except Exception:
            traceback.print_exc()
        time.sleep(0.75)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8001)
    with TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        handler = partial(PreviewHandler, directory=root / "current")
        with ThreadingHTTPServer(("127.0.0.1", parser.parse_args().port), handler) as server:
            print(f"http://127.0.0.1:{server.server_port}", flush=True)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                watch(root)
            except KeyboardInterrupt:
                server.shutdown()
