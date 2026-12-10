// Vier cases naast elkaar: één OpenFisca-berekening met vier inkopen.
import { bereken, bronLink, CONFLICT_TYPE, conflictOpen, fout, h, inhoud, kopSchermen, niveauNaam, uitleg, uitvoerVariabelen, WET_STATUS,
         wetLink, wetUitleg } from "./common.js";
import { caseInvoer } from "./vier-cases-invoer.js";

const c = await inhoud();
document.body.prepend(kopSchermen("vier-cases.html"));
const main = document.getElementById("inhoud");

const PRAKTIJK = [
  ["Harde soevereiniteitseisen", "Bewust geen: beleid en techniek zijn volgens de publicatie nog niet volwassen. Alleen wensen en kaders.",
   "SEAL-3 als minimum voor data, juridisch, operationeel en beveiliging, plus een gunningscriterium voor wie verder gaat."],
  ["Exit en transitie", "Niet beschreven.", "Knock-out: exitplan, gegevens terug in een open formaat en een exittest (EXIT-PLAN, EXIT-GEGEVENS-TERUG, EXIT-TEST)."],
  ["Terug uit de hyperscaler", "Wens: de leverancier moet cloud- en SaaS-applicaties kunnen terugverhuizen.",
   "Toetsbare eis met afgesproken termijn en kosten (OPS-REPATRIATIE, Handreikingen ICT-sourcing)."],
  ["Gevoelige informatie", "On-premise soevereine hosting in het datacenter van de leverancier.",
   "Uitkomstgericht in plaats van technologie: sleutelbeheer bij de opdrachtgever en beheer vanuit de EU (DATA-EIGEN-SLEUTELS, OPS-EU-BEHEER)."],
  ["AI", "Innovatie in de scope, niet gespecificeerd.", "Open vraag aan de inkoper: komt er AI in? Dan volgen de AI-verordening en geen AI-training op de gegevens."],
];
const STATUS = { opgenomen: ["in", "In bestek"], open: ["open", "Te doen"], weggelaten: ["out", "Niet nodig"] };

let res = null;
let keuze = { e: c.eisen.find((e) => e.id === "EXIT-GEZAMENLIJK")?.id ?? c.eisen[0].id, k: c.cases[c.cases.length - 1].key };

function soort(x) {
  const q = c.vragen.find((v) => v.key === "soort_inkoop");
  return (q.options.find((o) => o.naam === x.scope.soort_inkoop) || {}).label || "?";
}

function render() {
  const kop = h("div", { style: "display:flex;flex-direction:column;gap:8px" },
    h("h1", {}, "Vier cases, dezelfde regels"),
    h("p", { class: "lead" }, "Elke cel is door OpenFisca berekend uit het SEAL-niveau, het profiel van de case, het wettelijk kader en de antwoorden over de inkoop. Klik op een cel voor de reden."));
  if (!res) { main.replaceChildren(kop, h("p", { class: "laden" }, "Rekenen…")); return; }
  const thead = h("thead", {}, h("tr", {}, h("th", {}, "Eis"), c.cases.map((x) =>
    h("th", {}, x.label, h("span", { class: "meta" }, "SEAL-" + x.seal + " · " + soort(x))))));
  const rijen = c.eisen.map((e) => h("tr", {},
    h("th", {}, e.title, h("span", { class: "meta" }, bronLink(e), " · " + (e.wet ? "volgt uit de wet" : e.floor ? "wettelijke bodem" : "SOV-" + e.sov.join(", SOV-")))),
    c.cases.map((x) => {
      const st = res[x.key][e.var];
      const [cls, tekst] = STATUS[st];
      const gekozen = keuze.e === e.id && keuze.k === x.key;
      return h("td", {}, h("button", { type: "button", class: "cel " + cls, "aria-pressed": String(gekozen),
        "aria-label": e.title + ", " + x.label + ": " + tekst, onclick: () => { keuze = { e: e.id, k: x.key }; render(); } }, tekst));
    })));
  const totaal = h("tr", {}, h("th", {}, "Totaal"), c.cases.map((x) => {
    const n = (st) => c.eisen.filter((e) => res[x.key][e.var] === st).length;
    return h("td", {}, h("strong", {}, n("opgenomen") + " in bestek"), h("span", { class: "meta" }, n("open") + " te doen · " + n("weggelaten") + " niet nodig"));
  }));
  const e = c.eisen.find((x) => x.id === keuze.e), x = c.cases.find((y) => y.key === keuze.k), r = res[x.key];
  const st = r[e.var];
  const detail = h("div", { class: "detail", "aria-live": "polite" },
    h("span", { class: "waar" }, x.name + " · " + e.id),
    h("strong", {}, e.title + ": " + STATUS[st][1].toLowerCase()),
    h("span", {}, uitleg(c, r, e, st, r[e.var + "_reden"])),
    h("span", { class: "waar" }, "OpenFisca: " + e.var + " = " + st + " · " + e.var + "_reden = " + r[e.var + "_reden"] +
      " · " + (e.wet ? "wet_" + e.wet + " = " + r["wet_" + e.wet] : e.sov.length ? e.sov.map((k) => "seal_sov_" + k + " = " + r["seal_sov_" + k]).join(", ") : "seal_gebruikt = " + r.seal_gebruikt)));
  const profiel = h("div", { class: "raster" }, h("table", {},
    h("thead", {}, h("tr", {}, h("th", {}, "SEAL per doel"), c.cases.map((x) => h("th", {}, x.label)))),
    h("tbody", {}, Object.keys(c.doelen).map((k) => h("tr", {}, h("th", {}, "SOV-" + k + " " + c.doelen[k]),
      c.cases.map((x) => h("td", {}, niveauNaam(c, res[x.key]["seal_sov_" + k]))))))));
  const wettelijk = h("div", { class: "raster" }, h("table", {},
    h("thead", {}, h("tr", {}, h("th", {}, "Wet"), c.cases.map((x) => h("th", {}, x.label)))),
    h("tbody", {}, c.wetten.map((w) => h("tr", {}, h("th", {}, w.titel, h("span", { class: "meta" }, wetLink(w), ", " + w.artikel)),
      c.cases.map((x) => {
        const [tekst, cls] = WET_STATUS[res[x.key][w.var]];
        return h("td", {}, h("span", { class: "cel " + cls, style: "display:block;padding:8px;text-align:center" }, tekst),
          h("span", { class: "meta" }, wetUitleg(c, res[x.key], w)));
      }))))));
  const KSTATUS = { geraakt: ["out", "Conflict"], mogelijk: ["open", "Mogelijk"], niet: ["", "–"] };
  const relevantK = c.conflicten.filter((k) => c.cases.some((x) => res[x.key][k.var] !== "niet"));
  const conflictTabel = h("div", { class: "raster" }, h("table", {},
    h("thead", {}, h("tr", {}, h("th", {}, "Conflict"), c.cases.map((x) => h("th", {}, x.label)))),
    h("tbody", {}, relevantK.map((k) => h("tr", {},
      h("th", {}, k.id + " " + k.titel, h("span", { class: "meta" }, CONFLICT_TYPE[k.type][0] + " · " + k.botst)),
      c.cases.map((x) => {
        const st = res[x.key][k.var], [cls, tekst] = KSTATUS[st];
        return h("td", {}, h("span", { class: "cel " + cls, style: "display:block;padding:8px;text-align:center" }, tekst),
          st === "mogelijk" && h("span", { class: "meta" }, conflictOpen(c, res[x.key][k.var + "_reden"])));
      }))),
      h("tr", {}, h("th", {}, "Totaal"), c.cases.map((x) => {
        const n = (st) => c.conflicten.filter((k) => res[x.key][k.var] === st).length;
        return h("td", {}, h("strong", {}, n("geraakt") + " conflicten"), h("span", { class: "meta" }, n("mogelijk") + " mogelijk"));
      })))));
  const praktijk = h("section", { style: "display:flex;flex-direction:column;gap:12px" },
    h("h2", {}, "Getoetst aan de praktijk: HenT Amsterdam (TN-534511)"),
    h("p", {}, "Wat vroeg de gepubliceerde aanbesteding, en wat stelt de tool voor?"),
    h("div", { class: "raster" }, h("table", {},
      h("thead", {}, h("tr", {}, h("th", {}, "Onderwerp"), h("th", {}, "In de aanbesteding"), h("th", {}, "Voorstel van de tool"))),
      h("tbody", {}, PRAKTIJK.map(([a, b, t]) => h("tr", {}, h("th", {}, a), h("td", {}, b), h("td", {}, t)))))),
    h("p", { class: "hulp" }, "De jury vergelijkt de sets ook met de (niet-gedeelde) DACC-bibliotheek. SEAL-niveaus en profielen per case zijn aannames van het team."));
  main.replaceChildren(kop, h("div", { class: "raster" }, h("table", {}, thead, h("tbody", {}, rijen, totaal))), detail,
    h("h2", {}, "Wettelijk kader per case"),
    h("p", {}, "OpenFisca toetst per wet of hij geldt. Een eis die uit een wet volgt, neemt die uitkomst over, op elk SEAL-niveau."), wettelijk,
    h("h2", {}, "Conflicten per case"),
    h("p", {}, "OpenFisca toetst de conflictregels (stap 2b) tegen dezelfde antwoorden. De tool meldt het conflict; de inkoper besluit."), conflictTabel,
    h("h2", {}, "SEAL per doel, na de regels"), profiel, praktijk);
}

render();
try {
  res = await bereken(Object.fromEntries(c.cases.map((x) => [x.key, caseInvoer(x)])), uitvoerVariabelen(c));
  render();
} catch (e) { fout(main, e); }
