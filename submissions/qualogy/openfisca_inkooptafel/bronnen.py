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


def controles() -> list[dict]:
    """Toetsen op de eisenset als geheel (aanbestedingsrecht): geen eisen, wel stappen voor de inkoper."""
    return _load(SUBMISSION / "requirements.yaml").get("controles", [])


def niet_meegenomen() -> list[dict]:
    return _load(SUBMISSION / "requirements.yaml").get("niet_meegenomen", [])


@cache
def vragen() -> list[dict]:
    return _load(SUBMISSION / "questions.yaml")["questions"]


@cache
def atlas() -> dict:
    """ATLAS (SVB v0.7): de stelknoppen en de profielen van stap 1a."""
    return _load(SUBMISSION / "atlas.yaml")


@cache
def behoefte() -> dict:
    """De vragen van stap 0 zoals de wizard ze stelt, en welke feiten ze zetten."""
    return _load(SUBMISSION / "behoefte.yaml")


@cache
def bronnen() -> dict[str, dict]:
    return {s["id"]: s for s in _load(REPO / "data" / "sources.yaml")["sources"]}


@cache
def waarschuwingen() -> list[dict]:
    return _load(SUBMISSION / "waarschuwingen.yaml")["waarschuwingen"]


@cache
def wetten() -> list[dict]:
    return _load(SUBMISSION / "wetten.yaml")["wetten"]


@cache
def seal_routes() -> dict:
    return _load(SUBMISSION / "seal_routes.yaml")


@cache
def conflicten() -> list[dict]:
    return _load(SUBMISSION / "conflicten.yaml")["conflicten"]


def conflicten_niet_opgenomen() -> list[dict]:
    return _load(SUBMISSION / "conflicten.yaml").get("niet_opgenomen", [])


def reform(name: str) -> dict:
    return _load(PACKAGE / "reforms" / f"{name}.yaml")


def eisen_met(wijzigingen: list[dict]) -> list[dict]:
    """De bibliotheek met eigen beleid erin: per gewijzigde eis de velden uit de wijziging."""
    per_id = {w["id"]: w for w in wijzigingen}
    return [{**e, **{k: v for k, v in per_id[e["id"]].items() if k != "reden"}} if e["id"] in per_id else e
            for e in eisen()]


def naam(waarde) -> str:
    """Een antwoord uit een YAML-bestand als geldige Python/OpenFisca-naam: '8-werkuren' -> 'n8_werkuren'."""
    s = re.sub(r"[^a-z0-9]+", "_", str(waarde).lower()).strip("_")
    return f"n{s}" if s[:1].isdigit() else s


def eis_variabele(eis_id: str) -> str:
    return "eis_" + naam(eis_id)


def wet_variabele(wet_id: str) -> str:
    return "wet_" + naam(wet_id)


def conflict_variabele(conflict_id: str) -> str:
    return "conflict_" + naam(conflict_id)
