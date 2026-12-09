"""How it links: one diagram from the toets questions to the requirements in your tender.

Shows the chain the app follows for the current answers:
toets questions -> toets outcome -> rules.yaml -> SEAL level per objective -> requirements,
with the purchase (overall SEAL level and scope facts) as a second input. Every link is
recomputed by linking.build() with the same engines as the other pages.

Run:  streamlit run submissions/team-inkooptafel/app.py   (then pick this page)
"""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))  # linking.py and state.py live next to app.py

import linking  # noqa: E402
import state  # noqa: E402
from inkooptafel import catalog  # noqa: E402

MARK = {"ok": ":green[:material/check:]", "fail": ":red[:material/close:]",
        "unknown": ":orange[:material/help:]", "hand": ":orange[:material/edit:]",
        "inactive": ":gray[:material/remove:]"}
STATUS = {"in": ":green[**Applies**]", "open": ":orange[**Needs an answer**]", "out": ":gray[**Left out**]"}

state.keep()
st.set_page_config(page_title="How it links", layout="wide", initial_sidebar_state="expanded")

T = catalog.load("toets")
QUESTIONS = catalog.load_yaml(HERE / "questions.yaml")["questions"]
LIBRARY = catalog.load_file("requirements", HERE / "requirements.yaml")
RULES = catalog.load_file("rules", HERE / "rules.yaml")

ss = st.session_state
inputs = ss.get("link_inputs")
if inputs is None:
    first = catalog.load_file("scope", sorted((HERE / "cases").glob("*.yaml"))[0])
    inputs = linking.inputs_from_case(first)

st.title("How it links")
st.caption("From the questions of the classificatietoets to the requirements in your tender. Change an "
           "answer on either page and come back: the diagram follows.")
if "link_inputs" not in ss:
    st.info(f"Showing the demo case **{inputs['case']}**. Open the requirements page to pick another case.",
            icon=":material/info:")

mine = inputs["source"] == "mine"
c1, c2, c3 = st.columns([2, 2, 1.2])
c1.markdown(f"**Toets outcome from:** {'your own toets' if mine else 'the demo case'}  \n"
            f"**Case:** {inputs['case']}")
c2.page_link("pages/1_Classificatietoets.py", label="Change the toets answers", icon=":material/checklist:")
c2.page_link("app.py", label="Change the purchase or set values by hand", icon=":material/gavel:")
show_all = c3.toggle("Show everything", help="Also show questions that did not decide a score, rules "
                                             "that did not fire, and every condition of every requirement.")

trace = linking.build(inputs, LIBRARY, RULES, QUESTIONS, T,
                      toets_doc=ss.get("toets_doc") if mine else None,
                      toets_full=ss.get("toets_full") if mine else None, show_all=show_all)

m1, m2, m3, m4 = st.columns(4)
m1.metric("Applies", len(trace.selected))
m2.metric("Needs an answer", len(trace.open_))
m3.metric("Left out", len(trace.left_out))
m4.metric("Rules fired", len(trace.matched))

st.graphviz_chart(linking.to_dot(trace), width="stretch")

st.caption(
    ":green[**━**] holds  ·  :red[**━**] fails (why it is left out)  ·  :orange[**╍**] unknown, find out  ·  "
    ":orange[**╍**] / :orange[:material/edit:] set by hand, breaks the chain from the questions  ·  "
    ":gray[**┄**] not active.  Boxes: :green[green] applies, :orange[orange] needs an answer, "
    ":gray[grey] left out. Hover a box for the question text, the rule's rationale or the reason.")

if trace.overrides:
    st.warning("Set by hand on the requirements page: " + ", ".join(
        f"{linking.FIELD_LABEL[k]} (the {'toets' if mine else 'case'} said {v})"
        for k, v in trace.overrides.items()) + ". The dashed lines show where the chain is broken.",
        icon=":material/edit:")

with st.expander("The same trace as text, per requirement"):
    for node_id, node in trace.nodes.items():
        if node.cluster != "requirements":
            continue
        title = node.label.split("\n")[0]
        lines = [f"{MARK[e.state]} {trace.nodes[e.src].label.replace(chr(10), ': ', 1).replace(chr(10), ' ')}"
                 + (f" ({e.label})" if e.label else "")
                 for e in trace.into(node_id) if e.src in trace.nodes]
        st.markdown(f"{STATUS[node.state]} · **{title}**  \n" + "  \n".join(lines or ["-"])
                    + (f"  \n:gray[{node.tooltip}]" if node.state == "out" else ""))
