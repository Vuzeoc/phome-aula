// PHome Aula – sidepanelet. Data hentes med websocket-kommandoen phome_aula/data, når sensor.phome_aula ændrer sig; følger Home Assistants tema.
const E = "sensor.phome_aula";
// ugenoter/huskeliste: **fed** fra Aula bliver fed – efter esc, så teksten aldrig kan indsætte HTML
const fmt = (s) => esc(s).replace(/\*\*([^*\n]+?)\*\*/g, "<b>$1</b>");
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const iso = (d) => d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0");
const plusDage = (d, n) => { const x = new Date(d); x.setDate(x.getDate() + n); return x; };
const DAGE = ["søn", "man", "tirs", "ons", "tors", "fre", "lør"];
const KL = (v) => (v ? String(v).slice(0, 5).replace(":", ".") : "");
const kortDato = (s) => { const x = new Date(s + "T00:00:00"); return isNaN(x) ? s : DAGE[x.getDay()] + " " + x.getDate() + "/" + (x.getMonth() + 1); };
const min = (v) => { if (!v) return null; const p = String(v).split(":"); return +p[0] * 60 + +p[1]; };

// Ting at pakke: AI'ens "medbring" + faste ord i aftalens navn
const ORD = [[/svøm/i, "svømmetøj og håndklæde"], [/gymnast|idræt|sport/i, "idrætstøj"], [/tur|udflugt|skov/i, "tøj efter vejret"], [/madpakke/i, "madpakke"]];
function pak(aftaler, dato) {
  const r = [];
  // aftaler fra skemaet sidst: står tingen også i en besked, er den bekræftet. "Natur/teknologi" er ikke en tur,
  // og i skemaet står læreren efter sidste komma ("Dansk, Laura Skovgaard" er ikke en skovtur)
  for (const e of aftaler.filter((x) => x.dato === dato).sort((x, y) => !!x.skema - !!y.skema)) {
    const navn = (e.skema ? e.navn.replace(/,[^,]*$/, "") : e.navn).replace(/natur|kultur|litteratur|struktur|transport/gi, "");
    if (e.medbring) r.push(e.medbring);
    for (const [re, ting] of ORD) {
      const f = ting.split(" ")[0].toLowerCase();
      if (re.test(navn) && !r.some((x) => x.toLowerCase().includes(f))) r.push(ting + (e.skema ? " (efter skemaet)" : ""));
    }
  }
  return r;
}

// fra = dage frem (0, 7 eller 14): i er dage fra i dag, så "I dag"/"I morgen" kun står i den første uge
function uge(aftaler, nu, fra = 0) {
  return Array.from({ length: 7 }, (_, n) => {
    const i = fra + n, d = plusDage(nu, i);
    return { i, dag: d.getDate(), navn: i === 0 ? "I dag" : i === 1 ? "I morgen" : DAGE[d.getDay()], aftaler: aftaler.filter((e) => e.dato === iso(d)) };
  });
}

// Barnets dag: tekst + tidslinje 06–17
function lige_nu(b, nu) {
  const nm = nu.getHours() * 60 + nu.getMinutes();
  const ind = min(b.ind), ud = min(b.ud);
  const gaaet = b.status === "Gået", til = !gaaet && ind !== null;
  let tekst, under, slags;
  if (["unavailable", "unknown"].includes(b.status)) [tekst, under, slags] = ["Ukendt lige nu", "Aula svarer ikke", "mut"];
  else if (gaaet) [tekst, under, slags] = ["Gået hjem kl. " + KL(b.ud), "Kom kl. " + KL(b.ind) + " · gik kl. " + KL(b.ud), "mut"];
  else if (til) [tekst, under, slags] = [["På tur", "Sover"].includes(b.status) ? b.status : b.institution ? "I " + b.institution : "Kommet", "Kom kl. " + KL(b.ind), "ok"];
  else [tekst, under, slags] = [b.status || "Ukendt", b.institution, "warn"];
  const pc = (m) => Math.max(0, Math.min(100, ((m - 360) / (1020 - 360)) * 100));
  const fra = ind !== null ? pc(ind) : 0, til_ = ind !== null ? pc(gaaet && ud !== null ? ud : nm) : 0;
  return { tekst, under, slags, fra, bredde: Math.max(0, til_ - fra), nu: pc(nm) };
}

// Planlagt komme/gå for et barn en dag: "08.00–16.25", "Ferie" eller ""
function planlagt(tider, fornavn, dato) {
  const d = ((tider || {})[fornavn] || []).find((x) => x.dato === dato);
  if (!d) return "";
  if (d.ferie) return "Ferie";
  return d.ind || d.ud ? KL(d.ind) + "–" + KL(d.ud) : "";
}

// Lukkedag på en dato (navn) – ellers ""
function lukketPaa(lukket, dato) {
  const l = (lukket || []).find((x) => x.fra <= dato && dato <= x.til);
  return l ? l.titel : "";
}

function opslagTid(t, nu) {
  const x = new Date(t), i0 = new Date(nu); i0.setHours(0, 0, 0, 0);
  const n = Math.round((new Date(x.getFullYear(), x.getMonth(), x.getDate()) - i0) / 864e5);
  const kl = String(x.getHours()).padStart(2, "0") + "." + String(x.getMinutes()).padStart(2, "0");
  return n === 0 ? "I dag " + kl : n === -1 ? "I går " + kl : DAGE[x.getDay()] + " " + x.getDate() + "/" + (x.getMonth() + 1);
}

// Farvetemaer (indstillinger.tema): a1–a3 er kortenes accenter, b0–b3 børnenes farver. Alle er mellemtoner, der står mindst 3:1 mod
// både lyst og mørkt kort; farvet tekst blandes med temaets tekstfarve (--t i CSS) og når 4,5:1. Ingen ligger i advarslens rød/orange.
const TEMAER = {
  taskehuset: { a1: "#2C66D1", a2: "#2A8C50", a3: "#B8860B", b0: "#C43D8A", b1: "#0E8A93", b2: "#5E9A1F", b3: "#4A6FD6" },
  solnedgang: { a1: "#A04C9A", a2: "#D4477A", a3: "#B8860B", b0: "#4F68D2", b1: "#5F8F2B", b2: "#9A58C4", b3: "#0F8F86" },
  hav: { a1: "#0E7C86", a2: "#3B66C4", a3: "#11958F", b0: "#CF4384", b1: "#4A8F2A", b2: "#8660C9", b3: "#607D8B" },
};

// Egne stregikoner, 24 × 24
const IK = {
  sol: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
  taske: '<path d="M9 7V5.5a3 3 0 0 1 6 0V7"/><rect x="5" y="7" width="14" height="14" rx="3.5"/><path d="M9 14h6"/>',
  brev: '<rect x="3" y="5" width="18" height="14" rx="2.5"/><path d="m4 8 8 5.5L20 8"/>',
  klokke: '<path d="M6 17v-6a6 6 0 0 1 12 0v6l1.5 1.5h-15z"/><path d="M10.5 21h3"/>',
  uge: '<rect x="3" y="5" width="18" height="16" rx="2.5"/><path d="M3 10h18M8 3v4M16 3v4"/>',
  ferie: '<path d="M3 12a9 9 0 0 1 18 0z"/><path d="M12 12v9M8 21h8"/>',
  bog: '<path d="M12 7c-2-1.6-5-2-8-2v13c3 0 6 .4 8 2 2-1.6 5-2 8-2V5c-3 0-6 .4-8 2z"/><path d="M12 7v13"/>',
  liste: '<path d="M9 6h11M9 12h11M9 18h11M4.5 6h.01M4.5 12h.01M4.5 18h.01"/>',
  opslag: '<rect x="4" y="3" width="16" height="18" rx="2.5"/><path d="M8 8h8M8 12h8M8 16h5"/>',
  snak: '<path d="M20 12a8 8 0 0 1-11.8 7L4 20l1-4.2A8 8 0 1 1 20 12z"/>',
  flue: '<path d="m5 12.5 4.5 4.5L19 7.5"/>',
  obs: '<path d="M12 4 2.8 19.5h18.4z"/><path d="M12 10v4.5M12 17.2h.01"/>',
  stjerne: '<path d="m12 3.5 2.6 5.4 5.9.8-4.3 4.1 1 5.9-5.2-2.8-5.2 2.8 1-5.9-4.3-4.1 5.9-.8z"/>',
};
const svg = (n) => `<svg class="ik" viewBox="0 0 24 24" aria-hidden="true">${IK[n]}</svg>`;
const ikon = (n, kl = "") => `<span class="mrk${kl}">${svg(n)}</span>`;
// Kortets hoved: mærke (ikon eller barnets forbogstav) + overskrift + evt. tekst til højre. Teksterne skal være esc()'et.
const hoved = (mrk, titel, hoejre = "") => `<div class="hoved">${mrk}<div class="lille">${titel}</div>${hoejre ? `<div class="lille hj">${hoejre}</div>` : ""}</div>`;

// Taskehuset = brand/kit/taskehuset-symbol-lille.svg (vises under 48 px). Farverne sættes i CSS efter lys eller mørk bund.
const LOGO = `<svg viewBox="0 0 256 256" aria-hidden="true"><path class="l1" fill-rule="evenodd" d="M52 114 H204 V186 A24 24 0 0 1 180 210 H76 A24 24 0 0 1 52 186 Z M52 146 A28 28 0 0 0 80 174 H176 A28 28 0 0 0 204 146 V168 A28 28 0 0 1 176 196 H80 A28 28 0 0 1 52 168 Z"/><path class="l1" d="M78 160 H106 V200 H78 Z M150 160 H178 V200 H150 Z"/><path class="l2" d="M28 104 L128 46.26 L228 104 Z M174 50 H200 V90 H174 Z"/></svg>`;

// --a = elementets accent. --t = accenten som tekst (blandet med temaets tekstfarve), --s = accenten som tonet flade, --mut = dæmpet tekst.
const CSS = `
:host{display:block;min-height:100vh;background:var(--primary-background-color);color:var(--primary-text-color);font-family:var(--ha-font-family-body,Roboto,sans-serif)}
*{box-sizing:border-box;--t:var(--a);--s:transparent}
.side{--ok:#2A8C50;--adv:#CC4A0F;--a:var(--a1);--l1:#2C66D1;--l2:#2A8C50;--lb:#FFF4E2;--kb:var(--card-background-color,#fff);--mut:var(--secondary-text-color)}
@supports (color:color-mix(in srgb,red,red)){*{--t:color-mix(in srgb,var(--a) 60%,var(--primary-text-color));--s:color-mix(in srgb,var(--a) 16%,transparent)}
  .side{--mut:color-mix(in srgb,var(--secondary-text-color) 70%,var(--primary-text-color))}}
.moerk{--l1:#7DA2FF;--l2:#5CC283;--lb:#1B2233}
.a2{--a:var(--a2)}.a3{--a:var(--a3)}.adv,.warn{--a:var(--adv)}.gr,.ok{--a:var(--ok)}
.ok,.warn,.acc{color:var(--t)}.mut{color:var(--mut)}

/* Topbjælken er Home Assistants egen: samme variabler og mål som på HA's andre sider */
.bar{position:sticky;top:0;z-index:5;display:flex;align-items:center;height:calc(56px + var(--safe-area-inset-top,0px));padding:calc(8px + var(--safe-area-inset-top,0px)) 12px 8px;
  font-size:var(--ha-font-size-xl,20px);font-weight:var(--ha-font-weight-normal,400);background:var(--app-header-background-color,var(--primary-color));
  color:var(--app-header-text-color,var(--text-primary-color,#fff));border-bottom:var(--app-header-border-bottom,none)}
.titel{margin-left:24px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ind{max-width:960px;margin:0 auto;padding:16px 16px 40px}

header{display:flex;flex-wrap:wrap;align-items:center;gap:12px 14px;padding:14px 16px;margin-bottom:14px;border-radius:var(--ha-card-border-radius,12px);border:1px solid var(--divider-color);
  background:var(--kb);background:radial-gradient(circle at 100% 0,color-mix(in srgb,var(--a1) 36%,transparent),transparent 50%),
  radial-gradient(circle at 62% 150%,color-mix(in srgb,var(--a2) 34%,transparent),transparent 45%),
  radial-gradient(circle at 0 0,color-mix(in srgb,var(--a3) 22%,transparent),transparent 40%),var(--kb)}
.logo{flex:none;width:56px;height:56px;padding:6px;border-radius:14px;background:var(--lb)}
.logo svg{display:block;width:44px;height:44px}
.l1{fill:var(--l1)}.l2{fill:var(--l2)}
h1{font-size:24px;line-height:1.15;margin:0;font-weight:800}
.dato{font-size:13.5px;margin-top:3px}.dato::first-letter{text-transform:uppercase}
.piller{flex:1 0 100%;display:flex;flex-wrap:wrap;gap:8px}
.pille{display:inline-flex;align-items:center;gap:6px;padding:6px 12px;border-radius:99px;background:var(--kb);border:1px solid var(--divider-color);font-size:13px}
.pille i,.barn i{flex:none;width:8px;height:8px;border-radius:50%;background:var(--a)}

.kort{position:relative;overflow:hidden;background:var(--ha-card-background,var(--kb));
  background:linear-gradient(100deg,color-mix(in srgb,var(--a) 9%,transparent),transparent 55%),var(--ha-card-background,var(--kb));
  border-radius:var(--ha-card-border-radius,12px);padding:16px 16px 14px 20px;margin:0 0 12px;box-shadow:var(--ha-card-box-shadow,none);border:1px solid var(--divider-color)}
.kort::before{content:"";position:absolute;inset:0 auto 0 0;width:4px;background:var(--a)}
.boern{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(240px,100%),1fr));gap:12px;margin-bottom:12px}
.boern.bred,.boern:has(>:nth-child(4)){grid-template-columns:repeat(auto-fit,minmax(min(320px,100%),1fr))}  /* 4+ børn: to pr. række */
.boern .kort{margin:0}
.hoved{display:flex;align-items:center;gap:10px;margin-bottom:10px}
.ik{fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
.mrk{flex:none;display:grid;place-items:center;width:34px;height:34px;border-radius:50%;background:var(--s);background:color-mix(in srgb,var(--a) 24%,transparent);color:var(--t)}
.mrk .ik{width:18px;height:18px}
.pil{margin:0 0 0 4px;padding:2px 11px;font-size:16px;line-height:1.3}
.mrk.rund{width:36px;height:36px;background:var(--a);color:#fff;font-size:19px;font-weight:800;box-shadow:0 0 0 2px var(--kb)}
.mrk.rund.emo{background:var(--kb);font-size:23px;font-weight:400;box-shadow:0 0 0 2px var(--a)}
.lille{font-size:11.5px;line-height:1.35;letter-spacing:1.1px;text-transform:uppercase;font-weight:700;color:var(--t)}
.hj{margin-left:auto;text-align:right;white-space:nowrap;font-weight:500;color:var(--mut)}
.stor{font-size:24px;font-weight:800;line-height:1.15;margin-top:1px}
.linje{position:relative;height:10px;border-radius:5px;background:var(--divider-color);margin-top:14px}
.linje i{position:absolute;top:0;bottom:0;border-radius:5px;background:var(--a);background:linear-gradient(90deg,color-mix(in srgb,var(--a) 40%,transparent),var(--a))}
.linje b{position:absolute;top:-4px;width:4px;height:18px;margin-left:-2px;border-radius:2px;background:var(--primary-text-color);box-shadow:0 0 0 2px var(--kb)}
.akse{position:relative;height:15px;font-size:11px;color:var(--mut);margin-top:6px}
.akse span{position:absolute;transform:translateX(-50%)}.akse span:first-child{transform:none}.akse span:last-child{transform:translateX(-100%)}

.skygge,.husk{background:var(--s);border-left:4px solid var(--a);border-radius:10px;padding:9px 12px;font-size:13.5px;line-height:1.45}
.skygge{--a:var(--adv);margin-bottom:12px}.husk{--a:var(--a3);margin-top:10px}.husk b{color:var(--t)}
.barn{--a:var(--secondary-text-color);display:inline-flex;align-items:center;gap:5px;font-weight:700;color:var(--t);white-space:nowrap}
.b0{--a:var(--b0)}.b1{--a:var(--b1)}.b2{--a:var(--b2)}.b3{--a:var(--b3)}
.chip{flex:none;display:inline-block;max-width:60%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;vertical-align:middle;font-size:11px;font-weight:700;line-height:1.3;
  padding:3px 9px;border-radius:99px;background:var(--s);color:var(--t)}
.chip.mut{background:none;color:var(--mut);box-shadow:0 0 0 1px var(--divider-color) inset}
.chip.fyldt{background:var(--adv);color:#fff}
.chip .ik{width:11px;height:11px;stroke-width:3;vertical-align:-1.5px;margin-right:3px}

/* Ugen er altid én række: syv kolonner, der rulles vandret, når der ikke er plads */
.uge{display:grid;grid-template-columns:repeat(7,minmax(104px,1fr));gap:6px;overflow-x:auto;scroll-snap-type:x proximity;padding-bottom:4px}
.dag{min-width:0;border-radius:12px;padding:8px 7px;border:1px solid var(--divider-color);scroll-snap-align:start}
.dag .lille{letter-spacing:.8px;color:var(--mut)}
.dag .n{display:inline-block;min-width:32px;height:32px;line-height:32px;font-size:20px;font-weight:800;margin-top:2px}
.dag.i0{border-color:var(--a);box-shadow:0 0 0 1px var(--a) inset}
.dag.i0 .lille{color:var(--t)}
.dag.i0 .n{padding:0 7px;border-radius:16px;text-align:center;background:var(--a);color:#fff;box-shadow:0 0 0 2px var(--kb)}
.dag.luk{border-color:var(--adv);box-shadow:0 0 0 1px var(--adv) inset}
.dag.we{border-style:dashed}.dag.we .n{font-weight:500;color:var(--mut)}
.dag.i0.we .n{color:#fff;font-weight:700}
.dag .a{font-size:12px;margin-top:4px;line-height:1.3;overflow-wrap:anywhere}
.dag .a.m{--a:var(--a3);color:var(--t)}.dag .a.hel{color:var(--t);font-weight:700}
.dag .a .ik{width:12px;height:12px;stroke-width:2.6;vertical-align:-1.5px}.dag .chip{max-width:none}.tid{white-space:nowrap}

.op{padding:10px 0}.op+.op{border-top:1px solid var(--divider-color)}
.raek{display:flex;justify-content:space-between;gap:10px;align-items:center}
button{margin-top:10px;background:var(--t);color:var(--kb);border:none;border-radius:99px;padding:9px 16px;font:inherit;font-weight:700;cursor:pointer}
button:disabled{opacity:.6;cursor:default}
a{color:var(--t)}
.fod{display:flex;flex-wrap:wrap;gap:8px;margin-top:16px}
.fod a{padding:8px 14px;border-radius:99px;background:var(--s);font-size:13.5px;font-weight:700;text-decoration:none}
button:focus-visible,a:focus-visible,summary:focus-visible{outline:2px solid var(--t);outline-offset:2px}
summary{cursor:pointer}
p{margin:4px 0;line-height:1.45}

.ny header,.ny .kort,.ny .skygge{animation:ind .45s cubic-bezier(.2,.7,.3,1) backwards}
.ny .linje i{transform-origin:left;animation:voks .9s .35s cubic-bezier(.2,.7,.3,1) backwards}
.puls{animation:puls 2.2s ease-out infinite}
@keyframes ind{from{opacity:0;transform:translateY(10px)}}
@keyframes voks{from{transform:scaleX(0)}}
@keyframes puls{from{box-shadow:0 0 0 0 color-mix(in srgb,var(--a) 60%,transparent)}70%,to{box-shadow:0 0 0 8px transparent}}
@media (prefers-reduced-motion:reduce){*{animation:none!important}}
@media (max-width:599px){.bar{padding-left:4px;padding-right:4px}}
@media (max-width:500px){.ind{padding:10px 10px 32px}.kort{padding:14px 13px 12px 17px}h1{font-size:22px}
  /* mobil: bredere dage helt ud til kortets kant, så den næste dag kigger frem */
  .uge{display:flex;scroll-padding-left:17px;margin:0 -13px 0 -17px;padding:0 13px 6px 17px}
  .dag{flex:0 0 43%}}
`;

class PHomeAulaPanel extends (typeof HTMLElement !== "undefined" ? HTMLElement : class {}) {
  set hass(h) {
    const s = h.states[E];
    const version = s ? `${s.last_updated}|${s.attributes.version}` : "x";
    const noegle = version + (h.themes && h.themes.darkMode ? "m" : "l");  // lyst/mørkt skifter logoets bund
    this._hass = h;
    if (this._menu) this._menu.hass = h;
    if (noegle === this._noegle) return;
    this._noegle = noegle;
    if (h.callWS && version !== this._version) {  // nye data: hent dem (ligger ikke i sensorens attributter)
      this._version = version;
      h.callWS({ type: "phome_aula/data" }).then((d) => { this._data = d; this.tegn(); }, () => this.tegn());  // fejl: tegn med det, der er
      if (!this._data) return;
    }
    this.tegn();
  }
  set narrow(v) { this._narrow = v; if (this._menu) this._menu.narrow = v; }
  set panel(_) {}

  async resume() {
    const k = this.shadowRoot.querySelector("#resume");
    k.disabled = true; k.textContent = "Laver resumé …";
    try { await this._hass.callService("phome_aula", "dagens_resume", { proev: false }); }
    catch (e) { k.textContent = "Fejl: " + (e.message || e); return; }
    k.textContent = "Sendt";
  }

  // Sætter indholdet og lægger HA's egen menuknap i topbjælken (den viser sig selv på smal skærm og åbner sidebaren)
  vis(html) {
    this.shadowRoot.innerHTML = html;
    this._menu = this._menu || document.createElement("ha-menu-button");
    Object.assign(this._menu, { hass: this._hass, narrow: this._narrow });
    this.shadowRoot.querySelector(".bar").prepend(this._menu);
  }

  tegn() {
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    const s = this._hass.states[E];
    const a = this._data || (s ? s.attributes : {}), ind = a.indstillinger || {}, nu = new Date(), i_dag = iso(nu), i_morgen = iso(plusDage(nu, 1));
    const tema = TEMAER[Object.hasOwn(TEMAER, ind.tema) ? ind.tema : "taskehuset"];
    // .ny = første tegning: kun dér glider kortene ind (ellers ville hver opdatering af sensoren blinke)
    let h = `<style>${CSS}</style><div class="side${this._hass.themes && this._hass.themes.darkMode ? " moerk" : ""}${this._tegnet ? "" : " ny"}" style="${
      Object.entries(tema).map(([k, v]) => `--${k}:${v}`).join(";")}"><div class="bar"><div class="titel">Aula</div></div><div class="ind">`;
    if (!s) { this.vis(h + `<div class="kort">PHome Aula starter …</div></div></div>`); return; }
    this._tegnet = true;
    const har = (f) => (ind.funktioner || []).includes(f);
    const aftaler = a.aftaler || [], boern = a.boern || [], flere = boern.length > 1;
    // Flere børn: hvert barn sin farve (rækkefølgen i boern) på egne kort, prikker og navne. Ét barn: ingen navne-mærker.
    const bf = (navn) => { const i = boern.findIndex((b) => b.fornavn === navn); return flere && i >= 0 ? " b" + (i % 4) : ""; };
    const emo = (navn) => (boern.find((b) => b.fornavn === navn) || {}).ikon || "";  // barnets emoji (Indstillinger → Ikoner), ellers forbogstavet
    const rund = (navn, ik = emo(navn)) => ik ? `<span class="mrk rund emo">${esc(ik)}</span>`
      : `<span class="mrk rund">${esc(String(navn || "?").charAt(0).toUpperCase())}</span>`;
    const barn = (navn) => `<span class="barn${bf(navn)}"><i></i>${esc(navn)}</span>`;
    const dato = nu.toLocaleDateString("da-DK", { weekday: "long", day: "numeric", month: "long" });
    const time = nu.getHours(), hilsen = time < 5 ? "God nat" : time < 10 ? "God morgen" : time < 12 ? "God formiddag" : time < 18 ? "God eftermiddag" : time < 23 ? "God aften" : "God nat";
    const til = (har("fremmoede") ? boern : []).filter((b) => b.status !== "n/a").map((b) => [b, lige_nu(b, nu)]);  // n/a: institutionen bruger ikke komme/gå (typisk skolebørn)
    h += `<header><span class="logo">${LOGO}</span><div><h1>${hilsen}</h1><div class="dato">${esc(dato)}</div></div>${til.length
      ? `<div class="piller">${til.map(([b, l]) => `<span class="pille${bf(b.fornavn)}">${b.ikon ? esc(b.ikon) : "<i></i>"}<b>${esc(b.fornavn)}</b> ${esc(l.tekst)}</span>`).join("")}</div>` : ""}</header>`;
    if (ind.skygge) h += `<div class="skygge">Skyggetilstand: PHome Aula viser alt, men sender ingen beskeder og skriver intet i kalenderen. Slå den fra under Indstillinger → PHome Aula.</div>`;

    const status = til.map(([b, l]) => {
      const pl = planlagt(a.tider, b.fornavn, i_dag);
      return `<div class="kort${bf(b.fornavn)}"><div class="hoved">${rund(b.fornavn, b.ikon)}<div><div class="lille">${esc(b.fornavn)} lige nu · ${esc(b.institution)}${b.gruppe ? " · " + esc(b.gruppe) : ""}</div>
        <div class="stor">${esc(l.tekst)}</div></div></div><div class="${l.slags}">${esc(l.under)}${pl && b.status !== "Gået"
          ? " · planlagt " + esc(pl) : ""}${lukketPaa(a.lukket, i_dag) ? " · lukket i dag" : ""}</div>
        <div class="linje"><i style="left:${l.fra}%;width:${l.bredde}%"></i><b style="left:${l.nu}%"></b></div>
        <div class="akse">${[6, 9, 12, 15, 17].map((t) => `<span style="left:${Math.round((t - 6) / 11 * 1000) / 10}%">${String(t).padStart(2, "0")}</span>`).join("")}</div></div>`;
    });
    if (status.length) h += `<div class="boern">${status.join("")}</div>`;

    if (har("resume") && (ind.resume || (a.resume && a.resume.tekst))) {
      const r = a.resume || {};
      const frisk = r.dato === i_dag;
      h += `<div class="kort a2">${hoved(ikon("sol"), "Dagens resumé", r.tekst ? (frisk ? "I dag" : "Seneste " + esc(r.dato || "")) : "Venter")}`;
      h += r.tekst
        ? `<p style="font-size:16px">${esc(r.tekst)}</p>${r.husk ? `<div class="husk"><b>Husk:</b> ${esc(r.husk)}</div>` : ""}<p class="mut" style="font-size:12px">${esc(r.tilstede || "")}${r.opslag ? ` · ${r.opslag} opslag` : ""}${+r.billeder ? ` · ${r.billeder} billeder` : ""}</p>`
        : `<p class="mut">Resuméet sendes fra ca. kl. ${esc(KL(ind.resume_tid))}, når dagens opslag er lagt op.</p>`;
      if (ind.ai) h += `<button id="resume">Lav resumé nu</button>`;
      h += `</div>`;
    } else if (!ind.ai) {
      h += `<div class="kort mut">Vælg en AI under Indstillinger → PHome Aula for at få beskeder læst, aftaler i kalenderen og et dagsresumé.</div>`;
    }

    const p0 = pak(aftaler, i_dag), p1 = pak(aftaler, i_morgen);
    h += `<div class="kort a3">${hoved(ikon("taske"), "Pak tasken")}${p0.length || p1.length
      ? (p0.length ? `<p><b class="acc">I dag:</b> ${esc(p0.join(", "))}</p>` : "") + (p1.length ? `<p><b class="acc">I morgen:</b> ${esc(p1.join(", "))}</p>` : "")
      : `<p>Intet at pakke i dag eller i morgen</p>`}</div>`;

    if (a.besked) h += `<div class="kort adv">${hoved(ikon("brev", " puls"), "Ulæst besked i Aula")}<div style="font-size:16px;font-weight:700">${esc(a.besked.emne || "Besked")}</div>
      <div class="mut" style="font-size:12.5px">${esc(a.besked.afsender)}</div><p>${esc(a.besked.tekst)}</p></div>`;
    // Beskeder: de 3 nyeste vigtige, resten foldes ud. Det, AI'en fandt ligegyldigt, står kun bag en lukket linje. Med AI-tekst foldes den oprindelige besked ud; uden vises den direkte
    const aaben = (id) => ` data-aaben="${esc(id)}"${(this._aabne || new Set()).has(id) ? " open" : ""}`;
    const brev = (b) => { const t = `<p style="font-size:13.5px;white-space:pre-line;overflow-wrap:anywhere">${fmt(b.tekst)}</p>`, hel = !b.resume;
      return `<div class="op"><div class="raek"><b>${esc(b.emne || "Besked")}</b>${b.haster ? `<span class="chip adv">Haster</span>` : b.ulaest ? `<span class="chip">Ulæst i Aula</span>` : ""}</div>
      <div class="mut" style="font-size:12px">${esc(opslagTid(b.tid, nu))} · ${esc(b.afsender)}${b.kilde === "Aula" ? "" : " · " + esc(b.kilde)}</div>${b.resume ? `<p>${esc(b.resume)}</p>` : ""}${(b.kalender || []).length
        ? `<p class="mut" style="font-size:12.5px">I kalenderen: ${esc(b.kalender.join(", "))}</p>` : ""}${!b.tekst ? "" : hel ? t : `<details${aaben("b" + b.id)}><summary>Læs hele beskeden</summary>${t}</details>`}${(b.filer || []).map((f, i) => (f.tekst
        ? `<details${aaben("f" + i + b.id)}><summary>Læs filen ${esc(f.navn)}</summary><p style="font-size:13.5px;white-space:pre-line;overflow-wrap:anywhere">${esc(f.tekst)}</p></details>`
        : `<p class="mut" style="font-size:12.5px;overflow-wrap:anywhere">Vedhæftet: ${esc(f.navn)}</p>`)).join("")}</div>`; };
    const alle = a.beskeder || [], bs = alle.filter((b) => !b.uvigtig), fra_ = alle.filter((b) => b.uvigtig);
    const fold = (id, navn, l) => (l.length ? `<details style="margin-top:8px"${aaben(id)}><summary class="mut">${l.length} ${navn}</summary>${l.map(brev).join("")}</details>` : "");
    if (alle.length) h += `<div class="kort a2">${hoved(ikon("klokke"), "Beskeder")}${bs.slice(0, 3).map(brev).join("") || `<p class="mut">Ingen vigtige beskeder</p>`}${fold("aeldre", "ældre", bs.slice(3))}${fold("uvigtige", "sorteret fra som ikke vigtige", fra_)}</div>`;

    const fra = this._uge || 0;  // pilene: denne uge, næste uge, om 2 uger (aftalerne hentes 21 dage frem)
    const linje = (e) => `<div class="a${e.medbring ? " m" : ""}">${e.medbring ? svg("taske") + " " : ""}${flere && e.barn ? barn(e.barn) + " " : ""}${e.tid === "Hele dagen" ? "" : esc(e.tid) + " "}${esc(e.navn)}</div>`;
    const pile = `<button class="pil" data-uge="-7" aria-label="Forrige uge"${fra ? "" : " disabled"}>‹</button><button class="pil" data-uge="7" aria-label="Næste uge"${fra < 14 ? "" : " disabled"}>›</button>`;
    h += `<div class="kort">${hoved(ikon("uge"), ["Ugen", "Næste uge", "Om 2 uger"][fra / 7] + (ind.kalender || ind.aula === false ? "" : " · fra Aula"), pile)}<div class="uge">${uge(aftaler, nu, fra).map((d) => {
      const dato = iso(plusDage(nu, d.i)), fd = (a.fridage || []).find((x) => x.dato === dato) || {};
      const luk = lukketPaa(a.lukket, dato), lukket = luk || fd.slags === "lukket";
      const tid = boern.map((b) => [b.fornavn, planlagt(a.tider, b.fornavn, dato)]).filter((x) => x[1]);
      // Fridage: lukket tydeligst, "tjek" som advarsel, helligdag roligt, weekend dæmpet
      const fri = lukket ? `<div class="a"><span class="chip fyldt adv">Lukket</span> ${esc(luk || fd.navn)}</div>`
        : fd.slags === "tjek" ? `<div class="a warn">${svg("obs")} <b>${esc(fd.navn)}</b><br>Tjek om der er åbent</div>`
        : fd.slags === "helligdag" ? `<div class="a hel">${svg("stjerne")} ${esc(fd.navn)}</div>`
        : fd.slags === "weekend" ? `<div class="a mut">weekend</div>` : "";
      return `<div class="dag${d.i === 0 ? " i0" : ""}${lukket ? " luk" : fd.slags === "weekend" ? " we" : ""}">
      <div class="lille">${esc(d.navn)}</div><div class="n">${d.dag}</div>${fri}${tid.map((x) =>
        `<div class="a mut">${flere ? barn(x[0]) + " " : ""}<span class="tid">${esc(x[1])}</span></div>`).join("")}${d.aftaler.length
        ? d.aftaler.slice(0, 3).map(linje).join("") + (d.aftaler.length > 3
          ? `<details class="a"${aaben(dato)}><summary>+${d.aftaler.length - 3} mere</summary>${d.aftaler.slice(3).map(linje).join("")}</details>` : "")
        : fri || tid.length ? "" : `<div class="a mut">ingen aftaler</div>`}</div>`; }).join("")}</div></div>`;

    const fe = a.ferie || [], lu = a.lukket || [];
    if (fe.length || lu.length) h += `<div class="kort ${fe.some((f) => f.mangler) ? "adv" : "gr"}">${hoved(ikon("ferie"), "Ferie og lukkedage")}${fe.map((f) => `<div class="op">
      <div class="raek"><b>${esc(f.titel)}</b><span class="chip ${f.mangler ? "adv puls" : "gr"}">${svg(f.mangler ? "obs" : "flue")}${f.mangler ? "Mangler svar" : "Besvaret"}</span></div>
      <div class="mut" style="font-size:12.5px">${flere && f.barn ? barn(f.barn) + " · " : ""}${esc(kortDato(f.fra))}${f.til !== f.fra ? " – " + esc(kortDato(f.til)) : ""}${f.mangler && f.frist
        ? ` · svar senest ${esc(kortDato(f.frist))} i Aula (Komme/gå)` : ""}</div>${f.note ? `<details><summary class="mut" style="font-size:12px">Besked fra institutionen</summary><p style="font-size:13px">${esc(f.note)}</p></details>` : ""}</div>`).join("")}${lu.map((l) =>
      `<div class="op raek"><b>${esc(l.titel)}</b><span class="mut">${esc(kortDato(l.fra))}${l.til !== l.fra ? " – " + esc(kortDato(l.til)) : ""} · lukket</span></div>`).join("")}</div>`;

    const skole = Object.entries(a.skole || {}).map(([navn, sk]) =>
      `<div class="kort${bf(navn)}">${hoved(flere ? rund(navn) : ikon("bog"), "Skole · " + esc(navn))}${sk.skolemad ? `<p><b>Skolemad i dag:</b> ${esc(sk.skolemad)}</p>` : ""}${(sk.opgaver || []).length
        ? `<p><b>Lektier og opgaver</b></p>` + sk.opgaver.map((o) => `<div class="op raek"><span>${esc(o.titel)}${o.fag ? ` <span class="mut">· ${esc(o.fag)}</span>` : ""}</span><span class="mut">${esc(o.dato ? kortDato(o.dato) : "")}</span></div>`).join("") : ""}${sk.huskeliste
        ? `<div class="husk" style="white-space:pre-line"><b>Huskeliste:</b> ${fmt(sk.huskeliste)}</div>` : ""}${sk.ugeplan
        ? `<details style="margin-top:8px"><summary><b>Ugeplan</b></summary><p style="font-size:13px;white-space:pre-line">${fmt(sk.ugeplan)}</p></details>` : ""}${sk.ugeplan_naeste
        ? `<details><summary><b>Næste uges plan</b></summary><p style="font-size:13px;white-space:pre-line">${fmt(sk.ugeplan_naeste)}</p></details>` : ""}</div>`);
    if (skole.length) h += `<div class="boern bred">${skole.join("")}</div>`;
    if (a.uge && a.uge.tekst) h += `<div class="kort a2">${hoved(ikon("liste"), "Ugens overblik", esc(kortDato(a.uge.dato)))}<p>${esc(a.uge.tekst)}</p>${a.uge.husk ? `<div class="husk"><b>Husk:</b> ${esc(a.uge.husk)}</div>` : ""}</div>`;

    const op = !har("opslag") ? [] : (a.opslag || []).filter((e) => new Date(e.tid) >= plusDage(new Date(i_dag + "T00:00:00"), -1)).slice(0, 4);
    const CHIP = { gruppe: ["Gruppen", "a2"], institution: ["Hele institutionen", ""], andet: ["Kommunen/andet", "mut"] };
    if (har("opslag")) h += `<div class="kort">${hoved(ikon("opslag"), "Seneste opslag")}${op.length ? op.map((e) => { const c = CHIP[e.slags] || CHIP.andet; return `<div class="op">
      <div class="raek"><b>${esc(e.titel)}</b><span class="chip ${c[1]}">${esc(e.slags === "gruppe" ? e.gruppe || c[0] : c[0])}</span></div>
      <div class="mut" style="font-size:11.5px">${esc(opslagTid(e.tid, nu))} · ${esc(e.afsender)}${e.billeder ? ` · ${e.billeder} billeder` : ""}</div><p style="font-size:13px">${esc(e.tekst)}</p></div>`; }).join("")
      : `<p class="mut">Ingen nye opslag i dag eller i går.</p>`}</div>`;

    if ((a.samtaler || []).length) h += `<div class="kort a3">${hoved(ikon("snak"), "Samtaler og møder")}${a.samtaler.map((e) => `<div class="op raek"><b>${esc(e.navn)}</b><span class="mut">${esc(kortDato(e.dato))} ${e.tid === "Hele dagen" ? "" : "kl. " + esc(e.tid)}</span></div>`).join("")}</div>`;

    h += `<p class="fod">${ind.aula === false ? "" : `<a href="https://www.aula.dk" target="_blank" rel="noopener">Åbn Aula</a>`}${ind.kalender ? `<a href="/calendar">Kalender</a>` : ""}</p>`;
    if (ind.ai_fejl) h += `<p class="mut" style="font-size:12px">Sidste AI-fejl: ${esc(ind.ai_fejl)}</p>`;
    h += `</div></div>`;
    const rul = this._skift ? 0 : (this.shadowRoot.querySelector(".uge") || {}).scrollLeft;
    this._skift = false;  // behold ugens vandrette rul på mobil, når sensoren opdaterer
    this.vis(h);
    const uge_el = this.shadowRoot.querySelector(".uge");
    if (rul && uge_el) uge_el.scrollLeft = rul;
    this.shadowRoot.querySelectorAll(".ny .kort").forEach((k, i) => { k.style.animationDelay = i * 45 + "ms"; });
    const k = this.shadowRoot.querySelector("#resume");
    if (k) k.addEventListener("click", () => this.resume());
    this.shadowRoot.querySelectorAll("details[data-aaben]").forEach((d) => d.addEventListener("toggle", () => {  // forbliver åben, når panelet tegnes igen
      this._aabne = this._aabne || new Set(); this._aabne[d.open ? "add" : "delete"](d.dataset.aaben); }));
    this.shadowRoot.querySelectorAll(".pil").forEach((b) => b.addEventListener("click", () => {
      this._uge = Math.max(0, Math.min(14, (this._uge || 0) + +b.dataset.uge)); this._skift = true; this.tegn();
      const ny = this.shadowRoot.querySelector(`.pil[data-uge="${b.dataset.uge}"]`); if (ny && !ny.disabled) ny.focus(); }));
  }
}

if (typeof customElements !== "undefined" && !customElements.get("phome-aula-panel")) customElements.define("phome-aula-panel", PHomeAulaPanel);
globalThis.PHomeAula = { pak, uge, lige_nu, opslagTid, esc, planlagt, lukketPaa, TEMAER };
