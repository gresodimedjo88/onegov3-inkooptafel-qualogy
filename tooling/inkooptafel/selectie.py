"""From a SEAL level and a procurement scope to a focused requirement set.

Step 03 of the challenge. Showing every requirement for a SEAL level is what tools do
today; the buyer then has to strike out what does not fit. This module splits the
library into three groups:

- selected: the SEAL level fits (or the requirement is a legal floor) and every scope
  condition holds;
- open: no condition fails, but a fact it depends on is unknown. "Don't know" means
  "find out", never "no", so these are not silently dropped;
- left out: with the reason, taken from the requirement's `why_not` where given.

The library format is data/schemas/requirements.schema.json; the scope format is
data/schemas/scope.schema.json. A scope value of null (or a missing flag) is unknown.

SEAL per objective: the EU Cloud Sovereignty Framework sets a minimum level per
sovereignty objective (SOV-1 to SOV-8). The scope's `seal` is the default; its optional
`objectives` map raises or lowers single objectives. A requirement is checked against
the level of the objectives it serves (its `sov`), and fits when any of them is set to
one of its levels. advies.py produces exactly such a map from a toets profile.

Example (illustrative library, not advice):
    python -m inkooptafel.selectie examples/scope-example.yaml --library examples/example-requirements.yaml
"""

from __future__ import annotations

import argparse
from pathlib import Path

from . import catalog

TYPE_LABEL = {"eis": "Eis", "gunningscriterium": "Gunningscriterium"}
SOV_NAMES = {
    "SOV-1": "Strategic", "SOV-2": "Legal and jurisdictional", "SOV-3": "Data and AI",
    "SOV-4": "Operational", "SOV-5": "Supply chain", "SOV-6": "Technology",
    "SOV-7": "Security and compliance", "SOV-8": "Environmental",
}


def holds(value, wanted) -> bool:
    return value in wanted if isinstance(wanted, list) else value == wanted


def _fmt(wanted) -> str:
    if isinstance(wanted, list):
        return " or ".join(map(str, wanted))
    return str(wanted).lower()


def active_levels(req: dict, seal: str, objectives: dict | None = None) -> dict[str | None, str]:
    """The SEAL level that counts for each objective the requirement serves.

    A requirement without `sov` is checked against the overall level (key None).
    """
    objectives = objectives or {}
    return {s: objectives.get(s, seal) for s in req.get("sov") or []} or {None: seal}


def level_ok(req: dict, seal: str, objectives: dict | None = None) -> bool:
    if req.get("floor"):
        return True
    return any(level in req["levels"] for level in active_levels(req, seal, objectives).values())


def _level_reason(req: dict, seal: str, objectives: dict | None) -> str:
    active = active_levels(req, seal, objectives)
    belongs = f"this requirement belongs to {', '.join(req['levels'])}"
    if not any(s in (objectives or {}) for s in active):
        return f"Not needed at {seal}: {belongs}"
    parts = ", ".join(f"{SOV_NAMES[s].lower()} sovereignty is set to {lvl}" for s, lvl in active.items())
    return f"Not needed: {parts}; {belongs}"


def check(req: dict, seal: str, scope: dict, objectives: dict | None = None) -> tuple[str, str | None]:
    """Return ("in", None), ("open", flag that is unknown) or ("out", reason).

    A requirement with `floor: true` comes from law and applies at every SEAL level;
    only its scope conditions decide. A condition that clearly fails wins over one
    that is unknown: the requirement is then left out, whatever the unknown answer.
    `objectives` optionally overrides the SEAL level per objective (see module doc).
    """
    if not level_ok(req, seal, objectives):
        return "out", _level_reason(req, seal, objectives)
    why_not = req.get("why_not") or {}
    unknown = None
    for flag, wanted in (req.get("applies_when") or {}).items():
        value = scope.get(flag)
        if value is None:
            unknown = unknown or flag
        elif not holds(value, wanted):
            return "out", why_not.get(flag) or f"Applies only when '{flag}' is {_fmt(wanted)}"
    if unknown:
        return "open", unknown
    return "in", None


Pairs = list[tuple[dict, str]]


def select(scope_doc: dict, library: dict) -> tuple[list[dict], Pairs, Pairs]:
    """Split the library into (selected, [(open, unknown_flag)], [(left_out, reason)])."""
    seal, scope, objectives = scope_doc["seal"], scope_doc["scope"], scope_doc.get("objectives")
    groups: dict[str, list] = {"in": [], "open": [], "out": []}
    for req in library["requirements"]:
        status, detail = check(req, seal, scope, objectives)
        groups[status].append(req if status == "in" else (req, detail))
    return groups["in"], groups["open"], groups["out"]


def unknown_sources(library: dict) -> list[str]:
    known = {s["id"] for s in catalog.load("sources")["sources"]}
    return sorted({r["source"] for r in library["requirements"]} - known)


def cite(req: dict) -> str:
    return f"{req['source']} {req['article']}" if req.get("article") else req["source"]


def render(scope_doc: dict, selected: list[dict], open_: list[tuple[dict, str]],
           left_out: list[tuple[dict, str]], ask: dict[str, str] | None = None) -> str:
    """Markdown for the buyer. `ask` maps a scope flag to the question to put to them."""
    ask = ask or {}
    lines = [f"# {scope_doc.get('name', 'Selection')}", "", f"SEAL level: {scope_doc['seal']}"]
    for sov, level in sorted((scope_doc.get("objectives") or {}).items()):
        lines.append(f"- {sov} {SOV_NAMES[sov]}: {level}")
    lines.append("")
    lines.append(f"## Selected ({len(selected)})")
    for r in selected:
        floor = " (legal floor)" if r.get("floor") else ""
        lines.append(f"- [{r['id']}] ({TYPE_LABEL[r['type']]}{floor}) {r['text']}  _source: {cite(r)}_")
    if open_:
        lines += ["", f"## Needs an answer first ({len(open_)})"]
        for r, flag in open_:
            lines.append(f"- [{r['id']}] {r.get('title', r['text'])}. Ask: {ask.get(flag, flag)}")
    lines += ["", f"## Left out ({len(left_out)})"]
    for r, reason in left_out:
        title = f" {r['title']}:" if r.get("title") else ""
        lines.append(f"- [{r['id']}]{title} {reason}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("scope", type=Path, help="YAML file in the format of scope.schema.json")
    ap.add_argument("--library", type=Path, required=True, help="requirements.schema.json format")
    ap.add_argument("--rules", type=Path, help="rules.schema.json: SEAL per objective from the profile")
    args = ap.parse_args(argv)
    scope_doc = catalog.load_file("scope", args.scope)
    if args.rules:
        from .advies import objectives_for

        objectives, _ = objectives_for(scope_doc, catalog.load_file("rules", args.rules))
        scope_doc = {**scope_doc, "objectives": objectives}
    library = catalog.load_file("requirements", args.library)
    missing = unknown_sources(library)
    if missing:
        raise SystemExit(f"Unknown source ids (not in data/sources.yaml): {', '.join(missing)}")
    print(render(scope_doc, *select(scope_doc, library)))


if __name__ == "__main__":
    main()
