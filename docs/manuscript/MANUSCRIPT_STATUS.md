# Manuscript Status — bond-orchestrator (DAG 00)

Repo type: software platform (`bond-orchestrator` 2.5.2 — the Layer 3
deterministic mission DAG runner for the BOND suite, identity
**BOND-ORCHESTRATOR**, codename **DAG 00**; Python).

Manuscript title: *BOND-ORCHESTRATOR: A Deterministic Mission DAG Runner*.

## Current record

The maintained manuscript source is this directory, `docs/manuscript/`, moved
from the repository root `manuscript/` on 2026-12-11. At revision
`8e4d2f888ae8005427ee445d644653ae6ae30913` it holds 17 tracked files: the
numbered sections `00_abstract.md` through `99_references.md`, `config.yaml`
(identity, paper metadata, publication records, mission parameters),
`references.bib`, `preamble.md`, `config.yaml.example`, `layer_contract.yaml`,
and the render/editing guides `README.md`, `AGENTS.md`, and `SYNTAX.md`. It is
the project's authored technical report, not a publication edition.

## Location

`docs/manuscript/` — canonical and maintained. This repository has no
`output/manuscript/` render tree: `scripts/generate_manuscript_variables.py`
writes `output/data/manuscript_variables.json` by default. Its
[`--write-resolved` option](README.md#regenerate-the-resolved-sections)
also rebuilds the tracked compliance copies. The suite compendium build
outside this package renders the sections separately. There is
no `_template_resources/` fixture; `output/` data is generated, never a source
copy.

## Evidence boundary

The report is derived from this platform's own behavior: every measured number
in the sections is a template token produced by
`src/bond_orchestrator/manuscript_variables.py` from
`docs/manuscript/config.yaml` plus the recorded mission report under `output/`.
No external dataset, survey, or independent experiment is reported. The
evidence for this record is the tracked `docs/manuscript/` tree and
`CITATION.cff` at the revision above; the package's tests, not this record, are
the authority on whether those numbers regenerate.

## Publication boundary

Unpublished and unsubmitted. `CITATION.cff` and `codemeta.json` deliberately
omit `doi` and `repository-code`; no target venue, edition, or archive record
is declared for this manuscript. Record the edition, venue, and source manifest
here before adding publication sources.
