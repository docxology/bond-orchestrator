# Verification — bond-orchestrator

Run these checks from a clean checkout:

```bash
python -m pytest -q
```

| Surface | Verified by |
| --- | --- |
| Tests | `python -m pytest -q` |
| Manuscript sources | files listed in `docs/manuscript/config.yaml` exist, are non-empty, and contain no unresolved placeholders |
| Documentation | `docs/` pages and local links resolve |
| Versioning | version `2.5.2` is consistent across metadata files |

## Expected results

Tests pass and the repository satisfies the required checks of
`docs/repository-standard.md`. Record exact command output when changing
results, figures, or manuscript claims.

## Real-film round-trip receipts

The real-film binding tests in `tests/test_film_binding.py` are run against the
sibling film repositories laid out as `bond-<slug>/src/<slug>/mission.py`
beside this package. Film packages required by the suite: `goldfinger`,
`spectre`, `no_time_to_die`, `goldeneye`, and `skyfall`.

| Film | Round-trip evidence |
| --- | --- |
| `skyfall` | `tests/test_film_binding.py::TestRealSkyfallRoundTrip` — `load_film_providers(("skyfall",), BOND)` discovers and binds the provider; `MissionRunner` runs brief → recon → plan → execute → debrief with all verdicts pass (6 executed plan steps); all six gadgets (`intrusion_analyzer`, `traffic_detector`, `severance_planner`, `legacy_auditor`, `patch_scheduler`, `estate_planner`) look up and execute. Recorded for bond-skyfall issue #27 (TODO V3). |
