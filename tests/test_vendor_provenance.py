"""The copy under ``vendor/`` is a dependency, not a fork.

It must match its recorded provenance.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_vendored_copies_match_their_provenance(tmp_path: Path) -> None:
    """A change inside ``vendor/`` splits the copy from upstream; this fails."""
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "vendor.py"), "--check"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    _check_documentation_refresh(tmp_path, "bond-api", ("TODO.md",))


def _check_documentation_refresh(tmp_path: Path, package: str, documents: tuple[str, ...]) -> None:
    """A fresh copy must reproduce the linked docs and both provenance files."""
    original = ROOT / "vendor" / package
    record = json.loads((original / "PROVENANCE.json").read_text(encoding="utf-8"))
    assert set(documents) <= set(record["copied_paths"])
    assert set(documents) <= record["sha256"].keys()

    # Exercise the real CLI against an isolated source and an empty destination.
    script = tmp_path / package / "scripts" / "vendor.py"
    script.parent.mkdir(parents=True)
    shutil.copyfile(ROOT / "scripts" / "vendor.py", script)
    source = shutil.copytree(
        original,
        tmp_path / "upstream" / package,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.egg-info", "build", "PROVENANCE.json", "VENDOR.md"),
    )
    refresh = [
        sys.executable,
        str(script),
        "--refresh",
        "--package",
        package,
        "--from",
        str(source),
        "--sha",
        record["sha"],
    ]
    subprocess.run(refresh, check=True)
    copy = script.parents[1] / "vendor" / package
    for name in (*documents, "PROVENANCE.json", "VENDOR.md"):
        assert (copy / name).read_bytes() == (original / name).read_bytes()

    # An old destination must never mask missing upstream documentation.
    missing = documents[0]
    (source / missing).unlink()
    result = subprocess.run(refresh, capture_output=True, text=True)
    assert result.returncode != 0 and "missing required documentation" in result.stderr

    # Re-sealing the checker must also refuse incomplete documentation records.
    record["copied_paths"].remove(missing)
    (copy / "PROVENANCE.json").write_text(json.dumps(record), encoding="utf-8")
    for mode in ("--check", "--refresh"):
        result = subprocess.run([sys.executable, str(script), mode], capture_output=True, text=True)
        assert result.returncode != 0 and missing in result.stdout + result.stderr
