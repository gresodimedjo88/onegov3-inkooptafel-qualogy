"""Excel-overzicht van de eisenlijst, gegenereerd uit requirements.yaml, questions.yaml en cases/.

De YAML-bestanden zijn de bron van waarheid; dit script maakt er een leesbaar overzicht van.
Draai het opnieuw na elke wijziging:

    pip install openpyxl
    python submissions/qualogy/export_excel.py   (vanuit de repo-root, met tooling geïnstalleerd)

Het resultaat (Eisenlijst inkooptafel.xlsx) staat in .gitignore: het is een afgeleid bestand.
"""

from __future__ import annotations

import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tooling"))
from inkooptafel import advies, catalog, selectie  # noqa: E402


def met_toetsfeiten(doc: dict, hoog_vanaf: int = 4) -> dict:
    """B hoog en I hoog uit het profiel van de case, zoals openfisca_inkooptafel/afgeleid.py."""
    prof = doc.get("profile") or {}
    scope = dict(doc["scope"])
    for feit, letter in (("beschikbaarheid_hoog", "B"), ("integriteit_hoog", "I")):
        scope[feit] = None if not prof.get(letter) else prof[letter] >= hoog_vanaf
    return {**doc, "scope": scope}

SEALS = ["SEAL-1", "SEAL-2", "SEAL-3", "SEAL-4"]
SOVS = {
    "SOV-1": "Strategisch", "SOV-2": "Juridisch", "SOV-3": "Data en AI", "SOV-4": "Operationeel",
    "SOV-5": "Toeleveringsketen", "SOV-6": "Technologie", "SOV-7": "Beveiliging", "SOV-8": "Duurzaamheid",
}
LAAG_LABEL = {
    "wet": "1 Wet (ondergrens)", "aanbestedingsrecht": "2 Aanbestedingsrecht",
    "contractvoorwaarden": "3 Contractvoorwaarden", "normen": "4 Normen en kaders",
    "classificatie": "Classificatie (BIV)",
}
LAAG_FILL = {
    "wet": "FDE2E2", "contractvoorwaarden": "E0E7FF", "normen": "DCFCE7", "classificatie": "FEF3C7",
}
STATUS_FILL = {"gekozen": "BBF7D0", "open": "FDE68A", "weg": "E5E7EB"}

HEADER_FONT = Font(bold=True, color="FFFFFF")
HEADER_FILL = PatternFill("solid", fgColor="1F3A5F")
THIN = Side(style="thin", color="D1D5DB")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
WRAP = Alignment(wrap_text=True, vertical="top")


def fill(hex_: str) -> PatternFill:
    return PatternFill("solid", fgColor=hex_)


def table(ws, headers: list[str], rows: list[list], widths: list[int], start_row: int = 1) -> None:
    for c, h in enumerate(headers, 1):
        cell = ws.cell(row=start_row, column=c, value=h)
        cell.font, cell.fill, cell.alignment, cell.border = HEADER_FONT, HEADER_FILL, WRAP, BORDER
    for r, row in enumerate(rows, start_row + 1):
        for c, v in enumerate(row, 1):
            cell = ws.cell(row=r, column=c, value=v)
            cell.alignment, cell.border = WRAP, BORDER
    for c, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(c)].width = w
    ws.freeze_panes = ws.cell(row=start_row + 1, column=2)
    ws.auto_filter.ref = f"A{start_row}:{get_column_letter(len(headers))}{start_row + len(rows)}"


def fmt_condition(applies: dict, short: dict, labels: dict) -> str:
    parts = []
    for flag, wanted in (applies or {}).items():
        vals = wanted if isinstance(wanted, list) else [wanted]
        shown = " of ".join(labels.get(flag, {}).get(v, str(v)) for v in vals)
        parts.append(f"{short.get(flag, flag)} = {shown}")
    return "\n".join(parts) or "altijd"


def main() -> Path:
    lib = catalog.load_file("requirements", HERE / "requirements.yaml")
    rules = catalog.load_file("rules", HERE / "rules.yaml")
    reqs = lib["requirements"]
    questions = catalog.load_yaml(HERE / "questions.yaml")["questions"]
    sources = {s["id"]: s for s in catalog.load("sources")["sources"]}
    cases = {p.stem: catalog.load_file("scope", p) for p in sorted((HERE / "cases").glob("*.yaml"))}

    short = {q["key"]: q["short"] for q in questions}
    labels = {q["key"]: {o["value"]: ("ja" if o["value"] is True else "nee" if o["value"] is False else o["value"])
                         for o in q["options"]} for q in questions}

    wb = Workbook()

    # --- Toelichting -----------------------------------------------------------
    ws = wb.active
    ws.title = "Toelichting"
    lines = [
        ("Eisenlijst Inkooptafel - team Qualogy", True),
        ("Gegenereerd uit requirements.yaml, questions.yaml en cases/. Pas de YAML aan, niet dit bestand.", False),
        ("", False),
        ("Hoe het werkt", True),
        ("SEAL-niveau = zwaarte: een eis geldt alleen op de SEAL-niveaus die bij die eis staan.", False),
        ("Behoeftestelling = breedte: een eis geldt alleen als alle voorwaarden onder 'Geldt als' kloppen.", False),
        ("Wettelijke ondergrens (laag 1): geldt op elk SEAL-niveau zodra de voorwaarden kloppen.", False),
        ("Weet ik niet = eerst uitzoeken: de eis valt niet weg, maar komt in 'open'.", False),
        ("Elke eis die wegvalt, krijgt de reden uit 'Waarom niet'.", False),
        ("", False),
        ("Tabbladen", True),
        ("Eisen: alle eisen met SEAL-niveau, doel, voorwaarden, bron, toetsing en redenen.", False),
        ("Scopevragen: de vragen aan de inkoper, met herkomst in de behoeftestelling.", False),
        ("Cases: per case welke eisen gekozen, open of weggelaten zijn, met reden.", False),
        ("Dekking: aantal eisen per soevereiniteitsdoel en SEAL-niveau.", False),
        ("Bronnen: gebruikte bronnen met link.", False),
        ("Controles: aanbestedingsrechtelijke toetsen op de set, en wat bewust niet is meegenomen.", False),
        ("", False),
        ("Status", True),
        (f"{len(reqs)} eisen, {len(questions)} scopevragen, {len(cases)} cases.", False),
        ("Eerste versie: elke eis moet nog tegen de bron gecontroleerd worden. Geen juridisch advies.", False),
        ("Geen SVB-materiaal opgenomen: dat is alleen via Alkemio gedeeld.", False),
    ]
    for r, (text, bold) in enumerate(lines, 1):
        ws.cell(row=r, column=1, value=text).font = Font(bold=bold, size=14 if r == 1 else 11)
    ws.column_dimensions["A"].width = 110
    r = len(lines) + 2
    ws.cell(row=r, column=1, value="Kleuren laag").font = Font(bold=True)
    for i, (laag, color) in enumerate(LAAG_FILL.items(), 1):
        ws.cell(row=r + i, column=1, value=LAAG_LABEL[laag]).fill = fill(color)

    # --- Eisen -----------------------------------------------------------------
    ws = wb.create_sheet("Eisen")
    headers = ["ID", "Laag", "Type", "Wettelijke ondergrens", *SEALS, "Doel (SOV)", "Titel", "Eistekst",
               "Geldt als", "Waarom wel", "Waarom niet (per voorwaarde)", "Bron", "Artikel", "Bronnaam",
               "Toetsing", "Marktimpact", "Geldig vanaf", "Gedekt door", "Herkomst behoeftestelling"]
    rows = []
    for q in reqs:
        levels = SEALS if q.get("floor") else q["levels"]
        rows.append([
            q["id"], LAAG_LABEL.get(q.get("laag"), ""), q["type"], "ja" if q.get("floor") else "",
            *["✓" if s in levels else "" for s in SEALS],
            "\n".join(f"{s} {SOVS[s]}" for s in q.get("sov") or []),
            q.get("title", ""), q["text"], fmt_condition(q.get("applies_when"), short, labels),
            q.get("rationale", ""),
            "\n".join(f"{short.get(f, f)}: {t}" for f, t in (q.get("why_not") or {}).items()),
            q["source"], q.get("article", ""), sources.get(q["source"], {}).get("name", ""),
            q.get("toetsing", ""), q.get("marktimpact", ""), q.get("geldig_vanaf", ""),
            q.get("gedekt_door", ""), ", ".join(q.get("herkomst") or []),
        ])
    table(ws, headers, rows, [26, 18, 16, 11, 8, 8, 8, 8, 18, 30, 60, 28, 45, 60, 18, 16, 24, 40, 11, 12, 24, 16])
    for r, q in enumerate(reqs, 2):
        ws.cell(row=r, column=1).fill = fill(LAAG_FILL.get(q.get("laag"), "FFFFFF"))
        ws.cell(row=r, column=2).fill = fill(LAAG_FILL.get(q.get("laag"), "FFFFFF"))
        if q.get("marktimpact") == "hoog":
            ws.cell(row=r, column=19).fill = fill("FCA5A5")
        for c in range(5, 9):
            ws.cell(row=r, column=c).alignment = Alignment(horizontal="center", vertical="top")

    # --- Scopevragen -----------------------------------------------------------
    ws = wb.create_sheet("Scopevragen")
    use = {q["key"]: 0 for q in questions}
    for q in reqs:
        for f in q.get("applies_when") or {}:
            use[f] = use.get(f, 0) + 1
    rows = [[q["key"], q["section"], q["label"], "\n".join(f"{labels[q['key']][o['value']]}: {o['label']}"
             if not isinstance(o["value"], bool) else o["label"] for o in q["options"]),
             "ja" if q.get("unknown") else "", ", ".join(q.get("herkomst") or []), q.get("afgeleid", ""),
             q.get("help", ""), use.get(q["key"], 0)] for q in questions]
    table(ws, ["Vlag", "Sectie", "Vraag aan de inkoper", "Antwoorden", "'Weet ik niet' mogelijk",
               "Herkomst behoeftestelling", "Automatisch afgeleid uit", "Toelichting", "Aantal eisen"],
          rows, [24, 22, 55, 45, 12, 16, 40, 45, 10])

    # --- Cases -----------------------------------------------------------------
    ws = wb.create_sheet("Cases")
    names = list(cases)
    results = {}
    for name, doc in cases.items():
        objectives, _ = advies.objectives_for(doc, rules)
        afgeleid_doc = met_toetsfeiten(doc)
        sel, open_, out = selectie.select({**afgeleid_doc, "objectives": objectives}, lib)
        st = {r["id"]: ("gekozen", "") for r in sel}
        st |= {r["id"]: ("open", f"Eerst uitzoeken: {short.get(f, f)}") for r, f in open_}
        st |= {r["id"]: ("weg", reason) for r, reason in out}
        results[name] = (st, len(sel), len(open_), len(out))
    ws.cell(row=1, column=1, value="Case").font = Font(bold=True)
    for c, name in enumerate(names):
        doc = cases[name]
        col = 3 + 2 * c
        ws.cell(row=1, column=col, value=doc.get("name", name)).font = Font(bold=True)
        ws.cell(row=2, column=col, value=f"SEAL: {doc['seal']}")
        _, n_in, n_open, n_out = results[name]
        ws.cell(row=3, column=col, value=f"gekozen {n_in} · open {n_open} · weg {n_out}")
        ws.cell(row=4, column=col, value="\n".join(
            f"{short.get(k, k)}: {'?' if v is None else labels.get(k, {}).get(v, v)}" for k, v in doc["scope"].items()))
        ws.cell(row=4, column=col).alignment = WRAP
        ws.merge_cells(start_row=1, start_column=col, end_row=1, end_column=col + 1)
    ws.row_dimensions[4].height = 330
    headers = ["ID", "Titel"]
    for name in names:
        headers += [f"{name}: status", f"{name}: reden"]
    rows = []
    for q in reqs:
        row = [q["id"], q.get("title", "")]
        for name in names:
            status, reason = results[name][0][q["id"]]
            row += [status, reason]
        rows.append(row)
    table(ws, headers, rows, [26, 34] + [11, 45] * len(names), start_row=6)
    for r in range(7, 7 + len(rows)):
        for c in range(len(names)):
            cell = ws.cell(row=r, column=3 + 2 * c)
            cell.fill = fill(STATUS_FILL[cell.value])
    ws.freeze_panes = "C7"

    # --- Dekking ---------------------------------------------------------------
    ws = wb.create_sheet("Dekking")
    rows = []
    for sov, label in SOVS.items():
        row = [f"{sov} {label}"]
        for s in SEALS:
            row.append(sum(1 for q in reqs if sov in (q.get("sov") or [])
                           and (q.get("floor") or s in q["levels"])))
        row.append(sum(1 for q in reqs if sov in (q.get("sov") or [])))
        rows.append(row)
    rows.append(["Zonder doel", *[sum(1 for q in reqs if not q.get("sov") and (q.get("floor") or s in q["levels"]))
                                  for s in SEALS], sum(1 for q in reqs if not q.get("sov"))])
    table(ws, ["Doel", *[f"Eisen op {s}" for s in SEALS], "Totaal"], rows, [28, 14, 14, 14, 14, 10])
    base = len(rows) + 3
    ws.cell(row=base, column=1, value="Per laag en type").font = Font(bold=True)
    layer_rows = []
    for laag in LAAG_FILL:
        layer_rows.append([LAAG_LABEL[laag],
                           sum(1 for q in reqs if q.get("laag") == laag and q["type"] == "eis"),
                           sum(1 for q in reqs if q.get("laag") == laag and q["type"] == "gunningscriterium")])
    table(ws, ["Laag", "Eisen", "Gunningscriteria"], layer_rows, [28, 14, 16], start_row=base + 1)
    ws.freeze_panes = None

    # --- Bronnen ---------------------------------------------------------------
    ws = wb.create_sheet("Bronnen")
    count = {}
    for q in reqs:
        count[q["source"]] = count.get(q["source"], 0) + 1
    ctrl = {c["source"] for c in lib.get("controles", [])}
    skip = {n["source"]: n["reason"] for n in lib.get("niet_meegenomen", [])}

    def role(sid: str) -> str:
        if count.get(sid):
            return "bron van eisen"
        if sid in ctrl:
            return "controle"
        if sid in skip:
            return "bewust niet: " + skip[sid]
        return "niet gebruikt"

    order = sorted(sources, key=lambda sid: (-count.get(sid, 0), role(sid), sid))
    rows = [[sid, sources[sid]["name"], sources[sid]["category"], sources[sid].get("url") or "",
             sources[sid]["origin"], role(sid), count.get(sid, 0)] for sid in order]
    table(ws, ["Bron-id", "Naam", "Categorie", "Link", "Herkomst", "Rol in de eisenlijst", "Aantal eisen"],
          rows, [26, 60, 14, 60, 16, 40, 12])

    # --- Controles -------------------------------------------------------------
    ws = wb.create_sheet("Controles")
    rows = [[c["id"], c.get("title", ""), c["text"], c.get("trigger", ""), c["source"], c.get("article", "")]
            for c in lib.get("controles", [])]
    table(ws, ["ID", "Controle", "Wat", "Wanneer", "Bron", "Artikel"], rows, [24, 28, 80, 30, 22, 16])
    base = len(rows) + 3
    ws.cell(row=base, column=1, value="Bewust niet meegenomen").font = Font(bold=True, size=12)
    rows2 = [[n["source"], n.get("name", ""), n["reason"]] for n in lib.get("niet_meegenomen", [])]
    table(ws, ["Bron", "Naam", "Waarom niet"], rows2, [24, 28, 80], start_row=base + 1)
    ws.freeze_panes = None

    out = HERE / "Eisenlijst inkooptafel.xlsx"
    wb.save(out)
    return out


if __name__ == "__main__":
    print(main())
