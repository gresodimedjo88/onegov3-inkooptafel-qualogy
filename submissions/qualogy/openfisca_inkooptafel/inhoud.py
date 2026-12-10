"""Teksten voor de interface (content.json): vragen, eisen, cases, toets en uitleg.

Geen beslislogica: alles wat de wizard laat zien als uitkomst, komt uit de OpenFisca-API.
Dit bestand verzamelt alleen de leesbare teksten en de namen die de API verwacht.
"""

from __future__ import annotations

import yaml

from . import afgeleid, behoefte, bronnen, conflicten, feiten, soevereiniteit, toets, wetten

NIVEAUS = {1: "Basis", 2: "Gemiddeld", 3: "Hoog", 4: "Maximaal"}
NIVEAU_UITLEG = {1: "EU-recht geldt op papier", 2: "EU-recht is afdwingbaar",
                 3: "hooguit marginale invloed van buiten de EU", 4: "volledig onder EU-controle"}
ONDERWERP = {1: "Strategie", 2: "Welk recht geldt", 3: "Gegevens en AI", 4: "Beheer en continuïteit",
             5: "Toeleveringsketen", 6: "Technologie", 7: "Beveiliging", 8: "Milieu"}
PERIODE = "2026"


def _waarde(vraag_key: str, waarde) -> str:
    if waarde is None:
        return "onbekend"
    return feiten.lid(vraag_key, waarde).name


def _behoefte() -> dict:
    """Stap 0 zoals de wizard hem toont: groepen en vragen, met de antwoorden zoals OpenFisca ze verwacht."""
    feit = {q["key"]: q for q in bronnen.vragen()}
    vragen = []
    for q in behoefte.VRAGEN:
        uit = {k: v for k, v in q.items() if k not in ("zet", "labels")}
        if q.get("type") in (None, "bedrag"):
            uit["relevant"] = f"vraag_{q['key']}_relevant"
            uit["feiten"] = behoefte.feiten_van(q)
        if q.get("type") is None:
            uit["type"] = "keuze"
            opties = q.get("options") or feit[q["key"]]["options"]
            if q.get("labels"):  # de volgorde van de procesflow
                opties = sorted(opties, key=lambda o: list(q["labels"]).index(o["value"]))
            uit["options"] = [{"naam": _waarde(q["key"], o["value"]) if q["key"] in feit else bronnen.naam(o["value"]),
                               "label": (q.get("labels") or {}).get(o["value"])
                               or (o["label"].lower() if isinstance(o["value"], bool) else o["label"])} for o in opties]
            uit["onbekend"] = q.get("onbekend", True)
            uit["als"] = {h: (w if isinstance(w, str) else ("ja" if w else "nee")) for h, w in (q.get("als") or {}).items()} or None
        vragen.append(uit)
    return {"groepen": {str(k): v for k, v in bronnen.behoefte()["groepen"].items()}, "vragen": vragen}


def _eis(e: dict) -> dict:
    bron = bronnen.bronnen().get(e["source"], {"name": e["source"]})
    return {
        "id": e["id"], "var": bronnen.eis_variabele(e["id"]), "title": e.get("title", e["id"]), "text": e["text"],
        "type": e["type"], "floor": bool(e.get("floor")), "levels": [int(x.split("-")[1]) for x in e["levels"]],
        "sov": [int(s.split("-")[1]) for s in e.get("sov") or []],
        "applies_when": {k: [_waarde(k, w) for w in (v if isinstance(v, list) else [v])]
                         for k, v in (e.get("applies_when") or {}).items()},
        "why_not": e.get("why_not") or {}, "source": e["source"], "source_name": bron["name"],
        "source_url": bron.get("url"), "article": e.get("article"),
        "laag": e.get("laag"), "rationale": e.get("rationale"), "toetsing": e.get("toetsing"),
        "marktimpact": e.get("marktimpact"), "geldig_vanaf": e.get("geldig_vanaf"),
        "gedekt_door": e.get("gedekt_door"), "herkomst": e.get("herkomst") or [],
        "wet": (wetten.WET_VAN_EIS.get(e["id"]) or {}).get("id"),
    }


def _wet(w: dict, tbs) -> dict:
    bron = bronnen.bronnen().get(w["wet"], {"name": w["wet"]})
    param = getattr(tbs.parameters.wetten, wetten.parameter_naam(w)).in_werking
    vanaf = next((v.instant_str for v in sorted(param.values_list, key=lambda v: v.instant_str) if v.value), None)
    return {
        "id": w["id"], "var": bronnen.wet_variabele(w["id"]), "titel": w["titel"], "wet": w["wet"],
        "wet_naam": bron["name"], "url": bron.get("url"), "artikel": w["artikel"], "omschrijving": w["omschrijving"],
        "voorwaarden": {k: [_waarde(k, x) for x in (v if isinstance(v, list) else [v])]
                        for k, v in w["voorwaarden"].items()},
        "eisen": w["eisen"], "in_werking_vanaf": vanaf,
    }


PATROON = {"verbod": "Verbod", "keuze_tegen_eis": "Keuze tegen eis", "wet_tegen_wet": "Wet tegen wet",
           "eis_tegen_aanbestedingsrecht": "Eis tegen aanbestedingsrecht", "eis_tegen_markt": "Eis tegen markt"}


def _conflict(r: dict) -> dict:
    vragen = {q["key"]: q for q in bronnen.vragen()}
    keys = conflicten.vragen_in(r["als"])
    return {
        **{k: r.get(k) for k in ("id", "titel", "type", "patroon", "botst", "artikel", "melding", "mag", "oplossen",
                                 "zekerheid", "spanningsas", "herkomst")},
        "var": bronnen.conflict_variabele(r["id"]), "patroon_naam": PATROON[r["patroon"]],
        "bronnen": [{"id": b, **{k: v for k, v in _bron(b).items() if k != "source"}} for b in r["bronnen"]],
        "vragen": keys, "vraagnummers": list(dict.fromkeys(n for k in keys for n in vragen[k].get("herkomst", []))),
        "eisen": conflicten.eisen_in(r),
    }


def _bron(b: str) -> dict:
    bron = bronnen.bronnen().get(b, {"name": b})
    return {"source": b, "source_name": bron["name"], "source_url": bron.get("url")}


CASE_BEHOEFTE = yaml.safe_load((bronnen.SUBMISSION / "case_behoefte.yaml").read_text("utf-8")) or {}


def _case(key: str, doc: dict, labels: dict, hoog_vanaf: int) -> dict:
    prof = doc.get("profile") or {}

    def hl(score):
        return "niet_ingevuld" if score is None else ("hoog" if score >= hoog_vanaf else "laag")

    pk = prof.get("proceskritikaliteit")
    v = prof.get("V")
    return {
        "key": key, "label": labels.get(key, doc["name"]), "name": doc["name"],
        "seal": int(doc["seal"].split("-")[1]),
        "scope": {k: _waarde(k, w) for k, w in doc["scope"].items()},
        "behoefte": {k: v for k, v in CASE_BEHOEFTE.get(key, {}).items() if k != "verschillen"},
        "profiel": prof,
        "kort": {"pk": pk if pk in ("kritiek", "kern", "ondersteunend") else "niet_ingevuld",
                 "b": hl(prof.get("B")), "i": hl(prof.get("I")),
                 "v": v if v in ("openbaar", "vertrouwelijk", "geheim") else "niet_ingevuld"},
    }


def _toets() -> dict:
    t = bronnen.toets()
    biv = t["biv"]
    return {
        "schaal": {s["score"]: s["label"] for s in biv["scale"]},
        "beschikbaarheid": {"vraag": biv["beschikbaarheid"]["question"], "noot": biv["beschikbaarheid"]["note"],
                            "bio2": biv["beschikbaarheid"]["bio2_advice"],
                            "vragen": [{"id": q["id"], "topic": q["topic"], "text": q["text"],
                                        "keuzes": [{"label": k, "naam": toets.B_KEUZES[q["id"]][k], "score": s}
                                                   for k, s in q["choices"].items()]}
                                       for q in biv["beschikbaarheid"]["questions"]]},
        "integriteit": {"vraag": biv["integriteit"]["question"], "noot": biv["integriteit"]["note"],
                        "bio2": biv["integriteit"]["bio2_advice"],
                        "vragen": [{"id": q["id"], "topic": q["topic"], "text": q["text"]}
                                   for q in biv["integriteit"]["questions"]]},
        "vertrouwelijkheid": {"niveaus": biv["vertrouwelijkheid"]["levels"],
                              "regels": biv["vertrouwelijkheid"]["decision_rules"],
                              "vragen": [{"id": q["id"], "topic": q["topic"], "text": q["text"]}
                                         for q in biv["vertrouwelijkheid"]["questions"]]},
        "proceskritikaliteit": {
            "waarden": t["proceskritikaliteit"]["values"],
            "gevolg_72u": [{"label": k, "naam": bronnen.naam(k)} for k in t["proceskritikaliteit"]["inputs"]["gevolg_72u"]],
            "noodoplossing": [{"label": k, "naam": bronnen.naam(k)}
                              for k in t["proceskritikaliteit"]["inputs"]["noodoplossing"]],
        },
        "vervolg": t.get("follow_up", []),
    }


def _voorbeeld() -> dict:
    """De voorbeeldtoets (tooling/examples) als API-invoer."""
    a = yaml.safe_load((bronnen.REPO / "tooling" / "examples" / "assessment-example.yaml").read_text("utf-8"))
    a = a["assessment"]
    uit = {}
    pk = a.get("proceskritikaliteit", {})
    if "formeel_kritiek" in pk:
        uit["formeel_kritiek"] = "ja" if pk["formeel_kritiek"] else "nee"
    for k in ("gevolg_72u", "noodoplossing"):
        if k in pk:
            uit[k] = bronnen.naam(pk[k])
    if "oordeel" in pk:
        uit["oordeel_proceseigenaar"] = pk["oordeel"]
    uit |= {q: toets.B_KEUZES[q][c] for q, c in a.get("beschikbaarheid", {}).items()}
    uit |= dict(a.get("integriteit", {}))
    uit |= {q: bronnen.naam(x) for q, x in a.get("vertrouwelijkheid", {}).items()}
    return {"object": a["object"], "leveranciersafhankelijk": bool(a.get("leveranciersafhankelijk")), "invoer": uit}


def bouw(tbs) -> dict:
    p = tbs.parameters(f"{PERIODE}-01-01")
    labels = yaml.safe_load((bronnen.SUBMISSION / "case_labels.yaml").read_text("utf-8")) or {}
    cases = {pth.stem: yaml.safe_load(pth.read_text("utf-8"))
             for pth in sorted((bronnen.SUBMISSION / "cases").glob("*.yaml"))}
    order = list(labels) + [k for k in cases if k not in labels]
    regels = []
    for regel in soevereiniteit.REGELS:
        naam = regel.__name__
        wanneer, omdat = soevereiniteit.REGEL_UITLEG[naam]
        regels.append({
            "var": naam, "label": tbs.variables[naam].label, "wanneer": wanneer, "omdat": omdat,
            "invoer": soevereiniteit.REGEL_INVOER[naam],
            "doelen": {k: int(getattr(getattr(p.soevereiniteit, naam), f"sov_{k}"))
                       for k in soevereiniteit.REGEL_DOELEN[naam]},
        })
    reform = bronnen.reform("eigen_beleid")
    gewijzigd = {w["id"]: w for w in reform["wijzigingen"]}
    da = p.wetten.data_act
    return {
        "periode": PERIODE,
        "niveaus": NIVEAUS, "niveau_uitleg": NIVEAU_UITLEG,
        "doelen": soevereiniteit.DOELEN, "onderwerpen": ONDERWERP,
        "behoefte": _behoefte(),
        "vragen": [{**q, "relevant": f"vraag_{q['key']}_relevant",
                    "vraag": next(v["key"] for v in behoefte.VRAGEN if q["key"] in behoefte.feiten_van(v)),
                    "options": [{**o, "naam": _waarde(q["key"], o["value"])} for o in q["options"]]}
                   for q in bronnen.vragen()],
        # Feiten die niet gevraagd worden maar uit de toets volgen (afgeleid.py).
        "afgeleid": [{"key": k, "short": kort, "label": label, "toets": score}
                     for k, (score, kort, label) in afgeleid.AFGELEID.items()],
        "controles": [{**c, **_bron(c["source"])} for c in bronnen.controles()],
        "niet_meegenomen": [{**n, **_bron(n["source"])} for n in bronnen.niet_meegenomen()],
        "eisen": [_eis(e) for e in bronnen.eisen()],
        "waarschuwingen": bronnen.waarschuwingen(),
        "regels": regels,
        "cases": [_case(k, cases[k], labels, int(p.toets.hoog_vanaf)) for k in order],
        "toets": _toets(),
        "voorbeeld_toets": _voorbeeld(),
        "parameters": {"seal_bij_onbekend": int(p.aannames.seal_bij_onbekend), "hoog_vanaf": int(p.toets.hoog_vanaf),
                       "kort_hoog": int(p.toets.kort.hoog), "kort_laag": int(p.toets.kort.laag)},
        "bronnen": {k: {"name": v["name"], "category": v.get("category"), "url": v.get("url")}
                    for k, v in bronnen.bronnen().items()},
        "reform": {"naam": reform["naam"],
                   "eisen": [{**_eis(e), "reden": gewijzigd[e["id"]]["reden"]}
                             for e in bronnen.eisen_met(reform["wijzigingen"]) if e["id"] in gewijzigd],
                   "yaml": (bronnen.PACKAGE / "reforms" / "eigen_beleid.yaml").read_text("utf-8")},
        "wetten": [_wet(w, tbs) for w in bronnen.wetten()],
        # Stap 1: de routes naar een SEAL-voorstel, de eigen DACC-matrix en het minimum per SOV.
        "seal_routes": {**bronnen.seal_routes(),
                        "matrix": {k: {d: int(getattr(getattr(p.seal_routes.matrix, f"k{k}"), f"d{d}")) for d in range(1, 5)}
                                   for k in range(1, 5)},
                        "ondergrens": int(p.seal_routes.ondergrens),
                        # De weging per SOV komt uit de parameters (sov_score/weging), de teksten uit het bestand.
                        "sov": {k: {**v, "weging": float(getattr(p.sov_score.weging, f"sov_{k}"))}
                                for k, v in bronnen.seal_routes()["sov"].items()}},
        # Stap 2c: de conflictregels die meedoen met de geladen bibliotheek, en wat (nog) niet meedoet.
        "conflicten": [_conflict(r) for r in conflicten.actieve(bronnen.eisen())],
        "conflicten_niet_opgenomen": bronnen.conflicten_niet_opgenomen(),
        "data_act": {"max_opzegtermijn_maanden": int(da.max_opzegtermijn_maanden),
                     "max_overgangsperiode_dagen": int(da.max_overgangsperiode_dagen), "overstapkosten_tot": "2027-01-12"},
        "beleid": {"jaren": ["2025", PERIODE],
                   "wetten_yaml": (bronnen.SUBMISSION / "wetten.yaml").read_text("utf-8"),
                   "in_werking_yaml": (bronnen.PACKAGE / "parameters" / "wetten" / "data_act" / "in_werking.yaml")
                   .read_text("utf-8")},
    }
