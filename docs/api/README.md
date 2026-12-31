# API and CLI interface index

This directory documents the public API surface of `bond-orchestrator`:
`bond_orchestrator`, a deterministic Layer 3 mission DAG runner over the frozen
`bond_api` MissionProvider protocol.

- [index.md](index.md) — generated module and entry-point index (never hand-edit).
- [Architecture](../architecture.md) — module topology, runner composition,
  checkpoint/resume schema, CLI surface, and frozen surface list.
- [Protocol](../protocol.md) — runner-side `MissionProvider` contract and
  conformance rules.
- [Output conventions](../output_conventions.md) — output layout and
  producer/consumer map.

## Package modules (`src/bond_orchestrator/`)

| Area | Public surface |
| --- | --- |
| Runner | `MissionRunner`, DAG execution, checkpoint/resume, retry and provenance |
| Planning/graph | Mission package graph validation, cycle detection, stage planning, parallel-stage planning |
| Protocol binding | Frozen `bond_api` provider adapters, film provider loading (`FilmProviderAdapter`, `film_package_dir`, `load_film_providers`, `load_mission_providers`) |
| Registries/retry | Mission/provider registries, deterministic retry policy and records |
| Film binding | Real sibling film package discovery and mission execution |

## Script entry points

| Script | Contract |
| --- | --- |
| `scripts/run_mission.py [list|plan|run]` | List missions, print a stage plan, or execute a real film mission with checkpoint/provenance output |
| `scripts/generate_manuscript_variables.py` | Write the token map. Use `--allow-draft` for missing results or `--write-resolved` to [regenerate tracked copies](../manuscript/README.md#regenerate-the-resolved-sections) from a report |
| `scripts/vendor.py --check` | Check the vendored `bond-api` files and linked backlog against their provenance |
| `scripts/check_film_pins.py` | Report when sibling film tags/heads differ from the SHA pins in `.github/workflows/ci.yml` (scheduled/manual workflow job) |

See [package maintenance](../package-maintenance.md) for dependency pins,
film-pin update procedure, and release metadata.
