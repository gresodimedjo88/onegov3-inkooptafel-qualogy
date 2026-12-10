// Beleid als code: wetten met een ingangsdatum (OpenFisca rekent per jaar met de wetten die dan gelden),
// en eigen beleid van de gemeente als OpenFisca-reform. Beide live doorgerekend.
import { bereken, bronLink, datum, fout, h, inhoud, kopSchermen, link, uitleg, uitvoerVariabelen, vraag, wetLink } from "./common.js";
import { caseInvoer } from "./vier-cases-invoer.js";

const c = await inhoud();
document.body.prepend(kopSchermen("beleid.html"));
const main = document.getElementById("inhoud");
const [VOOR, NA] = c.beleid.jaren;
const da = c.wetten.find((w) => w.wet === "data-act");
let voor = null, na = null, bezig = false;
// Eigen beleid: dezelfde cases met en zonder de reform (/api-eigen-beleid).
const gewijzigd = c.reform.eisen;
const ids = new Set(gewijzigd.map((e) => e.id));
let eb = null, ebBezig = false;
const STATUS = { opgenomen: "in bestek", open: "te doen", weggelaten: "niet nodig" };

async function reken() {
  bezig = true; render();
  try {
    const inv = Object.fromEntries(c.cases.map((x) => [x.key, caseInvoer(x)]));
    [voor, na] = await Promise.all([bereken(inv, uitvoerVariabelen(c), "/api", VOOR), bereken(inv, uitvoerVariabelen(c), "/api", NA)]);
  } catch (e) { fout(main, e); }
  bezig = false; render();
}

const telIn = (r) => c.eisen.filter((e) => r[e.var] === "opgenomen").length;
const anders = (x) => c.eisen.filter((e) => voor[x.key][e.var] !== na[x.key][e.var]);

function effect() {
  if (!na) return h("p", { class: "hulp" }, "Nog niet doorgerekend.");
  return h("div", { style: "display:flex;flex-direction:column;gap:8px" }, c.cases.map((x) => {
    const a = telIn(voor[x.key]), b = telIn(na[x.key]), d = anders(x);
    const notities = d.map((e) => e.title + ": " + STATUS[voor[x.key][e.var]] + " → " + STATUS[na[x.key][e.var]] + ". " +
      uitleg(c, na[x.key], e, na[x.key][e.var], na[x.key][e.var + "_reden"]));
    return h("div", { class: "effect" }, h("strong", {}, x.name), h("span", {}, a + " → " + b + " eisen in bestek"),
      h("span", { class: "chip" + (b > a ? " plus" : "") }, b > a ? "+" + (b - a) : "geen verschil"),
      h("span", { class: "notitie" }, notities.length ? notities.join(" ") :
        "Geen verschil: " + da.titel.toLowerCase() + " " + uitleg(c, na[x.key], c.eisen.find((e) => e.wet === da.id), na[x.key][c.eisen.find((e) => e.wet === da.id).var],
          na[x.key][c.eisen.find((e) => e.wet === da.id).var + "_reden"]).replace(/^./, (s) => s.toLowerCase())));
  }));
}

function testuitvoer() {
  if (!na) return "";
  const eis = c.eisen.find((e) => e.wet === da.id);
  const L = ["$ OpenFisca, live: dezelfde vier cases voor " + VOOR + " en " + NA, ""];
  let ok = 0, n = 0;
  for (const x of c.cases) {
    for (const [jaar, r] of [[VOOR, voor], [NA, na]]) {
      L.push("✓ " + x.label + " " + jaar + ": " + da.var + " = " + r[x.key][da.var] + (r[x.key][da.var + "_reden"] ? " (" + r[x.key][da.var + "_reden"] + ")" : "") +
        " → " + eis.id + " = " + r[x.key][eis.var]);
      ok++; n++;
    }
    const rest = anders(x).filter((e) => e.id !== eis.id);
    L.push((rest.length ? "✗ " : "✓ ") + x.label + ": de andere " + (c.eisen.length - 1) + " eisen " + (rest.length ? "gewijzigd: " + rest.map((e) => e.id).join(", ") : "gelijk in beide jaren"));
    n++; if (!rest.length) ok++;
  }
  L.push("", ok + " van " + n + " controles geslaagd");
  return h("pre", { class: "code" }, L.join("\n"));
}

async function rekenEigenBeleid() {
  ebBezig = true; render();
  try {
    const inv = Object.fromEntries(c.cases.map((x) => [x.key, caseInvoer(x)]));
    const [zonder, met] = await Promise.all([bereken(inv, uitvoerVariabelen(c)), bereken(inv, uitvoerVariabelen(c), "/api-eigen-beleid")]);
    eb = { zonder, met };
  } catch (e) { fout(main, e); }
  ebBezig = false; render();
}

function voorwaarden(e) {
  const delen = Object.entries(e.applies_when).map(([k, v]) => vraag(c, k).short + " = " + v.join(" of ").replaceAll("_", " "));
  return "Niveau " + e.levels.map((n) => c.niveaus[n]).join(", ") + (delen.length ? "; als " + delen.join(" en ") : "");
}

function eigenBeleid() {
  const e = gewijzigd[0], oud = c.eisen.find((x) => x.id === e.id);
  const effect = !eb ? h("p", { class: "hulp" }, "Nog niet doorgerekend.") : h("div", { style: "display:flex;flex-direction:column;gap:8px" }, c.cases.map((x) => {
    const d = c.eisen.filter((y) => eb.zonder[x.key][y.var] !== eb.met[x.key][y.var]);
    const notities = d.map((y) => {
      const st = eb.met[x.key][y.var];
      return y.title + ": " + STATUS[eb.zonder[x.key][y.var]] + " → " + STATUS[st] + ". " +
        uitleg(c, eb.met[x.key], gewijzigd.find((g) => g.id === y.id) || y, st, eb.met[x.key][y.var + "_reden"]);
    });
    const rest = d.filter((y) => !ids.has(y.id));
    return h("div", { class: "effect" }, h("strong", {}, x.name),
      h("span", {}, rest.length ? "Ook gewijzigd: " + rest.map((y) => y.id).join(", ") : "Overige " + (c.eisen.length - ids.size) + " eisen gelijk"),
      h("span", { class: "chip" + (d.length ? " plus" : "") }, d.length ? d.length + " gewijzigd" : "geen verschil"),
      h("span", { class: "notitie" }, notities.join(" ")));
  }));
  return [
    h("h2", {}, "Eigen beleid als reform"),
    h("p", {}, "Een gemeente kan strenger zijn dan de landelijke eisen. Dat eigen beleid is een stukje YAML plus een OpenFisca-reform die bestaande eisen aanpast, zonder de bibliotheek te wijzigen."),
    h("div", { class: "twee" },
      h("div", { style: "display:flex;flex-direction:column;gap:12px" },
        h("div", { class: "info" }, h("strong", {}, e.title + " (" + e.id + ")"), h("span", {}, e.reden),
          h("span", { class: "hulp" }, "Landelijk: " + voorwaarden(oud)), h("span", { class: "hulp" }, "Eigen beleid: " + voorwaarden(e)),
          h("span", { class: "hulp" }, "Bron: ", bronLink(e))),
        h("button", { type: "button", class: "knop", style: "align-self:flex-start", disabled: ebBezig, onclick: rekenEigenBeleid },
          ebBezig ? "Rekenen…" : eb ? "Reken opnieuw" : "Zet eigen beleid aan en reken")),
      h("div", { style: "display:flex;flex-direction:column;gap:12px" },
        h("h2", {}, "reforms/eigen_beleid.yaml"), h("pre", { class: "code" }, c.reform.yaml))),
    h("h2", {}, "Effect van het eigen beleid per case"), effect];
}

function bibliotheek() {
  const groepen = {};
  for (const e of c.eisen) (groepen[e.source] ||= []).push(e);
  return h("div", { class: "bronnen" }, Object.entries(groepen).map(([b, es]) => h("div", {},
    h("strong", {}, link(es[0].source_name, c.bronnen[b]?.url)),
    es.map((e) => h("span", {}, (e.wet ? "Wet: " : "") + (ids.has(e.id) ? "Eigen beleid: " : "") + e.title + (e.article ? " (" + e.article + ")" : ""))))));
}

function render() {
  const fragment = c.beleid.wetten_yaml.split("\n  - id: ").find((d) => d.startsWith(da.id));
  main.replaceChildren(
    h("div", { style: "display:flex;flex-direction:column;gap:8px" }, h("h1", {}, "Beleid als code"),
      h("p", { class: "lead" }, "Wetten staan in het model met hun artikel, hun voorwaarden en hun ingangsdatum. OpenFisca rekent voor elk jaar met de wetten die dan gelden. Reken dezelfde cases voor " + VOOR + " en " + NA + " en zie wat de Data Act verandert.")),
    h("div", { class: "twee" },
      h("div", { style: "display:flex;flex-direction:column;gap:12px" },
        h("h2", {}, "De wet in het model"),
        h("div", { class: "info" }, h("strong", {}, da.titel + " (", wetLink(da), ", " + da.artikel + ")"), h("span", {}, da.omschrijving),
          h("span", { class: "hulp" }, "In werking vanaf " + datum(da.in_werking_vanaf) + ". Rekendatum per jaar: 1 januari.")),
        h("p", {}, "Geldt de wet, dan komt de eis \"" + c.eisen.find((e) => e.wet === da.id).title + "\" in het bestek, op elk SEAL-niveau. Daarvoor is geen code nodig: alleen wetten.yaml en de datum in de parameter."),
        h("button", { type: "button", class: "knop", style: "align-self:flex-start", disabled: bezig, onclick: reken },
          bezig ? "Rekenen…" : na ? "Reken opnieuw" : "Reken " + VOOR + " en " + NA)),
      h("div", { style: "display:flex;flex-direction:column;gap:12px" },
        h("h2", {}, "wetten.yaml"), h("pre", { class: "code" }, "  - id: " + (fragment || "").trimEnd()),
        h("h2", {}, "parameters/wetten/data_act/in_werking.yaml"), h("pre", { class: "code" }, c.beleid.in_werking_yaml))),
    h("h2", {}, "Effect per case, " + VOOR + " → " + NA), effect(), testuitvoer(),
    h("h2", {}, "De wetten in het model"),
    h("div", { class: "raster" }, h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, "Verplichting"), h("th", {}, "Geldt als"), h("th", {}, "In werking"), h("th", {}, "Eisen"))),
      h("tbody", {}, c.wetten.map((w) => h("tr", {},
        h("th", {}, w.titel, h("span", { class: "meta" }, wetLink(w), ", " + w.artikel)),
        h("td", {}, Object.entries(w.voorwaarden).map(([k, v]) => {
          const q = c.vragen.find((x) => x.key === k);
          return (q?.short || k) + ": " + v.map((n) => q?.options.find((o) => o.naam === n)?.label ?? n).join(" of ");
        }).join(" · ")),
        h("td", {}, w.in_werking_vanaf ? datum(w.in_werking_vanaf) : "niet vastgelegd"),
        h("td", {}, w.eisen.join(", "))))))),
    ...eigenBeleid(),
    h("h2", {}, "De bibliotheek, per bron"), bibliotheek(),
    h("h2", {}, "Parameters en aannames"),
    h("div", { class: "raster" }, h("table", {}, h("tbody", {},
      h("tr", {}, h("th", {}, "Niveau als je het niet weet"), h("td", {}, "SEAL-" + c.parameters.seal_bij_onbekend), h("td", {}, "parameters/aannames/seal_bij_onbekend.yaml")),
      h("tr", {}, h("th", {}, "B of I telt als hoog vanaf"), h("td", {}, c.parameters.hoog_vanaf + " van 5"), h("td", {}, "parameters/toets/hoog_vanaf.yaml")),
      h("tr", {}, h("th", {}, "ATLAS-profiel A / B / C"), h("td", {}, ["A", "B", "C"].map((x) => "SEAL-" + c.atlas.profiel_seal[x]).join(" / ")), h("td", {}, "parameters/atlas/profiel_seal/")),
      h("tr", {}, h("th", {}, "Ondergrens SEAL-voorstel"), h("td", {}, "SEAL-" + c.seal_routes.ondergrens), h("td", {}, "parameters/seal_routes/ondergrens.yaml")),
      h("tr", {}, h("th", {}, "Data Act: opzegtermijn / overgangsperiode"), h("td", {}, "hoogstens " + c.data_act.max_opzegtermijn_maanden + " maanden / " + c.data_act.max_overgangsperiode_dagen + " dagen"), h("td", {}, "parameters/wetten/data_act/")),
      h("tr", {}, h("th", {}, "Data Act: overstapkosten"), h("td", {}, "tot " + datum(c.data_act.overstapkosten_tot) + " hoogstens de kostprijs, daarna niet"), h("td", {}, "parameters/wetten/data_act/overstapkosten_toegestaan.yaml")),
      c.regels.map((r) => h("tr", {}, h("th", {}, "Als " + r.wanneer), h("td", {}, Object.entries(r.doelen).map(([k, n]) => "SOV-" + k + " minimaal SEAL-" + n).join(", ")),
        h("td", {}, "parameters/soevereiniteit/" + r.var + ".yaml")))))),
    h("h2", {}, "Wat de tests bewaken"),
    h("ul", {},
      h("li", {}, "Een vaste steekproef van antwoorden, plus elk antwoord op elke vraag apart, met vier SEAL-niveaus en vijf profielen (B, I, V en proceskritikaliteit), geeft in OpenFisca dezelfde eisenset als de referentie-engine."),
      h("li", {}, "Een vraag heet relevant precies als een ander antwoord de eisenset verandert; de wizard slaat de rest over."),
      h("li", {}, "B hoog en I hoog volgen uit ATLAS (stand 3 of 4 op continuïteitsimpact en gegevensgevoeligheid, dus score " + c.parameters.hoog_vanaf + " van 5 of hoger), niet uit een vraag aan de inkoper."),
      h("li", {}, "De reform met eigen beleid rekent hetzelfde als de referentie-engine op de aangepaste bibliotheek, en verandert bij de vier cases alleen Purmerend."),
      h("li", {}, "Een eis die uit een wet volgt, heeft precies de voorwaarden van die wet en geldt op elk niveau."),
      h("li", {}, "Het wettelijk kader per case, en dat de Data Act in " + VOOR + " nog niet geldt en in " + NA + " wel."),
      h("li", {}, "ATLAS geeft het profiel zoals de procesflow (kroonjuweel of stand 4 = C, stand 3 of kritikaliteit 2 = B, anders A), en een stand die de inkoper zet, gaat voor het voorstel uit stap 0."),
      h("li", {}, "De parameters zijn gelijk aan rules.yaml."),
      h("li", {}, "Per case een OpenFisca YAML-test (tests/openfisca/cases.yaml) met het SEAL-niveau per doel, het wettelijk kader en de status van elke eis.")));
}

render();
