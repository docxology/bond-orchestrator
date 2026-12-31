"""Tests for manuscript {{TOKEN}} hydration from config.yaml + mission report."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
import yaml

from bond_orchestrator.manuscript_variables import REPORT_RELATIVE_PATH, generate_variables, write_resolved_sections
from bond_orchestrator.missions import OPERATION_DIAMOND, OPERATION_OMNIBUS
from bond_orchestrator.provenance import write_mission_report
from bond_orchestrator.runner import MissionRunner

MINIMAL_CONFIG = """\
identity:
  name: "BOND-ORCHESTRATOR"
  codename: "DAG 00"
paper:
  title: "BOND-ORCHESTRATOR: A Deterministic Mission DAG Runner"
  subtitle: "Test subtitle"
  version: "2.5.2"
authors:
  - name: "Daniel Ari Friedman"
    orcid: "0000-0001-6232-9096"
mission:
  name: "OPERATION_OMNIBUS"
  packages: [goldfinger, goldeneye, no_time_to_die]
  phases: [brief, recon, plan, execute, debrief]
  retry:
    max_attempts: 1
"""

TOKEN_PATTERN = re.compile(r"\{\{([A-Z0-9_]+)\}\}")


def _make_project(tmp_path: Path) -> Path:
    """A fake project root with a minimal manuscript/config.yaml."""
    project = tmp_path / "project"
    (project / "docs" / "manuscript").mkdir(parents=True)
    (project / "docs" / "manuscript" / "config.yaml").write_text(MINIMAL_CONFIG)
    return project


class TestDraftFallbacks:
    def test_config_tokens_resolved_without_report(self, tmp_path) -> None:
        project = _make_project(tmp_path)
        variables = generate_variables(project, require_outputs=False)
        assert variables["CONFIG_TITLE"].startswith("BOND-ORCHESTRATOR")
        assert variables["CONFIG_CODENAME"] == "DAG 00"
        assert variables["CONFIG_IDENTITY"] == "BOND-ORCHESTRATOR"
        assert variables["CONFIG_MISSION_NAME"] == "OPERATION_OMNIBUS"
        assert variables["CONFIG_NUM_PACKAGES"] == "3"
        assert variables["CONFIG_PACKAGE_CHAIN"] == "goldfinger → goldeneye → no_time_to_die"
        assert "brief" in variables["CONFIG_PHASES"]
        assert variables["RESULT_EXECUTION_ORDER"] == "N/A"

    def test_strict_mode_requires_report(self, tmp_path) -> None:
        project = _make_project(tmp_path)
        with pytest.raises(FileNotFoundError, match="mission_report.json"):
            generate_variables(project, require_outputs=True)


class TestWithReport:
    def _project_with_report(self, tmp_path: Path) -> Path:
        project = _make_project(tmp_path)
        report_dir = project / "output" / "data"
        report_dir.mkdir(parents=True)
        (report_dir / "mission_report.json").write_text(
            json.dumps(
                {
                    "order": ["goldfinger", "goldeneye", "no_time_to_die"],
                    "executions": [{"action": "a"}] * 6,
                    "debriefs": [
                        {"verdict": "pass"},
                        {"verdict": "pass"},
                        {"verdict": "pass"},
                    ],
                }
            )
        )
        return project

    def test_result_tokens_resolved(self, tmp_path) -> None:
        variables = generate_variables(self._project_with_report(tmp_path))
        assert variables["RESULT_EXECUTION_ORDER"] == ("goldfinger → goldeneye → no_time_to_die")
        assert variables["RESULT_NUM_STEPS"] == "6"
        assert variables["RESULT_ALL_VERDICTS_PASS"] == "PASS"

    def test_stage_and_retry_tokens_resolved(self, tmp_path) -> None:
        project = _make_project(tmp_path)
        report_dir = project / "output" / "data"
        report_dir.mkdir(parents=True)
        (report_dir / "mission_report.json").write_text(
            json.dumps(
                {
                    "order": ["goldfinger", "goldeneye", "no_time_to_die"],
                    "executions": [{"action": "a"}] * 6,
                    "debriefs": [{"verdict": "pass"}] * 3,
                    "retries": [{"package_id": "goldfinger", "phase": "execute", "attempts": 3}],
                    "stage_plan": {
                        "mission_name": "OPERATION_OMNIBUS",
                        "stages": [
                            {"index": 1, "packages": ["goldfinger"]},
                            {"index": 2, "packages": ["goldeneye"]},
                            {"index": 3, "packages": ["no_time_to_die"]},
                        ],
                        "max_parallelism": 1,
                        "critical_path_length": 3,
                    },
                }
            )
        )
        variables = generate_variables(project)
        assert variables["RESULT_NUM_STAGES"] == "3"
        assert variables["RESULT_MAX_PARALLELISM"] == "1"
        assert variables["RESULT_CRITICAL_PATH_LENGTH"] == "3"
        assert variables["RESULT_STAGE_PLAN"] == "1: goldfinger | 2: goldeneye | 3: no_time_to_die"
        assert variables["RESULT_RETRY_COUNT"] == "1"

    def test_handoff_tokens_render_measured_recon_outputs(self, tmp_path) -> None:
        """§3's DAG hand-off evidence is generated from the run, not typed."""
        project = _make_project(tmp_path)
        report_dir = project / "output" / "data"
        report_dir.mkdir(parents=True)
        (report_dir / "mission_report.json").write_text(
            json.dumps(
                {
                    "mission": {
                        "name": "OPERATION_OMNIBUS",
                        "packages": [
                            {"id": "goldfinger", "depends_on": []},
                            {"id": "goldeneye", "depends_on": ["goldfinger"]},
                            {"id": "no_time_to_die", "depends_on": ["goldeneye"]},
                        ],
                    },
                    "order": ["goldfinger", "goldeneye", "no_time_to_die"],
                    "executions": [],
                    "debriefs": [{"verdict": "pass"}],
                    "recon": [
                        {"package_id": "goldfinger", "outputs": {"market_index": "0.92"}},
                        {"package_id": "goldeneye", "outputs": {"emp_shield_rating": "0.87"}},
                        {"package_id": "no_time_to_die", "outputs": {}},
                    ],
                }
            )
        )
        variables = generate_variables(project)
        assert variables["RESULT_NUM_HANDOFF_EDGES"] == "2"
        assert variables["RESULT_HANDOFF_SUMMARY"] == (
            "goldfinger → goldeneye: market_index=0.92; goldeneye → no_time_to_die: emp_shield_rating=0.87"
        )

    def test_handoff_edge_without_outputs_renders_bare(self, tmp_path) -> None:
        """An edge whose upstream produced nothing still appears, without a payload."""
        project = _make_project(tmp_path)
        report_dir = project / "output" / "data"
        report_dir.mkdir(parents=True)
        (report_dir / "mission_report.json").write_text(
            json.dumps(
                {
                    "mission": {
                        "name": "M",
                        "packages": [
                            {"id": "a", "depends_on": []},
                            {"id": "b", "depends_on": ["a"]},
                        ],
                    },
                    "order": ["a", "b"],
                    "executions": [],
                    "debriefs": [{"verdict": "pass"}],
                    "recon": [{"package_id": "a", "outputs": {}}],
                }
            )
        )
        variables = generate_variables(project)
        assert variables["RESULT_HANDOFF_SUMMARY"] == "a → b"

    def test_dependency_free_mission_reports_no_handoff_edges(self, tmp_path) -> None:
        project = _make_project(tmp_path)
        report_dir = project / "output" / "data"
        report_dir.mkdir(parents=True)
        (report_dir / "mission_report.json").write_text(
            json.dumps(
                {
                    "mission": {"name": "M", "packages": [{"id": "a", "depends_on": []}]},
                    "order": ["a"],
                    "executions": [],
                    "debriefs": [{"verdict": "pass"}],
                    "recon": [{"package_id": "a", "outputs": {"k": "v"}}],
                }
            )
        )
        variables = generate_variables(project)
        assert variables["RESULT_NUM_HANDOFF_EDGES"] == "0"
        assert variables["RESULT_HANDOFF_SUMMARY"] == "none"

    def test_config_retry_token(self, tmp_path) -> None:
        project = _make_project(tmp_path)
        (project / "docs" / "manuscript" / "config.yaml").write_text(
            MINIMAL_CONFIG.replace(
                "retry:\n    max_attempts: 1",
                "retry:\n    max_attempts: 3",
            )
        )
        variables = generate_variables(project, require_outputs=False)
        assert variables["CONFIG_RETRY_MAX_ATTEMPTS"] == "3"

    def test_stage_tokens_fallback_to_na_without_report(self, tmp_path) -> None:
        variables = generate_variables(_make_project(tmp_path), require_outputs=False)
        assert variables["RESULT_NUM_STAGES"] == "N/A"
        assert variables["RESULT_MAX_PARALLELISM"] == "N/A"
        assert variables["RESULT_CRITICAL_PATH_LENGTH"] == "N/A"
        assert variables["RESULT_STAGE_PLAN"] == "N/A"
        assert variables["RESULT_RETRY_COUNT"] == "N/A"
        assert variables["RESULT_NUM_HANDOFF_EDGES"] == "N/A"
        assert variables["RESULT_HANDOFF_SUMMARY"] == "N/A"

    def test_failing_verdict_reports_fail(self, tmp_path) -> None:
        project = _make_project(tmp_path)
        report_dir = project / "output" / "data"
        report_dir.mkdir(parents=True)
        (report_dir / "mission_report.json").write_text(
            json.dumps(
                {
                    "order": ["goldfinger"],
                    "executions": [],
                    "debriefs": [{"verdict": "fail"}],
                }
            )
        )
        variables = generate_variables(project)
        assert variables["RESULT_ALL_VERDICTS_PASS"] == "FAIL"


class TestResolvedSections:
    @pytest.fixture
    def project(self, tmp_path: Path, omnibus_runner: MissionRunner) -> Path:
        """Start with a real report and a previous tracked copy."""
        root = _make_project(tmp_path)
        manuscript = root / "docs" / "manuscript"
        (manuscript / "config.yaml").write_text(MINIMAL_CONFIG + "files: [resolved/00_abstract.md]\n")
        (manuscript / "00_abstract.md").write_text("{{RESULT_ALL_VERDICTS_PASS}}")
        (manuscript / "resolved").mkdir()
        (manuscript / "resolved" / "00_abstract.md").write_bytes(b"previous")
        write_mission_report(omnibus_runner.run(OPERATION_OMNIBUS), root / REPORT_RELATIVE_PATH)
        return root

    def test_incomplete_evidence_cannot_replace_sections(self, project: Path) -> None:
        path = project / REPORT_RELATIVE_PATH
        report = json.loads(path.read_text())
        mission = report["mission"]
        order = report["order"]
        debriefs = report["debriefs"]
        for invalid in (
            None,
            {},
            {**report, "mission": {**mission, "name": "OPERATION_SINGLET"}},
            {**report, "mission": {**mission, "packages": mission["packages"][:-1]}},
            {**report, "order": order[:-1]},
            {**report, "order": order[::-1]},
            {**report, "stage_plan": None},
            {**report, "executions": None},
            {**report, "executions": []},
            {**report, "retries": [{"package_id": "spectre"}]},
            {**report, "recon": [{**report["recon"][0], "outputs": None}, *report["recon"][1:]]},
            {**report, "debriefs": []},
            {**report, "debriefs": debriefs[:-1]},
            {**report, "debriefs": [debriefs[1], *debriefs[1:]]},
            {**report, "debriefs": [{**debriefs[0], "verdict": ""}, *debriefs[1:]]},
        ):
            path.write_text(json.dumps(invalid))
            with pytest.raises(ValueError, match="mission_report.json"):
                write_resolved_sections(project)
            assert (project / "docs/manuscript/resolved/00_abstract.md").read_bytes() == b"previous"

    @pytest.mark.parametrize(
        "invalid", ["mission: null\n", MINIMAL_CONFIG.replace("goldeneye", "spectre")], ids=["missing", "mismatched"]
    )
    def test_configured_package_list_must_match(self, project: Path, invalid: str) -> None:
        config = project / "docs/manuscript/config.yaml"
        config.write_text(invalid + "files: [resolved/00_abstract.md]\n")
        with pytest.raises(ValueError, match="config.yaml"):
            write_resolved_sections(project)
        assert (project / "docs/manuscript/resolved/00_abstract.md").read_bytes() == b"previous"

    def test_execution_order_can_differ_from_declaration(self, project: Path, diamond_runner: MissionRunner) -> None:
        config = project / "docs/manuscript/config.yaml"
        data = yaml.safe_load(config.read_text())
        data["mission"].update(name=OPERATION_DIAMOND.name, packages=list(OPERATION_DIAMOND.package_ids()))
        config.write_text(yaml.safe_dump(data))
        report = diamond_runner.run(OPERATION_DIAMOND)
        assert report.order != OPERATION_DIAMOND.package_ids()
        write_mission_report(report, project / REPORT_RELATIVE_PATH)
        variables = write_resolved_sections(project)
        assert variables["RESULT_EXECUTION_ORDER"] == " → ".join(report.order)

    def test_nonpassing_evidence_is_preserved(self, project: Path) -> None:
        path = project / REPORT_RELATIVE_PATH
        report = json.loads(path.read_text())
        report["debriefs"][0]["verdict"] = "conditional"
        path.write_text(json.dumps(report))
        variables = write_resolved_sections(project)
        assert variables["RESULT_ALL_VERDICTS_PASS"] == "FAIL"
        assert (project / "docs/manuscript/resolved/00_abstract.md").read_text() == "FAIL"

    def test_invalid_later_path_cannot_overwrite_template_or_earlier_copy(self, project: Path) -> None:
        manuscript = project / "docs/manuscript"
        config = manuscript / "config.yaml"
        config.write_text(MINIMAL_CONFIG + "files: [resolved/00_abstract.md, 00_abstract.md]\n")
        with pytest.raises(ValueError, match="resolved/"):
            write_resolved_sections(project)
        assert (manuscript / "00_abstract.md").read_text() == "{{RESULT_ALL_VERDICTS_PASS}}"
        assert (manuscript / "resolved/00_abstract.md").read_bytes() == b"previous"


class TestLiveCrossReference:
    def test_all_manuscript_tokens_are_generated(self, project_root: Path) -> None:
        """Every {{TOKEN}} referenced in manuscript sections must be generated.

        SYNTAX.md, AGENTS.md, and README.md are reference manuals that
        illustrate tokens with literal ``{{VARIABLE}}`` placeholders, so they
        are excluded from the scan; rendered sections (00_* .. 99_*) are
        scanned.
        """
        generated = generate_variables(project_root, require_outputs=False)
        manuscript_dir = project_root / "docs" / "manuscript"
        referenced: set[str] = set()
        for path in sorted(manuscript_dir.glob("*.md")):
            if path.name in ("SYNTAX.md", "AGENTS.md", "README.md"):
                continue
            referenced.update(TOKEN_PATTERN.findall(path.read_text()))
        # Non-vacuity: an empty reference set would make the assertion below
        # pass without checking anything.
        assert len(referenced) > 10, f"only {len(referenced)} tokens found; the gate would be near-vacuous"
        missing = sorted(referenced - set(generated))
        assert missing == [], f"manuscript tokens without generators: {missing}"

    def test_counts_links_survive_resolution(self, project_root: Path) -> None:
        """Check both the templates and the tracked copies against the same evidence."""
        manuscript = project_root / "docs" / "manuscript"
        evidence = project_root / "docs" / "_generated" / "COUNTS.md"
        assert evidence.is_file()
        for name in ("05_experimental_setup.md", "06_reproducibility.md"):
            for path in (manuscript / name, manuscript / "resolved" / name):
                links = re.findall(r"\]\(([^)]+/COUNTS\.md)\)", path.read_text(encoding="utf-8"))
                assert [(path.parent / link).resolve() for link in links] == [evidence.resolve()]

    def test_section_5_4_surface_tokens_match_the_mission_registry(self, project_root: Path) -> None:
        """§5.4's table values are the registry's, hand-checked against it.

        The oracle is the declared mission registry read directly, not the
        token producer: OMNIBUS is a 3-package serial chain (2 edges, 3 stages,
        no concurrency), DIAMOND is 3 packages with two roots joining one sink
        (2 edges, 2 stages, width 2), SINGLET is one package with no edges.
        """
        generated = generate_variables(project_root, require_outputs=False)
        expected = {
            "SURFACE_OPERATION_OMNIBUS_PACKAGES": "3",
            "SURFACE_OPERATION_OMNIBUS_HANDOFF_EDGES": "2",
            "SURFACE_OPERATION_OMNIBUS_STAGES": "3",
            "SURFACE_OPERATION_OMNIBUS_MAX_PARALLELISM": "1",
            "SURFACE_OPERATION_OMNIBUS_CRITICAL_PATH": "3",
            "SURFACE_OPERATION_DIAMOND_PACKAGES": "3",
            "SURFACE_OPERATION_DIAMOND_HANDOFF_EDGES": "2",
            "SURFACE_OPERATION_DIAMOND_STAGES": "2",
            "SURFACE_OPERATION_DIAMOND_MAX_PARALLELISM": "2",
            "SURFACE_OPERATION_DIAMOND_CRITICAL_PATH": "2",
            "SURFACE_OPERATION_SINGLET_PACKAGES": "1",
            "SURFACE_OPERATION_SINGLET_HANDOFF_EDGES": "0",
            "SURFACE_OPERATION_SINGLET_STAGES": "1",
            "SURFACE_OPERATION_SINGLET_MAX_PARALLELISM": "1",
            "SURFACE_OPERATION_SINGLET_CRITICAL_PATH": "1",
        }
        assert {key: generated[key] for key in expected} == expected

    def test_section_5_4_reads_its_numbers_from_tokens_only(self, project_root: Path) -> None:
        """§5.1 says no metric is hand-authored; §5.4's table must obey it.

        Every table cell in §5.4 is either a token reference or non-numeric
        text. A bare digit in a data row is the exact defect this replaces.
        """
        section = (project_root / "docs" / "manuscript" / "05_experimental_setup.md").read_text()
        rows = [
            line
            for line in section.splitlines()
            if line.startswith("| `OPERATION_")  # data rows of the mission-surface table
        ]
        assert len(rows) == 3, f"expected 3 mission-surface rows, found {len(rows)}"
        for row in rows:
            without_tokens = TOKEN_PATTERN.sub("", row)
            assert not any(char.isdigit() for char in without_tokens), f"hand-authored number in §5.4 row: {row}"
