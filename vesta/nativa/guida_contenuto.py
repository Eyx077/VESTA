# Qt Rich Text capisce un sottoinsieme di HTML4/CSS2: niente border-radius ne' box-shadow
#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

from typing import List, Tuple

from .stile import Palette

INDICE: List[Tuple[str, str]] = [
    ("g1", "Che cos'e'"),
    ("g2", "Come decide"),
    ("g3", "Quanto ci mette"),
    ("g4", "Che telecamera"),
    ("g5", "Prima accensione"),
    ("g6", "Telegram"),
    ("g7", "Piu' di una telecamera"),
    ("g8", "Che riparta da sola"),
    ("g9", "Quanto occupa sul disco"),
    ("g10", "Quando arriva un'allerta"),
    ("g11", "Se qualcosa non va"),
    ("g12", "La scatola nera"),
    ("g13", "Fonti e licenze"),
]


def _rilievo(p: Palette, html_interno: str) -> str:
    return (
        f'<table width="100%" cellspacing="0" cellpadding="0" '
        f'style="background-color:{p.bg_incassato}; margin:10px 0;">'
        f'<tr><td width="4" style="background-color:{p.ember};"></td>'
        f'<td style="padding:10px 14px;">{html_interno}</td></tr></table>'
    )


def _tabella(p: Palette, intestazioni: List[str], righe: List[List[str]]) -> str:
    ths = "".join(f'<th align="left" style="color:{p.testo_secondario}; '
                   f'border-bottom:1px solid {p.bordo}; padding:4px 10px;">{h}</th>'
                   for h in intestazioni)
    trs = []
    for riga in righe:
        tds = "".join(f'<td style="padding:4px 10px; border-bottom:1px solid {p.bordo};">{c}</td>'
                       for c in riga)
        trs.append(f"<tr>{tds}</tr>")
    return (f'<table width="100%" cellspacing="0" style="margin:8px 0;">'
            f'<tr>{ths}</tr>{"".join(trs)}</table>')


def sezioni_html(p: Palette) -> List[Tuple[str, str, str]]:
    g1 = f"""
    <h3><a name="g1"></a>1. Che cos'e', e che cosa non e'</h3>
    <p>VESTA guarda un settore fisso di bosco con una telecamera ferma, analizza
    <b>un fotogramma al minuto</b> e avvisa su Telegram quando vede del fumo che
    <b>persiste nello stesso punto</b>. Gira su un PC normale, in sede, senza
    server e senza abbonamenti.</p>
    {_rilievo(p, "<b>Non decide al posto di nessuno.</b> E' un sistema di "
                 "supporto alla vigilanza: segnala e mostra la foto. Chi guarda "
                 "decide, e verifica sempre prima di muovere una squadra.")}
    <p>Quattro limiti da conoscere prima, non dopo:</p>
    <ul>
      <li><b>Di notte e' cieca.</b> Riconosce il fumo perche' lo vede: al buio
      non c'e' niente da vedere, e gli infrarossi della telecamera arrivano a
      trenta metri, non a cinque chilometri. Vigilanza reale: dall'alba al
      tramonto.</li>
      <li><b>In bianco e nero non allerta da sola.</b> La verifica riconosce il
      fumo anche dal colore che toglie al paesaggio: se la telecamera passa
      all'infrarosso la fascia dice <b>SENZA COLORE</b>, in rosso, e nessuna
      allerta automatica puo' partire. La segnalazione a mano funziona.</li>
      <li><b>Vede il fumo, non le fiamme.</b> Che e' un bene &mdash; il fumo si
      alza sopra la vegetazione e si vede da lontano molto prima del fuoco
      &mdash; ma vuol dire che su un incendio senza pennacchio visibile non ha
      niente su cui lavorare.</li>
      <li><b>Vede solo dove guarda.</b> Un settore fisso. Fuori da quello,
      niente.</li>
    </ul>
    """

    g2 = f"""
    <h3><a name="g2"></a>2. Come decide, in tre passi</h3>
    <p><b>Passo 1 &mdash; la rete.</b> Ogni fotogramma passa in una rete
    neurale addestrata su fotografie di incendi veri (modello Pyronear, lo
    stesso che gira sulle torri di avvistamento francesi). La soglia e'
    volutamente <b>bassa</b>: da sola sbaglierebbe spesso.</p>
    <p><b>Passo 2 &mdash; la persistenza.</b> Una rilevazione isolata non vale
    niente. VESTA divide l'immagine in una griglia e pretende <b>K rilevazioni
    entro N minuti nella stessa cella</b> (di serie: 3 su 10 minuti). Un
    riflesso, un uccello, un pulviscolo non tornano nello stesso punto per sei
    minuti. Un pennacchio si'.</p>
    <p><b>Passo 3 &mdash; la verifica fisica.</b> Il fumo si comporta in un
    modo solo: <b>sale e cresce</b>. Una nuvola trasla, un'ombra scorre, un
    riflesso lampeggia. VESTA confronta i fotogrammi accumulati e da' un
    punteggio a questo comportamento. Se non lo trova ferma l'allerta, ma non
    per sempre: se la persistenza continua a confermare per la durata scritta
    in Impostazioni (di serie cinque minuti), l'allerta parte lo stesso e
    dice a chi la riceve che la verifica fisica non era d'accordo.</p>
    {_rilievo(p, "Per questo <b>non si alza la soglia del singolo "
                 "fotogramma</b> per ridurre i falsi allarmi: a decidere e' "
                 "l'aggregazione nel tempo. Alzare la soglia toglierebbe solo "
                 "il fumo lontano e debole, cioe' esattamente quello che serve "
                 "vedere per primo.")}
    """

    g3 = f"""
    <h3><a name="g3"></a>3. Quanto ci mette davvero</h3>
    <p>Misurato su tre incendi veri della raccolta FIgLib (torri di
    avvistamento della California, un fotogramma al minuto, quaranta minuti
    prima dell'ignizione e quaranta dopo). Nessuno di questi fotogrammi e'
    stato usato per addestrare niente.</p>
    {_tabella(p, ["sequenza", "ritardo", "allerte premature"], [
        ["20160604 rm-n-mobo-c", "2 min", "0"],
        ["20170520 lp-s-iqeye", "3 min", "0"],
        ["20190610 bh-w-mobo-c", "10 min", "0"],
        ["<b>media</b>", "<b>5,0 min</b>", "<b>0 su 120 min</b>"],
    ])}
    <p>Questi tre sono fra i piu' rapidi. Sulle trenta sequenze della baseline
    VESTA ne rileva <b>19</b>, con <b>12,8 minuti</b> di ritardo medio.</p>
    <p>Il riferimento accademico sullo stesso banco di prova (SmokeyNet) e' di
    <b>3,12 minuti</b>: siamo piu' lenti. In compenso, in due ore di
    osservazione prima che l'incendio esistesse, <b>zero falsi allarmi</b>
    &mdash; che e' la cosa che decide se un sistema del genere resta acceso o
    viene spento dopo una settimana.</p>
    <p>Puoi rifare tu la misura: <code>vesta.py dati --figlib</code> per
    scaricare le sequenze, poi
    <code>vesta.py collauda --incendio &lt;cartella&gt; --ignizione auto</code>.</p>
    """

    g4 = f"""
    <h3><a name="g4"></a>4. Che telecamera comprare</h3>
    {_rilievo(p, "<b>Non prendere una PTZ</b>, cioe' una motorizzata che "
                 "ruota. Sembra meglio perche' vede di piu': per VESTA e' il "
                 "contrario e la <i>romperebbe</i>. Il filtro di persistenza "
                 "conta le rilevazioni <b>nello stesso punto "
                 "dell'inquadratura</b>. Se la telecamera si e' mossa fra un "
                 "minuto e l'altro, lo stesso pennacchio cade in celle "
                 "diverse, non accumula mai le rilevazioni che servono, e "
                 "l'allerta non parte mai.")}
    <p>Serve un <b>corpo fisso</b>. Se ha lo zoom motorizzato (varifocale) e'
    un vantaggio: regoli l'inquadratura una volta dal telefono senza risalire
    sul tetto, e poi resta ferma li'.</p>
    <p>La risoluzione conta davvero: il fotogramma grezzo va dritto
    all'analisi e viene ritagliato in tasselli <b>a piena risoluzione</b>,
    quindi una 4K quadruplica i pixel sul pennacchio. Costa circa il 12% del
    minuto disponibile. Te la puoi permettere.</p>
    <ul>
      <li><b>Consigliata &mdash; Reolink RLC-811A, ~150-200 &euro;.</b> 8 MP /
      4K, varifocale motorizzata 2,7-13,5 mm (campo visivo da 105&deg; a
      31&deg;), PoE, IP67, RTSP standard.</li>
      <li><b>Se il budget e' stretto &mdash; Reolink RLC-810A, ~90-110
      &euro;.</b> Stessa 4K, stesso PoE, ma obiettivo fisso: il puntamento lo
      azzecchi quando la monti.</li>
      <li><b>Prima di spendere un euro.</b> Un vecchio telefono Android con
      un'app che espone RTSP, appoggiato a una finestra che guarda il bosco.
      Rispondi gratis a domande che nessuna scheda tecnica risponde: da dove
      si vede davvero il crinale, quante ore al giorno il sole sta in faccia,
      quanti falsi allarmi genera quel punto di vista.</li>
    </ul>
    <p>Impostazione consigliata: zoom a meta' circa (~60&deg;), inquadrando il
    crinale con <b>un po' di cielo sopra</b> &mdash; il fumo si vede perche'
    sale contro il cielo, non contro il bosco.</p>
    <p><b>Punta il bosco, non il paese.</b> Se l'inquadratura prende case,
    giardini o strade con persone riconoscibili, si entra nella normativa
    sulla videosorveglianza. Su un crinale boscato a chilometri il problema
    non esiste, ed e' anche la posizione che funziona meglio.</p>
    """

    g5 = """
    <h3><a name="g5"></a>5. Prima accensione</h3>
    <ol>
      <li>Attacca la telecamera alla rete e trova il suo indirizzo IP.</li>
      <li>In <b>Impostazioni &rarr; Telecamere</b> scegli la telecamera e scrivi
      <code>rtsp://utente:password@INDIRIZZO:554/h264Preview_01_main</code>.
      Il <code>_main</code> e' il flusso a piena risoluzione: e' quello che
      serve. Il <code>_sub</code> e' ridotto, butteresti via i pixel.</li>
      <li>Se non si connette, prova lo stesso indirizzo in VLC. Se non va in
      VLC non e' colpa di VESTA.</li>
      <li>Se sai le coordinate della telecamera, mettile: l'allerta portera'
      il link alla mappa e la direzione. Restano una direzione, non la
      posizione del fuoco -- la distanza VESTA non la sa.</li>
      <li><b>Calibra la geometria</b> (campo visivo e azimut del centro).
      Senza calibrazione l'allerta indica una direzione bussola sbagliata, ed
      e' peggio che non indicarla. Si fa una volta: punta due riferimenti noti
      sull'orizzonte, misurane la direzione con una bussola, ricava i due
      numeri.</li>
      <li>Disegna le zone da ignorare su camini, case e strade bianche:
      risparmiano mesi di falsi allarmi.</li>
      <li>Se la postazione ne ha piu' d'una, <b>Aggiungi</b> in Impostazioni
      &rarr; Telecamere e ripeti da capo: sorgente, calibrazione e zone sono
      di ogni telecamera, le soglie valgono per tutte.</li>
    </ol>
    """

    g6 = """
    <h3><a name="g6"></a>6. Telegram</h3>
    <p>Servono tre cose, e le prime due <b>le crei tu</b>:</p>
    <ol>
      <li>Su Telegram cerca <code>@BotFather</code>, mandagli
      <code>/newbot</code>, scegli un nome. Ti risponde con un
      <b>token</b>.</li>
      <li>Crea il gruppo dei volontari, aggiungici il bot, e ricava il
      <b>chat ID</b> del gruppo.</li>
      <li>Incolla token e chat ID in <b>Impostazioni &rarr; Allerta
      Telegram</b> e spunta <b>invio reale</b>. Senza la spunta, VESTA scrive
      le allerte solo nel registro e non manda niente: e' la modalita' giusta
      per le prove.</li>
    </ol>
    <p>Il pulsante <b>Prova Telegram</b> manda un messaggio di verifica.
    Arriva con un'intestazione diversa da quella di un incendio, apposta:
    nessuno deve poter scambiare una prova per un allarme.</p>
    """

    g7 = f"""
    <h3><a name="g7"></a>7. Piu' di una telecamera</h3>
    <p>Sulla stessa postazione ne stanno <b>fino a sei</b>. Si aggiungono da
    Impostazioni: ognuna ha il suo nome, il suo indirizzo, il suo campo visivo
    e la direzione verso cui guarda. Il nome finisce nell'allerta e nello
    storico, quindi mettici dove punta &mdash; <i>Valle</i>, <i>Crinale</i>
    &mdash; non <i>cam1</i>.</p>
    <p>Ognuna lavora per conto suo, in un filo separato: una telecamera che
    smette di rispondere non ferma le altre, si spegne solo la sua riga.</p>
    {_rilievo(p, "<b>La fascia in alto mostra la telecamera messa peggio</b>, "
                 "non quella che stai guardando. Se una sola delle sei e' "
                 "muta, la fascia dice GUASTO anche mentre le altre cinque "
                 "vigilano: e' l'unico modo perche' nessuno passi la giornata "
                 "davanti a una schermata verde con un occhio spento.")}
    <p>Il rilevatore invece e' uno solo per tutte, e le telecamere si mettono
    in coda: la memoria non si moltiplica, <b>il tempo si somma</b>. Il costo
    di una sola telecamera va moltiplicato per quante ne hai, e il minuto fra
    un giro e l'altro non e' elastico. Se ci arrivi vicino, spegni i tasselli
    o allunga l'intervallo: meglio guardare ogni due minuti che accorgersi
    che il giro non finisce mai in tempo.</p>
    <p>Se ne metti <b>due che guardano la stessa valle da punti diversi</b>,
    le due direzioni si incrociano e quell'incrocio e' il fuoco. VESTA non fa
    il conto da sola &mdash; te lo fai sulla mappa con le due direzioni che ti
    manda &mdash; ma e' l'unico modo per passare da <i>da che parte</i> a
    <i>dove</i>.</p>
    """

    g8 = f"""
    <h3><a name="g8"></a>8. Che riparta da sola dopo un blackout</h3>
    <p>La corrente in sede va via di notte, torna alle quattro, il PC si
    riaccende &mdash; e VESTA no, perche' nessuno era li' a farla partire. La
    mattina non ha sorvegliato nessuno per qualche ora. E' cosi' che questi
    impianti smettono di funzionare: non si rompono, si spengono e basta.</p>
    <p>Si sistema una volta sola, sul computer della sede: si apre
    <code>VESTA.bat</code> e si sceglie <b>6. Avvio automatico</b> (oppure si
    spunta la stessa casella durante l'installazione).</p>
    <p>Da li' in poi VESTA parte trenta secondi dopo l'accesso a Windows,
    senza finestra nera, e <b>se il programma muore ci riprova da sola ogni
    minuto</b>. Un semplice collegamento nella cartella Esecuzione automatica
    avvierebbe il programma e poi se ne disinteresserebbe.</p>
    <p><b>Attenzione a cosa copre davvero.</b> Il riavvio automatico riguarda
    il caso in cui il programma <i>muore</i>: se invece resta vivo ma
    piantato &mdash; per esempio dentro una lettura della telecamera che non
    ritorna mai &mdash; Windows vede un processo sano e non riavvia niente.
    Contro quel caso resta il <b>battito quotidiano</b> qui sotto: se un
    giorno non arriva, e' quello a dire che VESTA si e' bloccata, non la
    fascia sullo schermo &mdash; che nessuno sta guardando alle quattro di
    notte.</p>
    {_rilievo(p, "<b>Serve anche l'accesso automatico a Windows.</b> VESTA "
                 "parte all'accesso dell'utente, non all'accensione: se dopo "
                 "un blackout il PC si ferma alla schermata della password, "
                 "aspetta li' e nessuno sorveglia niente. Sul computer della "
                 "sede &mdash; che non contiene dati personali e sta in un "
                 "locale chiuso a chiave &mdash; conviene togliere la "
                 "richiesta della password all'avvio.")}
    <p>Per sapere se e' installato, o per toglierlo, si riapre la stessa voce
    di menu. La riga <code>ultimo esito</code> che compare li' dice come e'
    andata l'ultima partenza.</p>
    """

    g9 = f"""
    <h3><a name="g9"></a>9. Quanto occupa sul disco</h3>
    <p>VESTA guarda un fotogramma al minuto e <b>registra sempre</b>, anche i
    minuti in cui non c'era niente: sono millequattrocentoquaranta righe al
    giorno, piu' le foto. Lasciata correre, dopo qualche mese il disco del
    computer in sede e' pieno e VESTA si ferma da sola. E' un guasto che non
    fa rumore e arriva sempre nella stagione sbagliata.</p>
    <p>Non serve fare niente: una volta al giorno VESTA fa pulizia da sola. In
    <b>Impostazioni &rarr; Archivio</b> c'e' l'unico numero che decide quanto
    tenere, <i>Giorni di diagnostica da conservare</i>, di fabbrica
    <b>60</b>.</p>
    {_rilievo(p, "<b>Le allerte non si cancellano mai</b>, per quanto vecchie "
                 "siano. Quel numero riguarda solo i minuti in cui non e' "
                 "successo niente. Lo storico delle allerte e' il verbale di "
                 "cosa ha visto VESTA e quando: e' l'unica cosa che si va a "
                 "rileggere se qualcuno chiede conto di un intervento.")}
    <p>Per dare un ordine di grandezza, misurato qui: una riga di storico pesa
    circa <b>160 byte</b>, quindi sessanta giorni sono una quindicina di
    megabyte. Le foto pesano di piu' (in media 57 KB l'una) ma vengono salvate
    solo quando c'e' qualcosa da vedere &mdash; un'allerta, un cooldown, un
    fotogramma respinto dalla verifica fisica &mdash; non a ogni minuto. Il
    registro di funzionamento non supera mai gli <b>8 MB</b>: ruota da
    solo.</p>
    <p>Se il computer ha poco spazio si puo' scendere a 30 giorni; se serve
    tenere piu' materiale per tarare le soglie si puo' salire, e non c'e' un
    limite pratico oltre al disco.</p>
    """

    g10 = """
    <h3><a name="g10"></a>10. Quando arriva un'allerta</h3>
    <p>Il messaggio contiene ora, <b>direzione bussola</b>, quante
    rilevazioni in quanti minuti, i due punteggi, e la <b>foto con il
    riquadro sul fumo</b>.</p>
    <ol>
      <li>Guarda la foto. Nove volte su dieci si capisce in due secondi se e'
      fumo o no.</li>
      <li>Guarda la direzione e incrociala con quello che sai del
      territorio.</li>
      <li><b>Verifica</b> &mdash; con gli occhi, con una telefonata, con
      chiunque sia in zona.</li>
      <li>Poi decidi. Mai muovere una squadra sulla sola allerta.</li>
    </ol>
    <p>Dopo un'allerta VESTA entra in <b>cooldown</b> per qualche minuto:
    continua a guardare e a registrare, ma non ripete la notifica. Serve a non
    trasformare un incendio in cinquanta messaggi.</p>
    """

    g11 = f"""
    <h3><a name="g11"></a>11. Se qualcosa non va</h3>
    {_tabella(p, ["sintomo", "cosa guardare"], [
        ["&laquo;modello di prova attivo&raquo;",
         "I pesi non sono stati scaricati: <code>vesta.py dati --scarica</code>. "
         "Finche' compare questo avviso VESTA <b>non rileva incendi veri</b>."],
        ["telecamera muta",
         "Prova l'indirizzo in VLC. Di notte e' normale: i fotogrammi troppo "
         "scuri vengono scartati."],
        ["nessuna allerta mai",
         "Telecamera che si muove (PTZ o vento), inquadratura senza cielo, o "
         "persistenza K troppo alta."],
        ["troppe allerte",
         "Alza K, oppure disegna le zone da ignorare sui camini e sulle "
         "strade bianche. Non alzare la soglia della rete."],
        ["&laquo;VESTA e' gia' in esecuzione&raquo;",
         "Un'altra copia e' gia' aperta: cercala nella barra delle "
         "applicazioni prima di riprovare, non serve avviarla due volte."],
    ])}
    """

    g12 = """
    <h3><a name="g12"></a>12. La scatola nera</h3>
    <p>Come quella degli aerei: tutto quello che e' stato <b>detto</b> e
    tutto quello che e' stato <b>fatto</b> per costruire VESTA, in ordine di
    tempo, in una pagina sola che si apre anche senza internet.</p>
    <p>Si genera da <code>VESTA.bat</code> &rarr; <b>Scatola nera</b>, e
    registra <b>la conversazione in corso</b>. In cima c'e' il resoconto
    &laquo;Come e' andata&raquo;: un riquadro per ogni cosa chiesta, con
    quante azioni sono seguite, quanti comandi sono falliti, quali file sono
    stati toccati, che numero hanno dato le prove e che commit ne e' uscito.
    Quei conti vengono dai comandi registrati, non dal racconto che ne e'
    stato fatto: se qualcosa e' fallito, li' si vede lo stesso.</p>
    <p>Sotto c'e' la cronologia per intero, con una casella di ricerca e tre
    interruttori per nascondere le azioni, i ragionamenti e le voci di
    servizio.</p>
    <p>Serve alla domanda che arriva sempre dopo e mai durante: <i>perche'
    quella soglia e non un'altra?</i> Fra due anni la risposta non sara' il
    ricordo di qualcuno, sara' una riga con la sua data.</p>
    <p>Le password non ci finiscono dentro: indirizzi di telecamere con
    credenziali e chiavi Telegram vengono coperte prima che il file venga
    scritto. La cartella <code>scatola-nera/</code> resta comunque fuori dal
    versionamento, come <code>config.json</code>.</p>
    """

    g13 = """
    <h3><a name="g13"></a>13. Fonti e licenze</h3>
    <ul>
      <li><b>Modello</b>: pesi Pyronear (licenza Apache-2.0), addestrati sul
      dataset <code>pyro-sdis</code> di fotografie di incendi da torri di
      avvistamento.</li>
      <li><b>Misure</b>: sequenze FIgLib di <b>HPWREN / UC San Diego</b>
      &mdash; <code>https://www.hpwren.ucsd.edu/</code>. L'attribuzione e' una
      condizione d'uso della raccolta.</li>
    </ul>
    """

    sezioni = {
        "g1": g1, "g2": g2, "g3": g3, "g4": g4, "g5": g5, "g6": g6,
        "g7": g7, "g8": g8, "g9": g9, "g10": g10, "g11": g11, "g12": g12, "g13": g13,
    }
    return [(ancora, etichetta, sezioni[ancora]) for ancora, etichetta in INDICE]


def testo_completo_html(p: Palette, tipo_serif: str, tipo_sans: str) -> str:
    corpo = "".join(html for _, _, html in sezioni_html(p))
    return f"""
    <html><body style="font-family:{tipo_sans}; color:{p.testo};">
    <div style="font-family:{tipo_serif}; font-size:22px; font-weight:600; color:{p.testo};">
    Guida a VESTA</div>
    <p style="color:{p.testo_secondario};">Tutto quello che serve per farla
    funzionare, e le tre cose che non sa fare.</p>
    {corpo}
    </body></html>
    """
