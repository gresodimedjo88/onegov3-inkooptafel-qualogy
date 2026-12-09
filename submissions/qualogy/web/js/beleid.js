// Beleid als code: eigen beleid van de gemeente als OpenFisca-reform, live doorgerekend.
import { bereken, bron, fout, h, inhoud, kopSchermen, uitleg, uitvoerVariabelen, vraag } from "./common.js";
import { caseInvoer } from "./vier-cases-invoer.js";

const c = await inhoud();
document.body.prepend(kopSchermen("beleid.html"));
const main = document.getElementById("inhoud");
const gewijzigd = c.reform.eisen;                       // de eisen zoals het eigen beleid ze wil
const ids = new Set(gewijzigd.map((e) => e.id));
let voor = null, na = null, bezig = false;
const STATUS = { opgenomen: "in bestek", open: "te doen", weggelaten: "niet nodig" };

async function reken() {
  bezig = true; render();
  try {
    const inv = Object.fromEntries(c.cases.map((x) => [x.key, caseInvoer(x)]));
    const uit = uitvoerVariabelen(c);
    [voor, na] = await Promise.all([bereken(inv, uit), bereken(inv, uit, "/api-eigen-beleid")]);
  } catch (e) { fout(main, e); }
  bezig = false; render();
}

const telIn = (r) => c.eisen.filter((e) => r[e.var] === "opgenomen").length;
const anders = (x) => c.eisen.filter((e) => voor[x.key][e.var] !== na[x.key][e.var]);

function effect() {
  if (!na) return h("p", { class: "hulp" }, "Nog niet doorgerekend.");
  return h("div", { style: "display:flex;flex-direction:column;gap:8px" }, c.cases.map((x) => {
    const a = telIn(voor[x.key]), b = telIn(na[x.key]), d = anders(x);
    const notities = d.map((e) => {
      const nieuw = gewijzigd.find((g) => g.id === e.id) || e;
      const st = na[x.key][e.var];
      return e.title + ": " + STATUS[voor[x.key][e.var]] + " → " + STATUS[st] + ". " + uitleg(c, na[x.key], nieuw, st, na[x.key][e.var + "_reden"]);
    });
    return h("div", { class: "effect" }, h("strong", {}, x.name), h("span", {}, a + " → " + b + " eisen in bestek"),
      h("span", { class: "chip" + (d.length ? " plus" : "") }, d.length ? d.length + " gewijzigd" : "geen verschil"),
      h("span", { class: "notitie" }, notities.join(" ")));
  }));
}

function testuitvoer() {
  if (!na) return "";
  const L = ["$ openfisca test --country-package openfisca_inkooptafel --reforms openfisca_inkooptafel.reforms.eigen_beleid.EigenBeleid", ""];
  let ok = 0;
  for (const x of c.cases) {
    for (const e of c.eisen.filter((e) => ids.has(e.id))) {
      L.push("✓ " + x.label + ": " + e.id + " " + voor[x.key][e.var] + " → " + na[x.key][e.var]); ok++;
    }
    const rest = anders(x).filter((e) => !ids.has(e.id));
    L.push((rest.length ? "✗ " : "✓ ") + x.label + ": overige " + (c.eisen.length - ids.size) + " eisen " +
      (rest.length ? "gewijzigd: " + rest.map((e) => e.id).join(", ") : "ongewijzigd"));
    if (!rest.length) ok++;
  }
  L.push("", ok + " van " + c.cases.length * (ids.size + 1) + " controles geslaagd (live berekend: /api tegen /api-eigen-beleid)");
  return h("pre", { class: "code" }, L.join("\n"));
}

function voorwaarden(e) {
  const delen = Object.entries(e.applies_when).map(([k, v]) => vraag(c, k).short + " = " + v.join(" of ").replaceAll("_", " "));
  return "Niveau " + e.levels.map((n) => c.niveaus[n]).join(", ") + (delen.length ? "; als " + delen.join(" en ") : "");
}

function bibliotheek() {
  const groepen = {};
  for (const e of c.eisen) (groepen[e.source] ||= []).push(e);
  return h("div", { class: "bronnen" }, Object.entries(groepen).map(([b, es]) => h("div", {},
    h("strong", {}, c.bronnen[b]?.url ? h("a", { href: c.bronnen[b].url, target: "_blank", rel: "noopener" }, es[0].source_name) : es[0].source_name),
    es.map((e) => h("span", {}, (ids.has(e.id) ? "Eigen beleid: " : "") + e.title + (e.article ? " (" + e.article + ")" : ""))))));
}

function render() {
  const e = gewijzigd[0];
  const oud = c.eisen.find((x) => x.id === e.id);
  main.replaceChildren(
    h("div", { style: "display:flex;flex-direction:column;gap:8px" }, h("h1", {}, "Beleid als code"),
      h("p", { class: "lead" }, "Een gemeente kan strenger zijn dan de landelijke eisen. Dat eigen beleid is een stukje YAML plus een OpenFisca-reform. Zet het aan en zie direct wat er per case verandert, zonder de rest te raken.")),
    h("div", { class: "twee" },
      h("div", { style: "display:flex;flex-direction:column;gap:12px" },
        h("h2", {}, "Het eigen beleid"),
        h("div", { class: "info" }, h("strong", {}, e.title + " (" + e.id + ")"), h("span", {}, e.reden),
          h("span", { class: "hulp" }, "Landelijk: " + voorwaarden(oud)), h("span", { class: "hulp" }, "Eigen beleid: " + voorwaarden(e)),
          h("span", { class: "hulp" }, "Bron: " + bron(e))),
        h("button", { type: "button", class: "knop", style: "align-self:flex-start", disabled: bezig, onclick: reken },
          bezig ? "Rekenen…" : na ? "Reken opnieuw" : "Zet eigen beleid aan en reken opnieuw")),
      h("div", { style: "display:flex;flex-direction:column;gap:12px" },
        h("h2", {}, "reforms/eigen_beleid.yaml"), h("pre", { class: "code" }, c.reform.yaml))),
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
      h("li", {}, "Een vaste steekproef van antwoorden, plus elk antwoord op elke vraag apart, met vier SEAL-niveaus en vijf toetsprofielen, geeft in OpenFisca dezelfde eisenset als de referentie-engine."),
      h("li", {}, "Een vraag heet relevant precies als een ander antwoord de eisenset verandert; de wizard slaat de rest over."),
      h("li", {}, "B hoog en I hoog volgen uit de toets (vanaf " + c.parameters.hoog_vanaf + " van 5), niet uit een vraag aan de inkoper."),
      h("li", {}, "De volledige classificatietoets (het voorbeeld en 400 willekeurige toetsen) geeft dezelfde B, I, V en proceskritikaliteit."),
      h("li", {}, "De parameters zijn gelijk aan rules.yaml, en de korte toets (hoog = 4, laag = 2) gaat voor op losse vragen."),
      h("li", {}, "De reform met eigen beleid rekent hetzelfde als de referentie-engine op de aangepaste bibliotheek, en verandert bij de vier cases alleen Purmerend."),
      h("li", {}, "Per case een OpenFisca YAML-test (tests/openfisca/cases.yaml) met het SEAL-niveau per doel en de status van elke eis.")));
}

render();
