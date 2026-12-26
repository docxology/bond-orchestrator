"""Real film binding: run orchestrator missions against REAL bond-api film packages.

These tests exercise the consolidation path: film packages built to the
frozen ``bond_api`` protocol are discovered from their own ``src/`` dirs,
adapted to the orchestrator contract, and driven through the real
:class:`~bond_orchestrator.runner.MissionRunner` (DAG order, checkpoint/
resume, provenance).  Zero mocks: the films are real packages with real
domain cores.

The canonical OPERATION_OMNIBUS chain is goldfinger -> goldeneye ->
no_time_to_die; ``goldeneye`` may not be built yet, so the in-suite fixture
mission uses three films that are always available once Phase 2 Wave A lands:
goldfinger -> spectre -> no_time_to_die.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest

from bond_orchestrator.film_providers import (
    FilmProviderAdapter,
    FilmProviderError,
    film_package_dir,
    load_film_providers,
    load_mission_providers,
)
from bond_orchestrator.graph import CycleError
from bond_orchestrator.planning import build_stage_plan
from bond_orchestrator.protocol import Mission, MissionContext, MissionPackage, MissionProvider
from bond_orchestrator.retry import RetryPolicy, RetryRecord
from bond_orchestrator.runner import MissionRunner

from tests.test_retry import FlakyExecuteDecorator

BOND = Path(__file__).resolve().parents[2]

REAL_FILMS = ("goldfinger", "spectre", "no_time_to_die")
# The canonical OPERATION OMNIBUS chain, now that all three films are built.
REAL_OMNIBUS_FILMS = ("goldfinger", "goldeneye", "no_time_to_die")

#: Single-film round-trip target for the skyfall V3 integration (status in bond-skyfall#27).
SKYFALL_FILM = "skyfall"

#: The six frozen gadget names skyfall registers under its slug.
SKYFALL_GADGETS = (
    "intrusion_analyzer",
    "traffic_detector",
    "severance_planner",
    "legacy_auditor",
    "patch_scheduler",
    "estate_planner",
)

#: Every film package this module requires, deduplicated and ordered.
REQUIRED_FILMS = tuple(sorted(set(REAL_FILMS) | set(REAL_OMNIBUS_FILMS) | {SKYFALL_FILM}))


#: Every film directory in the suite carries this prefix while the package
#: inside ``src/`` keeps the bare slug, so ``BOND / slug`` names a directory
#: that has never existed here.
FILM_DIR_PREFIX = "bond-"


def film_dir(slug: str) -> Path:
    """The film's directory, resolved exactly as :func:`load_film_providers` resolves it."""
    return film_package_dir(BOND, slug)


def required_film_paths() -> dict[str, Path]:
    """The ``mission.py`` this gate requires for each slug, resolved on disk."""
    return {slug: film_dir(slug) / "src" / slug / "mission.py" for slug in REQUIRED_FILMS}


def missing_film_packages() -> tuple[str, ...]:
    """Slugs among :data:`REQUIRED_FILMS` with no ``src/<slug>/mission.py`` on disk."""
    return tuple(slug for slug, path in required_film_paths().items() if not path.is_file())


# NO module-level skipif.
#
# These tests are the sole evidence for manuscript §3.3 ("they are not fixtures
# standing in for films, they are the films") and for the "REAL film binding —
# WIRED" rows in AGENTS.md and TODO.md.  A `pytest.mark.skipif` keyed on the
# presence of the film packages made those claims unfalsifiable: delete the
# sibling packages and the suite went green with zero real-film evidence, which
# is exactly the state the claims deny.
#
# Instead, absence is a hard failure -- see
# ``TestRealFilmEvidenceIsRequired::test_required_film_packages_are_present``
# below, and the fact that every test here calls into the real packages and
# raises when they are gone.  A fork that cannot supply the film packages must
# delete this module *and* manuscript §3.3, not silence it.
#
# Which paths that gate looks at is part of its correctness.  A film
# *directory* carries the ``bond-`` prefix (``<workspace>/bond-goldfinger``)
# while the *package* inside its ``src/`` keeps the bare slug, and joining the
# bare slug onto the workspace root made this gate report all four required
# films as absent -- eleven failures caused by the assertion, not by the claim
# it defends.  Both the test and ``load_film_providers`` now resolve the
# directory through ``film_package_dir``, so the gate and the loader cannot
# disagree about where a film lives.


class TestRealFilmEvidenceIsRequired:
    """The gate that makes §3.3 falsifiable: no films on disk => red suite."""

    def test_required_film_packages_are_present(self) -> None:
        missing = missing_film_packages()
        assert REQUIRED_FILMS, "the required-film list is empty; this gate would be vacuous"
        assert not missing, (
            f"real film packages missing from {BOND}: {missing} "
            f"(looked for {[str(required_film_paths()[slug]) for slug in missing]}). "
            "Manuscript §3.3, AGENTS.md and TODO.md claim the orchestrator is wired to REAL "
            "film packages; without these packages that claim has no evidence. Either restore "
            "them or delete the claim -- do not skip this test."
        )

    def test_required_film_packages_resolve_to_the_fleet_layout(self) -> None:
        """Name the layout this gate resolved, so the claim stays checkable.

        These eleven tests first failed as one assertion about a layout that has
        never existed: the slug was joined straight onto the workspace root
        (``<root>/goldfinger``) while every film directory carries the ``bond-``
        prefix, so ``missing_film_packages()`` reported all four required films
        as absent. The repair resolves the real names; this test keeps that
        resolution stated rather than implied, and goes red if a film directory
        is ever renamed away from the convention the loader searches.
        """
        resolved = {slug: film_dir(slug).name for slug in REQUIRED_FILMS}
        assert all(name == f"{FILM_DIR_PREFIX}{slug}" for slug, name in resolved.items()), (
            f"film packages resolved to directories outside the fleet naming: {resolved}"
        )


def _real_mission() -> Mission:
    return Mission(
        name="REAL_OMNIBUS",
        packages=(
            MissionPackage(id="goldfinger", title="GOLDFINGER", objective="recon the gold market"),
            MissionPackage(
                id="spectre",
                title="SPECTRE",
                objective="synthesize counterintelligence",
                depends_on=("goldfinger",),
            ),
            MissionPackage(
                id="no_time_to_die",
                title="NO TIME TO DIE",
                objective="develop bioweapon countermeasure",
                depends_on=("spectre",),
            ),
        ),
    )


def _canonical_omnibus() -> Mission:
    """The canonical OPERATION OMNIBUS shape over REAL films."""
    return Mission(
        name="REAL_CANONICAL_OMNIBUS",
        packages=(
            MissionPackage(id="goldfinger", title="GOLDFINGER", objective="recon the gold market"),
            MissionPackage(
                id="goldeneye",
                title="GOLDENEYE",
                objective="assess EMP resilience",
                depends_on=("goldfinger",),
            ),
            MissionPackage(
                id="no_time_to_die",
                title="NO TIME TO DIE",
                objective="develop bioweapon countermeasure",
                depends_on=("goldeneye",),
            ),
        ),
    )


def test_load_real_films() -> None:
    adapters = load_film_providers(REAL_FILMS, BOND)
    assert set(adapters) == set(REAL_FILMS)
    for slug, adapter in adapters.items():
        assert isinstance(adapter, FilmProviderAdapter)
        assert adapter.name == slug
        # The underlying bond-api provider answers to its slug.
        assert adapter._provider.film == slug  # noqa: SLF001 - test observes the binding


def test_load_missing_film_raises() -> None:
    with pytest.raises(FilmProviderError):
        load_film_providers(("no_such_film_2026",), BOND)


def test_load_mission_providers_binds_every_declared_package() -> None:
    """The CLI-facing convenience binds a whole Mission, not a slug list."""
    mission = _real_mission()
    adapters = load_mission_providers(mission, BOND)
    assert set(adapters) == set(mission.package_ids())
    assert all(isinstance(adapter, FilmProviderAdapter) for adapter in adapters.values())
    # Bound adapters actually drive a run — binding is not merely structural.
    report = MissionRunner(cast(dict[str, MissionProvider], adapters)).run(mission)
    assert report.order == ("goldfinger", "spectre", "no_time_to_die")
    assert report.all_verdicts_pass()


def test_undiscoverable_film_reports_the_discovery_failure(tmp_path: Path) -> None:
    """A present-but-malformed ``mission.py`` must surface, never be skipped.

    ``load_film_providers`` is strict by contract: a real-film mission may not
    silently drop a package. This builds a real film tree whose ``mission.py``
    exposes no ``MissionProvider`` class, so bond-api's discovery raises and
    the adapter layer must translate it into ``FilmProviderError``.
    """
    slug = "bond_orchestrator_malformed_probe"
    package_dir = tmp_path / slug / "src" / slug
    package_dir.mkdir(parents=True)
    (package_dir / "__init__.py").write_text('"""Malformed probe film package."""\n')
    (package_dir / "mission.py").write_text('"""No MissionProvider class here on purpose."""\n')

    with pytest.raises(FilmProviderError) as excinfo:
        load_film_providers((slug,), tmp_path)
    assert "cannot discover" in str(excinfo.value)
    assert slug in str(excinfo.value)


def test_citation_text_omits_dependencies_with_no_outputs() -> None:
    """A dependency that produced no recon outputs adds no citation noise."""
    adapters = load_film_providers(("goldfinger",), BOND)
    adapter = adapters["goldfinger"]
    package = MissionPackage(
        id="goldfinger",
        title="GOLDFINGER",
        objective="recon the gold market",
        depends_on=("never_reconned",),
    )
    assert adapter._citation_text(package, MissionContext()) == ""  # noqa: SLF001 - branch under test
    report = adapter.recon(package, MissionContext())
    assert report.findings
    assert not any("cites never_reconned" in finding for finding in report.findings)


def test_adapter_phase_contract() -> None:
    adapters = load_film_providers(("goldfinger",), BOND)
    adapter = adapters["goldfinger"]
    package = _real_mission().package("goldfinger")
    context = MissionContext()

    text = adapter.brief(package)
    assert isinstance(text, str) and "GRAND SLAM" in text

    report = adapter.recon(package, context)
    assert report.provider == "goldfinger"
    assert report.package_id == "goldfinger"
    assert report.findings, "recon must produce findings"
    assert isinstance(report.outputs, dict)

    plan = adapter.plan(package, context)
    assert plan.steps, "plan must produce steps"
    assert [step.index for step in plan.steps] == list(range(1, len(plan.steps) + 1))

    results = adapter.execute(package, plan, context)
    assert len(results) == len(plan.steps)
    assert all(result.outcome == "success" for result in results)

    debrief = adapter.debrief(package, context, plan, results)
    assert debrief.verdict == "pass"
    assert debrief.assessment
    assert all(isinstance(value, float) for value in debrief.metrics.values())


def test_real_mission_run_with_checkpoint(tmp_path: Path) -> None:
    adapters = load_film_providers(REAL_FILMS, BOND)
    mission = _real_mission()
    runner = MissionRunner(adapters, checkpoint_dir=tmp_path)
    report = runner.run(mission)

    assert report.all_verdicts_pass()
    assert report.order == ("goldfinger", "spectre", "no_time_to_die")
    assert report.total_steps() > 0
    consolidated = report.consolidated_debrief()
    for slug in REAL_FILMS:
        assert slug in consolidated

    # Checkpoint artifacts on disk: manifest + per-step records + report.
    step_dir = tmp_path / mission.name
    assert (step_dir / "manifest.json").is_file()
    assert (step_dir / "report.json").is_file()
    assert len(list(step_dir.glob("*_*.json"))) >= 5 * len(REAL_FILMS)


def test_resume_replays_deterministically(tmp_path: Path) -> None:
    adapters = load_film_providers(REAL_FILMS, BOND)
    mission = _real_mission()
    first = MissionRunner(adapters, checkpoint_dir=tmp_path).run(mission)
    # Second run against the same checkpoint dir replays completed steps.
    second = MissionRunner(adapters, checkpoint_dir=tmp_path).run(mission)
    assert first.consolidated_debrief() == second.consolidated_debrief()
    assert first.as_dict() == second.as_dict()


class TestRealCanonicalOmnibus:
    """OPERATION OMNIBUS shape over the REAL goldfinger/goldeneye/no_time_to_die."""

    def test_runs_in_dependency_order(self) -> None:
        adapters = load_film_providers(REAL_OMNIBUS_FILMS, BOND)
        report = MissionRunner(adapters).run(_canonical_omnibus())
        assert report.order == ("goldfinger", "goldeneye", "no_time_to_die")
        assert report.all_verdicts_pass()
        assert report.total_steps() > 0
        for slug in REAL_OMNIBUS_FILMS:
            assert f"* {slug}: PASS" in report.consolidated_debrief()

    def test_dependency_edge_feed(self) -> None:
        """goldeneye's recon consumed goldfinger's outputs (real DAG edge)."""
        adapters = load_film_providers(REAL_OMNIBUS_FILMS, BOND)
        report = MissionRunner(adapters).run(_canonical_omnibus())
        goldeneye = next(r for r in report.recon if r.package_id == "goldeneye")
        assert any("cites goldfinger" in finding for finding in goldeneye.findings)

    def test_stage_plan_is_three_serial_stages(self) -> None:
        plan = build_stage_plan(_canonical_omnibus())
        assert [stage.packages for stage in plan.stages] == [
            ("goldfinger",),
            ("goldeneye",),
            ("no_time_to_die",),
        ]
        assert plan.max_parallelism() == 1
        assert plan.critical_path_length() == 3


class TestRealFilmCycleDetection:
    def test_cycle_between_real_films_detected(self) -> None:
        """A goldfinger <-> goldeneye dependency loop is caught with a path."""
        mission = Mission(
            name="REAL_LOOP",
            packages=(
                MissionPackage(
                    id="goldfinger",
                    title="GOLDFINGER",
                    objective="recon the gold market",
                    depends_on=("goldeneye",),
                ),
                MissionPackage(
                    id="goldeneye",
                    title="GOLDENEYE",
                    objective="assess EMP resilience",
                    depends_on=("goldfinger",),
                ),
            ),
        )
        with pytest.raises(CycleError) as excinfo:
            build_stage_plan(mission)
        assert excinfo.value.cycle == ("goldeneye", "goldfinger", "goldeneye")


class FlakyFilmStub:
    """Deterministic bond_api-style film whose execute fails a fixed number of times."""

    film = "flaky_stub"

    def __init__(self, fail_attempts: int) -> None:
        self._fail_attempts = fail_attempts
        self.execute_calls = 0

    def brief(self) -> Any:
        return SimpleNamespace(codename="FLAKY", objectives=("prove adapter retry",))

    def recon(self, request: Any) -> Any:
        return SimpleNamespace(findings=(SimpleNamespace(label="probe", detail="x"),))

    def plan(self, brief: Any) -> Any:
        return SimpleNamespace(steps=(SimpleNamespace(action="probe", params={}),))

    def execute(self, plan: Any) -> Any:
        self.execute_calls += 1
        return SimpleNamespace(success=self.execute_calls > self._fail_attempts, results={"attempts": self.execute_calls})

    def debrief(self, outcome: Any) -> Any:
        return SimpleNamespace(lessons=("stub complete",))


class TestAdapterRetryReexecution:
    """Retries must re-run the underlying film, not replay a cached outcome."""

    @staticmethod
    def _mission() -> Mission:
        return Mission(
            name="ADAPTER_RETRY",
            packages=(MissionPackage(id="flaky_stub", title="FLAKY", objective="prove adapter retry"),),
        )

    def test_adapter_retry_reexecutes_underlying_film(self) -> None:
        stub = FlakyFilmStub(fail_attempts=1)
        report = MissionRunner(
            {"flaky_stub": FilmProviderAdapter("flaky_stub", stub)},
            retry_policy=RetryPolicy(max_attempts=3),
        ).run(self._mission())
        assert stub.execute_calls == 2
        assert report.retries == (RetryRecord(package_id="flaky_stub", phase="execute", attempts=2, succeeded=True),)
        assert report.all_verdicts_pass()

    def test_adapter_exhausted_retries_match_actual_calls(self) -> None:
        stub = FlakyFilmStub(fail_attempts=99)
        report = MissionRunner(
            {"flaky_stub": FilmProviderAdapter("flaky_stub", stub)},
            retry_policy=RetryPolicy(max_attempts=3),
        ).run(self._mission())
        assert stub.execute_calls == 3
        assert report.retries == (RetryRecord(package_id="flaky_stub", phase="execute", attempts=3, succeeded=False),)
        assert not report.all_verdicts_pass()


class ResumeDebriefStub:
    """Deterministic film whose first debrief can fail to force a partial checkpoint."""

    film = "resume_stub"

    def __init__(self, fail_debrief_once: bool = False) -> None:
        self.execute_calls = 0
        self.debrief_calls = 0
        self._fail_debrief_once = fail_debrief_once

    def brief(self) -> Any:
        return SimpleNamespace(codename="RESUME", objectives=("prove resume",))

    def recon(self, request: Any) -> Any:
        return SimpleNamespace(findings=(SimpleNamespace(label="probe", detail="x"),))

    def plan(self, brief: Any) -> Any:
        return SimpleNamespace(steps=(SimpleNamespace(action="probe", params={}),))

    def execute(self, plan: Any) -> Any:
        self.execute_calls += 1
        return SimpleNamespace(success=True, results={"n": float(self.execute_calls)})

    def debrief(self, outcome: Any) -> Any:
        self.debrief_calls += 1
        if self._fail_debrief_once and self.debrief_calls == 1:
            raise RuntimeError("boom during debrief")
        return SimpleNamespace(lessons=("resume complete",))


class TestPartialCheckpointResume:
    """A checkpointed execute step must debrief without re-running the film."""

    @staticmethod
    def _mission() -> Mission:
        return Mission(
            name="RESUME_DEBRIEF",
            packages=(MissionPackage(id="resume_stub", title="RESUME", objective="prove resume"),),
        )

    @staticmethod
    def _package() -> MissionPackage:
        return MissionPackage(id="resume_stub", title="RESUME", objective="prove resume")

    def test_resumed_debrief_does_not_reexecute_film(self, tmp_path: Path) -> None:
        stub = ResumeDebriefStub(fail_debrief_once=True)
        mission = self._mission()
        with pytest.raises(RuntimeError, match="boom during debrief"):
            MissionRunner({"resume_stub": FilmProviderAdapter("resume_stub", stub)}, checkpoint_dir=tmp_path).run(mission)
        assert stub.execute_calls == 1

        resumed = MissionRunner(
            {"resume_stub": FilmProviderAdapter("resume_stub", stub)},
            checkpoint_dir=tmp_path,
        ).run(mission)
        fresh = MissionRunner({"resume_stub": FilmProviderAdapter("resume_stub", ResumeDebriefStub())}).run(mission)

        assert stub.execute_calls == 1
        assert resumed.all_verdicts_pass()
        assert resumed.debriefs[0].metrics == {"n": 1.0}
        assert resumed.as_dict() == fresh.as_dict()

    def test_outcome_export_roundtrip_and_guards(self) -> None:
        package = self._package()
        context = MissionContext()
        stub = ResumeDebriefStub()
        adapter = FilmProviderAdapter("resume_stub", stub)
        with pytest.raises(FilmProviderError, match="no executed outcome to checkpoint"):
            adapter.export_outcome()

        plan = adapter.plan(package, context)
        with pytest.raises(FilmProviderError, match="no executed outcome to debrief"):
            adapter.debrief(package, context, plan, ())

        adapter.execute(package, plan, context)
        snapshot = adapter.export_outcome()

        restored = FilmProviderAdapter("resume_stub", stub)
        restored.import_outcome(snapshot)
        debrief = restored.debrief(package, context, plan, ())
        assert debrief.metrics == {"n": 1.0}

        with pytest.raises(FilmProviderError, match="non-mapping results"):
            restored.import_outcome({"success": True, "results": []})


class TestRealFilmRetry:
    def test_real_film_transient_failure_retries(self) -> None:
        """A real film with a transient execute fault recovers via the policy."""
        adapters = cast(
            dict[str, MissionProvider],
            load_film_providers(("goldfinger",), BOND),
        )
        adapters["goldfinger"] = FlakyExecuteDecorator(adapters["goldfinger"], fail_attempts=2)
        mission = Mission(
            name="REAL_RETRY",
            packages=(MissionPackage(id="goldfinger", title="GOLDFINGER", objective="recon the gold market"),),
        )
        report = MissionRunner(adapters, retry_policy=RetryPolicy(max_attempts=3)).run(mission)
        assert report.all_verdicts_pass()
        assert report.retries == (RetryRecord(package_id="goldfinger", phase="execute", attempts=3, succeeded=True),)

    def test_real_film_retry_persists_across_resume(self, tmp_path: Path) -> None:
        checkpoint_dir = tmp_path / "state"
        mission = Mission(
            name="REAL_RETRY",
            packages=(MissionPackage(id="goldfinger", title="GOLDFINGER", objective="recon the gold market"),),
        )

        def run_with_flaky() -> dict[str, Any]:
            adapters = cast(
                dict[str, MissionProvider],
                load_film_providers(("goldfinger",), BOND),
            )
            adapters["goldfinger"] = FlakyExecuteDecorator(adapters["goldfinger"], fail_attempts=1)
            return (
                MissionRunner(
                    adapters,
                    checkpoint_dir=checkpoint_dir,
                    retry_policy=RetryPolicy(max_attempts=3),
                )
                .run(mission)
                .as_dict()
            )

        first = run_with_flaky()
        assert first["retries"][0]["attempts"] == 2
        assert run_with_flaky() == first


def _skyfall_mission() -> Mission:
    """A one-package mission over the real ``skyfall`` film provider."""
    return Mission(
        name="SKYFALL_ROUNDTRIP",
        packages=(
            MissionPackage(
                id=SKYFALL_FILM,
                title="SKYFALL",
                objective="assess the SILVA threat surfaces",
            ),
        ),
    )


class TestRealSkyfallRoundTrip:
    """V3 round-trip: the orchestrator binds skyfall, runs five stages, looks up six gadgets."""

    def test_skyfall_provider_is_discovered_and_bound(self) -> None:
        adapters = load_film_providers((SKYFALL_FILM,), BOND)
        assert set(adapters) == {SKYFALL_FILM}
        assert isinstance(adapters[SKYFALL_FILM], FilmProviderAdapter)
        assert adapters[SKYFALL_FILM]._provider.film == SKYFALL_FILM  

    def test_skyfall_runs_all_five_stages(self) -> None:
        adapters = load_film_providers((SKYFALL_FILM,), BOND)
        report = MissionRunner(adapters).run(_skyfall_mission())
        assert report.order == (SKYFALL_FILM,)
        assert report.all_verdicts_pass()
        # Five lifecycle stages all produced real records.
        assert len(report.briefs) == 1
        assert len(report.recon) == 1
        assert report.recon[0].findings, "skyfall recon must produce findings"
        assert len(report.plans) == 1
        assert len(report.plans[0].steps) == 6, "six planned analyses (five domains + verify)"
        assert len(report.executions) == 6
        assert {result.outcome for result in report.executions} == {"success"}
        assert len(report.debriefs) == 1
        assert report.debriefs[0].verdict == "pass"
        assert report.debriefs[0].assessment
        assert f"* {SKYFALL_FILM}: PASS" in report.consolidated_debrief()

    def test_skyfall_six_gadgets_look_up_and_execute(self) -> None:
        from importlib import import_module

        from bond_api.registry import GadgetRegistry  # lazy: bond-api only when binding

        load_film_providers((SKYFALL_FILM,), BOND)
        mission_module = import_module(f"{SKYFALL_FILM}.mission")
        registry = GadgetRegistry()
        # skyfall's frozen gadget surface is the module-level register_gadgets().
        mission_module.register_gadgets(registry)  # type: ignore[attr-defined]
        assert registry.gadgets_for(SKYFALL_FILM) == SKYFALL_GADGETS
        for gadget_name in SKYFALL_GADGETS:
            payload = registry.lookup(SKYFALL_FILM, gadget_name)
            assert callable(payload), gadget_name
            assert payload() is not None, gadget_name
