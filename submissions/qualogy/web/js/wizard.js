// De wizard voor de inkoper (en de informatiemanager). Alle uitkomsten komen van OpenFisca.
// Vier stappen zoals in de procesflow: 0 behoeftestelling, 1 SEAL bepalen, 2 engine, 3 eisenpakket.
// Elke stap is één scherm; de onderdelen in het navigatiepaneel springen naar een blok op dat scherm.
import { afgeleid, assen, behoefteVraag, bereken, beslisspoor, besluitTekst, bewaar, bronLink, caseNaam, caseStaat, CONFLICT_TYPE, LEGE_CASE, conflictOpen, conflictVraag,
         datum, details, download, fout, groepeer, h, inhoud, KEYS, link, mailto, markdown, niveauNaam, pakket, route,
         sealHerkomst, sealRegels, uitleg, uitvoerVariabelen, vraag, WET_STATUS, wegingen, wetLink, wetUitleg, wizardInvoer, wizardStaat, zichtbaar } from "./common.js";

const c = await inhoud();
let s = await wizardStaat();
let res = null;
let fouten = null;
let teller = 0;

// De schermen van de wizard, in volgorde. s.stap is de index (0 = rol kiezen).
const S = { START: 0, BEHOEFTE: 1, SEAL: 2, ENGINE: 3, PAKKET: 4, EXPORT: 5 };
const N = S.EXPORT;
// Opgeslagen staat van de vorige indeling (zeven schermen) omzetten naar deze.
if (s.flow !== 2) s = { ...s, flow: 2, stap: { 0: 0, 1: 1, 2: 1, 3: 2, 4: 2, 5: 4, 6: 5 }[s.stap] ?? 0 };

// De stappen van het proces in het navigatiepaneel links, met per stap Input, Wat gebeurt er, Output en Waarom.
const FASEN = [
  { nr: 0, titel: "Behoeftestelling", schermen: [S.BEHOEFTE],
    input: "Antwoorden van de inkoper, de business, de FG en de architect.",
    wat: "Elk antwoord zet een vlag. Onbekend blijft onbekend en komt terug als nog te bepalen. Vervolgvragen, en vragen die door eerdere antwoorden niet meer uitmaken, verbergt de tool.",
    output: "Vlaggen en afgeleide vlaggen (drempels, persoonsgegevens), en de functionele behoefte voor bovenaan het pakket.",
    waarom: "De vlaggen bepalen welke wetten, eisen en conflicten gelden." },
  { nr: 1, titel: "SEAL bepalen", schermen: [S.SEAL],
    input: "Vlaggen uit stap 0 (als voorstel), ATLAS-stelknoppen, DACC (eigen versie): kritikaliteit maal dataclassificatie.",
    wat: "ATLAS geeft het profiel (leidend), DACC (eigen versie, twee assen) controleert. Ondergrens SEAL-2. Daarna per SOV het minimum.",
    output: "Vastgesteld SEAL-niveau met motivering, en een minimum per SOV-1 tot en met SOV-8.",
    waarom: "De inkoper legt het niveau vast, niet de tool." },
  { nr: 2, titel: "Kaders", schermen: [S.ENGINE],
    input: "De vlaggen (stap 0), het SEAL-niveau en het minimum per SOV (stap 1), en de wetten.",
    wat: "2a het SEAL-niveau waarmee de tool rekent. 2b de wetten die van toepassing zijn, met de reden.",
    output: "Het SEAL-niveau en de wetten die gelden. De eisen die eruit volgen, en de conflicten, staan in het eisenpakket.",
    waarom: "Eerst het kader: welk niveau en welke wetten. Dan pas het pakket." },
  { nr: 3, titel: "Eisenpakket", schermen: [S.PAKKET, S.EXPORT],
    input: "De vlaggen, het minimum per SOV, de wetten die van toepassing zijn, de eisenbibliotheek en de conflictregels.",
    wat: "OpenFisca kiest de eisen die passen bij niveau en behoefte. Functionele eisen bovenaan, dan per SOV de knock-out, wettelijke eisen en de rest. Filter op soort, bron, SOV of conflicttype.",
    output: "Het eisenpakket (.md) en het beslisspoor (.json).",
    waarom: "Een jurist of de jury kan elke stap narekenen." },
];
const fase = (stap) => FASEN.find((f) => f.schermen.includes(stap)) || FASEN[0];
const stapnr = (stap, ...extra) => h("span", { class: "stapnr" }, ["Stap " + fase(stap).nr, fase(stap).titel, ...extra].join(" · "));

// De vragen van stap 0 per groep, zoals in de procesflow (behoefte.yaml).
const GROEPEN = Object.entries(c.behoefte.groepen).map(([nr, titel]) => ({ nr, titel, vragen: c.behoefte.vragen.filter((q) => q.nr.split(".")[0] === nr) }));

// Doet een vraag er nog toe (OpenFisca: vraag_<key>_relevant)? Zolang er nog niet gerekend is: ja.
const relevant = (q) => !q.relevant || !res || res[q.relevant];
const beantwoord = (q) => q.type === "bedrag" ? [s.scope.contractwaarde, s.scope.looptijd_jaren].some((x) => x !== undefined && x !== null && x !== "")
  : q.type === "tekst" ? !!((s.functioneel || {})[q.key] || "").trim() : !!s.scope[q.key] && s.scope[q.key] !== "onbekend";
// Verborgen: een vervolgvraag zonder het juiste antwoord op de hoofdvraag, of een open vraag die door eerdere antwoorden
// niet meer uitmaakt. Een beantwoorde vraag blijft staan, zodat je hem kunt wijzigen.
const verborgen = (q) => !zichtbaar(q, s.scope) || (!relevant(q) && !beantwoord(q));

// Naar het scherm en het blok waar de vraag staat die een feit zet; is die nog verborgen, dan naar de hoofdvraag.
function naarVraag(key) {
  if (afgeleid(c, key)) return { stap: S.SEAL, anker: "blok-1a" };
  const q = behoefteVraag(c, c.vragen.find((f) => f.key === key)?.vraag || key);
  if (!q) return { stap: S.BEHOEFTE };
  const hoofd = !zichtbaar(q, s.scope) && Object.keys(q.als)[0];
  return { stap: S.BEHOEFTE, anker: "vraag-" + (hoofd || q.key) };
}
const LAAG = { wet: "Wet (ondergrens)", contractvoorwaarden: "Contractvoorwaarden", normen: "Normen en kaders", classificatie: "Uit de classificatie (ATLAS)" };

// Waar het scherm na een klik in het paneel naartoe scrolt, en welk onderdeel daar actief is.
let scrollDoel = null;
const actief = {};

async function herbereken() {
  const nr = ++teller;
  try {
    const r = await bereken({ i: wizardInvoer(c, s) }, uitvoerVariabelen(c));
    if (nr !== teller) return;
    res = r.i;
    fouten = null;
  } catch (e) { fouten = e; }
  render();
}

function zet(patch, opnieuw = true) {
  s = { ...s, ...patch };
  bewaar(KEYS.WIZARD_KEY, s);
  render();
  if (opnieuw) herbereken();
}

// Naar een ander scherm, en eventueel naar een blok op dat scherm.
function ga({ anker, ...patch }) {
  scrollDoel = anker || null;
  if (anker) actief[patch.stap ?? s.stap] = anker;
  zet({ open: null, ...patch }, false);
  if (anker) requestAnimationFrame(() => { document.getElementById(anker)?.scrollIntoView({ behavior: "smooth", block: "start" }); scrollDoel = null; });
  else window.scrollTo({ top: 0 });
}

function pil(gekozen, waarde, label, kies) {
  return h("button", { type: "button", class: "pil", role: "radio", "aria-checked": String(gekozen === waarde), onclick: kies }, label);
}

function ioww(f) {
  return h("div", { class: "ioww" }, [["Input", f.input], ["Wat gebeurt er", f.wat], ["Output", f.output], ["Waarom", f.waarom]]
    .map(([kop, tekst]) => h("div", {}, h("strong", {}, kop), h("span", {}, tekst))));
}

function kop(stap, titel, lead) {
  return h("div", { style: "display:flex;flex-direction:column;gap:8px" },
    stapnr(stap), h("h1", {}, titel), lead && h("p", { class: "lead" }, lead), ioww(fase(stap)));
}

function blok(id, titel, ...inhoud_) {
  return h("section", { class: "blok", id, "aria-labelledby": id + "-kop" }, h("h2", { id: id + "-kop" }, titel), ...inhoud_);
}

// --- Navigatiepaneel --------------------------------------------------------

// Een korte uitkomst per stap, onder de titel in het paneel.
function samenvatting(f, g) {
  if (f.nr === 0) {
    const onbekend = c.behoefte.vragen.filter((q) => q.type === "keuze" && !verborgen(q) && !beantwoord(q)).length;
    return onbekend ? onbekend + " vragen nog onbekend" : "Alle vragen beantwoord";
  }
  if (!res) return "";
  if (f.nr === 1) return niveauNaam(c, res.seal_gebruikt) + (res.seal_herkomst === "vastgelegd" ? "" : " · " + res.seal_herkomst);
  if (f.nr === 2) return c.wetten.filter((w) => res[w.var] === "van_toepassing").length + " wetten van toepassing";
  const k = pakket(c, s, res, g).conflicten.geraakt.length;
  return g.in.length + " wel · " + g.open.length + " te doen" + (k ? " · " + k + " conflicten" : "");
}

function subItem(stap, label, anker, aantal) {
  const huidig = s.stap === stap && (actief[stap] || null) === anker;
  return h("li", {}, h("button", { type: "button", "aria-current": huidig ? "true" : null, onclick: () => ga({ stap, anker }) },
    h("span", {}, label), aantal !== undefined && h("span", { class: "aantal" }, aantal)));
}

function subnav(f, g) {
  if (f.nr === 0) {
    return h("ol", { class: "sub" }, GROEPEN.map((x) => subItem(S.BEHOEFTE, x.nr + ". " + x.titel, "groep-" + x.nr)),
      subItem(S.BEHOEFTE, "Vlaggen", "blok-vlaggen"));
  }
  if (f.nr === 1) {
    return h("ol", { class: "sub" }, [["blok-1a", "1a ATLAS"], ["blok-1b", "1b DACC-matrix"], ["blok-1c", "1c Vastleggen"], ["blok-1d", "1d Minimum per SOV"]]
      .map(([id, label]) => subItem(S.SEAL, label, id)));
  }
  const p = res && g ? pakket(c, s, res, g) : null;
  if (f.nr === 2) {
    return h("ol", { class: "sub" },
      subItem(S.ENGINE, "2a SEAL-niveau", "blok-2a"),
      subItem(S.ENGINE, "2b Wetten", "blok-2b", res ? c.wetten.filter((w) => res[w.var] === "van_toepassing").length : undefined));
  }
  return h("ol", { class: "sub" },
    pakketSecties(p).map((x) => subItem(S.PAKKET, x.titel, x.id, x.aantal)),
    h("li", {}, h("button", { type: "button", "aria-current": s.stap === S.EXPORT ? "true" : null, onclick: () => ga({ stap: S.EXPORT }) }, h("span", {}, "Export"))));
}

function paneel() {
  const el = document.getElementById("stappen");
  el.replaceChildren();
  document.body.classList.toggle("met-paneel", s.stap > 0);
  if (s.stap === 0) return;
  const huidig = fase(s.stap);
  const g = res ? groepeer(c, res) : null;
  el.append(h("nav", { class: "paneel", "aria-label": "Waar je bent in het proces" },
    caseKiezer(),
    h("span", { class: "paneel-kop" }, "Waar ben je?"),
    h("ol", {}, FASEN.map((f) => {
      const status = f === huidig ? "nu" : f.nr < huidig.nr ? "klaar" : "";
      const sam = f.nr <= huidig.nr ? samenvatting(f, g) : "";
      return h("li", { class: status },
        h("button", { type: "button", class: "fase", "aria-current": f === huidig ? "step" : null, onclick: () => ga({ stap: f.schermen[0] }) },
          h("span", { class: "bol", "aria-hidden": "true" }, status === "klaar" ? "✓" : String(f.nr)),
          h("span", { class: "tekst" },
            h("span", { class: "nr" }, "Stap " + f.nr, status === "klaar" && h("span", { class: "visueel-verborgen" }, " (klaar)")),
            h("strong", {}, f.titel),
            sam && h("span", { class: "samenvatting" }, sam))),
        f === huidig && subnav(f, g));
    }))));
}

// Een voorbeeldcase laden: de antwoorden van de case, op het scherm waar je bent (of stap 0 vanaf de start).
function laadCase(key, stap = s.stap || S.BEHOEFTE) {
  const x = key === LEGE_CASE.key ? LEGE_CASE : c.cases.find((y) => y.key === key);
  if (!x) return;
  scrollDoel = null;
  zet(caseStaat(x, { stap, rol: s.rol || "inkoper", flow: 2 }));
  window.scrollTo({ top: 0 });
}

// Bovenaan het paneel: welke voorbeeldcase is geladen, en een andere kiezen.
function caseKiezer() {
  return h("label", { class: "case-kiezer" }, h("span", { class: "paneel-kop" }, "Voorbeeldcase"),
    h("select", { onchange: (e) => laadCase(e.target.value) },
      h("option", { value: LEGE_CASE.key, selected: !c.cases.some((x) => x.key === s.caseKey) }, LEGE_CASE.label),
      c.cases.map((x) => h("option", { value: x.key, selected: x.key === s.caseKey }, x.label))));
}

function start() {
  return h("section", { style: "display:flex;flex-direction:column;gap:24px" },
    h("div", { style: "display:flex;flex-direction:column;gap:8px" },
      h("h1", { class: "groot" }, "Welke eisen passen bij jouw inkoop?"),
      h("p", { class: "lead" }, "In ongeveer vijf minuten krijg je de eisen voor digitale autonomie die bij je aanbesteding passen, met bron en uitleg. Wat je kunt weglaten, krijg je ook: met de reden erbij.")),
    h("ol", { class: "proces" }, FASEN.map((f) => h("li", {}, h("span", { class: "bol" }, String(f.nr)), f.titel))),
    h("h2", {}, "Wat is je rol?"),
    h("div", { class: "rollen" },
      h("button", { type: "button", class: "rol", onclick: () => ga({ stap: S.BEHOEFTE, rol: "inkoper" }) },
        h("strong", {}, "Ik ben inkoper"), h("span", {}, "Ik wil eisen en gunningscriteria die ik in mijn bestek kan zetten."), h("span", { class: "start" }, "Start ›")),
      h("button", { type: "button", class: "rol", onclick: () => ga({ stap: S.BEHOEFTE, rol: "im" }) },
        h("strong", {}, "Ik ben informatiemanager"), h("span", {}, "Ik bepaal hoe soeverein een systeem moet zijn, met de stelknoppen van ATLAS."), h("span", { class: "start" }, "Start ›"))),
    h("h2", {}, "Of begin met een voorbeeld"),
    h("p", { class: "hulp" }, "Vier inkopen uit de challenge, met de antwoorden al ingevuld. Je kunt alles daarna aanpassen."),
    h("div", { class: "rollen cases" }, c.cases.map((x) =>
      h("button", { type: "button", class: "rol", onclick: () => laadCase(x.key, S.BEHOEFTE) },
        h("strong", {}, x.label), h("span", {}, x.name + " · " + niveauNaam(c, x.seal)), h("span", { class: "start" }, "Laad ›")))));
}

// --- Stap 0: behoeftestelling -----------------------------------------------

const geld = (n) => "€ " + Number(n).toLocaleString("nl-NL");
const JN = { ja: "ja", nee: "nee", onbekend: "nog onbekend" };

// Het antwoordveld bij een vraag: keuzes, vrije tekst of bedrag en looptijd.
function antwoordVeld(q) {
  if (q.type === "tekst") {
    const f = s.functioneel || {};
    return h("textarea", { rows: 2, "aria-labelledby": "vraag-" + q.key + "-tekst",
      onchange: (e) => zet({ functioneel: { ...f, [q.key]: e.target.value } }, false) }, f[q.key] || "");
  }
  if (q.type === "bedrag") {
    const veld = (k, label, stap) => h("label", { class: "bedrag-veld" }, h("span", {}, label),
      h("input", { type: "number", min: 0, step: stap, value: s.scope[k] ?? "", inputmode: "decimal",
        onchange: (e) => zet({ scope: { ...s.scope, [k]: e.target.value === "" ? null : Number(e.target.value) } }) }));
    return [h("div", { class: "bedrag" }, veld("contractwaarde", "Contractwaarde in euro", 1000), veld("looptijd_jaren", "Looptijd in jaren", 0.5)),
      res && h("span", { class: "hulp" }, "Europese drempel: " + JN[res.boven_europese_drempel] + " · FSR-drempel: " + JN[res.raming_boven_fsr] +
        " · langer dan " + "4 jaar: " + JN[res.langlopend] + (s.scope.contractwaarde ? " (" + geld(s.scope.contractwaarde) + ")" : ""))];
  }
  const kies = (w) => zet({ scope: { ...s.scope, [q.key]: s.scope[q.key] === w ? undefined : w } });
  return h("div", { class: "pillen", role: "radiogroup", "aria-labelledby": "vraag-" + q.key + "-tekst" },
    q.options.map((o) => pil(s.scope[q.key], o.naam, o.label, () => kies(o.naam))),
    q.onbekend && pil(s.scope[q.key], "onbekend", "onbekend", () => kies("onbekend")));
}

// Eén vraag als rij: nummer, vraag met antwoord, en wie het weet met de vlag die hij zet.
function vraagRij(q) {
  const t = s.toelichting || {};
  return h("div", { class: "vraagrij", id: "vraag-" + q.key },
    h("span", { class: "nr" }, q.nr),
    h("div", { class: "vraag" },
      h("span", { id: "vraag-" + q.key + "-tekst", class: "vraagtekst" }, q.label),
      q.hint && h("span", { class: "hulp" }, q.hint),
      antwoordVeld(q),
      q.toelichting && h("input", { type: "text", class: "toelichting", placeholder: q.toelichting, "aria-label": q.toelichting + " bij " + q.nr,
        value: t[q.key] || "", onchange: (e) => zet({ toelichting: { ...t, [q.key]: e.target.value } }, false) }),
      !relevant(q) && h("span", { class: "hulp stil" }, "Verandert de uitkomst niet meer, door je andere antwoorden.")),
    h("div", { class: "zij" },
      h("span", { class: "wie" }, q.wie),
      q.feiten ? h("span", { class: "vlagnaam" }, "vlag: " + q.feiten.join(", ")) : h("span", { class: "wie" }, "geen vlag, functionele waarde"),
      q.extra && h("span", { class: "wie" }, "niet in de procesflow, wel nodig voor een eis")));
}

function groepBlok(x) {
  const zicht = x.vragen.filter((q) => !verborgen(q));
  const weg = x.vragen.length - zicht.length;
  return h("section", { class: "groep-blok", id: "groep-" + x.nr, "aria-labelledby": "groep-" + x.nr + "-kop" },
    h("h2", { id: "groep-" + x.nr + "-kop" }, x.nr + ". " + x.titel),
    h("div", { class: "groep" }, zicht.map(vraagRij),
      weg > 0 && h("span", { class: "hulp verborgen-noot" }, weg === 1 ? "1 vervolgvraag is verborgen: die doet er nu niet toe."
        : weg + " vervolgvragen zijn verborgen: die doen er nu niet toe.")));
}

// Wat de engine nu ziet: de vlaggen zoals OpenFisca ze uit de antwoorden afleidt.
function vlaggen() {
  const lijst = [...c.vragen.map((q) => q.key), "boven_europese_drempel"];
  return h("section", { class: "vlaggen-paneel", id: "blok-vlaggen", "aria-live": "polite" },
    h("h2", {}, "Vlaggen die de engine nu ziet"),
    !res ? h("span", { class: "laden" }, "Rekenen…") : h("div", { class: "vlaggen" }, lijst.map((k) => {
      const a = res[k] ?? "onbekend";
      const stil = k in res && res["vraag_" + k + "_relevant"] === false;
      return h("span", { class: "vlag " + (a === "onbekend" ? "onbekend" : a === "nee" ? "nee" : "ja") + (stil ? " stil" : ""), title: vraag(c, k).label },
        k + " = " + a);
    })),
    h("span", { class: "hulp" }, "Groen: ja of een waarde · grijs: nee · geel: nog onbekend · doorgestreept: doet er nu niet toe."));
}

function behoefte() {
  const g = res ? groepeer(c, res) : null;
  return h("section", { class: "kaart groot" },
    kop(S.BEHOEFTE, "Wat koop je in?"),
    GROEPEN.map(groepBlok),
    vlaggen(),
    h("div", { class: "teller", "aria-live": "polite" }, g
      ? ["Tot nu toe: ", h("strong", {}, g.in.length), " in je bestek · ", h("strong", {}, g.open.length), " te doen · ", h("strong", {}, g.uit.length), " niet nodig"]
      : "Rekenen…"));
}

// --- Stap 1: SEAL bepalen ---------------------------------------------------

const ATLAS = c.atlas;
const atlasStaat = () => s.atlas || {};
const zetAtlas = (patch) => zet({ atlas: { ...atlasStaat(), ...patch } });

function afgeleidUitkomst() {
  if (!res) return "";
  const s2 = (x) => (x ? x + " van 5" : "onbekend");
  return "Proces " + res.proceskritikaliteit.replace("_", " ") + " · beschikbaarheid " + s2(res.beschikbaarheid) +
    " · integriteit " + s2(res.integriteit) + " · vertrouwelijkheid " + res.vertrouwelijkheid.replace("_", " ");
}

// Eén stelknop: vier standen, de stand van het voorstel gemarkeerd. Zonder keuze rekent OpenFisca met het voorstel.
function stelknop(k) {
  const gekozen = atlasStaat()[k.id] || 0;
  const stand = res ? res["atlas_" + k.id] : gekozen;
  const voorstel = res ? res["atlas_" + k.id + "_voorstel"] : 0;
  return h("fieldset", { class: "knop-atlas" },
    h("legend", {}, h("strong", {}, k.titel), h("span", { class: "sovtag" }, k.dimensie)),
    h("span", {}, k.vraag),
    h("details", {}, h("summary", {}, "Hulpvragen"), h("span", { class: "hulp" }, k.hulp)),
    h("div", { class: "standen", role: "radiogroup", "aria-label": k.titel }, [1, 2, 3, 4].map((n) =>
      h("button", { type: "button", class: "stand" + (n === voorstel ? " voorstel" : ""), role: "radio", "aria-checked": String(stand === n),
        title: k.standen[n - 1], onclick: () => zetAtlas({ [k.id]: gekozen === n ? 0 : n }) },
        h("strong", {}, String(n)), h("span", {}, ATLAS.standen[n - 1]), n === voorstel ? h("span", { class: "meta" }, "voorstel") : null))),
    h("span", { class: "hulp" }, stand ? "Stand " + stand + (gekozen ? "" : " (voorstel)") + ": " + k.standen[stand - 1]
      : "Nog geen stand. Kies er een, of beantwoord in stap 0 de vragen die een voorstel geven."));
}

// 1a: ATLAS, de leidende route.
function atlasBlok() {
  const a = atlasStaat();
  const open = ATLAS.knoppen.filter((k) => !a[k.id] && res && res["atlas_" + k.id + "_voorstel"]);
  return blok("blok-1a", "1a " + ATLAS.naam + " (leidend)",
    h("p", { class: "hulp" }, "Zet de zes stelknoppen. De vlaggen uit stap 0 doen per knop een voorstel; jij beslist."),
    s.rol === "inkoper" && h("div", { class: "uitleg" },
      h("span", {}, "Deze knoppen zet meestal de informatiemanager. Weet je het niet, vraag het dan na; je kunt alvast verder met de voorstellen.")),
    h("fieldset", {}, h("legend", {}, h("strong", {}, ATLAS.kroonjuweel.titel)),
      h("span", { class: "hulp" }, ATLAS.kroonjuweel.vraag),
      h("div", { class: "pillen", role: "radiogroup" },
        [["ja", "Ja"], ["nee", "Nee"], ["", "Weet ik niet"]].map(([w, l]) => pil(a.kj || "", w, l, () => zetAtlas({ kj: w }))))),
    h("button", { type: "button", class: "knop wit klein", style: "align-self:flex-start", disabled: !open.length || null,
      onclick: () => zetAtlas(Object.fromEntries(open.map((k) => [k.id, res["atlas_" + k.id + "_voorstel"]]))) },
      "Alle voorstellen overnemen"),
    ATLAS.knoppen.map(stelknop),
    h("div", { class: "info", "aria-live": "polite" }, h("strong", {}, "Uitkomst van ATLAS"),
      res ? [h("span", {}, res.atlas_profiel ? "Profiel " + res.atlas_profiel + ": " + niveauNaam(c, res.seal_route_atlas) + ". " + res.atlas_profiel_reden
                                             : res.atlas_profiel_reden),
             h("span", { class: "hulp" }, afgeleidUitkomst()),
             h("span", { class: "hulp" }, c.afgeleid.map((x) => x.short + ": " + String(res[x.key]).replace("onbekend", "nog onbekend")).join(" · ") +
               " (bepaalt eisen zoals uitwijk en audittrail)")] : h("span", { class: "laden" }, "Rekenen…")));
}

// Waarom stap 0 een kritikaliteit of dataclassificatie voorstelt (de uitkomst zelf komt van OpenFisca).
const DACC_REDEN = { kritiek_proces: "het proces is kritiek", kritieke_entiteit: "je organisatie is een kritieke entiteit",
  hoge_burgerimpact: "uitval raakt inwoners of ketens snel", zeer_gevoelig: "er zijn bijzondere of geheime gegevens" };

function daccReden(as) {
  if (as === "k") return res.dacc_k_voorstel_reden ? "K" + res.dacc_k_voorstel + ", want " + DACC_REDEN[res.dacc_k_voorstel_reden] + "." : "K2: geen antwoord in de behoeftestelling wijst op meer.";
  if (!res.dacc_d_voorstel) return "nog geen: beantwoord de vraag over persoonsgegevens.";
  if (res.dacc_d_voorstel_reden === "zeer_gevoelig") return "D4, want " + DACC_REDEN.zeer_gevoelig + ".";
  return res.dacc_d_voorstel === 3 ? "D3, want er zijn persoonsgegevens." : "D2, want er zijn geen persoonsgegevens.";
}

// De twee DACC-vragen: kritikaliteit en dataclassificatie. Zonder keuze geldt het voorstel uit stap 0; nog eens klikken
// op je keuze zet hem terug naar het voorstel.
const DACC_VRAAG = { k: "Hoe kritiek is de voorziening? (kritikaliteit)", d: "Hoe gevoelig zijn de gegevens? (dataclassificatie)" };

function daccVraag(as) {
  const lijst = as === "k" ? c.seal_routes.kritikaliteit : c.seal_routes.data;
  const gekozen = (s.dacc || {})[as] || "";
  const voorstel = res["dacc_" + as + "_voorstel"];
  const huidig = res["dacc_" + as];
  const zetAs = (w) => zet({ dacc: { ...(s.dacc || {}), [as]: gekozen === w ? "" : w } });
  return h("fieldset", { class: "knop-atlas" },
    h("legend", {}, h("strong", {}, DACC_VRAAG[as])),
    h("div", { class: "standen", role: "radiogroup", "aria-label": DACC_VRAAG[as] }, [1, 2, 3, 4].map((n) => {
      const w = as + n, x = lijst[w];
      return h("button", { type: "button", class: "stand" + (n === voorstel ? " voorstel" : ""), role: "radio", "aria-checked": String(huidig === n),
        title: x.omschrijving, onclick: () => zetAs(w) },
        h("strong", {}, as.toUpperCase() + n), h("span", {}, x.naam), n === voorstel ? h("span", { class: "meta" }, "voorstel") : null);
    })),
    h("span", { class: "hulp" }, gekozen ? "Gekozen: " + lijst[gekozen].omschrijving : "Voorstel uit stap 0: " + daccReden(as)));
}

// De eigen DACC-matrix: klik op een vakje om K en D te kiezen. Zonder keuze geldt het voorstel uit stap 0.
function matrixTabel() {
  const m = c.seal_routes.matrix;
  const gekozen = !!(s.dacc?.k || s.dacc?.d);
  const vak = (k, d) => {
    const n = Math.max(m[k][d], c.seal_routes.ondergrens);
    const hier = res.dacc_k === k && res.dacc_d === d;
    return h("td", { class: "vak" }, h("button", { type: "button", class: "vak", "aria-pressed": String(hier),
      "aria-label": "K" + k + " en D" + d + ": SEAL-" + n, onclick: () => zet({ dacc: { k: "k" + k, d: "d" + d } }) },
      "SEAL-" + n, hier ? h("span", { class: "meta" }, gekozen ? "gekozen" : "voorstel") : null));
  };
  return h("div", { class: "raster" }, h("table", { class: "matrix" },
    h("caption", { class: "visueel-verborgen" }, "DACC-matrix (eigen versie): SEAL-niveau per kritikaliteit en dataclassificatie"),
    h("thead", {}, h("tr", {}, h("th", {}, ""), [1, 2, 3, 4].map((d) => h("th", { scope: "col", title: c.seal_routes.data["d" + d].omschrijving }, "D" + d, h("span", { class: "meta" }, c.seal_routes.data["d" + d].naam))))),
    h("tbody", {}, [1, 2, 3, 4].map((k) => h("tr", {},
      h("th", { scope: "row", title: c.seal_routes.kritikaliteit["k" + k].omschrijving }, "K" + k, h("span", { class: "meta" }, c.seal_routes.kritikaliteit["k" + k].naam)),
      [1, 2, 3, 4].map((d) => vak(k, d)))))));
}

// 1b: de eigen DACC-matrix als controle op ATLAS.
function daccBlok() {
  const titel = "1b DACC (eigen versie, controle)";
  if (!res) return blok("blok-1b", titel, h("span", { class: "laden" }, "Rekenen…"));
  const gekozen = !!(s.dacc?.k || s.dacc?.d);
  return blok("blok-1b", titel,
    h("p", { class: "hulp" }, "Twee assen: kritikaliteit (K1-K4) maal dataclassificatie (D1-D4). Eigen benadering van de DACC-matrix, als controle op ATLAS. ",
      "De echte DACC-tool staat op Alkemio en zit niet in deze tool."),
    daccVraag("k"), daccVraag("d"),
    matrixTabel(),
    gekozen && h("button", { type: "button", class: "linkknop", style: "align-self:flex-start", onclick: () => zet({ dacc: {} }) }, "Terug naar het voorstel"),
    h("span", { class: "hulp" }, "Eigen matrix van het team, nog niet getoetst. Komt de matrix lager uit dan SEAL-" +
      c.seal_routes.ondergrens + ", dan geldt SEAL-" + c.seal_routes.ondergrens + " (de ondergrens uit de procesflow)."));
}

// ATLAS en DACC naast elkaar: wat elke route voorstelt.
function duo() {
  if (!res) return null;
  const vak = (id, n, regel) => h("div", { class: "duo-vak" + (route(c, id).rol === "leidend" ? " leidend" : "") },
    h("span", { class: "meta" }, route(c, id).naam + " · " + route(c, id).rol),
    h("strong", {}, n ? "SEAL-" + n + " " + c.niveaus[n] : "Nog niet te bepalen"), h("span", { class: "hulp" }, regel));
  return h("div", { class: "duo" },
    vak("atlas", res.seal_route_atlas, res.atlas_profiel ? "Profiel " + res.atlas_profiel + ". " + res.atlas_profiel_reden : res.atlas_profiel_reden),
    vak("dacc", res.seal_route_dacc, assen(c, res.dacc_k, res.dacc_d)));
}

// 1c: het niveau vastleggen, met motivering waar nodig.
function vastleggenBlok() {
  const opties = [1, 2, 3, 4, 0];
  const voorstel = res?.seal_voorstel || 0;
  return blok("blok-1c", "1c Vastleggen door de inkoper",
    duo(),
    res && h("div", { class: res.seal_routes_verschil === "gelijk" ? "info" : "let-op", "aria-live": "polite" },
      h("span", {}, c.seal_routes.verschil[res.seal_routes_verschil])),
    h("p", { class: "hulp" }, "Hoe hoger het niveau, hoe minder invloed van buiten de EU er mag zijn. ",
      h("button", { type: "button", class: "linkknop", "aria-expanded": String(s.hulp), onclick: () => zet({ hulp: !s.hulp }, false) }, "Wat betekenen de niveaus?")),
    s.hulp && h("div", { class: "uitleg" },
      h("span", {}, "Het niveau komt uit het EU Cloud Sovereignty Framework (SEAL)."),
      h("span", {}, [1, 2, 3, 4].map((n, i) => [i ? " · " : "", h("strong", {}, c.niveaus[n]), ": " + c.niveau_uitleg[n]]))),
    h("div", { class: "niveaus", role: "radiogroup", "aria-label": "SEAL-niveau vastleggen" }, opties.map((n) =>
      h("button", { type: "button", class: "niveau", role: "radio", "aria-checked": String(s.seal === n), onclick: () => zet({ seal: n }) },
        h("strong", {}, n ? c.niveaus[n] : "Nog niet"), h("span", {}, n ? "SEAL-" + n + (n === voorstel ? " · voorstel" : "") : "vraag na")))),
    s.seal && res?.seal_route_atlas && s.seal !== res.seal_route_atlas
      ? h("div", { class: "let-op" }, h("span", {}, h("strong", {}, "Afwijking van ATLAS (SEAL-" + res.seal_route_atlas + "). "), "Motiveer je keuze hieronder.")) : null,
    res?.seal_motivering_nodig && h("label", { class: "besluit-veld" },
      h("span", {}, h("strong", {}, "Motivering "), "(verplicht als het niveau afwijkt van ATLAS of de matrix). ", s.seal && voorstel && s.seal !== voorstel
        ? "Je legt een ander niveau vast dan het voorstel (" + niveauNaam(c, voorstel) + "). Waarom?"
        : "ATLAS en de matrix komen verschillend uit. Waarom kies je dit niveau?"),
      h("textarea", { rows: 3, onchange: (e) => zet({ sealMotivering: e.target.value }, false) }, s.sealMotivering || "")),
    s.seal === 0 && h("div", { class: "let-op" },
      h("span", {}, voorstel
        ? ["Je kunt alvast verder: de tool rekent met het voorstel, ", h("strong", {}, niveauNaam(c, voorstel)), ". Leg het vast zodra het zeker is, eventueel na overleg met de informatiemanager."]
        : ["Geen van de routes kan al iets voorstellen. Je kunt alvast verder: de tool rekent dan met ",
           h("strong", {}, c.niveaus[c.parameters.seal_bij_onbekend]), " en zet dit als aanname in de export."]),
      h("a", { class: "knop wit klein", href: mailto("Welk SEAL-niveau heeft dit systeem?",
        "Hoi,\n\nVoor een aanbesteding wil ik weten welk SEAL-niveau (EU Cloud Sovereignty Framework) bij dit systeem hoort. Kun jij dat bepalen, met de stelknoppen van ATLAS?\n\nDank je!") }, "Stuur door")));
}

// 1d: het minimum per SOV, standaard uit het niveau en ATLAS, per doel aan te passen met motivering.
function sovMinimumBlok() {
  const titel = "1d Minimum per SOV";
  if (!res) return blok("blok-1d", titel, h("span", { class: "laden" }, "Rekenen…"));
  const basis = res.seal_gebruikt;
  const min = s.sovMin || {}, mot = s.sovMotivering || {};
  const waarom = (k) => {
    const std = res["seal_sov_" + k + "_standaard"];
    const winnaar = std !== basis && c.regels.find((r) => res[r.var] && r.doelen[k] === std);
    return winnaar ? (std > basis ? "↑ omdat " : "↓ omdat ") + winnaar.omdat : "volgt het algemene niveau";
  };
  const kies = (k, w) => zet({ sovMin: { ...min, [k]: w === "" ? null : Number(w) } });
  return blok("blok-1d", titel,
    h("p", { class: "hulp" }, "Per soevereiniteitsdoel geldt een minimum. De standaard volgt uit het niveau en ATLAS; wijk je af, motiveer dat dan. ",
      "Het minimum bepaalt welke eisen in je bestek komen en is de knock-out per SOV. SEAL-0 betekent: geen minimum en geen knock-out."),
    h("div", { class: "raster" }, h("table", {},
      h("caption", { class: "visueel-verborgen" }, "Minimum-SEAL per soevereiniteitsdoel"),
      h("thead", {}, h("tr", {}, h("th", {}, "Doel"), h("th", {}, "Weging"), h("th", {}, "Standaard"), h("th", {}, "Minimum"))),
      h("tbody", {}, Object.keys(c.doelen).map((k) => {
        const sov = c.seal_routes.sov[k] || {};
        return h("tr", {},
          h("th", { scope: "row" }, "SOV-" + k + " " + c.doelen[k], h("span", { class: "meta" }, sov.beoordeeld_op || "")),
          h("td", {}, sov.weging ? sov.weging + "%" : ""),
          h("td", {}, niveauNaam(c, res["seal_sov_" + k + "_standaard"]), h("span", { class: "meta" }, waarom(k))),
          h("td", {},
            h("select", { "aria-label": "Minimum voor SOV-" + k, onchange: (e) => kies(k, e.target.value) },
              ["", 0, 1, 2, 3, 4].map((n) => h("option", { value: n, selected: String(min[k] ?? "") === String(n) },
                n === "" ? "Standaard" : n === 0 ? "SEAL-0: geen minimum" : "SEAL-" + n + " " + c.niveaus[n]))),
            min[k] != null ? h("label", { class: "besluit-veld", style: "margin-top:6px" }, h("span", { class: "meta" }, "Motivering"),
              h("textarea", { rows: 2, onchange: (e) => zet({ sovMotivering: { ...mot, [k]: e.target.value } }, false) }, mot[k] || "")) : null));
      })))));
}

// Onderaan stap 1, rechts: het SEAL-niveau waarmee de tool verder rekent (zoals de uitkomst in de procesflow).
function sealUitkomst() {
  if (!res) return null;
  const kop = { vastgelegd: "Vastgesteld SEAL-niveau", voorstel: "Voorstel, nog niet vastgelegd", aanname: "Aanname, nog niet vastgelegd" }[res.seal_herkomst];
  const afwijkend = Object.keys(c.doelen).filter((k) => res["seal_sov_" + k] !== res.seal_gebruikt);
  return h("div", { class: "seal-uitkomst", "aria-live": "polite" },
    h("span", { class: "meta" }, kop),
    h("strong", {}, "SEAL-" + res.seal_gebruikt + " " + c.niveaus[res.seal_gebruikt]),
    h("span", { class: "hulp" }, sealHerkomst(c, res) + "."),
    h("span", { class: "hulp" }, afwijkend.length ? "Minimum per SOV wijkt af bij " + afwijkend.map((k) => "SOV-" + k).join(", ") + "."
      : "Elk doel volgt dit niveau."),
    res.seal_herkomst !== "vastgelegd" && h("button", { type: "button", class: "linkknop", style: "align-self:flex-start",
      onclick: () => ga({ stap: S.SEAL, anker: "blok-1c" }) }, "Leg het niveau vast"));
}

function seal() {
  return h("section", { class: "kaart" },
    kop(S.SEAL, "Hoe soeverein moet dit systeem zijn?"),
    h("div", { class: "tweekolom" }, atlasBlok(), daccBlok()), vastleggenBlok(), sovMinimumBlok(), sealUitkomst());
}

// --- Stap 2: kaders -----------------------------------------------------------

function waarschuwing(eis) {
  for (const w of c.waarschuwingen) if (res["waarschuwing_" + w.id] && w.tekst[eis.id]) return w.tekst[eis.id];
  return "";
}

// Eén eis als uitklapbare kaart, met waarom wel, niet of nog open.
function eisKaart({ eis, reden }, status) {
  const open = s.open === eis.id;
  const w = status === "opgenomen" ? waarschuwing(eis) : "";
  const [badge, cls] = status === "open" ? ["Te doen", "todo"] : status === "weggelaten" ? ["Vervalt", "niet"]
    : eis.laag === "wet" ? ["Ondergrens", "eis"] : eis.type === "eis" ? ["Knock-out", "eis"] : ["Gunning", "gunning"];
  const waarom = { open: "Waarom nog open: ", opgenomen: "Waarom wel: ", weggelaten: "Waarom niet: " }[status];
  const tab = { open: "open", opgenomen: "in", weggelaten: "out" }[status];
  return h("div", { class: "item" },
    h("button", { type: "button", "aria-expanded": String(open), onclick: () => zet({ open: open ? null : eis.id }, false) },
      h("span", { class: "badge " + cls }, badge), eis.wet && h("span", { class: "badge wet" }, "Wet"), h("strong", {}, eis.title),
      (eis.sov || []).map((k) => h("span", { class: "sovtag" }, "SOV-" + k)),
      w && h("span", { class: "badge onderbouw" }, "Onderbouw"), h("span", { class: "chev", "aria-hidden": "true" }, open ? "▲" : "▼")),
    h("div", { class: "body" },
      h("span", { class: "waarom " + tab }, h("strong", {}, waarom), uitleg(c, res, eis, status, reden)),
      open && status === "opgenomen" && h("span", {}, eis.text),
      open && h("span", { class: "meta" }, "Bron: ", bronLink(eis), status === "weggelaten" ? " · Komt mee in de verantwoording van je export." : ""),
      open && status === "opgenomen" && details(eis).map(([k, v]) => h("span", { class: "meta" }, h("strong", {}, k + ": "), v)),
      open && w && h("span", { class: "waarschuwing" }, w),
      status === "open" && h("button", { type: "button", class: "knop klein", style: "align-self:flex-start",
        onclick: () => ga(naarVraag(reden)) }, afgeleid(c, reden) ? "Naar ATLAS" : "Beantwoord nu")));
}

// 2a: het SEAL-niveau waarmee de tool rekent, en het minimum per SOV (vastgelegd in stap 1).
function sealBlok() {
  const n = res.seal_gebruikt;
  const afwijkend = Object.keys(c.doelen).filter((k) => res["seal_sov_" + k] !== n);
  return blok("blok-2a", "2a SEAL-niveau",
    h("div", { class: "duo" },
      h("div", { class: "duo-vak leidend" }, h("span", { class: "meta" }, "Algemeen niveau"),
        h("strong", {}, niveauNaam(c, n)), h("span", { class: "hulp" }, sealHerkomst(c, res))),
      h("div", { class: "duo-vak" }, h("span", { class: "meta" }, "Minimum per SOV"),
        h("strong", {}, afwijkend.length ? afwijkend.length + " van " + Object.keys(c.doelen).length + " wijken af" : "Overal " + "SEAL-" + n),
        h("span", { class: "hulp" }, afwijkend.length ? afwijkend.map((k) => "SOV-" + k + " " + c.doelen[k] + ": SEAL-" + res["seal_sov_" + k]).join(" · ")
          : "Elk doel volgt het algemene niveau."))),
    h("button", { type: "button", class: "linkknop", style: "align-self:flex-start", onclick: () => ga({ stap: S.SEAL, anker: "blok-1c" }) }, "Wijzig het niveau in stap 1"));
}

// 2b: alleen de wetten die van toepassing zijn. De eisen die eruit volgen staan in het eisenpakket.
function kadersBlok() {
  const gelden = c.wetten.filter((w) => res[w.var] === "van_toepassing");
  const lijst = h("div", { class: "lijst" }, gelden.map((w) => {
    const open = s.open === w.id;
    const extra = w.wet === "data-act" ? "Opzegtermijn hoogstens " + c.data_act.max_opzegtermijn_maanden + " maanden · overgangsperiode hoogstens " +
      c.data_act.max_overgangsperiode_dagen + " dagen · overstapkosten " + (res.data_act_overstapkosten_toegestaan
        ? "tot " + datum(c.data_act.overstapkosten_tot) + " hoogstens de kostprijs" : "niet toegestaan") + "." : "";
    return h("div", { class: "item" },
      h("button", { type: "button", "aria-expanded": String(open), onclick: () => zet({ open: open ? null : w.id }, false) },
        h("span", { class: "badge geldt" }, WET_STATUS.van_toepassing[0]), h("strong", {}, w.titel),
        h("span", { class: "chev", "aria-hidden": "true" }, open ? "▲" : "▼")),
      h("div", { class: "body" }, h("span", { class: "meta" }, wetLink(w, true), ", " + w.artikel), h("span", {}, wetUitleg(c, res, w)),
        open && h("span", {}, w.omschrijving), open && extra && h("span", { class: "meta" }, extra),
        open && h("span", { class: "meta" }, w.in_werking_vanaf ? "In werking vanaf " + datum(w.in_werking_vanaf) : "Ingangsdatum niet vastgelegd")));
  }));
  return blok("blok-2b", "2b Wetten die van toepassing zijn (" + gelden.length + ")",
    h("p", { class: "hulp" }, "OpenFisca toetst per wet of hij voor deze inkoop geldt. De eisen die uit deze wetten volgen, staan in je eisenpakket onder Wettelijke eisen, op elk niveau."),
    gelden.length ? lijst : h("p", {}, "Bij je antwoorden is geen van de wetten van toepassing."));
}

// Bovenaan het pakket: hoeveel eisen per laag in je bestek komen, nog open staan of vervallen.
function overzicht(g) {
  const lagen = Object.keys(LAAG).filter((l) => c.eisen.some((e) => e.laag === l));
  const tel = (lijst, l) => lijst.filter((x) => x.eis.laag === l).length;
  return h("div", { class: "raster" }, h("table", {},
      h("caption", { class: "visueel-verborgen" }, "Eisen per laag"),
      h("thead", {}, h("tr", {}, h("th", {}, "Laag"), h("th", {}, "In je bestek"), h("th", {}, "Nog te bepalen"), h("th", {}, "Vervalt"))),
      h("tbody", {}, lagen.map((l) => h("tr", {}, h("th", { scope: "row" }, LAAG[l]), h("td", {}, tel(g.in, l)), h("td", {}, tel(g.open, l)), h("td", {}, tel(g.uit, l)))),
        h("tr", {}, h("th", { scope: "row" }, "Totaal"), h("td", {}, h("strong", {}, g.in.length)), h("td", {}, h("strong", {}, g.open.length)), h("td", {}, h("strong", {}, g.uit.length))))));
}

// Per SOV de knock-out, de weging en de eisen die bijdragen, plus een proefberekening.
function sovTabel(g, sov) {
  const insch = s.inschrijving || {};
  const zetInsch = (k, w) => zet({ inschrijving: { ...insch, [k]: w === "" ? null : Number(w) } }, true);
  const bijdrage = (k) => g.in.filter((x) => (x.eis.sov || []).map(String).includes(String(k)));
  const onder = Object.keys(c.doelen).filter((k) => res["inschrijving_sov_" + k + "_onder_minimum"]);
  const uitkomst = onder.length
    ? h("div", { class: "let-op", "aria-live": "polite" }, h("span", {}, h("strong", {}, "Afgewezen. "),
        "Deze inschrijving blijft onder het minimum op " + onder.map((k) => "SOV-" + k + " " + c.doelen[k]).join(", ") + "."))
    : h("div", { class: "info", "aria-live": "polite" },
        h("strong", {}, "Score " + res.inschrijving_score.toFixed(1).replace(".", ",") + " van " + res.sov_score_max + (res.inschrijving_compleet ? "" : " (nog niet alles ingevuld)")),
        h("span", {}, res.inschrijving_compleet ? "Geen knock-out geraakt." : "Een doel zonder niveau telt als 0 punten."));
  return [
    h("div", { class: "raster" }, h("table", {},
      h("caption", { class: "visueel-verborgen" }, "SEAL-eisen per soevereiniteitsdoel"),
      h("thead", {}, h("tr", {}, h("th", {}, "Doel"), h("th", {}, "Knock-out op het minimum"), h("th", {}, "Weging"),
        h("th", {}, "Eisen in je bestek"), h("th", {}, "Proef: inschrijving"), h("th", {}, "Punten"))),
      h("tbody", {}, sov.map((x) => {
        const k = x.k, eisen = bijdrage(k);
        return h("tr", {},
          h("th", { scope: "row" }, "SOV-" + k + " " + c.doelen[k]),
          h("td", {}, x.knockout ? [h("strong", {}, niveauNaam(c, res["seal_sov_" + k])), h("span", { class: "meta" }, x.tekst)]
            : h("span", { class: "meta" }, x.tekst)),
          h("td", {}, res["sov_" + k + "_weging"] + "%"),
          h("td", {}, eisen.length, eisen.length ? h("span", { class: "meta" }, eisen.map((e) => e.eis.title).join(", ")) : null),
          h("td", { style: res["inschrijving_sov_" + k + "_onder_minimum"] ? "background:var(--geelzacht)" : null },
            h("select", { "aria-label": "Niveau van de inschrijving voor SOV-" + k, onchange: (e) => zetInsch(k, e.target.value) },
              ["", 0, 1, 2, 3, 4].map((n) => h("option", { value: n, selected: String(insch[k] ?? "") === String(n) },
                n === "" ? "Niet ingevuld" : "SEAL-" + n)))),
          h("td", {}, res["inschrijving_sov_" + k + "_punten"].toFixed(1).replace(".", ",")));
      })))),
    uitkomst,
    h("span", { class: "hulp" }, "De weging is het gunningscriterium onder Gunningscriteria. De proefberekening laat zien wat de regels doen; het beoordelen van echte inschrijvingen blijft mensenwerk. ",
      h("button", { type: "button", class: "linkknop", onclick: () => ga({ stap: S.SEAL, anker: "blok-1d" }) }, "Pas het minimum per SOV aan")),
  ];
}

// Stap 3, conflicten: de geraakte conflicten met een besluitveld, en de conflicten die nog kunnen ontstaan.
function besluit(k) {
  const b = (s.besluiten || {})[k.id] || {};
  const zetB = (patch) => zet({ besluiten: { ...(s.besluiten || {}), [k.id]: { ...b, ...patch } } }, false);
  const naarBehoefte = k.vragen.length && h("button", { type: "button", class: "knop klein", style: "align-self:flex-start",
    onclick: () => ga(naarVraag(k.vragen[0])) }, "Pas de behoefte aan");
  if (k.type === "blokkerend") return [h("span", { class: "waarschuwing" }, CONFLICT_TYPE.blokkerend[1]), naarBehoefte];
  const keuzes = k.type === "voorwaardelijk" ? [["accepteren", "Accepteren: de extra eisen blijven staan"], ["verkleinen", "De behoefte verkleinen"]]
    : [["besluit", "Besluit van " + k.oplossen + " vastleggen"]];
  const veld = (label, key, area) => h("label", { class: "besluit-veld" }, h("span", {}, label),
    h(area ? "textarea" : "input", { value: area ? null : (b[key] || ""), rows: area ? 2 : null,
      onchange: (e) => zetB({ [key]: e.target.value }) }, area ? (b[key] || "") : null));
  return [
    h("div", { class: "pillen", role: "radiogroup", "aria-label": "Besluit bij " + k.id },
      keuzes.map(([w, label]) => pil(b.keuze, w, label, () => zetB({ keuze: w })))),
    b.keuze === "verkleinen" && naarBehoefte,
    b.keuze && veld("Naam", "naam"), b.keuze && veld("Motivering", "motivering", true),
    h("span", { class: "meta" }, h("strong", {}, "Stand: "), besluitTekst(k, b)),
  ];
}

function conflictKaart(k) {
  const open = s.open === k.id;
  const b = (s.besluiten || {})[k.id];
  const klaar = k.type !== "blokkerend" && b && b.naam && b.motivering;
  return h("div", { class: "item" },
    h("button", { type: "button", "aria-expanded": String(open), onclick: () => zet({ open: open ? null : k.id }, false) },
      h("span", { class: "badge conflict-" + k.type }, CONFLICT_TYPE[k.type][0]), h("strong", {}, k.id + " " + k.titel),
      klaar && h("span", { class: "badge eis" }, "Besluit"), h("span", { class: "chev", "aria-hidden": "true" }, open ? "▲" : "▼")),
    h("div", { class: "body" },
      h("span", { class: "waarom" }, h("strong", {}, k.botst + ": "), k.melding),
      open && h("span", { class: "meta" }, h("strong", {}, "Artikel: "), k.artikel, " · ", h("strong", {}, "Bron: "),
        k.bronnen.map((x, i) => [i ? ", " : "", link(x.source_name, x.source_url)])),
      open && h("span", { class: "meta" }, h("strong", {}, "Vraag: "), k.vraagnummers.join(", ") || "–",
        k.eisen.length ? [" · ", h("strong", {}, "Eisen: "), k.eisen.join(", ")] : "", " · ", h("strong", {}, "Zekerheid: "), k.zekerheid),
      h("span", { class: "meta" }, h("strong", {}, "Wat je mag doen: "), k.mag, " ", h("strong", {}, "Oplossen door: "), k.oplossen + "."),
      open ? besluit(k) : h("span", { class: "meta" }, h("strong", {}, "Stand: "), besluitTekst(k, b))));
}

function blokkeerMelding(tekst) {
  return res.conflict_blokkeert && h("div", { class: "fout", role: "alert" }, tekst);
}

// Stap 3, conflicten: de geraakte conflicten met besluit, en de conflicten die nog kunnen ontstaan.
function conflictenInhoud(geraakt, mogelijkLijst) {
  const mogelijk = mogelijkLijst.map(({ conflict: k, reden }) => {
    const key = conflictVraag(c, reden);
    return h("div", { class: "item" },
      h("div", { class: "body" },
        h("span", {}, h("span", { class: "badge todo" }, "Mogelijk"), " ", h("strong", {}, k.id + " " + k.titel),
          " (" + CONFLICT_TYPE[k.type][0].toLowerCase() + ")"),
        h("span", { class: "waarom open" }, conflictOpen(c, reden)),
        h("button", { type: "button", class: "knop klein", style: "align-self:flex-start",
          onclick: () => ga(key ? naarVraag(key) : { stap: S.PAKKET, anker: "blok-3o" }) }, key ? "Beantwoord nu" : "Naar nog te bepalen")));
  });
  return [
    h("p", { class: "hulp" }, "Hier botsen behoefte, wet en eisen. De tool meldt het conflict, maar beslist niets: jij past de behoefte aan of legt een besluit vast."),
    blokkeerMelding("Een blokkerend conflict: zo kan de inkoop niet door. Pas de behoefte aan of stop de inkoop."),
    h("div", { class: "lijst" }, geraakt.length ? geraakt.map(conflictKaart) : h("p", {}, "Geen conflicten bij je antwoorden.")),
    mogelijk.length > 0 && h("h3", {}, "Mogelijk, hangt af van een open vraag (" + mogelijk.length + ")"),
    mogelijk.length > 0 && h("div", { class: "lijst" }, mogelijk),
    h("p", { class: "hulp" }, "Conflictcontrole is niet uitputtend; laat het pakket toetsen door een jurist."),
  ];
}

function engine() {
  if (!res) return h("section", { class: "kaart" }, kop(S.ENGINE, "Met welk niveau en welke wetten?"), h("p", { class: "laden" }, "Rekenen…"));
  return h("section", { class: "kaart" },
    kop(S.ENGINE, "Met welk niveau en welke wetten?"),
    sealBlok(), kadersBlok());
}

// --- Stap 3: eisenpakket ----------------------------------------------------

const BRONNEN = [...new Set(c.eisen.map((e) => e.source_name))].sort();

function filterEis(x) {
  const f = s.filter || {};
  if (f.soort === "wet" && x.eis.laag !== "wet") return false;
  if (f.soort === "knockout" && (x.eis.laag === "wet" || x.eis.type !== "eis")) return false;
  if (f.soort === "gunning" && (x.eis.laag === "wet" || x.eis.type === "eis")) return false;
  if (f.bron && x.eis.source_name !== f.bron) return false;
  if (f.sov && !(x.eis.sov || []).map(String).includes(String(f.sov))) return false;
  return true;
}

// De secties van het pakket in volgorde, gefilterd. Ook voor de onderdelen in het paneel.
function pakketSecties(p) {
  if (!p) return [["blok-3f", "Functionele eisen"], ["blok-3s", "SEAL-eisen per SOV"], ["blok-3w", "Wettelijke eisen"],
    ["blok-3k", "Overige eisen (knock-out)"], ["blok-3g", "Gunningscriteria"], ["blok-3c", "Conflicten"], ["blok-3o", "Nog te bepalen"], ["blok-3v", "Vervallen"]]
    .map(([id, titel]) => ({ id, titel, items: [] }));
  const f = s.filter || {};
  const soortZonder = (soort) => !f.soort || f.soort === soort;
  const sov = p.sov.filter((x) => (!f.sov || String(x.k) === String(f.sov)) && soortZonder("knockout") && !f.bron);
  const kf = p.conflicten.geraakt.filter((k) => !f.conflicttype || k.type === f.conflicttype);
  const score = soortZonder("gunning") && !f.bron && !f.sov;
  return [
    { id: "blok-3f", titel: "Functionele behoeften", items: p.functioneel, aantal: p.functioneel.length },
    { id: "blok-3s", titel: "SEAL-eisen per SOV", items: sov, aantal: sov.filter((x) => x.knockout).length },
    { id: "blok-3w", titel: "Wettelijke eisen", items: p.wet.filter(filterEis) },
    { id: "blok-3k", titel: "Overige eisen (knock-out)", items: p.knockout.filter(filterEis) },
    { id: "blok-3g", titel: "Gunningscriteria", items: p.gunning.filter(filterEis), extra: score ? 1 : 0 },
    { id: "blok-3c", titel: "Conflicten", items: kf, aantal: kf.length,
      mogelijk: p.conflicten.mogelijk.filter(({ conflict: k }) => !f.conflicttype || k.type === f.conflicttype) },
    { id: "blok-3o", titel: "Nog te bepalen", items: p.open.filter(filterEis) },
    { id: "blok-3v", titel: "Vervallen", items: p.uit.filter(filterEis) },
  ].map((x) => ({ ...x, aantal: x.aantal ?? x.items.length + (x.extra || 0) }));
}

function filters() {
  const f = s.filter || {};
  const zetF = (k, v) => zet({ filter: { ...f, [k]: v || null } }, false);
  const keuze = (k, label, opties) => h("label", {}, h("span", {}, label),
    h("select", { onchange: (e) => zetF(k, e.target.value) },
      opties.map(([w, t]) => h("option", { value: w, selected: String(f[k] ?? "") === String(w) }, t))));
  const actief_ = Object.values(f).some(Boolean);
  return h("div", { class: "filters", role: "group", "aria-label": "Filters" },
    keuze("soort", "Soort", [["", "Alle soorten"], ["wet", "Wettelijke ondergrens"], ["knockout", "Knock-out"], ["gunning", "Gunningscriterium"]]),
    keuze("bron", "Bron", [["", "Alle bronnen"], ...BRONNEN.map((b) => [b, b])]),
    keuze("sov", "SOV", [["", "Alle doelen"], ...Object.keys(c.doelen).map((k) => [k, "SOV-" + k + " " + c.doelen[k]])]),
    keuze("conflicttype", "Conflicttype", [["", "Alle typen"], ...Object.entries(CONFLICT_TYPE).map(([k, v]) => [k, v[0]])]),
    actief_ && h("button", { type: "button", class: "linkknop", onclick: () => zet({ filter: {} }, false) }, "Wis filters"));
}

function pakketScherm() {
  if (!res) return h("section", { class: "kaart" }, kop(S.PAKKET, "Je eisenpakket"), h("p", { class: "laden" }, "Rekenen…"));
  const g = groepeer(c, res);
  const p = pakket(c, s, res, g);
  const gs = c.seal_routes.sov_eisen.gunning;
  const leeg = h("p", { class: "hulp" }, "Niets bij dit filter.");
  const render_ = {
    "blok-3f": (x) => x.items.length ? h("div", { class: "lijst" }, x.items.map((fx) => h("div", { class: "item" }, h("div", { class: "body" },
        h("span", {}, h("span", { class: "badge gunning" }, fx.id), " ", h("strong", {}, fx.titel)), h("span", {}, fx.tekst)))))
      : h("p", { class: "hulp" }, "Nog niet ingevuld. ", h("button", { type: "button", class: "linkknop", onclick: () => ga({ stap: S.BEHOEFTE, anker: "groep-1" }) }, "Vul de functionele behoefte in")),
    "blok-3c": (x) => conflictenInhoud(x.items, x.mogelijk),
    "blok-3s": (x) => x.items.length ? [
        h("p", { class: "hulp" }, "Per doel een knock-out op het minimum uit stap 1: een inschrijving daaronder valt af. Vul bij Proef de niveaus van een inschrijving in om te zien wat de regels doen."),
        sovTabel(g, x.items)] : leeg,
    "blok-3g": (x) => [x.extra ? h("div", { class: "item" }, h("div", { class: "body" },
        h("span", {}, h("span", { class: "badge gunning" }, "Gunning"), " ", h("strong", {}, gs.titel)), h("span", {}, gs.tekst),
        h("span", { class: "meta" }, h("strong", {}, "Weging: "), wegingen(c)),
        h("span", { class: "meta" }, h("strong", {}, "Zo toets je het: "), gs.toetsing))) : null,
      x.items.length ? h("div", { class: "lijst" }, x.items.map((y) => eisKaart(y, "opgenomen"))) : !x.extra && leeg],
    "blok-3o": (x) => x.items.length ? h("div", { class: "lijst" }, x.items.map((y) => eisKaart(y, "open"))) : leeg,
    "blok-3v": (x) => x.items.length ? h("div", { class: "lijst" }, x.items.map((y) => eisKaart(y, "weggelaten"))) : leeg,
  };
  const eisLijst = (x) => x.items.length ? h("div", { class: "lijst" }, x.items.map((y) => eisKaart(y, "opgenomen"))) : leeg;
  const een = (n, enk, mv) => n + " " + (n === 1 ? enk : mv);
  const zin = "Voor deze inkoop " + (g.in.length === 1 ? "hoort " : "horen ") + een(g.in.length, "eis", "eisen") + " in je bestek, plus " +
    een(res.sov_knockouts, "knock-out", "knock-outs") + " per SOV en de gewogen score." +
    (g.open.length ? " " + een(g.open.length, "hangt", "hangen") + " nog af van een vraag." : "") +
    (p.conflicten.geraakt.length ? " " + een(p.conflicten.geraakt.length, "conflict vraagt", "conflicten vragen") + " om een besluit." : "");
  return h("section", { class: "kaart" },
    kop(S.PAKKET, "Je eisenpakket", zin),
    overzicht(g),
    filters(),
    pakketSecties(p).map((x) => blok(x.id, x.titel + " (" + x.aantal + ")", (render_[x.id] || eisLijst)(x))));
}

// --- Export -----------------------------------------------------------------

function document_(g) {
  const p = pakket(c, s, res, g);
  const gs = c.seal_routes.sov_eisen.gunning;
  const eisRegel = (x) => h("li", {}, h("strong", {}, x.eis.title), " (" + x.eis.id + "). " + x.eis.text + " ", h("em", {}, "Bron: ", bronLink(x.eis), "."),
    x.eis.toetsing && [h("br"), "Toetsing: " + x.eis.toetsing]);
  const [sealKop, ...sealOnderbouwing] = sealRegels(c, s, res);
  return h("div", { class: "document", id: "document" },
    h("strong", { class: "titel" }, "PvE-fragment digitale autonomie · " + caseNaam(c, s)),
    h("span", {}, sealKop),
    h("ul", {}, sealOnderbouwing.map((r) => h("li", {}, r.replace(/^- /, "")))),
    p.functioneel.length > 0 && [h("span", {}, "Functionele eisen: " + p.functioneel.length),
      h("ul", {}, p.functioneel.map((f) => h("li", {}, h("strong", {}, f.id + " " + f.titel), ": " + f.tekst)))],
    h("span", {}, "Conflicten en besluiten: " + p.conflicten.geraakt.length),
    h("ul", {}, p.conflicten.geraakt.map((k) => h("li", {}, h("strong", {}, k.id + " " + k.titel),
      " (" + CONFLICT_TYPE[k.type][0].toLowerCase() + ", " + k.botst + "). " + besluitTekst(k, (s.besluiten || {})[k.id])))),
    h("span", {}, "Wettelijk kader"), h("ul", {}, c.wetten.map((w) => h("li", {}, h("strong", {}, w.titel),
      " (", wetLink(w), ", " + w.artikel + "): " + WET_STATUS[res[w.var]][0].toLowerCase() + ". " + wetUitleg(c, res, w)))),
    h("span", {}, "SEAL-eisen per SOV (knock-out): " + res.sov_knockouts),
    h("ul", {}, p.sov.map((x) => h("li", {}, x.knockout ? [h("strong", {}, x.titel), ". " + x.tekst] : x.tekst))),
    h("span", {}, "Wettelijke eisen (ondergrens): " + p.wet.length), h("ul", {}, p.wet.map(eisRegel)),
    h("span", {}, "Overige eisen (knock-out): " + p.knockout.length), h("ul", {}, p.knockout.map(eisRegel)),
    h("span", {}, "Gunningscriteria: " + (p.gunning.length + 1)),
    h("ul", {}, h("li", {}, h("strong", {}, gs.titel), ". " + gs.tekst + " Weging: " + wegingen(c) + "."), p.gunning.map(eisRegel)),
    h("span", {}, "Nog te bepalen: " + g.open.length), h("ul", {}, g.open.map((x) => h("li", {}, x.eis.title + ": " + vraag(c, x.reden).label))),
    h("span", {}, "Vervallen eisen, met reden: " + g.uit.length),
    h("ul", {}, g.uit.map((x) => h("li", {}, h("strong", {}, x.eis.title), ": " + uitleg(c, res, x.eis, "weggelaten", x.reden)))),
    h("span", {}, "Controles op de eisenset (aanbestedingsrecht): " + c.controles.length),
    h("ul", {}, c.controles.map((k) => h("li", {}, h("strong", {}, k.title || k.id), ": " + k.text + " ", h("em", {}, "Bron: ", bronLink(k), ".")))),
    h("span", { class: "klein" }, "Advies aan de inkoper, geen juridische conclusie. Conflictcontrole is niet uitputtend; laat het pakket toetsen door een jurist."));
}

// Alleen de eisen, zoals ze in het bestek komen (voor de inkoop).
function eisenDocument(g) {
  const p = pakket(c, s, res, g);
  const gs = c.seal_routes.sov_eisen.gunning;
  const sov = p.sov.filter((x) => x.knockout);
  const eisRegel = (x) => h("li", {}, h("strong", {}, x.eis.title), " (" + x.eis.id + "). " + x.eis.text + " ", h("em", {}, "Bron: ", bronLink(x.eis), "."),
    x.eis.toetsing && [h("br"), "Toetsing: " + x.eis.toetsing]);
  const groep = (titel, lijst) => lijst.length > 0 && [h("span", {}, titel + ": " + lijst.length), h("ul", {}, lijst)];
  return h("div", { class: "document", id: "document" },
    h("strong", { class: "titel" }, "Eisen digitale autonomie · " + caseNaam(c, s)),
    groep("Functionele eisen", p.functioneel.map((f) => h("li", {}, h("strong", {}, f.id + " " + f.titel), ": " + f.tekst))),
    groep("Knock-out: soevereiniteit per SOV", sov.map((x) => h("li", {}, h("strong", {}, x.titel), ". " + x.tekst, h("br"), "Toetsing: " + x.toetsing))),
    groep("Knock-out: wettelijke eisen", p.wet.map(eisRegel)),
    groep("Knock-out: overige eisen", p.knockout.map(eisRegel)),
    groep("Gunningscriteria", [h("li", {}, h("strong", {}, gs.titel), ". " + gs.tekst + " Weging: " + wegingen(c) + "."), ...p.gunning.map(eisRegel)]));
}

function exportScherm() {
  if (!res) return h("section", { class: "kaart" }, h("p", { class: "laden" }, "Rekenen…"));
  const g = groepeer(c, res);
  const caseKey = (c.cases.find((x) => x.key === s.caseKey) || {}).key || "inkoop";
  const openTekst = "Hoi,\n\nVoor de aanbesteding staan nog vragen open. Kun jij ze beantwoorden?\n\n" +
    [...new Set(g.open.map((x) => x.reden))].map((k) => "- " + vraag(c, k).label).join("\n") + "\n\nDank je!";
  const alleenEisen = s.exportSoort === "eisen";
  const onaf = [g.open.length && (g.open.length === 1 ? "1 eis hangt" : g.open.length + " eisen hangen") + " nog af van een vraag",
    res.conflict_blokkeert && "er is een blokkerend conflict"].filter(Boolean);
  return h("section", { class: "kaart" },
    h("div", { style: "display:flex;flex-direction:column;gap:8px" },
      stapnr(S.EXPORT, "Export"), h("h1", {}, "Klaar voor je bestek"),
      h("p", { style: "font-size:17px" }, "Kies wat je exporteert.")),
    h("div", { class: "rollen", role: "radiogroup", "aria-label": "Soort export" },
      [["volledig", "Volledige export", "Het eisenpakket met onderbouwing: het SEAL-niveau, het wettelijk kader, conflicten en besluiten, de eisen en gunningscriteria met bron, de open vragen en de verantwoording van wat vervalt. Plus het beslisspoor (.json) voor de jurist of de jury."],
       ["eisen", "Alleen de eisen (voor de inkoop)", "Alleen wat in het bestek komt: functionele eisen, knock-out-eisen en gunningscriteria, met bron en toetsing. Zonder onderbouwing."]]
        .map(([w, titel, tekst]) => h("button", { type: "button", class: "rol", role: "radio", "aria-checked": String((s.exportSoort || "volledig") === w),
          onclick: () => zet({ exportSoort: w }, false) }, h("strong", {}, titel), h("span", {}, tekst)))),
    blokkeerMelding("Een blokkerend conflict: zo kan de inkoop niet door. " + (alleenEisen ? "Pas eerst de behoefte aan." : "Het document vermeldt dit; pas eerst de behoefte aan.")),
    alleenEisen && onaf.length > 0 && h("div", { class: "let-op" }, h("span", {}, h("strong", {}, "Nog niet af: "), onaf.join(" en ") +
      ". Deze export laat dat weg; de volledige export noemt het wel.")),
    alleenEisen ? eisenDocument(g) : document_(g),
    h("div", { class: "knoppen" },
      alleenEisen
        ? h("button", { type: "button", class: "knop", onclick: () => download("eisen-digitale-autonomie-" + caseKey + ".md", markdown(c, s, res, g, { alleenEisen: true })) }, "Download eisen (.md)")
        : h("button", { type: "button", class: "knop", onclick: () => download("pve-digitale-autonomie-" + caseKey + ".md", markdown(c, s, res, g)) }, "Download eisenpakket (.md)"),
      !alleenEisen && h("button", { type: "button", class: "knop wit", onclick: () => download("beslisspoor-" + caseKey + ".json",
        JSON.stringify(beslisspoor(c, s, res, g), null, 2), "application/json") }, "Download beslisspoor (.json)"),
      h("button", { type: "button", class: "knop wit", onclick: () => window.print() }, "Afdrukken of opslaan als PDF"),
      g.open.length > 0 && h("a", { href: mailto("Open vragen voor de aanbesteding", openTekst) }, "Stuur open vragen door")));
}

// --- Navigatie en opbouw ----------------------------------------------------

function navigatie() {
  if (s.stap === 0) return "";
  const label = { [S.BEHOEFTE]: "Naar stap 1: SEAL bepalen ›", [S.SEAL]: "Naar stap 2: kaders ›",
    [S.ENGINE]: "Naar stap 3: eisenpakket ›", [S.PAKKET]: "Naar export ›" }[s.stap];
  return h("div", { class: "nav" },
    h("button", { type: "button", class: "knop wit", onclick: () => ga({ stap: Math.max(0, s.stap - 1) }) }, "‹ Vorige"),
    s.stap < N && !(s.stap === S.PAKKET && res?.conflict_blokkeert) && h("button", { type: "button", class: "knop", onclick: () => ga({ stap: s.stap + 1 }) }, label));
}

function voet() {
  const el = document.getElementById("voet");
  el.replaceChildren(h("span", {}, "Demo: laad case"),
    ...[LEGE_CASE, ...c.cases].map((x) => h("button", { type: "button", onclick: () => zet(caseStaat(x, { stap: s.stap, rol: s.rol, flow: 2 })) }, x.label)),
    h("span", { style: "margin-left:auto" }, h("a", { href: "samenhang.html" }, "Hoe hangt dit samen? ›")));
}

function render() {
  if (!(s.stap >= 0 && s.stap <= N)) s = { ...s, stap: 0 };
  paneel();
  voet();
  const main = document.getElementById("inhoud");
  const scherm = [start, behoefte, seal, engine, pakketScherm, exportScherm][s.stap]();
  main.replaceChildren(scherm, navigatie());
  if (fouten) fout(main, fouten);
}

render();
herbereken();
