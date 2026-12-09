"""Five-minute question flow: from SEAL level and scope to a focused requirement set.

The UI only asks questions and shows results. Every decision is made by
inkooptafel.selectie.select() on the data files next to this script.

Run:  streamlit run submissions/team-inkooptafel/app.py
"""

from __future__ import annotations

import re
from pathlib import Path

import linking
import state
import streamlit as st
from inkooptafel import advies, catalog, selectie

HERE = Path(__file__).resolve().parent
DONT_KNOW = "?"
SEALS = ["SEAL-1", "SEAL-2", "SEAL-3", "SEAL-4"]
KIND = {"eis": "Requirement", "gunningscriterium": "Award criterion"}
SAME = "="
KRIT = {"kritiek": "Critical", "kern": "Core", "ondersteunend": "Supporting", "onbekend": "Unknown"}
CONF = {"openbaar": "Public", "vertrouwelijk": "Confidential", "geheim": "Secret", "onbekend": "Unknown"}
SCORES = [1, 2, 3, 4, 5, DONT_KNOW]
MINE, CASE = "mine", "case"
SOURCE_LABEL = {MINE: "My toets", CASE: "This demo case"}


def load():  # no cache: an edited YAML file shows on the next interaction
    questions = catalog.load_yaml(HERE / "questions.yaml")["questions"]
    library = catalog.load_file("requirements", HERE / "requirements.yaml")
    cases = [catalog.load_file("scope", p) for p in sorted((HERE / "cases").glob("*.yaml"))]
    sources = {s["id"]: s for s in catalog.load("sources")["sources"]}
    rules = catalog.load_file("rules", HERE / "rules.yaml")
    return questions, library, {c["name"]: c for c in cases}, sources, rules


questions, library, cases, sources, rules = load()
RULES_BY_ID = {r["id"]: r for r in rules["rules"]}
ask = {q["key"]: q["label"] for q in questions}
# Only objectives the library uses: changing any other would change nothing.
OBJECTIVES = sorted({s for r in library["requirements"] for s in r.get("sov") or []},
                    key=lambda s: int(s.split("-")[1]))


def load_case():
    doc = cases[st.session_state.case]
    st.session_state.seal = doc["seal"]
    for sov in OBJECTIVES:
        st.session_state[f"obj_{sov}"] = (doc.get("objectives") or {}).get(sov, SAME)
    for q in questions:
        value = doc["scope"].get(q["key"])
        st.session_state[q["key"]] = DONT_KNOW if value is None else value
    st.session_state.p_sig = None  # the toets outcome is (re)applied by sync_profile()


def apply_profile(prof: dict | None) -> None:
    """Put a toets outcome (from the toets page or the case) into the classification widgets."""
    prof = prof or {}
    st.session_state.use_toets = bool(prof)
    st.session_state.p_krit = prof.get("proceskritikaliteit") or "onbekend"
    st.session_state.p_V = prof.get("V") or "onbekend"
    for k in "BI":
        st.session_state[f"p_{k}"] = DONT_KNOW if prof.get(k) is None else prof[k]


def sync_profile() -> tuple[str, dict | None]:
    """Which toets outcome feeds this page: your own toets once you did one, else the case's.

    Re-applied only when that outcome changes, so values set by hand stay until then.
    """
    ss = st.session_state
    mine = ss.get("toets_profile") if ss.get("toets_touched") else None
    if mine:
        ss.setdefault("p_source", MINE)
    source = ss.get("p_source", CASE) if mine else CASE
    src = mine if source == MINE else linking.normalize(cases[ss.case].get("profile"))
    sig = repr((source, src, ss.case))
    if ss.get("p_sig") != sig:
        apply_profile(src)
        ss.p_sig = sig
    return source, src


def current_profile() -> dict | None:
    if not st.session_state.use_toets:
        return None
    score = {k: None if st.session_state[f"p_{k}"] == DONT_KNOW else st.session_state[f"p_{k}"] for k in "BI"}
    return {"proceskritikaliteit": st.session_state.p_krit, "V": st.session_state.p_V, **score}


def question(q: dict) -> None:
    labels = {o["value"]: o["label"] for o in q["options"]}
    if q.get("unknown"):
        labels[DONT_KNOW] = "Don't know"
    st.radio(q["label"], list(labels), key=q["key"], horizontal=True,
             format_func=labels.get, help=q.get("help"))


def source_line(req: dict) -> str:
    src = sources[req["source"]]
    name = f"[{src['name']}]({src['url']})" if src.get("url") else src["name"]
    return f"Source: {name}" + (f", {req['article']}" if req.get("article") else "")


OPTION = {q["key"]: {o["value"]: o["label"] for o in q["options"]} for q in questions}
SHORT = {q["key"]: q.get("short", q["label"]) for q in questions}
MARK = {True: ":green[:material/check:]", False: ":red[:material/close:]", None: ":orange[:material/help:]"}


def conditions(req: dict, seal: str, scope: dict, objectives: dict) -> list[tuple[str, bool | None]]:
    """The rule of one requirement as readable lines, each checked against the answers."""
    if req.get("floor"):
        rows = [("Any SEAL level (legal minimum)", True)]
    else:
        levels = sorted(req["levels"])
        if levels == SEALS:
            text = "Any SEAL level"
        elif levels == SEALS[SEALS.index(levels[0]):]:
            text = f"{levels[0]} or higher"
        else:
            text = f"SEAL level is {' or '.join(levels)}"
        active = selectie.active_levels(req, seal, objectives)
        if None not in active:
            names = " or ".join(selectie.SOV_NAMES[s].lower() for s in active)
            now = ", ".join(sorted(set(active.values())))
            text = f"{text} for {names} sovereignty (set to {now})"
        rows = [(text, selectie.level_ok(req, seal, objectives))]
    for flag, wanted in (req.get("applies_when") or {}).items():
        values = wanted if isinstance(wanted, list) else [wanted]
        text = f"{SHORT[flag]}: {' or '.join(OPTION[flag][v] for v in values)}"
        value = scope.get(flag)
        rows.append((text, None if value is None else selectie.holds(value, wanted)))
    return rows


def rule_text(req: dict, sep: str) -> str:
    return sep.join(f"{MARK[ok]} {text}" for text, ok in conditions(req, seal, scope, objectives))


def plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


state.keep()
st.set_page_config(page_title="Inkooptafel", layout="wide", initial_sidebar_state="expanded")
if "case" not in st.session_state:
    st.session_state.case = next(iter(cases))
    load_case()
source, source_profile = sync_profile()

with st.sidebar:
    st.selectbox("Demo case", list(cases), key="case", on_change=load_case,
                 help="Fills in the answers for one of the supplied procurement cases.")
    st.caption("Prototype. Requirement texts must be checked against their sources before use in a "
               "tender. Not legal advice.")

st.title("Requirements that fit your procurement")
st.caption("Answer the questions on the left. The list on the right updates as you go.")

left, right = st.columns([1, 1.5], gap="large")

with left:
    with st.container(border=True):
        st.markdown("**Classification**")
        if st.session_state.get("toets_touched") and st.session_state.get("toets_profile"):
            st.radio("Toets outcome from", [MINE, CASE], key="p_source", horizontal=True,
                     format_func=SOURCE_LABEL.get,
                     help="Your own answers on the Classificatietoets page, or the outcome assumed for "
                          "this demo case.")
        else:
            st.caption("Using the toets outcome assumed for this demo case.")
            st.page_link("pages/1_Classificatietoets.py", label="Run your own toets",
                         icon=":material/checklist:")
        st.toggle("Use the toets outcome", key="use_toets",
                  help="The outcome of the classificatietoets for the process this system supports. "
                       "It sets the SEAL level per objective through the rules in rules.yaml.")
        if st.session_state.use_toets:
            c1, c2 = st.columns(2)
            c1.selectbox("Process criticality", list(KRIT), key="p_krit", format_func=KRIT.get)
            c2.selectbox("Confidentiality (V)", list(CONF), key="p_V", format_func=CONF.get)
            c1.selectbox("Availability (B)", SCORES, key="p_B",
                         format_func=lambda v: "Unknown" if v == DONT_KNOW else f"{v} of 5")
            c2.selectbox("Integrity (I)", SCORES, key="p_I",
                         format_func=lambda v: "Unknown" if v == DONT_KNOW else f"{v} of 5")
            hand = linking.overrides(current_profile(), source_profile)
            if hand:
                was = ", ".join(f"{k if len(k) == 1 else 'criticality'} (was {v})" for k, v in hand.items())
                st.caption(f":orange[:material/edit: Set by hand: {was}]")
                st.button(f"Reset to {SOURCE_LABEL[source].lower()}", on_click=apply_profile,
                          args=(source_profile,), icon=":material/undo:")
        supplier = st.session_state.leverancier_beheert_dienst
        pre = {"seal": st.session_state.seal, "profile": current_profile(),
               "scope": {"leverancier_beheert_dienst": None if supplier == DONT_KNOW else supplier}}
        derived, matched = advies.objectives_for(pre, rules)
        if st.session_state.use_toets:
            if st.session_state.p_V == "onbekend":
                st.caption(":orange[:material/help:] Confidentiality is unknown, so data sovereignty "
                           "follows the overall level. Find out first.")
            if matched:
                with st.expander(f"Why these levels ({plural(len(matched), 'rule')})"):
                    for m in matched:
                        sets = ", ".join(f"{selectie.SOV_NAMES[o].lower()} {lvl}"
                                         for o, lvl in RULES_BY_ID[m["id"]]["sovereignty"].items())
                        st.markdown(f"**{m['id']}** sets {sets}  \n:gray[{m['rationale']}]")
            else:
                st.caption("No rule applies to this outcome; every objective follows the overall level.")

    with st.container(border=True):
        st.markdown("**The purchase**")
        st.radio("SEAL level", SEALS, key="seal", horizontal=True,
                 help="The indicative level from the DACC matrix (step 02).")
        changed = [s for s in OBJECTIVES if st.session_state.get(f"obj_{s}", SAME) != SAME]
        notes = ([f"{len([s for s in OBJECTIVES if s in derived])} from toets"] if derived else []) + \
                ([f"{len(changed)} changed by hand"] if changed else [])
        with st.expander("Level per objective" + (f" ({', '.join(notes)})" if notes else "")):
            st.caption("Not every objective needs the same level. The toets outcome sets some; you can "
                       "still raise or lower one where you can explain why.")
            cols = st.columns(2)
            for i, sov in enumerate(OBJECTIVES):
                cols[i % 2].selectbox(
                    selectie.SOV_NAMES[sov], [SAME, *SEALS], key=f"obj_{sov}",
                    format_func=lambda v, s=sov, overall=st.session_state.seal: v if v != SAME else (
                        f"From toets ({derived[s]})" if s in derived else f"Same ({overall})"))
        for q in questions:
            if q.get("section") == "The purchase":
                question(q)
    with st.container(border=True):
        st.markdown("**The data**")
        for q in questions:
            if q.get("section") != "The purchase":
                question(q)

scope = {q["key"]: (None if st.session_state[q["key"]] == DONT_KNOW else st.session_state[q["key"]])
         for q in questions}
seal = st.session_state.seal
manual = {s: st.session_state[f"obj_{s}"] for s in OBJECTIVES if st.session_state[f"obj_{s}"] != SAME}
objectives = {**derived, **manual}
doc = {"name": st.session_state.case, "seal": seal, "objectives": objectives, "scope": scope}
selected, open_, left_out = selectie.select(doc, library)

st.session_state.link_inputs = {
    "case": st.session_state.case, "seal": seal, "scope": scope, "manual": manual,
    "profile": current_profile(), "source": source, "source_profile": source_profile,
}

with right:
    st.subheader(f"{plural(len(selected), 'requirement')} for your tender")
    st.page_link("pages/2_How_it_links.py", label="See how the toets leads to these requirements",
                 icon=":material/account_tree:")

    if open_:
        flags = list(dict.fromkeys(flag for _, flag in open_))
        lines = "\n".join(f"- {ask[f]}" for f in flags)
        st.warning(f"Answer {plural(len(flags), 'question')} to settle "
                   f"{plural(len(open_), 'more requirement')}:\n{lines}", icon=":material/help:")

    tab_in, tab_out, tab_rules = st.tabs([f"Applies ({len(selected)})", f"Left out ({len(left_out)})",
                                          "Rules"])

    with tab_in:
        if not selected:
            st.info("Nothing applies yet. Answer the open questions above.")
        for r in selected:
            label = f"{r['title']}  ·  {KIND[r['type']]}" + ("  ·  legal minimum" if r.get("floor") else "")
            with st.expander(label, icon=":material/gavel:" if r.get("floor") else None):
                st.write(r["text"])
                st.caption(source_line(r))
                st.markdown(f"**Rule** :gray[`{r['id']}`]  \n" + rule_text(r, "  \n"))

    with tab_out:
        by_level = [r for r, _ in left_out if not selectie.level_ok(r, seal, objectives)]
        by_scope = [(r, why) for r, why in left_out if r not in by_level]
        if by_scope:
            st.markdown("**Doesn't fit what you're buying**")
            for r, why in by_scope:
                st.markdown(f"{r['title']}  \n:gray[{why}]")
        if by_level:
            where = "the chosen SEAL levels" if objectives else seal
            st.markdown(f"**Not needed at {where}**")
            st.markdown(":gray[" + ", ".join(r["title"] for r in by_level) + "]")

    with tab_rules:
        st.caption("Every decision comes from these rules: a requirement applies when all its conditions "
                   "hold. No language model is involved. Requirements live in `requirements.yaml`, the "
                   "levels per objective from the toets in `rules.yaml`, the engines in "
                   "`tooling/inkooptafel/`, and the tests pin the outcome per case.")
        status = {r["id"]: "Applies" for r in selected}
        status |= {r["id"]: "Needs an answer" for r, _ in open_}
        status |= {r["id"]: "Left out" for r, _ in left_out}
        for r in library["requirements"]:
            rule = rule_text(r, "  **and**  ")
            st.markdown(f"**{r['title']}** :gray[`{r['id']}` · {status[r['id']]}]  \n:small[{rule}]")
        for name in ("requirements.yaml", "rules.yaml"):
            with st.expander(f"Rule file: {name}", icon=":material/code:"):
                st.code((HERE / name).read_text(encoding="utf-8"), language="yaml")

    md = selectie.render(doc, selected, open_, left_out, ask=ask)
    slug = re.sub(r"[^a-z0-9]+", "-", doc["name"].lower()).strip("-")
    st.download_button("Download for the tender (Markdown)", md, file_name=f"{slug}.md",
                       mime="text/markdown", icon=":material/download:")
