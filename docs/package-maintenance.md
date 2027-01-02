# Maintain the bond-orchestrator package

The distribution at this revision is `bond-orchestrator` 2.5.2, with
Python compatibility `>=3.11`. This checkout selects Python 3.15 in [`.python-version`](../.python-version).
[Project metadata](../pyproject.toml) declares the package and compatibility.
[The lockfile](../uv.lock) records resolved dependency versions and sources.

## Dependency provenance

- `bond-api` resolves to the vendored copy at `vendor/bond-api`. Its
  [provenance record](../vendor/bond-api/PROVENANCE.json) identifies the
  source revision and records content digests.

## Citation and release records

[Citation metadata](../CITATION.cff), [CodeMeta](../codemeta.json), and
[Zenodo metadata](../.zenodo.json) describe this package. Check the
version fields that are present against the project metadata. A repository
metadata file does not establish that a release has been deposited.

For a documentation review, run `git diff --check` and verify the relative
links added by the change against the tracked checkout. These checks
provide evidence about the documentation and package records.

## CI dependency pins

[`.github/workflows/ci.yml`](../.github/workflows/ci.yml) pins the orchestrator
checkout, the five sibling film repositories (including `bond-skyfall`),
`actions/checkout`, and
`astral-sh/setup-uv` to full commit SHAs. Sibling checkouts set
`persist-credentials: false` so the workflow does not leave credentials for
imported film code.

To adopt a new film revision or action release:

1. Resolve the replacement commit (`gh api repos/<owner>/<repo>/commits/<ref> --jq .sha`).
2. Update the corresponding `ref:` or `uses:` pin and the revision list in the
   workflow header.
3. Run the real-film gate locally against the same film checkouts
   (`uv run --extra dev pytest tests/test_film_binding.py -q`) before merging.
4. Run `python3 scripts/check_film_pins.py` (or dispatch the scheduled/manual
   `Report sibling film pin drift` workflow job) to list each sibling film's
   current tag/head compared with its pinned SHA before deciding whether to
   adopt a new revision.
