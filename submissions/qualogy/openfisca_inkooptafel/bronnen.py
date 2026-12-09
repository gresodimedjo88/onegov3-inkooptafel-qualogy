"""De leesbare bestanden waar het model uit wordt opgebouwd (geen beslislogica)."""

from __future__ import annotations

import re
from functools import cache
from pathlib import Path

import yaml

PACKAGE = Path(__file__).resolve().parent
SUBMISSION = PACKAGE.parent
REPO = SUBMISSION.parents[1]


def _load(path: Path):
    with path.open(encoding="utf-8") as fh:
        return yaml.safe_load(fh)


@cache
def toets() -> dict:
    return _load(REPO / "data" / "toets.yaml")


@cache
def eisen() -> list[dict]:
    return _load(SUBMISSION / "requirements.yaml")["requirements"]


@cache
def vragen() -> list[dict]:
    return _load(SUBMISSION / "questions.yaml")["questions"]


@cache
def bronnen() -> dict[str, dict]:
    return {s["id"]: s for s in _load(REPO / "data" / "sources.yaml")["sources"]}


@cache
def waarschuwingen() -> list[dict]:
    return _load(SUBMISSION / "waarschuwingen.yaml")["waarschuwingen"]


@cache
def wetten() -> list[dict]:
    return _load(SUBMISSION / "wetten.yaml")["wetten"]


def naam(waarde) -> str:
    """Een antwoord uit een YAML-bestand als geldige Python/OpenFisca-naam: '8-werkuren' -> 'n8_werkuren'."""
    s = re.sub(r"[^a-z0-9]+", "_", str(waarde).lower()).strip("_")
    return f"n{s}" if s[:1].isdigit() else s


def eis_variabele(eis_id: str) -> str:
    return "eis_" + naam(eis_id)


def wet_variabele(wet_id: str) -> str:
    return "wet_" + naam(wet_id)
