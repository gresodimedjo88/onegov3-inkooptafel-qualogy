// De volledige classificatietoets (BIV + proceskritikaliteit). De uitkomst rekent OpenFisca.
import { bereken, bewaar, fout, h, inhoud, KEYS, kopSchermen, laad, wizardStaat } from "./common.js";

const c = await inhoud();
const T = c.toets;
document.body.prepend(kopSchermen("toets.html"));
const main = document.getElementById("inhoud");
let s = laad(KEYS.TOETS_KEY, null) ?? { invoer: {}, object: "", tab: "0" };
let res = null, teller = 0;

const UIT = ["proceskritikaliteit", "proceskritikaliteit_reden", "beschikbaarheid", "beschikbaarheid_bepaald_door",
             "integriteit", "integriteit_bepaald_door", "vertrouwelijkheid", "vertrouwelijkheid_bepaald_door"];
const mooi = (t) => t.replaceAll("-", " ").replace(/^./, (x) => x.toUpperCase());

async function reken() {
  const nr = ++teller;
  try {
    const r = await bereken({ t: s.invoer }, UIT);
    if (nr === teller) { res = r.t; render(); }
  } catch (e) { fout(main, e); }
}

function zet(patch, opnieuw = true) {
  s = { ...s, ...patch };
  bewaar(KEYS.TOETS_KEY, s);
  render();
  if (opnieuw) reken();
}

// Nog een keer klikken op het gekozen antwoord wist het.
function antwoord(key, waarde) {
  const invoer = { ...s.invoer };
  if (invoer[key] === waarde) delete invoer[key]; else invoer[key] = waarde;
  zet({ invoer });
}

function vraag(key, titel, opties, hulp) {
  return h("fieldset", {}, h("legend", {}, titel), hulp && h("span", { class: "hulp" }, hulp),
    h("div", { class: "pillen", role: "radiogroup" }, opties.map(([w, l]) =>
      h("button", { type: "button", class: "pil", role: "radio", "aria-checked": String(s.invoer[key] === w), onclick: () => antwoord(key, w) }, l))));
}

const TABS = [["0", "Proces"], ["B", "Beschikbaarheid"], ["I", "Integriteit"], ["V", "Vertrouwelijkheid"]];

function tab0() {
  const pk = T.proceskritikaliteit;
  return [
    h("label", { style: "display:flex;flex-direction:column;gap:6px;font-weight:700" }, "Wat toets je? (proces, systeem of gegevens)",
      h("input", { type: "text", value: s.object || "", style: "font:inherit;padding:10px;border:1px solid #999",
        onchange: (e) => zet({ object: e.target.value }, false) })),
    vraag("formeel_kritiek", "Is het proces formeel als kritiek aangewezen?", [["ja", "Ja"], ["nee", "Nee"]]),
    vraag("gevolg_72u", "Wat zijn de gevolgen als het proces 72 uur uitvalt?", pk.gevolg_72u.map((o) => [o.naam, mooi(o.label)])),
    vraag("noodoplossing", "Is er een betrouwbare noodoplossing?", pk.noodoplossing.map((o) => [o.naam, mooi(o.label)])),
    vraag("oordeel_proceseigenaar", "Oordeel van de proceseigenaar", pk.waarden.map((w) => [w.id, w.label]),
      "Het oordeel van de proceseigenaar gaat voor. Laat het leeg om het uit de vragen hierboven af te leiden."),
    h("div", { class: "uitleg" }, pk.waarden.map((w) => h("span", {}, h("strong", {}, w.label), ": " + w.when))),
  ];
}

function tabB() {
  return [h("p", {}, T.beschikbaarheid.vraag), h("p", { class: "hulp" }, T.beschikbaarheid.noot),
    T.beschikbaarheid.vragen.map((q) => vraag(q.id, q.id + " · " + q.topic, q.keuzes.map((k) => [k.naam, mooi(k.label) + " (" + k.score + ")"]), q.text))];
}

function tabI() {
  const schaal = Object.entries(T.schaal).map(([n, l]) => [Number(n), n + " · " + l]);
  return [h("p", {}, T.integriteit.vraag), h("p", { class: "hulp" }, T.integriteit.noot),
    T.integriteit.vragen.map((q) => vraag(q.id, q.id + " · " + q.topic, schaal, q.text))];
}

function tabV() {
  return [h("div", { class: "uitleg" }, T.vertrouwelijkheid.niveaus.map((n) => h("span", {}, h("strong", {}, n.label), ": " + n.description))),
    T.vertrouwelijkheid.vragen.map((q) => vraag(q.id, q.id + " · " + q.topic, [["ja", "Ja"], ["nee", "Nee"], ["weet_ik_niet", "Weet ik niet"]], q.text)),
    h("p", { class: "hulp" }, "Geheim bij een ja op V1, V2, V3 of V7. Vertrouwelijk bij een ja op V4, V5 of V6. Openbaar als alles nee is en V8 ja. Anders onbekend: eerst uitzoeken, niet gokken.")];
}

function uitkomst() {
  if (!res) return h("div", { class: "info" }, h("span", { class: "laden" }, "Rekenen…"));
  const score = (n) => (n ? n + " van 5" : "nog niet te bepalen");
  const rij = (k, w, d) => h("tr", {}, h("td", {}, h("strong", {}, k)), h("td", {}, w, d && h("span", { class: "hulp", style: "display:block" }, d)));
  const door = (x) => (x ? "bepaald door " + x : "");
  const bio = (t, n) => (n ? T[t].bio2[n] : "");
  return h("div", { class: "toets-uitkomst" },
    h("div", { class: "info" }, h("strong", {}, "Uitkomst (berekend door OpenFisca)"),
      h("table", {}, h("tbody", {},
        rij("Proces", res.proceskritikaliteit.replace("_", " "), res.proceskritikaliteit_reden),
        rij("B", score(res.beschikbaarheid), door(res.beschikbaarheid_bepaald_door)),
        rij("I", score(res.integriteit), door(res.integriteit_bepaald_door)),
        rij("V", res.vertrouwelijkheid, door(res.vertrouwelijkheid_bepaald_door))))),
    (res.beschikbaarheid || res.integriteit) ? h("div", { class: "uitleg" },
      res.beschikbaarheid && h("span", {}, h("strong", {}, "BIO2, B: "), bio("beschikbaarheid", res.beschikbaarheid)),
      res.integriteit && h("span", {}, h("strong", {}, "BIO2, I: "), bio("integriteit", res.integriteit))) : "",
    h("div", { class: "knoppen" },
      h("button", { type: "button", class: "knop", onclick: gebruik }, "Gebruik in de wizard"),
      h("button", { type: "button", class: "knop wit klein", onclick: () => zet({ invoer: { ...c.voorbeeld_toets.invoer }, object: c.voorbeeld_toets.object }) }, "Laad voorbeeld"),
      h("button", { type: "button", class: "knop wit klein", onclick: () => zet({ invoer: {}, object: "" }) }, "Leeg beginnen")),
    h("div", { class: "uitleg" }, h("strong", {}, "Na de toets bespreken"),
      T.vervolg.map((v) => h("span", {}, h("strong", {}, v.discuss + ": "), v.record + " (bij " + v.trigger.replaceAll("-", " ") + ")"))));
}

async function gebruik() {
  const w = await wizardStaat();
  bewaar(KEYS.WIZARD_KEY, { ...w, volledig: true, verfijn: true, stap: 2, flow: 2, rol: w.rol || "im" }); // 2 = stap 1, SEAL bepalen (1a classificatie)
  location.href = "index.html";
}

function render() {
  const inhoudTab = { 0: tab0, B: tabB, I: tabI, V: tabV }[s.tab]();
  const n = (p) => Object.keys(s.invoer).filter((k) => k.startsWith(p)).length;
  const telling = { 0: ["formeel_kritiek", "gevolg_72u", "noodoplossing", "oordeel_proceseigenaar"].filter((k) => k in s.invoer).length + "/4",
    B: n("B") + "/7", I: n("I") + "/7", V: n("V") + "/8" };
  main.replaceChildren(
    h("div", { style: "display:flex;flex-direction:column;gap:8px" }, h("h1", {}, "Classificatietoets"),
      h("p", { class: "lead" }, "De volledige toets achter de korte vragen in de wizard. Je antwoorden blijven in deze browser bewaard. Klik nog een keer op een antwoord om het te wissen.")),
    h("div", { class: "toets-kolommen" },
      h("div", { class: "kaart", style: "padding:24px" },
        h("div", { class: "tabs", role: "tablist" }, TABS.map(([id, l]) => h("button", { type: "button", class: "tab", role: "tab",
          "aria-selected": String(s.tab === id), onclick: () => zet({ tab: id }, false) }, l + " (" + telling[id] + ")"))),
        h("div", { role: "tabpanel", style: "display:flex;flex-direction:column;gap:18px" }, inhoudTab)),
      uitkomst()));
}

render();
reken();
