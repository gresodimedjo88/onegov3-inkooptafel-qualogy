"""How the toets, rules.yaml and the requirement selection link up, as one traceable graph.

Pure Python (no Streamlit), so it can be tested. build() reruns the same engines the
app uses (inkooptafel.toets, advies, selectie) and records every link on the way:

    toets question -> toets outcome (B, I, V, process criticality)
                   -> rule in rules.yaml -> SEAL level per objective -> requirement
    purchase facts and overall SEAL level ------------------------------^

to_dot() renders the trace as a Graphviz diagram. By default it shows only what is
active; show_all adds the rest in grey.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from inkooptafel import advies, selectie

FIELDS = ("proceskritikaliteit", "B", "I", "V")
FIELD_LABEL = {"proceskritikaliteit": "Process criticality", "B": "Availability (B)",
               "I": "Integrity (I)", "V": "Confidentiality (V)"}
KIND = {"eis": "Requirement", "gunningscriterium": "Award criterion"}
CLUSTERS = {
    "toets": "1 · Classificatietoets",
    "profile": "2 · Toets outcome",
    "rules": "3 · rules.yaml",
    "objectives": "4 · SEAL level per objective",
    "purchase": "4 · The purchase",
    "requirements": "5 · Requirements",
}


@dataclass
class Node:
    id: str
    label: str
    cluster: str
    state: str = "active"  # active | inactive | hand | in | open | out | info
    tooltip: str = ""


@dataclass
class Edge:
    src: str
    dst: str
    state: str = "ok"  # ok | fail | unknown | inactive | hand
    label: str = ""


@dataclass
class Trace:
    nodes: dict[str, Node] = field(default_factory=dict)
    edges: list[Edge] = field(default_factory=list)
    objectives: dict = field(default_factory=dict)
    overrides: dict = field(default_factory=dict)
    selected: list = field(default_factory=list)
    open_: list = field(default_factory=list)
    left_out: list = field(default_factory=list)
    matched: list = field(default_factory=list)

    def add(self, node: Node) -> None:
        self.nodes.setdefault(node.id, node)

    def link(self, src: str, dst: str, state: str = "ok", label: str = "") -> None:
        self.edges.append(Edge(src, dst, state, label))

    def into(self, node_id: str) -> list[Edge]:
        return [e for e in self.edges if e.dst == node_id]


def normalize(profile: dict | None) -> dict | None:
    """The four fields the requirements page uses. 'beoordeling-nodig' counts as unknown there."""
    if not profile:
        return None
    p = {k: profile.get(k) for k in FIELDS}
    if p["proceskritikaliteit"] not in {"kritiek", "kern", "ondersteunend"}:
        p["proceskritikaliteit"] = "onbekend"
    p["V"] = p["V"] or "onbekend"
    return p


def overrides(profile: dict | None, source: dict | None) -> dict:
    """Fields set by hand: {field: value the toets or case gave}."""
    if not profile or not source:
        return {}
    return {k: source[k] for k in FIELDS if profile[k] != source[k]}


def inputs_from_case(doc: dict) -> dict:
    prof = normalize(doc.get("profile"))
    return {"case": doc["name"], "seal": doc["seal"], "scope": dict(doc["scope"]),
            "manual": dict(doc.get("objectives") or {}), "profile": prof,
            "source": "case", "source_profile": prof}


def _show(value) -> str:
    return "unknown" if value is None else (f"{value} / 5" if isinstance(value, int) else str(value))


def _when_text(when: dict) -> str:
    parts = []
    if "proceskritikaliteit_in" in when:
        parts.append("criticality is " + " or ".join(when["proceskritikaliteit_in"]))
    if "b_min" in when:
        parts.append(f"B ≥ {when['b_min']}")
    if "i_min" in when:
        parts.append(f"I ≥ {when['i_min']}")
    if "v_in" in when:
        parts.append("V is " + " or ".join(when["v_in"]))
    if "leveranciersafhankelijk" in when:
        parts.append("supplier runs it" if when["leveranciersafhankelijk"] else "supplier does not run it")
    return "if " + " and ".join(parts)


def _rule_inputs(when: dict) -> list[str]:
    keys = {"proceskritikaliteit_in": "p_proceskritikaliteit", "b_min": "p_B", "i_min": "p_I",
            "v_in": "p_V", "leveranciersafhankelijk": "f_leverancier_beheert_dienst"}
    return [node for k, node in keys.items() if k in when]


def _toets_questions(t: Trace, doc: dict, full: dict, toets: dict, show_all: bool) -> None:
    """Question nodes from the user's own toets, linked to the outcome they decided."""
    a = doc["assessment"]
    edge_state = {k: ("hand" if k in t.overrides else "ok") for k in FIELDS}

    pk = a.get("proceskritikaliteit", {})
    labels = {"oordeel": "Process owner's judgement", "formeel_kritiek": "Formally critical",
              "gevolg_72u": "Impact of 72 h outage", "noodoplossing": "Fallback available"}
    reason = full.get("proceskritikaliteit_reden", "")
    deciding = ({"oordeel"} if "oordeel" in reason else {"formeel_kritiek"} if "formeel" in reason
                else {"gevolg_72u", "noodoplossing"})
    for key, value in pk.items():
        active = key in deciding
        if active or show_all:
            shown = {True: "ja", False: "nee"}.get(value, value) if key == "formeel_kritiek" else value
            t.add(Node(f"q_{key}", f"{labels[key]}\n{shown}", "toets", "active" if active else "inactive"))
            t.link(f"q_{key}", "p_proceskritikaliteit",
                   edge_state["proceskritikaliteit"] if active else "inactive")

    sections = (("beschikbaarheid", "B"), ("integriteit", "I"), ("vertrouwelijkheid", "V"))
    for section, short in sections:
        qs = {q["id"]: q for q in toets["biv"][section]["questions"]}
        deciding = {q for q in full.get(f"{short}_bepaald_door", []) if re.fullmatch(r"[BIV]\d+", q)}
        for qid, answer in a.get(section, {}).items():
            q = qs[qid]
            if short == "B":
                value = f"{answer} → {q['choices'][answer]}"
            elif short == "I":
                value = f"score {answer}"
            else:
                value = answer
            active = qid in deciding
            if active or show_all:
                t.add(Node(f"q_{qid}", f"{qid} · {q['topic']}\n{value}", "toets",
                           "active" if active else "inactive", q["text"]))
                t.link(f"q_{qid}", f"p_{short}", edge_state[short] if active else "inactive")


def build(inputs: dict, library: dict, rules: dict, questions: list[dict], toets: dict | None = None,
          toets_doc: dict | None = None, toets_full: dict | None = None, show_all: bool = False) -> Trace:
    t = Trace()
    seal, scope, manual = inputs["seal"], inputs["scope"], inputs.get("manual") or {}
    profile, source = inputs.get("profile"), inputs.get("source_profile")
    t.overrides = overrides(profile, source)
    origin = "toets" if inputs.get("source") == "mine" else "case"

    # 1-2: toets questions -> outcome
    if profile:
        for k in FIELDS:
            label = f"{FIELD_LABEL[k]}\n{_show(profile[k])}"
            if k in t.overrides:
                label += f"\n✎ set by hand ({origin}: {_show(t.overrides[k])})"
            t.add(Node(f"p_{k}", label, "profile", "hand" if k in t.overrides else "active"))
        if origin == "toets" and toets_doc and toets_full and toets:
            _toets_questions(t, toets_doc, toets_full, toets, show_all)
        else:
            t.add(Node("src_case", f"Demo case\n{inputs['case']}\n(toets outcome assumed)", "toets", "info"))
            for k in FIELDS:
                t.link("src_case", f"p_{k}", "hand" if k in t.overrides else "ok")
    else:
        t.add(Node("p_none", "No toets outcome used\nevery objective follows\nthe overall SEAL level",
                   "profile", "inactive"))

    # The purchase: overall SEAL level and scope facts
    t.add(Node("seal", f"Overall SEAL level\n{seal}", "rules", "info",
               "Indicative level from the DACC matrix"))
    for q in questions:
        value = scope.get(q["key"])
        shown = "Don't know" if value is None else next(
            (o["label"] for o in q["options"] if o["value"] == value), str(value))
        t.add(Node(f"f_{q['key']}", f"{q.get('short', q['label'])}\n{shown}", "purchase",
                   "open" if value is None else "info", q["label"]))

    # 3: rules.yaml -> 4: SEAL per objective
    pre = {"seal": seal, "profile": profile,
           "scope": {"leverancier_beheert_dienst": scope.get("leverancier_beheert_dienst")}}
    derived, matched = advies.objectives_for(pre, rules) if profile else ({}, [])
    fired = {m["id"] for m in matched}
    t.matched = matched
    t.objectives = {**derived, **manual}
    for r in rules["rules"]:
        on = r["id"] in fired
        if not (on or show_all):
            continue
        t.add(Node(f"r_{r['id']}", f"{r['id']}\n{_when_text(r['when'])}", "rules",
                   "active" if on else "inactive", r["rationale"]))
        for src in _rule_inputs(r["when"]):
            if src in t.nodes:
                t.link(src, f"r_{r['id']}", "ok" if on else "inactive")
        for obj, lvl in r.get("sovereignty", {}).items():
            if obj in manual:
                state = "hand" if on else "inactive"
            else:
                state = "ok" if on and derived.get(obj) == lvl else "inactive"
            t.link(f"r_{r['id']}", f"o_{obj}", state, lvl)

    objs = sorted({s for r in library["requirements"] for s in r.get("sov") or []} |
                  {o for r in rules["rules"] for o in r.get("sovereignty", {})},
                  key=lambda s: int(s.split("-")[1]))
    for o in objs:
        level = t.objectives.get(o, seal)
        label = f"{o} {selectie.SOV_NAMES[o]}\n{level}"
        if o in manual:
            label += "\n✎ set by hand"
        t.add(Node(f"o_{o}", label, "objectives", "hand" if o in manual else "active"))
        if o not in t.objectives:
            t.link("seal", f"o_{o}", "ok", "default")

    # 5: requirements
    doc = {"seal": seal, "scope": scope, "objectives": t.objectives}
    t.selected, t.open_, t.left_out = selectie.select(doc, library)
    status = {r["id"]: "in" for r in t.selected}
    status |= {r["id"]: "open" for r, _ in t.open_}
    reasons = {r["id"]: why for r, why in t.left_out}
    if any(r.get("floor") for r in library["requirements"]):
        t.add(Node("floor", "Legal minimum\napplies at any SEAL level", "purchase", "info"))
    for r in library["requirements"]:
        st_ = status.get(r["id"], "out")
        tip = reasons.get(r["id"], r["text"])
        t.add(Node(f"req_{r['id']}", f"{r['title']}\n{KIND[r['type']]}", "requirements", st_, tip))
        links = []
        if r.get("floor"):
            links.append(("floor", "ok", ""))
        else:
            for sov, lvl in selectie.active_levels(r, seal, t.objectives).items():
                links.append(("seal" if sov is None else f"o_{sov}", "ok" if lvl in r["levels"] else "fail",
                              "" if lvl in r["levels"] else f"needs {'/'.join(r['levels'])}"))
        for flag, wanted in (r.get("applies_when") or {}).items():
            value = scope.get(flag)
            state = "unknown" if value is None else ("ok" if selectie.holds(value, wanted) else "fail")
            links.append((f"f_{flag}", state, ""))
        for src, state, label in links:
            keep = (show_all or st_ == "in" or (st_ == "open" and state in {"ok", "unknown"})
                    or (st_ == "out" and state == "fail"))
            if keep:
                t.link(src, f"req_{r['id']}", state, label)

    if not show_all:  # drop inputs nothing points at
        used = {e.src for e in t.edges} | {e.dst for e in t.edges}
        t.nodes = {k: n for k, n in t.nodes.items()
                   if k in used or n.cluster in {"profile", "requirements"} or k == "seal"}
    return t


NODE_STYLE = {
    "active": ('#e3f2fd', '#1565c0', 'rounded,filled', '#0d47a1'),
    "info": ('#ffffff', '#546e7a', 'rounded,filled', '#263238'),
    "inactive": ('#fafafa', '#e0e0e0', 'rounded,filled', '#9e9e9e'),
    "hand": ('#fffde7', '#f9a825', 'rounded,filled,dashed', '#5d4037'),
    "in": ('#e8f5e9', '#2e7d32', 'rounded,filled,bold', '#1b5e20'),
    "open": ('#fff3e0', '#ef6c00', 'rounded,filled', '#e65100'),
    "out": ('#f5f5f5', '#bdbdbd', 'rounded,filled', '#757575'),
}
EDGE_STYLE = {
    "ok": 'color="#2e7d32", penwidth=1.6',
    "fail": 'color="#c62828", penwidth=1.6, fontcolor="#c62828"',
    "unknown": 'color="#ef6c00", style=dashed, penwidth=1.4, fontcolor="#e65100"',
    "inactive": 'color="#d0d0d0", style=dotted',
    "hand": 'color="#f9a825", style=dashed, penwidth=1.4',
}


def _q(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def to_dot(t: Trace) -> str:
    out = ["digraph trace {", "rankdir=LR;",
           'graph [fontname="Helvetica", fontsize=14, nodesep=0.12, ranksep=1.1, labeljust=l, labelloc=t];',
           'node [shape=box, fontname="Helvetica", fontsize=12, margin="0.14,0.06"];',
           'edge [fontname="Helvetica", fontsize=10, arrowsize=0.7];']
    for cid, title in CLUSTERS.items():
        members = [n for n in t.nodes.values() if n.cluster == cid]
        if not members:
            continue
        out.append(f"subgraph cluster_{cid} {{ label={_q(title)}; style=rounded; color=\"#cfd8dc\";")
        for n in members:
            fill, border, style, font = NODE_STYLE[n.state]
            out.append(f"  {_q(n.id)} [label={_q(n.label)}, tooltip={_q(n.tooltip or n.label)}, "
                       f'style="{style}", fillcolor="{fill}", color="{border}", fontcolor="{font}"];')
        out.append("}")
    # Hidden edges keep each step in its column: the overall SEAL level sits with the rules,
    # the purchase facts next to the objectives (both feed the requirements directly).
    column = {"toets": 0, "profile": 1, "rules": 2, "objectives": 3, "purchase": 3, "requirements": 4}
    anchor = next((n.id for n in t.nodes.values() if n.cluster == "profile"), None)
    if anchor and "seal" in t.nodes:
        out.append(f"{_q(anchor)} -> \"seal\" [style=invis];")
    for n in t.nodes.values():
        if n.cluster == "purchase" and "seal" in t.nodes:
            out.append(f"\"seal\" -> {_q(n.id)} [style=invis];")
    for e in t.edges:
        if e.src in t.nodes and e.dst in t.nodes:
            label = f", label={_q(e.label)}" if e.label else ""
            back = column[t.nodes[e.src].cluster] >= column[t.nodes[e.dst].cluster]
            extra = ", constraint=false" if back else ""
            out.append(f"{_q(e.src)} -> {_q(e.dst)} [{EDGE_STYLE[e.state]}{label}{extra}];")
    out.append("}")
    return "\n".join(out)
