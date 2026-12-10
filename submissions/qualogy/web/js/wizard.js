// De wizard voor de inkoper (en de informatiemanager). Alle uitkomsten komen van OpenFisca.
import { afgeleid, bereken, besluitTekst, bewaar, bron, caseStaat, CONFLICT_TYPE, conflictenVan, conflictOpen, conflictVraag, datum, details,
         download, fout, groepeer, h, inhoud, KEYS, mailto, markdown,
         niveauNaam, toetsStaat, uitleg, uitvoerVariabelen, vraag, WET_STATUS, wetUitleg, wizardInvoer, wizardStaat } from "./common.js";

const c = await inhoud();
let s = await wizardStaat();
let res = null;
let fouten = null;
let teller = 0;

const JURIDISCH = "Wettelijk kader";
const INKOOPVRAGEN = c.vragen.filter((q) => q.section !== JURIDISCH);
const SECTIES = [...new Set(INKOOPVRAGEN.map((q) => q.section))];

// Alleen vragen die de eisenset nog kunnen veranderen (OpenFisca: vraag_<key>_relevant).
// Zolang er nog niet gerekend is, telt elke vraag mee.
const relevant = (q) => !res || res[q.relevant];
// De thema's met minstens één relevante vraag; het thema waar je nu bent blijft staan tot je verder gaat.
function secties() {
  const huidig = s.stap === S.BEHOEFTE ? SECTIES[s.pagina] : null;
  return SECTIES.filter((x) => x === huidig || INKOOPVRAGEN.some((q) => q.section === x && relevant(q)));
}
const pagina = (sectie) => Math.max(0, SECTIES.indexOf(sectie));

// De schermen van de wizard, in volgorde. s.stap is de index (0 = rol kiezen).
const S = { START: 0, BEHOEFTE: 1, WET: 2, CLASSIFICATIE: 3, SEAL: 4, EISEN: 5, EXPORT: 6 };
const N = S.EXPORT;
// De stappen van het proces in het navigatiepaneel links. Een stap beslaat een of meer schermen.
const FASEN = [
  { nr: 0, titel: "Behoeftestelling", schermen: [S.BEHOEFTE, S.WET] },
  { nr: 1, titel: "Classificatie", schermen: [S.CLASSIFICATIE] },
  { nr: 2, titel: "SEAL-niveau bepalen", schermen: [S.SEAL] },
  { nr: 3, titel: "Eisen: waarom wel en waarom niet", schermen: [S.EISEN, S.EXPORT] },
];
const fase = (stap) => FASEN.find((f) => f.schermen.includes(stap)) || FASEN[0];
const stapnr = (stap, ...extra) => h("span", { class: "stapnr" }, ["Stap " + fase(stap).nr, fase(stap).titel, ...extra].join(" · "));
// Naar het scherm (en de pagina) waar een vraag staat.
const naarVraag = (key) => afgeleid(c, key) ? { stap: S.CLASSIFICATIE }
  : vraag(c, key).section === JURIDISCH ? { stap: S.WET, pagina: 0 }
  : { stap: S.BEHOEFTE, pagina: pagina(vraag(c, key).section) };
const KORT = [
  { key: "pk", label: "Hoe belangrijk is het proces?", opties: [["ondersteunend", "Ondersteunend"], ["kern", "Kern"], ["kritiek", "Kritiek"]] },
  { key: "b", label: "Hoe erg is een dag uitval?", opties: [["laag", "Op te vangen"], ["hoog", "Direct merkbaar"]] },
  { key: "i", label: "Hoe erg zijn fouten in de gegevens?", opties: [["laag", "Beperkt"], ["hoog", "Groot"]] },
  { key: "v", label: "Hoe vertrouwelijk zijn de gegevens?",
    opties: [["openbaar", "Openbaar"], ["vertrouwelijk", "Vertrouwelijk"], ["geheim", "Geheim"], ["niet_ingevuld", "Weet ik niet"]] },
];
const EISTABS = [["conflict", "Conflicten"], ["open", "Te doen"], ["in", "Waarom wel: in je bestek"], ["out", "Waarom niet: niet nodig"]];

async function herbereken() {
  const nr = ++teller;
  try {
    const r = await bereken({ i: wizardInvoer(s, toetsStaat()) }, uitvoerVariabelen(c));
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

// Naar een ander scherm (vanuit het paneel of een knop).
function ga(patch) {
  zet({ pagina: 0, tab: null, open: null, ...patch }, false);
  window.scrollTo({ top: 0 });
}

function pil(gekozen, waarde, label, kies) {
  return h("button", { type: "button", class: "pil", role: "radio", "aria-checked": String(gekozen === waarde), onclick: kies }, label);
}

// Zonder gekozen tab: eerst de conflicten (bovenaan, zoals in de procesflow), dan wat nog te doen is.
function eisTab(g) {
  if (s.tab) return s.tab;
  return res && conflictenVan(c, res).geraakt.length ? "conflict" : g.open.length ? "open" : "in";
}

function kortToets() {
  if (!res) return "";
  const sc = (x) => (x ? x : "?");
  return "Proces " + res.proceskritikaliteit.replace("_", " ") + " · B " + sc(res.beschikbaarheid) + " · I " + sc(res.integriteit) +
    " · V " + res.vertrouwelijkheid.replace("_", " ");
}

// Een korte uitkomst per stap, onder de titel in het paneel.
function samenvatting(f, g) {
  if (f.nr === 0) {
    const onbekend = c.vragen.filter((q) => relevant(q) && (s.scope[q.key] ?? "onbekend") === "onbekend").length;
    return onbekend ? onbekend + "× “Weet ik niet”" : "Alle vragen beantwoord";
  }
  if (!res) return "";
  if (f.nr === 1) return (s.volledig && toetsStaat() ? "Volledige toets · " : "") + kortToets();
  if (f.nr === 2) return niveauNaam(c, res.seal_gebruikt) + (res.seal_is_aanname ? " · aanname" : "");
  const k = conflictenVan(c, res).geraakt.length;
  return g.in.length + " wel · " + g.uit.length + " niet · " + g.open.length + " te doen" + (k ? " · " + k + " conflicten" : "");
}

function subItem(label, actief, kies, aantal) {
  return h("li", {}, h("button", { type: "button", "aria-current": actief ? "true" : null, onclick: kies },
    h("span", {}, label), aantal !== undefined && h("span", { class: "aantal" }, aantal)));
}

function subnav(f, g) {
  if (f.nr === 0) {
    return h("ol", { class: "sub" },
      secties().map((sec) => subItem(sec, s.stap === S.BEHOEFTE && SECTIES[s.pagina] === sec, () => ga({ stap: S.BEHOEFTE, pagina: pagina(sec) }))),
      subItem(JURIDISCH, s.stap === S.WET, () => ga({ stap: S.WET })));
  }
  if (f.nr === 3) {
    const tab = g ? eisTab(g) : null;
    const aantal = { conflict: res ? conflictenVan(c, res).geraakt.length : undefined, open: g?.open.length, in: g?.in.length, out: g?.uit.length };
    return h("ol", { class: "sub" },
      EISTABS.map(([id, label]) => subItem(label, s.stap === S.EISEN && tab === id, () => ga({ stap: S.EISEN, tab: id }), aantal[id])),
      subItem("Export", s.stap === S.EXPORT, () => ga({ stap: S.EXPORT })));
  }
  return null;
}

function paneel() {
  const el = document.getElementById("stappen");
  el.replaceChildren();
  document.body.classList.toggle("met-paneel", s.stap > 0);
  if (s.stap === 0) return;
  const huidig = fase(s.stap);
  const g = res ? groepeer(c, res) : null;
  el.append(h("nav", { class: "paneel", "aria-label": "Waar je bent in het proces" },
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
        h("strong", {}, "Ik ben informatiemanager"), h("span", {}, "Ik bepaal hoe soeverein een systeem moet zijn, met de classificatietoets."), h("span", { class: "start" }, "Start ›"))));
}

// Stap 0: behoeftestelling, de vragen over de inkoop.
function behoefte() {
  const sectie = SECTIES[s.pagina] ?? SECTIES[0];
  const lijst = secties();
  const g = res ? groepeer(c, res) : null;
  return h("section", { class: "kaart groot" },
    h("div", { style: "display:flex;flex-direction:column;gap:6px" },
      stapnr(S.BEHOEFTE, sectie, "thema " + (lijst.indexOf(sectie) + 1) + " van " + lijst.length),
      h("h1", {}, "Wat koop je in?")),
    vraagLijst(INKOOPVRAGEN.filter((q) => q.section === sectie)),
    h("div", { class: "teller", "aria-live": "polite" }, g
      ? ["Tot nu toe: ", h("strong", {}, g.in.length), " in je bestek · ", h("strong", {}, g.open.length), " te doen · ", h("strong", {}, g.uit.length), " niet nodig"]
      : "Rekenen…"));
}

function vraagVeld(q) {
  return h("fieldset", {}, h("legend", {}, q.label), h("div", { class: "pillen", role: "radiogroup" },
    q.options.map((o) => pil(s.scope[q.key], o.naam, o.label, () => zet({ scope: { ...s.scope, [q.key]: o.naam } }))),
    q.unknown && pil(s.scope[q.key], "onbekend", "Weet ik niet", () => zet({ scope: { ...s.scope, [q.key]: "onbekend" } }))),
    q.help && h("span", { class: "hulp" }, q.help),
    !relevant(q) && h("span", { class: "hulp" }, "Verandert je eisenset niet meer, door je andere antwoorden."));
}

// De vragen van een scherm: alleen de relevante, met een regel over wat is overgeslagen.
function vraagLijst(alle) {
  const qs = s.alleVragen ? alle : alle.filter(relevant);
  const n = alle.length - alle.filter(relevant).length;
  return [
    !qs.length && h("p", {}, "Geen vragen meer hier: je antwoorden tot nu toe maken ze overbodig."),
    qs.map(vraagVeld),
    n > 0 && h("span", { class: "hulp" },
      (s.alleVragen ? "Ook getoond: " : "Overgeslagen: ") + n + (n === 1 ? " vraag die" : " vragen die") +
      " je eisenset niet meer verander" + (n === 1 ? "t" : "en") + ". ",
      h("button", { type: "button", class: "linkknop", onclick: () => zet({ alleVragen: !s.alleVragen }, false) },
        (s.alleVragen ? "Verberg " : "Toon ") + (n === 1 ? "hem" : "ze") + (s.alleVragen ? "" : " toch")))];
}

// Stap 0: behoeftestelling, het wettelijk kader.
function wetScherm() {
  const qs = c.vragen.filter((q) => q.section === JURIDISCH);
  const lijst = !res ? h("p", { class: "laden" }, "Rekenen…") : h("div", { class: "lijst" }, c.wetten.map((w) => {
    const st = res[w.var], reden = res[w.var + "_reden"];
    const [tekst, cls] = WET_STATUS[st];
    const open = s.open === w.id;
    const extra = w.wet === "data-act" ? "Opzegtermijn hoogstens " + c.data_act.max_opzegtermijn_maanden + " maanden · overgangsperiode hoogstens " +
      c.data_act.max_overgangsperiode_dagen + " dagen · overstapkosten " + (res.data_act_overstapkosten_toegestaan
        ? "tot " + datum(c.data_act.overstapkosten_tot) + " hoogstens de kostprijs" : "niet toegestaan") + "." : "";
    return h("div", { class: "item" },
      h("button", { type: "button", "aria-expanded": String(open), onclick: () => zet({ open: open ? null : w.id }, false) },
        h("span", { class: "badge " + { in: "geldt", open: "todo", out: "niet" }[cls] }, tekst), h("strong", {}, w.titel),
        h("span", { class: "chev", "aria-hidden": "true" }, open ? "▲" : "▼")),
      h("div", { class: "body" }, h("span", { class: "meta" }, w.wet_naam.replace(/ \(.*\)$/, "") + ", " + w.artikel), h("span", {}, wetUitleg(c, res, w)),
        open && h("span", {}, w.omschrijving), open && extra && h("span", { class: "meta" }, extra),
        open && h("span", { class: "meta" }, "Volgt hieruit: " + w.eisen.map((id) => c.eisen.find((e) => e.id === id)?.title || id).join(", ") +
          " · in werking vanaf " + datum(w.in_werking_vanaf) + " · ", w.url && h("a", { href: w.url, target: "_blank", rel: "noopener" }, "wettekst")),
        st === "onbekend" && vraag(c, reden).section !== JURIDISCH && h("button", { type: "button", class: "knop klein", style: "align-self:flex-start",
          onclick: () => ga(naarVraag(reden)) }, "Beantwoord nu")));
  }));
  return h("section", { class: "kaart groot" },
    h("div", { style: "display:flex;flex-direction:column;gap:6px" },
      stapnr(S.WET, JURIDISCH),
      h("h1", {}, "Welke wetten gelden?"),
      h("p", { style: "font-size:17px" }, "Sommige eisen volgen rechtstreeks uit de wet. OpenFisca toetst per wet of hij voor deze inkoop geldt; geldt hij, dan horen die eisen in je bestek, op elk niveau.")),
    vraagLijst(qs),
    h("h2", {}, "Het wettelijk kader voor deze inkoop"), lijst);
}

function toetsUitkomst() {
  if (!res) return "";
  const s2 = (x) => (x ? x + " van 5" : "onbekend");
  return "Proces " + res.proceskritikaliteit.replace("_", " ") + " · beschikbaarheid " + s2(res.beschikbaarheid) +
    " · integriteit " + s2(res.integriteit) + " · vertrouwelijkheid " + res.vertrouwelijkheid.replace("_", " ");
}

// Stap 1: classificatie, de korte of de volledige classificatietoets.
function classificatie() {
  const toets = toetsStaat();
  const vragen = [];
  if (s.volledig && toets) {
    vragen.push(h("div", { class: "info" },
      h("strong", {}, "Je gebruikt de uitkomst van de volledige classificatietoets."),
      toets.object && h("span", {}, "Toets voor: " + toets.object),
      h("span", {}, h("a", { href: "toets.html" }, "Bekijk of wijzig de toets ›"), " · ",
        h("button", { type: "button", class: "linkknop", onclick: () => zet({ volledig: false }) }, "Gebruik de korte vragen"))));
  } else {
    for (const q of KORT) {
      vragen.push(h("fieldset", {}, h("legend", {}, q.label), h("div", { class: "pillen", role: "radiogroup" },
        q.opties.map(([w, l]) => pil(s.kort[q.key], w, l, () => zet({ kort: { ...s.kort, [q.key]: w }, volledig: false }))))));
    }
    vragen.push(h("span", { class: "hulp" }, "Liever alle vragen van de toets? ",
      h("a", { href: "toets.html" }, "Open de volledige classificatietoets ›")));
  }
  return h("section", { class: "kaart groot" },
    h("div", { style: "display:flex;flex-direction:column;gap:6px" },
      stapnr(S.CLASSIFICATIE),
      h("h1", {}, "Hoe belangrijk en gevoelig is het proces?"),
      h("p", { style: "font-size:17px" }, "De classificatietoets weegt het proces en de beschikbaarheid, integriteit en vertrouwelijkheid van de gegevens. In de volgende stap zie je welke onderwerpen daardoor een ander SEAL-niveau krijgen.")),
    s.rol === "inkoper" && h("div", { class: "uitleg" },
      h("span", {}, "Deze vragen beantwoordt meestal de informatiemanager. Weet je het niet, vraag het dan na of ga door naar het SEAL-niveau.")),
    vragen,
    h("div", { class: "info", "aria-live": "polite" }, h("strong", {}, "Uitkomst van de classificatie"),
      res ? [h("span", {}, toetsUitkomst()),
             h("span", { class: "hulp" }, c.afgeleid.map((a) => a.short + ": " + String(res[a.key]).replace("onbekend", "nog onbekend")).join(" · ") +
               " (bepaalt eisen zoals uitwijk en audittrail)")] : h("span", { class: "laden" }, "Rekenen…")));
}

function verfijnSamenvatting() {
  if (!res) return h("div", { class: "info" }, h("span", { class: "laden" }, "Rekenen…"));
  const basis = res.seal_gebruikt;
  const regels = [];
  for (const k of Object.keys(c.doelen)) {
    const niveau = res["seal_sov_" + k];
    if (niveau === basis) continue;
    const winnaar = c.regels.find((r) => res[r.var] && r.doelen[k] === niveau);
    if (!winnaar) continue;
    regels.push((niveau > basis ? "↑ " : "↓ ") + c.onderwerpen[k] + ": " + niveauNaam(c, niveau) + ", omdat " + winnaar.omdat + ".");
  }
  return h("div", { class: "info", "aria-live": "polite" },
    h("strong", {}, regels.length ? "Niveau " + c.niveaus[basis] + ", met uitzonderingen door de classificatie:" : "Alle onderwerpen volgen niveau " + c.niveaus[basis] + "."),
    regels.map((r) => h("span", {}, r)),
    h("span", { class: "hulp" }, toetsUitkomst(), " · ",
      h("button", { type: "button", class: "linkknop", onclick: () => ga({ stap: S.CLASSIFICATIE }) }, "Pas de classificatie aan")));
}

// Stap 2: het SEAL-niveau bepalen.
function seal() {
  const opties = [1, 2, 3, 4, 0];
  return h("section", { class: "kaart" },
    h("div", { style: "display:flex;flex-direction:column;gap:6px" },
      stapnr(S.SEAL),
      h("h1", { id: "q1" }, "Hoe soeverein moet dit systeem zijn?"),
      h("p", { style: "font-size:17px" }, "Dit niveau krijg je meestal van de informatiemanager. ",
        h("button", { type: "button", class: "linkknop", "aria-expanded": String(s.hulp), onclick: () => zet({ hulp: !s.hulp }, false) }, "Wat betekent dit?"))),
    s.hulp && h("div", { class: "uitleg" },
      h("span", {}, "Het niveau komt uit het EU Cloud Sovereignty Framework (SEAL). Hoe hoger, hoe minder invloed van buiten de EU er mag zijn."),
      h("span", {}, [1, 2, 3, 4].map((n, i) => [i ? " · " : "", h("strong", {}, c.niveaus[n]), ": " + c.niveau_uitleg[n]]))),
    h("div", { class: "niveaus", role: "radiogroup", "aria-labelledby": "q1" }, opties.map((n) =>
      h("button", { type: "button", class: "niveau", role: "radio", "aria-checked": String(s.seal === n), onclick: () => zet({ seal: n }) },
        h("strong", {}, n ? c.niveaus[n] : "Weet ik niet"), h("span", {}, n ? "SEAL-" + n : "vraag na")))),
    s.seal === 0 && h("div", { class: "let-op" },
      h("span", {}, "Geen probleem. Vraag het na bij de informatiemanager. Je kunt alvast verder: de tool rekent dan met ",
        h("strong", {}, c.niveaus[c.parameters.seal_bij_onbekend]), " en zet dit als aanname in de export."),
      h("a", { class: "knop wit klein", href: mailto("Welk SEAL-niveau heeft dit systeem?",
        "Hoi,\n\nVoor een aanbesteding wil ik weten welk SEAL-niveau (EU Cloud Sovereignty Framework) bij dit systeem hoort. Kun jij dat bepalen, eventueel met de classificatietoets?\n\nDank je!") }, "Stuur door")),
    h("h2", {}, "SEAL-niveau per onderwerp"),
    verfijnSamenvatting());
}

function waarschuwing(eis) {
  for (const w of c.waarschuwingen) if (res["waarschuwing_" + w.id] && w.tekst[eis.id]) return w.tekst[eis.id];
  return "";
}

// Stap 3: de eisen, met waarom wel en waarom niet.
function eisen() {
  if (!res) return h("section", { class: "kaart" }, h("p", { class: "laden" }, "Rekenen…"));
  const g = groepeer(c, res);
  const tab = eisTab(g);
  const lijst = tab === "open" ? g.open : tab === "in" ? g.in : g.uit;
  const een = (n, enk, mv) => n + " " + (n === 1 ? enk : mv);
  let zin = "Voor deze inkoop " + (g.in.length === 1 ? "hoort " : "horen ") + een(g.in.length, "eis", "eisen") + " in je bestek.";
  if (g.open.length) zin += " " + een(g.open.length, "hangt", "hangen") + " nog af van een vraag.";
  if (g.uit.length) zin += " " + een(g.uit.length, "is", "zijn") + " niet nodig; de redenen staan klaar voor je verantwoording.";
  const intro = { open: "Beantwoord deze vragen eerst: de tool gokt niet.",
    in: "Deze eisen en gunningscriteria zet je in je bestek. Bij elke eis staat waarom hij erin hoort; klik voor tekst en bron.",
    out: "Deze eisen laat je weg. Bij elke eis staat waarom niet; met die reden kun je de keuze verdedigen." };
  const kf = conflictenVan(c, res);
  if (kf.geraakt.length) zin += " " + een(kf.geraakt.length, "conflict vraagt", "conflicten vragen") + " om een besluit.";
  intro.conflict = "Hier botsen behoefte, wet en eisen. De tool meldt het conflict, maar beslist niets: jij past de behoefte aan of legt een besluit vast.";
  const aantal = { conflict: kf.geraakt.length, open: g.open.length, in: g.in.length, out: g.uit.length };
  const waarom = { open: "Waarom nog open: ", in: "Waarom wel: ", out: "Waarom niet: " }[tab];
  const kaarten = lijst.map(({ eis, reden }) => {
    const open = s.open === eis.id;
    const w = tab === "in" ? waarschuwing(eis) : "";
    const ko = eis.type === "eis";
    const [badge, cls] = tab === "open" ? ["Te doen", "todo"] : tab === "out" ? ["Niet nodig", "niet"] : ko ? ["Eis", "eis"] : ["Gunning", "gunning"];
    const status = tab === "open" ? "open" : tab === "out" ? "weggelaten" : "opgenomen";
    const meta = tab === "out" ? "Bron: " + bron(eis) + " · Komt mee in de verantwoording van je export." : "Bron: " + bron(eis);
    return h("div", { class: "item" },
      h("button", { type: "button", "aria-expanded": String(open), onclick: () => zet({ open: open ? null : eis.id }, false) },
        h("span", { class: "badge " + cls }, badge), eis.wet && h("span", { class: "badge wet" }, "Wet"), h("strong", {}, eis.title),
        w && h("span", { class: "badge onderbouw" }, "Onderbouw"), h("span", { class: "chev", "aria-hidden": "true" }, open ? "▲" : "▼")),
      h("div", { class: "body" },
        h("span", { class: "waarom " + tab }, h("strong", {}, waarom), uitleg(c, res, eis, status, reden)),
        open && tab === "in" && h("span", {}, eis.text),
        open && h("span", { class: "meta" }, meta),
        open && tab === "in" && details(eis).map(([k, v]) => h("span", { class: "meta" }, h("strong", {}, k + ": "), v)),
        open && w && h("span", { class: "waarschuwing" }, w),
        tab === "open" && h("button", { type: "button", class: "knop klein", style: "align-self:flex-start",
          onclick: () => ga(naarVraag(reden)) }, afgeleid(c, reden) ? "Naar de classificatie" : "Beantwoord nu")));
  });
  return h("section", { class: "kaart" },
    h("div", { style: "display:flex;flex-direction:column;gap:8px" },
      stapnr(S.EISEN), h("h1", {}, "Jouw eisen: waarom wel en waarom niet"), h("p", { class: "lead" }, zin)),
    h("div", { class: "tabs", role: "tablist", "aria-label": "Eisen" }, EISTABS.map(([id, label]) =>
      h("button", { type: "button", class: "tab", role: "tab", "aria-selected": String(tab === id), onclick: () => zet({ tab: id, open: null }, false) },
        label + " (" + aantal[id] + ")"))),
    h("p", { class: "hulp" }, intro[tab]),
    tab === "conflict" ? conflictLijst(kf)
      : h("div", { class: "lijst", role: "tabpanel" }, kaarten.length ? kaarten : h("p", {}, "Niets te doen. Alles is beantwoord.")));
}

// Stap 2c in beeld: de geraakte conflicten met een besluitveld, en de conflicten die nog kunnen ontstaan.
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

function conflictLijst(kf) {
  const kaart = (k) => {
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
          k.bronnen.map((x) => x.source_name).join(", ")),
        open && h("span", { class: "meta" }, h("strong", {}, "Vraag: "), k.vraagnummers.join(", ") || "–",
          k.eisen.length ? [" · ", h("strong", {}, "Eisen: "), k.eisen.join(", ")] : "", " · ", h("strong", {}, "Zekerheid: "), k.zekerheid),
        h("span", { class: "meta" }, h("strong", {}, "Wat je mag doen: "), k.mag, " ", h("strong", {}, "Oplossen door: "), k.oplossen + "."),
        open ? besluit(k) : h("span", { class: "meta" }, h("strong", {}, "Stand: "), besluitTekst(k, b))));
  };
  const mogelijk = kf.mogelijk.map(({ conflict: k, reden }) => {
    const key = conflictVraag(c, reden);
    return h("div", { class: "item" },
      h("div", { class: "body" },
        h("span", {}, h("span", { class: "badge todo" }, "Mogelijk"), " ", h("strong", {}, k.id + " " + k.titel),
          " (" + CONFLICT_TYPE[k.type][0].toLowerCase() + ")"),
        h("span", { class: "waarom open" }, conflictOpen(c, reden)),
        h("button", { type: "button", class: "knop klein", style: "align-self:flex-start",
          onclick: () => key ? ga(naarVraag(key)) : zet({ tab: "open", open: null }, false) }, key ? "Beantwoord nu" : "Naar te doen")));
  });
  return h("div", { role: "tabpanel", style: "display:flex;flex-direction:column;gap:16px" },
    res.conflict_blokkeert && h("div", { class: "fout", role: "alert" },
      "Een blokkerend conflict: zo kan de inkoop niet door. Pas de behoefte aan of stop de inkoop."),
    h("div", { class: "lijst" }, kf.geraakt.length ? kf.geraakt.map(kaart) : h("p", {}, "Geen conflicten bij je antwoorden.")),
    mogelijk.length > 0 && h("h2", {}, "Mogelijk, hangt af van een open vraag (" + mogelijk.length + ")"),
    mogelijk.length > 0 && h("div", { class: "lijst" }, mogelijk),
    h("p", { class: "hulp" }, "Conflictcontrole is niet uitputtend; laat het pakket toetsen door een jurist."));
}

function document_(g) {
  const caseNaam = (c.cases.find((x) => x.key === s.caseKey) || {}).name || "Mijn inkoop";
  const ko = g.in.filter((x) => x.eis.type === "eis"), gun = g.in.filter((x) => x.eis.type !== "eis");
  const eisRegel = (x) => h("li", {}, h("strong", {}, x.eis.title), " (" + x.eis.id + "). " + x.eis.text + " ", h("em", {}, "Bron: " + bron(x.eis) + "."),
    x.eis.toetsing && [h("br"), "Toetsing: " + x.eis.toetsing]);
  const afw = Object.keys(c.doelen).filter((k) => res["seal_sov_" + k] !== res.seal_gebruikt);
  return h("div", { class: "document", id: "document" },
    h("strong", { class: "titel" }, "PvE-fragment digitale autonomie · " + caseNaam),
    h("span", {}, "SEAL-niveau: " + niveauNaam(c, res.seal_gebruikt) + (res.seal_is_aanname ? " (aanname: navragen bij de informatiemanager)" : "") +
      (afw.length ? "; per doel: " + afw.map((k) => c.doelen[k] + " " + niveauNaam(c, res["seal_sov_" + k])).join(", ") : "")),
    h("span", {}, "Conflicten en besluiten: " + conflictenVan(c, res).geraakt.length),
    h("ul", {}, conflictenVan(c, res).geraakt.map((k) => h("li", {}, h("strong", {}, k.id + " " + k.titel),
      " (" + CONFLICT_TYPE[k.type][0].toLowerCase() + ", " + k.botst + "). " + besluitTekst(k, (s.besluiten || {})[k.id])))),
    h("span", {}, "Wettelijk kader"), h("ul", {}, c.wetten.map((w) => h("li", {}, h("strong", {}, w.titel),
      " (" + w.wet_naam + ", " + w.artikel + "): " + WET_STATUS[res[w.var]][0].toLowerCase() + ". " + wetUitleg(c, res, w)))),
    h("span", {}, "1. Eisen (knock-out): " + ko.length), h("ul", {}, ko.map(eisRegel)),
    h("span", {}, "2. Gunningscriteria: " + gun.length), h("ul", {}, gun.map(eisRegel)),
    h("span", {}, "3. Nog te beantwoorden: " + g.open.length), h("ul", {}, g.open.map((x) => h("li", {}, x.eis.title + ": " + vraag(c, x.reden).label))),
    h("span", {}, "4. Verantwoording weggelaten eisen: " + g.uit.length),
    h("ul", {}, g.uit.map((x) => h("li", {}, h("strong", {}, x.eis.title), ": " + uitleg(c, res, x.eis, "weggelaten", x.reden)))),
    h("span", {}, "5. Controles op de eisenset (aanbestedingsrecht): " + c.controles.length),
    h("ul", {}, c.controles.map((k) => h("li", {}, h("strong", {}, k.title || k.id), ": " + k.text))),
    h("span", { class: "klein" }, "Advies aan de inkoper, geen juridische conclusie."));
}

// Stap 3: de export van de eisen.
function exportScherm() {
  if (!res) return h("section", { class: "kaart" }, h("p", { class: "laden" }, "Rekenen…"));
  const g = groepeer(c, res);
  const caseKey = (c.cases.find((x) => x.key === s.caseKey) || {}).key || "inkoop";
  const openTekst = "Hoi,\n\nVoor de aanbesteding staan nog vragen open. Kun jij ze beantwoorden?\n\n" +
    [...new Set(g.open.map((x) => x.reden))].map((k) => "- " + vraag(c, k).label).join("\n") + "\n\nDank je!";
  return h("section", { class: "kaart" },
    h("div", { style: "display:flex;flex-direction:column;gap:8px" },
      stapnr(S.EXPORT, "Export"), h("h1", {}, "Klaar voor je bestek"),
      h("p", { style: "font-size:17px" }, "Het document bevat je eisen en gunningscriteria met bron, de open vragen, en de verantwoording van wat je hebt weggelaten.")),
    res.conflict_blokkeert && h("div", { class: "fout", role: "alert" },
      "Een blokkerend conflict: zo kan de inkoop niet door. Het document vermeldt dit; pas eerst de behoefte aan."),
    document_(g),
    h("div", { class: "knoppen" },
      h("button", { type: "button", class: "knop", onclick: () => download("pve-digitale-autonomie-" + caseKey + ".md", markdown(c, s, res, g)) }, "Download Markdown (.md)"),
      h("button", { type: "button", class: "knop wit", onclick: () => window.print() }, "Afdrukken of opslaan als PDF"),
      g.open.length > 0 && h("a", { href: mailto("Open vragen voor de aanbesteding", openTekst) }, "Stuur open vragen door")));
}

function navigatie() {
  if (s.stap === 0) return "";
  const lijst = secties();
  const i = lijst.indexOf(SECTIES[s.pagina]);
  const vorige = s.stap === S.BEHOEFTE && i > 0 ? lijst[i - 1] : null;
  const volgende = s.stap === S.BEHOEFTE && i < lijst.length - 1 ? lijst[i + 1] : null;
  const terug = () => vorige ? ga({ stap: S.BEHOEFTE, pagina: pagina(vorige) })
    : ga({ stap: Math.max(0, s.stap - 1), pagina: s.stap === S.WET ? pagina(lijst[lijst.length - 1]) : 0 });
  const verder = () => volgende ? ga({ stap: S.BEHOEFTE, pagina: pagina(volgende) })
    : ga({ stap: Math.min(N, s.stap + 1), pagina: s.stap === S.START ? pagina(lijst[0]) : 0 });
  const label = {
    [S.BEHOEFTE]: volgende ? "Volgende: " + volgende.toLowerCase() + " ›" : "Volgende: wettelijk kader ›",
    [S.WET]: "Volgende: classificatie ›", [S.CLASSIFICATIE]: "Volgende: SEAL-niveau ›",
    [S.SEAL]: "Bekijk je eisen ›", [S.EISEN]: "Naar export ›" }[s.stap];
  return h("div", { class: "nav" },
    h("button", { type: "button", class: "knop wit", onclick: terug }, "‹ Vorige"),
    s.stap < N && !(s.stap === S.EISEN && res?.conflict_blokkeert) && h("button", { type: "button", class: "knop", onclick: verder }, label));
}

function voet() {
  const el = document.getElementById("voet");
  el.replaceChildren(h("span", {}, "Demo: laad case"),
    ...c.cases.map((x) => h("button", { type: "button", onclick: () => zet(caseStaat(x, { stap: s.stap, rol: s.rol, pagina: s.pagina })) }, x.label)),
    h("span", { style: "margin-left:auto" }, h("a", { href: "samenhang.html" }, "Hoe hangt dit samen? ›")));
}

function render() {
  if (!(s.stap >= 0 && s.stap <= N)) s = { ...s, stap: 0 };
  paneel();
  voet();
  const main = document.getElementById("inhoud");
  const scherm = [start, behoefte, wetScherm, classificatie, seal, eisen, exportScherm][s.stap]();
  main.replaceChildren(scherm, navigatie());
  if (fouten) fout(main, fouten);
}

render();
herbereken();
