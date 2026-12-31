# Experimental Setup

## 5.1 Identity and configuration

This manuscript was produced for **BOND-ORCHESTRATOR: A Deterministic Mission DAG Runner**
(Multi-package film missions over the MissionProvider protocol, with cycle-path detection, checkpoint/resume, bounded deterministic retry, parallel-stage planning, real-film binding, and provenance). The package identity is **BOND-ORCHESTRATOR**,
codename **DAG 00**, version **2.5.2**, first author
Daniel Ari Friedman. All identity, publication, and mission parameters are
declared in `docs/manuscript/config.yaml` and injected into this document through
the manuscript-variable pipeline (`scripts/generate_manuscript_variables.py`
→ `src/bond_orchestrator/manuscript_variables.py`; syntax reference in
`docs/manuscript/SYNTAX.md`) — no metric is hand-authored in prose.

## 5.2 Mission parameters

| Parameter | Value |
|---|---|
| Mission name | `OPERATION_OMNIBUS` |
| Package count | `3` |
| Package chain | `goldfinger → goldeneye → no_time_to_die` |
| Lifecycle phases | `brief, recon, plan, execute, debrief` |
| Retry max attempts (configured) | `1` |

## 5.3 Software environment

- Python: the supported floor is `requires-python = ">=3.10"`
  (`pyproject.toml`). The interpreter each gate run actually used is recorded
  alongside the measured results in
  [`docs/_generated/COUNTS.md`](../../_generated/COUNTS.md) rather than
  asserted here, so this section cannot drift from the machine that ran it.
- `pytest` + `pytest-cov` for the enforced ≥90% line+branch coverage gate on
  `src/` (`pyproject.toml`: `fail_under = 90`, `branch = true`,
  `source = ["src"]`)
- `ruff` (lint + format check) and `mypy` clean on `src/` and `scripts/`
- Runtime dependencies of the pure core: the standard library plus `pyyaml`
  (config parsing only). `bond-api` is a declared path dependency (the recorded
  copy at `vendor/bond-api`), imported lazily and required only when real
  film packages are bound (§2.6). This sentence is enforced, not asserted:
  `tests/test_packaging.py` parses `pyproject.toml`, walks the import
  statements of `src/` and `scripts/` with the AST, and fails if a declared
  dependency is imported nowhere or an import is undeclared. Earlier revisions
  declared `numpy`, `matplotlib` and `defusedxml`, none of which this package
  imports; they were inherited from the exemplar it was forked from and have
  been removed.
- No external runtime services and no network access: the reference providers
  are in-process deterministic classes, and the real film packages are
  imported from their own `src/` trees.

## 5.4 Mission surface under test

Every number in this table is a token computed from the mission registry
(`src/bond_orchestrator/missions.py`) through the same
`build_stage_plan` the runner uses — see
`src/bond_orchestrator/manuscript_variables.py::_mission_surface_tokens`.
Earlier revisions typed these counts by hand, contradicting §5.1 four lines
above.

| Mission | Shape | Packages | Hand-off edges | Stages | Max parallelism | Critical path |
|---|---|---|---|---|---|---|
| `OPERATION_OMNIBUS` | serial chain | 3 | 2 | 3 | 1 | 3 |
| `OPERATION_DIAMOND` | two leaves joining one sink | 3 | 2 | 2 | 2 | 2 |
| `OPERATION_SINGLET` | single package | 1 | 0 | 1 | 1 | 1 |

- `OPERATION_OMNIBUS` is the flagship: a serial chain, so its critical path
  equals its package count and no concurrency is available.
- `OPERATION_DIAMOND` is the only shape whose achievable parallelism exceeds
  one; it exercises a multi-dependency join.
- `OPERATION_SINGLET` is the degenerate case, isolating retry and verdict
  behaviour from DAG effects.

The same three shapes are re-run over the REAL film packages through the
adapter of §2.6, so the DAG results are not an artifact of the reference
providers alone.
