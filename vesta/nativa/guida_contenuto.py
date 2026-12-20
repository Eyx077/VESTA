# SPDX-FileCopyrightText: 2026 Tommaso Pieri
# SPDX-License-Identifier: AGPL-3.0-only
# Termini aggiuntivi AGPL sez. 7: ECCEZIONE_AGPL.md
# Qt Rich Text capisce un sottoinsieme di HTML4/CSS2: niente border-radius né box-shadow
#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

from typing import List, Tuple

from ..config import rimedio_pesi_mancanti
from .stile import Palette

INDICE: List[Tuple[str, str]] = [
    ("g1", "Panoramica"),
    ("g2", "Funzionamento"),
    ("g3", "Tempi di rilevamento"),
    ("g4", "Scelta della telecamera"),
    ("g5", "Prima configurazione"),
    ("g6", "Notifiche Telegram"),
    ("g7", "Più telecamere"),
    ("g8", "Avvio automatico"),
    ("g9", "Spazio su disco"),
    ("g10", "Gestione delle allerte"),
    ("g11", "Risoluzione dei problemi"),
    ("g12", "Fonti e licenze"),
]


def _riquadro_evidenziato(p: Palette, html_interno: str) -> str:
    return (
        f'<table width="100%" cellspacing="0" cellpadding="0" '
        f'style="background-color:{p.sfondo_interno}; margin:10px 0;">'
        f'<tr><td width="4" style="background-color:{p.accento};"></td>'
        f'<td style="padding:10px 14px;">{html_interno}</td></tr></table>'
    )


def _tabella(p: Palette, intestazioni: List[str], righe: List[List[str]]) -> str:
    celle_intestazione = "".join(f'<th align="left" style="color:{p.testo_secondario}; '
                                 f'border-bottom:1px solid {p.bordo}; padding:4px 10px;">{h}</th>'
                                 for h in intestazioni)
    righe_html = []
    for riga in righe:
        celle = "".join(f'<td style="padding:4px 10px; border-bottom:1px solid {p.bordo};">{c}</td>'
                        for c in riga)
        righe_html.append(f"<tr>{celle}</tr>")
    return (f'<table width="100%" cellspacing="0" style="margin:8px 0;">'
            f'<tr>{celle_intestazione}</tr>{"".join(righe_html)}</table>')


def sezioni_html(p: Palette) -> List[Tuple[str, str, str]]:
    g1 = f"""
    <h3><a name="g1"></a>1. Funzioni e limiti</h3>
    <p>VESTA sorveglia un settore fisso di bosco con una telecamera fissa, analizza
    <b>un fotogramma al minuto</b> e invia una notifica Telegram quando rileva
    fumo che <b>persiste nello stesso punto</b>. Funziona su un normale PC in
    sede, senza server e senza abbonamenti.</p>
    {_riquadro_evidenziato(p, "<b>Non sostituisce la decisione umana.</b> È un sistema di "
                 "supporto alla sorveglianza: segnala e mostra l'immagine. La "
                 "decisione spetta all'operatore, che verifica sempre prima di "
                 "attivare una squadra.")}
    <p>Quattro limiti da conoscere in anticipo:</p>
    <ul>
      <li><b>Di notte non rileva.</b> VESTA riconosce il fumo nell'immagine: al
      buio non è visibile, e l'illuminatore infrarosso della telecamera arriva a
      trenta metri, non a cinque chilometri. Copertura effettiva: dall'alba al
      tramonto.</li>
      <li><b>Con immagini in bianco e nero non genera allerte automatiche.</b> La
      verifica temporale riconosce il fumo anche dal calo di saturazione del
      paesaggio: se la telecamera passa all'infrarosso la barra di stato mostra
      <b>BIANCO E NERO</b>, in rosso, e nessuna allerta automatica può partire.
      La segnalazione manuale resta disponibile.</li>
      <li><b>Rileva il fumo, non le fiamme.</b> Il fumo si alza sopra la
      vegetazione e si vede da lontano molto prima del fuoco: è il motivo della
      scelta. Un incendio senza pennacchio visibile resta invisibile.</li>
      <li><b>Copre solo il settore inquadrato.</b> Fuori dall'inquadratura non
      rileva nulla.</li>
    </ul>
    """

    g2 = f"""
    <h3><a name="g2"></a>2. Il processo di decisione</h3>
    <p><b>Fase 1: il rilevatore.</b> Una rete neurale addestrata su fotografie
    di incendi reali analizza ogni fotogramma (modello Pyronear, lo stesso
    impiegato sulle torri di avvistamento francesi). La soglia è <b>bassa</b>
    per scelta: da sola produrrebbe molti errori.</p>
    <p><b>Fase 2: la persistenza.</b> Un rilevamento isolato non basta.
    VESTA suddivide l'immagine in una griglia e richiede <b>K rilevamenti entro N
    minuti nella stessa cella</b> (valori predefiniti: 3 su 10 minuti). Un
    riflesso, un uccello o del pulviscolo non ricompaiono nello stesso punto per
    diversi minuti; un pennacchio sì.</p>
    <p><b>Fase 3: la verifica temporale.</b> Il fumo ha un comportamento
    caratteristico: <b>sale e si espande</b>. Una nuvola trasla, un'ombra scorre,
    un riflesso lampeggia. VESTA confronta i fotogrammi accumulati e assegna un
    punteggio a questo comportamento. Se non lo riconosce trattiene l'allerta.
    Il veto però scade: quando la persistenza continua a confermare per il tempo
    impostato in Impostazioni (predefinito: cinque minuti), VESTA invia l'allerta
    lo stesso e nel messaggio dichiara che la verifica temporale non l'ha
    confermata.</p>
    {_riquadro_evidenziato(p, "Per questo <b>non si alza la soglia del singolo "
                 "fotogramma</b> per ridurre i falsi allarmi: la decisione "
                 "si basa sull'aggregazione nel tempo. Alzare la soglia "
                 "eliminerebbe solo il fumo lontano e debole, cioè proprio "
                 "quello che occorre rilevare per primo.")}
    """

    g3 = f"""
    <h3><a name="g3"></a>3. Tempi di rilevamento misurati</h3>
    <p>Misurati su tre incendi reali della raccolta FIgLib (torri di avvistamento
    della California, un fotogramma al minuto, quaranta minuti prima
    dell'ignizione e quaranta dopo). Nessuno di questi fotogrammi è stato usato
    per l'addestramento.</p>
    {_tabella(p, ["sequenza", "ritardo", "allerte premature"], [
        ["20160604 rm-n-mobo-c", "2 min", "0"],
        ["20170520 lp-s-iqeye", "3 min", "0"],
        ["20190610 bh-w-mobo-c", "10 min", "0"],
        ["<b>media</b>", "<b>5,0 min</b>", "<b>0 su 120 min</b>"],
    ])}
    <p>Queste tre sequenze sono fra le più rapide. Sulle trenta sequenze della
    baseline VESTA ne rileva <b>19</b>, con un ritardo medio di <b>12,8
    minuti</b>.</p>
    <p>Il riferimento accademico sullo stesso dataset (SmokeyNet) è di
    <b>3,12 minuti</b>: VESTA è più lenta. In due ore di osservazione
    precedenti all'ignizione non ha però generato <b>nessun falso allarme</b>.
    Dopo una settimana di falsi allarmi la squadra smette di aprire i messaggi,
    quindi quel numero pesa quanto il ritardo.</p>
    <p>Come si ripete la misura è descritto per chi sviluppa VESTA nel
    repository del progetto, in <code>docs/MISURE.md</code>.</p>
    """

    g4 = f"""
    <h3><a name="g4"></a>4. Scelta della telecamera</h3>
    {_riquadro_evidenziato(p, "<b>Evitare le telecamere PTZ</b>, cioè motorizzate e "
                 "orientabili. Sembrano preferibili perché coprono di più, ma "
                 "con VESTA <i>impediscono il rilevamento</i>. Il filtro di "
                 "persistenza conta i rilevamenti <b>nello stesso punto "
                 "dell'inquadratura</b>. Se la telecamera si muove fra un "
                 "minuto e l'altro, lo stesso pennacchio cade in celle "
                 "diverse, non accumula i rilevamenti necessari e l'allerta "
                 "non parte.")}
    <p>Serve una telecamera <b>a corpo fisso</b>. Uno zoom motorizzato
    (varifocale) è un vantaggio: l'inquadratura si regola una volta da remoto,
    senza salire sul tetto, e poi resta fissa.</p>
    <p>La risoluzione conta soprattutto per la verifica temporale, che sui
    computer con almeno 8 GB di RAM lavora a 2048 px: su 30 incendi FIgLib ne
    conferma 22 a 2048 px e 19 a 960. Una 1080p le fornisce 1920 px, una 4K
    tutti i 2048. Il rilevatore invece riceve l'inquadratura intera ridotta a
    1024 px, a meno di attivare l'analisi a tasselli, che alla soglia
    predefinita rileva meno incendi (19 su 30 invece di 22).</p>
    <ul>
      <li><b>Consigliata: Reolink RLC-811A, ~150-200 &euro;.</b> 8 MP /
      4K, varifocale motorizzata 2,7-13,5 mm (campo visivo da 105&deg; a
      31&deg;), PoE, IP67, RTSP standard.</li>
      <li><b>Budget ridotto: Reolink RLC-810A, ~90-110 &euro;.</b> Stessa
      4K, stesso PoE, ma obiettivo fisso: il puntamento va definito al momento
      del montaggio.</li>
      <li><b>Prima dell'acquisto.</b> Appoggia a una finestra rivolta verso il
      bosco un vecchio telefono Android con un'app che espone RTSP: mostra ciò
      che nessuna scheda tecnica indica, cioè da dove si vede davvero il
      crinale, per quante ore il sole è in controluce e quanti falsi allarmi
      genera quel punto di osservazione.</li>
    </ul>
    <p>Impostazione consigliata: zoom a circa metà (~60&deg;), inquadrando il
    crinale con <b>una porzione di cielo sopra</b>. Il fumo si distingue perché
    sale contro il cielo, non contro il bosco.</p>
    <p><b>Inquadrare il bosco, non l'abitato.</b> Se l'inquadratura comprende
    case, giardini o strade con persone riconoscibili, si applica la normativa
    sulla videosorveglianza. Un crinale boscato a chilometri di distanza non
    pone il problema, ed è anche la posizione più efficace.</p>
    """

    g5 = """
    <h3><a name="g5"></a>5. Prima configurazione</h3>
    <p>Al primo avvio si apre la <b>configurazione guidata</b>, che si riapre
    in qualsiasi momento da <b>Impostazioni &rarr; Configurazione
    guidata</b>. I passi sono cinque:</p>
    <ol>
      <li><b>Postazione</b>: il nome che compare in ogni messaggio.</li>
      <li><b>Telecamera</b>: per una Reolink bastano indirizzo IP, utente e
      password, dopo aver attivato RTSP nell'app Reolink. <b>Prova la
      telecamera</b> mostra l'immagine ricevuta, la risoluzione e se è a
      colori; se non riesce, dice la causa: IP che non risponde, RTSP spento,
      utente o password sbagliati. Per un'altra marca si scrive l'indirizzo
      RTSP completo, da provare prima in VLC se non funziona.</li>
      <li><b>Direzione</b>: campo visivo e azimut del centro
      dell'inquadratura. Senza, l'allerta indica una direzione errata, il che
      è peggio di non indicarla. Si può rimandare.</li>
      <li><b>Telegram</b>: vedi il capitolo seguente.</li>
      <li><b>Riepilogo</b>: <b>Salva e avvia</b> salva le impostazioni e fa
      partire la sorveglianza.</li>
    </ol>
    <p>Finché la configurazione non è completata la barra di stato mostra
    FERMO, e <b>Avvia sorveglianza</b> riapre la configurazione guidata:
    altrimenti VESTA sorveglierebbe la webcam del PC.</p>
    <p>Il resto si imposta dopo, in <b>Impostazioni</b>:</p>
    <ul>
      <li><b>Avvio con Windows</b>, se non è stato attivato durante
      l'installazione: vedi il capitolo 8;</li>
      <li>le coordinate della telecamera: l'allerta conterrà il link alla
      mappa. Indicano una direzione, non la posizione dell'incendio: VESTA
      non conosce la distanza;</li>
      <li>le zone escluse su camini, case e strade sterrate, che evitano
      mesi di falsi allarmi;</li>
      <li>le altre telecamere, con <b>Aggiungi</b> in Telecamere: sorgente,
      direzione e zone sono di ogni telecamera, le soglie valgono per
      tutte.</li>
    </ul>
    <p>Soglie, intervallo e verifica temporale stanno sotto <b>Mostra
    impostazioni avanzate</b>, chiuse: sono valori misurati su 30 incendi
    reali, e cambiarli peggiora quasi sempre il rilevamento. Prima di salvarli
    VESTA chiede conferma; ogni modifica alle impostazioni finisce nel
    <b>registro delle modifiche</b>, in fondo alle avanzate, e nel rapporto
    giornaliero su Telegram, con il nome dell'utente Windows. Da chiuse, una
    riga dice quante impostazioni avanzate sono diverse dai valori consigliati,
    e <b>Ripristina i valori consigliati</b> le riporta tutte indietro.</p>
    """

    g6 = """
    <h3><a name="g6"></a>6. Notifiche Telegram</h3>
    <p>Le allerte arrivano nel gruppo dei volontari attraverso un
    <b>bot</b>, un account Telegram che appartiene a VESTA. Nella
    configurazione guidata:</p>
    <ol>
      <li>Su Telegram cerca <code>@BotFather</code>, invia
      <code>/newbot</code> e scegli un nome. La risposta contiene il
      <b>token</b>: incollalo e premi <b>Controlla</b>.</li>
      <li>Aggiungi il bot al gruppo e premi <b>Trova il gruppo</b>: VESTA
      legge l'aggiunta dagli aggiornamenti del bot, senza bisogno di cercare
      il chat ID. Se non trova niente, togli e riaggiungi il bot, oppure
      scrivi <code>/start@nome_del_bot</code> nel gruppo: Telegram conserva
      questi aggiornamenti per 24 ore.</li>
      <li>Premi <b>Invia messaggio di prova</b>. Se arriva nel gruppo, l'invio
      delle allerte è già attivo.</li>
    </ol>
    <p>Token e chat ID restano modificabili in <b>Impostazioni &rarr;
    Notifiche Telegram</b>, dove <b>Invia messaggio di prova</b> prova i
    valori scritti nei campi prima di salvarli. Il pulsante <b>Messaggio di
    prova</b> in Sorveglianza prova invece le impostazioni salvate. Senza la
    spunta <b>invio attivo</b> VESTA registra le allerte senza inviarle. Il
    token è una password: chi lo conosce può scrivere a nome del bot.</p>
    <p>Il messaggio di prova ha un'intestazione diversa da quella di
    un'allerta: nessuno deve poter scambiare una prova per un allarme.</p>
    <p><b>Senza internet.</b> Un'allerta o un rapporto che Telegram non
    riceve restano da consegnare, anche se il PC si riavvia: VESTA riprova
    ogni due minuti e, appena la rete torna, li invia con scritto di quanto
    sono in ritardo. Dopo un giorno smette di riprovare. Nello Storico
    l'allerta porta la nota <i>da consegnare</i>, e dopo un giorno <i>non
    consegnata</i>. Il rapporto giornaliero le conta entrambe.</p>
    """

    g7 = f"""
    <h3><a name="g7"></a>7. Più telecamere</h3>
    <p>Una postazione gestisce <b>fino a sei</b> telecamere, aggiunte da
    Impostazioni: ognuna ha nome, indirizzo, campo visivo e direzione propri. Il
    nome compare nell'allerta e nello storico, quindi conviene che indichi il
    settore inquadrato (<i>Valle</i>, <i>Crinale</i>) e non <i>cam1</i>.</p>
    <p>Ogni telecamera lavora in un thread separato: una telecamera che smette di
    rispondere non ferma le altre.</p>
    {_riquadro_evidenziato(p, "<b>La barra di stato mostra la telecamera nella condizione "
                 "peggiore</b>, non quella selezionata. Se una sola delle sei "
                 "non è raggiungibile, la barra indica GUASTO anche mentre le "
                 "altre cinque sorvegliano: è l'unico modo per evitare che "
                 "un operatore resti davanti a una schermata verde con una "
                 "telecamera fuori servizio.")}
    <p>Il rilevatore è invece unico e VESTA analizza le telecamere in
    sequenza: la memoria non si moltiplica, ma <b>i tempi si sommano</b>. Il
    tempo di analisi di una telecamera va moltiplicato per il numero di
    telecamere, e il minuto fra un ciclo e il successivo non è estendibile. Se
    ci si avvicina al limite, controllare che l'analisi a tasselli sia spenta,
    come per impostazione predefinita, o allungare l'intervallo: un fotogramma ogni due minuti è preferibile a cicli che non
    terminano mai in tempo.</p>
    <p>Con <b>due telecamere che inquadrano la stessa valle da punti
    diversi</b>, le due direzioni si incrociano nel punto dell'incendio. VESTA
    non esegue il calcolo: l'incrocio lo tracci tu sulla mappa con le due
    direzioni ricevute. Resta l'unico modo per passare dalla <i>direzione</i>
    alla <i>posizione</i>.</p>
    """

    g8 = f"""
    <h3><a name="g8"></a>8. Avvio automatico dopo un'interruzione di corrente</h3>
    <p>Se la corrente in sede manca di notte e torna alle quattro, il PC si
    riaccende ma VESTA no, perché nessuno la avvia. Per alcune ore la
    postazione resta senza sorveglianza. È il modo più comune in cui questi
    impianti smettono di funzionare: non si guastano, restano spenti.</p>
    <p>La configurazione si esegue una sola volta, sul computer della sede:
    durante l'installazione, con la casella <i>Avvia VESTA all'accesso a
    Windows</i>, già spuntata, oppure in seguito in <b>Impostazioni &rarr;
    Avvio con Windows</b>.</p>
    <p>Da quel momento VESTA si avvia trenta secondi dopo l'accesso a Windows,
    senza finestra di console, e <b>se il programma si chiude Windows lo riavvia
    ogni minuto</b>. Un collegamento nella cartella Esecuzione automatica
    avvierebbe il programma una volta sola, senza controllarlo.</p>
    <p><b>Limiti del riavvio automatico.</b> Il riavvio interviene quando il
    programma <i>si chiude</i>: se invece resta in esecuzione ma bloccato (per
    esempio in una lettura della telecamera che non termina) Windows vede un
    processo attivo e non lo riavvia. Per questo caso esiste il
    <b>rapporto giornaliero</b>: se un giorno non arriva, segnala che VESTA si
    è bloccata, cosa che la barra di stato non può comunicare a nessuno alle
    quattro di notte.</p>
    {_riquadro_evidenziato(p, "<b>Serve anche l'accesso automatico a Windows.</b> VESTA "
                 "si avvia all'accesso dell'utente, non all'accensione: se dopo "
                 "un'interruzione di corrente il PC si ferma alla schermata "
                 "della password, la sorveglianza resta ferma. L'installazione "
                 "lo configura con la casella <i>Accedi a Windows automaticamente "
                 "dopo un riavvio</i>, oppure in seguito <b>Configura</b> in "
                 "<b>Impostazioni &rarr; Avvio con Windows</b>: Windows "
                 "chiede i permessi di amministratore e VESTA la password, che "
                 "resta cifrata nel sistema. Conviene un utente Windows dedicato "
                 "alla postazione. Il rapporto giornaliero avvisa se l'accesso "
                 "automatico non è pronto, e dopo ogni riavvio arriva un messaggio "
                 "con i minuti di sorveglianza persi.")}
    <p>Lo stato di entrambi si legge in <b>Impostazioni &rarr; Avvio con
    Windows</b>, da dove si disattivano. La disinstallazione toglie l'avvio
    automatico e chiede se disattivare anche l'accesso automatico: senza VESTA
    il PC continuerebbe a entrare senza password.</p>
    """

    g9 = f"""
    <h3><a name="g9"></a>9. Spazio su disco</h3>
    <p>VESTA analizza un fotogramma al minuto e <b>registra ogni ciclo</b>, anche
    quelli senza eventi: sono 1440 righe al giorno, oltre alle immagini. Senza
    manutenzione, dopo alcuni mesi il disco del computer in sede si
    riempirebbe e VESTA si fermerebbe: un guasto silenzioso, che si presenta
    sempre nella stagione peggiore.</p>
    <p>Non devi intervenire: VESTA fa la pulizia una volta al giorno. In
    <b>Impostazioni &rarr; Archivio</b> un solo valore stabilisce
    il periodo di conservazione, <i>Giorni di conservazione</i>, predefinito a
    <b>60</b>.</p>
    {_riquadro_evidenziato(p, "<b>VESTA non cancella mai le allerte</b>, "
                 "nemmeno le più vecchie. Il valore riguarda solo i cicli "
                 "senza eventi. Lo storico delle allerte documenta cosa ha "
                 "rilevato VESTA e quando: è l'archivio da consultare se "
                 "occorre rendere conto di un intervento.")}
    <p>Come ordine di grandezza, misurato su questa installazione: una riga di
    storico occupa circa <b>160 byte</b>, quindi sessanta giorni sono circa
    quindici megabyte. Le immagini occupano di più (in media 57 KB ciascuna),
    ma VESTA le salva solo quando c'è qualcosa da documentare: un'allerta,
    un'allerta ripetuta durante la pausa, un fotogramma scartato dalla verifica
    temporale. Il registro di funzionamento ruota da solo e non supera mai gli
    <b>8 MB</b>.</p>
    <p>Con poco spazio disponibile si può scendere a 30 giorni; per conservare
    più materiale utile alla taratura delle soglie si può aumentare il valore,
    senza limiti pratici oltre alla capacità del disco.</p>
    """

    g10 = """
    <h3><a name="g10"></a>10. Gestione delle allerte</h3>
    <p>Il messaggio contiene l'ora, la <b>direzione</b>, il numero di
    rilevamenti e i minuti in cui sono avvenuti, i due punteggi e
    l'<b>immagine con il riquadro sul fumo</b>.</p>
    <ol>
      <li>Esamina l'immagine. Nella maggior parte dei casi si capisce in pochi
      secondi se si tratta di fumo.</li>
      <li>Confronta la direzione con la conoscenza del territorio.</li>
      <li><b>Verifica</b> con un'osservazione diretta, una telefonata, chiunque
      sia in zona.</li>
      <li>Solo dopo decidi. Non attivare mai una squadra sulla sola
      allerta.</li>
    </ol>
    <p>Dopo un'allerta VESTA entra in <b>pausa</b> per alcuni minuti: continua
    ad analizzare e registrare, ma non ripete la notifica. Evita che un solo
    incendio generi decine di messaggi.</p>
    """

    g11 = f"""
    <h3><a name="g11"></a>11. Risoluzione dei problemi</h3>
    {_tabella(p, ["sintomo", "verifica"], [
        ["&laquo;rilevatore simulato attivo&raquo;",
         f"I pesi del modello mancano. {rimedio_pesi_mancanti()} "
         "Finché compare questo avviso VESTA <b>non rileva incendi reali</b>."],
        ["telecamera non raggiungibile",
         "Prova l'indirizzo in VLC. Di notte è normale: VESTA scarta i "
         "fotogrammi troppo scuri."],
        ["nessuna allerta",
         "Telecamera in movimento (PTZ o vento), inquadratura senza cielo, o "
         "persistenza K troppo alta."],
        ["troppe allerte",
         "Alza K, oppure traccia le zone escluse su camini e strade sterrate. "
         "Non alzare la soglia di rilevamento."],
        ["&laquo;VESTA è già in esecuzione&raquo;",
         "Un'altra istanza è già aperta: cercala nella barra delle "
         "applicazioni prima di riprovare."],
    ])}
    """

    g12 = """
    <h3><a name="g12"></a>12. Fonti e licenze</h3>
    <ul>
      <li><b>VESTA</b>: Copyright (c) 2026 Tommaso Pieri, software libero con licenza
      AGPL-3.0-only, senza alcuna garanzia, con il permesso e i termini aggiuntivi
      di <code>ECCEZIONE_AGPL.md</code>. Codice sorgente:
      <code>https://github.com/Eyx077/VESTA</code>. Testi delle licenze nella cartella
      del programma.</li>
      <li><b>Attribuzione</b>: chi distribuisce una versione modificata deve
      conservare qui la frase &laquo;Basato su VESTA di Tommaso Pieri,
      https://github.com/Eyx077/VESTA&raquo; e usare un altro nome e un altro
      logo (<code>TRADEMARKS.md</code>).</li>
      <li><b>Modello</b>: pesi Pyronear (licenza AGPL-3.0), addestrati sul
      dataset <code>pyro-sdis</code> (Apache-2.0) di fotografie di incendi da torri di
      avvistamento.</li>
      <li><b>Misure</b>: sequenze FIgLib di <b>HPWREN / UC San Diego</b>,
      <code>https://www.hpwren.ucsd.edu/</code>. L'attribuzione è una
      condizione d'uso della raccolta.</li>
    </ul>
    """

    sezioni = {
        "g1": g1, "g2": g2, "g3": g3, "g4": g4, "g5": g5, "g6": g6,
        "g7": g7, "g8": g8, "g9": g9, "g10": g10, "g11": g11, "g12": g12,
    }
    return [(ancora, etichetta, sezioni[ancora]) for ancora, etichetta in INDICE]


def testo_completo_html(p: Palette, tipo_serif: str, tipo_sans: str) -> str:
    corpo = "".join(html for _, _, html in sezioni_html(p))
    return f"""
    <html><body style="font-family:{tipo_sans}; color:{p.testo};">
    <div style="font-family:{tipo_serif}; font-size:22px; font-weight:600; color:{p.testo};">
    Guida a VESTA</div>
    <p style="color:{p.testo_secondario};">Configurazione, funzionamento e
    limiti del sistema.</p>
    {corpo}
    </body></html>
    """
