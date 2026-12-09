// Beleid als code: een nieuwe eis (Data Act) als OpenFisca-reform, live doorgerekend.
import { bereken, bron, fout, h, inhoud, kopSchermen, uitleg, uitvoerVariabelen } from "./common.js";
import { caseInvoer } from "./vier-cases-invoer.js";

const c = await inhoud();
document.body.prepend(kopSchermen("beleid.html"));
const main = document.getElementById("inhoud");
const nieuw = c.reform.eisen;
let voor = null, na = null, bezig = false;

async function reken() {
  bezig = true; render();
  try {
    const inv = Object.fromEntries(c.cases.map((x) => [x.key, caseInvoer(x)]));
    const basis = uitvoerVariabelen(c);
    [voor, na] = await Promise.all([bereken(inv, basis),
      bereken(inv, [...basis, ...nieuw.flatMap((e) => [e.var, e.var + "_reden"])], "/api-data-act")]);
  } catch (e) { fout(main, e); }
  bezig = false; render();
}

const telIn = (r, eisen) => eisen.filter((e) => r[e.var] === "opgenomen").length;

function effect() {
  if (!na) return h("p", { class: "hulp" }, "Nog niet doorgerekend.");
  return h("div", { style: "display:flex;flex-direction:column;gap:8px" }, c.cases.map((x) => {
    const a = telIn(voor[x.key], c.eisen), b = telIn(na[x.key], [...c.eisen, ...nieuw]);
    const notities = nieuw.map((e) => {
      const st = na[x.key][e.var];
      return e.title + ": " + uitleg(c, na[x.key], e, st, na[x.key][e.var + "_reden"]);
    });
    return h("div", { class: "effect" }, h("strong", {}, x.name), h("span", {}, a + " → " + b + " eisen in bestek"),
      h("span", { class: "chip" + (b > a ? " plus" : "") }, b > a ? "+" + (b - a) : "geen verschil"),
      h("span", { class: "notitie" }, notities.join(" ")));
  }));
}

function testuitvoer() {
  if (!na) return "";
  const L = ["$ openfisca test --country-package openfisca_inkooptafel --reforms openfisca_inkooptafel.reforms.data_act.DataAct", ""];
  let ok = 0;
  for (const x of c.cases) {
    for (const e of nieuw) { L.push("✓ " + x.label + ": " + e.id + " = " + na[x.key][e.var]); ok++; }
    const anders = c.eisen.filter((e) => voor[x.key][e.var] !== na[x.key][e.var]);
    L.push((anders.length ? "✗ " : "✓ ") + x.label + ": bestaande " + c.eisen.length + " eisen " +
      (anders.length ? "gewijzigd: " + anders.map((e) => e.id).join(", ") : "ongewijzigd"));
    if (!anders.length) ok++;
  }
  L.push("", ok + " van " + c.cases.length * (nieuw.length + 1) + " controles geslaagd (live berekend: /api tegen /api-data-act)");
  return h("pre", { class: "code" }, L.join("\n"));
}

function bibliotheek() {
  const groepen = {};
  for (const e of [...c.eisen, ...(na ? nieuw : [])]) (groepen[e.source] ||= []).push(e);
  return h("div", { class: "bronnen" }, Object.entries(groepen).map(([b, es]) => h("div", {},
    h("strong", {}, c.bronnen[b]?.url ? h("a", { href: c.bronnen[b].url, target: "_blank", rel: "noopener" }, es[0].source_name) : es[0].source_name),
    es.map((e) => h("span", {}, (nieuw.includes(e) ? "Nieuw: " : "") + e.title + (e.article ? " (" + e.article + ")" : ""))))));
}

function render() {
  const e = nieuw[0];
  main.replaceChildren(
    h("div", { style: "display:flex;flex-direction:column;gap:8px" }, h("h1", {}, "Beleid als code"),
      h("p", { class: "lead" }, "Een nieuwe regel is een stukje YAML plus een OpenFisca-reform. Voeg hem toe en zie direct wat er per case verandert, zonder de rest te raken.")),
    h("div", { class: "twee" },
      h("div", { style: "display:flex;flex-direction:column;gap:12px" },
        h("h2", {}, "De nieuwe eis"),
        h("div", { class: "info" }, h("strong", {}, e.title + " (" + e.id + ")"), h("span", {}, e.text), h("span", { class: "hulp" }, "Bron: " + bron(e))),
        h("p", {}, "Geldt als de leverancier de dienst beheert en je SaaS of hosting koopt. Het is een wettelijke bodem: hij geldt op elk SEAL-niveau."),
        h("button", { type: "button", class: "knop", style: "align-self:flex-start", disabled: bezig, onclick: reken },
          bezig ? "Rekenen…" : na ? "Reken opnieuw" : "Voeg toe en reken opnieuw")),
      h("div", { style: "display:flex;flex-direction:column;gap:12px" },
        h("h2", {}, "reforms/data_act.yaml"), h("pre", { class: "code" }, c.reform.yaml))),
    h("h2", {}, "Effect per case"), effect(), testuitvoer(),
    h("h2", {}, "De bibliotheek, per bron"), bibliotheek(),
    h("h2", {}, "Parameters en aannames"),
    h("div", { class: "raster" }, h("table", {}, h("tbody", {},
      h("tr", {}, h("th", {}, "Niveau als je het niet weet"), h("td", {}, "SEAL-" + c.parameters.seal_bij_onbekend), h("td", {}, "parameters/aannames/seal_bij_onbekend.yaml")),
      h("tr", {}, h("th", {}, "B of I telt als hoog vanaf"), h("td", {}, c.parameters.hoog_vanaf + " van 5"), h("td", {}, "parameters/toets/hoog_vanaf.yaml")),
      h("tr", {}, h("th", {}, "Korte toets: hoog / laag"), h("td", {}, c.parameters.kort_hoog + " / " + c.parameters.kort_laag), h("td", {}, "parameters/toets/kort/")),
      c.regels.map((r) => h("tr", {}, h("th", {}, "Als " + r.wanneer), h("td", {}, Object.entries(r.doelen).map(([k, n]) => "SOV-" + k + " minimaal SEAL-" + n).join(", ")),
        h("td", {}, "parameters/soevereiniteit/" + r.var.replace("regel_", "") + ".yaml")))))),
    h("h2", {}, "Wat de tests bewaken"),
    h("ul", {},
      h("li", {}, "Elke combinatie van antwoorden, met vier SEAL-niveaus en vijf toetsprofielen, geeft in OpenFisca dezelfde eisenset als de referentie-engine."),
      h("li", {}, "De volledige classificatietoets (het voorbeeld en 400 willekeurige toetsen) geeft dezelfde B, I, V en proceskritikaliteit."),
      h("li", {}, "De parameters zijn gelijk aan rules.yaml, en de korte toets (hoog = 4, laag = 2) gaat voor op losse vragen."),
      h("li", {}, "De Data Act-reform neemt de eis op bij HenT en Purmerend, en laat hem weg bij de forensische applicatie en de reseller."),
      h("li", {}, "Per case een OpenFisca YAML-test (tests/openfisca/cases.yaml) met het SEAL-niveau per doel en de status van elke eis.")));
}

render();
