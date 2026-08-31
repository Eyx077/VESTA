/* Project VESTA -- interfaccia locale.
   Interroga il motore ogni pochi secondi. Se il motore muore, la pagina
   lo dice invece di restare congelata su dati vecchi: e' un sistema di
   vigilanza, non deve mai mentire sullo stato. */

const $  = (s) => document.querySelector(s);
const $$ = (s) => document.querySelectorAll(s);

const PERIODO_STATO = 3000;
const PERIODO_FRAME = 5000;

let inPausa = false;
let ultimoContatto = 0;

/* ---------------- utilita' ---------------- */

const ora = (iso) => {
  if (!iso) return "—";
  const d = new Date(iso);
  return isNaN(d) ? "—" : d.toLocaleTimeString("it-IT", {hour:"2-digit", minute:"2-digit", second:"2-digit"});
};
const num = (v, dec = 2) => (v === null || v === undefined || v === "") ? "—" : Number(v).toFixed(dec);
const gradi = (v) => (Math.round(v) % 360 + 360) % 360;
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));

const ETICHETTE = {
  allerta:        ["ALLERTA",        "et-allerta"],
  in_cooldown:    ["in cooldown",    "et-cooldown"],
  scartato_da_B:  ["fermato da B",   "et-scarto"],
  in_osservazione:["in osservazione","et-osserva"],
  mascherato:     ["zona ignorata",  "et-scarto"],
  sospeso_admin:  ["sospeso",        "et-sospeso"],
  camera_offline: ["camera muta",    "et-guasto"],
  watchdog_allerta:["WATCHDOG",      "et-guasto"],
};

/* ---------------- stato ---------------- */

async function aggiornaStato(){
  let s;
  try {
    const r = await fetch("/api/stato", {cache:"no-store"});
    if (!r.ok) throw new Error("HTTP " + r.status);
    s = await r.json();
    ultimoContatto = Date.now();
  } catch (e) {
    mostraDisconnessione();
    return;
  }

  $("#postazione").textContent = s.postazione || "—";
  $("#chip-rilevatore").textContent =
    `ONNX/CPU · analisi ${s.lato_analisi}px${s.tiling ? " · tiling" : ""}`;
  $("#chip-modello").textContent = s.modello || "—";

  // badge di stato
  const badge = $("#stato");
  badge.className = "stato";
  if (!s.attivo) badge.classList.add("guasto");
  else if (s.stato === "allerta" || s.stato === "allerta sospesa") badge.classList.add("allerta");
  else if (s.stato === "telecamera muta" || s.stato === "errore") badge.classList.add("guasto");
  else badge.classList.add("attivo");
  $("#stato-testo").textContent = s.attivo ? s.stato : "fermo";

  const pezzi = [`ciclo ${s.cicli}`];
  if (s.ms_inferenza) pezzi.push(`${s.ms_inferenza} ms`);
  if (s.prossimo_ciclo) pezzi.push(`prossimo ${ora(s.prossimo_ciclo)}`);
  if (s.cooldown_fino) pezzi.push(`cooldown fino ${ora(s.cooldown_fino)}`);
  $("#sotto-stato").textContent = pezzi.join(" · ");

  // avvisi che l'operatore deve vedere subito
  const avvisi = [];
  if (s.finto) avvisi.push("Modello di prova attivo: NON rileva incendi veri. Scarica i pesi con installa/setup.");
  if (s.pausa_admin) avvisi.push("Notifiche sospese dall'amministratore: le rilevazioni continuano ma nessuno viene avvisato.");
  if (!s.invio_reale) avvisi.push("Invio Telegram disattivato: le allerte finiscono solo nel registro.");
  if (s.errori_consecutivi >= 3) avvisi.push(`Telecamera muta da ${s.errori_consecutivi} cicli: ${s.ultimo_errore || "?"}`);
  const av = $("#avviso");
  av.hidden = avvisi.length === 0;
  av.innerHTML = avvisi.map(a => `<div>▲ ${esc(a)}</div>`).join("");

  // misure
  const r7 = s.riepilogo || {};
  $("#kpi-cicli").textContent    = r7.cicli ?? "—";
  $("#kpi-allerte").textContent  = r7.allerte ?? "—";
  $("#kpi-algiorno").textContent = r7.allerte_al_giorno ?? "—";
  $("#kpi-scartati").textContent = r7.scartati_da_B ?? "—";

  const so = s.soglie || {}, tg = s.telegram || {}, src = s.sorgente || {};
  $("#dettagli").innerHTML = [
    ["sorgente", esc(src.sorgente || "—")],
    ["stato sorgente", src.ultimo_errore ? `<span class="attenzione">${esc(src.ultimo_errore)}</span>` : "regolare"],
    ["persistenza", `${so.k} rilevazioni su ${so.n} minuti`],
    ["soglia rete A", num(so.modello_a)],
    ["soglia verifica B", num(so.verifica_b)],
    ["cooldown", `${so.cooldown} min`],
    ["telegram", tg.configurato
        ? (tg.invio_reale ? '<span class="si">attivo</span>' : '<span class="attenzione">configurato, invio spento</span>')
        : '<span class="no">non configurato</span>'],
    ["storico totale", `${r7.totale_storico ?? 0} eventi`],
    ["in vigilanza da", ora(s.avviato_il)],
  ].map(([k,v]) => `<dt>${k}</dt><dd>${v}</dd>`).join("");

  // didascalia sotto l'anteprima
  const e = s.ultimo_evento || {};
  const d = [];
  if (e.stato) d.push(`<b>${esc((ETICHETTE[e.stato] || [e.stato])[0])}</b>`);
  if (e.confidenza_a !== undefined) d.push(`rete A ${num(e.confidenza_a)}`);
  if (e.punteggio_b) d.push(`verifica B ${num(e.punteggio_b)}`);
  if (e.conteggio) d.push(`persistenza ${e.conteggio}/${so.k}`);
  if (e.azimut !== null && e.azimut !== undefined) d.push(`azimut ${gradi(e.azimut)}°`);
  $("#didascalia").innerHTML = d.join("<span style='opacity:.35'>│</span>");
  $("#ora-frame").textContent = ora(s.anteprima_ora);

  // pulsanti
  $("#btn-avvia").disabled = s.attivo;
  $("#btn-ferma").disabled = !s.attivo;
  $("#btn-ciclo").disabled = !s.attivo;
  inPausa = !!s.pausa_admin;
  $("#btn-pausa").textContent = inPausa ? "Riattiva notifiche" : "Sospendi notifiche";

  disegnaEventi(s.eventi || []);
}

function mostraDisconnessione(){
  const badge = $("#stato");
  badge.className = "stato guasto";
  $("#stato-testo").textContent = "motore irraggiungibile";
  $("#sotto-stato").textContent = `ultimo contatto ${ultimoContatto ? ora(new Date(ultimoContatto).toISOString()) : "mai"}`;
}

/* ---------------- eventi ---------------- */

function disegnaEventi(eventi){
  const soloAllerte = $("#solo-allerte").checked;
  const righe = (soloAllerte ? eventi.filter(e => e.allerta || e.stato === "allerta") : eventi).slice(0, 60);
  const corpo = $("#eventi");
  if (!righe.length){
    corpo.innerHTML = '<tr><td colspan="7" class="vuoto">nessun evento</td></tr>';
    return;
  }
  corpo.innerHTML = righe.map(e => {
    const [testo, classe] = ETICHETTE[e.stato] || [e.stato || "?", "et-osserva"];
    const mini = e.id && e.evidenza
      ? `<img class="miniatura" src="/api/evidenza/${e.id}" alt="" loading="lazy">` : "";
    return `<tr>
      <td>${ora(e.istante)}</td>
      <td><span class="etichetta ${classe}">${esc(testo)}</span></td>
      <td>${num(e.confidenza_a)}</td>
      <td>${e.conteggio ? `${e.conteggio}× / ${Math.round(e.minuti_persistenza || 0)}′` : "—"}</td>
      <td>${e.punteggio_b ? num(e.punteggio_b) : "—"}</td>
      <td>${(e.azimut ?? null) !== null ? gradi(e.azimut) + "°" : "—"}</td>
      <td>${mini}</td>
    </tr>`;
  }).join("");
}

/* ---------------- anteprima ---------------- */

function aggiornaFrame(){
  const img = $("#anteprima");
  const nuova = new Image();
  nuova.onload = () => { img.src = nuova.src; };   // scambio a caricamento finito: niente sfarfallio
  nuova.src = "/api/anteprima.jpg?t=" + Date.now();
}

/* ---------------- comandi ---------------- */

async function comando(azione, bottone){
  const esito = $("#esito-comando");
  if (bottone) bottone.disabled = true;
  esito.textContent = "…";
  try {
    const r = await fetch("/api/comando", {
      method:"POST", headers:{"Content-Type":"application/json"},
      body: JSON.stringify({azione}),
    });
    const d = await r.json();
    esito.textContent = r.ok ? (d.esito || "fatto") : (d.detail || "errore");
  } catch (e) {
    esito.textContent = "il motore non risponde";
  } finally {
    if (bottone) bottone.disabled = false;
    aggiornaStato();
    setTimeout(aggiornaFrame, 400);
  }
}

/* ---------------- configurazione ---------------- */

async function caricaConfig(){
  const c = await (await fetch("/api/config")).json();
  for (const [k, v] of Object.entries(c)){
    const campo = document.querySelector(`[name="${k}"]`);
    if (!campo) continue;
    if (campo.type === "checkbox") campo.checked = !!v;
    else if (campo.type === "password") campo.value = "";
    else campo.value = v;
  }
}

async function salvaConfig(ev){
  ev.preventDefault();
  const dati = {};
  $$("#modulo [name]").forEach(campo => {
    if (campo.type === "checkbox") dati[campo.name] = campo.checked;
    else if (campo.type === "password" && campo.value === "") return;  // vuoto = non toccare
    else if (campo.type === "number") dati[campo.name] = Number(campo.value);
    else dati[campo.name] = campo.value;
  });
  const esito = $("#esito-config");
  esito.textContent = "salvo…";
  try {
    const r = await fetch("/api/config", {
      method:"POST", headers:{"Content-Type":"application/json"}, body: JSON.stringify(dati),
    });
    const d = await r.json();
    esito.textContent = d.riavvio_necessario?.length
      ? `salvato — riavvia VESTA per applicare: ${d.riavvio_necessario.join(", ")}`
      : "salvato e applicato subito";
  } catch (e) {
    esito.textContent = "salvataggio fallito";
  }
  aggiornaStato();
}

/* ---------------- diagnostica ---------------- */

async function caricaDiagnostica(){
  try {
    const d = await (await fetch("/api/diagnostica")).json();
    $("#cartella-dati").textContent = d.cartella_dati || "";
    const m = d.moduli || {};
    const modulo = (nome) => m[nome] ? `<span class="si">${esc(m[nome])}</span>` : '<span class="no">assente</span>';
    $("#diagnostica").innerHTML = [
      ["macchina", esc(d.macchina)],
      ["sistema", esc(d.sistema)],
      ["python", esc(d.python)],
      ["CPU / RAM", `${d.cpu_nuclei ?? "?"} nuclei · ${d.ram_gb ?? "?"} GB`],
      ["buffer analisi", `${d.lato_analisi_consigliato ?? "?"} px`],
      ["onnxruntime", modulo("onnxruntime")],
      ["opencv", modulo("opencv")],
      ["fastapi", modulo("fastapi")],
      ["pesi presenti", (d.pesi_trovati || []).length
          ? `<span class="si">${d.pesi_trovati.map(esc).join("<br>")}</span>`
          : '<span class="attenzione">nessuno — esegui installa</span>'],
    ].map(([k,v]) => `<dt>${k}</dt><dd>${v}</dd>`).join("");
  } catch (e) { /* la diagnostica non e' vitale */ }
}

/* ---------------- tema ----------------
   Senza scelta esplicita si segue il sistema. La preferenza sta in
   localStorage, non sul server: e' una cosa di chi guarda lo schermo, non
   della postazione. In sede lo schermo puo' essere sempre acceso di notte e
   il chiaro dare fastidio; a casa puo' valere l'opposto.                  */

function applicaTema(tema){
  if (tema) document.documentElement.setAttribute("data-tema", tema);
  else document.documentElement.removeAttribute("data-tema");
  const scuroDiSistema = !matchMedia("(prefers-color-scheme: light)").matches;
  const scuroAdesso = tema ? tema === "scuro" : scuroDiSistema;
  $("#btn-tema").textContent = scuroAdesso ? "tema chiaro" : "tema scuro";
}

try { applicaTema(localStorage.getItem("vesta-tema")); }
catch (e) { applicaTema(null); }        // finestra privata, o storage negato

$("#btn-tema").onclick = () => {
  const scuroDiSistema = !matchMedia("(prefers-color-scheme: light)").matches;
  const attuale = document.documentElement.getAttribute("data-tema")
                  || (scuroDiSistema ? "scuro" : "chiaro");
  const nuovo = attuale === "scuro" ? "chiaro" : "scuro";
  applicaTema(nuovo);
  try { localStorage.setItem("vesta-tema", nuovo); } catch (e) { /* pazienza */ }
};

/* ---------------- avvio ---------------- */

$("#btn-avvia").onclick    = (e) => comando("avvia", e.target);
$("#btn-ferma").onclick    = (e) => comando("ferma", e.target);
$("#btn-ciclo").onclick    = (e) => comando("ciclo", e.target);
$("#btn-telegram").onclick = (e) => comando("prova_telegram", e.target);
$("#btn-pausa").onclick    = (e) => comando(inPausa ? "riprendi" : "pausa", e.target);
$("#solo-allerte").onchange = aggiornaStato;
$("#modulo").onsubmit = salvaConfig;
$("#btn-apri-imp").onclick = () => {
  const f = $("#modulo");
  f.hidden = !f.hidden;
  $("#btn-apri-imp").textContent = f.hidden ? "apri" : "chiudi";
  if (!f.hidden) caricaConfig();
};

aggiornaStato();
aggiornaFrame();
caricaDiagnostica();
setInterval(aggiornaStato, PERIODO_STATO);
setInterval(aggiornaFrame, PERIODO_FRAME);
setInterval(caricaDiagnostica, 60000);
