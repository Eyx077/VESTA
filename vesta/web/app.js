/* Project VESTA -- interfaccia locale.

   Interroga il motore ogni pochi secondi. Se il motore muore, la pagina lo
   dice invece di restare congelata su dati vecchi: e' un sistema di vigilanza,
   non deve mai mentire sullo stato.

   La logica di interrogazione non e' cambiata rispetto a prima. Sono cambiati
   i selettori, ed e' nata una cosa che prima non c'era: lo STATO OPERATIVO.
   L'interfaccia mostrava `stato` cosi' com'e' nel motore -- "cattura",
   "analisi", "in attesa" -- che cambia ogni pochi secondi ed e' la fase
   interna del ciclo, non una notizia. Da lontano lampeggiava e non voleva dire
   niente. Adesso quello finisce nella striscia diagnostica in fondo, e la
   fascia grande dice una cosa sola e stabile: CALMO, IN OSSERVAZIONE,
   ALLERTA, GUASTO, FERMO.                                                   */

const $  = (s) => document.querySelector(s);
const $$ = (s) => document.querySelectorAll(s);

const PERIODO_STATO = 3000;
const PERIODO_FRAME = 5000;

let inPausa = false;
let ultimoContatto = 0;
let configCaricata = false;

/* ---------------- utilita' ---------------- */

const ora = (iso) => {
  if (!iso) return "—";
  const d = new Date(iso);
  return isNaN(d) ? "—" : d.toLocaleTimeString("it-IT", {hour:"2-digit", minute:"2-digit", second:"2-digit"});
};
const num = (v, dec = 2) => (v === null || v === undefined || v === "") ? "—" : Number(v).toFixed(dec);
const gradi = (v) => (Math.round(v) % 360 + 360) % 360;
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));

/* L'ora secondo il motore, non secondo il browser. In dimostrazione il motore
   rigioca il tempo simulato e le sue scadenze vivono li' dentro: confrontarle
   con l'orologio di questo PC dava "prossimo avviso fra 71 minuti" su un
   cooldown di quindici. */
const adessoMotore = (s) => s.adesso ? new Date(s.adesso) : new Date();

const ROSA = ["N","NNE","NE","ENE","E","ESE","SE","SSE","S","SSO","SO","OSO","O","ONO","NO","NNO"];
const bussola = (g) => ROSA[Math.round(gradi(g) / 22.5) % 16];

const ETICHETTE = {
  allerta:         ["ALLERTA",         "et-allerta"],
  in_cooldown:     ["allerta gia' inviata", "et-cooldown"],
  scartato_da_B:   ["fermato dalla verifica", "et-scarto"],
  in_osservazione: ["in osservazione", "et-osserva"],
  mascherato:      ["zona ignorata",   "et-scarto"],
  sospeso_admin:   ["sospeso",         "et-sospeso"],
  camera_offline:  ["camera muta",     "et-guasto"],
  watchdog_allerta:["AVVISO TECNICO",  "et-guasto"],
};

/* 'in_osservazione' e' lo stato di OGNI ciclo ordinario, anche quando non e'
   stato visto niente: la pipeline lo usa per dire "non confermato". Scritto
   cosi' com'e' contraddiceva la fascia, che diceva CALMO mentre la didascalia
   diceva "in osservazione". Qui la parola dipende dal conteggio, che e' la
   cosa che la determina davvero. */
function etichettaEvento(e){
  if (e.stato === "in_osservazione")
    return e.conteggio ? ["in osservazione", "et-osserva"]
                       : ["nessuna rilevazione", "et-scarto"];
  return ETICHETTE[e.stato] || [e.stato || "?", "et-osserva"];
}

/* ---------------- navigazione fra le schermate ----------------
   Storico, Guida e Impostazioni erano tutti pannelli della stessa pagina, uno
   sotto l'altro. Adesso sono schermate: se ne vede una per volta, e quella di
   vigilanza mostra una cosa sola.                                          */

function mostraVista(nome){
  $$(".vista").forEach(v => v.classList.toggle("attiva", v.id === "vista-" + nome));
  $$("#nav button").forEach(b => {
    if (b.dataset.vista === nome) b.setAttribute("aria-current", "page");
    else b.removeAttribute("aria-current");
  });
  if (nome === "impostazioni" && !configCaricata) caricaConfig();
  if (nome !== "guida") window.scrollTo(0, 0);
}

$$("#nav button").forEach(b => { b.onclick = () => mostraVista(b.dataset.vista); });

/* ---------------- lo stato operativo ----------------
   Una funzione sola, perche' e' la cosa che tutta l'interfaccia comunica e
   deve avere una definizione sola. Ritorna [classe, parola, spiegazione].  */

function statoOperativo(s){
  const e = s.ultimo_evento || {};
  const so = s.soglie || {};

  if (!s.attivo)
    return ["fermo", "FERMO", "la vigilanza non e' in corso — premi Avvia vigilanza"];

  if (s.stato === "telecamera muta" || s.stato === "errore" || s.errori_consecutivi >= 3)
    return ["guasto", "GUASTO",
            "la telecamera non risponde: " + esc(s.ultimo_errore || "causa sconosciuta")];

  const inCooldown = s.cooldown_fino && new Date(s.cooldown_fino) > adessoMotore(s);
  const eAllerta = e.allerta || e.stato === "allerta" || e.stato === "allerta sospesa"
                   || e.stato === "watchdog_allerta";

  if (eAllerta || inCooldown){
    const dove = (e.azimut !== null && e.azimut !== undefined)
      ? `verso ${gradi(e.azimut)}° (${bussola(e.azimut)})` : "nel settore sorvegliato";
    return ["allerta", "ALLERTA",
            `fumo confermato ${dove}. Guarda la foto, verifica, poi decidi.`];
  }

  if (s.pausa_admin)
    return ["osserva", "NOTIFICHE SOSPESE",
            "le rilevazioni continuano ma nessuno viene avvisato"];

  if (e.conteggio >= 1){
    const k = so.k || "?";
    return ["osserva", "IN OSSERVAZIONE",
            `qualcosa si ripete nello stesso punto: ${e.conteggio} rilevazioni su ${k} ` +
            `necessarie per far partire l'allerta`];
  }

  return ["calmo", "CALMO", "nessun fumo persistente nel settore sorvegliato"];
}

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

  const so = s.soglie || {}, tg = s.telegram || {}, src = s.sorgente || {};
  const e  = s.ultimo_evento || {};
  const r7 = s.riepilogo || {};

  $("#postazione").textContent = s.postazione || "—";
  $("#piede-modello").textContent = s.modello || "";

  // --- la fascia ---
  const [classe, parola, spiega] = statoOperativo(s);
  const fascia = $("#fascia");
  fascia.className = "fascia " + classe;
  $("#fascia-parola").textContent = parola;
  $("#fascia-spiega").innerHTML = spiega;
  $("#fascia-ora").textContent = s.anteprima_ora
    ? "ultimo fotogramma " + ora(s.anteprima_ora) : "";

  // --- avvisi: le cose che l'operatore deve sapere adesso ---
  const avvisi = [];
  if (s.finto) avvisi.push("<b>Modello di prova attivo.</b> NON rileva incendi veri. " +
                           "Scarica i pesi con <code>vesta.py dati --scarica</code>.");
  if (s.pausa_admin) avvisi.push("<b>Notifiche sospese.</b> Le rilevazioni continuano " +
                                 "ma nessuno viene avvisato.");
  if (!s.invio_reale) avvisi.push("<b>Invio Telegram disattivato.</b> Le allerte " +
                                  "finiscono solo nel registro.");
  if (s.errori_consecutivi >= 3) avvisi.push(
      `<b>Telecamera muta da ${s.errori_consecutivi} cicli:</b> ${esc(s.ultimo_errore || "?")}`);
  $("#avvisi").innerHTML = avvisi.map(a => `<div class="avviso">${a}</div>`).join("");

  // --- i tre numeri ---
  const k = so.k || 3;
  const conteggio = e.conteggio || 0;
  $("#v-persistenza").textContent = `${conteggio} / ${k}`;
  $("#s-persistenza").textContent = `rilevazioni nella stessa zona, entro ${so.n ?? "?"} min`;
  $("#n-persistenza").className = "numero" + (conteggio >= k ? " allarme" : conteggio ? " acceso" : "");

  const b = e.punteggio_b;
  $("#v-verifica").textContent = b ? num(b) : "—";
  $("#s-verifica").textContent = `soglia ${num(so.verifica_b)} — il fumo sale e cresce`;
  $("#n-verifica").className = "numero" + (b && b >= (so.verifica_b || 1) ? " allarme" : b ? " acceso" : "");

  // Il terzo riquadro cambia mestiere: in cooldown la domanda dell'operatore
  // non e' piu' "quante allerte questa settimana" ma "quando puo' ripartire".
  const finoA = s.cooldown_fino ? new Date(s.cooldown_fino) : null;
  if (finoA && finoA > adessoMotore(s)){
    const minuti = Math.max(1, Math.round((finoA - adessoMotore(s)) / 60000));
    $("#n-allerte").querySelector(".nome").textContent = "Prossimo avviso";
    $("#v-allerte").textContent = `fra ${minuti}′`;
    $("#s-allerte").textContent = "allerta gia' inviata: non si ripete";
    $("#n-allerte").className = "numero allarme";
  } else {
    $("#n-allerte").querySelector(".nome").textContent = "Allerte";
    $("#v-allerte").textContent = r7.allerte ?? "—";
    $("#s-allerte").textContent = `ultimi 7 giorni — ${r7.allerte_al_giorno ?? "0"} al giorno`;
    $("#n-allerte").className = "numero";
  }

  // --- didascalia sotto l'immagine ---
  const d = [];
  if (e.stato) d.push(`<b>${esc(etichettaEvento(e)[0])}</b>`);
  if (e.confidenza_a !== undefined) d.push(`rete A ${num(e.confidenza_a)}`);
  if (e.punteggio_b) d.push(`verifica B ${num(e.punteggio_b)}`);
  if (e.azimut !== null && e.azimut !== undefined)
    d.push(`azimut ${gradi(e.azimut)}° ${bussola(e.azimut)}`);
  $("#didascalia").innerHTML = d.join(" ");

  // --- la striscia diagnostica: una riga, non un pannello ---
  const fase = s.attivo ? s.stato : "fermo";
  $("#striscia").innerHTML = [
    ["telecamera", src.ultimo_errore
        ? `<span class="no">${esc(src.ultimo_errore)}</span>`
        : '<span class="si">regolare</span>'],
    ["cadenza", `<b>1</b> fotogramma ogni <b>${s.intervallo_sec ?? 60}</b> s`],
    ["fase", `${esc(fase)} · ciclo <b>${s.cicli}</b>`],
    ["analisi", `<b>${s.ms_inferenza ?? "—"}</b> ms`],
    ["prossimo", `<b>${ora(s.prossimo_ciclo)}</b>`],
    ["telegram", tg.configurato
        ? (tg.invio_reale ? '<span class="si">attivo</span>'
                          : '<span class="attenzione">invio spento</span>')
        : '<span class="no">non configurato</span>'],
  ].map(([et, v]) => `<span><span class="et">${et}</span> ${v}</span>`).join("");

  // --- storico ---
  $("#kpi-cicli").textContent    = r7.cicli ?? "—";
  $("#kpi-allerte").textContent  = r7.allerte ?? "—";
  $("#kpi-algiorno").textContent = r7.allerte_al_giorno ?? "—";
  $("#kpi-scartati").textContent = r7.scartati_da_B ?? "—";

  // --- pulsanti ---
  $("#btn-avvia").disabled = s.attivo;
  $("#btn-ferma").disabled = !s.attivo;
  $("#btn-ciclo").disabled = !s.attivo;
  inPausa = !!s.pausa_admin;
  $("#btn-pausa").textContent = inPausa ? "Riattiva notifiche" : "Sospendi notifiche";

  disegnaEventi(s.eventi || []);
}

function mostraDisconnessione(){
  const fascia = $("#fascia");
  fascia.className = "fascia guasto";
  $("#fascia-parola").textContent = "MOTORE IRRAGGIUNGIBILE";
  $("#fascia-spiega").textContent =
    "la pagina non parla piu' con VESTA: quello che vedi qui sotto e' vecchio";
  $("#fascia-ora").textContent = ultimoContatto
    ? "ultimo contatto " + ora(new Date(ultimoContatto).toISOString()) : "mai connesso";
}

/* ---------------- eventi ---------------- */

/* La tabella si ridisegna solo se e' davvero cambiata. Prima veniva rifatta a
   ogni interrogazione, cioe' ogni tre secondi: sessanta righe di HTML nuovo e
   diciotto miniature riscaricate per non cambiare niente. */
let firmaEventi = "";
const righeCache = new Map();   // "id:stato" -> <tr> gia' costruita

function costruisciRiga(e){
  const [testo, classe] = etichettaEvento(e);
  // Niente loading="lazy": le righe vengono riagganciate al DOM a ogni
  // giro e Chrome fa ripartire da capo la valutazione del caricamento
  // pigro, cosi' le miniature non arrivavano mai a caricarsi. A 6 KB
  // l'una, con cache di un giorno, si caricano subito e basta.
  const mini = e.id && e.evidenza
    ? `<img class="miniatura" src="/api/evidenza/${e.id}?mini=1" alt="">` : "";
  const tr = document.createElement("tr");
  tr.innerHTML =
      `<td>${ora(e.istante)}</td>` +
      `<td><span class="etichetta ${classe}">${esc(testo)}</span></td>` +
      `<td>${num(e.confidenza_a)}</td>` +
      `<td>${e.conteggio ? `${e.conteggio}× / ${Math.round(e.minuti_persistenza || 0)}′` : "—"}</td>` +
      `<td>${e.punteggio_b ? num(e.punteggio_b) : "—"}</td>` +
      `<td>${(e.azimut ?? null) !== null ? gradi(e.azimut) + "°" : "—"}</td>` +
      `<td>${mini}</td>`;
  return tr;
}

function disegnaEventi(eventi){
  const soloAllerte = $("#solo-allerte").checked;
  const firma = soloAllerte + "|" + eventi.map(e => e.id + ":" + e.stato).join(",");
  if (firma === firmaEventi) return;
  firmaEventi = firma;
  const righe = (soloAllerte ? eventi.filter(e => e.allerta || e.stato === "allerta") : eventi).slice(0, 60);
  const corpo = $("#eventi");
  if (!righe.length){
    corpo.innerHTML = '<tr><td colspan="7" class="vuoto">nessun evento</td></tr>';
    return;
  }
  // Si riusano le <tr> gia' costruite invece di riscrivere tutto l'innerHTML.
  // Riscrivendolo, a ogni giro le miniature ripartivano da zero e non
  // arrivavano mai a caricarsi: in dimostrazione un evento nuovo entra ogni
  // secondo e mezzo, e la colonna delle foto restava vuota.
  const frammento = document.createDocumentFragment();
  const vive = new Set();
  for (const e of righe){
    const chiave = e.id + ":" + e.stato;
    let tr = righeCache.get(chiave);
    if (!tr){ tr = costruisciRiga(e); righeCache.set(chiave, tr); }
    vive.add(chiave);
    frammento.appendChild(tr);
  }
  for (const k of [...righeCache.keys()]) if (!vive.has(k)) righeCache.delete(k);
  corpo.replaceChildren(frammento);
}

/* ---------------- anteprima ---------------- */

function aggiornaFrame(){
  const img = $("#anteprima");
  const nuova = new Image();
  nuova.onload = () => {                 // scambio a caricamento finito: niente sfarfallio
    img.src = nuova.src;
    img.hidden = false;
    $("#vuoto-immagine").hidden = true;
    // La cornice prende la forma della telecamera vera invece di imporre il
    // 16:9: con un sensore 4:3 le bande nere si mangiavano un quarto
    // dell'immagine, che qui e' la cosa piu' importante della pagina.
    if (nuova.naturalWidth && nuova.naturalHeight)
      img.parentElement.style.aspectRatio = nuova.naturalWidth + "/" + nuova.naturalHeight;
  };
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
    const campo = document.querySelector(`#modulo [name="${k}"]`);
    if (!campo) continue;
    if (campo.type === "checkbox") campo.checked = !!v;
    else if (campo.type === "password") campo.value = "";
    else campo.value = v;
  }
  configCaricata = true;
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
      ? `salvato — riavvia la vigilanza per applicare: ${d.riavvio_necessario.join(", ")}`
      : "salvato e applicato subito";
    configCaricata = false;                      // la prossima apertura rilegge dal motore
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
   Il predefinito e' il chiaro: e' un'interfaccia istituzionale, che si guarda
   di giorno e si proietta in riunione. Chi veglia di notte davanti allo
   schermo sceglie lo scuro, e la scelta resta in localStorage -- e' una cosa
   di chi guarda, non della postazione.                                     */

function applicaTema(tema){
  if (tema) document.documentElement.setAttribute("data-tema", tema);
  else document.documentElement.removeAttribute("data-tema");
  const scuroDiSistema = matchMedia("(prefers-color-scheme: dark)").matches;
  const scuroAdesso = tema ? tema === "scuro" : scuroDiSistema;
  $("#btn-tema").textContent = scuroAdesso ? "tema chiaro" : "tema scuro";
}

try { applicaTema(localStorage.getItem("vesta-tema")); }
catch (e) { applicaTema(null); }        // finestra privata, o storage negato

$("#btn-tema").onclick = () => {
  const scuroDiSistema = matchMedia("(prefers-color-scheme: dark)").matches;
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

aggiornaStato();
aggiornaFrame();
caricaDiagnostica();
setInterval(aggiornaStato, PERIODO_STATO);
setInterval(aggiornaFrame, PERIODO_FRAME);
setInterval(caricaDiagnostica, 60000);
