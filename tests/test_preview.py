"""Watch mode only publishes complete builds."""

import os
import subprocess
from pathlib import Path

from cwm import preview


def test_watch_recovers_without_overwriting_last_build(tmp_path, monkeypatch):
    versions = iter(["first", "broken", "fixed"])
    script = tmp_path / "site/app.js"
    script.parent.mkdir()
    script.touch()
    edits = iter([1, 2])
    current = tmp_path / "current"

    def render(source, stage):
        stage.mkdir()
        (stage / "index.html").write_text("catalog")

    def bundle(*args, env, **kwargs):
        version = next(versions)
        output = Path(env["CWM_PREVIEW_DIR"])
        (output / "browser.bundle.js").write_text(version)
        if version == "broken":
            raise subprocess.CalledProcessError(1, "node")

    def edit(_):
        previous = (current / "browser.bundle.js").read_text()
        assert previous == "first"
        timestamp = next(edits)
        os.utime(script, (timestamp, timestamp))

    monkeypatch.setattr(preview, "ROOT", tmp_path)
    monkeypatch.setattr(preview, "load", object)
    monkeypatch.setattr(preview, "build_site_files", render)
    monkeypatch.setattr(preview.subprocess, "run", bundle)
    monkeypatch.setattr(preview.time, "sleep", edit)
    builds = preview.rebuilds(tmp_path)
    assert next(builds) == current
    assert next(builds) == current
    assert (current / "browser.bundle.js").read_text() == "fixed"
    assert (current / "index.html").read_text() == "catalog"
