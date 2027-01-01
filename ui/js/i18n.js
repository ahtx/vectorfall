// Explicit UI translations: English is the base, other locales overlay it. There is no DOM walker: call t() at the
// place that renders the text, so data and model identifiers are never translated by accident.
const BASE = "en";
const STORE = "vf.lang";
const SUPPORTED = new Set(["en", "tr"]);

export function makeTranslator(en = {}, overlay = {}, locale = BASE) {
  const dict = locale === BASE ? en : overlay;
  return (key, fallback) => {
    const value = dict && dict[key];
    if (value != null && value !== "") return value;
    const base = en && en[key];
    if (base != null && base !== "") return base;
    return fallback !== undefined ? fallback : key;
  };
}

export let t = makeTranslator({});
let locale = BASE;

async function load(code) {
  const r = await fetch(`/i18n/${code}.json`, { cache: "no-cache" });
  if (!r.ok) throw new Error(`i18n ${code}: ${r.status}`);
  return r.json();
}

function fromQuery() {
  try { return new URLSearchParams(location.search).get("lang"); } catch (e) { return null; }
}
function fromStore() {
  try { return localStorage.getItem(STORE); } catch (e) { return null; }
}
function pickLocale() {
  const q = fromQuery();
  if (SUPPORTED.has(q)) return q;
  const stored = fromStore();
  if (SUPPORTED.has(stored)) return stored;
  return BASE;
}

export function currentLocale() { return locale; }

export async function init() {
  let en = {};
  try { en = await load(BASE); } catch (e) { console.warn("i18n: English base could not be loaded", e); }
  let next = pickLocale();
  let overlay = {};
  if (next !== BASE) {
    try { overlay = await load(next); }
    catch (e) { console.warn(`i18n: ${next} could not be loaded; falling back to English`, e); next = BASE; }
  }
  locale = next;
  t = makeTranslator(en, overlay, locale);
  document.documentElement.lang = locale;
  return locale;
}

// One accessible control in the top bar. The first proof reloads after the choice: deterministic, and it keeps
// every view's existing render path intact. A live re-render can follow once the key contract is settled.
export function mountLangButton(btn = document.getElementById("lang")) {
  if (!btn) return;
  const tr = currentLocale() === "tr";
  btn.textContent = tr ? "TR" : "EN";
  btn.title = tr ? "Switch to English" : "Türkçeye geç";
  btn.setAttribute("aria-label", tr ? "Dil: Türkçe. İngilizceye geç." : "Language: English. Switch to Turkish.");
  btn.addEventListener("click", () => {
    const next = currentLocale() === "tr" ? "en" : "tr";
    try { localStorage.setItem(STORE, next); } catch (e) { /* private mode */ }
    const u = new URL(location.href);
    u.searchParams.set("lang", next);
    location.assign(u.toString());
  });
}
