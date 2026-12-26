# Manuscript — BOND-ORCHESTRATOR (DAG 00)

Source templates for the BOND-ORCHESTRATOR (codename DAG 00) manuscript.

## Sections

| File | Contents |
|---|---|
| [`00_abstract.md`](00_abstract.md) | Abstract |
| [`01_introduction.md`](01_introduction.md) | Introduction |
| [`02_methodology.md`](02_methodology.md) | Methodology |
| [`03_results.md`](03_results.md) | Results |
| [`04_conclusion.md`](04_conclusion.md) | Conclusion |
| [`05_experimental_setup.md`](05_experimental_setup.md) | Experimental setup |
| [`06_reproducibility.md`](06_reproducibility.md) | Reproducibility |
| [`07_scope_and_related_work.md`](07_scope_and_related_work.md) | Scope and related work |
| [`99_references.md`](99_references.md) | References |

| File | Purpose |
|---|---|
| `config.yaml` | Identity, paper metadata, publication records, mission parameters |
| `00_abstract.md` … `99_references.md` | Manuscript sections (Pandoc + `{{TOKEN}}` hydration) |
| `references.bib` | BibTeX bibliography |
| `preamble.md` | LaTeX preamble injected at PDF render time |
| `SYNTAX.md` | Citation + token syntax reference |
| `layer_contract.yaml` | Layer-boundary declaration for drift checks |

Regeneration: `scripts/run_mission.py OPERATION_OMNIBUS` then
`scripts/generate_manuscript_variables.py` (strict by default; `--allow-draft`
for drafts). See [`AGENTS.md`](AGENTS.md) for the full protocol.

## Render

Render the hydrated sections to a PDF with Pandoc and XeLaTeX:

```bash
cd docs/manuscript
pandoc --standalone --fail-if-warnings --pdf-engine=xelatex \
  --metadata-file=config.yaml \
  --citeproc --bibliography=references.bib \
  [0-9][0-9]_*.md -o working-draft.pdf
```

Prerequisites: Pandoc with `--citeproc`, a XeLaTeX installation, plus
`config.yaml` and `references.bib` in this directory. Output:
`docs/manuscript/working-draft.pdf`.

## Generated output and fixture roles

This repository has no `output/manuscript/` render tree and no
`_template_resources/` fixture. The hydration script writes only the token map
to `output/data/manuscript_variables.json`; the numbered sections here remain
the maintained source and are rendered by the suite compendium build outside
this package. Never treat a resolved copy as a source copy.

## Resolved compliance copies

The `resolved/` directory holds placeholder-free section copies hydrated from the `{{TOKEN}}` templates with `generate_variables()` (mission run via `scripts/run_mission.py OPERATION_OMNIBUS`, variables via `scripts/generate_manuscript_variables.py`). `config.yaml` `files:` lists these copies for the docxology public-repository standard check; the root `NN_*.md` templates remain authoritative.
