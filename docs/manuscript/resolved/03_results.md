# Results

## 3.1 OPERATION OMNIBUS execution

OPERATION_OMNIBUS ran to completion over the deterministic reference
providers (`src/bond_orchestrator/providers.py`), which implement the real
`MissionProvider` protocol with fixed logic — no mocks, no random draws.

The execution order was:

```
goldfinger → goldeneye → no_time_to_die
```

The mission executed **6** plan steps across all packages,
and the consolidated debrief closed with an all-verdicts outcome of
**PASS**.

The per-package debrief table below is read out of the live execution (`output/data/mission_report.json`)
by `src/bond_orchestrator/manuscript_variables.py::_results_tokens` — the same
report the consolidated debrief prints. No cell is hand-typed; every verdict
and metric is the engine's own record, formed with the same `%g` formatting
the runner uses so the table cannot disagree with the debrief it summarizes.

| Package | Verdict | Metrics |
|---|---|---|
| goldfinger | pass | market_index=0.92, reserves_t=4200 |
| goldeneye | pass | shield_rating=0.87, uplink_redundancy=2 |
| no_time_to_die | pass | candidate_antidotes=3, neutralization_rating=0.99 |

Dependency-edge semantics were verified at recon time. The run carried
**2** hand-off edges, each one an upstream
package's recorded recon `outputs` reaching its declared downstream consumer:

```
goldfinger → goldeneye: gold_reserves_t=4200, market_index=0.92; goldeneye → no_time_to_die: emp_shield_rating=0.87, uplink_redundancy=2
```

Those payloads are read out of `output/data/mission_report.json` by
`src/bond_orchestrator/manuscript_variables.py::_handoff_tokens`, not typed
into this section, so the edge evidence cannot drift from the run that
produced it. The DAG's data hand-off therefore behaved exactly as specified
in §2.1.

## 3.2 Determinism and resumability

Two fresh runs of OPERATION_OMNIBUS — executed independently into two
separate directories — produced byte-identical `report.json`, `manifest.json`,
checkpoint step files, `outcomes.json` and `provenance.csv`, compared as raw
bytes rather than as decoded objects (`tests/test_determinism_bytes.py`). The
same holds for OPERATION DIAMOND and OPERATION SINGLET. A run interrupted
before the final debrief resumed from the last completed step and produced a
`report.json` byte-identical to a fresh run's — the resumability contract of
§2.3 holds.

The byte comparison itself carries a positive control: a companion test
perturbs one artifact by a single byte and requires the comparison to flag
exactly that file, so a green result means the writers are deterministic
rather than that the comparison is blind. Injecting a wall-clock value into
any persisted record turns the suite red.

## 3.3 Real-film binding

The same runner drives the REAL film packages through the adapter of §2.6:
`goldfinger`, `goldeneye`, `spectre`, and `no_time_to_die` are discovered from
their own `src/` trees as frozen `bond_api` providers and executed as a
mission. The canonical OPERATION OMNIBUS shape over real films runs in
dependency order, every verdict passes, and `goldeneye`'s recon carries a
citation of `goldfinger`'s outputs — the adapter's down-translation of the DAG
edge (§2.6) survives the round trip into a package that has no DAG concept.
Real films also exercise cycle rejection (a `goldfinger ↔ goldeneye` loop is
caught with its ordered path) and the retry policy (a real film wrapped in a
deterministic call-counting fault recovers within its attempt budget and
resumes byte-identically). These are `tests/test_film_binding.py`; they are
not fixtures standing in for films, they are the films.

That module carries no `skipif`. It previously skipped itself when the sibling
film packages were absent, which meant this section's claim went green with no
evidence behind it in any checkout lacking those packages. Absence is now a
hard failure — `TestRealFilmEvidenceIsRequired` names this section in its
failure message — so §3.3 is red whenever its evidence is missing. This was
verified by repointing the module at an empty tree: the presence gate and the
real-film binding tests went red together. (The count of tests that turn red is
deliberately not quoted here — it drifts as the suite grows, and a stale figure
would decay into a false claim about a control that was genuinely run.) A fork
that cannot supply the film packages must delete this section, not silence the
tests.

## 3.4 Provenance

The run emitted one provenance record per executed step and per debrief
(`output/data/provenance/outcomes.json` + `provenance.csv`), every record
carrying the deterministic run id, package, provider, phase, outcome, and
numeric metrics.

## 3.5 Stage plan and retry outcome

OPERATION_OMNIBUS's wavefront decomposition (see §2.5) resolved into
**3** parallel stages with an achievable parallelism of
**1** and a critical path of
**3** stages:

```
1: goldfinger | 2: goldeneye | 3: no_time_to_die
```

Because the chain is serial, every stage is single-package: no concurrency is
available, and the critical path equals the package count — exactly the shape
a serial chain must have. The diamond-shaped OPERATION DIAMOND is the
contrasting case: its two dependency-free leaves share stage 1, so its
achievable parallelism exceeds one while its critical path is shorter than its
package count.

The run's retry ledger recorded **0** retried steps under
the configured policy of **1** maximum attempts. A
retry record exists only when a transient failure was actually re-executed
(§2.4), so an empty ledger is evidence of a clean run rather than of a
disabled mechanism — the mechanism itself is exercised under deliberate
fault injection in §3.3.

## 3.6 The measured DAG (figure)

Figure 3.1 is a deterministic text figure assembled from the run's own JSON by
`src/bond_orchestrator/manuscript_variables.py::_dag_figure`: each package
carries its wavefront stage (from `stage_plan`), its debrief verdict, and each
declared hand-off edge is labelled with the upstream recon `outputs` that
actually crossed it. It is the §2.1 DAG as *measured*, so the figure and the
engine are the same object rather than two accounts of it.

```
measured DAG (from the live mission report)
  stage 1  goldfinger  verdict=pass
  stage 2  goldeneye  verdict=pass
  stage 3  no_time_to_die  verdict=pass
     │gold_reserves_t=4200, market_index=0.92─▶ goldeneye
     │emp_shield_rating=0.87, uplink_redundancy=2─▶ no_time_to_die
```

The stage 1 → 2 → 3 chain and the two non-empty edges mirror the
`goldfinger → goldeneye → no_time_to_die` written in §3.1; the single-package-per-stage
width confirms the serial shape §3.5 describes, and the labelled payloads are
exactly the evidence §3.1 quoted in prose.
