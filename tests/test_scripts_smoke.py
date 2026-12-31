"""Subprocess smoke tests for the thin scripts (real execution, no mocks)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from bond_orchestrator.manuscript_variables import load_project_config


def _run_script(project_root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "scripts/run_mission.py", *args],
        cwd=project_root,
        capture_output=True,
        text=True,
        check=False,
    )


class TestRunMissionScript:
    def test_list_command(self, project_root: Path) -> None:
        result = _run_script(project_root, "list")
        assert result.returncode == 0
        assert "OPERATION_OMNIBUS" in result.stdout
        assert "goldfinger → goldeneye → no_time_to_die" in result.stdout

    def test_run_defaults_to_run_subcommand(self, project_root: Path, tmp_path: Path) -> None:
        output_dir = tmp_path / "out"
        result = _run_script(project_root, "OPERATION_SINGLET", "--output-dir", str(output_dir))
        assert result.returncode == 0
        assert "OPERATION_SINGLET — consolidated debrief" in result.stdout
        report = json.loads((output_dir / "mission_report.json").read_text())
        assert report["order"] == ["goldfinger"]
        assert (output_dir / "provenance" / "provenance.csv").exists()

    def test_run_unknown_mission_fails(self, project_root: Path) -> None:
        result = _run_script(project_root, "OPERATION_GHOST")
        assert result.returncode == 2
        assert "OPERATION_GHOST" in result.stderr

    def test_plan_command(self, project_root: Path) -> None:
        result = _run_script(project_root, "plan", "OPERATION_OMNIBUS")
        assert result.returncode == 0
        assert "OPERATION_OMNIBUS stage plan" in result.stdout
        assert "stage 3: no_time_to_die" in result.stdout
        assert "max parallelism: 1 | critical path: 3 stages" in result.stdout


class TestGenerateManuscriptVariablesScript:
    def test_resolved_sections_require_the_configured_mission(self, project_root: Path, tmp_path: Path) -> None:
        """Use the real CLI and shared report path without writing to the tracked manuscript."""
        source = project_root / "docs/manuscript"
        manuscript = tmp_path / "docs/manuscript"
        (manuscript / "resolved").mkdir(parents=True)
        shutil.copyfile(source / "config.yaml", manuscript / "config.yaml")
        files = load_project_config(tmp_path)["files"]
        assert len(files) == 9
        for name in files:
            template = Path(name).name
            shutil.copyfile(source / template, manuscript / template)
            (manuscript / name).write_bytes(b"previous")

        script = tmp_path / "scripts/generate_manuscript_variables.py"
        script.parent.mkdir()
        shutil.copyfile(project_root / "scripts" / script.name, script)

        def resolve() -> subprocess.CompletedProcess[str]:
            return subprocess.run(
                [sys.executable, str(script), "--write-resolved"],
                cwd=tmp_path,
                env={**os.environ, "PYTHONPATH": str(project_root / "src")},
                capture_output=True,
                text=True,
                check=False,
            )

        data = tmp_path / "output/data"
        tokens = data / "manuscript_variables.json"
        singlet = _run_script(project_root, "OPERATION_SINGLET", "--output-dir", str(data))
        assert singlet.returncode == 0, singlet.stderr
        rejected = resolve()
        assert rejected.returncode == 2
        assert "mission_report.json" in rejected.stderr and "OPERATION_OMNIBUS" in rejected.stderr
        assert all((manuscript / name).read_bytes() == b"previous" for name in files)
        assert not tokens.exists()

        omnibus = _run_script(project_root, "OPERATION_OMNIBUS", "--output-dir", str(data))
        assert omnibus.returncode == 0, omnibus.stderr
        accepted = resolve()
        assert accepted.returncode == 0, accepted.stderr
        variables = json.loads(tokens.read_text())
        assert variables["CONFIG_MISSION_NAME"] == "OPERATION_OMNIBUS"
        assert variables["RESULT_EXECUTION_ORDER"] == "goldfinger → goldeneye → no_time_to_die"
        for name in files:
            assert (manuscript / name).read_bytes() == (source / name).read_bytes(), name

    def test_draft_mode_writes_token_map(self, project_root: Path) -> None:
        result = subprocess.run(
            [sys.executable, "scripts/generate_manuscript_variables.py", "--allow-draft"],
            cwd=project_root,
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0
        variables = json.loads((project_root / "output" / "data" / "manuscript_variables.json").read_text())
        assert variables["CONFIG_CODENAME"] == "DAG 00"
        # config-derived tokens are always resolved; result tokens resolve when
        # output/data/mission_report.json exists and fall back to N/A otherwise
        assert "RESULT_EXECUTION_ORDER" in variables

        # Draft placeholders cannot be published to the tracked compliance copies.
        rejected = subprocess.run(
            [sys.executable, "scripts/generate_manuscript_variables.py", "--allow-draft", "--write-resolved"],
            cwd=project_root,
            capture_output=True,
            text=True,
            check=False,
        )
        assert rejected.returncode == 2
        assert "--write-resolved" in rejected.stderr and "--allow-draft" in rejected.stderr
