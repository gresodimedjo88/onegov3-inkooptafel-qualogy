// Gedeelde hulpjes: inhoud ophalen, rekenen via de OpenFisca-API, opslaan, DOM bouwen.
// Hier staan geen regels: elke uitkomst komt van /api/calculate of /api/trace.

const WIZARD_KEY = "inkooptafel.wizard.v3"; // v3: stap 0 met de vragen van de procesflow (behoefte.yaml)
let inhoudCache = null;

export async function inhoud() {
  if (!inhoudCache) {
    const r = await fetch("/content.json");
    if (!r.ok) throw new Error("content.json niet geladen (" + r.status + ")");
    inhoudCache = await r.json();
  }
  return inhoudCache;
}

function verzoek(entiteiten, uitvoer, periode) {
  const inkopen = {};
  for (const [id, invoer] of Object.entries(entiteiten)) {
    const e = {};
    for (const [k, v] of Object.entries(invoer)) e[k] = { [periode]: v };
    for (const k of uitvoer) if (!(k in invoer)) e[k] = { [periode]: null };
    inkopen[id] = e;
  }
  return { inkopen };
}

async function post(url, body) {
  const r = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error("OpenFisca gaf een fout: " + JSON.stringify(data).slice(0, 400));
  return data;
}

// Rekent met OpenFisca. entiteiten: {id: {variabele: waarde}}. Geeft {id: {variabele: waarde}}.
export async function bereken(entiteiten, uitvoer, api = "/api", jaar = null) {
  const periode = jaar || (await inhoud()).periode;
  const data = await post(api + "/calculate", verzoek(entiteiten, uitvoer, periode));
  const uit = {};
  for (const [id, vars] of Object.entries(data.inkopen)) {
    uit[id] = {};
    for (const [k, per] of Object.entries(vars)) uit[id][k] = per[periode];
  }
  return uit;
}

// De volledige rekensporen van OpenFisca voor één inkoop: {variabele: {waarde, afhankelijk, parameters}}.
export async function spoor(invoer, uitvoer, api = "/api") {
  const { periode } = await inhoud();
  const data = await post(api + "/trace", verzoek({ i: invoer }, uitvoer, periode));
  const uit = {};
  const kaal = (s) => s.replace(/<[^>]*>$/, "");
  for (const [k, t] of Object.entries(data.trace)) {
    uit[kaal(k)] = { waarde: t.value[0], afhankelijk: t.dependencies.map(kaal), parameters: t.parameters };
  }
  return uit;
}

export function laad(key, standaard) {
  try { return JSON.parse(localStorage.getItem(key)) ?? standaard; } catch { return standaard; }
}
export function bewaar(key, waarde) { localStorage.setItem(key, JSON.stringify(waarde)); }
export const KEYS = { WIZARD_KEY };

// Een lege inkoop: geen antwoorden en geen vastgelegd niveau. Staat als eerste in de keuzelijst met voorbeeldcases.
export const LEGE_CASE = { key: "leeg", label: "Leeg: begin zelf", name: "Mijn inkoop", seal: 0, behoefte: {} };

// Een nieuwe wizardstaat, gevuld met een case (of leeg).
export function caseStaat(c, basis = {}) {
  return { stap: 0, rol: null, pagina: 0, tab: null, open: null, hulp: false, verfijn: false, ...basis,
           caseKey: c.key, seal: c.seal, atlas: {}, scope: { ...(c.behoefte?.antwoorden || {}) },
           toelichting: { ...(c.behoefte?.toelichting || {}) },
           dacc: {}, sealMotivering: "", sovMin: {}, sovMotivering: {}, inschrijving: {}, besluiten: {},
           functioneel: { ...(c.behoefte?.functioneel || {}) }, filter: {} };
}

// Telt het antwoord op een vraag van stap 0 mee? Een vervolgvraag (2.6b, 2.7b, 4.2) alleen bij het juiste
// antwoord op de hoofdvraag; anders rekent OpenFisca met de waarde uit behoefte.yaml.
export function zichtbaar(q, scope) {
  return Object.entries(q.als || {}).every(([k, w]) => scope[k] === w);
}

// De antwoorden van stap 0 die naar OpenFisca gaan.
export function behoefteInvoer(c, scope) {
  const inv = {};
  for (const q of c.behoefte.vragen) {
    if (q.type === "keuze" && scope[q.key] && zichtbaar(q, scope)) inv[q.key] = scope[q.key];
    if (q.type === "bedrag") {
      for (const k of ["contractwaarde", "looptijd_jaren"]) {
        const n = Number(scope[k]);
        if (scope[k] !== "" && scope[k] != null && Number.isFinite(n) && n >= 0) inv[k] = n;
      }
    }
  }
  return inv;
}

// De functionele behoefte (procesflow 0.3: 1.2, 1.3, 2.2 en 5.2). Vrije tekst: komt bovenaan het pakket,
// maar stuurt geen eisen of conflicten aan. Geen OpenFisca, geen taalmodel.
export const FUNCTIONEEL = [
  { id: "F-01", key: "probleem", nr: "1.2", label: "Welk probleem lossen we op, en voor wie?", titel: "Probleem en doelgroep" },
  { id: "F-02", key: "doelen", nr: "1.3", label: "Welke doelen moet de oplossing halen?", titel: "Doelen" },
  { id: "F-03", key: "functies", nr: "2.2", label: "Wat moet de oplossing kunnen?", titel: "Functies" },
  { id: "F-04", key: "overstap", nr: "5.2", label: "Hoe snel willen we kunnen overstappen, en wat moet mee?", titel: "Overstap en exit" },
];

export async function wizardStaat() {
  const c = await inhoud();
  return laad(WIZARD_KEY, null) ?? caseStaat(c.cases[0]);
}

// De invoer voor OpenFisca uit de wizardstaat. ATLAS: een stand die de inkoper niet zet (0), neemt het voorstel.
export function wizardInvoer(c, s) {
  const inv = { seal_niveau: s.seal, ...behoefteInvoer(c, s.scope), dacc_kritikaliteit: s.dacc?.k || "onbekend", dacc_data: s.dacc?.d || "onbekend" };
  for (const [k, n] of Object.entries(s.sovMin || {})) if (n !== null && n !== undefined) inv["seal_min_sov_" + k] = n;
  for (const [k, n] of Object.entries(s.inschrijving || {})) if (n !== null && n !== undefined) inv["inschrijving_sov_" + k] = n;
  const a = s.atlas || {};
  inv.atlas_kroonjuweel = a.kj || "onbekend";
  for (const k of c.atlas.knoppen) inv["atlas_" + k.id + "_keuze"] = a[k.id] || 0;
  return inv;
}

// Alle uitkomsten die de pagina's tonen.
export function uitvoerVariabelen(c) {
  return ["seal_gebruikt", "seal_is_aanname", "proceskritikaliteit", "proceskritikaliteit_reden", "beschikbaarheid",
          "integriteit", "vertrouwelijkheid", "beschikbaarheid_bepaald_door", "integriteit_bepaald_door",
          "vertrouwelijkheid_bepaald_door", "leveranciersafhankelijk",
          ...c.regels.map((r) => r.var), ...Object.keys(c.doelen).flatMap((k) => ["seal_sov_" + k, "seal_sov_" + k + "_standaard"]),
          "dacc_k", "dacc_d", "dacc_k_voorstel", "dacc_d_voorstel", "dacc_k_voorstel_reden", "dacc_d_voorstel_reden",
          ...c.atlas.knoppen.flatMap((k) => ["atlas_" + k.id, "atlas_" + k.id + "_voorstel"]), "atlas_profiel", "atlas_profiel_reden",
          "seal_route_atlas", "seal_route_dacc", "seal_voorstel", "seal_voorstel_route",
          "seal_routes_verschil", "seal_motivering_nodig", "seal_herkomst",
          ...Object.keys(c.doelen).flatMap((k) => ["sov_" + k + "_knockout", "sov_" + k + "_weging", "inschrijving_sov_" + k + "_onder_minimum", "inschrijving_sov_" + k + "_punten"]),
          "sov_knockouts", "sov_score_max", "inschrijving_compleet", "inschrijving_afgewezen", "inschrijving_score",
          ...c.eisen.flatMap((e) => [e.var, e.var + "_reden"]),
          ...c.waarschuwingen.map((w) => "waarschuwing_" + w.id),
          ...c.wetten.flatMap((w) => [w.var, w.var + "_reden"]), "data_act_overstapkosten_toegestaan",
          ...c.afgeleid.map((a) => a.key), ...c.vragen.map((q) => q.relevant), ...c.vragen.map((q) => q.key), "boven_europese_drempel",
          ...c.behoefte.vragen.filter((q) => q.relevant).map((q) => q.relevant),
          ...c.conflicten.flatMap((k) => [k.var, k.var + "_reden"]), "conflict_blokkeert"];
}

// Stap 3: de conflicten per status. De engine meldt; de inkoper legt een besluit vast (s.besluiten).
export function conflictenVan(c, res) {
  const geraakt = c.conflicten.filter((k) => res[k.var] === "geraakt");
  const mogelijk = c.conflicten.filter((k) => res[k.var] === "mogelijk").map((k) => ({ conflict: k, reden: res[k.var + "_reden"] }));
  return { geraakt, mogelijk };
}

export const CONFLICT_TYPE = {
  blokkerend: ["Blokkerend", "Alleen de behoefte aanpassen of de inkoop stoppen. Er is geen knop om door te gaan."],
  voorwaardelijk: ["Voorwaardelijk", "Accepteren met naam en motivering (de extra eisen blijven staan), of de behoefte verkleinen."],
  afweging: ["Afweging", "Doorzetten naar wie het oplost. Tot er een besluit is, staat het conflict op “nog te bepalen”."],
};

// De vraag (key) achter een open voorwaarde van een conflict: "ai", "eis:X", "seal:3" of "een_van:a|b".
export function conflictVraag(c, reden) {
  if (reden.startsWith("eis:")) return null;
  if (reden.startsWith("een_van:")) return reden.slice(8).split("|").find((k) => !k.includes(":")) || null;
  return reden.includes(":") ? null : reden;
}

// Waarom een conflict nog maar mogelijk is (tekst; de status komt van OpenFisca).
export function conflictOpen(c, reden) {
  if (reden.startsWith("eis:")) {
    const e = c.eisen.find((x) => x.id === reden.slice(4));
    return "Hangt af van de eis “" + (e ? e.title : reden.slice(4)) + "”, die nog te doen is.";
  }
  const key = conflictVraag(c, reden);
  return key ? "Hangt af van de vraag: “" + vraag(c, key).label + "”" : "Hangt af van een open vraag.";
}

// Het besluit bij een geraakt conflict, of wat er nog moet gebeuren.
export function besluitTekst(k, b) {
  if (k.type === "blokkerend") return "Blokkeert de inkoop: pas de behoefte aan of stop de inkoop.";
  if (!b || !b.naam || !b.motivering) return "Nog te bepalen door " + k.oplossen + ".";
  const keuze = { accepteren: "Geaccepteerd: de extra eisen blijven staan", verkleinen: "Behoefte verkleind", besluit: "Besluit" }[b.keuze] || "Besluit";
  return keuze + " (" + b.naam + "): " + b.motivering;
}

// Splits de eisen naar status. Geeft {in, open, uit} met per eis {eis, reden}.
export function groepeer(c, res, eisen = c.eisen) {
  const g = { in: [], open: [], uit: [] };
  for (const e of eisen) {
    const st = res[e.var];
    const item = { eis: e, reden: res[e.var + "_reden"] };
    if (st === "opgenomen") g.in.push(item); else if (st === "open") g.open.push(item); else g.uit.push(item);
  }
  return g;
}

export function wet(c, id) { return c.wetten.find((w) => w.id === id); }

export function datum(iso) {
  return iso ? new Date(iso + "T12:00:00").toLocaleDateString("nl-NL", { day: "numeric", month: "long", year: "numeric" }) : "?";
}

export const WET_STATUS = { van_toepassing: ["Van toepassing", "in"], onbekend: ["Hangt af van een vraag", "open"],
  niet_van_toepassing: ["Niet van toepassing", "out"] };

// Waarom een wet wel of niet geldt (tekst; de uitkomst komt van OpenFisca).
export function wetUitleg(c, res, w) {
  const st = res[w.var], reden = res[w.var + "_reden"];
  if (st === "van_toepassing") {
    return "Van toepassing, want: " + Object.entries(w.voorwaarden).map(([k, v]) => {
      const q = vraag(c, k);
      return q.short + ": " + v.map((n) => (q.options || []).find((o) => o.naam === n)?.label ?? n).join(" of ");
    }).join(" · ") + ".";
  }
  if (reden === "niet_in_werking") return w.wet_naam + " geldt pas vanaf " + datum(w.in_werking_vanaf) + ".";
  if (st === "onbekend") return "Hangt af van de vraag: “" + vraag(c, reden).label + "”";
  const eis = c.eisen.find((e) => w.eisen.includes(e.id));
  return (eis && eis.why_not[reden]) || "Past niet bij je antwoord op “" + vraag(c, reden).label + "”.";
}

export function niveauNaam(c, n) { return n === 0 ? "Geen minimum (SEAL-0)" : (c.niveaus[n] || "?") + " (SEAL-" + n + ")"; }

// Stap 3: de knock-out-eis op het minimum van SOV k (null bij SEAL-0). Tekst uit seal_routes.yaml, niveau van OpenFisca.
export function sovEis(c, res, k) {
  const n = res["seal_sov_" + k];
  const vul = (t) => t.replaceAll("{k}", k).replaceAll("{naam}", c.doelen[k]).replaceAll("{n}", n)
    .replaceAll("{niveau}", c.niveaus[n] || "").replaceAll("{factoren}", (c.seal_routes.sov[k] || {}).beoordeeld_op || "");
  const t = c.seal_routes.sov_eisen;
  if (!res["sov_" + k + "_knockout"]) return { k, knockout: false, tekst: vul(t.geen_minimum) };
  return { k, knockout: true, titel: vul(t.knockout.titel), tekst: vul(t.knockout.tekst), toetsing: t.knockout.toetsing };
}

export function sovEisen(c, res) { return Object.keys(c.doelen).map((k) => sovEis(c, res, k)); }

// De wegingen als leesbare regel, bijvoorbeeld "SOV-1 Strategisch 15%".
export function wegingen(c) {
  return Object.keys(c.doelen).map((k) => "SOV-" + k + " " + c.doelen[k] + " " + c.seal_routes.sov[k].weging + "%").join(", ");
}

// Stap 1: de routes naar een SEAL-voorstel (teksten; de uitkomsten komen van OpenFisca).
export function route(c, id) { return c.seal_routes.routes.find((r) => r.id === id) || { naam: id, rol: "" }; }

export function assen(c, k, d) {
  const kn = c.seal_routes.kritikaliteit["k" + k], dn = c.seal_routes.data["d" + d];
  return (kn ? "K" + k + " " + kn.naam : "K onbekend") + " · " + (dn ? "D" + d + " " + dn.naam : "D onbekend");
}

// Waar het niveau vandaan komt waarmee gerekend wordt.
export function sealHerkomst(c, res) {
  if (res.seal_herkomst === "vastgelegd") return "vastgelegd door de inkoper";
  if (res.seal_herkomst === "voorstel") return "voorstel van de " + route(c, res.seal_voorstel_route).naam.toLowerCase() + ", nog niet vastgelegd";
  return "aanname: niveau onbekend, navragen bij de informatiemanager";
}

// De SEAL-onderbouwing voor de export: routes, verschil, motivering, en het minimum per SOV.
export function sealRegels(c, s, res) {
  const r = (id, n, k, d) => route(c, id).naam + " (" + route(c, id).rol + "): " + (n ? "SEAL-" + n : "niet te bepalen") + ", " + assen(c, k, d);
  const L = ["SEAL-niveau: " + niveauNaam(c, res.seal_gebruikt) + " (" + sealHerkomst(c, res) + ")",
    "- " + route(c, "atlas").naam + " (" + route(c, "atlas").rol + "): " + (res.seal_route_atlas ? "SEAL-" + res.seal_route_atlas +
      ", profiel " + res.atlas_profiel + ". " + res.atlas_profiel_reden : "niet te bepalen, " + res.atlas_profiel_reden.toLowerCase()) +
      " Stelknoppen: " + c.atlas.knoppen.map((k) => k.id + " " + (res["atlas_" + k.id] || "-")).join(", ") + ".",
    "- " + r("dacc", res.seal_route_dacc, res.dacc_k, res.dacc_d) + (s.dacc?.k || s.dacc?.d ? " (gekozen door de inkoper)" : " (voorstel uit de antwoorden)"),
    "- " + c.seal_routes.verschil[res.seal_routes_verschil]];
  if (res.seal_motivering_nodig) L.push("- Motivering: " + (s.sealMotivering || "nog niet ingevuld"));
  for (const k of Object.keys(c.doelen)) {
    const n = res["seal_sov_" + k], std = res["seal_sov_" + k + "_standaard"];
    if ((s.sovMin || {})[k] != null) L.push("- Minimum SOV-" + k + " " + c.doelen[k] + ": " + niveauNaam(c, n) + ", vastgelegd (standaard " +
      niveauNaam(c, std) + "). Motivering: " + ((s.sovMotivering || {})[k] || "nog niet ingevuld"));
    else if (n !== res.seal_gebruikt) L.push("- Minimum SOV-" + k + " " + c.doelen[k] + ": " + niveauNaam(c, n) + " (uit ATLAS)");
  }
  return L;
}

// Leesbare uitleg bij een eis en zijn status (alleen tekst; de status komt van OpenFisca).
export function uitleg(c, res, e, status, reden) {
  const actief = e.sov.length ? e.sov.map((k) => res["seal_sov_" + k]) : [res.seal_gebruikt];
  const w = e.wet && wet(c, e.wet);
  if (w && status === "opgenomen") return "Wettelijke verplichting: " + w.wet_naam + " " + w.artikel + " geldt voor deze inkoop, op elk niveau.";
  if (w && reden === "niet_in_werking") return w.wet_naam + " geldt pas vanaf " + datum(w.in_werking_vanaf) + ", dus deze eis nog niet.";
  if (status === "opgenomen") {
    return e.floor ? "Wettelijke verplichting; geldt op elk niveau."
      : "Hoort bij niveau " + [...new Set(actief)].map((n) => c.niveaus[n]).join("/") + " en past bij je antwoorden.";
  }
  if (status === "open") {
    return afgeleid(c, reden) ? "Hangt af van ATLAS (" + vraag(c, reden).short + "): die stelknop is nog niet gezet. Zet hem bij stap 1."
      : "Hangt af van een vraag die nog open staat: \"" + vraag(c, reden).label + "\"";
  }
  if (reden === "niveau") {
    const voor = e.sov.length ? " voor " + e.sov.map((k) => c.onderwerpen[k].replace(/^./, (x) => x.toLowerCase())).join(" en ") : "";
    return "Niet nodig op niveau " + niveauNaam(c, actief[0]) + voor + ": deze eis hoort bij " +
      e.levels.map((n) => c.niveaus[n]).join(", ") + ".";
  }
  return e.why_not[reden] || "Past niet bij je antwoord op \"" + vraag(c, reden).label + "\".";
}

// Een feit, met als label de vraag van stap 0 die het zet (bijvoorbeeld "4.1 Welke persoonsgegevens zitten erin?").
export function vraag(c, key) {
  const f = c.vragen.find((q) => q.key === key);
  const b = f && behoefteVraag(c, f.vraag);
  return f ? { ...f, label: b ? b.nr + " " + b.label : f.label } : afgeleid(c, key) || behoefteVraag(c, key) || { label: key, short: key };
}

export function behoefteVraag(c, key) { return c.behoefte.vragen.find((q) => q.key === key); }

// Een feit dat niet gevraagd wordt maar uit ATLAS volgt (B hoog, I hoog).
export function afgeleid(c, key) { return c.afgeleid.find((a) => a.key === key); }

// De onderbouwing bij een eis: waarom, hoe je het toetst, en wat al elders geregeld is.
export function details(e) {
  return [e.rationale && ["Waarom", e.rationale], e.toetsing && ["Zo toets je het", e.toetsing],
          e.gedekt_door && ["Al geregeld in", e.gedekt_door], e.geldig_vanaf && ["Verplicht vanaf", e.geldig_vanaf],
          e.marktimpact === "hoog" && ["Markt", "Deze eis sluit veel aanbieders uit; toets hem met een marktconsultatie."]].filter(Boolean);
}

export function bron(e) { return e.source_name + (e.article ? " " + e.article : ""); }

// Een link naar de webpagina van een bron, altijd in een nieuw tabblad. Zonder url alleen de tekst.
export function link(tekst, url) {
  return url ? h("a", { href: url, target: "_blank", rel: "noopener noreferrer" }, tekst) : tekst;
}

// De bron van een eis of controle als klikbare naam, met het artikel erachter.
export function bronLink(e) { return [link(e.source_name, e.source_url), e.article ? " " + e.article : ""]; }

// De wet achter een verplichting als klikbare naam (wetten.yaml).
export function wetLink(w, kort = false) { return link(kort ? w.wet_naam.replace(/ \(.*\)$/, "") : w.wet_naam, w.url); }

// Hetzelfde in Markdown, voor de export.
function mdLink(tekst, url) { return url ? "[" + tekst + "](" + url + ")" : tekst; }
function bronMd(e) { return mdLink(e.source_name, e.source_url) + (e.article ? " " + e.article : ""); }

// Klein DOM-hulpje: h("div", {class: "x", onclick}, kind, "tekst", ...)
export function h(tag, props = {}, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k === "html") el.innerHTML = v;
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const kid of kids.flat(Infinity)) {
    if (kid === null || kid === undefined || kid === false) continue;
    el.append(kid instanceof Node ? kid : document.createTextNode(String(kid)));
  }
  return el;
}

export function kopSchermen(actief) {
  const link = (href, tekst) => h("a", { href, "aria-current": actief === href ? "page" : null }, tekst);
  return h("header", { class: "top" }, h("div", { class: "in" },
    h("strong", {}, "Inkooptafel"), h("span", { class: "sub" }, "Achter de schermen:"),
    link("vier-cases.html", "Vier cases"), link("beleid.html", "Beleid als code"),
    link("samenhang.html", "Hoe het samenhangt"),
    h("a", { href: "index.html", class: "rechts" }, "‹ Terug naar de wizard")));
}

export function fout(main, err) {
  main.prepend(h("div", { class: "fout", role: "alert" }, "Er ging iets mis: " + err.message +
    ". Draait de server? Start hem met: python submissions/qualogy/serve.py"));
}

export function mailto(onderwerp, tekst) {
  return "mailto:?subject=" + encodeURIComponent(onderwerp) + "&body=" + encodeURIComponent(tekst);
}

// Het PvE-fragment als Markdown.
// Het eisenpakket in de volgorde van de procesflow (stap 3): functioneel, conflicten, SEAL-eisen per SOV,
// wettelijke eisen, overige knock-out-eisen, gunningscriteria, nog te bepalen, vervallen. Gebruikt door het
// scherm, het document, de Markdown en het beslisspoor, zodat ze altijd hetzelfde tonen.
export function pakket(c, s, res, g) {
  const wet = g.in.filter((x) => x.eis.laag === "wet");
  const rest = g.in.filter((x) => x.eis.laag !== "wet");
  return {
    functioneel: FUNCTIONEEL.filter((f) => ((s.functioneel || {})[f.key] || "").trim()).map((f) => ({ ...f, tekst: s.functioneel[f.key].trim() })),
    conflicten: conflictenVan(c, res),
    sov: sovEisen(c, res),
    wet, knockout: rest.filter((x) => x.eis.type === "eis"), gunning: rest.filter((x) => x.eis.type !== "eis"),
    open: g.open, uit: g.uit,
  };
}

export function caseNaam(c, s) { return (c.cases.find((x) => x.key === s.caseKey) || {}).name || "Mijn inkoop"; }

// Het beslisspoor als JSON: alles wat de tool weet en besloot, herleidbaar naar de OpenFisca-variabelen.
export function beslisspoor(c, s, res, g) {
  const p = pakket(c, s, res, g);
  const eis = (status) => (x) => ({ id: x.eis.id, titel: x.eis.title, soort: x.eis.type, laag: x.eis.laag, sov: x.eis.sov,
    status, reden: x.reden || null, uitleg: uitleg(c, res, x.eis, status, x.reden), bron: x.eis.source_name, artikel: x.eis.article || null,
    url: x.eis.source_url || null, variabele: x.eis.var });
  return {
    meta: { tool: "Inkooptafel", case: caseNaam(c, s), periode: c.periode, gemaakt: new Date().toISOString(),
      voorbehoud: "Advies aan de inkoper, geen juridische conclusie. Conflictcontrole is niet uitputtend; laat het pakket toetsen door een jurist." },
    functioneel: p.functioneel.map(({ id, nr, titel, tekst }) => ({ id, vraag: nr, titel, tekst })),
    antwoorden: c.behoefte.vragen.map((q) => ({ nr: q.nr, vraag: q.key, tekst: q.label, wie: q.wie,
      antwoord: q.type === "tekst" ? (s.functioneel || {})[q.key] || ""
        : q.type === "bedrag" ? { contractwaarde: s.scope.contractwaarde ?? null, looptijd_jaren: s.scope.looptijd_jaren ?? null }
        : zichtbaar(q, s.scope) ? s.scope[q.key] ?? "onbekend" : "niet gevraagd",
      ...((s.toelichting || {})[q.key] ? { toelichting: s.toelichting[q.key] } : {}),
      ...(q.feiten ? { zet: q.feiten, doet_ertoe: !!res[q.relevant] } : {}) })),
    vlaggen: Object.fromEntries([...c.vragen.map((q) => q.key), "boven_europese_drempel"].map((k) => [k, res[k]])),
    atlas: { bron: c.atlas.naam, kroonjuweel: (s.atlas || {}).kj || "onbekend", profiel: res.atlas_profiel || null, reden: res.atlas_profiel_reden,
      stelknoppen: c.atlas.knoppen.map((k) => ({ id: k.id, titel: k.titel, stand: res["atlas_" + k.id] || null, voorstel: res["atlas_" + k.id + "_voorstel"] || null,
        gezet_door_inkoper: !!(s.atlas || {})[k.id], variabele: "atlas_" + k.id })),
      afgeleid: { proceskritikaliteit: res.proceskritikaliteit, beschikbaarheid: res.beschikbaarheid, integriteit: res.integriteit,
        vertrouwelijkheid: res.vertrouwelijkheid } },
    seal: {
      routes: { atlas: { niveau: res.seal_route_atlas, profiel: res.atlas_profiel || null, variabele: "seal_route_atlas" },
        dacc: { niveau: res.seal_route_dacc, k: res.dacc_k, d: res.dacc_d, gekozen_door_inkoper: !!(s.dacc?.k || s.dacc?.d), variabele: "seal_route_dacc" } },
      voorstel: res.seal_voorstel, voorstel_route: res.seal_voorstel_route, verschil: res.seal_routes_verschil,
      vastgelegd: s.seal || null, gebruikt: res.seal_gebruikt, herkomst: res.seal_herkomst,
      motivering: res.seal_motivering_nodig ? (s.sealMotivering || null) : undefined,
      minimum_per_sov: Object.keys(c.doelen).map((k) => ({ sov: "SOV-" + k, doel: c.doelen[k], standaard: res["seal_sov_" + k + "_standaard"],
        minimum: res["seal_sov_" + k], vastgelegd: (s.sovMin || {})[k] ?? null, motivering: (s.sovMotivering || {})[k] || null,
        knockout: res["sov_" + k + "_knockout"], weging: res["sov_" + k + "_weging"] })),
    },
    kaders: c.wetten.map((w) => ({ id: w.id, titel: w.titel, wet: w.wet_naam, artikel: w.artikel, status: res[w.var], reden: res[w.var + "_reden"] || null, variabele: w.var })),
    conflicten: [
      ...p.conflicten.geraakt.map((k) => ({ id: k.id, titel: k.titel, status: "geraakt", type: k.type, artikel: k.artikel, oplossen: k.oplossen,
        besluit: (s.besluiten || {})[k.id] || null, variabele: k.var })),
      ...p.conflicten.mogelijk.map(({ conflict: k, reden }) => ({ id: k.id, titel: k.titel, status: "mogelijk", type: k.type, open_vraag: reden, variabele: k.var })),
    ],
    blokkerend: res.conflict_blokkeert,
    sov_eisen: p.sov.map((x) => ({ sov: "SOV-" + x.k, knockout: x.knockout, titel: x.titel || null, tekst: x.tekst })),
    gunning_score: { ...c.seal_routes.sov_eisen.gunning, wegingen: Object.fromEntries(Object.keys(c.doelen).map((k) => ["SOV-" + k, res["sov_" + k + "_weging"]])) },
    eisen: [...g.in.map(eis("opgenomen")), ...g.open.map(eis("open")), ...g.uit.map(eis("weggelaten"))],
  };
}

// Het eisenpakket als Markdown. Met alleenEisen: alleen wat in het bestek komt (voor de inkoop), zonder onderbouwing,
// wettelijk kader, conflicten, open vragen en verantwoording.
export function markdown(c, s, res, g, { alleenEisen = false } = {}) {
  if (alleenEisen) return eisenMarkdown(c, s, res, g);
  const p = pakket(c, s, res, g);
  const L = ["# PvE-fragment digitale autonomie · " + caseNaam(c, s), "", ...sealRegels(c, s, res)];
  if (p.functioneel.length) {
    L.push("", "## Functionele eisen (" + p.functioneel.length + ")", ...p.functioneel.map((f) => "- **" + f.id + " " + f.titel + "**: " + f.tekst));
  }
  const kf = p.conflicten;
  L.push("", "## Conflicten en besluiten (" + kf.geraakt.length + ")");
  if (res.conflict_blokkeert) L.push("", "**Let op: een blokkerend conflict. Zo kan de inkoop niet door.**");
  for (const k of kf.geraakt) {
    L.push("- **" + k.id + " " + k.titel + "** (" + CONFLICT_TYPE[k.type][0].toLowerCase() + ", " + k.botst + ", " + k.artikel +
      "; bron: " + k.bronnen.map((b) => mdLink(b.source_name, b.source_url)).join(", ") + "; vraag " + k.vraagnummers.join(", ") + "). " + k.melding + "\n  Mag: " + k.mag + " Oplossen door: " + k.oplossen +
      ".\n  " + besluitTekst(k, (s.besluiten || {})[k.id]));
  }
  if (kf.mogelijk.length) {
    L.push("", "Mogelijk, hangt af van een open vraag:", ...kf.mogelijk.map(({ conflict: k, reden }) => "- " + k.id + " " + k.titel + ": " + conflictOpen(c, reden)));
  }
  L.push("", "_Conflictcontrole is niet uitputtend; laat het pakket toetsen door een jurist._");
  L.push("", "## Wettelijk kader");
  for (const w of c.wetten) {
    L.push("- **" + w.titel + "** (" + mdLink(w.wet_naam, w.url) + ", " + w.artikel + "): " + WET_STATUS[res[w.var]][0].toLowerCase() + ". " + wetUitleg(c, res, w));
  }
  const ko = p.knockout, gun = p.gunning;
  const regel = (x) => "- **" + x.eis.title + "** (" + x.eis.id + "). " + x.eis.text + " _Bron: " + bronMd(x.eis) + "._" +
    (x.eis.toetsing ? "\n  Toetsing: " + x.eis.toetsing : "") + (x.eis.gedekt_door ? "\n  Al geregeld in: " + x.eis.gedekt_door : "");
  const sov = sovEisen(c, res), gs = c.seal_routes.sov_eisen.gunning;
  L.push("", "## SEAL-eisen per SOV (knock-out) (" + sov.filter((x) => x.knockout).length + ")",
    ...sov.map((x) => x.knockout ? "- **" + x.titel + "**. " + x.tekst + "\n  Toetsing: " + x.toetsing : "- " + x.tekst));
  L.push("", "## Wettelijke eisen (ondergrens) (" + p.wet.length + ")", ...p.wet.map(regel));
  L.push("", "## Overige eisen (knock-out) (" + ko.length + ")", ...ko.map(regel));
  L.push("", "## Gunningscriteria (" + (gun.length + 1) + ")",
    "- **" + gs.titel + "**. " + gs.tekst + " Weging: " + wegingen(c) + ".\n  Toetsing: " + gs.toetsing, ...gun.map(regel));
  L.push("", "## Nog te bepalen (" + g.open.length + ")",
    ...g.open.map((x) => "- " + x.eis.title + ": " + vraag(c, x.reden).label));
  L.push("", "## Vervallen eisen, met reden (" + g.uit.length + ")",
    ...g.uit.map((x) => "- **" + x.eis.title + "**: " + uitleg(c, res, x.eis, "weggelaten", x.reden)));
  L.push("", "## Controles op de eisenset (aanbestedingsrecht)",
    ...c.controles.map((k) => "- **" + (k.title || k.id) + "**: " + k.text + " _Bron: " + bronMd(k) + "._"));
  L.push("", "_Advies aan de inkoper, geen juridische conclusie. Berekend met het OpenFisca-model van de Inkooptafel._");
  return L.join("\n");
}

function eisRegelMd(x) {
  return "- **" + x.eis.title + "** (" + x.eis.id + "). " + x.eis.text + " _Bron: " + bronMd(x.eis) + "._" +
    (x.eis.toetsing ? "\n  Toetsing: " + x.eis.toetsing : "");
}

function eisenMarkdown(c, s, res, g) {
  const p = pakket(c, s, res, g);
  const sov = sovEisen(c, res).filter((x) => x.knockout), gs = c.seal_routes.sov_eisen.gunning;
  const L = ["# Eisen digitale autonomie · " + caseNaam(c, s)];
  if (p.functioneel.length) L.push("", "## Functionele eisen", ...p.functioneel.map((f) => "- **" + f.id + " " + f.titel + "**: " + f.tekst));
  L.push("", "## Knock-out-eisen");
  if (sov.length) L.push("", "### Soevereiniteit per SOV", ...sov.map((x) => "- **" + x.titel + "**. " + x.tekst + "\n  Toetsing: " + x.toetsing));
  if (p.wet.length) L.push("", "### Wettelijke eisen", ...p.wet.map(eisRegelMd));
  if (p.knockout.length) L.push("", "### Overige eisen", ...p.knockout.map(eisRegelMd));
  L.push("", "## Gunningscriteria",
    "- **" + gs.titel + "**. " + gs.tekst + " Weging: " + wegingen(c) + ".\n  Toetsing: " + gs.toetsing, ...p.gunning.map(eisRegelMd));
  return L.join("\n");
}

export function download(naam, tekst, type = "text/markdown") {
  const a = h("a", { href: URL.createObjectURL(new Blob([tekst], { type })), download: naam });
  document.body.append(a); a.click(); a.remove();
}
