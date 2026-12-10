// Hoe het samenhangt: het rekenspoor van OpenFisca voor jouw wizard, als diagram.
import { behoefteVraag, fout, h, inhoud, kopSchermen, niveauNaam, spoor, toetsStaat, uitleg, uitvoerVariabelen, vraag, WET_STATUS, wizardInvoer, wizardStaat } from "./common.js";

const c = await inhoud();
document.body.prepend(kopSchermen("samenhang.html"));
const main = document.getElementById("inhoud");
const s = await wizardStaat();
const toets = toetsStaat();
const invoer = wizardInvoer(c, s, s.volledig ? toets : null);
let alles = false, tr = null;

const KLEUR = { ok: "#275937", fout: "#D52B1E", open: "#E17000", uit: "#B4B4B4", neutraal: "#535353" };
const SCOPE = new Set(c.vragen.map((q) => q.key));
const UITKOMST = ["proceskritikaliteit", "beschikbaarheid", "integriteit", "vertrouwelijkheid"];
const AFGELEID = c.afgeleid.map((a) => a.key);  // B hoog, I hoog: uit de toets, niet gevraagd
const KORT = { oordeel_proceseigenaar: "Belang proces", beschikbaarheid_kort: "Uitval", integriteit_kort: "Fouten in gegevens",
  vertrouwelijkheid_kort: "Vertrouwelijk", formeel_kritiek: "Formeel kritiek", gevolg_72u: "Gevolg 72 uur", noodoplossing: "Noodoplossing" };
const waarde = (k) => tr[k]?.waarde;

function label(k) {
  const v = waarde(k);
  if (k === "seal_niveau") return "Gekozen niveau\n" + (v ? c.niveaus[v] + " (SEAL-" + v + ")" : "Weet ik niet");
  if (k === "seal_gebruikt") return "Algemeen niveau\n" + niveauNaam(c, v);
  if (k in KORT) return KORT[k] + ": " + String(v).replaceAll("_", " ");
  if (/^[BIV]\d$/.test(k)) return k + ": " + String(v).replaceAll("_", " ");
  if (AFGELEID.includes(k)) return vraag(c, k).short + ": " + String(v).replaceAll("_", " ") + "\n(uit de toets)";
  const bv = !SCOPE.has(k) && behoefteVraag(c, k);
  if (bv || k === "looptijd_jaren") {  // een vraag van stap 0 die feiten zet (behoefte.yaml)
    if (k === "contractwaarde" || k === "looptijd_jaren") {
      return "6.2 " + (k === "contractwaarde" ? "Contractwaarde: " + (v < 0 ? "weet ik niet" : "€ " + Number(v).toLocaleString("nl-NL"))
        : "Looptijd: " + (v < 0 ? "weet ik niet" : v + " jaar"));
    }
    return bv.nr + " " + bv.label.replace(/\?$/, "") + ":\n" + ((bv.options || []).find((o) => o.naam === v)?.label ?? (v === "onbekend" ? "weet ik niet" : v));
  }
  if (SCOPE.has(k)) {
    const q = vraag(c, k);
    return q.short + ": " + ((q.options || []).find((o) => o.naam === v)?.label ?? (v === "onbekend" ? "weet ik niet" : v));
  }
  if (UITKOMST.includes(k)) {
    const door = waarde(k + "_bepaald_door") || waarde("proceskritikaliteit_reden");
    const naam = { proceskritikaliteit: "Proces", beschikbaarheid: "B", integriteit: "I", vertrouwelijkheid: "V" }[k];
    return naam + " = " + String(v || "onbekend").replaceAll("_", " ") + (door ? "\n(" + door + ")" : "");
  }
  const r = c.regels.find((x) => x.var === k);
  if (r) return "Regel: " + r.omdat.replace(/ en een /, "\nen een ") + "\n" + Object.entries(r.doelen).map(([d, n]) => "SOV-" + d + " ≥ SEAL-" + n).join(", ");
  const w = c.wetten.find((x) => x.var === k);
  if (w) return "Wet: " + w.titel + "\n" + w.wet_naam.replace(/ \(.*\)$/, "") + ", " + w.artikel.replace(/ \(.*\)$/, "") + "\n" + WET_STATUS[v][0].toLowerCase();
  if (k.startsWith("seal_sov_")) { const d = k.slice(9); return "SOV-" + d + " " + c.doelen[d] + "\n" + niveauNaam(c, v); }
  const e = c.eisen.find((x) => x.var === k);
  if (e) return e.title + "\n" + { opgenomen: "in bestek", open: "te doen", weggelaten: "niet nodig" }[v];
  return k;
}

// Welke variabelen staan als knoop in het diagram, per kolom.
function kolommen() {
  const antwoorden = Object.keys(invoer).filter((k) => !SCOPE.has(k) && k !== "seal_niveau");
  const regels = c.regels.map((r) => r.var).filter((k) => alles || waarde(k));
  const eisen = c.eisen.map((e) => e.var);
  const sov = Object.keys(c.doelen).map((d) => "seal_sov_" + d)
    .filter((k) => alles || eisen.some((e) => tr[e]?.afhankelijk.includes(k)));
  return [["Jouw antwoorden", [...antwoorden, "seal_niveau"]], ["Uitkomst toets en de inkoop", [...UITKOMST, ...AFGELEID, ...SCOPE]],
          ["Regels", [...regels, "seal_gebruikt"]], ["SEAL per doel en wetten", [...sov, ...c.wetten.map((w) => w.var)]], ["Eisen", eisen]];
}

// Volg afhankelijkheden door verborgen tussenstappen heen (zoals leveranciersafhankelijk).
function bronnen(k, zichtbaar, gezien = new Set()) {
  const uit = new Set();
  for (const d of tr[k]?.afhankelijk || []) {
    if (gezien.has(d)) continue;
    gezien.add(d);
    if (zichtbaar.has(d)) uit.add(d);
    else if (!d.endsWith("_bepaald_door") && d !== "proceskritikaliteit_reden") for (const x of bronnen(d, zichtbaar, gezien)) uit.add(x);
  }
  return [...uit];
}

function kleur(van, naar) {
  const w = c.wetten.find((x) => x.var === naar);
  if (w) {
    const st = waarde(naar), reden = waarde(naar + "_reden");
    if (st === "van_toepassing") return KLEUR.ok;
    return van === reden ? (st === "onbekend" ? KLEUR.open : KLEUR.fout) : KLEUR.uit;
  }
  const e = c.eisen.find((x) => x.var === naar);
  if (e && e.wet) return { opgenomen: KLEUR.ok, open: KLEUR.open, weggelaten: KLEUR.fout }[waarde(naar)];
  if (e) {
    const st = waarde(naar), reden = waarde(naar + "_reden");
    if (st === "opgenomen") return KLEUR.ok;
    const schuldig = reden === "niveau" ? van.startsWith("seal_") : van === reden;
    return schuldig ? (st === "open" ? KLEUR.open : KLEUR.fout) : KLEUR.uit;
  }
  if (c.regels.some((r) => r.var === naar)) return waarde(naar) ? KLEUR.ok : KLEUR.uit;
  if (naar.startsWith("seal_sov_")) return van === "seal_gebruikt" || waarde(van) ? KLEUR.ok : KLEUR.uit;
  if (["beschikbaarheid", "integriteit", "vertrouwelijkheid"].includes(naar)) {
    const door = String(waarde(naar + "_bepaald_door") || "");
    const beslist = door === "korte toets" ? van.endsWith("_kort") : door.split(", ").includes(van);
    return beslist ? KLEUR.ok : KLEUR.uit;
  }
  return KLEUR.ok;
}

const q = (t) => '"' + String(t).replaceAll("\\", "\\\\").replaceAll('"', '\\"').replaceAll("\n", "\\n") + '"';

function dot() {
  const kol = kolommen();
  const zichtbaar = new Set(kol.flatMap(([, ks]) => ks));
  const L = ['digraph G {', 'rankdir=LR; newrank=true; ranksep=0.9; nodesep=0.14; splines=true;',
    'node [shape=box, style="rounded,filled", fillcolor="#FFFFFF", color="#B4B4B4", fontname="Arial", fontsize=11, margin="0.18,0.06"];',
    'edge [arrowsize=0.6, penwidth=1.4];'];
  kol.forEach(([titel, ks], i) => {
    L.push("subgraph cluster_" + i + " { label=" + q(titel) + '; fontname="Arial Bold"; fontsize=13; color="#E6E6E6"; style=rounded;');
    if (ks.length) L.push("{ rank=same; " + ks.join("; ") + "; }");
    for (const k of ks) {
      let fill = "#FFFFFF", rand = "#B4B4B4";
      const v = waarde(k);
      if (c.eisen.some((e) => e.var === k)) [fill, rand] = v === "opgenomen" ? ["#E3EFE6", KLEUR.ok] : v === "open" ? ["#FFF4D6", KLEUR.open] : ["#F3F3F3", "#B4B4B4"];
      else if (c.regels.some((r) => r.var === k)) [fill, rand] = v ? ["#E6F1F8", "#01689B"] : ["#F3F3F3", "#B4B4B4"];
      else if (c.wetten.some((w) => w.var === k)) [fill, rand] = v === "van_toepassing" ? ["#E3EFE6", KLEUR.ok] : v === "onbekend" ? ["#FFF4D6", KLEUR.open] : ["#F3F3F3", "#B4B4B4"];
      else if (i === 0) [fill, rand] = ["#E6F1F8", "#01689B"];
      L.push(k + " [label=" + q(label(k)) + ', fillcolor="' + fill + '", color="' + rand + '"];');
    }
    L.push("}");
  });
  for (const k of zichtbaar) for (const van of bronnen(k, zichtbaar)) {
    const kl = kleur(van, k);
    if (!alles && kl === KLEUR.uit) continue;
    L.push(van + " -> " + k + ' [color="' + kl + '"' + (kl === KLEUR.uit ? ", style=dashed" : "") + "];");
  }
  L.push("}");
  return L.join("\n");
}

async function teken(vak) {
  try {
    const viz = await Viz.instance();
    const svg = viz.renderSVGElement(dot());
    svg.removeAttribute("height");
    svg.setAttribute("width", "100%");
    vak.replaceChildren(svg);
  } catch (e) { fout(main, e); }
}

function keten(e) {
  const st = waarde(e.var);
  const pad = (tr[e.var]?.afhankelijk || []).map((d) => label(d).split("\n").join(" "));
  return h("li", {}, h("strong", {}, e.title + " (" + { opgenomen: "in bestek", open: "te doen", weggelaten: "niet nodig" }[st] + "): "),
    uitleg(c, Object.fromEntries(Object.entries(tr).map(([k, t]) => [k, t.waarde])), e, st, waarde(e.var + "_reden")),
    h("span", { class: "hulp", style: "display:block" }, "Hangt af van: " + pad.join(" · ")));
}

function render() {
  const caseNaam = (c.cases.find((x) => x.key === s.caseKey) || {}).name || "je eigen inkoop";
  const vak = h("div", { class: "diagram", role: "img", "aria-label": "Diagram: van je antwoorden via de regels naar de eisen. De tekstversie staat eronder." },
    h("p", { class: "laden", style: "padding:16px" }, "Diagram tekenen…"));
  main.replaceChildren(
    h("div", { style: "display:flex;flex-direction:column;gap:8px" }, h("h1", {}, "Hoe het samenhangt"),
      h("p", { class: "lead" }, "Het rekenspoor van OpenFisca voor je huidige wizard (" + caseNaam + ", " +
        (s.volledig && toets ? "met de volledige classificatietoets" : "met de korte vragen") + "). Van links naar rechts: je antwoorden, de uitkomst, de regels, het niveau per doel en de wetten, de eisen."),
      h("p", {}, h("a", { href: "index.html" }, "Wijzig je antwoorden in de wizard"), " · ", h("a", { href: "toets.html" }, "Open de classificatietoets"))),
    h("div", { class: "knoppen" },
      h("label", {}, h("input", { type: "checkbox", checked: alles, onchange: (e) => { alles = e.target.checked; render(); } }),
        " Toon alles (ook regels die niet gelden en verbindingen zonder effect)")),
    h("div", { class: "legenda" },
      h("span", {}, h("i", { style: "border-color:" + KLEUR.ok }), "telt mee"),
      h("span", {}, h("i", { style: "border-color:" + KLEUR.fout }), "reden dat een eis wegvalt"),
      h("span", {}, h("i", { style: "border-color:" + KLEUR.open }), "open vraag"),
      h("span", {}, h("i", { style: "border-color:" + KLEUR.uit + ";border-top-style:dashed" }), "geen effect (bij Toon alles)")),
    vak,
    h("h2", {}, "Hetzelfde in tekst"),
    h("ul", { style: "display:flex;flex-direction:column;gap:8px;line-height:1.45" }, c.eisen.map(keten)));
  teken(vak);
}

try {
  tr = await spoor(invoer, uitvoerVariabelen(c));
  render();
} catch (e) { fout(main, e); }
