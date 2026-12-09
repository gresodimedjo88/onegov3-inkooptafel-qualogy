"""Classificatietoets: walk through every question of the toets, next to the example.

Start from the worked example or from a blank form, answer the questions, and see the
profile (proceskritikaliteit, B, I, V) update as you go. The UI only asks and shows;
every outcome comes from inkooptafel.toets.profile() on data/toets.yaml, and the SEAL
level per objective from inkooptafel.advies on rules.yaml.

Run:  streamlit run submissions/team-inkooptafel/app.py   (then pick this page)
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import streamlit as st
import yaml
from inkooptafel import advies, catalog, selectie, toets

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))  # linking.py and state.py live next to app.py

import linking  # noqa: E402
import state  # noqa: E402

EXAMPLE_PATH = catalog.REPO_ROOT / "tooling" / "examples" / "assessment-example.yaml"
NA = "—"  # not answered
YESNO = {"ja": "Ja", "nee": "Nee", "weet-ik-niet": "Weet ik niet"}

T = catalog.load("toets")
EXAMPLE = catalog.load_file("assessment", EXAMPLE_PATH)["assessment"]
RULES = catalog.load_file("rules", HERE / "rules.yaml")
B_QS = T["biv"]["beschikbaarheid"]["questions"]
I_QS = T["biv"]["integriteit"]["questions"]
V_QS = T["biv"]["vertrouwelijkheid"]["questions"]
SCALE = {s["score"]: s["label"] for s in T["biv"]["scale"]}
KRIT = {v["id"]: v for v in T["proceskritikaliteit"]["values"]}
INPUTS = T["proceskritikaliteit"]["inputs"]


# ---------------------------------------------------------------- state <-> assessment

def fill(a: dict) -> None:
    """Put an assessment (the inner 'assessment' dict) into the widgets."""
    s = st.session_state
    s.t_object = a.get("object", "")
    s.t_level = a.get("level", "proces")
    pk = a.get("proceskritikaliteit", {})
    s.t_formeel = {True: "ja", False: "nee"}.get(pk.get("formeel_kritiek"), NA)
    s.t_gevolg = pk.get("gevolg_72u", NA)
    s.t_nood = pk.get("noodoplossing", NA)
    s.t_oordeel = pk.get("oordeel", NA)
    for q in B_QS:
        s[f"t_{q['id']}"] = a.get("beschikbaarheid", {}).get(q["id"], NA)
    for q in I_QS:
        s[f"t_{q['id']}"] = a.get("integriteit", {}).get(q["id"], NA)
    for q in V_QS:
        s[f"t_{q['id']}"] = a.get("vertrouwelijkheid", {}).get(q["id"], NA)
    s.t_leverancier = bool(a.get("leveranciersafhankelijk", False))


def collect() -> dict:
    """Read the widgets back into a schema-valid assessment document."""
    s = st.session_state
    pk = {}
    if s.t_formeel != NA:
        pk["formeel_kritiek"] = s.t_formeel == "ja"
    for key, field in (("t_gevolg", "gevolg_72u"), ("t_nood", "noodoplossing"), ("t_oordeel", "oordeel")):
        if s[key] != NA:
            pk[field] = s[key]
    a = {"object": s.t_object.strip() or "Mijn proces", "level": s.t_level}
    if pk:
        a["proceskritikaliteit"] = pk
    for section, qs in (("beschikbaarheid", B_QS), ("integriteit", I_QS), ("vertrouwelijkheid", V_QS)):
        answers = {q["id"]: s[f"t_{q['id']}"] for q in qs if s[f"t_{q['id']}"] != NA}
        if answers:
            a[section] = answers
    a["leveranciersafhankelijk"] = s.t_leverancier
    return {"assessment": a}


def load_example() -> None:
    fill(EXAMPLE)
    st.session_state.toets_loaded = collect()


def start_blank() -> None:
    fill({"object": "", "level": "proces"})
    st.session_state.toets_loaded = collect()
    st.session_state.toets_touched = True


def load_upload() -> None:
    up = st.session_state.get("t_upload")
    if up is None:
        return
    try:
        doc = yaml.safe_load(up.getvalue())
        errors = catalog.validate("assessment", doc)
    except yaml.YAMLError as e:
        errors = [str(e)]
    if not errors:
        try:  # unknown B choices only show up when scoring
            toets.profile(doc, T)
        except ValueError as e:
            errors = [str(e)]
    st.session_state.t_upload_error = errors or None
    if not errors:
        fill(doc["assessment"])
        st.session_state.toets_loaded = collect()
        st.session_state.toets_touched = True


# ---------------------------------------------------------------- widgets

def example_hint(text: str) -> None:
    if st.session_state.show_example:
        st.caption(f":blue[Voorbeeld:] {text}")


def unanswered(v) -> str:
    return "Niet beantwoord" if v == NA else str(v)


def b_label(q: dict, choice: str) -> str:
    return "Niet beantwoord" if choice == NA else f"{choice}  (score {q['choices'][choice]})"


def i_label(v) -> str:
    return "Niet beantwoord" if v == NA else f"{v} · {SCALE[v]}"


def v_label(v) -> str:
    return "Niet beantwoord" if v == NA else YESNO[v]


def biv_question(section: str, q: dict, options: list, label) -> None:
    st.radio(f"**{q['id']} · {q['topic']}**  \n{q['text']}", options, key=f"t_{q['id']}",
             format_func=label, horizontal=True)
    ex = EXAMPLE.get(section, {}).get(q["id"])
    example_hint(label(ex) if ex is not None else "niet beantwoord")


def score(x) -> str:
    return "onbekend" if x is None else f"{x} / 5"


def profile_rows(p: dict) -> list[tuple[str, str, str]]:
    return [
        ("Proceskritikaliteit", p["proceskritikaliteit"], p["proceskritikaliteit_reden"]),
        ("Beschikbaarheid (B)", score(p["B"]), ", ".join(p["B_bepaald_door"]) or "-"),
        ("Integriteit (I)", score(p["I"]), ", ".join(p["I_bepaald_door"]) or "-"),
        ("Vertrouwelijkheid (V)", p["V"], ", ".join(p["V_bepaald_door"]) or "-"),
        ("Leveranciersafhankelijk", "ja" if p["leveranciersafhankelijk"] else "nee", ""),
    ]


# ---------------------------------------------------------------- page

st.set_page_config(page_title="Classificatietoets", layout="wide", initial_sidebar_state="expanded")
state.keep()
if "t_object" not in st.session_state:
    saved = st.session_state.get("toets_doc")
    fill(saved["assessment"] if saved else EXAMPLE)
    st.session_state.toets_loaded = collect()
st.session_state.setdefault("show_example", True)

with st.sidebar:
    st.markdown("**Start from**")
    c1, c2 = st.columns(2)
    c1.button("Example", on_click=load_example, width="stretch",
              help=f"Fill in the worked example: {EXAMPLE['object']}")
    c2.button("Blank", on_click=start_blank, width="stretch",
              help="Clear every answer and run your own assessment.")
    st.file_uploader("Or load a saved assessment (YAML)", type=["yaml", "yml"], key="t_upload",
                     on_change=load_upload)
    if st.session_state.get("t_upload_error"):
        st.error("That file is not a valid assessment:\n\n" + "\n".join(
            f"- {e}" for e in st.session_state.t_upload_error))
    st.toggle("Show the example's answer under each question", key="show_example")
    st.caption("BETA toets, still being developed. Prototype, not legal advice.")

st.title("Classificatietoets")
st.caption("Every question of the toets (stap 0 en 4, data/toets.yaml). Answer what you know; "
           "leave the rest open. \"Weet ik niet\" means: find out, do not guess.")

left, right = st.columns([1.6, 1], gap="large")

with left:
    with st.container(border=True):
        st.markdown("**Wat beoordeel je?**")
        c1, c2 = st.columns([3, 1])
        c1.text_input("Proces, dienst of data-element", key="t_object",
                      placeholder="Bijv. vergunningverlening")
        c2.selectbox("Niveau", ["proces", "data-element"], key="t_level")
        example_hint(EXAMPLE["object"])
        st.toggle("Afhankelijk van een leverancier of platform", key="t_leverancier")
        example_hint("ja" if EXAMPLE.get("leveranciersafhankelijk") else "nee")

    tab_k, tab_b, tab_i, tab_v = st.tabs(["0 · Proceskritikaliteit", "B · Beschikbaarheid",
                                          "I · Integriteit", "V · Vertrouwelijkheid"])
    ex_pk = EXAMPLE.get("proceskritikaliteit", {})

    with tab_k:
        with st.expander("Wat betekenen de waarden?"):
            for v in KRIT.values():
                st.markdown(f"**{v['label']}**: {v['when']}")
        st.radio("**Formeel als kritiek aangewezen?**", [NA, "ja", "nee"], key="t_formeel", horizontal=True,
                 format_func=unanswered)
        example_hint({True: "ja", False: "nee"}.get(ex_pk.get("formeel_kritiek"), "niet beantwoord"))
        st.radio("**Gevolg bij 72 uur uitval**", [NA, *INPUTS["gevolg_72u"]], key="t_gevolg", horizontal=True,
                 format_func=unanswered)
        example_hint(ex_pk.get("gevolg_72u", "niet beantwoord"))
        st.radio("**Is er een betrouwbare noodoplossing?**", [NA, *INPUTS["noodoplossing"]], key="t_nood",
                 horizontal=True, format_func=unanswered)
        example_hint(ex_pk.get("noodoplossing", "niet beantwoord"))
        st.radio("**Oordeel proceseigenaar** (kern of ondersteunend kan alleen een mens beslissen)",
                 [NA, *KRIT], key="t_oordeel", horizontal=True,
                 format_func=lambda v: "Geen oordeel" if v == NA else KRIT[v]["label"])
        example_hint(KRIT[ex_pk["oordeel"]]["label"] if "oordeel" in ex_pk else "geen oordeel")

    with tab_b:
        st.info(T["biv"]["beschikbaarheid"]["question"] + "  \n" + T["biv"]["beschikbaarheid"]["note"]
                + " De eindscore is de **hoogste** score.", icon=":material/schedule:")
        for q in B_QS:
            biv_question("beschikbaarheid", q, [NA, *q["choices"]], lambda c, q=q: b_label(q, c))

    with tab_i:
        st.info(T["biv"]["integriteit"]["question"] + "  \n" + T["biv"]["integriteit"]["note"]
                + " De eindscore is de **hoogste** score.", icon=":material/verified:")
        for q in I_QS:
            biv_question("integriteit", q, [NA, 1, 2, 3, 4, 5], i_label)

    with tab_v:
        with st.expander("Beslisregels en niveaus"):
            for lvl in T["biv"]["vertrouwelijkheid"]["levels"]:
                st.markdown(f"**{lvl['label']}**: {lvl['description']}")
            for r in T["biv"]["vertrouwelijkheid"]["decision_rules"]:
                if "if_any_yes" in r:
                    st.markdown(f"- **{r['level']}** als een van {', '.join(r['if_any_yes'])} = ja")
                elif "if_all_no" in r:
                    st.markdown(f"- **{r['level']}** als {', '.join(r['if_all_no'])} = nee "
                                f"en {', '.join(r['and_yes'])} = ja")
                else:
                    st.markdown(f"- **{r['level']}** in alle andere gevallen")
        for q in V_QS:
            biv_question("vertrouwelijkheid", q, [NA, *YESNO], v_label)

doc = collect()
mine = toets.profile(doc, T)
example = toets.profile({"assessment": EXAMPLE}, T)
if doc != st.session_state.get("toets_loaded"):
    st.session_state.toets_touched = True  # you changed an answer: this is now your own toets
st.session_state.toets_doc = doc
st.session_state.toets_full = mine
st.session_state.toets_profile = linking.normalize(mine)

with right:
    st.subheader("Uitkomst")
    st.caption("Updates as you answer. Computed by inkooptafel.toets, no language model.")
    if st.session_state.get("toets_touched"):
        st.success("This outcome now feeds the requirements page.", icon=":material/link:")
        c1, c2 = st.columns(2)
        c1.page_link("app.py", label="Requirements", icon=":material/gavel:")
        c2.page_link("pages/2_How_it_links.py", label="How it links", icon=":material/account_tree:")
    else:
        st.caption("Change any answer, or start blank, to use your own outcome on the requirements page.")
    table = "| | Jouw toets | Voorbeeld |\n|---|---|---|\n" + "\n".join(
        f"| {name} | **{val}**<br>:gray[{why}] | {ex_val} |"
        for (name, val, why), (_, ex_val, _) in zip(profile_rows(mine), profile_rows(example), strict=True))
    st.markdown(table, unsafe_allow_html=True)

    todo = []
    if mine["proceskritikaliteit"] in {"onbekend", toets.NEEDS_JUDGEMENT}:
        todo.append(f"Proceskritikaliteit: {mine['proceskritikaliteit_reden']}")
    if mine["B"] is None:
        todo.append("Beschikbaarheid: nog geen vraag beantwoord")
    if mine["I"] is None:
        todo.append("Integriteit: nog geen vraag beantwoord")
    if mine["V"] == "onbekend":
        todo.append(f"Vertrouwelijkheid onbekend: {', '.join(mine['V_bepaald_door'])}")
    if todo:
        st.warning("Nog uit te zoeken:\n" + "\n".join(f"- {t}" for t in todo), icon=":material/help:")

    if mine["B"] is not None or mine["I"] is not None:
        with st.container(border=True):
            st.markdown("**BIO2-advies**")
            if mine["B"] is not None:
                st.markdown(f"B {mine['B']}: {T['biv']['beschikbaarheid']['bio2_advice'][mine['B']]}")
            if mine["I"] is not None:
                st.markdown(f"I {mine['I']}: {T['biv']['integriteit']['bio2_advice'][mine['I']]}")

    result = advies.advise(mine, RULES)
    with st.container(border=True):
        st.markdown("**SEAL-minimum per doel** :gray[(rules.yaml)]")
        if result["sovereignty"]:
            st.markdown("\n".join(f"- {selectie.SOV_NAMES[o]}: **{lvl}**"
                                  for o, lvl in result["sovereignty"].items()))
            with st.expander(f"Waarom ({len(result['matched'])} regels)"):
                for m in result["matched"]:
                    st.markdown(f"**{m['id']}**  \n:gray[{m['rationale']}]")
        else:
            st.caption("No rule applies to this outcome yet; every objective follows the overall SEAL level.")
        st.caption("Thresholds in rules.yaml are our assumptions. Here the supplier dependency comes "
                   "from the toets; on the requirements page it comes from \"Will the supplier run the "
                   "service\".")

    # Follow-up from the toets. "Hoog" = 4 or more and V = Geheim are our assumptions.
    triggers = {
        "hoge-beschikbaarheid": (mine["B"] or 0) >= 4,
        "hoge-integriteit": (mine["I"] or 0) >= 4,
        "hoge-vertrouwelijkheid": mine["V"] == "geheim",
        "leveranciersafhankelijkheid": mine["leveranciersafhankelijk"],
    }
    follow = [f for f in T.get("follow_up", []) if triggers.get(f["trigger"])]
    if follow:
        with st.expander(f"Vervolgafspraken ({len(follow)})"):
            for f in follow:
                st.markdown(f"**{f['discuss']}**: {f['record']}")
            st.caption("Our assumption: 'hoog' = 4 or more, V = Geheim.")

    slug = re.sub(r"[^a-z0-9]+", "-", doc["assessment"]["object"].lower()).strip("-") or "assessment"
    errors = catalog.validate("assessment", doc)
    if errors:
        st.error("Assessment does not match the schema:\n" + "\n".join(f"- {e}" for e in errors))
    out = yaml.safe_dump(doc, allow_unicode=True, sort_keys=False)
    st.download_button("Download your assessment (YAML)", out,
                       file_name=f"{slug}.yaml", mime="application/x-yaml", icon=":material/download:")
    st.caption(f"Works with the CLI: python -m inkooptafel.toets {slug}.yaml")
