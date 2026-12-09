// De wizard voor de inkoper (en de informatiemanager). Alle uitkomsten komen van OpenFisca.
import { afgeleid, bereken, bewaar, bron, caseStaat, details, download, fout, groepeer, h, inhoud, KEYS, mailto, markdown,
         niveauNaam, toetsStaat, uitleg, uitvoerVariabelen, vraag, wizardInvoer, wizardStaat } from "./common.js";

const c = await inhoud();
let s = await wizardStaat();
let res = null;
let fouten = null;
let teller = 0;

const STAPPEN = ["Niveau", "Wat koop je in?", "Jouw eisenset", "Export"];
const SECTIES = [...new Set(c.vragen.map((q) => q.section))];

// Alleen vragen die de eisenset nog kunnen veranderen (OpenFisca: vraag_<key>_relevant).
// Zolang er nog niet gerekend is, telt elke vraag mee.
const relevant = (q) => !res || res[q.relevant];
// De thema's met minstens één relevante vraag; het huidige thema blijft staan tot je verder gaat.
function secties() {
  const huidig = SECTIES[s.pagina];
  return SECTIES.filter((x) => x === huidig || c.vragen.some((q) => q.section === x && relevant(q)));
}
const pagina = (sectie) => Math.max(0, SECTIES.indexOf(sectie));
const KORT = [
  { key: "pk", label: "Hoe belangrijk is het proces?", opties: [["ondersteunend", "Ondersteunend"], ["kern", "Kern"], ["kritiek", "Kritiek"]] },
  { key: "b", label: "Hoe erg is een dag uitval?", opties: [["laag", "Op te vangen"], ["hoog", "Direct merkbaar"]] },
  { key: "i", label: "Hoe erg zijn fouten in de gegevens?", opties: [["laag", "Beperkt"], ["hoog", "Groot"]] },
  { key: "v", label: "Hoe vertrouwelijk zijn de gegevens?",
    opties: [["openbaar", "Openbaar"], ["vertrouwelijk", "Vertrouwelijk"], ["geheim", "Geheim"], ["niet_ingevuld", "Weet ik niet"]] },
];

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

function pil(gekozen, waarde, label, kies) {
  return h("button", { type: "button", class: "pil", role: "radio", "aria-checked": String(gekozen === waarde), onclick: kies }, label);
}

function stappenbalk() {
  const nav = document.getElementById("stappen");
  nav.replaceChildren();
  if (s.stap === 0) return;
  nav.append(h("nav", { class: "stappen", "aria-label": "Stappen" }, h("ol", {}, STAPPEN.map((label, i) => {
    const nr = i + 1;
    const cls = nr === s.stap ? "nu" : nr < s.stap ? "klaar" : "";
    return h("li", { class: cls, "aria-current": nr === s.stap ? "step" : null }, h("span", { class: "balk" }), h("span", {}, label));
  }))));
}

function start() {
  return h("section", { style: "display:flex;flex-direction:column;gap:24px" },
    h("div", { style: "display:flex;flex-direction:column;gap:8px" },
      h("h1", { class: "groot" }, "Welke eisen passen bij jouw inkoop?"),
      h("p", { class: "lead" }, "In ongeveer vijf minuten krijg je de eisen voor digitale autonomie die bij je aanbesteding passen, met bron en uitleg. Wat je kunt weglaten, krijg je ook: met de reden erbij.")),
    h("h2", {}, "Wat is je rol?"),
    h("div", { class: "rollen" },
      h("button", { type: "button", class: "rol", onclick: () => zet({ stap: 1, rol: "inkoper", verfijn: false }) },
        h("strong", {}, "Ik ben inkoper"), h("span", {}, "Ik wil eisen en gunningscriteria die ik in mijn bestek kan zetten."), h("span", { class: "start" }, "Start ›")),
      h("button", { type: "button", class: "rol", onclick: () => zet({ stap: 1, rol: "im", verfijn: true }) },
        h("strong", {}, "Ik ben informatiemanager"), h("span", {}, "Ik bepaal hoe soeverein een systeem moet zijn, met de classificatietoets."), h("span", { class: "start" }, "Start ›"))));
}

function toetsUitkomst() {
  if (!res) return "";
  const s2 = (x) => (x ? x + " van 5" : "onbekend");
  return "Toetsuitkomst: proces " + res.proceskritikaliteit.replace("_", " ") + " · B " + s2(res.beschikbaarheid) +
    " · I " + s2(res.integriteit) + " · V " + res.vertrouwelijkheid;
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
    h("strong", {}, regels.length ? "Niveau " + c.niveaus[basis] + ", met uitzonderingen:" : "Alle onderwerpen volgen niveau " + c.niveaus[basis] + "."),
    regels.map((r) => h("span", {}, r)),
    h("span", { class: "hulp" }, toetsUitkomst()));
}

function stap1() {
  const toets = toetsStaat();
  const opties = [1, 2, 3, 4, 0];
  const verfijn = h("div", { class: "verfijn" },
    h("button", { type: "button", class: "kop", "aria-expanded": String(s.verfijn), onclick: () => zet({ verfijn: !s.verfijn }, false) },
      (s.verfijn ? "▾ " : "▸ ") + "Verfijnen met de classificatietoets ", h("span", { class: "grijs" }, "(voor de informatiemanager, optioneel)")));
  if (s.verfijn) {
    const vragen = h("div", { class: "vragen" });
    if (s.volledig && toets) {
      vragen.append(h("div", { class: "info" },
        h("strong", {}, "Je gebruikt de uitkomst van de volledige classificatietoets."),
        h("span", {}, toets.object ? "Toets voor: " + toets.object : ""),
        h("span", {}, h("a", { href: "toets.html" }, "Bekijk of wijzig de toets ›"), " · ",
          h("button", { type: "button", class: "linkknop", onclick: () => zet({ volledig: false }) }, "Gebruik de korte vragen"))));
    } else {
      for (const q of KORT) {
        vragen.append(h("fieldset", {}, h("legend", {}, q.label), h("div", { class: "pillen", role: "radiogroup" },
          q.opties.map(([w, l]) => pil(s.kort[q.key], w, l, () => zet({ kort: { ...s.kort, [q.key]: w }, volledig: false }))))));
      }
      vragen.append(h("span", { class: "hulp" }, "Liever alle vragen van de toets? ",
        h("a", { href: "toets.html" }, "Open de volledige classificatietoets ›")));
    }
    vragen.append(verfijnSamenvatting());
    verfijn.append(vragen);
  }
  return h("section", { class: "kaart" },
    h("div", { style: "display:flex;flex-direction:column;gap:6px" },
      h("span", { class: "stapnr" }, "Stap 1 van 4"),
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
    verfijn);
}

function stap2() {
  const sectie = SECTIES[s.pagina] ?? SECTIES[0];
  const lijst = secties();
  const alle = c.vragen.filter((q) => q.section === sectie);
  const qs = s.alleVragen ? alle : alle.filter(relevant);
  const overgeslagen = alle.length - alle.filter(relevant).length;
  const g = res ? groepeer(c, res) : null;
  return h("section", { class: "kaart groot" },
    h("div", { style: "display:flex;flex-direction:column;gap:6px" },
      h("span", { class: "stapnr" }, "Stap 2 van 4 · thema " + (lijst.indexOf(sectie) + 1) + " van " + lijst.length),
      h("h1", {}, sectie)),
    !qs.length && h("p", {}, "Geen vragen meer in dit thema: je antwoorden tot nu toe maken ze overbodig."),
    qs.map((q) => h("fieldset", {}, h("legend", {}, q.label), h("div", { class: "pillen", role: "radiogroup" },
      q.options.map((o) => pil(s.scope[q.key], o.naam, o.label, () => zet({ scope: { ...s.scope, [q.key]: o.naam } }))),
      q.unknown && pil(s.scope[q.key], "onbekend", "Weet ik niet", () => zet({ scope: { ...s.scope, [q.key]: "onbekend" } }))),
      q.help && h("span", { class: "hulp" }, q.help),
      !relevant(q) && h("span", { class: "hulp" }, "Verandert je eisenset niet meer, door je andere antwoorden."))),
    overgeslagen > 0 && h("span", { class: "hulp" },
      (s.alleVragen ? "Ook getoond: " : "Overgeslagen: ") + overgeslagen + (overgeslagen === 1 ? " vraag die" : " vragen die") +
      " je eisenset niet meer verander" + (overgeslagen === 1 ? "t" : "en") + ". ",
      h("button", { type: "button", class: "linkknop", onclick: () => zet({ alleVragen: !s.alleVragen }, false) },
        (s.alleVragen ? "Verberg " : "Toon ") + (overgeslagen === 1 ? "hem" : "ze") + (s.alleVragen ? "" : " toch"))),
    h("div", { class: "teller", "aria-live": "polite" }, g
      ? ["Tot nu toe: ", h("strong", {}, g.in.length), " in je bestek · ", h("strong", {}, g.open.length), " te doen · ", h("strong", {}, g.uit.length), " niet nodig"]
      : "Rekenen…"));
}

function waarschuwing(eis) {
  for (const w of c.waarschuwingen) if (res["waarschuwing_" + w.id] && w.tekst[eis.id]) return w.tekst[eis.id];
  return "";
}

function stap3() {
  if (!res) return h("section", { class: "kaart" }, h("p", { class: "laden" }, "Rekenen…"));
  const g = groepeer(c, res);
  const tab = s.tab || (g.open.length ? "open" : "in");
  const lijst = tab === "open" ? g.open : tab === "in" ? g.in : g.uit;
  const een = (n, enk, mv) => n + " " + (n === 1 ? enk : mv);
  let zin = "Voor deze inkoop " + (g.in.length === 1 ? "hoort " : "horen ") + een(g.in.length, "eis", "eisen") + " in je bestek.";
  if (g.open.length) zin += " " + een(g.open.length, "hangt", "hangen") + " nog af van een vraag.";
  if (g.uit.length) zin += " " + een(g.uit.length, "is", "zijn") + " niet nodig; de redenen staan klaar voor je verantwoording.";
  const intro = { open: "Beantwoord deze vragen eerst: de tool gokt niet.",
    in: "Deze eisen en gunningscriteria zet je in je bestek. Klik voor tekst en bron.",
    out: "Deze eisen laat je weg. Met deze redenen kun je dat verdedigen." };
  const tabs = [["open", "Te doen (" + g.open.length + ")"], ["in", "In je bestek (" + g.in.length + ")"], ["out", "Niet nodig (" + g.uit.length + ")"]];
  const kaarten = lijst.map(({ eis, reden }) => {
    const open = s.open === eis.id;
    const w = tab === "in" ? waarschuwing(eis) : "";
    const ko = eis.type === "eis";
    const [badge, cls] = tab === "open" ? ["Te doen", "todo"] : tab === "out" ? ["Niet nodig", "niet"] : ko ? ["Eis", "eis"] : ["Gunning", "gunning"];
    const status = tab === "open" ? "open" : tab === "out" ? "weggelaten" : "opgenomen";
    const body = tab === "in" ? eis.text : uitleg(c, res, eis, status, reden);
    const meta = tab === "in" ? "Bron: " + bron(eis) + " · " + uitleg(c, res, eis, status, reden)
      : tab === "out" ? "Komt mee in de verantwoording van je export." : "Bron: " + bron(eis);
    const naarToets = tab === "open" && afgeleid(c, reden);
    const beantwoord = naarToets ? { stap: 1, verfijn: true, tab: null, open: null }
      : { stap: 2, pagina: pagina(vraag(c, reden).section), tab: null, open: null };
    return h("div", { class: "item" },
      h("button", { type: "button", "aria-expanded": String(open), onclick: () => zet({ open: open ? null : eis.id }, false) },
        h("span", { class: "badge " + cls }, badge), h("strong", {}, eis.title),
        w && h("span", { class: "badge onderbouw" }, "Onderbouw"), h("span", { class: "chev", "aria-hidden": "true" }, open ? "▲" : "▼")),
      open && h("div", { class: "body" }, h("span", {}, body), h("span", { class: "meta" }, meta),
        tab === "in" && details(eis).map(([k, v]) => h("span", { class: "meta" }, h("strong", {}, k + ": "), v)),
        w && h("span", { class: "waarschuwing" }, w),
        tab === "open" && h("button", { type: "button", class: "knop klein", style: "align-self:flex-start",
          onclick: () => zet(beantwoord, false) }, naarToets ? "Naar de toets" : "Beantwoord nu")));
  });
  return h("section", { class: "kaart" },
    h("div", { style: "display:flex;flex-direction:column;gap:8px" },
      h("span", { class: "stapnr" }, "Stap 3 van 4"), h("h1", {}, "Jouw eisenset"), h("p", { class: "lead" }, zin)),
    h("div", { class: "tabs", role: "tablist", "aria-label": "Eisenset" }, tabs.map(([id, label]) =>
      h("button", { type: "button", class: "tab", role: "tab", "aria-selected": String(tab === id), onclick: () => zet({ tab: id, open: null }, false) }, label))),
    h("p", { class: "hulp" }, intro[tab]),
    h("div", { class: "lijst", role: "tabpanel" }, kaarten.length ? kaarten : h("p", {}, "Niets te doen. Alles is beantwoord.")));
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
    h("span", {}, "1. Eisen (knock-out): " + ko.length), h("ul", {}, ko.map(eisRegel)),
    h("span", {}, "2. Gunningscriteria: " + gun.length), h("ul", {}, gun.map(eisRegel)),
    h("span", {}, "3. Nog te beantwoorden: " + g.open.length), h("ul", {}, g.open.map((x) => h("li", {}, x.eis.title + ": " + vraag(c, x.reden).label))),
    h("span", {}, "4. Verantwoording weggelaten eisen: " + g.uit.length),
    h("ul", {}, g.uit.map((x) => h("li", {}, h("strong", {}, x.eis.title), ": " + uitleg(c, res, x.eis, "weggelaten", x.reden)))),
    h("span", {}, "5. Controles op de eisenset (aanbestedingsrecht): " + c.controles.length),
    h("ul", {}, c.controles.map((k) => h("li", {}, h("strong", {}, k.title || k.id), ": " + k.text))),
    h("span", { class: "klein" }, "Advies aan de inkoper, geen juridische conclusie."));
}

function stap4() {
  if (!res) return h("section", { class: "kaart" }, h("p", { class: "laden" }, "Rekenen…"));
  const g = groepeer(c, res);
  const caseKey = (c.cases.find((x) => x.key === s.caseKey) || {}).key || "inkoop";
  const openTekst = "Hoi,\n\nVoor de aanbesteding staan nog vragen open. Kun jij ze beantwoorden?\n\n" +
    [...new Set(g.open.map((x) => x.reden))].map((k) => "- " + vraag(c, k).label).join("\n") + "\n\nDank je!";
  return h("section", { class: "kaart" },
    h("div", { style: "display:flex;flex-direction:column;gap:8px" },
      h("span", { class: "stapnr" }, "Stap 4 van 4"), h("h1", {}, "Klaar voor je bestek"),
      h("p", { style: "font-size:17px" }, "Het document bevat je eisen en gunningscriteria met bron, de open vragen, en de verantwoording van wat je hebt weggelaten.")),
    document_(g),
    h("div", { class: "knoppen" },
      h("button", { type: "button", class: "knop", onclick: () => download("pve-digitale-autonomie-" + caseKey + ".md", markdown(c, s, res, g)) }, "Download Markdown (.md)"),
      h("button", { type: "button", class: "knop wit", onclick: () => window.print() }, "Afdrukken of opslaan als PDF"),
      g.open.length > 0 && h("a", { href: mailto("Open vragen voor de aanbesteding", openTekst) }, "Stuur open vragen door")));
}

function navigatie() {
  if (s.stap === 0) return "";
  // Bladeren gaat langs de thema's die nog relevante vragen hebben.
  const lijst = secties();
  const i = lijst.indexOf(SECTIES[s.pagina]);
  const vorige = s.stap === 2 && i > 0 ? lijst[i - 1] : null;
  const volgende = s.stap === 2 && i < lijst.length - 1 ? lijst[i + 1] : null;
  const terug = () => vorige ? zet({ pagina: pagina(vorige) }, false)
    : zet({ stap: Math.max(0, s.stap - 1), pagina: s.stap === 3 ? pagina(lijst[lijst.length - 1]) : 0 }, false);
  const verder = () => volgende ? zet({ pagina: pagina(volgende) }, false)
    : zet({ stap: Math.min(4, s.stap + 1), pagina: pagina(lijst[0]), tab: null, open: null }, false);
  const label = s.stap === 1 ? "Volgende: wat koop je in? ›" : s.stap === 2 ? (volgende ? "Volgende: " + volgende.toLowerCase() + " ›" : "Bekijk je eisenset ›") : "Naar export ›";
  return h("div", { class: "nav" },
    h("button", { type: "button", class: "knop wit", onclick: terug }, "‹ Vorige"),
    s.stap < 4 && h("button", { type: "button", class: "knop", onclick: verder }, label));
}

function voet() {
  const el = document.getElementById("voet");
  el.replaceChildren(h("span", {}, "Demo: laad case"),
    ...c.cases.map((x) => h("button", { type: "button", onclick: () => zet(caseStaat(x, { stap: s.stap, rol: s.rol, verfijn: s.verfijn, pagina: s.pagina })) }, x.label)),
    h("span", { style: "margin-left:auto" }, h("a", { href: "samenhang.html" }, "Hoe hangt dit samen? ›")));
}

function render() {
  stappenbalk();
  voet();
  const main = document.getElementById("inhoud");
  const scherm = [start, stap1, stap2, stap3, stap4][s.stap]();
  main.replaceChildren(scherm, navigatie());
  if (fouten) fout(main, fouten);
}

render();
herbereken();
