"""Static tests for the sibling film pin drift reporter."""

from __future__ import annotations

from pathlib import Path

from scripts.check_film_pins import parse_pins


def test_parse_pins_extracts_sibling_film_checkouts(tmp_path: Path) -> None:
    workflow = tmp_path / "ci.yml"
    workflow.write_text(
        """jobs:
  gates:
    steps:
      - name: Check out bond-orchestrator
        uses: actions/checkout@abc
        with:
          path: bond-orchestrator
      - name: Check out bond-goldfinger
        uses: actions/checkout@abc
        with:
          repository: docxology/bond-goldfinger
          ref: 171b6a41724b733f7b53fd455ee1cdbe3e4fe39d
          path: bond-goldfinger
""",
        encoding="utf-8",
    )
    pins = parse_pins(workflow)
    assert pins == {
        "docxology/bond-goldfinger": {
            "ref": "171b6a41724b733f7b53fd455ee1cdbe3e4fe39d",
            "path": "bond-goldfinger",
        }
    }
