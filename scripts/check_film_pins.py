#!/usr/bin/env python3
"""Report drift between sibling film pins in CI and current remote refs."""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_WORKFLOW = ROOT / ".github" / "workflows" / "ci.yml"


def parse_pins(workflow: Path) -> dict[str, dict[str, str]]:
    """Extract repository/ref pairs for sibling bond-* checkouts."""
    pins: dict[str, dict[str, str]] = {}
    lines = workflow.read_text(encoding="utf-8").splitlines()
    for index, line in enumerate(lines):
        match = re.match(r"\s*- name: Check out (bond-[A-Za-z0-9_-]+)\s*$", line)
        if match:
            name = match.group(1)
            if name == "bond-orchestrator":
                continue
            block = {"name": name}
            for follow in lines[index + 1 : index + 12]:
                if re.match(r"\s*- name:", follow):
                    break
                for key in ("repository", "ref", "path"):
                    m = re.match(rf"\s+{key}:\s*(\S+)\s*$", follow)
                    if m:
                        block[key] = m.group(1)
            if "repository" in block and "ref" in block:
                pins[block["repository"]] = {
                    "ref": block["ref"],
                    "path": block.get("path", name),
                }
    return pins


def _version_key(tag: str) -> tuple:
    parts = re.findall(r"\d+", tag)
    return tuple(int(part) for part in parts) if parts else (-1,)


def remote_latest(repository: str) -> tuple[str, str]:
    """Return (ref_name, sha) for the latest tag, falling back to main."""
    url = f"https://github.com/{repository}.git"
    tags = subprocess.run(
        ["git", "ls-remote", "--tags", "--refs", url],
        capture_output=True,
        text=True,
        check=False,
    )
    refs: list[tuple[str, str]] = []
    if tags.returncode == 0:
        for line in tags.stdout.splitlines():
            sha, _, ref = line.partition("\t")
            if ref.startswith("refs/tags/"):
                refs.append((ref.removeprefix("refs/tags/"), sha))
    if refs:
        tag, sha = max(refs, key=lambda item: _version_key(item[0]))
        return f"tag {tag}", sha
    heads = subprocess.run(
        ["git", "ls-remote", "--heads", url, "refs/heads/main"],
        capture_output=True,
        text=True,
        check=False,
    )
    if heads.returncode == 0:
        for line in heads.stdout.splitlines():
            sha, _, _ = line.partition("\t")
            if sha:
                return "head main", sha
    return "unavailable", ""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workflow", type=Path, default=DEFAULT_WORKFLOW)
    parser.add_argument("--no-remote", action="store_true")
    args = parser.parse_args(argv)
    pins = parse_pins(args.workflow)
    if not pins:
        print("no sibling film pins found", file=sys.stderr)
        return 1
    drifted = 0
    for repository, info in sorted(pins.items()):
        pinned = info["ref"]
        if args.no_remote:
            print(f"{repository}: pinned {pinned} ({info['path']})")
            continue
        ref_name, latest = remote_latest(repository)
        status = "ok" if latest == pinned else "DRIFT"
        if status == "DRIFT":
            drifted += 1
        print(f"{repository}: {status} pinned={pinned[:12]} {ref_name}={latest[:12] or 'unknown'}")
    return 0 if drifted == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
